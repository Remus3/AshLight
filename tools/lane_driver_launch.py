#!/usr/bin/env python3
"""LOOP-DRIVER-REBOOT: start the long-lived lane driver, detached and
console-free.

    python tools/lane_driver_launch.py          start it, print the pid

The lane driver (the writer of ops/loop/control/progress/lane-driver.json)
is an untracked operator script in the AL sidecar Scratch folder, started by
the launch.py beside it. This module is the tracked way to start that
launcher; the loop tick (tools/loop_steps/driver_restart.py) calls launch()
when the driver's progress file has gone stale, so a reboot no longer needs
a session to bring the driver back.

find(): the launcher is <Scratch>/lane_driver/launch.py, else the first
launch.py (Scratch itself, then its sub-folders in name order) that has a
lane_driver*.py beside it. Scratch is resolved only through
server/al/paths.py (sidecar_dir); no machine path is written here. None when
there is no Scratch folder (an install) or no launcher.

launch(): pythonw (the running interpreter's sibling), the launcher as the
one argument, cwd = its folder, no stdin / stdout / stderr, CREATE_NO_WINDOW
| DETACHED_PROCESS, breaking away from the Task Scheduler job when the job
allows it, so the tick's end never ends the driver. Returns the pid, or None
when no launcher is found. Python stdlib only.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.al import paths  # noqa: E402

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
DETACHED = getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
BREAKAWAY = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0x01000000)
LAUNCHER = "launch.py"
FOLDER = "lane_driver"
DRIVER_GLOB = "lane_driver*.py"


def scratch(environ=None):
    """The sidecar Scratch folder, or None (an install has none)."""
    try:
        return paths.sidecar_dir("Scratch", environ)
    except ValueError:
        return None


def _has_driver(folder):
    try:
        return any(p.is_file() for p in folder.glob(DRIVER_GLOB))
    except OSError:
        return False


def find(environ=None):
    """The driver's launch.py, or None."""
    base = scratch(environ)
    if base is None or not base.is_dir():
        return None
    first = base / FOLDER / LAUNCHER
    if first.is_file():
        return first
    try:
        subs = sorted((p for p in base.iterdir() if p.is_dir()), key=lambda p: p.name)
    except OSError:
        subs = []
    for folder in [base] + subs:
        cand = folder / LAUNCHER
        if cand.is_file() and _has_driver(folder):
            return cand
    return None


def pythonw():
    p = Path(sys.executable).with_name("pythonw.exe")
    return str(p if p.exists() else sys.executable)


def launch(environ=None, popen=subprocess.Popen):
    """Start the launcher detached; its pid, or None without a launcher."""
    script = find(environ)
    if script is None:
        return None
    argv = [pythonw(), str(script)]
    kw = dict(cwd=str(script.parent), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
              stderr=subprocess.DEVNULL, close_fds=True)
    flags = NO_WINDOW | DETACHED
    try:
        return popen(argv, creationflags=flags | BREAKAWAY, **kw).pid
    except OSError:
        return popen(argv, creationflags=flags, **kw).pid  # the job forbids breakaway


def main(argv=None):
    pid = launch()
    if pid is None:
        print("lane driver launcher not found in the sidecar Scratch folder")
        return 1
    print(f"lane driver launched (pid {pid})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
