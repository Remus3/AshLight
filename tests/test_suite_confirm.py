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

ID = "tests/test_budgets.py::test_real_loop_body_10_s_worst_case_under_half_percent"
GREEN = ("parallel", False, 0, "9 passed in 1.00s\n")
NOW = dt.datetime(2026, 12, 24, 12, 0, tzinfo=dt.timezone.utc)


STMT = "assert share < 0.005 * fleet_test_guard.load_factor() + clock.step / wall, ("


def _section(node, stmt=STMT, left="0.0092", exc="AssertionError", more=""):
    """One failure as pytest prints it."""
    path, name = node.split("::", 1)
    return (f"____________ {name} ____________\n\n    def {name.split('[')[0]}():\n"
            f">       {stmt}\nE       AssertionError: a message\n"
            f"E       assert {left} < 0.005\n{more}\n"
            f"{path.replace('/', chr(92))}:445: {exc}\n")


def _red(ids=(ID,), errors=0, sections=None):
    lines = [f"FAILED {i} - AssertionError: slow" for i in ids]
    body = "".join(_section(i) for i in ids) if sections is None else sections
    return ("=========== FAILURES ===========\n" + body
            + "=========== short test summary info ===========\n" + "\n".join(lines)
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


E2E = "tests/test_math_e2e_live.py::test_augment_stage_within_press_budget"
PRESS = 'assert took <= BUDGET["press_s"], took'
ITEM = "tests/test_math_e2e_live.py::test_item_check_deltas_come_from_pob[body_upgrade]"
LEG = "tests/test_fullstack.py::test_fullstack_calc_on_leg"
CEILING = ("____________ test_real_loop_body_10_s_worst_case_under_half_percent ____________\n"
           "slow-test budget: the call took 32.10 s, over the 30.00 s ceiling for a "
           "slow-marked test; make it faster (TEST-SLOW-BUDGET)\n")


@pytest.mark.parametrize("node,section", [
    (ID, _section(ID)),
    (ID, CEILING),
    (E2E, _section(E2E, PRESS, "16.05"))])
def test_proven_time_limits_are_recognised(node, section):
    assert sc.time_limit(node, _red([node], sections=section))


@pytest.mark.parametrize("section", [
    # tonight's real case: PoB's EHP differs, in a test that carries the timing mark
    _section(E2E, 'assert best["ehp"]["old"] == pytest.approx(out["TotalEHP"], rel=1e-3)',
             "31661.47"),
    _section(E2E, 'assert result["verdict"] == verdict, (name, best)', "'downgrade'"),
    _section(E2E, PRESS, "None"),                           # no measured time
    _section(E2E, PRESS, "16.05", exc="TypeError"),
    _section(E2E, PRESS, "16.05", exc="BridgeError"),
    _section(E2E, PRESS, "16.05", more="During handling of the above exception, another"
                                       " exception occurred:\n"),
    _section(E2E, 'assert took <= BUDGET["press_s"] or broken', "16.05"),
    _section(E2E.replace("e2e_live", "other"), PRESS, "16.05"),   # raised elsewhere
    "",                                                     # no section at all
    _section(E2E, PRESS, "16.05") * 2])                     # which one is it
def test_a_wrong_value_a_crash_or_an_unknown_reason_stays_red(tmp_path, section):
    text = _red([E2E], sections=section)
    assert sc.time_limit(E2E, text) is None
    ok, made, out, led = _confirm(tmp_path, results=[GREEN, _phase(text)],
                                  runs=[(0, f"PASSED {E2E}\n")] * 3)
    assert ok is False and made == [] and not led.exists() and "time limit" in out


@pytest.mark.parametrize("node,section", [
    # alone it counts as the first press and gets 30 s instead of 12 s
    (ITEM, _section(ITEM, 'assert took <= BUDGET["first_press_s" if first else "press_s"], took',
                    "16.05")),
    # a wait that ran out can be a deadlock as well as load
    (LEG, _section(LEG, 'assert st.core.last_eval.wait(BUDGET["first_press_s"])', "False",
                   more="E        +  where False = wait(30.0)\n"))])
def test_an_order_dependent_budget_and_a_wait_get_no_second_look(node, section):
    assert sc.time_limit(node, _red([node], sections=section)) is None


def test_every_rescued_test_gets_its_own_line(tmp_path):
    text = _red([ID, E2E], sections=_section(ID) + _section(E2E, PRESS, "16.05"))
    ok, _made, out, _led = _confirm(tmp_path, results=[GREEN, _phase(text)],
                                    runs=[(0, f"PASSED {ID}\nPASSED {E2E}\n")] * 3)
    assert ok and [ln.split()[-1] for ln in out.splitlines()] == [ID, E2E]
    assert all(ln.startswith("suite_confirm: passed alone") for ln in out.splitlines())


def test_one_functional_red_beside_time_reds_stays_red(tmp_path):
    text = _red([ID, E2E], sections=_section(ID) + _section(
        E2E, 'assert best["ehp"]["old"] == pytest.approx(out["TotalEHP"], rel=1e-3)', "1.0"))
    assert _confirm(tmp_path, results=[GREEN, _phase(text)])[:2] == (False, [])


def test_the_time_limit_table_matches_the_tests_and_names_no_memory_bound():
    for key, stmts in sc.TIME_LIMITS.items():
        path, _, func = key.partition("::")
        text = (ROOT / path).read_text(encoding="utf-8")
        assert f"def {func}(" in text, key
        for stmt in stmts:
            assert stmt in text, (key, stmt)
            assert not any(w in stmt for w in ("_mb", "MB", "heap", "peak", "growth",
                                               ".wait(", " if ")), stmt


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


def test_only_the_loops_own_gate_sets_the_flag(monkeypatch, tmp_path):
    """A hand-run preflight and a dependency bump run the plain suite."""
    import al_loop
    import dependabot_reapply
    import loop_preflight
    seen = []

    def fake(argv, **kw):
        seen.append(kw["env"].get(sc.CONFIRM_ENV))
        return subprocess.CompletedProcess(argv, 0, "", "")

    (tmp_path / "ops" / "loop").mkdir(parents=True)
    (tmp_path / "ops" / "loop" / "gates.txt").write_text(
        "python tools/suite_run.py\nnpm test\n")
    monkeypatch.setenv(sc.CONFIRM_ENV, "1")  # a leftover value is not a request
    monkeypatch.setattr(al_loop.subprocess, "run", fake)
    assert al_loop.Deps(root=tmp_path).gates(tmp_path)[0] is True
    assert seen == ["1", None]
    seen.clear()
    loop_preflight.run_gates(tmp_path)
    dependabot_reapply.default_gates(tmp_path)
    assert seen == [None] * 4
    for path in (ROOT / "tools").glob("rel*.py"):
        assert sc.CONFIRM_ENV not in path.read_text(encoding="utf-8"), path.name


@pytest.mark.slow
def test_a_real_red_run_and_real_reruns(tmp_path, monkeypatch):
    """Real pytest output and real git: red once, then green alone."""
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)
    (repo / "pytest.ini").write_text("[pytest]\nmarkers =\n    timing: t\n")
    count = tmp_path / "count"
    (repo / "tests" / "test_t.py").write_text(
        "import pathlib, pytest\n\npytestmark = pytest.mark.timing\n\ndef test_t():\n"
        f"    p = pathlib.Path({str(count)!r})\n"
        "    n = int(p.read_text()) if p.exists() else 0\n"
        "    p.write_text(str(n + 1))\n    took = 9.5 if n == 0 else 0.1\n"
        "    assert took <= LIMIT, took\n\nLIMIT = 1.0\n")
    monkeypatch.setitem(sc.TIME_LIMITS, "tests/test_t.py::test_t", ("assert took <= LIMIT, took",))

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
    assert line["test"] == "tests/test_t.py::test_t" and "9.5" in line["why"]


