#!/usr/bin/env python3
"""Stay out of the way of a gated AshLight suite.

    quiet.py [--wait-s 1800] -- <command> [args...]

Waits while an AshLight run holds the suite gate, then runs the command at
below-normal priority (its children inherit that) and returns its exit code.
Exit 3 = the gate stayed busy or could not be read, 127 = no such command;
nothing was started.
Never wrap a fleet_suite_gate.py command in it: the gate queues by itself.
"""

import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "ops" / "fleet_kit"))

import fleet_suite_gate as gate  # noqa: E402

POLL_S = 10
BELOW_NORMAL = 0x00004000  # BELOW_NORMAL_PRIORITY_CLASS


def holder():
    """The label of this tree's run that holds the gate, or None."""
    d, mine = gate.gate_dir(), gate.tree_name(str(ROOT))
    for row in gate.gate_state(d, gate.live_slots(d))["holders"]:
        if row["tree"] == "?":  # its record is still being written: read it again
            return "a run without a readable name"
        if row["tree"] == mine:
            return row["label"] or "a gated run"
    return None


def wait_free(wait_s=1800, probe=holder, clock=time.monotonic, sleep=time.sleep):
    """True once no AshLight run holds the gate, False at the deadline."""
    end, told = clock() + wait_s, False
    while True:
        busy = probe()
        if busy is None:
            return True
        if clock() >= end:
            print(f"quiet: {busy} still holds the suite gate; nothing started",
                  file=sys.stderr)
            return False
        if not told:
            print(f"quiet: waiting, {busy} holds the suite gate", file=sys.stderr, flush=True)
            told = True
        sleep(POLL_S)


def enter(wait_s=1800):
    """For a script: wait, then lower this process. False = do not start."""
    try:
        if not wait_free(wait_s):
            return False
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"quiet: the suite gate could not be read ({type(exc).__name__}); "
              "nothing started", file=sys.stderr)
        return False
    if sys.platform == "win32":
        import ctypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        k32.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
        if not k32.SetPriorityClass(k32.GetCurrentProcess(), BELOW_NORMAL):
            print("quiet: priority unchanged", file=sys.stderr)
    return True


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    wait_s = 1800
    if argv[:1] == ["--wait-s"] and len(argv) > 1:
        wait_s, argv = float(argv[1]), argv[2:]
    if argv[:1] != ["--"] or len(argv) < 2:
        print(__doc__)
        return 2
    # which() takes bash and npm.cmd from PATH; Windows alone tries System32 first
    exe = shutil.which(argv[1])
    if exe is None:
        print(f"quiet: command not found: {argv[1]}; put NAME=value settings in "
              "front of quiet.py", file=sys.stderr)
        return 127
    if not enter(wait_s):
        return 3
    return subprocess.run([exe, *argv[2:]]).returncode


if __name__ == "__main__":
    sys.exit(main())
