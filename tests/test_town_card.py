"""TOWN-CARD-FIX: in a town the overlay zone card and the dashboard give no
level advice and name the next main-path zone from the zones the character
entered (decision 0043 amendment 2026-12-23). Invented log lines go through
the parser; no game file is read."""

import json

import pytest

from server.al import parser, playcards, resume, underlevel, zoneguide
from server.al.state import SessionState
from server.al.text.common import CARD_LINE
from server.al.text.overlaycard import zone_lines
from server.al.theorycraft import datacredit

SHIPPED = zoneguide.load()
T0 = 70000.0
OPEN = "2026/11/16 20:00:00 ***** LOG FILE OPENING *****"

# area id: (name, level, linked area ids); a town id holds "_town"
AREAS = {
    "G1_1": ("The Riverbank", 1, ["G1_town"]),
    "G1_town": ("Clearfell Encampment", 15, ["G1_1", "G1_2", "G2_1"]),
    "G1_2": ("Clearfell", 2, ["G1_town", "G1_3", "G1_4"]),
    "G1_3": ("Mud Burrow", 3, ["G1_2"]),
    "G1_4": ("The Grelwood", 4, ["G1_2", "G1_5", "G1_6"]),
    "G1_5": ("The Red Vale", 5, ["G1_4"]),
    "G1_6": ("The Grim Tangle", 6, ["G1_4", "G1_7"]),
    "G1_7": ("Cemetery of the Eternals", 7, ["G1_6", "G1_8", "G1_9", "G1_11"]),
    "G1_8": ("Mausoleum of the Praetor", 8, ["G1_7"]),
    "G1_9": ("Tomb of the Consort", 8, ["G1_7"]),
    "G1_11": ("Hunting Grounds", 10, ["G1_7"]),
    "G1_12": ("Freythorn", 11, []),
    "G1_15": ("Ogham Manor", 15, []),
    "G2_1": ("Vastiri Outskirts", 16, ["G1_town", "G2_town"]),
    "G2_town": ("The Ardura Caravan", 32, ["G2_1", "G2_10_1", "G2_3", "G2_2", "G2_13",
                                           "G2_4_1", "G2_5_1", "G2_6", "G2_8"]),
    "G2_10_1": ("Mawdun Quarry", 17, ["G2_town", "G2_10_2"]),
    "G2_10_2": ("Mawdun Mine", 18, ["G2_10_1"]),
    "G2_3": ("The Halani Gates", 20, ["G2_town", "G2_2"]),
    "G2_2": ("Traitor's Passage", 19, ["G2_town", "G2_3"]),
    "G2_13": ("Trial of the Sekhemas", 22, ["G2_town"]),
    "G2_4_1": ("Keth", 21, ["G2_town", "G2_4_2"]),
    "G2_4_2": ("The Lost City", 22, ["G2_4_1", "G2_4_3"]),
    "G2_4_3": ("Buried Shrines", 23, ["G2_4_2"]),
    "G2_5_1": ("Mastodon Badlands", 21, ["G2_town"]),
    "G2_6": ("Valley of the Titans", 21, ["G2_town", "G2_7"]),
    "G2_7": ("The Titan Grotto", 22, ["G2_6"]),
    "G2_8": ("Deshar", 28, ["G2_town"]),
    "G3_1": ("Sandswept Marsh", 33, ["G2_town", "G3_town"]),
    "G3_town": ("Ziggurat Encampment", 44, ["G3_1", "G3_3"]),
    "G3_3": ("Jungle Ruins", 34, ["G3_town", "G3_4"]),
    "G3_4": ("The Venom Crypts", 35, ["G3_3"]),
    "G4_town": ("Kingsmarch", 53, []),
    "G4_1_1": ("Isle of Kin", 46, ["G4_town"]),
    "G5_1": ("Oriath Harbour", 54, ["G5_town"]),
    "G5_town": ("The Hideaway", 60, ["G5_1", "G5_2"]),
    "G5_2": ("Slums of Theopolis", 54, ["G5_town"]),
    "G5_16": ("Square of the Saviour", 60, ["G6_town"]),
    "G6_town": ("All That Remains", 64, ["G5_16", "G6_1"]),
    "G6_1": ("Corrupted Expanse", 61, ["G6_town"]),
}
GRAPH = zoneguide.graph_from_doc({
    k: {"name": n, "connections": links, "is_town": "_town" in k, "has_waypoint": True}
    for k, (n, _lv, links) in AREAS.items()})
