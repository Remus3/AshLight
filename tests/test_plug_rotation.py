"""TC-ROT-SITUATION (decision 0100 item 6): the rotation situation plug.

Fake Reader and fake core only: no calc, no bridge, no file written. The
waystone texts are hand-written in the PoE2 Ctrl+C shape (research 0003),
our own fixtures; names and values are invented.
"""

import json
from pathlib import Path

import pytest

from server.al import plug as plug_pkg
from server.al import state as state_mod
from server.al import zoneguide
from server.al.plug import rotation as plug
from server.al.text import rotation as words
from server.al.theorycraft import rotread

ROOT = Path(__file__).resolve().parent.parent

GUIDE = {"acts": {"G1": {"zones": {
    "The Boss Den": {"objective": "Kill it", "boss": {"element": "cold",
                                                     "src": "log", "checked": "2026-11-29"}},
    "Open Field": {"objective": "Walk"},
    "Skipped Place": {"skip": True, "src": "log", "checked": "2026-11-29"}}}}}

WAYSTONE = """Item Class: Waystones
Rarity: Rare
Grim Path
Waystone (Tier 15)
--------
Waystone Tier: 15
--------
Item Level: 79
--------
Monsters have +25% to Fire Resistance
Monsters have +10% to all Elemental Resistances
Monsters have 210% increased Critical Hit Chance
--------
Can be used in a Map Device, allowing you to enter a Map. Waystones can only be used once.
"""

RING = """Item Class: Rings
Rarity: Rare
Grim Loop
Ruby Ring
--------
Item Level: 70
--------
+30% to Fire Resistance
"""

READ = {"state": "final", "why": "", "loads": 3, "boss": None, "exposure": [],
        "skills": [{"group": 1, "name": "Fireball", "packs": {"TotalDPS": 900.0},
                    "boss": {"TotalDPS": 950.0}},
                   {"group": 2, "name": "Frost Bomb", "packs": {"TotalDPS": 50.0,
                                                                 "Duration": 4.0},
                    "boss": None}],
        "setup": [{"group": 2, "name": "Frost Bomb", "top": 1, "with": 900.0,
                   "without": 700.0}]}


# --- the pure parts ----------------------------------------------------------------

def test_situation_follows_published_zone_state():
    s = plug.situation
    assert s(None, None, False, False, GUIDE) == {"kind": "none", "boss": None}
    assert s("G1_town", "Clearfell Encampment", False, True, GUIDE)["kind"] == "town"
    assert s("HideoutFelled", "Felled Hideout", True, False, GUIDE)["kind"] == "town"
    assert s("MapCrypt", "Crypt", False, False, GUIDE) == {"kind": "map", "boss": "Boss"}
    assert s("G1_5", "The Boss Den", False, False, GUIDE) == {"kind": "boss", "boss": "Boss"}
    assert s("G1_2", "Open Field", False, False, GUIDE) == {"kind": "zone", "boss": None}
    assert s("G1_3", "Skipped Place", False, False, GUIDE)["kind"] == "zone"
    # never Pinnacle: no checked snapshot field marks one
    assert "Pinnacle" not in repr([s("MapUberBoss", "X", False, False, GUIDE)])


def test_boss_for_reads_only_campaign_guide_entries():
    assert zoneguide.boss_for(GUIDE, "G1_5", "The Boss Den ") == "cold"
    assert zoneguide.boss_for(GUIDE, "G1_2", "Open Field") is None
    assert zoneguide.boss_for(GUIDE, "MapCrypt", "The Boss Den") is None
    assert zoneguide.boss_for(None, "G1_5", "The Boss Den") is None
    assert zoneguide.boss_for(GUIDE, "G1_5", "") is None


def test_the_shipped_rule_table_parses_with_src_and_checked():
    doc = json.loads((ROOT / "server" / "al" / "data" / "rotation_mods.json")
                     .read_bytes().decode("ascii"))
    rules = plug.parse_rules(doc)
    assert len(rules) == len(doc["rules"]) >= 1
    for r in doc["rules"]:
        assert r["src"].strip() and r["checked"].strip()
    assert plug.rules_cache().get()  # the hot reloaded copy reads the same file


