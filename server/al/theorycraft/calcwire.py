"""AUDIT-TC-WIRE: the PoB calc callable the item check uses (decision 0024).

theorycraft.delta asks a callable `calc(build, swaps) -> {"dps", "ehp"}`;
this module makes one from the TC-BRIDGE client (decision 0022): load the
build's own PoB XML, equip each swapped item in its slot, read PoB's main
output table and map PoB's names to the two neutral keys (decision 0024
R2: name drift stays here, TC-DRIFT).

Opt-in and off by default: `Provider` returns None unless the local config
says "tc_calc": true AND the hash-pinned component is installed (setup.ps1
-TcCalc). The bridge module is imported only then, so a core with the
component off never loads it. Any bridge failure surfaces through
delta.outputs as CalcError, and the card falls back with a notice.

Inputs are only the user's pasted build XML and hotkey-read item text;
nothing here touches the game (CLAUDE.md ToS floor).
"""

import contextlib
import json
import threading
import time

from .. import num

# PoB output names, first present wins (research 0010 section 4: FullDPS
# with fallbacks; TotalEHP, else Life + EnergyShield)
DPS_KEYS = ("FullDPS", "CombinedDPS", "TotalDPS", "TotalDotDPS")
EHP_KEYS = ("TotalEHP",)
EHP_PARTS = ("Life", "EnergyShield")
# TC-SWAP-REQS: PoB's own attribute and requirement outputs (the names
# theorycraft/health.py reads from the saved PlayerStats; PoB's ReqX holds
# the gear and gem requirements), passed on as "attrs"
ATTR_KEYS = ("Str", "Dex", "Int", "ReqStr", "ReqDex", "ReqInt")
OUTPUT_KEYS = DPS_KEYS + EHP_KEYS + EHP_PARTS + ATTR_KEYS
RECHECK_S = 30.0
# TC-CALC-IDLE (F-154): the calc process stops after this long without a
# calc call (a press, a re-score, a build-view table), or as soon as the
# game is idle (decision 0029 staleness), and starts again on the next need
IDLE_STOP_S = 1200.0
# a calc called within this long, or mid call, is held by a press: its
# stages run back to back, so a stop between two of them would only cost
# the press a cold start
PRESS_HOLD_S = 30.0
# MATH-WEAPON-TYPE (decision 0032 amendment): PoB's own disableReason texts
# (pinned checkout, src/Modules/CalcActiveSkill.lua) that mean the main
# skill cannot use the weapon now equipped. Name drift stays here (TC-DRIFT);
# the live test in tests/test_math_weapon_type.py reads the real one.
WEAPON_REASONS = (
    "Main Hand weapon is not usable with this skill",
    "Off Hand weapon is not usable with this skill",
    "No usable weapon equipped",
    "Weapon Types Need to be Different",
)
WEAPON_SLOT_PREFIX = "Weapon "
# KINDLER-SUPPORT-FIT: bounds on the bridge's support_fit reply
FIT_MAX_SKILLS = 64
FIT_MAX_SUPPORTS = 16
FIT_NAME_MAX = 80
# TC-CALC-WHY (decision 0104): the calc_why reply's shape and caps. WHY_PARTS
# are the breakdown entries bridge.lua reads (its WHY_ENTRIES), per stat.
WHY_STATS = ("dps", "ehp")
WHY_GROUPS = ("base", "increased", "more")
WHY_PARTS_BY_STAT = {
    "dps": ("TotalDPS", "AverageDamage", "AverageHit", "Speed", "Accuracy", "CritChance",
            "CritMultiplier", "Physical", "Lightning", "Cold", "Fire", "Chaos", "TotalDot"),
    "ehp": ("TotalEHP", "Life", "EnergyShield", "Ward", "Armour", "Evasion",
            "FireResist", "ColdResist", "LightningResist", "ChaosResist"),
}
WHY_PARTS = frozenset(p for parts in WHY_PARTS_BY_STAT.values() for p in parts)
WHY_HANDS = (None, "MainHand", "OffHand")
WHY_MAX_ROWS = 24
WHY_TEXT_MAX = 80
WHY_MAX_BYTES = 16 * 1024


