"""Plan 099 (perf 2.5): model / effort routing by item kind. Opus for plan
implementation; sonnet for fix rounds, data refreshes, resolve-merge and
research; effort low for the verifier and the inbox answer via the kit's
pick_effort. The table is the loop config's default (load_config "routes")."""

import contextlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import al_lane  # noqa: E402
import al_loop  # noqa: E402
import al_loopkit as L  # noqa: E402


@pytest.fixture(autouse=True)
def _isolated_git(monkeypatch):
    L.isolate_git(monkeypatch)  # plan 156, TESTS-A-19


EXPECTED = {
    "plan": ("opus", "medium"),
    "order": ("opus", "medium"),
    "handoff": ("opus", "medium"),
    "data": ("sonnet", "medium"),
    "resolve": ("sonnet", "medium"),
    "deep-dive": ("sonnet", "medium"),
    "fix": ("sonnet", "medium"),
    "verify": ("sonnet", "low"),
    "inbox": ("sonnet", "low"),
    "review": ("sonnet", "medium"),
    "self-fill": ("sonnet", "medium"),  # decision 0113
}


def test_route_table_is_the_plan_table():
    assert al_loop.ROUTES == EXPECTED


def test_route_validation_matches_the_kit():
    kit = al_lane.kit()
    assert al_loop.ROUTE_EFFORTS == kit.EFFORTS
    assert al_loop._ROUTE_MODEL.pattern == kit._MODEL.pattern
    for model, effort in al_loop.ROUTES.values():
        assert kit.pick_model(True, model) == model
        assert kit.pick_effort("lane-build", effort) == effort


def test_load_config_carries_routes_and_merges_valid_overrides(tmp_path):
    root = L.make_root(tmp_path)
    assert al_loop.load_config(root)["routes"] == EXPECTED
    (root / "config").mkdir()
    (root / "config" / "local.json").write_text(json.dumps({"loop": {"routes": {
        "fix": {"model": "opus"},
        "handoff": {"model": "sonnet", "effort": "high"},
        "verify": {"effort": "turbo"},          # bad effort: ignored
        "resolve": {"model": "gpt-4"},          # bad model: ignored
        "bogus": {"model": "opus"},             # unknown kind: ignored
        "plan": "opus",                         # not an object: ignored
    }}}))
    routes = al_loop.load_config(root)["routes"]
    assert routes["fix"] == ("opus", "medium")
    assert routes["handoff"] == ("sonnet", "high")
    assert routes["verify"] == EXPECTED["verify"]
    assert routes["resolve"] == EXPECTED["resolve"]
    assert routes["plan"] == EXPECTED["plan"]
    assert "bogus" not in routes
    assert al_loop.ROUTES == EXPECTED  # the default table is never mutated


def test_route_kind():
    rk = al_loop.route_kind
    assert rk({"kind": "plan", "id": "012"}) == "plan"
    assert rk({"kind": "resolve", "base_kind": "plan", "id": "012"}) == "resolve"
    assert rk({"kind": "plan", "id": "DATA-NINJA", "lane_hint": "data"}) == "data"
    assert rk({"kind": "plan", "id": "LIVE-1", "lane_hint": "build"}) == "plan"
    assert rk({"kind": "handoff", "id": "Dab12cd"}) == "handoff"  # no data verdict items in AL
    assert rk({"kind": "handoff", "id": "Hab12cd"}) == "handoff"
    assert rk({"kind": "deep-dive", "id": "DD-20261009"}) == "deep-dive"
    assert rk({"kind": "order", "id": "Oabc"}) == "order"
    assert rk({"kind": "mystery", "id": "x"}) == "plan"


def test_review_slot_routes_sonnet_unless_hard():
    """AL-W49-1: plan rows and hand-off bullets in the review slot run sonnet;
    a HARD: row keeps opus; orders and other slots are unchanged."""
    rk = al_loop.route_kind
    assert rk({"kind": "plan", "id": "R-1", "lane": "review", "text": "fix x"}) == "review"
    assert rk({"kind": "handoff", "id": "Hab", "lane": "review", "text": "x"}) == "review"
    assert rk({"kind": "plan", "id": "R-2", "lane": "review",
               "text": "HARD: redo the calc bridge"}) == "plan"
    assert rk({"kind": "plan", "id": "R-3", "lane": "review",
               "text": "NOT-HARD: x"}) == "review"
    assert rk({"kind": "order", "id": "Oabc", "lane": "review"}) == "order"
    assert rk({"kind": "plan", "id": "R-4", "lane": "build", "text": "x"}) == "plan"
    assert rk({"kind": "plan", "id": "D-1", "lane": "review", "lane_hint": "data"}) == "data"


