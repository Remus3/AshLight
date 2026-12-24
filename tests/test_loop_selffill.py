"""Decision 0113 (operator autonomy, adjudicator ruling 2026-12-05 Q2): the
idle self-fill of tools/loop_selffill.py. Caps, rotation, category rest,
dedupe, HALT / backoff, the 100 of 120 cut-off, the 60 of 120 share and the
nothing-open / nothing-in-flight condition. Every root is a tmp_path."""

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import al_loop  # noqa: E402
import loop_selffill as sf  # noqa: E402

from al_loopkit import ROADMAP, deps, isolate_git, make_root  # noqa: E402


@pytest.fixture(autouse=True)
def _isolated_git(monkeypatch):
    isolate_git(monkeypatch)


T0 = 1_790_000_000.0
DAY_S = 86400.0


def _day(t):
    return dt.datetime.fromtimestamp(t).strftime("%Y%m%d")


class FakeBudget:
    """A run count of our choosing; any other attribute (the kit status
    writer's window and friends) comes from the real budget when given."""

    def __init__(self, used=0, cap=120, usage_path=None, real=None):
        self.n, self.cap, self.usage_path, self.real = used, cap, usage_path, real

    def __getattr__(self, name):
        if name == "real" or self.__dict__.get("real") is None:
            raise AttributeError(name)
        return getattr(self.real, name)

    def readable(self):
        return True

    def used(self):
        return self.n


def _git(args, cwd, input=None, lock=None):
    code = 1 if args[:1] == ["config"] else 128
    return subprocess.CompletedProcess(["git", *args], code, "", "")


def _root(tmp_path, roadmap=None, loop=None):
    rm = ROADMAP.replace("- [ ] ", "- [x] ") if roadmap is None else roadmap
    return make_root(tmp_path, roadmap=rm, handoff="", local={"loop": loop or {}})


def _dive_done(root, t):
    """The idle dive already ran that day, so the self-fill is next."""
    (root / "docs" / "research" / f"0001-deep-dive-{_day(t)}.md").write_text(
        "x\n", newline="\n")


def _deps(root, now, used=0):
    d = deps(root, clock=lambda: now["t"], git=_git, self_fill=True)
    d.budget = FakeBudget(used, usage_path=root / "usage.jsonl", real=d.budget)
    return d


def _settle(root, iid, state="merged"):
    items = al_loop.Items(root)
    rec = items.get(iid)
    rec["state"] = state
    items.put(rec)


def test_idle_tick_dispatches_one_self_fill_pass(tmp_path):
    root = _root(tmp_path)
    now = {"t": T0}
    _dive_done(root, T0)
    d = _deps(root, now)
    doc = al_loop.tick(deps=d, no_push=True)
    iid = f"SF-{_day(T0)}-AUDIT"
    assert d.seen["launch"] == [iid]
    rec = al_loop.Items(root).get(iid)
    assert rec["kind"] == "self-fill" and rec["category"] == "audit"
    for words in ("exactly ONE row", "ZERO-CLICK:", "ACCEPT:", "decision 0113",
                  "Grind spot recommender", "Do NOT commit"):
        assert words in rec["prompt"], words
    assert any("idle: self-fill audit" in x for x in doc["log"])
    # in flight: no second pass while it runs
    al_loop.tick(deps=d, no_push=True)
    assert d.seen["launch"] == [iid]


def test_self_fill_route_is_sonnet():
    assert al_loop.route_kind({"kind": "self-fill"}) == "self-fill"
    assert al_loop.ROUTES["self-fill"][0] == "sonnet"


def test_no_pass_while_a_row_is_open(tmp_path):
    root = _root(tmp_path, roadmap=ROADMAP)  # open rows: they go out instead
    now = {"t": T0}
    _dive_done(root, T0)
    d = _deps(root, now)
    al_loop.tick(deps=d, no_push=True)
    assert d.seen["launch"] and not any(i.startswith("SF-") for i in d.seen["launch"])


