"""W51-AL-4: the CPU busy share read while a gate runs sits on the red
verdict's first line, beside every gate-fail line and in the item record."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import al_loop  # noqa: E402
import loop_gatefail  # noqa: E402
import loop_load  # noqa: E402
import park_causes  # noqa: E402

from al_loopkit import FakeSpawn, deps, git, git_world, isolate_git, real_git  # noqa: E402

LOAD = "(cpu 62% avg, 98% peak)"
RED = ("python tools/suite_run.py rc=1 " + LOAD + "\n"
       "FAILED tests/test_budgets.py::test_b1 - slow\n"
       "1 failed, 9 passed in 1.23s\n")


@pytest.fixture(autouse=True)
def _isolated_git(monkeypatch):
    isolate_git(monkeypatch)


class FixedMeter:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def text(self):
        return LOAD


def _meter(readings, seconds):
    it, clock = iter(readings), iter([0.0, seconds])
    return loop_load.LoadMeter(times=lambda: next(it), clock=lambda: next(clock), sample_s=3600)


def test_meter_gives_the_average_and_the_busiest_slice():
    with _meter([(0, 0), (90, 100), (100, 200), (110, 300)], 9.0) as m:
        m.sample()  # 10 percent
        m.sample()  # 90 percent
    assert m.text() == "(cpu 63% avg, 90% peak)"


def test_meter_has_no_figure_when_short_or_unreadable():
    with _meter([(0, 0)], 0.2) as m:
        pass
    assert m.text() == ""
    with _meter([None], 9.0) as m:
        pass
    assert m.text() == ""

    def broken():
        raise OSError("no counters")

    with loop_load.LoadMeter(times=broken) as m:
        pass
    assert m.text() == ""


def test_kit_reader_gives_machine_counters_or_nothing():
    got = loop_load._kit_times()()
    assert got is None or (len(got) == 2 and 0 <= got[0] <= got[1])


def test_red_gate_detail_carries_the_load_and_the_cache_keeps_it(tmp_path):
    d = tmp_path / "ops" / "loop"
    d.mkdir(parents=True)
    (d / "gates.txt").write_text("python -m pytest -q\n", newline="\n")
    tail = "FAILED tests/test_budgets.py::test_b1\n1 failed, 9 passed in 1.23s"
    ok, detail = al_loop._gates(tmp_path, run=lambda argv, cwd: (1, tail), meter=FixedMeter)
    assert not ok and detail == f"python -m pytest -q rc=1 {LOAD}\n{tail}"
    assert loop_load.load_of(detail) == LOAD
    assert loop_load.load_of(loop_gatefail.keep_ids(detail, 300)) == LOAD
    # a long verdict with an ids block keeps its first line in the cache too
    long = f"x rc=1 {LOAD}\nAL-GATE-IDS complete=1 failed=1 errors=0 listed=1\n" \
           "AL-ID FAILED tests/t.py::t\n" + "y" * 900 + "\n1 failed in 1.00s"
    assert loop_load.load_of(loop_gatefail.keep_ids(long, 300)) == LOAD
    assert loop_gatefail.foreign_only(detail, set(["a.py"])) == ["tests/test_budgets.py::test_b1"]
    assert loop_load.load_of("python -m pytest -q rc=1\n1 failed") == ""


def _tick(root, **kw):
    busy = [dict(index=i, state="RUNNING", lane=n)
            for i, n in enumerate(("build", "data", "review"))]
    al_loop.tick(deps=deps(root, spawn=FakeSpawn(), git=real_git,
                           lane_state=lambda: busy, **kw), no_push=True)
    rec = al_loop.Items(root).get("012")
    return rec, git(root, "log", "-1", "--format=%B", rec["commit"])


@pytest.mark.git
def test_parked_timing_red_shows_the_load_beside_the_gate_fail_line(tmp_path):
    root, _ = git_world(tmp_path)
    rec, body = _tick(root, gates=lambda cwd: (False, RED), main_reds=lambda ids: set(ids))
    assert rec["state"] == "adjudicate" and rec["gate_load"] == LOAD
    assert f"gate-fail: tests/test_budgets.py::test_b1 {LOAD}\n" in body
    # the count per test id never splits on the figure
    assert park_causes.count([body]) == dict([("tests/test_budgets.py::test_b1", 1)])


@pytest.mark.git
def test_failed_red_without_a_gate_fail_line_still_shows_the_load(tmp_path):
    root, _ = git_world(tmp_path)
    items = al_loop.Items(root)
    items.put(dict(items.get("012"), rounds=al_loop.MAX_ROUNDS))
    rec, body = _tick(root, gates=lambda cwd: (False, f"npm test rc=1 {LOAD}\nnot ok 1"))
    assert rec["state"] == "failed" and rec["gate_load"] == LOAD
    assert f"gate-load: {LOAD}" in body and "gate-fail: " not in body
