"""AL-W49-2: count the loop's WIP gate-failure parks per failing test id.

One command: `python tools/park_causes.py` reads every commit message reachable
from any ref (`git log --all --format=%H%x00%B%x00`), counts each WIP park
commit once per failing test it names (its `gate-fail: <test id>` body lines,
written by tools/loop_review.py since AL-W49-2) and prints one line per test
id, most parks first: `<count> <test id>`. A WIP park from before AL-W49-2
names no test and is counted as `(no test id)`. `--json` prints the same
counts as a JSON object.

LOOP-PARK-CAUSES-ROW: `python tools/park_causes.py rows [--json]` groups the
same parks per ROADMAP row (the commit's `loop item: <id>` line, else its
`(plan-<id>)` scope): one line per row, most parked first,
`<parks> <row id>: <test id> [xN], ...`, so one row parking on three tests
reads as one row, not three unrelated causes. Park commits, not item records,
are the source: a record keeps only its latest park (gate_foreign is reset
each review). Read-only; stdlib only."""

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from loop_load import strip_load  # noqa: E402

PARK_LINE = "gate-fail: "  # tools/loop_review.py PARK_LINE
NO_ID = "(no test id)"
NO_ROW = "(no row id)"
ITEM_LINE = "loop item: "  # tools/loop_review.py commit body line
_SCOPE_RX = re.compile(r"^\w+\(plan-([^)\s]+)\)")
_OLD_MARK = "gate failure outside the lane diff"


def is_park(subject):
    """True for a WIP subject of a foreign gate-failure park, old or new."""
    return "WIP (" in subject and ("WIP (gate-fail " in subject or _OLD_MARK in subject)


def count(messages):
    """Counter of test id -> parks over the given commit messages."""
    out = Counter()
    for msg in messages:
        lines = (msg or "").strip("\n").splitlines()
        if not lines or not is_park(lines[0]):
            continue
        for tid in _park_ids(lines) or [NO_ID]:
            out[tid] += 1
    return out


def _park_ids(lines):
    # W51-AL-4: a line may end in the gate's load figure, never part of the id
    return sorted({strip_load(ln[len(PARK_LINE):].strip()) for ln in lines[1:]
                   if ln.startswith(PARK_LINE) and ln[len(PARK_LINE):].strip()})


def _row_of(lines):
    """The ROADMAP row (loop item id) a park commit belongs to: its
    `loop item: <id>` body line (tools/loop_review.py), else the subject's
    `(plan-<id>)` scope, else None."""
    for ln in reversed(lines[1:]):
        if ln.startswith(ITEM_LINE) and ln[len(ITEM_LINE):].strip():
            return ln[len(ITEM_LINE):].strip()
    m = _SCOPE_RX.match(lines[0])
    return m.group(1) if m else None


def by_row(messages):
    """LOOP-PARK-CAUSES-ROW: {row id: {"parks": n, "tests": {test id: n}}}
    over the given commit messages; a park naming no test counts NO_ID."""
    out = {}
    for msg in messages:
        lines = (msg or "").strip("\n").splitlines()
        if not lines or not is_park(lines[0]):
            continue
        row = _row_of(lines) or NO_ROW
        ent = out.setdefault(row, {"parks": 0, "tests": Counter()})
        ent["parks"] += 1
        for tid in _park_ids(lines) or [NO_ID]:
            ent["tests"][tid] += 1
    return {r: {"parks": e["parks"], "tests": dict(_most_first(e["tests"].items()))}
            for r, e in out.items()}


def _most_first(pairs):
    return sorted(pairs, key=lambda kv: (-kv[1], kv[0]))


def row_order(rows):
    """[(row id, entry)] most parked first, ties by row id."""
    return sorted(rows.items(), key=lambda kv: (-kv[1]["parks"], kv[0]))


def row_line(row, ent):
    """`<parks> <row>: <test> [xN], ...` (one line of the rows view)."""
    tests = ", ".join(t if n == 1 else f"{t} x{n}" for t, n in ent["tests"].items())
    return f"{ent['parks']} {row}: {tests}"


def read_messages(root):
    """Every commit message reachable from any ref, each commit once."""
    r = subprocess.run(["git", "log", "--all", "--format=%H%x00%B%x00"], cwd=root,
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       check=False)
    if r.returncode != 0:
        raise SystemExit(f"git log failed: {r.stderr.strip()}")
    parts = r.stdout.split("\x00")
    return [parts[i + 1] for i in range(0, len(parts) - 1, 2)]


def main(argv=None, root=ROOT, out=sys.stdout):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("view", nargs="?", choices=("tests", "rows"), default="tests",
                    help="tests: parks per test id (default); rows: per ROADMAP row")
    ap.add_argument("--json", action="store_true", help="print a JSON object")
    a = ap.parse_args(argv)
    if a.view == "rows":
        ordered = row_order(by_row(read_messages(root)))
        if a.json:
            out.write(json.dumps(dict(ordered), indent=1) + "\n")
        else:
            for row, ent in ordered:
                out.write(row_line(row, ent) + "\n")
        return 0
    rows = _most_first(count(read_messages(root)).items())
    if a.json:
        out.write(json.dumps(dict(rows), indent=1) + "\n")
    else:
        for tid, n in rows:
            out.write(f"{n} {tid}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