def test_gate_nothing_open_nothing_in_flight(tmp_path):
    root = _root(tmp_path)
    b = FakeBudget(usage_path=root / "none.jsonl")
    assert sf.gate(root, b, T0, {}, [{"id": "X"}], []) == "work open or in flight"
    assert sf.gate(root, b, T0, {}, [], [{"id": "Y"}]) == "work open or in flight"
    recs = {f"SF-{_day(T0)}-AUDIT": {"id": f"SF-{_day(T0)}-AUDIT", "state": "ran"}}
    assert sf.gate(root, b, T0, recs, [], []) == "a pass is in flight"
    assert sf.gate(root, b, T0, {}, [], []) is None


def test_rotation_one_per_category_and_default_cap_of_six(tmp_path):
    root = _root(tmp_path)
    now = {"t": T0}
    _dive_done(root, T0)
    d = _deps(root, now)
    for _ in range(5):
        al_loop.tick(deps=d, no_push=True)
        _settle(root, d.seen["launch"][-1])
        now["t"] += 60  # the newest pass is told by its time
    day = _day(T0)
    assert d.seen["launch"] == [sf.item_id(day, c) for c in (
        "audit", "hardening", "ux-review", "test-gap", "code-health")]
    al_loop.tick(deps=d, no_push=True)
    _settle(root, d.seen["launch"][-1])
    assert len(d.seen["launch"]) == 6 == sf.DEFAULT_PER_DAY
    doc = al_loop.tick(deps=d, no_push=True)
    assert len(d.seen["launch"]) == 6
    assert any("6/6 passes today" in x for x in doc["log"])
    # next day: the rotation goes on after the newest pass, never research
    now["t"] = T0 + DAY_S
    _dive_done(root, now["t"])
    al_loop.tick(deps=d, no_push=True)
    assert d.seen["launch"][-1] == f"SF-{_day(now['t'])}-UPGRADE"
    assert "research" not in sf.SELF_CATEGORIES and "research" in sf.CATEGORIES


def test_operator_streams_are_categories():
    # decision 0113 amendment 2026-12-17: the six operator streams
    for c in ("research", "ux-review", "audit", "engine", "upgrade"):
        assert c in sf.CATEGORIES
    for c in sf.SELF_CATEGORIES:
        assert c in sf.BRIEFS and sf.parse_id(sf.item_id("20261217", c)) == ("20261217", c)
    assert sf.SELF_CATEGORIES[:5] == ("audit", "hardening", "ux-review", "test-gap",
                                      "code-health")


def test_per_day_cap_is_a_local_json_key(tmp_path):
    root = _root(tmp_path, loop={"selffill_max_per_day": 1})
    assert sf.per_day_cap(root) == 1
    now = {"t": T0}
    _dive_done(root, T0)
    d = _deps(root, now)
    al_loop.tick(deps=d, no_push=True)
    _settle(root, d.seen["launch"][-1])
    doc = al_loop.tick(deps=d, no_push=True)
    assert len(d.seen["launch"]) == 1
    assert any("1/1 passes today" in x for x in doc["log"])
    for bad in (-1, "3", True):
        (root / "config" / "local.json").write_text(
            json.dumps({"loop": {"selffill_max_per_day": bad}}))
        assert sf.per_day_cap(root) == sf.DEFAULT_PER_DAY


def test_every_category_once_a_day_then_none(tmp_path):
    recs = {}
    today = dt.date(2026, 12, 5)
    for c in sf.SELF_CATEGORIES:
        iid = sf.item_id("20261205", c)
        recs[iid] = {"id": iid, "state": "merged"}
    cat, why = sf.next_category(recs, today)
    assert cat is None and why == "every category ran today"


