#!/usr/bin/env python3
"""CI runtime leg - the ungated tests under the installed copy's CPython.

REL-CI-RUNTIME-LEG (research 0066 G1, adjudicator ruling 2026-11-29: ALLOW).
Installed copies run the embeddable CPython pinned in config/runtime_pins.json
(3.14); CI and the checkout run 3.11. This tool lets ci.yml's test-runtime job
run the ungated test subset under that exact interpreter.

    ci_runtime_leg.py fetch --dest DIR --deps DIR
        (run under the job's setup-python interpreter) fetch the pinned zip
        from www.python.org only, size and SHA-256 checked before unpacking
        (server/al/pinfetch.ensure_runtime, the installer's own fetch), then
        add the dev-requirements folder to the runtime's ._pth so the embed
        finds pytest, and turn site on with a path0 hook (al_ci_path0) so a
        child python gets a plain interpreter's sys.path head (script
        folder / cwd, PYTHONPATH) instead of the checkout (CI-TEST-RUNTIME-RED).
    ci_runtime_leg.py run [--list]
        (run with DIR/python.exe) refuse unless this interpreter is the
        pinned version and an embeddable one (a ._pth beside it), then run
        pytest -q -m "not calc" over test_select's ungated files of the whole
        tree (every test file that is not timing-marked, not always-gated and
        not calc-only). --list prints the files and runs nothing.

The ._pth edit is CI-only test plumbing: an installed copy keeps the
publisher's ._pth (decision 0063). Stdlib only; one host; AshLight
User-Agent; no cookie, no secret; nothing is written outside --dest.
"""