class OutputError(RuntimeError):
    """PoB's output table had no usable DPS or EHP figure."""


class CalcDown(RuntimeError):
    """TC-SUPPORT-RANK (decision 0103 item 1): a quiet call found the calc
    process not running (never started, or reaped by TC-CALC-IDLE); the
    quiet call never starts or restarts it."""


# AREA-TEST batch 6: math.isfinite of a huge int raised OverflowError here
_num = num.finite


def map_outputs(out):
    """{"dps", "ehp"} from PoB's output table, plus "attrs" (TC-SWAP-REQS:
    PoB's finite ATTR_KEYS values) when PoB gave any. Raises OutputError."""
    out = out if isinstance(out, dict) else {}
    dps = next((n for n in (_num(out.get(k)) for k in DPS_KEYS) if n is not None), None)
    ehp = next((n for n in (_num(out.get(k)) for k in EHP_KEYS) if n is not None), None)
    if ehp is None:
        parts = [_num(out.get(k)) for k in EHP_PARTS]
        if any(p is not None for p in parts):
            ehp = sum(p for p in parts if p is not None)
    if dps is None or ehp is None:
        raise OutputError("PoB outputs carry no DPS or EHP figure")
    mapped = {"dps": dps, "ehp": ehp}
    attrs = {k: n for k, n in ((k, _num(out.get(k))) for k in ATTR_KEYS) if n is not None}
    if attrs:
        mapped["attrs"] = attrs
    return mapped