def test_three_zero_row_passes_rest_a_category_three_days():
    recs = {}
    for n, day in enumerate(("20261201", "20261202", "20261203")):
        iid = sf.item_id(day, "audit")
        recs[iid] = {"id": iid, "state": "no-change", "dispatched": f"2026-12-0{n + 1}T01"}
    assert sf.category_rest(recs, "audit", dt.date(2026, 12, 4)) == "20261206"
    assert sf.category_rest(recs, "audit", dt.date(2026, 12, 6)) is None
    cat, _ = sf.next_category(recs, dt.date(2026, 12, 4))
    assert cat == "hardening"
    # one row in the streak: no rest
    recs[sf.item_id("20261202", "audit")]["state"] = "merged"
    assert sf.category_rest(recs, "audit", dt.date(2026, 12, 4)) is None
    # two zero passes are not a streak yet
    del recs[sf.item_id("20261202", "audit")]
    assert sf.category_rest(recs, "audit", dt.date(2026, 12, 4)) is None


def test_halt_and_backoff_stop_the_pass(tmp_path):
    root = _root(tmp_path)
    now = {"t": T0}
    _dive_done(root, T0)
    d = _deps(root, now)
    (root / al_loop.HALT_REL).parent.mkdir(parents=True, exist_ok=True)
    (root / al_loop.HALT_REL).write_text("x")
    assert al_loop.tick(deps=d, no_push=True)["state"] == "halted"
    assert d.seen["launch"] == []
    (root / al_loop.HALT_REL).unlink()
    al_loop.backoff_hit(root, T0, "usage limit")
    al_loop.tick(deps=d, no_push=True)
    assert d.seen["launch"] == []
    assert sf.gate(root, FakeBudget(), T0, {}, [], [], block="backoff") == "backoff"


def test_cut_off_past_100_of_120_runs(tmp_path):
    root = _root(tmp_path)
    usage = root / "usage.jsonl"
    assert sf.gate(root, FakeBudget(100, usage_path=usage), T0, {}, [], []) is None
    assert sf.gate(root, FakeBudget(101, usage_path=usage), T0, {}, [], []) \
        == "runs 101/120 past 100"
    # scales with the tree's cap
    assert sf.gate(root, FakeBudget(51, cap=60, usage_path=usage), T0, {}, [], []) \
        == "runs 51/60 past 50"
    now = {"t": T0}
    _dive_done(root, T0)
    d = _deps(root, now, used=101)
    al_loop.tick(deps=d, no_push=True)
    assert d.seen["launch"] == []


def test_share_of_60_in_120_counts_self_fill_runs_in_24h(tmp_path):
    root = _root(tmp_path)
    usage = root / "usage.jsonl"

    def line(note, t):
        ts = dt.datetime.fromtimestamp(t).astimezone().isoformat()
        return json.dumps({"ts": ts, "note": note, "kind": "build"})

    rows = [line("SF-20261205-AUDIT", T0 - 60)] * 30
    rows += [line("lane-review-SF-20261205-AUDIT", T0 - 60)] * 29
    rows += [line("PLAIN-ROW", T0 - 60)] * 20
    rows += [line("SF-20261201-AUDIT", T0 - 2 * DAY_S)] * 10  # outside the window
    usage.write_text("\n".join(rows) + "\n")
    assert sf.selffill_runs(usage, T0) == 59
    assert sf.gate(root, FakeBudget(usage_path=usage), T0, {}, [], []) is None
    with usage.open("a") as f:
        f.write(line("lane-review-SF-20261205-AUDIT", T0 - 1) + "\n")
    assert sf.gate(root, FakeBudget(usage_path=usage), T0, {}, [], []) \
        == "self-fill share 60/60 runs in 24 h"


GOOD = ("- [ ] AUDIT-PARSE-BOUND (build) Bound the zone line parse. ZERO-CLICK: "
        "runs in the tick. ACCEPT: python -m pytest -q tests/test_x.py passes.\n")


