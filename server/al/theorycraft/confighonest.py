"""TC-CONFIG-HONEST (decision 0105): the build's DPS with none of the
condition check boxes its PoB config ticks, and what each one adds.

One read loads composed copies of the active build's PoB XML
(rotxml.compose, the decision 0100 item 1 route) through the existing
bridge command chain calcwire make_calc's `load_read` (bridge.lua
unchanged):

1. base: every condition the active config set ticks
   (rotxml.set_conditions: enemy conditions such as conditionEnemyShocked
   and self conditions such as conditionFullLife) set to false;
2. one copy per ticked condition: the base with only that one set again,
   in the config's own order.

Only PoB's own DPS output is kept (calcwire.DPS_KEYS, first present wins,
the figure the item check uses), never recomputed (decision 0004). Ranking
by the PoB figure and decision 0024's percent change are AshLight's only
rules. Buffs, charges and multipliers stay as the build sets them.

Caps: at most MAX_LOADS loads and TIME_S seconds per read, on the Reader's
own daemon worker, never on the press path; a press (Reader.cancel) stops
the run before its next call. A read that hit a cap or was cancelled is
"partial" and never cached as final; a failed load gives "failed". Final
reads are cached in memory per (build XML sha256, PoB pin), at most
CACHE_MAX keys. The item check is unchanged (decision 0024 is not
amended). Nothing is fetched, written or sent; standard library only.
"""

import hashlib
import threading
import time

from .. import num
from . import calcwire, delta, rotxml

MAX_LOADS = 8
TIME_S = 8.0
CACHE_MAX = 8
TOP = 2

FINAL, PARTIAL, FAILED, PENDING, OFF = "final", "partial", "failed", "pending", "off"
WHY_LOADS, WHY_TIME, WHY_CANCEL = "loads", "time", "cancelled"


def result_key(xml, pin):
    """(build XML sha256, PoB pin) or None."""
    if not isinstance(xml, str) or not xml.strip():
        return None
    digest = hashlib.sha256(xml.encode("utf-8", "replace")).hexdigest()
    return (digest, pin if isinstance(pin, str) else "")


def dps_of(out):
    """PoB's DPS figure from an output table (calcwire.DPS_KEYS, first
    finite one wins), or None."""
    out = out if isinstance(out, dict) else {}
    for k in calcwire.DPS_KEYS:
        v = num.finite(out.get(k))
        if v is not None:
            return v
    return None


class _Stop(Exception):
    def __init__(self, why):
        super().__init__(why)
        self.why = why


def read(load_read, xml, cancelled=None, clock=time.monotonic):
    """One read. `load_read(xml, keys)` loads one copy and answers
    (outputs, main_skill state). Returns {"state", "why", "loads", "base",
    "conditions": [{"name", "dps"}], "unread": [names]}; "base" is the raw
    PoB DPS with every condition cleared. Never raises."""
    doc = {"state": FAILED, "why": "", "loads": 0, "base": None,
           "conditions": [], "unread": []}
    names = rotxml.set_conditions(xml)
    if names is None:
        doc["why"] = "build"
        return doc
    if not names:
        doc["state"] = FINAL  # nothing ticked: nothing to load
        return doc
    t0 = clock()
    cleared = {n: False for n in names}

    def one(inputs):
        if cancelled is not None and cancelled():
            raise _Stop(WHY_CANCEL)
        if doc["loads"] >= MAX_LOADS:
            raise _Stop(WHY_LOADS)
        if clock() - t0 >= TIME_S:
            raise _Stop(WHY_TIME)
        copy = rotxml.compose(xml, inputs=inputs)
        if copy is None:
            raise _Stop("compose")
        doc["loads"] += 1
        out, _state = load_read(copy, list(calcwire.DPS_KEYS))
        return dps_of(out)

    done = 0
    try:
        doc["base"] = one(cleared)
        if doc["base"] is None:
            doc["why"] = "outputs"
            return doc
        for n in names:
            dps = one(dict(cleared, **{n: True}))
            done += 1
            if dps is not None:
                doc["conditions"].append({"name": n, "dps": dps})
    except _Stop as stop:
        doc["unread"] = list(names[done:])
        if stop.why == "compose":
            doc["state"], doc["why"] = FAILED, "compose"
        else:
            doc["state"], doc["why"] = PARTIAL, stop.why
        return doc
    except Exception:  # noqa: BLE001 - any calc failure: a failed read, never cached
        doc["state"], doc["why"] = FAILED, "calc"
        doc["base"], doc["conditions"] = None, []
        return doc
    doc["state"] = FINAL
    return doc


