#!/usr/bin/env python3
"""Add paths to the wave hold file (ops/loop/control/wave_owned.json of the
MAIN checkout), so the loop parks any item that touches them (decision 0055).

    python .claude/skills/package/claim.py <repo-relative path> ...

Read, add and write happen under the kit's watch lock, so two agents claiming
at once never lose an entry. Existing prefixes, their order and the wave
number stay; "time" is refreshed because a hold older than 48 h is ignored.
Exit 0 with one line per path, 2 on a bad path or no hold file.
"""

import datetime
import json
import os
import sys
import time
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[3]
HOLD_REL = Path("ops") / "loop" / "control" / "wave_owned.json"
WAIT_S = 30.0


def clean(path):
    """The path as the hold file spells it, or ValueError."""
    p = PurePosixPath(str(path).replace("\\", "/"))
    if p.is_absolute() or ":" in str(p) or ".." in p.parts or not p.parts:
        raise ValueError(f"not a repo-relative path: {path}")
    return p.as_posix()


def claim(hold, paths, stamp):
    """Add paths to the hold file; [(path, True when it was already held)]."""
    raw = hold.read_text(encoding="ascii")
    doc = json.loads(raw)
    held = doc["prefixes"]
    out = []
    for p in paths:
        old = any(p == h or p.startswith(h.rstrip("/") + "/") for h in held)
        out.append((p, old))
        if not old:
            held.append(p)
    doc["time"] = stamp
    tmp = hold.with_name(f"{hold.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(doc, indent=1) + ("\n" if raw.endswith("\n") else ""),
                   encoding="ascii", newline="\n")
    os.replace(tmp, hold)
    return out


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if args else 2
    sys.path.insert(0, str(ROOT / "ops" / "fleet_kit"))
    import fleet_headless
    import fleet_watch
    hold = fleet_headless.main_checkout(ROOT) / HOLD_REL
    try:
        paths = list(dict.fromkeys(clean(a) for a in args))
        if not hold.is_file():
            raise ValueError("no hold file: the session that runs the wave writes "
                             "it (docs/plan/08-orchestration.md)")
    except ValueError as exc:
        print(f"claim: {exc}", file=sys.stderr)
        return 2
    end = time.monotonic() + WAIT_S
    while True:
        try:
            with fleet_watch.watch_lock(hold.with_suffix(".lock")):
                now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
                rows = claim(hold, paths, now)
            break
        except fleet_watch.LockBusy:
            if time.monotonic() > end:
                raise
            time.sleep(0.2)
    for p, old in rows:
        print(f"{'already held' if old else 'claimed'}: {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
