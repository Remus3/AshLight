"""Suite confirm - a red timing test gets a fair second look (decision 0117).

The loop's gate runs the whole suite on a machine that is also busy with
lanes, so a wall-clock test can miss its budget while the code is fine. When
only `timing` tests are red, tools/suite_run.py asks this module to run
exactly those tests again, alone and serially, PASSES times in a row on the
same tree. All passes green: the suite is green and the rescue is logged. One
red, one skip, one missing id: the suite stays red. The same budget is
asserted each time; nothing is loosened.

Only the loop asks for it (CONFIRM_ENV=1, set by tools/al_loop.py _run_gate).
CI (AL_CI=1), a release and a hand-run suite never use it.

refusal(...) names the first condition that does not hold, else None:
- every phase ended 0 or 1 and printed its count line; the red phases are
  timing phases (their tests carry the `timing` mark by selection);
- no error, crashed worker or suite-ceiling breach;
- every failed test is listed, 1 to MAX_IDS of them;
- the diff (merge-base with origin/main to the working tree, untracked files
  included) touches none of the failing test files, no shared helper under
  tests/, and none of GATE_FILES.

LEDGER_REL in the MAIN checkout holds one line per rescued test;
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


def failing_ids(results):
    """(ids, None) or (None, why) from [(phase, is timing, rc, output)]."""
    ids = []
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
        ids += [node for _, node, _ in rows]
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
    """True when the red suite is only timing tests that pass PASSES times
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
            rc, text = run(root, ids, env)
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
            f.write("".join(json.dumps({"ts": stamp, "test": i, "tree": before[:12]}) + "\n"
                            for i in ids))
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        say(f"no second look: {type(exc).__name__}")
        return False
    say(f"passed alone {PASSES} times, the red was load: {', '.join(ids)}")
    return True