CARAVAN_21 = ("G2_1", "G2_town", "G2_10_1", "G2_10_2", "G2_3", "G2_2", "G2_4_1")


def _up(level, name="Emberwright"):
    return (f"2026/11/16 20:00:01 900 1a2b3c4d [INFO Client 4242] : {name} (Witch) "
            f"is now level {level}")


def _go(area_id, level=None, name=None):
    row = AREAS.get(area_id, (name, level, ()))
    return [f"2026/11/16 20:00:04 1200 2b3c4d5e [DEBUG Client 4242] Generating level "
            f"{level or row[1]} area \"{area_id}\" with seed 1234567",
            f"2026/11/16 20:00:05 1300 2b3c4d5e [INFO Client 4242] [SCENE] Set Source "
            f"[{name or row[0]}]"]


def _route(*ids):
    return [line for i in ids for line in _go(i)]


def _state(graph=GRAPH):
    st = SessionState(clock=lambda: T0)
    st.set_zone_guide(guide=SHIPPED, graph=graph)
    return st


def _feed(st, *lines):
    for line in lines:
        ev = parser.parse_line(line)
        assert ev is not None, line
        ev["recv_ts"] = T0
        st.apply(ev)
    return st.snapshot()


def _in_town(ids, town, level=21, graph=GRAPH):
    """The snapshot of a character that entered `ids`, then came to `town`
    in a new game run (so the zone card may show again)."""
    st = _state(graph)
    _feed(st, OPEN, _up(level), *_route(*ids))
    return _feed(st, OPEN, *_route(town))


def _next(ids, town, graph=GRAPH):
    return _in_town(ids, town, graph=graph)["zone_guide"]["next"]


def _words(snap):
    c = snap["card"] or {}
    return [c.get("head"), c.get("line2"), c.get("line3")]


def test_level_21_in_the_act_2_town():
    snap = _in_town(CARAVAN_21, "G2_town")
    g = snap["zone_guide"]
    assert g["advice"] is None and snap["underlevel"] is None
    assert g["next"] == "The Lost City"
    assert _words(snap) == ["The Ardura Caravan", "After Keth:", "The Lost City"]
    rows = [r["text"] for r in playcards.town_block(snap)["rows"]]
    assert "After Keth: The Lost City." in rows
    assert not any(r.startswith("Next:") for r in rows)
    assert not any("Mawdun Quarry" in r for r in rows)
    assert "level" not in json.dumps(rows + _words(snap)).lower()


@pytest.mark.parametrize("level", (1, 21, 90))
def test_no_town_or_hideout_gives_level_advice(level):
    """Under, near and over the area level: none of the three leans."""
    towns = [(k, v[0], v[1]) for k, v in AREAS.items() if "_town" in k]
    towns += [("P1_town", "Some Refuge", 60), ("C_G1_town", "Clearfell Encampment", 50),
              ("G_Endgame_Town", "The Ziggurat Refuge", 65),
              ("HideoutFelled", "Felled Hideout", 65),
              ("PlayerAtlasHideout", "Player Hideout", 65)]
    for area_id, name, area_level in towns:
        st = _state()
        snap = _feed(st, OPEN, _up(level), *_go(area_id, area_level, name))
        assert snap["underlevel"] is None, area_id
        assert (snap["zone_guide"] or {}).get("advice") is None, area_id
        assert "level" not in " ".join(w or "" for w in _words(snap)), area_id


def test_a_town_known_only_by_the_snapshot_flag_gives_no_advice():
    graph = {"G7_9": {"name": "Quiet Camp", "waypoint": True, "town": True, "links": []}}
    g = zoneguide.view(SHIPPED, graph, "G7_9", "Quiet Camp", False, 1, 50, None)
    assert g["advice"] is None


def test_a_fighting_zone_still_warns():
    snap = _feed(_state(), OPEN, _up(10), *_go("G2_4_1"))
    assert snap["underlevel"]["gap"] == 11
    assert snap["zone_guide"]["advice"]["mode"] == "clear"
    assert _words(snap)[2] == "11 levels under: clear it"


