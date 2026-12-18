"""UPG-LUAJIT-TOOLCHAIN-WATCH (decision 0069): the 'tc-pins' watcher source,
for the luajit and toolchain pins of config/tc_pins.json (decisions 0018,
0027).

What it reads: two GitHub API metadata requests per run, once per 24 h, only
while web_data is on (the frame never calls a gated source otherwise):
- LUAJIT_URL, the head of LuaJIT's v2.1 branch;
- WINLIBS_URL, the newest WinLibs releases (tag names, draft and prerelease
  flags). Only tags of the pinned flavour (thread model and C runtime) count;
  WinLibs publishes the other flavours beside them.
No archive, asset or file content is read.

From the tree (ctx["root"], or this checkout only when ctx["live"] is true;
with neither nothing is read or requested): config/tc_pins.json, read and
never written. This source never moves a pin.

HALT: while ctx["halted"] is true or ops/loop/control/HALT exists under the
root it makes no request.

Findings (row text from ops/loop/watch_rows/tc-pins.json, one per key for all
time):
- kind "luajitpin", key the head commit id, when it is not the pinned one;
- kind "winlibspin", key the tag, when the newest release of the pinned
  flavour is newer than the pinned tag (GCC, then MinGW-w64, then revision).

Python stdlib only; no subprocess.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

NAME = "tc-pins"
KIND_LUAJIT = "luajitpin"
KIND_WINLIBS = "winlibspin"
LUAJIT_URL = "https://api.github.com/repos/LuaJIT/LuaJIT/branches/v2.1"
WINLIBS_URL = "https://api.github.com/repos/brechtsanders/winlibs_mingw/releases?per_page=20"
PINS_REL = Path("config") / "tc_pins.json"
HALT_REL = Path("ops") / "loop" / "control" / "HALT"
DAY_S = 24 * 3600

SHA_RX = re.compile(r"[0-9a-f]{40}")
# <gcc><threads>-[<llvm>-]<mingw>-<crt>-r<n>
TAG_RX = re.compile(r"([0-9]{1,2}\.[0-9]{1,2}\.[0-9]{1,2})(posix|mcf|win32)-"
                    r"(?:[0-9]{1,2}\.[0-9]{1,2}\.[0-9]{1,2}-)?"
                    r"([0-9]{1,2}\.[0-9]{1,2}\.[0-9]{1,2})-(ucrt|msvcrt)-r([0-9]{1,3})")


def _uw():
    import upstream_watch  # the frame; on sys.path whenever a source runs
    return upstream_watch


def tag_of(tag):
    """((threads, crt), (gcc, mingw, revision)) of a WinLibs tag, else None."""
    m = TAG_RX.fullmatch(tag) if isinstance(tag, str) else None
    if not m:
        return None
    gcc, threads, mingw, crt, rev = m.groups()
    nums = tuple(tuple(int(p) for p in v.split(".")) for v in (gcc, mingw))
    return (threads, crt), nums + (int(rev),)


def _root(ctx):
    if ctx.get("root") is not None:
        return Path(ctx["root"])
    return ROOT if ctx.get("live") else None


def halted_now(root, ctx):
    if ctx.get("halted"):
        return True
    return root is not None and (Path(root) / HALT_REL).exists()


def pins_of(root):
    """(luajit commit, toolchain tag) of config/tc_pins.json, or None (no
    file). A pin of an unknown shape is a shape failure."""
    try:
        doc = json.loads((Path(root) / PINS_REL).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    try:
        sha, tag = doc["luajit"]["commit"], doc["toolchain"]["tag"]
    except (KeyError, TypeError):
        sha = tag = None
    if not (isinstance(sha, str) and SHA_RX.fullmatch(sha) and tag_of(tag)):
        raise _uw().SourceError("shape", "the luajit or toolchain pin in "
                                "config/tc_pins.json is not readable")
    return sha, tag


def _get(fetch, url):
    uw = _uw()
    status, _headers, body = fetch(url)
    if status != 200:
        raise uw.SourceError("status", f"HTTP {status} from {url}")
    try:
        return json.loads((body or b"").decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise uw.SourceError("shape", f"{url} answered no JSON") from None


def head_of(doc):
    commit = doc.get("commit") if isinstance(doc, dict) else None
    sha = commit.get("sha") if isinstance(commit, dict) else None
    if not (isinstance(sha, str) and SHA_RX.fullmatch(sha)):
        raise _uw().SourceError("shape", f"{LUAJIT_URL} answered no commit id")
    return sha


def newest_tag(doc, flavour):
    """The newest published release tag of `flavour` in a release list."""
    found = []
    for item in doc if isinstance(doc, list) else []:
        if not isinstance(item, dict) or item.get("draft") or item.get("prerelease"):
            continue
        parsed = tag_of(item.get("tag_name"))
        if parsed and parsed[0] == flavour:
            found.append((parsed[1], item["tag_name"]))
    if not found:
        raise _uw().SourceError("shape", f"{WINLIBS_URL} lists no release of the pinned flavour")
    return max(found)[1]


def check(state, now, fetch, ctx):
    ctx = ctx if isinstance(ctx, dict) else {}
    root = _root(ctx)
    if root is None or halted_now(root, ctx):
        return []
    pins = pins_of(root)
    if pins is None:
        return []
    pin_sha, pin_tag = pins
    head = head_of(_get(fetch, LUAJIT_URL))
    flavour, pin_key = tag_of(pin_tag)
    newest = newest_tag(_get(fetch, WINLIBS_URL), flavour)
    found = []
    if head != pin_sha:
        found.append({"kind": KIND_LUAJIT, "key": head,
                      "tokens": {"SHORT": head[:12].upper(), "head": head[:12],
                                 "pin": pin_sha[:12]}})
    gcc, mingw, rev = tag_of(newest)[1]
    if (gcc, mingw, rev) > pin_key:
        found.append({"kind": KIND_WINLIBS, "key": newest,
                      "tokens": {"GCC": "-".join(map(str, gcc)),
                                 "MINGW": "-".join(map(str, mingw)), "REV": str(rev),
                                 "tag": newest, "pin": pin_tag}})
    state["data"] = {"luajit_head": head, "winlibs_newest": newest}
    return found


SOURCE = {
    "name": NAME,
    "home": "loop",
    "cadence_s": DAY_S,
    "window": None,
    "needs_web_data": True,
    "hosts": ["api.github.com"],
    "urls": [],
    "purpose": "dev: watcher tc pins",
    "check": check,
}