def top(doc, n=TOP):
    """The `n` conditions of a read that add the most PoB DPS over its
    base: [{"name", "dps", "pct"}], larger DPS first, ties by name; a
    condition that adds nothing is left out."""
    doc = doc if isinstance(doc, dict) else {}
    base = num.finite(doc.get("base"))
    if base is None or base <= 0:
        return []
    rows = []
    for c in doc.get("conditions") or ():
        if not isinstance(c, dict) or not rotxml.is_condition(c.get("name")):
            continue
        dps = num.finite(c.get("dps"))
        if dps is None or dps <= base:
            continue
        rows.append((-dps, c["name"], {"name": c["name"], "dps": dps,
                                       "pct": delta.pct(base, dps)}))
    rows.sort(key=lambda r: (r[0], r[1]))
    return [r[2] for r in rows[:n]]


class Reader:
    """One read at a time on its own daemon worker (rotread.Reader's
    shape). `calc()`: the core's calc provider (None while off); a calc
    with `load_read` is needed. `pin()`: the PoB pin string. want() starts
    a run for a build that is neither cached nor running and cancels a run
    for another build; cancel() is the press hook."""

    def __init__(self, calc, pin=None, clock=time.monotonic):
        self._calc = calc
        self._pin = pin or (lambda: "")
        self._clock = clock
        self._lock = threading.Lock()
        self._cache = {}
        self._last = None      # the newest non-final read: (key, doc)
        self._running = None
        self._stop = None
        self._thread = None

    def _calc_now(self):
        try:
            calc = self._calc()
        except Exception:  # noqa: BLE001 - a broken provider reads as off
            return None
        return calc if callable(getattr(calc, "load_read", None)) else None

    def _pin_now(self):
        try:
            return self._pin()
        except Exception:  # noqa: BLE001
            return ""

    def join(self, timeout=None):
        t = self._thread
        if t is not None:
            t.join(timeout)

    def running(self):
        with self._lock:
            return self._running

    def cancel(self):
        """A press: the run in flight stops before its next call. True when
        one was running."""
        with self._lock:
            if self._stop is None:
                return False
            self._stop.set()
            return True

    def want(self, xml, wait=False):
        """{"state", "key", "result"} for the build; starts or replaces
        the run as needed. `wait` runs it in this thread."""
        calc = self._calc_now()
        if calc is None:
            return {"state": OFF, "key": None, "result": None}
        key = result_key(xml, self._pin_now())
        if key is None:
            return {"state": FAILED, "key": None, "result": None}
        start = None
        with self._lock:
            hit = self._cache.get(key)
            if hit is not None:
                return {"state": FINAL, "key": key, "result": hit}
            last = self._last
            if (last is not None and last[0] == key and self._running is None
                    and last[1]["why"] != WHY_CANCEL):
                # a failed or capped read would end the same: kept, not
                # retried until the build or the pin changes
                return {"state": last[1]["state"], "key": key, "result": last[1]}
            if self._running is not None and self._running != key:
                self._stop.set()
            if self._running is None:
                self._running, self._stop = key, threading.Event()
                start = (key, self._stop)
        if start is not None:
            args = (calc, key, start[1], xml)
            if wait:
                self._run(*args)
            else:
                self._thread = threading.Thread(target=self._run, args=args,
                                                name="al-config-honest", daemon=True)
                self._thread.start()
        return self.result(key)

    def result(self, key):
        with self._lock:
            hit = self._cache.get(key)
            if hit is not None:
                return {"state": FINAL, "key": key, "result": hit}
            if self._running == key:
                return {"state": PENDING, "key": key, "result": None}
            if self._last is not None and self._last[0] == key:
                doc = self._last[1]
                return {"state": doc["state"], "key": key, "result": doc}
        return {"state": PENDING, "key": key, "result": None}

    def _run(self, calc, key, stop, xml):
        doc = None
        try:
            doc = read(calc.load_read, xml, cancelled=stop.is_set, clock=self._clock)
        finally:
            with self._lock:
                if doc is not None and doc["state"] == FINAL:
                    self._cache[key] = doc
                    while len(self._cache) > CACHE_MAX:
                        self._cache.pop(next(iter(self._cache)))
                elif doc is not None:
                    self._last = (key, doc)
                if self._running == key:
                    self._running, self._stop = None, None