def make_calc(get_bridge):
    """A delta calc over a bridge client (`get_bridge()` returns one with
    load_build / set_item / outputs). The build is reloaded before every
    swapped calculation so one item swap never leaks into the next.

    BUILD-NUMBERS-TRUTH: `calc` is the item comparison, and the bridge
    raises the swapped-in item to the quality it can still reach, so `calc`
    raises the build's equipped items the same way (raise_gear_quality) with
    and without a swap: an item compared with itself changes nothing. The
    other reads (raw, fit, load_read, load_fit, why) are about the build
    itself and see its gear as it is; a composed XML with no parsed gear
    (Kindler) is scored as written. `calc.as_is` is `calc` with the swapped
    items left at the quality they print (worngear.Baseline.compared).

    The bridge process is shared, so a calc trusts the build it loaded only
    while the same bridge has changed nothing since (Bridge.changes: another
    calc's swap, a failed or timed-out load) and holds the bridge's own
    `sequence` lock from its load to its last read. A step that fails leaves
    the state dirty, so the next call loads again."""
    lock = threading.Lock()
    # raised: items raised in the loaded build; None = not asked yet.
    # bridge / changes: whose process holds it, and its count at that time
    state = {"xml": None, "dirty": True, "raised": None, "bridge": None, "changes": None}

    @contextlib.contextmanager
    def turn(b):
        with lock, getattr(b, "sequence", None) or contextlib.nullcontext():
            yield

    def loaded(b, **new):
        state.update(new, dirty=False, bridge=b, changes=getattr(b, "changes", None))

    def load(b, xml, fresh=False):
        if (fresh or state["dirty"] or state["xml"] != xml or state["bridge"] is not b
                or state["changes"] != getattr(b, "changes", None)):
            state["dirty"] = True
            b.load_build(xml)
            loaded(b, xml=xml, raised=None)

    def load_as_is(b, xml):
        load(b, xml, fresh=bool(state["raised"]))

    def load_raised(b, build, xml, fresh):
        load(b, xml, fresh)
        ask = getattr(b, "raise_gear_quality", None)
        if state["raised"] is None and getattr(build, "gear", None) and callable(ask):
            state["dirty"] = True
            loaded(b, raised=ask())

    def calc(build, swaps):
        return swapped(build, swaps)

    def as_is(build, swaps):
        return swapped(build, swaps, raise_quality=False)

    def swapped(build, swaps, **how):
        xml = getattr(build, "raw_xml", None)
        if not isinstance(xml, str) or not xml.strip():
            raise OutputError("no build XML")
        b = get_bridge()
        with turn(b):
            load_raised(b, build, xml, fresh=bool(swaps))
            for slot, text in (swaps or {}).items():
                state["dirty"] = True
                b.set_item(text, slot=slot, **how)
            out = map_outputs(b.outputs(keys=list(OUTPUT_KEYS)))
            if any(str(s).startswith(WEAPON_SLOT_PREFIX) for s in (swaps or {})):
                unusable = weapon_unusable(b)
                if unusable:
                    out["weapon_unusable"] = unusable
            return out

    def raw(build, keys):
        """MATH-SKILL-SPLIT / MATH-DEF-BREAKDOWN: PoB's output table for the
        build itself (no swap), only the named keys (pobout.OutputsCache)."""
        xml = getattr(build, "raw_xml", None)
        if not isinstance(xml, str) or not xml.strip():
            raise OutputError("no build XML")
        b = get_bridge()
        with turn(b):
            load_as_is(b, xml)
            return dict(b.outputs(keys=list(keys)))

    def fit(build):
        """KINDLER-SUPPORT-FIT: PoB's support applicability for the build
        itself (no swap): support_fit() after loading its XML."""
        xml = getattr(build, "raw_xml", None)
        if not isinstance(xml, str) or not xml.strip():
            raise OutputError("no build XML")
        b = get_bridge()
        with turn(b):
            load_as_is(b, xml)
            return support_fit(b)

    def load_read(xml, keys):
        """TC-ROT-READ (decision 0100 item 1): load one composed copy of a
        build and answer (PoB outputs of the named keys, main_skill state).
        The copy is not the build any later calc asks for, so the next calc
        reloads its own XML."""
        if not isinstance(xml, str) or not xml.strip():
            raise OutputError("no build XML")
        b = get_bridge()
        with turn(b):
            state["dirty"] = True
            b.load_build(xml)
            out = dict(b.outputs(keys=list(keys)))
            return out, b.main_skill()

    def load_fit(xml, keys, only_running=False):
        """TC-SUPPORT-RANK (decision 0103): load one composed copy of a
        build and answer (PoB outputs of the named keys, main_skill state,
        support_fit()) from that one load. `only_running`: every bridge
        command is sent only while the bridge process is already up (a
        bridge without running() counts as up), else CalcDown, so the call
        never starts or restarts the calc. The next calc reloads its own
        XML, as after load_read."""
        if not isinstance(xml, str) or not xml.strip():
            raise OutputError("no build XML")
        b = get_bridge()

        def up():
            alive = getattr(b, "running", None)
            if only_running and callable(alive) and not alive():
                raise CalcDown("calc not running")

        with turn(b):
            up()
            state["dirty"] = True
            b.load_build(xml)
            up()
            out = dict(b.outputs(keys=list(keys)))
            up()
            skill = b.main_skill()
            up()
            return out, skill, support_fit(b)

    def why(build, stat):
        """TC-CALC-WHY (decision 0104): PoB's own breakdown of the build's
        DPS or EHP (calc_why() after loading its XML when it is not loaded)."""
        if stat not in WHY_STATS:
            raise ValueError("stat must be one of %s" % (WHY_STATS,))
        xml = getattr(build, "raw_xml", None)
        if not isinstance(xml, str) or not xml.strip():
            raise OutputError("no build XML")
        b = get_bridge()
        with turn(b):
            load_as_is(b, xml)
            return calc_why(b, stat)

    calc.as_is = as_is
    calc.raw = raw
    calc.fit = fit
    calc.load_read = load_read
    calc.load_fit = load_fit
    calc.why = why
    return calc


def component_status():
    """DIAG-SELF: the calc component's {"available", "missing"} file check
    (bridge.status; pins and the recorded luajit.exe hash). Lazy import,
    asked only while the opt-in is on; never starts the bridge."""
    from . import bridge
    return bridge.status()