def test_review_slot_worker_runs_sonnet(tmp_path):
    kw, rec = _worker(tmp_path / "a", "plan", iid="R-1", text="review x")
    assert kw["model"] == "opus"  # build slot
    root = L.make_root(tmp_path / "b")
    items = al_loop.Items(root)
    items.put({"id": "R-2", "kind": "plan", "state": "dispatched", "lane": "review",
               "prompt": "p", "title": "t", "text": "review y", "label": "l", "attempts": 1})
    seen = []
    al_loop.lane_worker("R-2", deps=L.deps(root),
                        run_lane=lambda lane, prompt, **k: seen.append(k) or
                        {"rc": 0, "error": None, "worktree": "wt"})
    assert (seen[0]["model"], seen[0]["effort"]) == ("sonnet", "medium")
    assert items.get("R-2")["route"] == {"model": "sonnet", "effort": "medium"}


def _worker(tmp_path, kind, iid="012", **extra):
    root = L.make_root(tmp_path)
    items = al_loop.Items(root)
    items.put(dict({"id": iid, "kind": kind, "state": "dispatched", "lane": "build",
                    "prompt": "p", "title": "t", "label": "l", "attempts": 1}, **extra))
    seen = []

    def run_lane(lane, prompt, **kw):
        seen.append(kw)
        return {"rc": 0, "error": None, "worktree": "wt"}

    assert al_loop.lane_worker(iid, deps=L.deps(root), run_lane=run_lane) == 0
    return seen[0], items.get(iid)


def _spawned_note(tmp_path, kind, iid="012", **extra):
    """The note label the kit spawn gets for one lane item (W50-AL-2)."""
    root = L.make_root(tmp_path)
    items = al_loop.Items(root)
    items.put(dict({"id": iid, "kind": kind, "state": "dispatched", "lane": "build",
                    "prompt": "p", "title": "t", "label": "l", "attempts": 1}, **extra))
    d = L.deps(root)
    notes = []
    d.spawn = lambda root, code, prompt, **kw: notes.append(kw["note"]) or {"rc": 0}

    def run_lane(lane, prompt, **kw):
        kw["spawn"](root, "AL", prompt, note=kw["sample_label"], cwd=root)
        return {"rc": 0, "error": None, "worktree": "wt"}

    al_loop.lane_worker(iid, deps=d, run_lane=run_lane)
    return notes[0]


def test_opus_lane_runs_tag_their_reason_on_the_usage_note(tmp_path):
    assert _spawned_note(tmp_path / "a", "plan", iid="ROW-1") == "ROW-1 reason:plan"
    assert _spawned_note(tmp_path / "b", "order", iid="Nab12cd") == "Nab12cd reason:order"
    assert _spawned_note(tmp_path / "c", "handoff", iid="Hab") == "Hab reason:handoff"
    assert _spawned_note(tmp_path / "d", "plan", iid="R-2", lane="review",
                         text="HARD: redo x") == "R-2 reason:hard"
    # a sonnet run carries no tag
    assert _spawned_note(tmp_path / "e", "plan", iid="DATA-X", lane_hint="data") == "DATA-X"


def test_tag_reason_replaces_an_old_tag():
    assert al_loop.tag_reason("X-1 reason:plan", "order") == "X-1 reason:order"
    assert al_loop.tag_reason("", "plan") == "reason:plan"
    assert al_loop.is_opus("opus") and al_loop.is_opus("claude-opus-5-5")
    assert not al_loop.is_opus("sonnet")


def test_plan_lane_runs_opus_and_records_the_route(tmp_path):
    kw, rec = _worker(tmp_path, "plan")
    assert kw["model"] == "opus" and kw["effort"] == "medium" and kw["writes_code"] is True
    assert rec["route"] == {"model": "opus", "effort": "medium"}