def _wt(tmp_path, extra):
    wt = tmp_path / "wt"
    wt.mkdir()
    (wt / "ROADMAP.md").write_text(ROADMAP + extra, newline="\n")
    return wt


def test_checks_accept_one_tagged_new_row(tmp_path):
    root = _root(tmp_path, roadmap=ROADMAP)
    assert sf.selffill_checks(root, _wt(tmp_path, GOOD)) == []


def test_checks_refuse_zero_or_two_rows_and_missing_tags(tmp_path):
    root = _root(tmp_path, roadmap=ROADMAP)
    assert sf.selffill_checks(root, _wt(tmp_path, "")) == \
        ["0 new ROADMAP rows: a self-fill pass files exactly one"]
    two = GOOD + GOOD.replace("AUDIT-PARSE-BOUND", "AUDIT-OTHER").replace("zone", "trade")
    (tmp_path / "wt" / "ROADMAP.md").write_text(ROADMAP + two, newline="\n")
    assert "2 new ROADMAP rows" in sf.selffill_checks(root, tmp_path / "wt")[0]
    bare = "- [ ] AUDIT-BARE (build) Bound the trade whisper parse length.\n"
    (tmp_path / "wt" / "ROADMAP.md").write_text(ROADMAP + bare, newline="\n")
    out = sf.selffill_checks(root, tmp_path / "wt")
    assert any("no ZERO-CLICK:" in x for x in out) and any("no ACCEPT:" in x for x in out)


def test_checks_refuse_a_duplicate_of_an_open_or_archived_row(tmp_path):
    root = _root(tmp_path, roadmap=ROADMAP)
    dup = ("- [ ] GRIND-AGAIN (build) Grind spot recommender. ZERO-CLICK: tick. "
           "ACCEPT: a test.\n")
    out = sf.selffill_checks(root, _wt(tmp_path, dup))
    assert any("duplicates existing" in x for x in out)
    arch = root / "docs" / "roadmap" / "archive"
    arch.mkdir(parents=True)
    (arch / "2026-11.md").write_text(
        "- [x] OLD-ZONE (build) Bound the zone line parse. ACCEPT: x.\n", newline="\n")
    (tmp_path / "wt").rename(tmp_path / "wt-old")
    out = sf.selffill_checks(root, _wt(tmp_path, GOOD))
    assert any("duplicates existing" in x for x in out)


def test_review_extra_checks_route_self_fill(tmp_path):
    root = _root(tmp_path, roadmap=ROADMAP)
    d = deps(root, clock=lambda: T0, git=_git)
    t = al_loop.Tick(d)
    assert t.extra_checks({"kind": "self-fill"}, _wt(tmp_path, "")) == \
        ["0 new ROADMAP rows: a self-fill pass files exactly one"]


def test_commit_subject_of_a_pass():
    s = al_loop.commit_subject({"id": "SF-20261205-AUDIT", "kind": "self-fill",
                                "category": "audit"})
    assert s.startswith("docs(roadmap): idle self-fill audit row")


def test_paused_pass_of_today_goes_out_again(tmp_path):
    root = _root(tmp_path)
    now = {"t": T0}
    _dive_done(root, T0)
    d = _deps(root, now)
    al_loop.tick(deps=d, no_push=True)
    iid = d.seen["launch"][0]
    _settle(root, iid, "paused")
    al_loop.tick(deps=d, no_push=True)
    assert d.seen["launch"] == [iid, iid]


def test_tests_default_keeps_self_fill_off(tmp_path):
    """al_loopkit.deps keeps the old idle behaviour unless a test opts in."""
    root = _root(tmp_path)
    _dive_done(root, T0)
    d = deps(root, clock=lambda: T0, git=_git)
    al_loop.tick(deps=d, no_push=True)
    assert d.seen["launch"] == []
    assert al_loop.Deps.__init__.__code__.co_names.count("self_fill") >= 1
