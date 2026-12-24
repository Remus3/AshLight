"""Suite confirm - a test over a time limit gets a second look (decision 0117).

The loop's gate runs the whole suite on a machine that is also busy with
lanes, so a wall-clock test can miss its budget while the code is fine. When
every red is a proven time limit, tools/suite_run.py asks this module to run
exactly those tests again, alone and serially, PASSES times in a row on the
same tree. All passes green: the suite is green and the rescue is logged. One
red, one skip, one missing id: the suite stays red. The same budget is
asserted each time; nothing is loosened.

The `timing` mark is not enough: marked tests also check PoB numbers, verdicts
and memory. time_limit(node, text) reads the recorded reason and accepts only
- the slow-call ceiling of tests/slow_budget.py, or
- one failed statement of the test itself that TIME_LIMITS lists word for word,
  with the measured number in pytest's report.
A wrong value, a crash, a helper's failure or an unreadable reason stays red.

Only the loop's own gate asks for it (CONFIRM_ENV=1, tools/al_loop.py
_loop_gate). CI (AL_CI=1), a release, a preflight, a dependency bump and a
hand-run suite never use it.

refusal(...) names the first condition that does not hold, else None:
- every phase ended 0 or 1 and printed its count line; the red phases are
  timing phases (their tests carry the `timing` mark by selection);
- no error, crashed worker or suite-ceiling breach;
- every failed test is listed, 1 to MAX_IDS of them, each red on a time limit;
- the diff (merge-base with origin/main to the working tree, untracked files
  included) touches none of the failing test files, no shared helper under
  tests/, and none of GATE_FILES.

LEDGER_REL in the MAIN checkout holds one line per rescued test, with the
recorded reason; tools/loop_steps/gate_rescues.py shows them in every tick and
tools/watch_sources/gate_rescue.py files a row for a test rescued too often.
A ledger that cannot be written leaves the suite red. Stdlib only.
"""

import datetime as _dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import loop_gatefail

CONFIRM_ENV = "AL_SUITE_CONFIRM"
PASSES = 3
MAX_IDS = 10
PASS_TIMEOUT_S = 600
LEDGER_REL = Path("ops/loop/control/gate_rescues.jsonl")
GATE_FILES = ("pytest.ini", "tools/suite_run.py", "tools/suite_confirm.py",
              "tools/al_loop.py", "tools/loop_gatefail.py", "ops/loop/gates.txt")
GATE_DIRS = ("ops/fleet_kit/",)
_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
_COUNT_RX = re.compile(r"^[= ]*(?:\d+ \w+(?:, \d+ \w+)*|no tests ran).* in [0-9.]+s\b", re.M)
_BROKEN_RX = re.compile(r"suite ceiling; find|worker '?gw\d+'? crashed|crashed while running|"
                        r"INTERNALERROR|failed to run:")
_PASSED_RX = re.compile(r"^PASSED (\S+)\s*$", re.M)
_EXIT_RX = re.compile(r"suite_run: phase \S+ exit ")
RESCUED = "suite_confirm: passed alone"  # the start of every rescue line

