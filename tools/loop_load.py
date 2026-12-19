"""W51-AL-4: the machine's CPU busy share while one loop gate command runs.

A red timing test says nothing about its cause unless the load of that moment
is known, so tools/al_loop.py _gates wraps each command in a LoadMeter and puts
its figure on the red verdict's first line, `<cmd> rc=<n> (cpu 62% avg, 98%
peak)`. tools/loop_review.py copies it beside each gate-fail line and into the
item record (gate_load). avg is the share over the whole command, peak the
busiest SAMPLE_S slice; a wait in the suite gate's queue is part of the avg,
so peak is the one to read after a long queue.

Machine-wide counters only (the kit's GetSystemTimes reader): no process list,
nothing about any process. Where they cannot be read, or for a command under
MIN_S, there is no figure, never a guess. Stdlib only."""

import re
import threading
import time

SAMPLE_S = 5.0
MIN_S = 1.0
_RX = r"\(cpu \d{1,3}% avg, \d{1,3}% peak\)"
_HEAD_RX = re.compile(r"^.* rc=-?\d+ (" + _RX + r")\s*$", re.M)
_TAIL_RX = re.compile(r" " + _RX + r"$")


def _kit_times():
    import al_lane  # call time only: the kit loader
    return al_lane._load("fleet_suite_gate", "ops/fleet_kit/fleet_suite_gate.py")._system_times


def busy(prev, cur):
    """Busy percent between two (idle, total) readings, or None."""
    if prev is None or cur is None or cur[1] <= prev[1]:
        return None
    return max(0.0, min(100.0, 100.0 * (1.0 - (cur[0] - prev[0]) / (cur[1] - prev[1]))))


class LoadMeter:
    """with LoadMeter() as m: run(); m.text() -> "(cpu 62% avg, 98% peak)" or
    "". A reading that fails gives no figure and never stops the gate."""

    def __init__(self, times=None, clock=time.monotonic, sample_s=SAMPLE_S):
        self._times, self.clock, self.sample_s = times, clock, sample_s
        self.avg = self.peak = None
        self._stop = threading.Event()
        self._thread = None

    def _read(self):
        try:
            if self._times is None:
                self._times = _kit_times()
            return self._times()
        except Exception:  # noqa: BLE001 - a figure is never worth a gate
            return None

    def sample(self):
        """One slice: the share since the last reading, kept when a new peak."""
        cur = self._read()
        pct = busy(self._last, cur)
        if pct is not None:
            self._last = cur
            self.peak = pct if self.peak is None else max(self.peak, pct)

    def _loop(self):
        while not self._stop.wait(self.sample_s):
            self.sample()

    def __enter__(self):
        self._t0 = self.clock()
        self._first = self._last = self._read()
        if self._first is not None:
            self._thread = threading.Thread(target=self._loop, name="al-gate-load", daemon=True)
            self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
        if self._first is None or self.clock() - self._t0 < MIN_S:
            self.peak = None
            return False
        if self.peak is None:  # shorter than one slice
            self.sample()
        self.avg = busy(self._first, self._read())
        return False

    def text(self):
        if self.avg is None or self.peak is None:
            return ""
        return f"(cpu {self.avg:.0f}% avg, {max(self.avg, self.peak):.0f}% peak)"


def load_of(detail):
    """The figure on a red gate detail's `<cmd> rc=<n>` line, or ""."""
    m = _HEAD_RX.search(detail or "")
    return m.group(1) if m else ""


def strip_load(line):
    """line without a trailing load figure (tools/park_causes.py test ids)."""
    return _TAIL_RX.sub("", line)