@pytest.mark.parametrize("area_id, name", (
    ("MapHideoutShoreline_Claimable", "Shoreline Hideout"),
    ("Delirium_Act1Town", "Simulacrum of Delusion")))
def test_a_fighting_area_with_a_town_or_hideout_word_still_warns(area_id, name):
    snap = _feed(_state(), OPEN, _up(30), *_go(area_id, 46, name))
    assert snap["underlevel"]["gap"] == 16


def test_the_name_decides_only_without_an_area_id():
    assert underlevel.view(1, 30, None, "Felled Hideout", False) is None
    assert underlevel.view(1, 30, "MapX", "Old Town Walls", False)["gap"] == 29


def test_first_visits_keep_the_authored_next():
    assert _next(("G1_1",), "G1_town") == "Clearfell"
    assert _next(("G2_1",), "G2_town") == "Mawdun Quarry"
    snap = _in_town(("G2_1",), "G2_town")
    assert _words(snap) == ["Town: use the desert map", "Next: Mawdun Quarry", ""]
    # the short already says the next zone: the card names the town instead
    snap = _in_town(("G5_1",), "G5_town")
    assert _words(snap) == ["The Hideaway", "Next: Slums of Theopolis", ""]


def test_a_side_area_never_moves_the_next_zone():
    path = ("G1_1", "G1_town", "G1_2", "G1_3")
    assert _next(path, "G1_town") == "The Grelwood"
    assert _next(path + ("G1_12",), "G1_town") == "The Grelwood"
    assert _next(("G3_1", "G3_town", "G3_3", "G3_4"), "G3_town") == "Infested Barrens"


def test_a_skipped_zone_shows_a_next_only_when_the_way_is_known():
    # Mud Burrow skipped: the Cemetery is reached through the Grim Tangle
    path = ("G1_1", "G1_town", "G1_2", "G1_4")
    path += ("G1_5", "G1_6")
    assert _next(path, "G1_town") == "Cemetery of the Eternals"
    assert _next(path, "G1_town", graph={}) is None
    # Titans first: Keth is still open, so Deshar would be a guess
    path = ("G2_1", "G2_town", "G2_10_1", "G2_10_2", "G2_3", "G2_2", "G2_6", "G2_7")
    snap = _in_town(path, "G2_town")
    assert snap["zone_guide"]["next"] is None and snap["card"] is None


def test_an_unknown_past_names_no_next_zone():
    for town in ("G1_town", "G2_town", "G3_town", "G5_town", "G6_town"):
        snap = _in_town((), town)
        assert snap["zone_guide"]["next"] is None, town
        assert snap["card"] is None, town
        assert "Next:" not in json.dumps(playcards.town_block(snap)), town
        assert zoneguide.view(SHIPPED, {}, town, AREAS[town][0], False, 1, 1,
                              None)["next"] is None


def test_act_4_is_any_order_so_no_next_zone():
    snap = _in_town(("G4_1_1",), "G4_town")
    assert snap["zone_guide"]["next"] is None
    assert snap["zone_guide"]["objective"].startswith("Town: sail")


def test_the_next_act_and_a_return_to_an_earlier_act():
    act1 = [n for n, z in SHIPPED["acts"]["G1"]["zones"].items() if z.get("next")]
    book = zoneguide.Visits({"G1": act1})

    def nxt(visits):
        return zoneguide.view(SHIPPED, GRAPH, "G1_town", "Clearfell Encampment",
                              False, 15, 15, visits)["next"]
    assert nxt(book) == "Vastiri Outskirts"
    book.add("G2", "Vastiri Outskirts")
    assert nxt(book) is None
    # a later act is under way: the earlier town names nothing, even with gaps
    assert nxt(zoneguide.Visits({"G1": act1[:3], "G2": ["Keth"]})) is None
    # act 5 done, in the act 6 town
    assert _next(("G5_16",), "G6_town") == "Corrupted Expanse"


def test_every_listed_zone_visited_names_nothing():
    everything = zoneguide.Visits({k: list(a["zones"]) for k, a in SHIPPED["acts"].items()})
    for town in ("G1_town", "G2_town", "G3_town", "G4_town", "G5_town", "G6_town"):
        g = zoneguide.view(SHIPPED, GRAPH, town, AREAS[town][0], False, 50, 50, everything)
        assert g["next"] is None, town