# The time assertions of the timing tests: the source line that pytest marks
# with '>'. A new or reworded one is not rescued until it is listed here
# (tests/test_suite_confirm.py checks each line against its test). Never list
# a memory, count or value check, a wait or other hang guard, or an assertion
# whose budget depends on which test ran first (alone it could be wider).
_E2E = "tests/test_math_e2e_live.py::"
_PERF = "tests/test_math_perf.py::"
_BUD = "tests/test_budgets.py::"
_KEYED = "assert got[key] <= BUDGET[key], (key, got[key])"
_FIRST = 'assert took <= BUDGET["first_press_s"], took'
TIME_LIMITS = {
    _BUD + "test_parse_10k_lines_under_250ms": (
        'assert elapsed < fleet_test_guard.budget(0.25), f"{elapsed * 1000:.1f} ms"',),
    _BUD + "test_tail_1000_line_burst_under_50ms": (
        'assert elapsed < fleet_test_guard.budget(0.05), f"{elapsed * 1000:.1f} ms"',),
    _BUD + "test_resume_scan_of_full_32mb_cap_under_500ms": (
        'assert elapsed < fleet_test_guard.budget(0.5), f"{elapsed * 1000:.1f} ms"',),
    _BUD + "test_core_idle_cpu_under_1_percent_with_dashboard_and_overlay_streams": (
        'assert share < 0.01 * fleet_test_guard.load_factor(), f"{share * 100:.2f} percent"',),
    _BUD + "test_ladder_tick_200_plus_500_under_2_ms": (
        'assert med < fleet_test_guard.budget(0.002), f"{med * 1000:.3f} ms"',),
    _BUD + "test_real_loop_body_10_s_worst_case_under_half_percent": (
        "assert share < 0.005 * fleet_test_guard.load_factor() + clock.step / wall, (",),
    _BUD + "test_full_tree_frame_cost_and_ram_ceiling": (
        'assert out["whole"] < fleet_test_guard.budget(FULL_TREE_FRAME_MS / 1000) * 1000, out',
        'assert out["near"] < fleet_test_guard.budget(FULL_TREE_FRAME_MS / 1000) * 1000, out'),
    "tests/test_budget_log.py::test_sampler_cost_under_budget": (
        "assert per_row_ms < 6.0, per_row_ms", "assert idle_ms < 0.05, idle_ms"),
    "tests/test_metrics.py::test_100000_updates_under_50_ms": (
        'assert best < 0.050, f"{best * 1000:.1f} ms"',),
    "tests/test_dash_perf.py::test_dashboard_elements_task_time_and_heap": (
        'assert out["task_ms_per_push"] <= MAX_MS_PER_PUSH, out',
        'assert out["idle_ms_per_s"] <= MAX_IDLE_MS_PER_S, out'),
    "tests/test_fullstack.py::test_fullstack_calc_on_leg": (_FIRST,),
    _E2E + "test_repeat_press_uses_cached_probes": (
        _FIRST, 'assert took <= BUDGET["repeat_press_s"], took'),
    _E2E + "test_augment_stage_within_press_budget": (
        _FIRST, 'assert took <= BUDGET["press_s"], took'),
    _E2E + "test_killed_calc_falls_back_then_recovers": (
        'assert took <= BUDGET["fallback_press_s"], took',),
    _PERF + "test_cold_start_within_budget": (
        'assert got["cold_start_s"] <= BUDGET["cold_start_s"], got',),
    _PERF + "test_load_reload_and_item_within_budget": (_KEYED,),
    _PERF + "test_load_cached_tree_within_budget": (_KEYED,),
    _PERF + "test_luajit_memory_stays_under_ceiling": (
        'assert got["reload_median_s"] <= BUDGET["reload_s"], got',),
    "tests/test_tc_press_staged.py::test_first_card_and_reply_within_budget_with_a_slow_calc": (
        'assert seen["t"] < FIRST_CARD_S, seen["t"]', "assert took < REPLY_S, took"),
}
_HEAD_RX = re.compile(r"^_{3,} (.+?) _{3,}\s*$")
_CEILING_RX = re.compile(r"slow-test budget: the call took ([0-9.]+) s, "
                         r"over the ([0-9.]+) s ceiling for ")
_OVER_RX = re.compile(r"^E\s+assert (\d+(?:\.\d+)?(?:e-?\d+)? <=? \S.*)$")
_WHERE_RX = re.compile(r"^(\S+\.py):\d+: (\w+)\s*$")


def _sections(name, text):
    """The FAILURES sections of `name`, each without its captured output."""
    out, cur = [], None
    for ln in (text or "").splitlines():
        head = _HEAD_RX.match(ln)
        if head:
            cur = [] if head.group(1) == name else None
            if cur is not None:
                out.append(cur)
        elif re.match(r"^(={3,}|-{3,}) |^slow-test budget: \d+ worst", ln):
            cur = None
        elif cur is not None:
            cur.append(ln)
    return out


def time_limit(node, text):
    """What was measured when `node`'s recorded failure is a time limit, else
    None. One section, one failed statement, listed in TIME_LIMITS."""
    path, _, name = node.partition("::")
    found = _sections(name, text)
    if len(found) != 1:
        return None
    lines = [ln.rstrip() for ln in found[0] if ln.strip()]
    if not lines:
        return None
    over = _CEILING_RX.match(lines[0])
    if over:
        return f"call {over[1]} s over {over[2]} s" if len(lines) == 1 else None
    marked = [ln[1:].strip() for ln in lines if ln.startswith(">")]
    listed = TIME_LIMITS.get(f"{path}::{name.split('[', 1)[0]}", ())
    if len(marked) != 1 or marked[0] not in listed:
        return None
    if any(ln.startswith("During handling of") or ln.startswith("The above exception")
           for ln in lines):
        return None
    where = [m.groups() for m in map(_WHERE_RX.match, lines) if m]
    if [(p.replace("\\", "/"), exc) for p, exc in where] != [(path, "AssertionError")]:
        return None
    hits = [m[1] for m in map(_OVER_RX.match, lines) if m]
    return hits[0][:120] if len(hits) == 1 else None


def failing_ids(results):
    """({id: measured}, None) or (None, why) from [(phase, is timing, rc,
    output)]."""
    ids = {}
    for name, timing, rc, text in results:
        if rc not in (0, 1):
            return None, f"phase {name} ended {rc}"
        if not _COUNT_RX.search(text or ""):
            return None, f"phase {name} printed no count line"
        if _BROKEN_RX.search(text):
            return None, f"phase {name} crashed or broke the suite ceiling"
        if rc == 0:
            continue
        if not timing:
            return None, f"phase {name} is red and is not a timing phase"
        rows, complete = loop_gatefail._block(loop_gatefail.ids_block(text))
        if not rows or not complete or any(kind != "FAILED" or "::" not in node
                                           for kind, node, _ in rows):
            return None, f"phase {name} does not list every failed test"
        for _, node, _ in rows:
            measured = time_limit(node, text)
            if measured is None:
                return None, f"{node} is not red on a proven time limit"
            ids[node] = measured
    if not ids:
        return None, "no failed test"
    if len(ids) > MAX_IDS:
        return None, f"{len(ids)} failed tests"
    return ids, None