def weapon_unusable(bridge):
    """MATH-WEAPON-TYPE: {"skill", "reason"} when PoB says the main skill
    cannot use the equipped weapon, else None. A bridge without the
    "main_skill" command (or an error from it) reads as None, so the
    sanity guard in delta still applies."""
    ask = getattr(bridge, "main_skill", None)
    if not callable(ask):
        return None
    try:
        got = ask()
    except Exception:  # noqa: BLE001 - extra info only; never fail the calc
        return None
    if not isinstance(got, dict) or not got.get("disabled"):
        return None
    reason = got.get("reason")
    if reason not in WEAPON_REASONS:
        return None
    name = got.get("name")
    return {"skill": name if isinstance(name, str) and name else None, "reason": reason}


def _fit_name(v):
    return v if isinstance(v, str) and 0 < len(v) <= FIT_NAME_MAX else None


def support_fit(bridge):
    """KINDLER-SUPPORT-FIT: {skill name: {support name: True / False}} from
    the bridge's "support_fit" command, PoB's own answer for each active
    skill of the loaded build (bridge.lua; a support that applies is in the
    skill's effectList). A support PoB did not recognise is absent, never
    guessed. Two active skills of one name (one gem granting several)
    answer True for a support that applies to either. A bridge without the
    command raises like any other bridge error; a malformed reply reads as
    {} (at most FIT_MAX_SKILLS skills and FIT_MAX_SUPPORTS supports each)."""
    got = bridge.request("support_fit")
    rows = got.get("skills") if isinstance(got, dict) else None
    out = {}
    for row in (rows if isinstance(rows, list) else [])[:FIT_MAX_SKILLS]:
        if not isinstance(row, dict):
            continue
        skill = _fit_name(row.get("skill"))
        sups = row.get("supports")
        if skill is None or not isinstance(sups, list):  # {}: an empty Lua list
            continue
        mine = out.setdefault(skill, {})
        for sup in sups[:FIT_MAX_SUPPORTS]:
            if not isinstance(sup, dict) or not isinstance(sup.get("applies"), bool):
                continue
            name = _fit_name(sup.get("name"))
            if name is not None:
                mine[name] = mine.get(name, False) or sup["applies"]
    return {k: v for k, v in out.items() if v}


def _why_row(row):
    """One checked breakdown row {part, hand, text}, or None."""
    if not isinstance(row, dict):
        return None
    part, hand, text = row.get("part"), row.get("hand"), row.get("text")
    if part not in WHY_PARTS or hand not in WHY_HANDS:
        return None
    if (not isinstance(text, str) or not text or len(text) > WHY_TEXT_MAX
            or not all(" " <= c <= "~" for c in text)):
        return None
    return {"part": part, "hand": hand, "text": text}


def why_reply(got):
    """TC-CALC-WHY (decision 0104 item 2): the bridge's calc_why reply,
    checked and bounded: {"found", "groups": {base, increased, more: [row]},
    "partial"}. A malformed row is left out (never repaired); at most
    WHY_MAX_ROWS rows a group, and the reply is cut at a row boundary (the
    last row of the last group first) to WHY_MAX_BYTES; any cut marks it
    partial. An empty Lua list arrives as {} and reads as no rows."""
    if not isinstance(got, dict):
        got = {}
    groups = got.get("groups") if isinstance(got.get("groups"), dict) else {}
    partial = got.get("partial") is True
    out = {}
    for name in WHY_GROUPS:
        rows = groups.get(name)
        rows = rows if isinstance(rows, list) else []
        kept = [r for r in (_why_row(x) for x in rows) if r is not None]
        if len(kept) > WHY_MAX_ROWS:
            kept, partial = kept[:WHY_MAX_ROWS], True
        out[name] = kept
    doc = {"found": got.get("found") is True, "groups": out, "partial": partial}
    while len(json.dumps(doc, separators=(",", ":")).encode("ascii")) > WHY_MAX_BYTES:
        last = next((n for n in reversed(WHY_GROUPS) if out[n]), None)
        if last is None:
            break
        out[last].pop()
        doc["partial"] = True
    return doc


def calc_why(bridge, stat):
    """TC-CALC-WHY: the loaded build's breakdown of `stat` ("dps" or "ehp")
    from the bridge's one calc_why command, through why_reply()."""
    if stat not in WHY_STATS:
        raise ValueError("stat must be one of %s" % (WHY_STATS,))
    return why_reply(bridge.request("calc_why", stat=stat))