def test_town_words_never_name_a_passed_zone():
    """The authored goal and short of a town name its first next zone; once
    that is entered neither may say it."""
    for town, first in (("G1_town", "G1_2"), ("G3_town", "G3_3"), ("G5_town", "G5_2"),
                        ("G6_town", "G6_1")):
        before = {"G1_town": "G1_1", "G3_town": "G3_1", "G5_town": "G5_1",
                  "G6_town": "G5_16"}[town]
        snap = _in_town((before, town, first), town)
        g = snap["zone_guide"]
        said = json.dumps([g["objective"], g["short"], g["line"], g["next"],
                           g["layout"]]).replace(AREAS[town][0], "")
        assert AREAS[first][0] not in said, town
        # from the guide: in act 6 the act card holds the slot over this one
        assert g["next"] and zone_lines(g)[1] == f"After {AREAS[first][0]}:", town
        assert "jungle exit" not in said, town
        assert (g["layout"] is None) == (town != "G1_town"), town


def test_a_character_switch_uses_that_characters_zones():
    book = zoneguide.VisitBook()
    for name, ids in (("Ash", CARAVAN_21), ("Birch", ("G2_1", "G2_town"))):
        for i in ids:
            book.visit(name, i, AREAS[i][0])
    st = _state()
    st.load_visits(book.to_doc())
    st.set_character("Ash")
    _feed(st, *_route("G2_town"))
    assert st.snapshot()["zone_guide"]["next"] == "The Lost City"
    st.set_character("Birch")
    assert st.snapshot()["zone_guide"]["next"] == "Mawdun Quarry"


def test_a_core_restart_rebuilds_the_same_next_zone(tmp_path):
    log = tmp_path / "Client.txt"
    lines = [OPEN, _up(21), *_route(*CARAVAN_21), *_route("G2_town")]
    log.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    st = _state()
    st.restore(resume.state_fields(resume.scan(log), now=T0))
    g = st.snapshot()["zone_guide"]
    assert g["zone"] == "The Ardura Caravan"
    assert g["next"] == "The Lost City" and g["advice"] is None


def test_a_fighting_zone_keeps_its_authored_next():
    """Outside a town `next` is the way on from this zone, visited or not."""
    st = _state()
    snap = _feed(st, OPEN, _up(21), *_route("G2_10_1", "G2_10_2", "G2_10_1"))
    assert snap["zone_guide"]["next"] == "Mawdun Mine"


def _pairs():
    """Every (after, next) a town can show: each main path walked in file
    order and, for a zone with parts, in the other order too."""
    out = set()
    for key, act in SHIPPED["acts"].items():
        path = [n for n, z in act["zones"].items()
                if z.get("objective") and z.get("main") is not False]
        out |= set(zip(path, path[1:]))
        parts = [n for n in path if act["zones"][n].get("part_of")]
        for order in (path, [n for n in path if n not in parts] + parts[::-1]):
            for n in range(1, len(order) + 1):
                v = zoneguide.Visits({key: order[:n]})
                out.add(zoneguide.town_next(SHIPPED, GRAPH, key, "", v))
    return {(a, n) for a, n in out if a and n}


def test_town_lines_fit_for_every_furthest_and_next_zone():
    """The card and the dashboard rows name both zones whole: a pair too
    long for one row takes two."""
    pairs = _pairs()
    assert ("Cemetery of the Eternals", "Mausoleum of the Praetor") in pairs
    split = 0
    zones = {n: z for act in SHIPPED["acts"].values() for n, z in act["zones"].items()}
    for after, nxt in pairs:
        back = zones[after].get("part_of") == nxt
        g = {"kind": "campaign", "town": True, "short": "", "zone": "Clearfell Encampment",
             "after": after, "next": nxt, "back": back}
        head, line2, line3 = zone_lines(g)
        assert head == "Clearfell Encampment" and line3 == nxt
        lead = f"After {after}:"
        assert line2 == (lead if len(lead) <= CARD_LINE else
                         "Then back to:" if back else "After your furthest zone:")
        assert all(len(t) <= CARD_LINE for t in (head, line2, line3)), nxt
        rows = playcards.town_block({"in_town": True, "zone_guide": g})["rows"]
        assert " ".join(r["text"] for r in rows) == f"After {after}: {nxt}."
        assert all(len(r["text"]) <= playcards.CAP_ROW for r in rows)
        split += len(rows) == 2
        assert len(rows) == 1 or rows[0]["text"] == f"After {after}:"
    assert split