@pytest.mark.parametrize("bad", [
    {"schema": 2, "rules": []},
    {"schema": 1, "rules": [{"id": "a", "text": "x # y {element}", "checked": "d"}]},
    {"schema": 1, "rules": [{"id": "a", "text": "x ## {element}", "src": "s",
                             "checked": "d"}]},
    {"schema": 1, "rules": [{"id": "a", "text": "x #", "src": "s", "checked": "d"}]},
    {"schema": 1, "rules": [{"id": "a", "text": "x #", "elements": ["Physical"],
                             "src": "s", "checked": "d"}]},
    {"schema": 1, "rules": [{"id": "a", "text": "x # {element}", "src": "s", "checked": "d"},
                            {"id": "a", "text": "y # {element}", "src": "s",
                             "checked": "d"}]},
])
def test_a_malformed_rule_table_is_refused(bad):
    with pytest.raises(ValueError):
        plug.parse_rules(bad)


def _rules():
    return plug.parse_rules({"schema": 1, "rules": [
        {"id": "one", "text": "monsters have #% to {element} resistance",
         "src": "s", "checked": "d"},
        {"id": "all", "text": "monsters have #% to all elemental resistances",
         "elements": ["Fire", "Cold", "Lightning"], "src": "s", "checked": "d"}]})


def test_resists_are_read_from_the_lines_and_never_invented():
    r = plug.resists_from(["Monsters have +25% to Fire Resistance",
                           "Monsters have +10% to all Elemental Resistances",
                           "Monsters have -5% to Chaos Resistance",
                           "Monsters have 210% increased Critical Hit Chance"], _rules())
    assert r == {"Fire": 35, "Cold": 10, "Lightning": 10, "Chaos": -5}
    assert plug.resists_from(["Area has patches of Chilled Ground"], _rules()) == {}
    assert plug.resists_from(["Monsters have +250% to Cold Resistance"], _rules()) == {}
    assert plug.resists_from(None, _rules()) == {}


def test_waystone_lines_come_only_from_a_waystone_press():
    lines = plug.waystone_lines(WAYSTONE)
    assert "Monsters have +25% to Fire Resistance" in lines
    assert plug.waystone_lines(RING) is None
    assert plug.waystone_lines("") is None
    assert plug.waystone_lines(None) is None


# --- the holder -------------------------------------------------------------------

class _Reader:
    def __init__(self, state="final", doc=READ):
        self.asked = []
        self.cancels = 0
        self.state = state
        self.doc = doc

    def want(self, xml, situation, wait=False):
        self.asked.append((xml, json.loads(json.dumps(situation))))
        if self.state == "off":
            return {"state": "off", "key": None, "result": None}
        if self.state == "pending":
            return {"state": "pending", "key": ("k",), "result": None}
        return {"state": self.state, "key": ("k",), "result": self.doc}

    def result(self, key):
        if self.state == "pending":
            return {"state": "pending", "key": key, "result": None}
        return {"state": self.state, "key": key, "result": self.doc}

    def running(self):
        return ("k",) if self.state == "pending" else None

    def cancel(self):
        self.cancels += 1
        return True


class _Build:
    raw_xml = "<PathOfBuilding2/>"


class _Builds:
    def __init__(self, build=None):
        self.build = build


class _Core:
    def __init__(self, build=None):
        self.state = state_mod.SessionState()
        self.state.zone_guide = GUIDE
        self.builds = _Builds(build)
        self.ticks = []
        self.press_hooks = []

    def add_tick(self, name, fn=None):
        self.ticks.append((name, fn))


def _holder(core, reader=None, clock=None):
    return plug.Holder(core, reader=reader or _Reader(), rules=_FixedRules(),
                       tags=lambda: {"fireball"}, clock=clock or (lambda: 1000.0))


class _FixedRules:
    def get(self):
        return _rules()


def _enter(core, area_id, zone, at, hideout=False, town=False):
    st = core.state
    st.area_id, st.zone, st.zone_entered_at = area_id, zone, at
    st.in_hideout, st.in_town = hideout, town


def test_attach_hooks_the_press_and_adds_one_tick():
    core = _Core()
    plug.attach(core)
    assert [n for n, _ in core.ticks] == ["rotation"]
    assert core.press_hooks == [core.rotation.on_press]
    assert plug.ROUTES == {("GET", "/api/rotation"): plug.get_rotation}
    assert plug.ORDER > 0


def test_no_build_publishes_nothing_and_asks_nothing():
    core = _Core()
    reader = _Reader()
    h = _holder(core, reader)
    _enter(core, "G1_2", "Open Field", 10.0)
    h.tick()
    assert reader.asked == []
    assert "rotation" not in core.state.snapshot()


