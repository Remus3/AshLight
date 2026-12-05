"""TC-ROT-SITUATION (decision 0100 item 6): the per zone, map and boss
situation of the rotation, through the plug seam (decision 0056).

attach(core) makes one Holder (core.rotation) with one rotread.Reader on
the core's calc, adds the "rotation" tick and hooks the item-check press
(core.press_hooks). From published state only:

- town or hideout (or no zone): no rotation;
- a map, or a campaign zone whose guide entry carries a boss (decision
  0043, zoneguide.boss_for): keep-up, packs and the boss line, boss value
  "Boss" (Pinnacle is never set: no checked world_areas field marks a
  pinnacle area, so it is never guessed);
- any other zone: keep-up and packs.

Waystone resists: the mod lines of the newest waystone press are kept in
memory only (never written, exported or reported). On a map entry made at
most WAYSTONE_S after that press, its lines go through the authored rule
table server/al/data/rotation_mods.json (hot reloaded, src and checked per
rule; value read from the line; an unmapped line ignored) into the
situation's enemy<Element>Resist inputs, labelled "from your last waystone
check". A return to the same map keeps them; another map drops them.

The tick asks the Reader (rotread.want) only when the build, the situation
or the calc state moves, or while a read is pending; never within
PRESS_HOLD_S of a press, which cancels a read in flight (rotread cancel),
so a press never waits behind rotation loads. The order (rotation.order)
and its rows (text/rotation.rows) are published as the snapshot's small
"rotation" view; GET /api/rotation answers the whole doc. Nothing is
fetched or sent anywhere; no input to the game.
"""

import json
import re
import threading
import time
from pathlib import Path

from .. import acts, parser, zoneguide
from ..text import rotation as words
from ..theorycraft import gemadvice, kindler, rotation, rotread, rotxml
from ..theorycraft import item as item_mod
from ..theorycraft import waystone as waystone_mod

ORDER = 125  # after plug/progression.py (120); needs only core.builds
TICK = "rotation"
WAYSTONE_S = 600.0      # a waystone press counts for a map entered this soon after
PRESS_HOLD_S = 30.0     # no new read this soon after a press (TC-CALC-IDLE hold)
RETRY_EVERY_S = 2.0     # re-ask an off calc at most this often
MAX_LINES = 24          # waystone mod lines kept (waystone.MAX_MODS)
MODS_FILE = Path(__file__).resolve().parent.parent / "data" / "rotation_mods.json"
MODS_MAX_BYTES = 64 * 1024
RES_MIN, RES_MAX = -200, 200

KIND_NONE, KIND_TOWN, KIND_ZONE, KIND_BOSS, KIND_MAP = "none", "town", "zone", "boss", "map"
SHOW_KINDS = (KIND_ZONE, KIND_BOSS, KIND_MAP)
ELEMENTS = ("Fire", "Cold", "Lightning", "Chaos")


# --- the rule table --------------------------------------------------------------

def _compile(text):
    pat = re.escape(text.strip().lower())
    pat = pat.replace(re.escape("{element}"), "(fire|cold|lightning|chaos)", 1)
    pat = pat.replace(re.escape("#"), r"([+-]?\d+)", 1)
    return re.compile("^" + pat + "$")


def parse_rules(doc):
    """[(rule id, compiled pattern, elements or None)] of a rotation_mods
    document. Raises ValueError on a malformed file (the hot reload keeps
    the last good table)."""
    if not isinstance(doc, dict) or doc.get("schema") != 1:
        raise ValueError("rotation_mods: schema 1 expected")
    rules = doc.get("rules")
    if not isinstance(rules, list):
        raise ValueError("rotation_mods: rules list expected")
    out, seen = [], set()
    for r in rules:
        if not isinstance(r, dict):
            raise ValueError("rotation_mods: a rule is an object")
        rid, text = r.get("id"), r.get("text")
        if not isinstance(rid, str) or not rid or rid in seen:
            raise ValueError("rotation_mods: a unique id is needed")
        seen.add(rid)
        for key in ("src", "checked"):
            if not isinstance(r.get(key), str) or not r[key].strip():
                raise ValueError("rotation_mods: %s needs %s" % (rid, key))
        if not isinstance(text, str) or text.count("#") != 1:
            raise ValueError("rotation_mods: %s needs one # in text" % rid)
        has_el = "{element}" in text
        els = r.get("elements")
        if has_el == (els is not None):
            raise ValueError("rotation_mods: %s needs {element} or elements" % rid)
        if els is not None:
            if (not isinstance(els, list) or not els
                    or any(e not in ELEMENTS for e in els)):
                raise ValueError("rotation_mods: %s has a bad element" % rid)
            els = tuple(els)
        out.append((rid, _compile(text), els))
    return out


def _load_rules(path):
    p = Path(path)
    if p.stat().st_size > MODS_MAX_BYTES:
        raise ValueError("rotation_mods: file too large")
    return parse_rules(json.loads(p.read_bytes().decode("ascii")))