def test_a_visit_in_the_middle_of_a_zone_says_after_it():
    """The log shows a zone entered, never finished: the words must not
    send the player past it."""
    snap = _in_town(("G1_1", "G1_town", "G1_2"), "G1_town")
    assert _words(snap) == ["Clearfell Encampment", "After Clearfell:", "Mud Burrow"]
    g = snap["zone_guide"]
    assert (g["after"], g["next"]) == ("Clearfell", "Mud Burrow")
    assert playcards.town_block(snap)["rows"][-1]["text"] == "After Clearfell: Mud Burrow."
    # AshLight started mid-campaign: true whether or not the Mine is done
    snap = _in_town(("G2_10_1",), "G2_town")
    assert _words(snap)[1:] == ["After Mawdun Quarry:", "Mawdun Mine"]


def test_snapshot_sweep_of_every_safe_area():
    """Every town and hideout of the cached snapshot (when this machine has
    one) is silent; every campaign area with monsters warns."""
    path = datacredit.cache_dir() / "world_areas.json"
    if not path.is_file():
        pytest.skip("no cached world_areas snapshot")
    doc = json.loads(path.read_text(encoding="utf-8"))
    graph = zoneguide.graph_from_doc(doc)
    safe = fights = 0
    for area_id, a in doc.items():
        name, level = a.get("name"), a.get("area_level") or 0
        if not name or level < 4:
            continue
        under = underlevel.view(1, level, area_id, name, False)
        guide = zoneguide.view(SHIPPED, graph, area_id, name, False, 1, level, None)
        hideout = "hideout" in area_id.lower() and not area_id.startswith("Map")
        if a.get("is_town") or hideout:
            safe += 1
            assert under is None, area_id
            assert (guide or {}).get("advice") is None, area_id
        elif a.get("packs"):
            fights += 1
            assert under is not None, area_id
            if guide is not None:
                assert guide["advice"]["mode"] == "clear", area_id
    assert safe and fights


# -- whose zones: a relog and a restart (decision 0038 amendment 2026-12-23) --

RELOG = ("2026/11/16 20:00:06 1400 2b3c4d5e [INFO Client 4242] Async connecting to "
         "fra01.login.pathofexile2.com:20481")
OLD = "Emberwright"
ALT = "Birchling"
OLD_PATH = ("G1_1", "G1_town", "G1_2", "G1_3", "G1_4", "G1_5", "G1_6")


def _restart(tmp_path, lines, saved=None):
    """A core start on this log: the saved visits, then the resume scan."""
    log = tmp_path / "Client.txt"
    log.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    st = _state()
    st.load_visits(saved or {})
    st.restore(resume.state_fields(resume.scan(log), now=T0))
    return st


def _zones_of(st, name):
    return st.visits_doc()[1]["characters"].get(name, {}).get("G1", [])


def _names(ids):
    return [AREAS[i][0] for i in ids]


def test_a_relog_to_a_new_character_keeps_its_own_zones_over_a_restart(tmp_path):
    lines = [OPEN, _up(9, OLD), *_route(*OLD_PATH), RELOG, *_route("G1_1"), _up(2, ALT),
             *_route("G1_town", "G1_2", "G1_town")]
    live = _state()
    _feed(live, *lines)
    for st in (live, _restart(tmp_path, lines, live.visits_doc()[1]),
               _restart(tmp_path, lines)):
        assert st.character == ALT
        g = st.snapshot()["zone_guide"]
        assert (g["after"], g["next"]) == ("Clearfell", "Mud Burrow")
        assert _zones_of(st, ALT) == _names(("G1_1", "G1_town", "G1_2"))
        assert _zones_of(st, OLD) == _names(OLD_PATH)


