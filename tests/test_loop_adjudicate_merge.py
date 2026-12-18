"""LOOP-ADJUDICATE-MERGE: `tools/loop_merge.py adjudicate <ID> --ruling TEXT`
merges a ruled adjudicate record's kept commit through the gates and the
merge lock and records the ruling; a record with no ruling is refused. Every
side effect is injected; the git world is a throwaway repo under tmp_path."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import al_loop  # noqa: E402
import loop_merge  # noqa: E402

from al_loopkit import (  # noqa: E402
    FakeSpawn, deps, git, git_world, isolate_git, real_git, stub_git)


@pytest.fixture(autouse=True)
def _isolated_git(monkeypatch):
    isolate_git(monkeypatch)
    stub_git(monkeypatch)


def _lanes_running():
    return [{"index": i, "state": "RUNNING", "lane": n}
            for i, n in enumerate(("build", "data", "review"))]


def adjudicate_world(tmp_path, clear_cache=True):
    """An item parked in adjudicate by a final verifier non-PASS (plan 129),
    its commit kept under refs/al/keep/<id>."""
    root, wt = git_world(tmp_path)
    items = al_loop.Items(root)
    rec = items.get("012")
    rec.update(rounds=3, round_log=[{"round": 3, "source": "verifier",
                                     "findings": ["VERDICT: FAIL\n1. nit"]}])
    items.put(rec)
    sp = FakeSpawn([{"rc": 0, "error": None, "result": "VERDICT: FAIL\n1. still off"}])
    al_loop.tick(deps=deps(root, spawn=sp, git=real_git, lane_state=_lanes_running),
                 no_push=True)
    rec = al_loop.Items(root).get("012")
    assert rec["state"] == "adjudicate" and rec.get("commit")
    assert not (root / "feature.txt").exists()
    if clear_cache:  # the review gated this tree green; start from no verdict
        (root / al_loop.GATE_CACHE_REL).unlink()
    return root


def _deps(root, **kw):
    kw.setdefault("gates", lambda cwd: (True, "gates green (1, test)"))
    return deps(root, git=real_git, lane_state=_lanes_running, **kw)


def _merge(iid, ruling, deps, gate_dir):
    return loop_merge.adjudicate_merge(al_loop.Tick(deps), iid, ruling, gate_dir=gate_dir)


@pytest.mark.git
def test_ruled_adjudicate_record_merges_and_reads_back_merged(tmp_path):
    root = adjudicate_world(tmp_path)
    seen = []

    def gates(cwd):
        seen.append(Path(cwd))
        assert (Path(cwd) / "feature.txt").read_text() == "work\n"  # the kept commit
        return True, "gates green (1, test)"

    rc, msg = _merge("012", "the nit is cosmetic; merge as is",
                     deps=_deps(root, gates=gates), gate_dir=tmp_path / "gate-012")
    assert rc == 0, msg
    rec = al_loop.Items(root).get("012")
    assert rec["state"] == "merged" and rec["verdict"] == "RULED"
    assert rec["ruling"]["text"] == "the nit is cosmetic; merge as is"
    assert rec["ruling"]["gates"].startswith("green")
    assert "keep_ref" not in rec
    assert git(root, "for-each-ref", "refs/al/keep/") == ""
    assert (root / "feature.txt").read_text() == "work\n"
    body = git(root, "log", "-1", "--format=%B", "main")
    assert body.startswith("merge: ") and "ruling: the nit is cosmetic" in body
    assert len(seen) == 1 and not seen[0].exists()  # the gate worktree is removed
    assert git(root, "status", "--porcelain") == ""


@pytest.mark.git
def test_a_cached_green_verdict_of_the_kept_tree_is_not_gated_again(tmp_path):
    root = adjudicate_world(tmp_path, clear_cache=False)
    ran = []
    rc, msg = _merge("012", "ok",
                     deps=_deps(root, gates=lambda cwd: ran.append(cwd) or (False, "x")),
                     gate_dir=tmp_path / "gate")
    assert rc == 0, msg
    assert ran == [] and al_loop.Items(root).get("012")["state"] == "merged"


@pytest.mark.git
def test_record_with_no_ruling_is_refused(tmp_path):
    root = adjudicate_world(tmp_path)
    head = git(root, "rev-parse", "main")
    gated = []
    d = _deps(root, gates=lambda cwd: gated.append(cwd) or (True, "green"))
    for ruling in ("", "   ", None):
        rc, msg = _merge("012", ruling, deps=d, gate_dir=tmp_path / "gate")
        assert rc == 2 and "ruling" in msg
    rec = al_loop.Items(root).get("012")
    assert rec["state"] == "adjudicate" and "ruling" not in rec
    assert git(root, "rev-parse", "main") == head and gated == []


@pytest.mark.git
def test_red_gates_keep_the_record_parked_with_the_ruling(tmp_path):
    root = adjudicate_world(tmp_path)
    head = git(root, "rev-parse", "main")
    rc, msg = _merge("012", "merge it",
                     deps=_deps(root, gates=lambda cwd: (False, "1 failed")),
                     gate_dir=tmp_path / "gate")
    assert rc == 1 and "gates red" in msg
    rec = al_loop.Items(root).get("012")
    assert rec["state"] == "adjudicate" and rec["ruling"]["text"] == "merge it"
    assert rec["ruling"]["gates"].startswith("red") and "1 failed" in rec["ruling"]["gates"]
    assert git(root, "rev-parse", "main") == head
    assert rec.get("keep_ref") and git(root, "for-each-ref", "refs/al/keep/")
    assert not (tmp_path / "gate").exists()


@pytest.mark.git
def test_only_adjudicate_records_are_merged(tmp_path):
    root, _wt = git_world(tmp_path)  # state "ran", no commit
    rc, msg = _merge("012", "x", deps=_deps(root), gate_dir=tmp_path / "gate")
    assert rc == 2 and "not adjudicate" in msg
    rc, msg = _merge("999", "x", deps=_deps(root), gate_dir=tmp_path / "gate")
    assert rc == 2 and "no loop record" in msg


# ---------------------------------------------------------------- LOOP-ADJUDICATE-DISPATCH

from loop_steps import adjudicate_dispatch as adj  # noqa: E402


def _fix_commit(root, parent):
    """A session's fix commit on top of the kept commit (same tree)."""
    tree = git(root, "rev-parse", f"{parent}^{{tree}}")
    return git(root, "commit-tree", tree, "-p", parent, "-m", "fix: the overflow")