@pytest.mark.slow
def test_a_real_wrong_value_that_passes_alone_stays_red(tmp_path):
    """A planted functional failure in a timing test: red once, green after."""
    (tmp_path / "tests").mkdir()
    count = tmp_path / "count"
    node = "tests/test_math_e2e_live.py::test_augment_stage_within_press_budget"
    (tmp_path / "tests" / "test_math_e2e_live.py").write_text(
        "import pathlib\n\ndef test_augment_stage_within_press_budget():\n"
        f"    p = pathlib.Path({str(count)!r})\n    seen = p.exists()\n"
        "    p.write_text('x')\n    ehp = 32253.27 if seen else 31661.47\n"
        "    assert ehp == 32253.27\n    took = 1.0\n"
        '    assert took <= 12.0, took\n')
    (tmp_path / "pytest.ini").write_text("[pytest]\n")

    def pytest_run(*a):
        return subprocess.run([sys.executable, "-m", "pytest", "-q", *a], cwd=tmp_path,
                              capture_output=True, text=True)

    red = pytest_run()
    assert red.returncode == 1 and pytest_run(node).returncode == 0
    out = io.StringIO()
    assert sc.confirm(tmp_path, [GREEN, _phase(red.stdout)], {}, "T", out,
                      changed=lambda _r: [], state=lambda _r: "T") is False
    assert "time limit" in out.getvalue()


def test_a_rescue_shows_in_the_tick(tmp_path):
    import al_loop
    from loop_steps import gate_rescues
    (tmp_path / "ops" / "loop").mkdir(parents=True)
    (tmp_path / "ops" / "loop" / "gates.txt").write_text("python tools/suite_run.py\n")
    said = f"suite_confirm: passed alone 3 times, the red was load: {ID}"
    ok, detail = al_loop._gates(tmp_path, run=lambda _a, _c: (0, "9 passed in 1.00s\n" + said))
    assert ok and f"{al_loop.GATE_RESCUE} {said}" in detail.splitlines()
    now = {"t": NOW.timestamp()}

    class Tick:
        root = tmp_path
        d = type("D", (), {"clock": staticmethod(lambda: now["t"])})

    assert gate_rescues.work(Tick) is None
    _ledger(tmp_path, [0.1, 1, 8])
    line = gate_rescues.work(Tick)
    assert "test_real_loop_body_10_s_worst_case_under_half_percent x2" in line


