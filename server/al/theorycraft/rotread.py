"""TC-ROT-READ (decision 0100 items 1 to 4): one rotation read of the
active build, on its own daemon worker.

A read loads composed copies of the build's PoB XML (rotxml.compose,
decision 0100 item 1) through the existing bridge commands load_build /
outputs / main_skill (calcwire make_calc's `load_read`, one load per call;
bridge.lua unchanged) and keeps only raw PoB outputs (RAW_KEYS, item 3):

1. packs: every skill group that can be main (enabled, with an enabled
   gem that is not a support) as PoB's main group under enemyIsBoss None;
2. boss: the groups whose packs TotalDPS is above 0 under the situation's
   boss value (Boss, or Pinnacle only when the caller says the area is
   one), when it has one; a 0-DPS group keeps boss None (TC-ROT-LIVE,
   decision 0100 amendment 2026-11-29: the boss order is by TotalDPS, and
   the reference build's 10 groups need 22 loads otherwise);
3. setup: up to MAX_SETUP groups with a PoB Duration or Cooldown output,
   lowest own TotalDPS first, each read once more with its group disabled
   and the top packs damage group as main (item 4). The enabled side is
   the top group's packs load itself, so both TotalDPS figures are raw PoB
   outputs; the band is TC-ROT-MODEL's job and no difference is stored.

Every copy ticks the conditionEnemy<Element>Exposure options PoB itself
flag-gates (pobconfig.ExposureGates, passed in as the element list) and
the situation's enemy<Element>Resist inputs; nothing else is changed.

Caps (item 2): at most MAX_LOADS loads and TIME_S seconds per read; a
press (Reader.cancel) stops the run before its next call. A read that hit
a cap or was cancelled is "partial" and is never cached as final; a
failed load gives "failed", never cached. Final results are cached in
memory per (build XML sha256, situation, PoB pin), at most CACHE_MAX keys.

Nothing is fetched, written or sent; standard library only.
"""

import hashlib
import threading
import time

from .. import num
from . import model, rotxml

RAW_KEYS = ("TotalDPS", "Duration", "Cooldown", "EffectiveCooldown", "CastRate",
            "Speed", "AreaOfEffectRadiusMetres", "ChainMax", "ProjectileCount",
            "ManaCost")
SETUP_KEYS = ("Duration", "Cooldown")
MAX_LOADS = 16
TIME_S = 8.0
MAX_SETUP = 4
CACHE_MAX = 8
BOSS_VALUES = ("Boss", "Pinnacle")
PACKS = "None"

FINAL, PARTIAL, FAILED, PENDING, OFF = "final", "partial", "failed", "pending", "off"
WHY_LOADS, WHY_TIME, WHY_CANCEL = "loads", "time", "cancelled"


def situation_key(situation):
    """A hashable, checked form of a situation {"boss": None | "Boss" |
    "Pinnacle", "resists": {element: int}}, or None when it is malformed."""
    s = situation if isinstance(situation, dict) else {}
    boss = s.get("boss")
    if boss is not None and boss not in BOSS_VALUES:
        return None
    resists = s.get("resists") or {}
    if not isinstance(resists, dict):
        return None
    pairs = []
    for element in sorted(resists):
        name = "enemy%sResist" % element
        if name not in rotxml.RESIST_INPUTS:
            return None
        if rotxml.input_attr(name, resists[element]) is None:
            return None
        pairs.append((element, resists[element]))
    return (boss, tuple(pairs))


def result_key(xml, situation, pin):
    """(build XML sha256, situation key, PoB pin) or None."""
    skey = situation_key(situation)
    if not isinstance(xml, str) or not xml.strip() or skey is None:
        return None
    digest = hashlib.sha256(xml.encode("utf-8", "replace")).hexdigest()
    return (digest, skey, pin if isinstance(pin, str) else "")


def _is_support(gem):
    sid = gem.skill_id or ""
    return sid.startswith("Support")


def main_groups(build):
    """1-based groups of the active skill set that can be PoB's main
    group: enabled, holding an enabled gem that is not a support."""
    out = []
    for i, g in enumerate(build.skills, 1):
        if g.enabled and any(gem.enabled and not _is_support(gem) for gem in g.gems):
            out.append(i)
    return out


def raw_outputs(out):
    """Only the RAW_KEYS of a PoB output table that hold a finite number."""
    out = out if isinstance(out, dict) else {}
    kept = {}
    for k in RAW_KEYS:
        v = num.finite(out.get(k))
        if v is not None:
            kept[k] = v
    return kept


def inputs_for(boss, skey, gated):
    """The Input lines of one copy: enemyIsBoss, the situation's resists and
    the gated exposure options."""
    inputs = {rotxml.BOSS_INPUT: boss}
    for element, value in skey[1]:
        inputs["enemy%sResist" % element] = value
    for element in gated:
        name = "conditionEnemy%sExposure" % element
        if name in rotxml.EXPOSURE_INPUTS:
            inputs[name] = True
    return inputs


class _Stop(Exception):
    def __init__(self, why):
        super().__init__(why)
        self.why = why