def diff_problem(ids, changed):
    """The first changed path that rules a second look out, or None."""
    files = {i.split("::", 1)[0] for i in ids}
    for path in changed:
        p = path.replace("\\", "/")
        helper = p.startswith("tests/") and not re.fullmatch(r"tests/test_\w+\.py", p)
        if p in files or helper or p in GATE_FILES or p.startswith(GATE_DIRS):
            return p
    return None


def _git(root, *args):
    r = subprocess.run(["git", *args], cwd=str(root), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120,
                       creationflags=_NO_WINDOW)
    if r.returncode != 0:
        raise OSError(f"git {args[0]} failed")
    return r.stdout


def changed_paths(root):
    """Paths the tree changes against its merge base with origin/main."""
    base = _git(root, "merge-base", "origin/main", "HEAD").strip()
    names = _git(root, "diff", "--name-only", "--no-renames", "-z", base)
    names += _git(root, "ls-files", "--others", "--exclude-standard", "-z")
    return [n for n in names.split("\0") if n]


def tree_state(root):
    """A digest of HEAD, the diff against it and the untracked files."""
    h = hashlib.sha256()
    h.update(_git(root, "rev-parse", "HEAD").encode())
    h.update(_git(root, "diff", "HEAD", "--binary").encode())
    for name in _git(root, "ls-files", "--others", "--exclude-standard", "-z").split("\0"):
        if name:
            h.update(name.encode() + b"\0" + (Path(root) / name).read_bytes())
    return h.hexdigest()


def ledger_path(root):
    """The rescue log in the MAIN checkout, also from a linked worktree."""
    common = Path(_git(root, "rev-parse", "--git-common-dir").strip())
    return (Path(root) / common).resolve().parent / LEDGER_REL


def run_once(root, ids, env):
    """(exit code, output) of one serial run of exactly these tests."""
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-rA", *ids], cwd=str(root),
                       env=env, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=PASS_TIMEOUT_S, creationflags=_NO_WINDOW)
    return r.returncode, r.stdout


def confirm(root, results, env, before, out, run=run_once, changed=changed_paths,
            state=tree_state, ledger=ledger_path, now=None):
    """True when the red suite is only time limits, in tests that pass PASSES times
    alone on the unchanged tree. `before` is tree_state() from before the
    suite. Every doubt answers False."""
    def say(text):
        print(f"suite_confirm: {text}", file=out, flush=True)

    ids, why = failing_ids(results)
    if why:
        say(f"no second look: {why}")
        return False
    if not before:
        say("no second look: the tree state before the suite is unknown")
        return False
    try:
        hit = diff_problem(ids, changed(root))
        if hit:
            say(f"no second look: the diff touches {hit}")
            return False
        for n in range(1, PASSES + 1):
            rc, text = run(root, list(ids), env)
            if rc != 0 or not set(ids) <= set(_PASSED_RX.findall(text or "")):
                say(f"still red alone (run {n} of {PASSES}): {', '.join(ids)}")
                return False
        if state(root) != before:
            say("no second look: the tree changed during the suite")
            return False
        stamp = (now or _dt.datetime.now().astimezone()).isoformat(timespec="seconds")
        path = Path(ledger(root))
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="ascii", newline="\n") as f:
            f.write("".join(json.dumps({"ts": stamp, "test": i, "tree": before[:12],
                                        "why": why}) + "\n" for i, why in ids.items()))
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        say(f"no second look: {type(exc).__name__}")
        return False
    for i in ids:  # one line each: short_tail drops whole lines and counts them
        say(f"passed alone {PASSES} times, the red was load: {i}")
    return True


def short_tail(stdout, limit):
    """GATE-TAIL-RESCUE-LINES: the verdict lines of a rescued suite's whole
    output (each phase's count and exit line), then as many rescue lines as fit
    in `limit` chars, then how many were left out. None when nothing was
    rescued. The verdict lines are never cut; LEDGER_REL names every test."""
    lines = [ln.rstrip() for ln in (stdout or "").splitlines()]
    rescued = [ln for ln in lines if ln.startswith(RESCUED)]
    if not rescued:
        return None
    verdicts = [ln for ln in lines if _COUNT_RX.match(ln) or _EXIT_RX.match(ln)]
    for n in range(len(rescued), -1, -1):
        left = len(rescued) - n
        note = [f"{RESCUED} too, ids left out here: {left}"] if left else []
        text = "\n".join(verdicts + rescued[:n] + note)
        if len(text) <= limit:
            break
    return text