def rules_cache(path=MODS_FILE):
    from .. import hotreload
    return hotreload.Watched(path, _load_rules, name="rotation mod rules",
                             default=list, registry=False)


def resists_from(lines, rules):
    """{element: int} from waystone mod lines and the parsed rule table;
    matches add up per element, a total outside -200..200 is dropped."""
    totals = {}
    for line in lines or ():
        if not isinstance(line, str):
            continue
        low = " ".join(line.lower().split())
        for _rid, pat, els in rules or ():
            m = pat.match(low)
            if m is None:
                continue
            groups = m.groups()
            if els is None:
                # {element} comes first or second: take the word and the number
                word = next(g for g in groups if g.isalpha())
                value = int(next(g for g in groups if not g.isalpha()))
                targets = (word.capitalize(),)
            else:
                value, targets = int(groups[0]), els
            for e in targets:
                totals[e] = totals.get(e, 0) + value
            break  # one rule per line
    return {e: v for e, v in totals.items()
            if RES_MIN <= v <= RES_MAX
            and rotxml.input_attr("enemy%sResist" % e, v) is not None}


def waystone_lines(text):
    """The mod lines of a waystone press, or None for any other text."""
    if not isinstance(text, str) or not text.strip():
        return None
    try:
        parsed = item_mod.parse(text)
    except Exception:  # noqa: BLE001 - a press text never breaks the plug
        return None
    if not parsed.is_item or not waystone_mod.is_waystone(parsed):
        return None
    return list(waystone_mod.mod_lines(text))[:MAX_LINES]


# --- the situation -----------------------------------------------------------------

def situation(area_id, zone, in_hideout, in_town, guide_doc):
    """{"kind", "boss"} from published zone state: town / hideout / no zone
    show nothing; a map or a guided boss zone carry boss "Boss"."""
    if not zone and not area_id:
        return {"kind": KIND_NONE, "boss": None}
    if in_hideout or in_town or parser.is_hideout_area(area_id) \
            or parser.is_town_area(area_id):
        return {"kind": KIND_TOWN, "boss": None}
    if acts.is_endgame(area_id):
        return {"kind": KIND_MAP, "boss": "Boss"}
    if zoneguide.boss_for(guide_doc, area_id, zone) is not None:
        return {"kind": KIND_BOSS, "boss": "Boss"}
    return {"kind": KIND_ZONE, "boss": None}