def read(load_read, xml, situation, gated=(), cancelled=None, clock=time.monotonic):
    """One rotation read. `load_read(xml, keys)` loads one copy and answers
    (outputs, main_skill state). Returns {"state", "why", "loads",
    "skills", "setup", "boss", "exposure"}; "skills" rows carry group, name
    and the raw "packs" / "boss" outputs, "setup" rows group, name, top,
    "with" and "without" (raw TotalDPS of the top group). Never raises."""
    skey = situation_key(situation)
    gated = tuple(e for e in (gated or ()) if e in rotxml.EXPOSURE_ELEMENTS)
    doc = {"state": FAILED, "why": "", "loads": 0, "skills": [], "setup": [],
           "boss": skey[0] if skey else None, "exposure": list(gated)}
    if skey is None or not isinstance(xml, str):
        doc["why"] = "situation"
        return doc
    try:
        build = model.parse(xml)
    except model.BuildError:
        doc["why"] = "build"
        return doc
    t0 = clock()
    rows = {}

    def one(main, disable, boss):
        if cancelled is not None and cancelled():
            raise _Stop(WHY_CANCEL)
        if doc["loads"] >= MAX_LOADS:
            raise _Stop(WHY_LOADS)
        if clock() - t0 >= TIME_S:
            raise _Stop(WHY_TIME)
        copy = rotxml.compose(xml, main=main, disable=disable,
                              inputs=inputs_for(boss, skey, gated))
        if copy is None:
            return None
        doc["loads"] += 1
        out, state = load_read(copy, list(RAW_KEYS))
        state = state if isinstance(state, dict) else {}
        if not state.get("found") or state.get("disabled"):
            return None
        name = state.get("name")
        return (name if isinstance(name, str) else None), raw_outputs(out)

    try:
        for g in main_groups(build):
            got = one(g, None, PACKS)
            if got is not None:
                rows[g] = {"group": g, "name": got[0], "packs": got[1], "boss": None}
                doc["skills"].append(rows[g])
        if skey[0] is not None:
            for row in doc["skills"]:
                if not row["packs"].get("TotalDPS", 0) > 0:
                    continue  # boss order is by TotalDPS: no load for a 0-DPS group
                got = one(row["group"], None, skey[0])
                if got is not None:
                    row["boss"] = got[1]
        dmg = [r for r in doc["skills"] if "TotalDPS" in r["packs"]]
        if dmg:
            top = max(dmg, key=lambda r: (r["packs"]["TotalDPS"], -r["group"]))
            setups = [r for r in doc["skills"] if r is not top
                      and any(r["packs"].get(k, 0) > 0 for k in SETUP_KEYS)]
            setups.sort(key=lambda r: (r["packs"].get("TotalDPS", 0.0), r["group"]))
            for r in setups[:MAX_SETUP]:
                got = one(top["group"], r["group"], PACKS)
                if got is not None and "TotalDPS" in got[1]:
                    doc["setup"].append({"group": r["group"], "name": r["name"],
                                         "top": top["group"],
                                         "with": top["packs"]["TotalDPS"],
                                         "without": got[1]["TotalDPS"]})
    except _Stop as stop:
        doc["state"], doc["why"] = PARTIAL, stop.why
        return doc
    except Exception:  # noqa: BLE001 - any calc failure: a failed read, never cached
        doc["state"], doc["why"] = FAILED, "calc"
        return doc
    doc["state"] = FINAL
    return doc


class Reader:
    """One rotation read at a time on its own daemon worker.

    `calc()`: the core's calc provider (None while the calc is off); a calc
    with `load_read` is needed. `gates()`: the gated exposure elements
    (pobconfig.ExposureGates.elements). `pin()`: the PoB pin string.
    want() is called after a build, level-band or situation change and on
    each tick; it starts a run for a key that is neither cached nor running
    and cancels a run for another key. cancel() is the press hook."""

    def __init__(self, calc, gates=None, pin=None, clock=time.monotonic):
        self._calc = calc
        self._gates = gates or (lambda: ())
        self._pin = pin or (lambda: "")
        self._clock = clock
        self._lock = threading.Lock()
        self._cache = {}
        self._last = None      # the newest non-final read: (key, doc)
        self._running = None   # key of the run in flight
        self._stop = None      # its cancel event
        self._thread = None

    def _calc_now(self):
        try:
            calc = self._calc()
        except Exception:  # noqa: BLE001 - a broken provider reads as off
            return None
        return calc if callable(getattr(calc, "load_read", None)) else None

    def _gated(self):
        try:
            return tuple(self._gates() or ())
        except Exception:  # noqa: BLE001 - unreadable gates tick nothing
            return ()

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

    def want(self, xml, situation, wait=False):
        """{"state", "key", "result"} for the build and situation; starts
        or replaces the run as needed. `wait` runs it in this thread."""
        calc = self._calc_now()
        if calc is None:
            return {"state": OFF, "key": None, "result": None}
        key = result_key(xml, situation, self._pin_now())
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
                # a failed or capped read would fail again: kept, not retried
                # until the build, situation or pin changes
                return {"state": last[1]["state"], "key": key, "result": last[1]}
            if self._running is not None and self._running != key:
                self._stop.set()
            if self._running is None:
                self._running, self._stop = key, threading.Event()
                start = (key, self._stop)
        if start is not None:
            args = (calc, key, start[1], xml, situation, self._gated())
            if wait:
                self._run(*args)
            else:
                self._thread = threading.Thread(target=self._run, args=args,
                                                name="al-rotation-read", daemon=True)
                self._thread.start()
        return self.result(key)

    def result(self, key):
        """{"state", "key", "result"}: the cached final read, else the
        newest partial or failed read of that key, else pending."""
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

    def _run(self, calc, key, stop, xml, situation, gated):
        doc = None
        try:
            doc = read(calc.load_read, xml, situation, gated=gated,
                       cancelled=stop.is_set, clock=self._clock)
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