SAID = "suite_confirm: passed alone 3 times, the red was load: "


def _rescued_suite(ids):
    """(stdout, its verdict lines) of a loop suite whose red `ids` were rescued."""
    phases = [("parallel", 0, "9000 passed, 3 skipped in 140.12s\n"),
              ("timing-rest", 1, _red(ids)),
              ("timing-calc", 0, "slow-test budget: 5 worst\n" * 80 + "12 passed in 80.00s\n")]
    text = "".join(f"suite_run: phase {name} output:\n{out}suite_run: phase {name} exit {rc}\n"
                   for name, rc, out in phases)
    verdicts = ["9000 passed, 3 skipped in 140.12s", "suite_run: phase parallel exit 0",
                f"{len(ids)} failed, 3 passed in 2.00s", "suite_run: phase timing-rest exit 1",
                "12 passed in 80.00s", "suite_run: phase timing-calc exit 0"]
    return text + "".join(f"{SAID}{i}\n" for i in ids), verdicts


def test_ten_long_rescued_ids_keep_every_verdict_line_and_count_the_rest(tmp_path):
    import al_loop
    ids = [f"tests/test_math_e2e_live.py::test_{'long_name_' * 7}{i}" for i in range(10)]
    text, verdicts = _rescued_suite(ids)
    tail = al_loop.gate_tail(text, "", pytest=True)
    lines = tail.splitlines()
    assert [ln for ln in lines if ln in verdicts] == verdicts
    named = [ln for ln in lines if ln.startswith(SAID)]
    assert named == [SAID + i for i in ids[:len(named)]] and 0 < len(named) < 10
    left_out = f"suite_confirm: passed alone too, ids left out here: {10 - len(named)}"
    assert lines[-1] == left_out
    body = lines[lines.index(verdicts[0]):]
    assert len("\n".join(body)) <= al_loop.GATE_TAIL_MAX
    # the tick prints one line for each rescue line, the count line too
    (tmp_path / "ops" / "loop").mkdir(parents=True)
    (tmp_path / "ops" / "loop" / "gates.txt").write_text("python tools/suite_run.py\n")
    ok, detail = al_loop._gates(tmp_path, run=lambda _a, _c: (0, tail))
    assert ok and [ln for ln in detail.splitlines() if ln.startswith(al_loop.GATE_RESCUE)] == [
        f"{al_loop.GATE_RESCUE} {ln}" for ln in [*named, left_out]]


def test_rescued_ids_that_fit_are_all_named_with_no_count(tmp_path):
    import al_loop
    text, verdicts = _rescued_suite([ID, E2E])
    lines = al_loop.gate_tail(text, "", pytest=True).splitlines()
    assert lines[-2:] == [SAID + ID, SAID + E2E] and set(verdicts) <= set(lines)
    assert not any("left out" in ln for ln in lines)


def _ledger(root, ages, node=ID):
    p = root / gate_rescue.LEDGER_REL
    p.parent.mkdir(parents=True, exist_ok=True)
    rows = [json.dumps({"ts": (NOW - dt.timedelta(days=a)).isoformat(), "test": node})
            for a in ages]
    p.write_text("\n".join([*rows, "broken"]) + "\n")


def test_five_rescues_in_seven_days_file_one_row(tmp_path):
    assert gate_rescue.LEDGER_REL == sc.LEDGER_REL
    now, state, ctx = NOW.timestamp(), {}, {"root": str(tmp_path)}
    assert gate_rescue.check(state, now, None, ctx) == []
    _ledger(tmp_path, [0.1, 1, 2, 3, 8], E2E)  # the fifth is too old
    assert gate_rescue.check(state, now, None, ctx) == []
    _ledger(tmp_path, [0.1, 1, 2, 3, 6], E2E)
    (found,) = gate_rescue.check(state, now, None, ctx)
    assert gate_rescue.check(state, now, None, ctx) == []  # once per window
    rid, text = watch_rows.render(watch_rows.load(ROOT), found["kind"], found["tokens"],
                                  dt.date(2026, 12, 24))
    assert rid == "TIMING-RESCUE-AUGMENT-STAGE-WITHIN-PRESS-BUDGET-20261224"
    assert "BLOCKED" not in text
    assert gate_rescue.FIRST_TIME == (ID,)  # B1: at its first rescue
    _ledger(tmp_path, [0.1])
    assert len(gate_rescue.check({}, now, None, ctx)) == 1
    assert gate_rescue.check({}, now, None, {}) == []  # no root, not live: reads nothing