def _tick_deps(root, tmp_path, spawn, **kw):
    kw.setdefault("gates", lambda cwd: (True, "gates green (1, test)"))
    return deps(root, git=real_git, lane_state=_lanes_running, spawn=spawn,
                adjudicate_dispatch=True,
                adjudicate_gate_dir=lambda iid: tmp_path / f"gate-{iid}", **kw)


def _adj_calls(sp):
    return [c for c in sp.calls if str(c.get("note", "")).startswith("adjudicate-")]


@pytest.mark.git
def test_tick_spawns_one_adjudicator_and_applies_a_merge_ruling(tmp_path):
    root = adjudicate_world(tmp_path)
    sp = FakeSpawn([{"rc": 0, "error": None,
                     "result": "Looked at it.\nRULING: MERGE\nWHY: the nit is cosmetic"}])
    al_loop.tick(deps=_tick_deps(root, tmp_path, sp), no_push=True)
    calls = _adj_calls(sp)
    assert len(calls) == 1
    c = calls[0]
    assert c["note"] == "adjudicate-012" and c["writes_code"] is False
    assert c["kind"] == "build" and "RULING:" in c["prompt"] and "012" in c["prompt"]
    rec = al_loop.Items(root).get("012")
    assert rec["state"] == "merged" and rec["verdict"] == "RULED"
    assert rec["ruling"]["text"] == "the nit is cosmetic"
    assert rec["adjudications"][-1]["ruling"] == "MERGE"
    assert "ruling: the nit is cosmetic" in git(root, "log", "-1", "--format=%B", "main")
    assert git(root, "for-each-ref", "refs/al/keep/") == ""


@pytest.mark.git
def test_a_ruled_commit_is_never_adjudicated_twice(tmp_path):
    root = adjudicate_world(tmp_path)
    sp = FakeSpawn([{"rc": 0, "error": None, "result": "RULING: PARK\nWHY: needs a person"}])
    d = _tick_deps(root, tmp_path, sp)
    al_loop.tick(deps=d, no_push=True)
    al_loop.tick(deps=d, no_push=True)
    assert len(_adj_calls(sp)) == 1
    rec = al_loop.Items(root).get("012")
    assert rec["state"] == "adjudicate"
    assert [a["ruling"] for a in rec["adjudications"]] == ["PARK"]


