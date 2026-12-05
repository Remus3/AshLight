"""AL-W49-2: count the loop's WIP gate-failure parks per failing test id.

One command: `python tools/park_causes.py` reads every commit message reachable
from any ref (`git log --all --format=%H%x00%B%x00`), counts each WIP park
commit once per failing test it names (its `gate-fail: <test id>` body lines,
written by tools/loop_review.py since AL-W49-2) and prints one line per test
id, most parks first: `<count> <test id>`. A WIP park from before AL-W49-2
names no test and is counted as `(no test id)`. `--json` prints the same
counts as a JSON object. Read-only; stdlib only."""

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARK_LINE = "gate-fail: "  # tools/loop_review.py PARK_LINE
NO_ID = "(no test id)"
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
        ids = sorted({ln[len(PARK_LINE):].strip() for ln in lines[1:]
                      if ln.startswith(PARK_LINE) and ln[len(PARK_LINE):].strip()})
        for tid in ids or [NO_ID]:
            out[tid] += 1
    return out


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
    ap.add_argument("--json", action="store_true", help="print a JSON object")
    a = ap.parse_args(argv)
    counts = count(read_messages(root))
    rows = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    if a.json:
        out.write(json.dumps(dict(rows), indent=1) + "\n")
    else:
        for tid, n in rows:
            out.write(f"{n} {tid}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
