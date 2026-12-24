#!/usr/bin/env python3
"""Hold files for one branch in ops/loop/control/wave_owned.json of the MAIN
checkout, so the loop parks any item that touches them (decision 0055).

    claim.py [--branch NAME] <repo-relative path> ...
    claim.py --renew [--branch NAME] [<path> ...]
    claim.py --release [--branch NAME] [<path> ...]

A claim belongs to a branch (default: the one checked out here). --release
drops the paths that branch claimed; with paths, only those, and also an entry
written by hand that no branch claimed. A path another branch claimed stays.
Claiming an entry written by hand also records its writer as "(hand)", who
keeps it until `--release --branch "(hand)" <path>`.

"time" moves only for a new path or --renew, which restarts the 48 h of that
branch's own claims, so a held path never keeps the file alive. A file the loop calls stale (48 h) is replaced, a claim older than that
ends at the next claim, and a missing file is started; the last release of a
file with no wave number removes it. Everything runs under the kit's watch
lock. Exit 0, or 2 on a bad path or an unreadable file (nothing changed).
"""

import argparse
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[3]
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "ops" / "fleet_kit")]

import loop_merge  # noqa: E402

HOLD_REL = loop_merge.WAVE_OWNED_REL
MAX_S = loop_merge.WAVE_HOLD_MAX_S
WAIT_S = 30.0
HAND = "(hand)"  # the unknown writer of an entry no branch recorded


def iso(now):
    return datetime.datetime.fromtimestamp(now).astimezone().isoformat(timespec="seconds")


def clean(path):
    """The path as the hold file spells it, or ValueError."""
    p = PurePosixPath(str(path).replace("\\", "/"))
    if p.is_absolute() or ":" in str(p) or ".." in p.parts or not p.parts:
        raise ValueError(f"not a repo-relative path: {path}")
    return p.as_posix()


def _read(root, now):
    """(document or None, the loop's own reading of it)."""
    seen = loop_merge.read_wave_hold(root, now)
    if seen is None:
        return None, None
    if seen["why"] == "unreadable":
        raise ValueError(f"{HOLD_REL.as_posix()} is unreadable; not replaced, it may be mid-write")
    return json.loads((Path(root) / HOLD_REL).read_text(encoding="utf-8")), seen


def _write(root, doc):
    hold = Path(root) / HOLD_REL
    if not doc.get("claims"):
        doc.pop("claims", None)
    if not doc["prefixes"] and doc.get("wave") is None:
        hold.unlink(missing_ok=True)
        return
    hold.parent.mkdir(parents=True, exist_ok=True)
    tmp = hold.with_name(f"{hold.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(doc, indent=1) + "\n", encoding="ascii", newline="\n")
    os.replace(tmp, hold)


def _drop(doc, branch, path):
    """End one recorded claim; the entry goes with its last branch."""
    claims = doc["claims"]
    claims[branch].pop(path, None)
    if not claims[branch]:
        del claims[branch]
    if any(path in held for held in claims.values()):
        return False
    if path in doc["prefixes"]:
        doc["prefixes"].remove(path)
    return True


def _new(now):
    return {"wave": None, "prefixes": [], "time": iso(now), "claims": {}}


def _expire(doc, now):
    """End each branch's claims older than 48 h; "(hand)" has no known age."""
    for name, held in list(doc["claims"].items()):
        for p, stamp in list(held.items()):
            if name != HAND and now - (loop_merge.epoch_of(stamp) or 0) > MAX_S:
                _drop(doc, name, p)


def claim(root, branch, paths, now):
    """([(path, True when it was already held)], a note or "")."""
    doc, seen = _read(root, now)
    note = ""
    if doc is None or seen["stale"]:
        if doc is not None:
            note = f"replaced a stale hold file ({seen['why']})"
        doc = _new(now)
    claims = doc.setdefault("claims", {})
    _expire(doc, now)
    rows = []
    for p in paths:
        old = bool(loop_merge.held_names([p], [h.rstrip("/") for h in doc["prefixes"]]))
        rows.append((p, old))
        if p not in doc["prefixes"]:
            doc["prefixes"].append(p)
        elif not any(p in held for held in claims.values()):
            claims.setdefault(HAND, {})[p] = iso(now)
        claims.setdefault(branch, {}).setdefault(p, iso(now))
        if not old:
            doc["time"] = iso(now)
    _write(root, doc)
    return rows, note


def renew(root, branch, paths, now):
    """Restart the 48 h of this branch's claims; (renewed, not its own)."""
    doc, seen = _read(root, now)
    mine = (doc or {}).get("claims", {}).get(branch, {})
    done = [p for p in paths or mine if p in mine]
    if done:
        if seen["stale"]:  # the loop dropped the rest already
            doc = _new(now)
            doc["prefixes"] = list(done)
        doc["claims"].setdefault(branch, {}).update(dict.fromkeys(done, iso(now)))
        _expire(doc, now)
        doc["time"] = iso(now)
        _write(root, doc)
    return done, [p for p in paths if p not in mine]


def release(root, branch, paths, now):
    """(released paths, paths that stay)."""
    doc, _ = _read(root, now)
    if doc is None:
        return [], list(paths)
    claims = doc.setdefault("claims", {})
    gone, kept = [], []
    for p in paths or list(claims.get(branch, {})):
        if p in claims.get(branch, {}):
            ok = _drop(doc, branch, p)
        else:
            ok = p in doc["prefixes"] and not any(p in held for held in claims.values())
            if ok:
                doc["prefixes"].remove(p)
        (gone if ok else kept).append(p)
    _write(root, doc)
    return gone, kept


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--branch")
    how = ap.add_mutually_exclusive_group()
    how.add_argument("--release", action="store_true")
    how.add_argument("--renew", action="store_true")
    ns = ap.parse_args(argv)
    if not (ns.paths or ns.release or ns.renew):
        ap.error("name the paths to claim")
    import fleet_headless
    import fleet_watch
    root = Path(fleet_headless.main_checkout(ROOT))
    branch = ns.branch or subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True, text=True, check=True).stdout.strip()
    end = time.monotonic() + WAIT_S
    while True:
        try:
            paths = list(dict.fromkeys(clean(a) for a in ns.paths))
            with fleet_watch.watch_lock((root / HOLD_REL).with_suffix(".lock")):
                if ns.release:
                    gone, kept = release(root, branch, paths, time.time())
                    lines = [f"released: {p}" for p in gone] + [f"stays (held by another): {p}" for p in kept]
                elif ns.renew:
                    done, other = renew(root, branch, paths, time.time())
                    lines = [f"renewed: {p}" for p in done] + [f"not yours: {p}" for p in other]
                else:
                    rows, note = claim(root, branch, paths, time.time())
                    lines = [note] if note else []
                    lines += [f"{'already held' if old else 'claimed'}: {p}" for p, old in rows]
            break
        except ValueError as exc:
            print(f"claim: {exc}", file=sys.stderr)
            return 2
        except fleet_watch.LockBusy:
            if time.monotonic() > end:
                raise
            time.sleep(0.2)
    print("\n".join(lines) or f"nothing recorded for {branch}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