def build_fit(calc, build):
    """KINDLER-SUPPORT-FIT: the kindlerplan.Planner `fit`: PoB's support
    applicability for one composed build through the calc callable's `fit`
    (make_calc); {} for a calc without one (a test double)."""
    ask = getattr(calc, "fit", None)
    return ask(build) if callable(ask) else {}


class Provider:
    """The core's calc provider: None while off, else one shared calc.

    `enabled()`: the user's opt-in (local config "tc_calc": true).
    `available()` / `get_bridge()`: default to the real component (imported
    lazily); tests inject doubles. Availability is re-checked at most every
    RECHECK_S while enabled but not yet available."""

    def __init__(self, enabled, available=None, get_bridge=None, clock=time.monotonic,
                 stop=None):
        self.enabled = enabled
        self._available = available
        self._get_bridge = get_bridge
        self._stop = stop  # tests; default: the real shared bridge's shutdown
        self._clock = clock
        self._calc = None
        self._checked = None
        self._lock = threading.Lock()
        # TC-CALC-IDLE: calls in flight and the last use; `_use` orders a
        # stop against the start of a calc call, so a call never meets a
        # process that is being stopped under it
        self._use = threading.Lock()
        self._busy = 0
        self.last_used = None
        # AUDIT-61-REAP-QUIET: quiet calls in flight (held() ignores them)
        # and a stop a reap flagged while one ran; the close waits for the
        # next tick so the loop never blocks on the bridge lock
        self._quiet = 0
        self._stop_flagged = False

    def _real_available(self):
        from . import bridge  # lazy: only with the opt-in on
        return bridge.available()

    def _real_bridge(self):
        from . import bridge
        return bridge.shared()

    def _on(self):
        try:
            return bool(self.enabled())
        except Exception:  # noqa: BLE001 - a bad config reads as off
            return False

    def __call__(self):
        if not self._on():
            # P3-6: turned off while running -> stop the process
            self.close(wait=False)
            return None
        with self._lock:
            if self._calc is not None:
                return self._calc
            now = self._clock()
            if self._checked is not None and now - self._checked < RECHECK_S:
                return None
            self._checked = now
            try:
                ok = (self._available or self._real_available)()
            except Exception:  # noqa: BLE001 - missing pins etc. read as absent
                ok = False
            if not ok:
                return None
            self._calc = self._track(make_calc(self._get_bridge or self._real_bridge))
            self.last_used = now
            return self._calc

    def _track(self, calc):
        """TC-CALC-IDLE: `calc` (and its `raw`) with the use stamped: the
        busy count and last_used. A call on a calc this provider already
        dropped by an idle stop adopts it again, so the process that call
        starts is reaped like any other. While the calc is off a call
        raises CalcDown: a press that began before the switch starts no
        process."""
        def held(fn):
            def call(*args, **kwargs):
                if not self._on():
                    raise CalcDown("calc is off")
                with self._use:
                    self._busy += 1
                    self.last_used = self._clock()
                    self._stop_flagged = False  # a press keeps the calc
                    with self._lock:
                        if self._calc is None:
                            self._calc = tracked
                try:
                    return fn(*args, **kwargs)
                finally:
                    with self._use:
                        self._busy -= 1
                        self.last_used = self._clock()
            return call

        tracked = held(calc)
        if callable(getattr(calc, "as_is", None)):
            tracked.as_is = held(calc.as_is)
        tracked.raw = held(calc.raw)
        if callable(getattr(calc, "fit", None)):  # KINDLER-SUPPORT-FIT
            tracked.fit = held(calc.fit)
        if callable(getattr(calc, "load_read", None)):  # TC-ROT-READ
            tracked.load_read = held(calc.load_read)
        if callable(getattr(calc, "load_fit", None)):  # TC-SUPPORT-RANK
            inner = calc.load_fit

            def quiet_load_fit(xml, keys):
                # no busy count, no last_used stamp, no adoption: a quiet
                # call never holds the calc (decision 0103 item 1); it is
                # counted only so a reap never closes the bridge under it
                with self._use:
                    if self._calc is not tracked or self._stop_flagged:
                        raise CalcDown("calc reaped")
                    self._quiet += 1
                try:
                    return inner(xml, keys, only_running=True)
                finally:
                    with self._use:
                        self._quiet -= 1
            tracked.quiet_load_fit = quiet_load_fit
        if callable(getattr(calc, "why", None)):  # TC-CALC-WHY
            tracked.why = held(calc.why)
        return tracked

    def quiet(self):
        """TC-SUPPORT-RANK (decision 0103 item 1): the held calc's
        quiet_load_fit, or None while this provider holds no calc. It never
        makes a calc (unlike __call__), never stamps last_used and never
        counts as busy, so TC-CALC-IDLE's reap is unchanged by it; a call
        after a reap, or while the process is down, raises CalcDown."""
        with self._lock:
            calc = self._calc
        fn = getattr(calc, "quiet_load_fit", None) if calc is not None else None
        return fn if callable(fn) else None

    def running(self):
        """True while this provider holds a calc (the process may be up)."""
        return self._calc is not None

    def process_up(self):
        """AUDIT-61-WORNGAP-GATE: True only while this provider holds a calc
        and its bridge process is up. running() stays True for a calc that
        provider() made again after a TC-CALC-IDLE reap with no process; the
        reads that must never start the process (decision 0103's window,
        TC-WORN-GAP) and the Checks calc_running fact ask this instead. It
        never makes a calc, a bridge or a process: the real provider only
        peeks at the shared bridge. A bridge with no running() counts as up
        while a calc is held (as calcwire's load_fit does)."""
        if self._calc is None:
            return False
        try:
            if self._get_bridge is None:
                from . import bridge  # lazy, as _real_bridge
                b = bridge.peek_shared()
            else:
                b = self._get_bridge()
        except Exception:  # noqa: BLE001 - no bridge reads as down
            return False
        if b is None:
            return False
        alive = getattr(b, "running", None)
        if not callable(alive):
            return True
        try:
            return bool(alive())
        except Exception:  # noqa: BLE001
            return False

    def held(self):
        """TC-CALC-IDLE: True while a calc call runs or the last one ended
        under PRESS_HOLD_S ago (a press between two of its stages)."""
        if self._busy:
            return True
        last = self.last_used
        return last is not None and self._clock() - last < PRESS_HOLD_S

    def reap(self, idle=False):
        """AREA-AUDIT P3-6, from the core's loop tick: stop the calc process
        once the user turned tc_calc off. Reads the opt-in only while a calc
        is running (no config read when idle). True when it stopped one.

        TC-CALC-IDLE: also stop it after IDLE_STOP_S without a calc call, or
        at once when `idle` (the game is idle, decision 0029), but never
        while a press holds it (held()). The next press or build load makes
        a fresh calc and the process starts behind the first staged card.

        AUDIT-61-REAP-QUIET: a stop due while a quiet call (TC-SUPPORT-RANK)
        is in flight is only flagged and the reap returns at once: no new
        quiet call starts, and the next tick closes the bridge once none is
        in flight (a press in between clears the flag and keeps the calc)."""
        if self._calc is None:
            return False
        on = self._on()
        with self._use:
            if on:
                if self.held():
                    return False
                last = self.last_used
                unused = last is None or self._clock() - last >= IDLE_STOP_S
                if not (idle or unused or self._stop_flagged):
                    return False
            if self._quiet:
                self._stop_flagged = True
                return False
            self._stop_flagged = False
            return self.close(wait=False)

    def close(self, wait=True):
        """Stop the shared bridge process if this provider started one;
        True when it did. `wait` False (the core's tick, a request thread,
        the item-check worker): a call in flight may take seconds to end, so
        the stop runs on a thread of its own."""
        with self._lock:
            started, self._calc = self._calc is not None, None
            self._checked = None  # a later opt-in re-checks at once
        if not started:
            return False
        if self._stop is not None:
            self._stop()
        elif self._get_bridge is None:
            from . import bridge
            bridge.shutdown_shared(wait=wait)
        return True