def test_a_new_character_before_its_first_level_up(tmp_path):
    """Its first town visit: its own zones, not the old character's, live
    and after a restart; the level-up then files them under its name."""
    lines = [OPEN, _up(9, OLD), *_route(*OLD_PATH), RELOG, *_route("G1_1", "G1_town")]
    live = _state()
    _feed(live, *lines)
    for st in (live, _restart(tmp_path, lines, live.visits_doc()[1])):
        g = st.snapshot()["zone_guide"]
        assert (g["after"], g["next"], g["quest"]) == (None, "Clearfell", None)
        assert g["quest_note"] == zoneguide.UNTRACKED_TEXT
        assert ALT not in st.visits_doc()[1]["characters"]
        _feed(st, _up(2, ALT))
        assert _zones_of(st, ALT) == _names(("G1_1", "G1_town"))
        assert _zones_of(st, OLD) == _names(OLD_PATH)
        g = st.snapshot()["zone_guide"]
        assert g["next"] == "Clearfell" and g["quest"] and g["quest_note"] is None


def test_an_unknown_login_in_a_town_names_nothing(tmp_path):
    lines = [OPEN, _up(9, OLD), *_route(*OLD_PATH), RELOG, *_route("G1_town")]
    live = _state()
    _feed(live, *lines)
    for st in (live, _restart(tmp_path, lines, live.visits_doc()[1])):
        assert st.snapshot()["zone_guide"]["next"] is None
    # the old character's own next line brings its zones back
    _feed(live, _up(10, OLD))
    assert live.snapshot()["zone_guide"]["after"] == "The Grim Tangle"


def test_a_game_start_with_two_known_characters_waits_for_the_name(tmp_path):
    book = {"characters": {OLD: {"G1": _names(OLD_PATH)}, ALT: {"G1": _names(OLD_PATH[:2])}}}
    lines = [OPEN, _up(9, OLD), OPEN, *_route("G1_town")]
    live = _state()
    live.load_visits(book)
    _feed(live, *lines)
    for st in (live, _restart(tmp_path, lines, book)):
        assert st.snapshot()["zone_guide"]["next"] is None
        _feed(st, _up(3, ALT))
        assert st.snapshot()["zone_guide"]["next"] == "Clearfell"
        assert _zones_of(st, OLD) == _names(OLD_PATH)


def test_a_game_start_with_one_known_character_keeps_its_zones(tmp_path):
    book = {"characters": {OLD: {"G1": _names(OLD_PATH)}}}
    lines = [_up(9, OLD), OPEN, *_route("G1_town")]
    st = _restart(tmp_path, lines, book)
    assert st.snapshot()["zone_guide"]["after"] == "The Grim Tangle"
    assert _zones_of(st, OLD) == _names(OLD_PATH)


def test_a_new_character_after_a_game_start(tmp_path):
    """One known character, then G1_1 right after the start: a new one."""
    book = {"characters": {OLD: {"G1": _names(OLD_PATH)}}}
    lines = [_up(9, OLD), OPEN, *_route("G1_1", "G1_town")]
    live = _state()
    live.load_visits(book)
    _feed(live, *lines)
    for st in (live, _restart(tmp_path, lines, book)):
        assert st.snapshot()["zone_guide"]["next"] == "Clearfell"
        _feed(st, _up(2, ALT))
        assert _zones_of(st, ALT) == _names(("G1_1", "G1_town"))


def test_a_party_members_line_never_takes_or_settles_the_zones():
    join = ("2026/11/16 20:00:07 1500 2b3c4d5e [INFO Client 4242] : Tradewind has "
            "joined the area.")
    st = _state()
    _feed(st, OPEN, _up(9, OLD), *_route(*OLD_PATH), RELOG, *_route("G1_1"), join,
          _up(30, "Tradewind"), *_route("G1_town"))
    assert "Tradewind" not in st.visits_doc()[1]["characters"]
    assert st.snapshot()["zone_guide"]["next"] == "Clearfell"
    _feed(st, _up(2, ALT))
    assert _zones_of(st, ALT) == _names(("G1_1", "G1_town"))


