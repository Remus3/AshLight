"""UPG-CI-PYTHON-LINE-EOL (decision 0069 amendment 2026-12-23): the end of
life watcher for the CPython branch the workflows and releases build on.

What it reads: one public JSON file, 1 request a run, once per 24 h, purpose
'python eol watch' (truthful AshLight User-Agent, no cookie), only while
web_data is on (the frame never calls a gated source otherwise):
- CYCLE_URL, the release cycle file of python/devguide:
  {"3.11": {"status": "security", "end_of_life": "YYYY-MM", ...}, ...}; an
  ended branch carries a full YYYY-MM-DD. A year-month is read as the first
  day of that month (the earliest reading, never a late notice).
From the tree (ctx["root"], or this checkout only when ctx["live"] is true;
with neither the source reads nothing and makes no request): the python
value of config/release_toolchain.json. That file and the workflows are never
written.

HALT: while ctx["halted"] is true or ops/loop/control/HALT exists under the
root it makes no request and returns nothing.

Finding (row text from ops/loop/watch_rows/python-eol.json): kind "pythoneol"
(row PYTHON-EOL-<MAJ>-<MIN>, session only), key "eol-<MAJ>.<MIN>": the branch
ends within EOL_LEAD_D (180) days, or has ended. Queued once for all time by
the frame's seen list. The embeddable runtime of an installed copy is the
'cpython' source's work, not this one's.

Python stdlib only; no subprocess, no runtime file.
"""

import datetime as _dt
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

NAME = "python-eol"
KIND_EOL = "pythoneol"
CYCLE_URL = ("https://raw.githubusercontent.com/python/devguide/main/"
             "include/release-cycle.json")
TOOLCHAIN_REL = Path("config") / "release_toolchain.json"
HALT_REL = Path("ops") / "loop" / "control" / "HALT"

DAY_S = 24 * 3600
EOL_LEAD_D = 180

LINE_RX = re.compile(r"([0-9]{1,2})\.([0-9]{1,3})\.[0-9]{1,3}")
DATE_RX = re.compile(r"[0-9]{4}-[0-9]{2}(?:-[0-9]{2})?")


def _uw():
    import upstream_watch  # the frame; on sys.path whenever a source runs
    return upstream_watch


def _root(ctx):
    if ctx.get("root") is not None:
        return Path(ctx["root"])
    return ROOT if ctx.get("live") else None


def pin_of(root):
    """The exact python version config/release_toolchain.json names, or None
    (no readable file). A value that is not an exact X.Y.Z is a shape failure."""
    try:
        doc = json.loads((Path(root) / TOOLCHAIN_REL).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    pin = doc.get("python") if isinstance(doc, dict) else None
    if not isinstance(pin, str) or not LINE_RX.fullmatch(pin):
        raise _uw().SourceError("shape", "the python value of "
                                "config/release_toolchain.json is not an exact X.Y.Z")
    return pin


def end_of(cycle, branch):
    """The end-of-life date of `branch`; a shape failure when the release
    cycle does not name one."""
    row = cycle.get(branch)
    end = row.get("end_of_life") if isinstance(row, dict) else None
    if isinstance(end, str) and DATE_RX.fullmatch(end):
        try:
            return _dt.date.fromisoformat(end if len(end) == 10 else end + "-01")
        except ValueError:
            pass
    raise _uw().SourceError("shape", f"the release cycle names no end of life for {branch}")


def _cycle(fetch):
    uw = _uw()
    status, _headers, body = fetch(CYCLE_URL)
    if status != 200:
        raise uw.SourceError("status", f"HTTP {status} from {CYCLE_URL} (file moved?)")
    try:
        doc = json.loads((body or b"").decode("utf-8"))
    except ValueError:
        raise uw.SourceError("shape", f"{CYCLE_URL} answered no JSON") from None
    if not isinstance(doc, dict):
        raise uw.SourceError("shape", f"{CYCLE_URL} answered an unknown shape")
    return doc


def check(state, now, fetch, ctx):
    ctx = ctx if isinstance(ctx, dict) else {}
    root = _root(ctx)
    if root is None or ctx.get("halted") or (root / HALT_REL).exists():
        return []
    pin = pin_of(root)
    if pin is None:
        return []
    major, minor = LINE_RX.fullmatch(pin).groups()
    branch = f"{major}.{minor}"
    end = end_of(_cycle(fetch), branch)
    state["data"] = {"pin": pin, "eol": end.isoformat()}
    if (end - _dt.datetime.fromtimestamp(now).date()).days > EOL_LEAD_D:
        return []
    return [{"kind": KIND_EOL, "key": f"eol-{branch}",
             "tokens": {"MAJ": major, "MIN": minor, "eol": end.isoformat(), "pin": pin}}]


SOURCE = {
    "name": NAME,
    "home": "loop",
    "cadence_s": DAY_S,
    "window": None,
    "needs_web_data": True,
    "hosts": [],
    "urls": [CYCLE_URL],
    "purpose": "python eol watch",
    "check": check,
}
