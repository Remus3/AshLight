"""tools/suite_confirm.py and tools/watch_sources/gate_rescue.py (decision
0117): a suite that is red only on timing tests turns green when those tests
pass alone 3 times on the unchanged tree; every doubt keeps it red; a test
rescued 5 times in 7 days becomes a row."""

import datetime as dt
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import suite_confirm as sc  # noqa: E402
import suite_run  # noqa: E402
import watch_rows  # noqa: E402
from watch_sources import gate_rescue  # noqa: E402

ID = "tests/test_budgets.py::test_real_loop_body"
GREEN = ("parallel", False, 0, "9 passed in 1.00s\n")
NOW = dt.datetime(2026, 12, 24, 12, 0, tzinfo=dt.timezone.utc)


def _red(ids=(ID,), errors=0):
    lines = [f"FAILED {i} - AssertionError: slow" for i in ids]
    return ("=========== short test summary info ===========\n" + "\n".join(lines)
            + f"\n{len(ids)} failed, 3 passed{f', {errors} error' if errors else ''} in 2.00s\n")


def _phase(text, rc=1, name="timing-rest", timing=True):
    return (name, timing, rc, text)


def _confirm(tmp_path, results=None, runs=None, changed=(), states=("T",), before="T"):
    """(verdict, runs made, output, ledger path) with every seam faked."""
    runs = list(runs or [(0, f"PASSED {ID}\n")] * 3)
    made, states = [], list(states)
    led = tmp_path / "control" / "rescues.jsonl"
    out = io.StringIO()

    def run(_root, ids, _env):
        made.append(list(ids))
        return runs[len(made) - 1]

    ok = sc.confirm(tmp_path, results or [GREEN, _phase(_red())], {}, before, out, run=run,
                    changed=lambda _r: list(changed), state=lambda _r: states[0],
                    ledger=lambda _r: led, now=NOW)
    return ok, made, out.getvalue(), led


def test_a_timing_only_red_that_passes_alone_three_times_is_green_and_logged(tmp_path):
    ok, made, out, led = _confirm(tmp_path)
    assert ok is True and made == [[ID]] * 3
    assert "the red was load" in out
    assert [json.loads(x)["test"] for x in led.read_text().splitlines()] == [ID]


@pytest.mark.parametrize("runs", [
    [(1, "")], [(0, f"PASSED {ID}\n"), (1, "")],
    [(0, f"PASSED {ID}\n")] * 2 + [(1, "")],
    [(0, f"SKIPPED [1] {ID}\n")], [(0, "")]])
def test_one_red_skipped_or_missing_run_keeps_the_suite_red(tmp_path, runs):
    ok, made, _out, led = _confirm(tmp_path, runs=runs)
    assert ok is False and len(made) == len(runs) and not led.exists()


@pytest.mark.parametrize("results", [
    [GREEN],                                                    # nothing failed
    [_phase(_red(), name="parallel", timing=False)],            # a functional red
    [_phase(_red(), name="parallel", timing=False), _phase(_red())],
    [GREEN, _phase(_red(), rc=2)],                              # interrupted
    [GREEN, _phase(_red(), rc=3221225477)],                     # crashed
    [GREEN, _phase("no summary\n")],                            # no count line
    [("parallel", False, 0, "cut off"), _phase(_red())],
    [GREEN, _phase(_red(errors=1))],                            # an error too
    [GREEN, _phase(_red().replace("FAILED ", "ERROR "))],
    [GREEN, _phase(_red().replace("1 failed", "2 failed"))],    # one not listed
    [GREEN, _phase(_red([f"tests/test_a.py::t{i}" for i in range(11)]))],
    [GREEN, _phase("this full run took 300 s, over the 260 s suite ceiling; find the"
                   " slow tests below\n" + _red())],
    [GREEN, _phase("worker 'gw3' crashed while running x\n" + _red())]])
def test_every_other_red_gets_no_second_look(tmp_path, results):
    ok, made, out, led = _confirm(tmp_path, results=results)
    assert ok is False and made == [] and not led.exists() and "no second look" in out


@pytest.mark.parametrize("path", [
    "tests/test_budgets.py", "tests/conftest.py", "tests/slow_budget.py",
    "tests/fixtures/x.json", "pytest.ini", "tools/suite_run.py", "tools/suite_confirm.py",
    "tools/al_loop.py", "tools/loop_gatefail.py", "ops/loop/gates.txt",
    "ops/fleet_kit/fleet_suite_gate.py"])
def test_a_diff_that_touches_the_test_or_the_gate_gets_no_second_look(tmp_path, path):
    ok, made, out, _ = _confirm(tmp_path, changed=["server/al/core.py", path])
    assert ok is False and made == [] and path in out


def test_a_diff_elsewhere_does_not_block_it(tmp_path):
    assert _confirm(tmp_path, changed=["server/al/core.py", "tests/test_other.py"])[0]


def test_a_changed_or_unknown_tree_stays_red(tmp_path):
    ok, _made, _out, led = _confirm(tmp_path, states=("OTHER",))
    assert ok is False and not led.exists()
    ok, made, _out, _ = _confirm(tmp_path, before=None)
    assert ok is False and made == []