def test_a_pinned_character_owns_every_zone(tmp_path):
    st = _state()
    st.set_character(OLD)
    _feed(st, OPEN, *_route(*OLD_PATH), RELOG, *_route("G1_town"))
    assert st.snapshot()["zone_guide"]["after"] == "The Grim Tangle"
    # a pin while the name is open files the zones under the pinned name
    st = _state()
    _feed(st, OPEN, _up(9, OLD), RELOG, *_route("G1_1", "G1_town"))
    st.set_character(ALT)
    assert _zones_of(st, ALT) == _names(("G1_1", "G1_town"))
    assert st.snapshot()["zone_guide"]["next"] == "Clearfell"


def test_the_login_line_of_a_game_start_is_no_relog(tmp_path):
    """A login line before any zone of the game run is that start's own."""
    book = {"characters": {OLD: {"G1": _names(OLD_PATH)}}}
    lines = [_up(9, OLD), OPEN, RELOG, *_route("G1_town")]
    live = _state()
    live.load_visits(book)
    _feed(live, *lines)
    for st in (live, _restart(tmp_path, lines, book)):
        assert st.snapshot()["zone_guide"]["after"] == "The Grim Tangle"


def test_a_second_relog_drops_the_first_ones_zones():
    st = _state()
    _feed(st, OPEN, _up(9, OLD), *_route(*OLD_PATH), RELOG, *_route("G1_1"),
          RELOG, *_route("G1_town"))
    assert st.snapshot()["zone_guide"]["next"] is None
    _feed(st, _up(2, ALT))
    assert _zones_of(st, ALT) == _names(("G1_town",))


# -- a goal that needs other zones ("part_of", decision 0043) --

CEM, MAUS, TOMB, GROUNDS = "G1_7", "G1_8", "G1_9", "G1_11"
TO_CEM = OLD_PATH + (CEM,)


def _guide(ids, town="G1_town"):
    return _in_town(ids, town)["zone_guide"]


def _after(ids):
    g = _guide(ids)
    return g["after"], g["next"]


def _done(ids):
    return {s["zone"]: s["done"] for s in _guide(ids)["quest"]["steps"]}


def _name(i):
    return AREAS[i][0]


@pytest.mark.parametrize("first, second", ((MAUS, TOMB), (TOMB, MAUS)))
def test_the_two_tombs_in_either_order(first, second):
    a, b, cem = _name(first), _name(second), _name(CEM)
    assert _after(TO_CEM) == (cem, _name(MAUS))
    assert _after(TO_CEM + (first,)) == (a, b)
    assert _after(TO_CEM + (first, second)) == (b, cem)
    assert _after(TO_CEM + (first, second, GROUNDS)) == (_name(GROUNDS), "Ogham Farmlands")
    d = _done(TO_CEM + (first,))
    assert (d[cem], d[a], d[b]) == (False, False, False) and d["The Grim Tangle"]
    d = _done(TO_CEM + (first, second))
    assert (d[cem], d[a], d[b]) == (False, True, False)
    d = _done(TO_CEM + (first, second, GROUNDS))
    assert (d[cem], d[a], d[b]) == (True, True, True)


@pytest.mark.parametrize("ids", (TO_CEM + (GROUNDS,), TO_CEM + (TOMB, GROUNDS), (GROUNDS,)))
def test_a_player_past_the_tombs_is_not_sent_back(ids):
    assert _after(ids) == (_name(GROUNDS), "Ogham Farmlands") or ids == (GROUNDS,)
    d = _done(ids)
    assert d[_name(CEM)] and d[_name(MAUS)] and d[_name(TOMB)]


def test_in_the_zones_themselves_next_follows_the_parts():
    st = _state()
    seen = []
    _feed(st, OPEN, _up(9), *_route(*OLD_PATH))
    for i in (CEM, TOMB, CEM, MAUS, CEM):
        seen.append(_feed(st, *_go(i))["zone_guide"]["next"])
    assert seen == [_name(i) for i in (MAUS, MAUS, MAUS, CEM, GROUNDS)]


def test_the_red_vale_is_a_part_of_the_grelwood():
    """The Grelwood's goal: take the runes from the Red Vale back to it."""
    path = OLD_PATH[:5]  # up to the Grelwood
    assert _after(path) == ("The Grelwood", "The Red Vale")
    assert _after(path + ("G1_5",)) == ("The Red Vale", "The Grelwood")
    assert _done(path + ("G1_5",))["The Grelwood"] is False
    assert _after(path + ("G1_5", "G1_6")) == ("The Grim Tangle", _name(CEM))
    assert _done(path + ("G1_5", "G1_6"))["The Grelwood"] is True


