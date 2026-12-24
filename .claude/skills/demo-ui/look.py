#!/usr/bin/env python3
"""Screenshots of one dashboard tab from an isolated demo core.

    look.py --out DIR [--tab play|build|run|settings] [--size WxH ...]
            [--scheme dark|light] [--fixture DIR] [--item FILE] [--gamedata]

Uses tools/shots.py for the demo core and app/test/cdp/capture.mjs for the
images; both refuse anything but a demo core. Waits while an AshLight suite
holds the gate. Exit 0 = every image saved, 3 = the gate stayed busy.
"""

import argparse
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / ".claude/skills/package")]

import quiet  # noqa: E402
import shots  # noqa: E402
from server.al import demo, paths  # noqa: E402

SIZES = ("1024x700", "1280x875", "1920x1080")  # small, middle, large cockpit


def add_gamedata(child):
    """Copy the cached game data into the demo core's own scratch sidecar."""
    src = paths.sidecar_dir("Cache") / "gamedata"
    shutil.copytree(src, child.scratch / "sidecar" / "Cache" / "gamedata",
                    ignore=shutil.ignore_patterns("*.prev.json", "skills.json"),
                    dirs_exist_ok=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--tab", default="play", choices=shots.TABS)
    ap.add_argument("--size", action="append")
    ap.add_argument("--scheme", default="dark", choices=shots.SCHEMES)
    ap.add_argument("--fixture", type=Path, default=ROOT / shots.DEFAULT_FIXTURE)
    ap.add_argument("--item", type=Path)
    ap.add_argument("--gamedata", action="store_true")
    ns = ap.parse_args(argv)
    sizes = [tuple(int(n) for n in s.lower().split("x")) for s in ns.size or SIZES]
    fixture, _ = demo.check_fixture(ns.fixture)
    if not quiet.enter():
        return 3
    ns.out.mkdir(parents=True, exist_ok=True)
    temp = paths.sidecar_dir("Temp")
    temp.mkdir(parents=True, exist_ok=True)
    port, bad = demo.pick_port(), 0
    child = shots.DemoChild(ROOT, fixture, port)
    profiles = Path(tempfile.mkdtemp(prefix="look-", dir=temp))
    try:
        shots.verify_own(child, port, fixture)
        shots.wait_loaded(child)
        if ns.gamedata:
            add_gamedata(child)
            time.sleep(3)  # the core re-reads changed data files by itself
        shots.set_theme(child, ns.scheme)
        if ns.item:
            child.post("/api/eval", {"item": ns.item.read_text(encoding="utf-8")})
        url = f"http://127.0.0.1:{port}/#token={child.token}"
        for i, (w, h) in enumerate(sizes):
            shot = {"file": f"{ns.tab}-{ns.scheme}-{w}x{h}.png", "page": "/", "tab": ns.tab,
                    "scheme": ns.scheme, "width": w, "height": h}
            rc, doc = shots.run_capture(shots.capture_cmd(
                shots.find_node(), ROOT, shots.find_browser(), profiles / str(i), url,
                ns.out / shot["file"], shot), ROOT)
            ok = rc == 0 and doc.get("ok")
            bad += not ok
            print(f"saved {ns.out / shot['file']}" if ok else f"FAILED {shot['file']}: {doc}")
        print(json.dumps(child.get("/api/state").get("play"), indent=1)[:4000])
    finally:
        child.stop()
        for folder in (profiles, child.scratch):
            if folder is not None:
                shutil.rmtree(folder, ignore_errors=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
