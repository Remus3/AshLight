"""UPG-NODE-CI-PIN-WATCH (decisions 0069 amendment 2026-12-19): the Node
release watcher for the exact node-version the workflows set.

What it reads: two public JSON files, 2 requests a run, once per 24 h,
purpose 'node watch' (truthful AshLight User-Agent, no cookie), only while
web_data is on (the frame never calls a gated source otherwise):
- INDEX_URL, the Node release index: [{"version": "v22.13.1", ...}, ...];
- SCHEDULE_URL, the nodejs/Release schedule:
  {"v22": {"start": "YYYY-MM-DD", "end": "YYYY-MM-DD", ...}, ...}.
From the tree (ctx["root"], or this checkout only when ctx["live"] is true;
with neither the source reads nothing and makes no request): the exact
X.Y.Z node-version values of .github/workflows/*.yml (the oldest one is the
pin; a floating value such as "24" is not a pin). The workflows are read,
never written.

HALT: while ctx["halted"] is true or ops/loop/control/HALT exists under the
root it makes no request and returns nothing.

Findings (row text from ops/loop/watch_rows/node.json):
- kind "nodebump" (row NODE-<MAJ>-<MIN>-<PAT>), key the version: the newest
  release of the pinned major that is newer than the pin.
- kind "nodeeol" (row NODE-EOL-<MAJ>), key "eol-<MAJ>": the pinned major
  ends within EOL_LEAD_D (90) days, or has ended.
Both are queued once for all time by the frame's seen list.

Python stdlib only; no subprocess, no runtime file.
"""

import datetime as _dt
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

NAME = "node"
KIND_BUMP = "nodebump"
KIND_EOL = "nodeeol"
INDEX_URL = "https://nodejs.org/dist/index.json"
SCHEDULE_URL = "https://raw.githubusercontent.com/nodejs/Release/main/schedule.json"
WORKFLOWS_REL = Path(".github") / "workflows"
HALT_REL = Path("ops") / "loop" / "control" / "HALT"

DAY_S = 24 * 3600
EOL_LEAD_D = 90

PIN_RX = re.compile(r"""(?m)^\s*node-version:\s*["']?([0-9]{1,3}\.[0-9]{1,4}\.[0-9]{1,4})["']?\s*(?:#.*)?$""")
RELEASE_RX = re.compile(r"v([0-9]{1,3}\.[0-9]{1,4}\.[0-9]{1,4})")
DATE_RX = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _uw():
    import upstream_watch  # the frame; on sys.path whenever a source runs
    return upstream_watch


def vtuple(text):
    return tuple(int(p) for p in text.split("."))


def _root(ctx):
    if ctx.get("root") is not None:
        return Path(ctx["root"])
    return ROOT if ctx.get("live") else None


def pin_of(root):
    """The oldest exact node-version any workflow sets, or None."""
    pins = []
    for path in sorted((Path(root) / WORKFLOWS_REL).glob("*.yml")):
        try:
            pins += PIN_RX.findall(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
    return min(pins, key=vtuple) if pins else None


def _get(fetch, url, kind):
    uw = _uw()
    status, _headers, body = fetch(url)
    if status != 200:
        raise uw.SourceError("status", f"HTTP {status} from {url} (endpoint moved?)")
    try:
        doc = json.loads((body or b"").decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise uw.SourceError("shape", f"{url} answered no JSON") from None
    if not isinstance(doc, kind):
        raise uw.SourceError("shape", f"{url} answered an unknown shape")
    return doc


def releases_of(index, major):
    """The exact versions of `major` the release index names."""
    out = []
    for item in index:
        ver = item.get("version") if isinstance(item, dict) else None
        m = RELEASE_RX.fullmatch(ver) if isinstance(ver, str) else None
        if m and vtuple(m.group(1))[0] == major:
            out.append(m.group(1))
    return out


def end_of(schedule, major):
    """The end-of-life date of `major` in the schedule; a shape failure when
    the schedule does not name one."""
    row = schedule.get(f"v{major}")
    end = row.get("end") if isinstance(row, dict) else None
    if isinstance(end, str) and DATE_RX.fullmatch(end):
        try:
            return _dt.date.fromisoformat(end)
        except ValueError:
            pass
    raise _uw().SourceError("shape", f"the schedule names no end date for v{major}")


def check(state, now, fetch, ctx):
    ctx = ctx if isinstance(ctx, dict) else {}
    root = _root(ctx)
    if root is None or ctx.get("halted") or (root / HALT_REL).exists():
        return []
    pin = pin_of(root)
    if pin is None:
        return []
    major = vtuple(pin)[0]
    have = releases_of(_get(fetch, INDEX_URL, list), major)
    if not have:
        raise _uw().SourceError("shape", f"the release index names no v{major} release")
    end = end_of(_get(fetch, SCHEDULE_URL, dict), major)
    found = []
    newest = max(have, key=vtuple)
    if vtuple(newest) > vtuple(pin):
        maj, mnr, pat = vtuple(newest)
        found.append({"kind": KIND_BUMP, "key": newest,
                      "tokens": {"MAJ": str(maj), "MIN": str(mnr), "PAT": str(pat),
                                 "version": newest, "pin": pin}})
    today = _dt.datetime.fromtimestamp(now).date()
    if (end - today).days <= EOL_LEAD_D:
        found.append({"kind": KIND_EOL, "key": f"eol-{major}",
                      "tokens": {"MAJ": str(major), "eol": end.isoformat(), "pin": pin}})
    state["data"] = {"pin": pin, "newest": newest, "eol": end.isoformat()}
    return found


SOURCE = {
    "name": NAME,
    "home": "loop",
    "cadence_s": DAY_S,
    "window": None,
    "needs_web_data": True,
    "hosts": [],
    "urls": [INDEX_URL, SCHEDULE_URL],
    "purpose": "node watch",
    "check": check,
}