@pytest.mark.git
def test_no_adjudicator_while_spawning_is_blocked(tmp_path):
    root = adjudicate_world(tmp_path)
    t = al_loop.Tick(_tick_deps(root, tmp_path, FakeSpawn()))
    al_loop.backoff_hit(root, t.d.clock(), "usage limit reached")
    sp = t.d.spawn
    out = adj.post_work(t, [], [], [])
    assert _adj_calls(sp) == [] and "adjudicator waits" in str(out)
    assert "adjudications" not in al_loop.Items(root).get("012")


@pytest.mark.git
def test_one_adjudicator_per_tick_and_a_per_record_cap(tmp_path):
    root = adjudicate_world(tmp_path)
    items = al_loop.Items(root)
    first = items.get("012")
    items.put(dict(first, id="013", title="second parked item", keep_ref=None))
    sp = FakeSpawn([{"rc": 0, "error": None, "result": "no ruling line"}] * 10)
    t = al_loop.Tick(_tick_deps(root, tmp_path, sp))
    for _ in range(4):
        adj.post_work(t, [], [], [])
    calls = _adj_calls(sp)
    assert len(calls) == 4  # one per pass, never two in one pass
    runs = {iid: len(al_loop.Items(root).get(iid).get("adjudications", []))
            for iid in ("012", "013")}
    assert runs == {"012": 2, "013": 2}
    for _ in range(4):
        adj.post_work(t, [], [], [])
    runs = {iid: len(al_loop.Items(root).get(iid).get("adjudications", []))
            for iid in ("012", "013")}
    assert runs == {"012": adj.MAX_RUNS, "013": adj.MAX_RUNS}  # then a session
    assert len(_adj_calls(sp)) == 2 * adj.MAX_RUNS
    assert al_loop.Items(root).get("012")["state"] == "adjudicate"


@pytest.mark.git
def test_a_requeue_ruling_sends_the_kept_work_back_as_a_resolve_run(tmp_path):
    root = adjudicate_world(tmp_path)
    sp = FakeSpawn([{"rc": 0, "error": None,
                     "result": "RULING: REQUEUE\nWHY: shrink the toggle row"}])
    t = al_loop.Tick(_tick_deps(root, tmp_path, sp))
    adj.post_work(t, [], [], [])
    rec = al_loop.Items(root).get("012")
    assert rec["state"] == "merge-conflict" and rec["resolve_runs"] == 0
    assert rec["requeue"]["why"] == "shrink the toggle row"
    assert al_loop.dispatchable(rec)
    _rows, work, _skipped = al_loop.Tick(t.d).work_list()
    item = next(w for w in work if w["id"] == "012")
    assert item["kind"] == "resolve" and "shrink the toggle row" in item["prompt"]


@pytest.mark.git
def test_requeue_moves_the_keep_ref_and_requeues(tmp_path):
    root = adjudicate_world(tmp_path)
    old = al_loop.Items(root).get("012")["commit"]
    new = _fix_commit(root, old)
    t = al_loop.Tick(_deps(root))
    rc, msg = loop_merge.requeue(t, "012", commit=new, why="fixed by the session")
    assert rc == 0, msg
    rec = al_loop.Items(root).get("012")
    assert rec["commit"] == new and rec["keep_ref"] == "refs/al/keep/012"
    assert git(root, "rev-parse", "refs/al/keep/012") == new
    assert rec["state"] == "merge-conflict" and rec["resolve_runs"] == 0
    assert rec["requeue"]["commit"] == new and "verdict" not in rec


@pytest.mark.git
def test_keep_moves_only_the_ref_so_a_ruling_merges_the_fix(tmp_path):
    root = adjudicate_world(tmp_path)
    old = al_loop.Items(root).get("012")["commit"]
    new = _fix_commit(root, old)
    rc, msg = loop_merge.keep_move(al_loop.Tick(_deps(root)), "012", new)
    assert rc == 0, msg
    rec = al_loop.Items(root).get("012")
    assert rec["state"] == "adjudicate" and rec["commit"] == new
    assert git(root, "rev-parse", "refs/al/keep/012") == new
    rc, msg = _merge("012", "fix is in", deps=_deps(root), gate_dir=tmp_path / "gate")
    assert rc == 0, msg
    assert git(root, "merge-base", "--is-ancestor", new, "main") == ""