def test_an_unwritable_log_stays_red(tmp_path):
    (tmp_path / "control").write_text("a file, not a folder")
    assert _confirm(tmp_path)[0] is False


def _suite(monkeypatch, tmp_path, env):
    """suite_run.run with a red timing phase; (exit code, confirm calls)."""
    calls = []
    monkeypatch.setattr(suite_run, "_tree_state", lambda: "T")
    monkeypatch.setattr(sc, "confirm", lambda *a, **k: calls.append(a) or True)

    def runner(argv, env_, out=None):
        assert sc.CONFIRM_ENV not in env_  # a test's own suite never inherits it
        timing = "timing" in argv
        print(_red() if timing else "9 passed in 1.00s", file=out or io.StringIO())
        return int(timing)

    rc = suite_run.run({suite_run.SLOT_ENV: "1", **env}, runner=runner, xdist=False,
                       out=io.StringIO(), raise_io=lambda: [])
    return rc, calls


def test_only_the_loop_gate_asks_for_a_second_look(monkeypatch, tmp_path):
    rc, calls = _suite(monkeypatch, tmp_path, {sc.CONFIRM_ENV: "1"})
    assert rc == 0 and len(calls) == 1
    kept = calls[0][1]
    assert [k[2] for k in kept][0] == 0 and all(k[3] for k in kept)
    assert {suite_run.T0_ENV, suite_run.FIRST_ENV}.isdisjoint(calls[0][2])
    assert _suite(monkeypatch, tmp_path, {}) == (1, [])
    assert _suite(monkeypatch, tmp_path, {sc.CONFIRM_ENV: "1", "AL_CI": "1"}) == (1, [])


def test_the_loop_gate_sets_the_flag_and_a_release_never_does(monkeypatch):
    import al_loop
    seen = []

    def fake(argv, **kw):
        seen.append(kw["env"].get(sc.CONFIRM_ENV))
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.delenv(sc.CONFIRM_ENV, raising=False)
    monkeypatch.setattr(al_loop.subprocess, "run", fake)
    al_loop._run_gate(["python", "tools/suite_run.py"], ROOT)
    al_loop._run_gate(["npm", "test"], ROOT)
    assert seen == ["1", None]
    for path in (ROOT / "tools").glob("rel*.py"):
        assert sc.CONFIRM_ENV not in path.read_text(encoding="utf-8"), path.name


@pytest.mark.slow
def test_a_real_red_run_and_real_reruns(tmp_path):
    """Real pytest output and real git: red once, then green alone."""
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)
    (repo / "pytest.ini").write_text("[pytest]\nmarkers =\n    timing: t\n")
    count = tmp_path / "count"
    (repo / "tests" / "test_t.py").write_text(
        "import pathlib, pytest\n\npytestmark = pytest.mark.timing\n\ndef test_t():\n"
        f"    p = pathlib.Path({str(count)!r})\n"
        "    n = int(p.read_text()) if p.exists() else 0\n"
        "    p.write_text(str(n + 1))\n    assert n > 0, 'late'\n")

    def git(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t",
                        *a], cwd=repo, check=True, capture_output=True)

    git("init", "-q")
    (repo / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
    git("add", "-A")
    git("commit", "-q", "-m", "t")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    (repo / "app.py").write_text("x = 1\n")
    before = sc.tree_state(repo)
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-m", "timing"], cwd=repo,
                       capture_output=True, text=True)
    assert r.returncode == 1, r.stdout
    out = io.StringIO()
    import os
    ok = sc.confirm(repo, [GREEN, _phase(r.stdout)], dict(os.environ), before, out)
    assert ok is True, out.getvalue()
    assert count.read_text() == "4"
    line = json.loads((repo / sc.LEDGER_REL).read_text())
    assert line["test"] == "tests/test_t.py::test_t"


def _ledger(root, ages):
    p = root / gate_rescue.LEDGER_REL
    p.parent.mkdir(parents=True, exist_ok=True)
    rows = [json.dumps({"ts": (NOW - dt.timedelta(days=a)).isoformat(), "test": ID})
            for a in ages]
    p.write_text("\n".join([*rows, "broken"]) + "\n")


def test_five_rescues_in_seven_days_file_one_row(tmp_path):
    assert gate_rescue.LEDGER_REL == sc.LEDGER_REL
    now, state, ctx = NOW.timestamp(), {}, {"root": str(tmp_path)}
    assert gate_rescue.check(state, now, None, ctx) == []
    _ledger(tmp_path, [0.1, 1, 2, 3, 8])  # the fifth is too old
    assert gate_rescue.check(state, now, None, ctx) == []
    _ledger(tmp_path, [0.1, 1, 2, 3, 6])
    (found,) = gate_rescue.check(state, now, None, ctx)
    assert gate_rescue.check(state, now, None, ctx) == []  # once per window
    rid, text = watch_rows.render(watch_rows.load(ROOT), found["kind"], found["tokens"],
                                  dt.date(2026, 12, 24))
    assert rid == "TIMING-RESCUE-REAL-LOOP-BODY-20261224" and "BLOCKED" not in text
    assert gate_rescue.check({}, now, None, {}) == []  # no root, not live: reads nothing