def test_data_deep_dive_and_handoff_routes(tmp_path):
    kw, rec = _worker(tmp_path / "a", "plan", iid="DATA-NINJA", lane_hint="data")
    assert (kw["model"], kw["effort"]) == ("sonnet", "medium")
    assert rec["route"]["model"] == "sonnet"
    kw, _ = _worker(tmp_path / "b", "deep-dive", iid="DD-20261009")
    assert kw["model"] == "sonnet"
    kw, _ = _worker(tmp_path / "c", "handoff", iid="Hab12cd")
    assert kw["model"] == "opus"


def test_resolve_lane_runs_sonnet(tmp_path):
    # plan 150: through _worker, so the lane_worker exit code is asserted too
    kw, rec = _worker(tmp_path, "resolve", base_kind="plan",
                      keep_ref="refs/al/keep/012", resolve_runs=1)
    assert (kw["model"], kw["effort"]) == ("sonnet", "medium")
    assert rec["route"] == {"model": "sonnet", "effort": "medium"}


@pytest.mark.git  # real git world via test_al_loop (plan 097 tier guard)
def test_verifier_is_sonnet_low_and_fix_rounds_are_sonnet(tmp_path):
    root, wt = L.git_world(tmp_path)
    fail = {"rc": 0, "error": None, "result": "VERDICT: FAIL\n1. nit"}
    sp = L.FakeSpawn([fail, {"rc": 0}, {"rc": 0, "error": None, "result": "VERDICT: PASS"}])
    d = L.deps(root, spawn=sp, git=L.real_git,
               lane_state=lambda: [{"index": i, "state": "RUNNING", "lane": n}
                                   for i, n in enumerate(("build", "data", "review"))])
    al_loop.tick(deps=d, no_push=True)
    verifies = [c for c in sp.calls if not c["writes_code"]]
    fixes = [c for c in sp.calls if c["writes_code"]]
    assert len(verifies) == 2 and len(fixes) == 1
    assert all(c["model"] == "sonnet" and c["effort"] == "low" for c in verifies)
    assert fixes[0]["model"] == "sonnet" and fixes[0]["effort"] == "medium"


@pytest.mark.git  # real git world via test_al_loop (plan 097 tier guard)
def test_order_answer_is_sonnet_low(tmp_path):
    root, inbox, outbox = L._inbox_root(tmp_path, roadmap=L.ROADMAP)
    sp = L.FakeSpawn([{"rc": 0, "error": None, "result": "# From AL - ANSWER\ndone"}])
    d = L.deps(root, spawn=sp)
    al_loop.tick(deps=d, no_push=True)  # baseline
    name = "b-from-MAIN-ORDER-to-AL-harden.md"
    (inbox / name).write_text("# From MAIN - ORDER\nadd dependabot\n")
    al_loop.tick(deps=d, no_push=True)
    oid = al_loop.order_id(name)
    rec = al_loop.Items(root).get(oid)
    rec.update(state="merged", commit="abc123", verdict="PASS", rounds=1)
    al_loop.Items(root).put(rec)
    al_loop.tick(deps=d, no_push=True)
    calls = [c for c in sp.calls if c.get("note") == name]
    assert len(calls) == 1 and calls[0]["kind"] == "inbox"
    assert calls[0]["model"] == "sonnet" and calls[0]["effort"] == "low"


def _lane_fakes(tmp_path):
    seen = []
    wt = tmp_path / "al-worktrees" / "lane-1"

    @contextlib.contextmanager
    def lane_ctx(root, code, name, run_id, cap):
        yield {"worktree": wt, "index": 1}

    def spawn(root, code, prompt, **kw):
        seen.append(kw)
        return {"rc": 0, "error": None}

    return seen, dict(lane_ctx=lane_ctx, spawn=spawn,
                      progress=lambda *a, **k: None, record=lambda *a, **k: None)


def test_run_lane_forwards_model_and_effort_only_when_given(tmp_path):
    seen, f = _lane_fakes(tmp_path)
    al_lane.run_lane("build", "x", writes_code=True, root=tmp_path, **f)
    assert "model" not in seen[0] and "effort" not in seen[0]
    al_lane.run_lane("build", "x", writes_code=True, root=tmp_path, model="sonnet",
                     effort="low", **f)
    assert seen[1]["model"] == "sonnet" and seen[1]["effort"] == "low"