import argparse
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# under the embed's ._pth neither the script folder nor the cwd is on sys.path
for _p in (str(ROOT), str(ROOT / "tools")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

FETCH_HOSTS = ("www.python.org",)
PURPOSE = "ci: python runtime download"
PYTEST_MARK = "not calc"


class LegError(Exception):
    """The runtime leg cannot go on: refused with the reason."""


def load_pin(config_dir=None):
    """The checked CPython pin; a url off FETCH_HOSTS is refused (PinError)."""
    from server.al import pinfetch, webfetch
    pin = pinfetch.load_runtime_pin("python", "x64", config_dir=config_dir)
    try:
        webfetch.check_url(pin["url"], FETCH_HOSTS)
    except webfetch.UrlNotAllowed as e:
        raise pinfetch.PinError(f"python: CI fetches only from {FETCH_HOSTS[0]}") from e
    return pin


def python_org_fetch():
    """fetch(url, max_bytes) over www.python.org only (every redirect hop
    checked), with the AshLight User-Agent."""
    from server.al import pinfetch

    def fetch(url, max_bytes):
        return pinfetch.http_stream(url, max_bytes, FETCH_HOSTS, PURPOSE)
    return fetch


def fetch_runtime(pin, dest, fetch=None):
    """Fetch, hash-check and unpack the pinned zip into dest; return dest."""
    from server.al import pinfetch
    return pinfetch.ensure_runtime("python", pin, dest, fetch=fetch or python_org_fetch())


def _pth(dest):
    found = sorted(Path(dest).glob("python*._pth"))
    if len(found) != 1:
        raise LegError(f"expected one ._pth file in the runtime, found {len(found)}")
    return found[0]


def wire_pth(dest, paths):
    """Append each absolute path to the runtime's ._pth once (idempotent)."""
    pth = _pth(dest)
    text = pth.read_text("ascii")
    have = {l.strip() for l in text.split("\n")}
    add = [str(Path(p).resolve()) for p in paths]
    add = [p for p in add if p not in have]
    if add:
        if not text.endswith("\n"):
            text += "\n"
        text += "".join(p + "\n" for p in add)
        pth.write_bytes(text.encode("ascii"))
    return pth


# CI-TEST-RUNTIME-RED: a ._pth puts the embed in isolated mode (safe_path,
# PYTHONPATH ignored), so a child python started by a test lost its script
# folder / cwd and imported the checkout (once wired into the ._pth) instead
# of its own copy. This hook, run by site from a .pth beside the ._pth,
# rebuilds what a plain interpreter puts in front of the stdlib: path0
# ('' for -c, the cwd for -m, the script's folder), then PYTHONPATH.
PATH0_MODULE = "al_ci_path0"
PATH0_SRC = '''"""AshLight CI runtime leg only (tools/ci_runtime_leg.py): restore a
plain interpreter's sys.path head under the embed's ._pth."""
import os
import sys


def entries(argv, cwd, environ):
    first = argv[0] if argv else ""
    if first in ("", "-c"):
        head = [""]
    elif first == "-m":
        head = [cwd]
    else:
        p = os.path.normpath(os.path.join(cwd, first))
        if os.path.isdir(p) or p.lower().endswith((".zip", ".pyz")):
            head = [p]
        else:
            head = [os.path.dirname(p)]
    extra = [e for e in environ.get("PYTHONPATH", "").split(os.pathsep) if e]
    return head + extra


def apply(sys_mod=None, cwd=None, environ=None):
    s = sys_mod or sys
    argv = getattr(s, "argv", None)
    if argv is None:
        return
    add = entries(list(argv), cwd or os.getcwd(),
                  os.environ if environ is None else environ)
    s.path[0:0] = add
'''


def wire_path0(dest):
    """Turn site on in the runtime's ._pth and drop the path0 hook beside it
    (idempotent). CI-only: an installed copy keeps the publisher's ._pth."""
    pth = _pth(dest)
    lines = pth.read_text("ascii").split("\n")
    out, seen = [], False
    for line in lines:
        if line.strip() in ("import site", "#import site"):
            if seen:
                continue
            line, seen = "import site", True
        out.append(line)
    if not seen:
        if out and out[-1] == "":
            out.pop()
        out += ["import site", ""]
    pth.write_bytes("\n".join(out).encode("ascii"))
    d = Path(dest)
    (d / (PATH0_MODULE + ".py")).write_bytes(PATH0_SRC.encode("ascii"))
    (d / (PATH0_MODULE + ".pth")).write_bytes(
        ("import %s; %s.apply()\n" % (PATH0_MODULE, PATH0_MODULE)).encode("ascii"))
    return pth


def direct_map(root=ROOT):
    """test_select's DirectMap of the tree (one whole-tree scan)."""
    import test_select
    return test_select.DirectMap(Path(root))


def ungated_files(root=ROOT, tmap=None):
    """Every test file test_select would run ungated: not timing, not always
    gated, not calc-only; sorted. `tmap` (a test_select.DirectMap) skips the
    tree scan."""
    import test_select
    tmap = tmap or test_select.DirectMap(Path(root))
    out = []
    for rel in tmap.tests:
        info = tmap.modules[rel]
        if rel in test_select.ALWAYS_GATED or info.timing or info.calc_only:
            continue
        out.append(rel)
    return sorted(out)


def check_interpreter(pin, version, embed):
    if version != pin["version"]:
        raise LegError(f"interpreter {version} is not the pinned {pin['version']}")
    if not embed:
        raise LegError("interpreter is not the embeddable runtime (no ._pth)")


def pytest_args(files):
    return ["-q", "-m", PYTEST_MARK] + list(files)


def _cmd_fetch(ns):
    pin = load_pin()
    dest = fetch_runtime(pin, Path(ns.dest))
    # never the checkout root: children must import their own copy (the run
    # itself puts ROOT on sys.path above; -m children get their cwd back)
    wire_pth(dest, [Path(ns.deps)])
    wire_path0(dest)
    print(f"runtime {pin['version']} ready, sha256 {pin['sha256']}")
    return 0


def _cmd_run(ns):
    pin = load_pin()
    exe_dir = Path(sys.executable).resolve().parent
    check_interpreter(pin, platform.python_version(),
                      embed=bool(list(exe_dir.glob("python*._pth"))))
    files = ungated_files(ROOT)
    if ns.list:
        print("\n".join(files))
        return 0
    print(f"python {platform.python_version()} (embeddable), {len(files)} test files")
    import pytest
    return int(pytest.main(pytest_args(files)))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ci_runtime_leg.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--dest", required=True)
    f.add_argument("--deps", required=True)
    r = sub.add_parser("run")
    r.add_argument("--list", action="store_true")
    ns = ap.parse_args(argv)
    try:
        return _cmd_fetch(ns) if ns.cmd == "fetch" else _cmd_run(ns)
    except LegError as e:
        print(f"ci_runtime_leg: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