class Holder:
    def __init__(self, core, reader=None, rules=None, tags=None, clock=time.monotonic,
                 idle=None):
        self.core = core
        self.clock = clock
        self._idle = idle
        self.reader = reader if reader is not None else rotread.Reader(
            calc=self._calc, gates=self._gates, pin=kindler.pob_pin)
        self._rules = rules if rules is not None else rules_cache()
        self._tags = tags if tags is not None else (
            lambda: rotation.pack_index(gemadvice.gems_file(core)))
        self._lock = threading.Lock()
        self._waystone = None      # (press time, [lines]) - memory only
        self._map = None           # (area_id, entered_at, resists) of the map in play
        self._sig = None
        self._answer = None
        self._press_at = None      # monotonic time of the last press
        self._next_retry = 0.0
        self._published = False
        self.doc = None

    # -- seams
    def _calc(self):
        core = self.core
        own = getattr(core, "tc_calc", None)
        if own is not None:
            return own
        provider = getattr(core, "tc_provider", None)
        return provider() if callable(provider) else None

    def _gates(self):
        gates = getattr(self.core, "exposure_gates", None)
        return gates.elements() if gates is not None else ()

    def game_idle(self):
        fn = self._idle if self._idle is not None else getattr(self.core, "game_idle", None)
        try:
            return bool(fn()) if callable(fn) else False
        except Exception:  # noqa: BLE001 - unknown reads as not idle
            return False

    # -- the press hook (core.press_hooks)
    def on_press(self, text, at):
        """One item-check press: cancel a read in flight; keep a waystone's
        mod lines (memory only) with the press time."""
        self._press_at = self.clock()
        try:
            self.reader.cancel()
        except Exception:  # noqa: BLE001
            pass
        lines = waystone_lines(text)
        if lines is not None:
            with self._lock:
                self._waystone = (at, lines)

    def _resists(self, area_id, entered_at):
        """The map's resists and whether they came from a waystone press."""
        with self._lock:
            ws, held = self._waystone, self._map
        if held is not None and held[0] == area_id and held[1] == entered_at:
            return held[2]
        resists = None
        if ws is not None and isinstance(entered_at, (int, float)) \
                and isinstance(ws[0], (int, float)) and 0 <= entered_at - ws[0] <= WAYSTONE_S:
            try:
                rules = self._rules.get()
            except Exception:  # noqa: BLE001
                rules = []
            resists = resists_from(ws[1], rules)
        elif held is not None and held[0] == area_id:
            resists = held[2]  # back from the hideout into the same map
        with self._lock:
            self._map = (area_id, entered_at, resists)
        return resists

    # -- the tick
    def tick(self):
        core = self.core
        st = getattr(core, "state", None)
        if st is None:
            return False
        builds = getattr(core, "builds", None)
        build = getattr(builds, "build", None) if builds is not None else None
        area_id, zone = getattr(st, "area_id", None), getattr(st, "zone", None)
        sit = situation(area_id, zone, getattr(st, "in_hideout", False),
                        getattr(st, "in_town", False), getattr(st, "zone_guide", None))
        resists = None
        if sit["kind"] == KIND_MAP:
            resists = self._resists(area_id, getattr(st, "zone_entered_at", None))
        sit["resists"] = dict(resists or {})
        sit["waystone"] = bool(resists)
        xml = getattr(build, "raw_xml", None) if build is not None else None
        sig = (id(build), zone, area_id, sit["kind"], sit["boss"],
               tuple(sorted(sit["resists"].items())))
        now = self.clock()
        answer = None
        if xml is not None and sit["kind"] in SHOW_KINDS:
            answer = self._ask(xml, sit, self._answer if sig == self._sig else None, now)
        self._sig = sig
        self._answer = answer
        return self._publish(build, sit, answer)

    def _ask(self, xml, sit, prev, now):
        """The Reader answer for this tick: a running read is only polled;
        a new read starts on a change, an off calc is re-asked every
        RETRY_EVERY_S and a read a press cancelled is retried, never within
        PRESS_HOLD_S of a press. While game_idle is true a read in flight
        is cancelled and none starts (TC-CALC-IDLE: the reaped calc is not
        cold-started); the cancelled read is retried once the game wakes."""
        if self.game_idle():
            try:
                self.reader.cancel()
            except Exception:  # noqa: BLE001
                pass
            return prev if prev is not None else {"state": rotread.PENDING, "key": None,
                                                  "result": None}
        state = prev["state"] if prev is not None else None
        stale = False
        if prev is not None and prev["key"] is not None and state == rotread.PENDING:
            prev = self.reader.result(prev["key"])
            state = prev["state"]
            stale = state == rotread.PENDING and self.reader.running() is None
        why = (prev.get("result") or {}).get("why") if prev is not None else None
        need = (prev is None or stale
                or (state == rotread.PENDING and prev["key"] is None)
                or (state == rotread.OFF and now >= self._next_retry)
                or (state == rotread.PARTIAL and why == rotread.WHY_CANCEL))
        if not need:
            return prev
        if self._press_at is not None and now - self._press_at < PRESS_HOLD_S:
            return prev if prev is not None else {"state": rotread.PENDING, "key": None,
                                                  "result": None}
        self._next_retry = now + RETRY_EVERY_S
        return self._want(xml, sit)

    def _want(self, xml, sit):
        try:
            return self.reader.want(xml, {"boss": sit["boss"], "resists": sit["resists"]})
        except Exception:  # noqa: BLE001 - a broken read is a failed read
            return {"state": rotread.FAILED, "key": None, "result": None}

    def _publish(self, build, sit, answer):
        if build is None:
            doc = None
        else:
            show = sit["kind"] in SHOW_KINDS and answer is not None
            model = None
            rows = []
            if show:
                try:
                    tags = self._tags()
                except Exception:  # noqa: BLE001
                    tags = None
                model = rotation.order(answer, tags)
                rows = words.rows(model, boss=sit["boss"] is not None)
            key = "%s|%s|%s|%s" % (sit["kind"], sit["boss"] or "",
                                   ",".join("%s%d" % kv for kv in sorted(sit["resists"].items())),
                                   model["state"] if model else "")
            doc = {"key": key, "kind": sit["kind"], "show": show,
                   "state": model["state"] if model else None, "rows": rows,
                   "boss": sit["boss"], "waystone": sit["waystone"],
                   "note": words.WAYSTONE if (show and sit["waystone"]) else None,
                   "model": model, "resists": sit["resists"]}
        with self._lock:
            changed = doc != self.doc
            self.doc = doc
        st = self.core.state
        view = summary(doc)
        if hasattr(st, "publish") and (view is not None or self._published):
            st.publish("rotation", view)
            self._published = True
        return changed

    def get(self):
        with self._lock:
            return self.doc


def summary(doc):
    """The snapshot's small "rotation" view (no model, no resist values)."""
    if doc is None:
        return None
    return {k: doc[k] for k in ("key", "kind", "show", "state", "rows", "boss",
                                "waystone", "note")}


def attach(core):
    holder = Holder(core)
    core.rotation = holder
    hooks = getattr(core, "press_hooks", None)
    if isinstance(hooks, list):
        hooks.append(holder.on_press)
    core.add_tick(TICK, holder.tick)


def get_rotation(req, query, extra):
    holder = getattr(req.server.core, "rotation", None)
    doc = holder.get() if holder is not None else None
    return req._json(200, doc if doc is not None else {"key": None}, extra)


ROUTES = {
    ("GET", "/api/rotation"): get_rotation,
}