@pytest.mark.git
def test_requeue_and_keep_refuse_bad_input(tmp_path):
    root = adjudicate_world(tmp_path)
    t = al_loop.Tick(_deps(root))
    ref = git(root, "rev-parse", "refs/al/keep/012")
    assert loop_merge.requeue(t, "012", commit="no-such-rev")[0] == 2
    assert loop_merge.keep_move(t, "012", "no-such-rev")[0] == 2
    assert loop_merge.keep_move(t, "012", "")[0] == 2
    assert loop_merge.requeue(t, "999")[0] == 2
    assert loop_merge.requeue(t, "../x")[0] == 2
    rec = al_loop.Items(root).get("012")
    al_loop.Items(root).put(dict(rec, state="merged"))
    assert loop_merge.requeue(t, "012")[0] == 2
    assert git(root, "rev-parse", "refs/al/keep/012") == ref


# ---------------------------------------------------------------- LOOP-ADJ-GATE-RACE

def _dead_owner_lock(root, iid="012"):
    """The per-item lock as a killed adjudicate run leaves it."""
    lock = root / "ops" / "loop" / "control" / "adjudicate_locks" / f"{iid}.lock"
    lock.mkdir(parents=True)
    (lock / "pid").write_text("4242\n", encoding="ascii", newline="\n")
    return lock


@pytest.mark.git
def test_a_running_gate_keeps_its_folder_from_a_second_caller_and_the_tick(tmp_path):
    root = adjudicate_world(tmp_path)
    folder = tmp_path / "gate-012"  # the one fixed folder of the item
    commit = al_loop.Items(root).get("012")["commit"]
    fix = _fix_commit(root, commit)
    sp = FakeSpawn([{"rc": 0, "error": None, "result": "RULING: MERGE\nWHY: the tick's"}])
    record = root / al_loop.ITEMS_REL / "012.json"
    seen = {"gates": 0}

    def gates(cwd):
        seen["gates"] += 1
        if seen["gates"] > 1:  # a second gate on the live folder: the defect
            return False, "a second gate ran"
        before = record.read_bytes()
        seen["second"] = _merge("012", "the second caller", deps=d, gate_dir=folder)
        seen["tick"] = adj.post_work(
            al_loop.Tick(_tick_deps(root, tmp_path, sp, gates=gates)), [], [], [])
        seen["keep"] = loop_merge.keep_move(al_loop.Tick(d), "012", fix)
        seen["requeue"] = loop_merge.requeue(al_loop.Tick(d), "012")
        seen["untouched"] = record.read_bytes() == before
        seen["intact"] = (folder / "feature.txt").exists()
        return True, "gates green (1, test)"

    d = _deps(root, gates=gates)
    rc, msg = _merge("012", "the first caller", deps=d, gate_dir=folder)
    assert seen["intact"], "the live gate folder was deleted"
    assert seen["second"][0] == 2 and "already running" in seen["second"][1]
    assert _adj_calls(sp) == []
    assert seen["keep"][0] == 2 and seen["requeue"][0] == 2
    assert seen["untouched"] and seen["gates"] == 1
    assert rc == 0, msg
    rec = al_loop.Items(root).get("012")
    assert rec["state"] == "merged" and rec["ruling"]["text"] == "the first caller"
    assert not folder.exists()
    assert list((root / loop_merge.ADJ_LOCKS_REL).iterdir()) == []  # released


@pytest.mark.git
def test_a_dead_owners_lock_and_leftover_folder_are_cleared(tmp_path):
    root = adjudicate_world(tmp_path)
    lock = _dead_owner_lock(root)
    folder = tmp_path / "gate-012"
    folder.mkdir()  # half deleted: git no longer knows it as a worktree
    (folder / "left.txt").write_text("x\n", newline="\n")
    t = al_loop.Tick(_deps(root, pid_alive=lambda pid: pid != 4242))
    assert not loop_merge.item_locked(t, "012")
    assert [r["id"] for r in adj.candidates(t)] == ["012"]
    rc, msg = loop_merge.adjudicate_merge(t, "012", "ok", gate_dir=folder)
    assert rc == 0, msg
    assert al_loop.Items(root).get("012")["state"] == "merged"
    assert not lock.exists() and not folder.exists()