def test_town_shows_no_rotation_and_a_zone_entry_asks_by_itself():
    core = _Core(_Build())
    reader = _Reader()
    h = _holder(core, reader)
    _enter(core, "G1_town", "Clearfell Encampment", 10.0, town=True)
    h.tick()
    view = core.state.snapshot()["rotation"]
    assert view["kind"] == "town" and view["show"] is False and view["rows"] == []
    assert reader.asked == []
    # a plain zone: keep-up and packs, no boss row
    _enter(core, "G1_2", "Open Field", 20.0)
    h.tick()
    assert reader.asked == [("<PathOfBuilding2/>", {"boss": None, "resists": {}})]
    view = core.state.snapshot()["rotation"]
    assert view["show"] is True and view["state"] == "final"
    assert view["rows"] == words.rows(h.get()["model"], boss=False)
    assert not any(r.startswith("Boss skill") for r in view["rows"])
    # the same zone: no new ask, no version bump
    v = core.state.version
    h.tick()
    assert len(reader.asked) == 1 and core.state.version == v
    # a guided boss zone: the boss line
    _enter(core, "G1_5", "The Boss Den", 30.0)
    h.tick()
    assert reader.asked[-1][1] == {"boss": "Boss", "resists": {}}
    assert core.state.snapshot()["rotation"]["boss"] == "Boss"


def test_a_waystone_press_under_ten_minutes_sets_the_map_resists():
    core = _Core(_Build())
    reader = _Reader()
    clock = [5000.0]
    h = _holder(core, reader, clock=lambda: clock[0])
    h.on_press(WAYSTONE, 100.0)
    assert reader.cancels == 1
    clock[0] += plug.PRESS_HOLD_S + 1
    _enter(core, "MapCrypt", "Crypt", 100.0 + plug.WAYSTONE_S - 1)
    h.tick()
    sit = reader.asked[-1][1]
    assert sit == {"boss": "Boss", "resists": {"Fire": 35, "Cold": 10, "Lightning": 10}}
    view = core.state.snapshot()["rotation"]
    assert view["waystone"] is True and view["note"] == words.WAYSTONE
    # the snapshot never carries the lines or the values
    assert "resists" not in view and "model" not in view
    assert "Monsters" not in json.dumps(core.state.snapshot())
    # a hideout trip and back into the same map keeps them
    _enter(core, "HideoutFelled", "Felled Hideout", 900.0, hideout=True)
    h.tick()
    assert core.state.snapshot()["rotation"]["show"] is False
    _enter(core, "MapCrypt", "Crypt", 2000.0)
    h.tick()
    assert reader.asked[-1][1]["resists"] == {"Fire": 35, "Cold": 10, "Lightning": 10}
    # another map, long after the press: no resists
    _enter(core, "MapBog", "Bog", 3000.0)
    h.tick()
    assert reader.asked[-1][1] == {"boss": "Boss", "resists": {}}
    assert core.state.snapshot()["rotation"]["note"] is None


def test_an_old_or_later_waystone_press_does_not_count():
    core = _Core(_Build())
    reader = _Reader()
    clock = [5000.0]
    h = _holder(core, reader, clock=lambda: clock[0])
    h.on_press(WAYSTONE, 100.0)
    clock[0] += plug.PRESS_HOLD_S + 1
    _enter(core, "MapCrypt", "Crypt", 100.0 + plug.WAYSTONE_S + 1)
    h.tick()
    assert reader.asked[-1][1]["resists"] == {}
    # a press after the entry is for the next map, not this one
    h.on_press(WAYSTONE, 900.0)
    clock[0] += plug.PRESS_HOLD_S + 1
    _enter(core, "MapBog", "Bog", 850.0)
    h.tick()
    assert reader.asked[-1][1]["resists"] == {}


def test_a_press_cancels_and_holds_new_reads():
    core = _Core(_Build())
    reader = _Reader()
    clock = [5000.0]
    h = _holder(core, reader, clock=lambda: clock[0])
    h.on_press(RING, 10.0)
    assert reader.cancels == 1
    _enter(core, "G1_2", "Open Field", 20.0)
    h.tick()
    assert reader.asked == []  # held: the press's calc stages go first
    assert core.state.snapshot()["rotation"]["state"] == "pending"
    clock[0] += plug.PRESS_HOLD_S
    h.tick()
    assert len(reader.asked) == 1


