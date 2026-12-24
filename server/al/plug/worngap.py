"""TC-WORN-GAP (decision 0106): the worn gear gap on the Build card,
through the plug seam (decision 0056).

attach(core) makes one Holder (core.worn_gap), adds the "worn_gap" tick and
hooks the item-check press (core.press_hooks). Each tick works out the
(slot, worn item) pairs of the current character (theorycraft/worngap.pairs)
and the result key (build XML, pairs, level band, PoB pin). A key that is
neither cached nor running starts one read on the Holder's own daemon
worker, only while:

- the worn_gear switch is on, a build is loaded that is not planned too
  far above the character (decision 0024), the calc is opted in and at
  least one slot holds both a worn and a planned item;
- the calc is already up (decision 0103's run window: the read never
  starts the calc process; a reap by TC-CALC-IDLE ends it before its next
  call, and it reruns once a press or build load brings the calc back);
- no press holds the calc: none within PRESS_HOLD_S (the TC-CALC-IDLE
  hold), and a press cancels a read in flight before its next call;
- the game is not idle (TC-CALC-IDLE stops the calc then; decision 0029).

A final read is cached in memory per key (CACHE_MAX keys); a cancelled
read is retried after the hold, a failed or capped one only on a new key.
The snapshot's small "worn_gap" view carries the key, the state, the rows
(text/worngap.rows) and the ranked slots; nothing shows when a condition
above fails. Nothing is fetched, written or sent; no input to the game.
"""

import threading
import time

from ..text import worngap as words
from ..theorycraft import kindler, worngap

ORDER = 130  # after plug/rotation.py (125); needs core.builds and core.worn
TICK = "worn_gap"
VIEW = "worn_gap"
PRESS_HOLD_S = 30.0
CACHE_MAX = 8


class Holder:
    def __init__(self, core, clock=time.monotonic, pin=None):
        self.core = core
        self.clock = clock
        self.pin = pin or kindler.pob_pin
        self._lock = threading.Lock()
        self._cache = {}
        self._last = None      # (key, doc) of the newest non-final read
        self._running = None   # key in flight
        self._stop = None
        self._thread = None
        self._press_at = None
        self._published = False
        self.doc = None

    # -- seams
    def _calc(self):
        """(calc, alive) or (None, None). The provider's calc is used only
        while its process is already up (decision 0103's run window: the
        read never starts the calc process); alive() turns False once
        TC-CALC-IDLE reaps it, which ends the read before its next call.
        AUDIT-61-WORNGAP-GATE: the gate is Provider.process_up(), not
        running(), which is True for a calc object provider() made again
        after a reap with no process; the read then waits for the next
        calc start by itself. A provider without process_up (a test
        double) falls back to running()."""
        core = self.core
        own = getattr(core, "tc_calc", None)
        if own is not None:
            return own, lambda: True
        provider = getattr(core, "tc_provider", None)
        if not callable(provider):
            return None, None
        running = getattr(provider, "process_up", None)
        if not callable(running):
            running = getattr(provider, "running", None)
        try:
            if callable(running) and not running():
                return None, None
            calc = provider()
        except Exception:  # noqa: BLE001 - a broken provider reads as off
            return None, None
        if calc is None:
            return None, None
        if not callable(running):
            return calc, lambda: True
        return calc, lambda: bool(running())

    def _flag(self, name, default):
        fn = getattr(self.core, name, None)
        if not callable(fn):
            return default
        try:
            return bool(fn())
        except Exception:  # noqa: BLE001
            return default

    def _pin(self):
        try:
            return self.pin() or ""
        except Exception:  # noqa: BLE001
            return ""

    def join(self, timeout=None):
        t = self._thread
        if t is not None:
            t.join(timeout)

    # -- the press hook (core.press_hooks)
    def on_press(self, text, at):
        self._press_at = self.clock()
        with self._lock:
            if self._stop is not None:
                self._stop.set()

    # -- the tick
    def tick(self):
        core = self.core
        st = getattr(core, "state", None)
        if st is None:
            return False
        doc = self._doc(st)
        with self._lock:
            changed = doc != self.doc
            self.doc = doc
        if hasattr(st, "publish") and (doc is not None or self._published):
            st.publish(VIEW, doc)
            self._published = True
        return changed

    def _doc(self, st):
        core = self.core
        builds = getattr(core, "builds", None)
        build = getattr(builds, "build", None) if builds is not None else None
        store = getattr(core, "worn", None)
        if build is None or store is None or not self._flag("worn_enabled", True):
            return None
        level = getattr(st, "level", None)
        slot_pairs = worngap.pairs(build, store, getattr(st, "character", None), level)
        if not slot_pairs:
            return None
        if getattr(core, "tc_calc", None) is None and not self._flag("tc_calc_enabled", False):
            return None  # the calc is off: nothing shows, not even a cached read
        calc, alive = self._calc()
        key = worngap.result_key(build.raw_xml, slot_pairs, level, self._pin())
        read = self._result(key)
        if read is None:
            if calc is None:
                return None
            if self._may_start():
                self._start(calc, alive, build, slot_pairs, key)
            read = {"state": worngap.PENDING, "slots": []}
        return view(key, read)

    def _result(self, key):
        """The final or last read of `key`, None when it needs a run, or
        pending while it runs."""
        with self._lock:
            hit = self._cache.get(key)
            if hit is not None:
                return hit
            if self._running == key:
                return {"state": worngap.PENDING, "slots": []}
            last = self._last
            if last is not None and last[0] == key and last[1]["why"] != worngap.WHY_CANCEL:
                return last[1]
        return None

    def _may_start(self):
        if self._press_at is not None and self.clock() - self._press_at < PRESS_HOLD_S:
            return False
        return not self._flag("game_idle", False)

    def _start(self, calc, alive, build, slot_pairs, key):
        with self._lock:
            if self._running is not None:
                if self._running == key:
                    return
                self._stop.set()
                return  # the next tick starts this key once that run ends
            stop = threading.Event()
            self._running, self._stop = key, stop
        self._thread = threading.Thread(target=self._run,
                                        args=(calc, alive, build, slot_pairs, key, stop),
                                        name="al-worn-gap", daemon=True)
        self._thread.start()

    def _run(self, calc, alive, build, slot_pairs, key, stop):
        doc = None

        def cancelled():
            return stop.is_set() or not alive()

        try:
            doc = worngap.measure(calc, build, slot_pairs, cancelled=cancelled)
        except Exception:  # noqa: BLE001 - never cached
            doc = {"state": worngap.FAILED, "why": "calc", "calls": 0, "slots": []}
        finally:
            with self._lock:
                if doc is not None and doc["state"] == worngap.FINAL:
                    self._cache[key] = doc
                    while len(self._cache) > CACHE_MAX:
                        self._cache.pop(next(iter(self._cache)))
                elif doc is not None:
                    self._last = (key, doc)
                if self._running == key:
                    self._running, self._stop = None, None

    def get(self):
        with self._lock:
            return self.doc


def view(key, read):
    """The snapshot's small "worn_gap" view."""
    ranked = worngap.rank(read) if read["state"] in (worngap.FINAL, worngap.PARTIAL) else []
    return {"key": key, "state": read["state"],
            "rows": words.rows(ranked, partial=read["state"] == worngap.PARTIAL),
            "slots": [dict(g) for g in ranked]}


def attach(core):
    holder = Holder(core)
    core.worn_gap = holder
    hooks = getattr(core, "press_hooks", None)
    if isinstance(hooks, list):
        hooks.append(holder.on_press)
    core.add_tick(TICK, holder.tick)