@pytest.mark.parametrize("tombs, want", (
    ((TOMB,), (TOMB, MAUS)), ((MAUS,), (MAUS, TOMB)), ((MAUS, TOMB), (TOMB, CEM))))
def test_tombs_over_a_restart_and_a_character_switch(tmp_path, tombs, want):
    want = tuple(_name(i) for i in want)
    lines = [OPEN, _up(9, OLD), *_route(*TO_CEM, *tombs, "G1_town")]
    live = _state()
    _feed(live, *lines)
    saved = json.loads(json.dumps(live.visits_doc()[1]))
    for st in (live, _restart(tmp_path, lines, saved), _restart(tmp_path, lines)):
        g = st.snapshot()["zone_guide"]
        assert (g["after"], g["next"]) == want
    # an alt's own zones, then back
    _feed(live, RELOG, *_route("G1_1", "G1_town"), _up(2, ALT))
    assert live.snapshot()["zone_guide"]["next"] == "Clearfell"
    _feed(live, RELOG, *_route("G1_town"), _up(10, OLD))
    g = live.snapshot()["zone_guide"]
    assert (g["after"], g["next"]) == want


@pytest.mark.parametrize("zones, want", (
    (TO_CEM, (CEM, MAUS)), (TO_CEM + (TOMB,), (TOMB, MAUS)),
    (TO_CEM + (MAUS, TOMB), (TOMB, CEM)), (TO_CEM + (MAUS, TOMB, GROUNDS), None)))
def test_zones_saved_by_0_10_0_read_the_same(tmp_path, zones, want):
    """0.10.0 saved every entered zone by name, the tombs too, when they were
    side areas; the file has no version of the guide in it."""
    path = tmp_path / zoneguide.FILE_NAME
    path.write_text(json.dumps({"schema": 1, "characters": {OLD: {"G1": _names(zones)}}}),
                    encoding="ascii")
    lines = [_up(9, OLD), OPEN, *_route("G1_town")]
    g = _restart(tmp_path, lines, zoneguide.read_visits(path)).snapshot()["zone_guide"]
    assert (g["after"], g["next"]) == (tuple(_name(i) for i in want) if want
                                       else (_name(GROUNDS), "Ogham Farmlands"))


def test_a_bad_part_makes_the_guide_malformed():
    assert zoneguide.guide_problem(SHIPPED) is None
    for part, hub in (("Mausoleum of the Praetor", "Nowhere"), ("Mausoleum of the Praetor", 7),
                      ("Cemetery of the Eternals", "Mausoleum of the Praetor"),
                      ("Freythorn", "Hunting Grounds")):
        doc = json.loads(json.dumps(SHIPPED))
        doc["acts"]["G1"]["zones"][part]["part_of"] = hub
        assert part in zoneguide.guide_problem(doc), (part, hub)


def test_back_in_a_zone_whose_goal_is_met_next_is_its_way_on():
    """Past the Cemetery with a tomb never on file: no tomb is asked for."""
    st = _state()
    _feed(st, OPEN, _up(11), *_route(*TO_CEM, TOMB, GROUNDS))
    assert _feed(st, *_go(CEM))["zone_guide"]["next"] == _name(GROUNDS)
    assert _feed(st, *_go(TOMB))["zone_guide"]["next"] == _name(CEM)
    assert _feed(st, *_go("G1_4"))["zone_guide"]["next"] == "The Grim Tangle"


def test_the_card_says_when_the_way_is_back_and_never_cuts_a_zone_name():
    s = _in_town(TO_CEM + (TOMB, MAUS), "G1_town")
    assert _words(s) == ["Clearfell Encampment", "Then back to:", _name(CEM)]
    s = _in_town(TO_CEM + (TOMB,), "G1_town")
    assert _words(s) == ["Clearfell Encampment", "After Tomb of the Consort:", _name(MAUS)]
    st = _state()
    _feed(st, OPEN, _up(9), *_route(*TO_CEM, TOMB, CEM))
    s = _feed(st, *_go(MAUS))
    assert _name(CEM) in _words(s) and not any("..." in w for w in _words(s))