def test_an_idle_game_cancels_the_read_and_starts_none():
    # AUDIT-61-CALC-IDLE-READS: while game_idle is true (decision 0029) a
    # read in flight is cancelled and no load starts, so TC-CALC-IDLE's reap
    # is not undone; the read resumes by itself once the game wakes.
    core = _Core(_Build())
    idle = [False]
    core.game_idle = lambda: idle[0]
    reader = _Reader(state="pending")
    h = _holder(core, reader)
    _enter(core, "G1_2", "Open Field", 20.0)
    h.tick()
    assert len(reader.asked) == 1
    idle[0] = True
    reader.state = "partial"
    reader.doc = {"why": rotread.WHY_CANCEL}
    h.tick()
    h.tick()
    assert reader.cancels >= 1 and len(reader.asked) == 1
    # a new zone while idle still asks nothing
    _enter(core, "G1_5", "The Boss Den", 30.0)
    h.tick()
    assert len(reader.asked) == 1
    idle[0] = False
    reader.state = "final"
    reader.doc = READ
    h.tick()
    assert len(reader.asked) == 2
    assert reader.asked[-1][1] == {"boss": "Boss", "resists": {}}


def test_a_running_read_is_polled_not_restarted():
    core = _Core(_Build())
    reader = _Reader(state="pending")
    h = _holder(core, reader)
    _enter(core, "G1_2", "Open Field", 20.0)
    h.tick()
    h.tick()
    assert len(reader.asked) == 1
    assert core.state.snapshot()["rotation"]["rows"] == [words.PENDING]
    reader.state = "final"
    h.tick()
    assert len(reader.asked) == 1
    assert core.state.snapshot()["rotation"]["state"] == "final"


def test_calc_off_shows_the_one_sentence_and_is_reasked_slowly():
    core = _Core(_Build())
    reader = _Reader(state="off")
    clock = [5000.0]
    h = _holder(core, reader, clock=lambda: clock[0])
    _enter(core, "G1_2", "Open Field", 20.0)
    h.tick()
    assert core.state.snapshot()["rotation"]["rows"] == [words.OFF]
    h.tick()
    assert len(reader.asked) == 1
    clock[0] += plug.RETRY_EVERY_S
    h.tick()
    assert len(reader.asked) == 2


def test_the_real_reader_reads_off_without_a_calc():
    core = _Core(_Build())
    core.tc_calc = None
    core.tc_provider = lambda: None
    h = plug.Holder(core, rules=_FixedRules(), tags=lambda: None)
    assert isinstance(h.reader, rotread.Reader)
    _enter(core, "G1_2", "Open Field", 20.0)
    h.tick()
    assert core.state.snapshot()["rotation"]["rows"] == [words.OFF]


class _Req:
    def __init__(self, core):
        self.server = type("S", (), {"core": core})()

    def _json(self, code, doc, extra):
        return code, doc


def test_the_route_answers_the_whole_doc():
    core = _Core(_Build())
    assert plug.get_rotation(_Req(core), {}, {}) == (200, {"key": None})
    h = _holder(core)
    core.rotation = h
    _enter(core, "G1_5", "The Boss Den", 20.0)
    h.tick()
    code, doc = plug.get_rotation(_Req(core), {}, {})
    assert code == 200 and doc["kind"] == "boss"
    # the fake read carried no boss inputs: no boss row is guessed
    assert doc["model"]["boss"] is None and doc["rows"]
    assert doc["model"]["packs"] == [{"name": "Fireball"}]
    assert doc["model"]["keep"] == [{"name": "Frost Bomb", "every_s": 4.0,
                                     "source": "Duration"}]


def test_the_plug_is_discovered_with_its_route():
    found = {m[1]: m[2] for m in plug_pkg.modules()}
    mod = next(m for n, m in found.items() if n.endswith("rotation"))
    # Compare against the module discovery imported: a plug_pkg.reset() in
    # an earlier test of the same worker re-imports the plug modules, so
    # the module object imported at the top of this file can be stale.
    assert plug_pkg.route("GET", "/api/rotation") is mod.get_rotation
    assert mod.__name__ == plug.__name__


def test_the_core_runs_press_hooks_and_survives_a_failing_one():
    from server.al import core as core_mod
    seen = []

    class C:
        press_hooks = [lambda t, a: (_ for _ in ()).throw(RuntimeError("x")),
                       lambda t, a: seen.append((t, a))]
    core_mod.Core._press_hooks(C(), "text", 5.0)
    assert seen == [("text", 5.0)]


def test_the_waystone_note_is_ascii_and_short():
    assert words.WAYSTONE == "Enemy resistances from your last waystone check."
    assert words.WAYSTONE.isascii() and len(words.WAYSTONE) <= words.ROW_MAX
    assert "!" not in words.WAYSTONE