def test_a_reused_pid_is_not_the_locks_owner(tmp_path, monkeypatch):
    lock = _dead_owner_lock(tmp_path)
    t = al_loop.Tick(deps(tmp_path))  # pid 4242 is alive
    written = (lock / "pid").stat().st_mtime
    monkeypatch.setattr(loop_merge, "_proc_started", lambda pid: written - 5)
    assert loop_merge.item_locked(t, "012")
    with pytest.raises(t.d.watch.LockBusy):
        with loop_merge.item_lock(t, "012"):
            pass
    monkeypatch.setattr(loop_merge, "_proc_started", lambda pid: written + 3600)
    assert not loop_merge.item_locked(t, "012")
    with loop_merge.item_lock(t, "012"):
        assert (lock / "pid").read_text().strip() != "4242"
    assert not lock.exists()


@pytest.mark.git
@pytest.mark.parametrize("moved", [False, True])
def test_a_ruling_is_dropped_when_a_session_took_the_item_meanwhile(tmp_path, moved):
    """The session starts its run (or moves the commit) while the tick's
    adjudicator is still thinking."""
    root = adjudicate_world(tmp_path)
    record = root / al_loop.ITEMS_REL / "012.json"
    held, snap = [], []

    def answer(kw):
        t = al_loop.Tick(_deps(root))
        if moved:
            fix = _fix_commit(root, al_loop.Items(root).get("012")["commit"])
            assert loop_merge.keep_move(t, "012", fix)[0] == 0
        else:
            held.append(loop_merge.item_lock(t, "012"))
            held[0].__enter__()
        snap.append(record.read_bytes())
        return {"rc": 0, "error": None, "result": "RULING: MERGE\nWHY: the old commit"}

    sp = FakeSpawn([answer])
    out = adj.post_work(al_loop.Tick(_tick_deps(root, tmp_path, sp)), [], [], [])
    for cm in held:
        cm.__exit__(None, None, None)
    assert len(_adj_calls(sp)) == 1 and "ruling dropped" in out
    assert record.read_bytes() == snap[0]
    assert not (root / "feature.txt").exists()


def test_ruling_parse_takes_the_last_ruling_line():
    assert adj.parse_ruling("RULING: PARK\nx\nRULING: merge\nWHY: ok  then") == \
        ("MERGE", "ok then")
    assert adj.parse_ruling("RULING: REQUEUE") == ("REQUEUE", "")
    assert adj.parse_ruling("RULING: MAYBE\nWHY: x") == (None, "")
    assert adj.parse_ruling(None) == (None, "")


def test_cli_requeue_and_keep(monkeypatch, capsys):
    calls = []
    tick = object()
    monkeypatch.setattr(loop_merge, "_cli_tick", lambda root: tick)
    monkeypatch.setattr(loop_merge, "requeue",
                        lambda t, iid, commit=None, why="":
                        calls.append(("requeue", iid, commit, why)) or (0, f"{iid}: re-queued"))
    monkeypatch.setattr(loop_merge, "keep_move",
                        lambda t, iid, commit: calls.append(("keep", iid, commit)) or (0, "kept"))
    assert loop_merge.main(["requeue", "X1", "--commit", "abc", "--why", "fix it"]) == 0
    assert loop_merge.main(["requeue", "X1"]) == 0
    assert loop_merge.main(["keep", "X1", "--commit", "abc"]) == 0
    assert loop_merge.main(["keep", "X1"]) == 2  # no --commit
    assert loop_merge.main(["requeue"]) == 2
    assert loop_merge.main(["requeue", "X1", "--bogus", "y"]) == 2
    assert calls == [("requeue", "X1", "abc", "fix it"), ("requeue", "X1", None, ""),
                     ("keep", "X1", "abc")]
    assert "X1: re-queued" in capsys.readouterr().out


def test_cli_usage_and_dispatch(monkeypatch, capsys):
    calls = []
    tick = object()
    monkeypatch.setattr(loop_merge, "adjudicate_merge",
                        lambda t, iid, ruling, gate_dir=None:
                        calls.append((t, iid, ruling)) or (0, f"{iid}: merged"))
    monkeypatch.setattr(loop_merge, "_cli_tick", lambda root: tick)
    assert loop_merge.main(["adjudicate", "Hc25fb4", "--ruling", "ok to merge"]) == 0
    assert calls == [(tick, "Hc25fb4", "ok to merge")]
    assert "Hc25fb4: merged" in capsys.readouterr().out
    assert loop_merge.main(["adjudicate", "Hc25fb4"]) == 2  # no --ruling
    assert loop_merge.main(["adjudicate"]) == 2
    assert loop_merge.main(["adjudicate", "X", "--bogus", "y"]) == 2
    assert loop_merge.main(["bogus"]) == 2
    assert len(calls) == 1
