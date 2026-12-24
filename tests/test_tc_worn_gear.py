"""TC-WORN-STORE (decision 0052): the worn-gear store and baseline.

Synthetic item texts only (tests/tc_eval_fixtures.py and the ones below);
no clipboard, no network, no game process, every file under tmp_path.
"""

import json

import item_facts_fixtures as facts
import pytest

from server.al import jsonfile, paths
from server.al.theorycraft import evaluate as ev
from server.al.theorycraft import item as item_parser
from server.al.theorycraft import model
from server.al.theorycraft import worngear as wg
from tc_eval_fixtures import (ADVANCED_RING, CURRENCY, EVAL_BUILD_XML, JEWEL, MAGIC_BOOTS,
                              RARE_GLOVES, UNIQUE_STAFF)


def _ring(name, life, extra=""):
    return ("Item Class: Rings\nRarity: Rare\n%s\nExample Ring\n--------\n"
            "Item Level: 70\n--------\n+7%% to Cold Resistance (implicit)\n--------\n"
            "+%d to maximum Life\n%s" % (name, life, extra))


def _wand(name, life):
    return ("Item Class: Wands\nRarity: Rare\n%s\nExample Wand\n--------\n"
            "Item Level: 70\n--------\n+%d to maximum Life\n" % (name, life))


SHIELD = ("Item Class: Shields\nRarity: Rare\nWall Guard\nExample Shield\n--------\n"
          "+30 to maximum Life\n")
RING_A = _ring("Alpha Loop", 40)
RING_B = _ring("Beta Loop", 60)
RING_C = _ring("Gamma Loop", 80)
NAMES = ("Grim Clutch", "Storm Loop", "Example Unique", "Alpha Loop", "Beta Loop",
         "Gamma Loop", "Swift Example Boots of Warmth")


def _store(tmp_path):
    return wg.WornGear(tmp_path / wg.FILE_NAME)


# -- bounds

def test_bounds_16_slots_12_characters_oldest_character_dropped(tmp_path):
    assert wg.MAX_SLOTS == 16 and wg.MAX_SLOTS >= len(model.SLOTS)
    assert wg.MAX_CHARACTERS == 12
    s = _store(tmp_path)
    for i in range(14):
        assert s.wear("Char%02d" % i, RARE_GLOVES) == "Gloves"
    names = s.characters()
    assert len(names) == 12
    assert names[0] == "Char02" and names[-1] == "Char13"
    # filing again moves a character to the newest end
    s.wear("Char02", RING_A)
    s.wear("NewOne", RING_A)
    assert "Char02" in s.characters() and "Char03" not in s.characters()
    doc = json.loads((tmp_path / wg.FILE_NAME).read_text(encoding="ascii"))
    assert len(doc["characters"]) == 12


def test_hand_made_file_is_cut_to_the_bounds(tmp_path):
    entry = {"class": "Rings", "rarity": "RARE", "base": "Example Ring",
             "mods": [{"text": "+%d to maximum Life" % i, "section": "explicit"}
                      for i in range(60)] + [{"text": "x" * 999, "section": "bogus"}], "n": 1}
    slots = {s: dict(entry) for s in model.SLOTS}
    slots.update({"Bogus %d" % i: dict(entry) for i in range(10)})
    chars = {"C%02d" % i: {"n": 1, "slots": {"Belt": entry}} for i in range(19)}
    chars["C19"] = {"n": 1, "slots": slots}
    jsonfile.write_json(tmp_path / wg.FILE_NAME, {"schema": 1, "characters": chars})
    s = _store(tmp_path)
    assert s.characters() == ["C%02d" % i for i in range(8, 20)]
    worn = s.worn("C19")
    assert set(worn) == set(model.SLOTS) and len(worn) <= wg.MAX_SLOTS
    assert len(worn["Belt"]["mods"]) == wg.MAX_MODS


def test_long_strings_are_cut(tmp_path):
    s = _store(tmp_path)
    long_mod = "+5 to maximum Life " + "y" * 500
    s.wear("x" * 300, "Item Class: Belts\nRarity: Rare\nN\n" + "B" * 300
           + "\n--------\n" + long_mod + "\n")
    (name,) = s.characters()
    assert len(name) == wg.MAX_NAME
    belt = s.worn(name)["Belt"]
    assert len(belt["base"]) == wg.MAX_FIELD
    assert len(belt["mods"][0]["text"]) == wg.MAX_TEXT


# -- what the file holds

def test_file_holds_no_item_name_and_no_raw_text(tmp_path):
    s = _store(tmp_path)
    s.wear("Hero", RARE_GLOVES)
    s.wear("Hero", ADVANCED_RING)
    s.wear("Hero", UNIQUE_STAFF)
    s.wear("Hero", MAGIC_BOOTS)
    raw = (tmp_path / wg.FILE_NAME).read_text(encoding="ascii")
    bak = jsonfile.bak_path(tmp_path / wg.FILE_NAME).read_text(encoding="ascii")
    for text in (raw, bak):
        for name in NAMES:
            assert name not in text
        for marker in ("Item Level", "Requirements", "Note:", "~price", "Corrupted",
                       "--------", "Sockets", "flavour", "(6-10)", "Tier"):
            assert marker not in text
    doc = json.loads(raw)
    hero = doc["characters"]["Hero"]["slots"]
    assert set(hero["Gloves"]) == {"class", "rarity", "base", "mods", "n", "printed",
                                   *wg.RECORDED}
    assert all(isinstance(v, (int, float)) for v in hero["Gloves"]["printed"].values())
    assert hero["Gloves"]["base"] == "Example Gloves"
    assert hero["Weapon 1"]["base"] == "Example Quarterstaff"
    assert hero["Boots"]["base"] == "Example Boots"  # magic: the parser's base only


def test_unresolved_magic_name_line_is_not_stored(tmp_path):
    parsed = item_parser.parse(MAGIC_BOOTS)
    parsed.name, parsed.base = None, "Swift Example Boots of Warmth"
    entry = wg.entry_of(parsed)
    assert entry["base"] is None and entry["class"] == "Boots"


def test_non_gear_is_not_filed(tmp_path):
    s = _store(tmp_path)
    for text in (CURRENCY, JEWEL, "not an item", "", None, 42):
        assert s.wear("Hero", text) is None
    assert s.characters() == []
    assert not (tmp_path / wg.FILE_NAME).exists()


# -- synthesized text

def test_synthesized_item_text_parses_to_the_same_stats():
    for text in (RARE_GLOVES, ADVANCED_RING, MAGIC_BOOTS, UNIQUE_STAFF, RING_A, SHIELD,
                 _ring("Flag Loop", 10, "Cannot be Example Frozen\nEnds with a stop.\n")):
        before = item_parser.parse(text)
        after = item_parser.parse(wg.item_text(wg.entry_of(text)))
        assert ev.stats_of(after) == ev.stats_of(before), text
        assert ([(m.section, m.text, m.values) for m in after.mods]
                == [(m.section, m.text, m.values) for m in before.mods]), text
        assert after.item_class == before.item_class and after.rarity == before.rarity
        if before.rarity != item_parser.MAGIC:
            assert after.base == before.base
        assert ev.slots_for_class(after.item_class) == ev.slots_for_class(before.item_class)


def test_as_item_is_a_model_item_without_name(tmp_path):
    s = _store(tmp_path)
    s.wear("Hero", RARE_GLOVES)
    it = s.item("Hero", "gloves")
    assert isinstance(it, model.Item)
    assert it.name is None and it.base == "Example Gloves" and it.rarity == "RARE"
    assert "Grim Clutch" not in it.text
    assert s.item("Hero", "Boots") is None and s.item("Nobody", "Gloves") is None
    assert s.item("Hero", "Not A Slot") is None


# -- slot choice

def test_ring_slots_fill_empty_then_oldest(tmp_path):
    s = _store(tmp_path)
    assert s.wear("Hero", RING_A) == "Ring 1"
    assert s.wear("Hero", RING_B) == "Ring 2"
    assert s.wear("Hero", RING_C) == "Ring 1"  # Ring 1 was filed longest ago
    assert s.wear("Hero", RING_A) == "Ring 2"
    assert s.worn("Hero")["Ring 1"]["mods"][1]["text"] == "+80 to maximum Life"


def test_ring_reuses_the_slot_last_compared_when_mod_lines_match(tmp_path):
    s = _store(tmp_path)
    s.wear("Hero", RING_A)
    s.wear("Hero", RING_B)
    s.note_compared("Hero", "Ring 2", RING_C)
    assert s.wear("Hero", RING_C) == "Ring 2"
    # a compared slot of other mod lines is ignored
    s.note_compared("Hero", "Ring 1", RING_B)
    assert s.wear("Hero", RING_A) == "Ring 1"  # oldest (Ring 1 holds A, n=1)


def test_same_item_again_keeps_its_slot(tmp_path):
    s = _store(tmp_path)
    s.wear("Hero", RING_A)
    s.wear("Hero", RING_B)
    assert s.wear("Hero", RING_B) == "Ring 2"
    assert s.wear("Hero", RING_A) == "Ring 1"


def test_explicit_slot_wins_and_wrong_slot_refused(tmp_path):
    s = _store(tmp_path)
    assert s.wear("Hero", RING_A, slot="ring 2") == "Ring 2"
    assert s.wear("Hero", RING_A, slot="Helmet") is None
    assert s.wear("Hero", RARE_GLOVES, slot="Boots") is None
    assert "Helmet" not in s.worn("Hero")


def test_one_hand_weapon_slots(tmp_path):
    s = _store(tmp_path)
    assert s.wear("Hero", _wand("W One", 10)) == "Weapon 1"
    assert s.wear("Hero", _wand("W Two", 20)) == "Weapon 1"  # no dual wield known
    assert s.wear("Hero", _wand("W Two", 20), slot="Weapon 2") == "Weapon 2"
    # now dual wielding: the older hand is replaced, the last compared reused
    assert s.wear("Hero", _wand("W Three", 30)) == "Weapon 1"
    s.note_compared("Hero", "Weapon 2", _wand("W Four", 40))
    assert s.wear("Hero", _wand("W Four", 40)) == "Weapon 2"
    # a shield in the off hand: a wand only goes to Weapon 1
    s.wear("Shield", SHIELD)
    assert s.worn("Shield") == {"Weapon 2": s.worn("Shield")["Weapon 2"]}
    assert s.wear("Shield", _wand("W Five", 50)) == "Weapon 1"
    assert s.wear("Shield", _wand("W Six", 60)) == "Weapon 1"
    assert wg.WornGear(tmp_path / wg.FILE_NAME).worn("Shield")["Weapon 2"]["class"] == "Shields"


def test_one_hand_weapon_follows_a_dual_wield_build(tmp_path):
    xml = EVAL_BUILD_XML.replace(
        "\t\t<ItemSet id=\"1\">",
        "\t\t<Item id=\"9\">\nItem Class: Wands\nRarity: RARE\nOff Wand\nExample Wand\n"
        "+5 to maximum Life\n</Item>\n\t\t<ItemSet id=\"1\">").replace(
        "<Slot name=\"Gloves\" itemId=\"1\"/>",
        "<Slot name=\"Gloves\" itemId=\"1\"/>\n\t\t\t<Slot name=\"Weapon 2\" itemId=\"9\"/>")
    build = model.parse(xml)
    s = _store(tmp_path)
    assert s.candidate_slots("Hero", "Wands", build) == ("Weapon 1", "Weapon 2")
    assert s.candidate_slots("Hero", "Wands", None) == ("Weapon 1",)
    assert s.wear("Hero", _wand("A", 1), build=build) == "Weapon 1"
    assert s.wear("Hero", _wand("B", 2), build=build) == "Weapon 2"


def test_characters_are_kept_apart(tmp_path):
    s = _store(tmp_path)
    s.wear("Hero", RING_A)
    s.wear("Other", RING_B)
    s.wear(None, RARE_GLOVES)
    assert set(s.worn("Hero")) == {"Ring 1"} and set(s.worn("Other")) == {"Ring 1"}
    assert set(s.worn(None)) == {"Gloves"} and s.worn("") == s.worn(None)
    assert s.worn("Hero")["Ring 1"]["mods"] != s.worn("Other")["Ring 1"]["mods"]


# -- persistence

def test_restart_reads_the_set_back(tmp_path):
    s = _store(tmp_path)
    s.wear("Hero", RING_A)
    s.wear("Hero", RING_B)
    s.wear("Hero", RARE_GLOVES)
    s.wear("Two", UNIQUE_STAFF)
    again = _store(tmp_path)
    assert again.characters() == s.characters()
    assert again.worn("Hero") == s.worn("Hero") and again.worn("Two") == s.worn("Two")
    # the slot ages survive too: the next ring replaces the older one
    assert again.wear("Hero", RING_C) == "Ring 1"


def test_clear_empties_the_set_and_drops_the_bak(tmp_path):
    path = tmp_path / wg.FILE_NAME
    s = _store(tmp_path)
    s.wear("Hero", RING_A)
    assert jsonfile.bak_path(path).exists()
    s.note_compared("Hero", "Ring 2", RING_B)
    s.clear()
    assert s.characters() == [] and s.worn("Hero") == {}
    assert not jsonfile.bak_path(path).exists()
    assert json.loads(path.read_text(encoding="ascii"))["characters"] == {}
    assert _store(tmp_path).characters() == []
    assert s.wear("Hero", RING_B) == "Ring 1"  # the compared slot was forgotten


def test_remove_one_slot(tmp_path):
    s = _store(tmp_path)
    s.wear("Hero", RING_A)
    s.wear("Hero", RARE_GLOVES)
    assert s.remove("Hero", "Ring 1") is True
    assert s.remove("Hero", "Ring 1") is False
    assert set(_store(tmp_path).worn("Hero")) == {"Gloves"}
    assert s.remove("Hero", "Gloves") is True and s.characters() == []


def test_damaged_file_reads_empty_and_is_not_overwritten_until_next_wear(tmp_path):
    path = tmp_path / wg.FILE_NAME
    for junk in (b"{not json", b"", b"[1, 2]", b"\xff\xfe\x00",
                 b'{"characters": {"Hero": {"slots": {"Ring 1": "x"}}}}'):
        path.write_bytes(junk)
        s = _store(tmp_path)
        assert s.characters() == []
        assert s.item("Hero", "Ring 1") is None
        s.note_compared("Hero", "Ring 1", RING_A)
        assert path.read_bytes() == junk
        assert s.wear("Hero", RING_A) == "Ring 1"
        assert json.loads(path.read_text(encoding="ascii"))["characters"]["Hero"]
        jsonfile.bak_path(path).unlink()


def test_damaged_file_restores_from_its_bak(tmp_path):
    path = tmp_path / wg.FILE_NAME
    _store(tmp_path).wear("Hero", RING_A)
    path.write_bytes(b"{torn")
    assert set(_store(tmp_path).worn("Hero")) == {"Ring 1"}


def test_oversized_file_reads_empty(tmp_path):
    path = tmp_path / wg.FILE_NAME
    path.write_bytes(b" " * (wg.MAX_BYTES + 1))
    assert _store(tmp_path).characters() == []


# -- baseline

def test_baseline_worn_first_plan_second(tmp_path):
    build = model.parse(EVAL_BUILD_XML)
    s = _store(tmp_path)
    s.wear("Hero", RING_C, slot="Ring 2")
    b = wg.Baseline(s, "Hero", build)
    assert b.source("Ring 2") == wg.SOURCE_WORN
    assert b.equipped("Ring 2").base == "Example Ring" and b.equipped("Ring 2").name is None
    assert "+80 to maximum Life" in b.equipped("Ring 2").text
    assert b.source("Ring 1") == wg.SOURCE_PLAN
    assert b.equipped("Ring 1") is build.equipped("Ring 1")
    assert b.source("Boots") is None and b.equipped("Boots") is None
    assert b.has_any(("Ring 1",)) and not b.has_any(("Boots", "Helmet"))
    assert b.plan("Ring 2") is build.equipped("Ring 2")


def test_baseline_without_build_or_store(tmp_path):
    s = _store(tmp_path)
    s.wear("Hero", RING_A)
    b = wg.Baseline(s, "Hero", None)
    assert b.source("Ring 1") == wg.SOURCE_WORN and b.equipped("Ring 2") is None
    assert wg.Baseline(s, "Other").has_any(model.SLOTS) is False
    assert wg.Baseline(None, "Hero", None).equipped("Ring 1") is None


def test_baseline_scores_through_the_stat_weights(tmp_path):
    """A worn item read through the baseline scores like the item itself."""
    s = _store(tmp_path)
    s.wear("Hero", ADVANCED_RING)
    worn = wg.Baseline(s, "Hero").equipped("Ring 1")
    assert (ev.stats_of(item_parser.parse(worn.text))
            == ev.stats_of(item_parser.parse(ADVANCED_RING)))


# -- path

def test_path_stays_under_the_runtime_dir(tmp_path, monkeypatch):
    monkeypatch.delenv(paths.RUNTIME_ENV, raising=False)
    p = wg.default_path()
    assert p.name == wg.FILE_NAME
    assert p.parent == paths.runtime_dir()
    p.resolve().relative_to(paths.runtime_dir().resolve())
    monkeypatch.setenv(paths.RUNTIME_ENV, str(tmp_path / "rt"))
    assert wg.default_path() == (tmp_path / "rt").resolve() / wg.FILE_NAME
    assert wg.default_path(tmp_path / "core") == tmp_path / "core" / wg.FILE_NAME


def test_store_never_touches_files_outside_its_path(tmp_path):
    sub = tmp_path / "rt"
    s = wg.WornGear(sub / wg.FILE_NAME)
    s.wear("Hero", RING_A)
    s.clear()
    s.wear("Hero", RING_B)
    left = sorted(p.name for p in tmp_path.rglob("*") if p.is_file())
    assert left == [wg.FILE_NAME, wg.FILE_NAME + ".bak"]
    assert all(p.parent == sub for p in tmp_path.rglob("*") if p.is_file())


# -- the printed numbers (wave 83 ruling 3)

FACTS = ("damage", "attacks_per_second", "armour", "evasion", "energy_shield", "spirit",
         "flask_recovery", "quality")


def _facts(text):
    p = item_parser.parse(text)
    return {k: getattr(p, k) for k in FACTS}


@pytest.mark.parametrize("name,slot", [
    ("SPEAR", "Weapon 1"), ("BOW_MULTI", "Weapon 1"), ("ROBE", "Body Armour"),
    ("SCEPTRE", "Weapon 1"), ("MANA_FLASK", "Flask 2")])
def test_the_store_keeps_the_printed_numbers(tmp_path, name, slot):
    text = getattr(facts, name)
    s = _store(tmp_path)
    filed = s.wear("Hero", text)
    assert filed is not None
    if slot != "Flask 2":
        assert filed == slot
    again = _store(tmp_path)  # after a restart
    assert _facts(again.item("Hero", filed).text) == _facts(text)
    raw = (tmp_path / wg.FILE_NAME).read_text(encoding="ascii")
    for word in ("Test", "Requires", "Sockets", "Item Level"):
        assert word not in raw


def test_an_old_entry_without_numbers_still_loads(tmp_path):
    old = {"class": "Spears", "rarity": "RARE", "base": "Example Spear", "n": 3,
           "mods": [{"text": "+5 to Strength", "section": "explicit"}]}
    jsonfile.write_json(tmp_path / wg.FILE_NAME, {
        "schema": 1, "characters": {"Hero": {"n": 3, "slots": {"Weapon 1": old}}}})
    s = _store(tmp_path)
    p = item_parser.parse(s.item("Hero", "Weapon 1").text)
    assert p.damage == () and p.attacks_per_second is None and p.unread == []
    assert [m.text for m in p.mods] == ["+5 to Strength"]
    assert set(s.worn("Hero")["Weapon 1"]) == {"class", "rarity", "base", "mods"}
    assert wg.Baseline(s, "Hero").complete("Weapon 1") is False
    # the next wear writes the numbers of the new item only
    s.wear("Hero", facts.ROBE)
    slots = _store(tmp_path).worn("Hero")
    assert "printed" not in slots["Weapon 1"] and slots["Body Armour"]["printed"]["armour"] == 1647


def test_stored_numbers_are_numbers_only_and_bounded():
    junk = {"damage": [{"type": "physical", "min": 1, "max": 5, "name": "Test Thorn"}] * 50,
            "attacks_per_second": "fast", "armour": True, "evasion": -4, "spirit": 10 ** 9,
            "energy_shield": float("nan"), "quality": 20, "note": "Test Thorn",
            "flask_recovery": {"life": 5, "seconds": "x", "who": "Test Thorn"}}
    got = wg.clean_printed(junk)
    assert got == {"quality": 20, "flask_recovery": {"life": 5}}  # too many ranges: none
    junk["damage"] = junk["damage"][:2]
    assert wg.clean_printed(junk)["damage"] == [{"type": "physical", "min": 1, "max": 5}] * 2
    for bad in ({"type": "Test Thorn", "min": 1, "max": 2}, {"type": "fire", "min": 3, "max": 2},
                {"type": "fire", "min": 1}, "x"):
        # one bad range drops the whole weapon damage, never half of it
        assert "damage" not in wg.clean_printed({"damage": [junk["damage"][0], bad]})
    for bad in (None, [], "x", {}):
        assert wg.clean_printed(bad) == {}


def test_worn_copies_are_independent(tmp_path):
    s = _store(tmp_path)
    s.wear("Hero", facts.SPEAR)
    s.worn("Hero")["Weapon 1"]["printed"]["damage"].clear()
    assert len(s.worn("Hero")["Weapon 1"]["printed"]["damage"]) == 2


def test_the_rebuilt_text_has_both_name_lines_of_a_rare_or_unique():
    """Path of Building reads a rare's or unique's base from the line after
    its name; with one line only it refused the worn item, so no worn
    compare ever had PoB numbers. The name line is a fixed word."""
    for text in (facts.SPEAR, UNIQUE_STAFF):
        before = item_parser.parse(text)
        lines = wg.item_text(wg.entry_of(text)).split("\n")
        assert lines[2:4] == [wg.NAME_LINE, before.base]
        after = item_parser.parse("\n".join(lines))
        assert (after.name, after.base) == (wg.NAME_LINE, before.base)
        assert wg.as_item(wg.entry_of(text)).name is None
    magic = wg.item_text(wg.entry_of(MAGIC_BOOTS))
    assert wg.NAME_LINE not in magic and "\nExample Boots\n" in magic


# -- review of 7a62654d

@pytest.mark.parametrize("big", [int("9" * 401), -int("9" * 401), 1e300, float("nan"),
                                 float("inf"), float("-inf")])
def test_absurd_stored_numbers_never_stop_the_load(tmp_path, big):
    entry = {"class": "Bows", "rarity": "RARE", "base": "Short Bow", "n": big,
             "mods": [{"text": "+5 to Strength", "section": "explicit"}],
             "printed": {**{k: big for k, _line in wg.PRINTED},
                         "damage": [{"type": "fire", "min": big, "max": big}],
                         "flask_recovery": {"life": big, "mana": 5, "seconds": big}}}
    p = tmp_path / "worn_gear.json"
    p.write_text(json.dumps({"schema": big, "characters": {
        "Tester": {"n": big, "slots": {"Weapon 1": entry}}}}), encoding="utf-8")
    worn = wg.WornGear(p).worn("Tester")["Weapon 1"]
    assert worn["printed"] == {"flask_recovery": {"mana": 5}}


def _held(item_class, tag="a"):
    return ("Item Class: %s\nRarity: Rare\nTest %s\nTest Base\n--------\nItem Level: 40\n"
            "--------\n+5 to Strength\n" % (item_class, tag))


@pytest.mark.parametrize("first,second,left", [
    ("Shields", "Two Hand Maces", {"Weapon 1": "Two Hand Maces"}),
    ("Two Hand Maces", "Shields", {"Weapon 2": "Shields"}),
    ("Foci", "Staves", {"Weapon 1": "Staves"}),
    ("Quivers", "Bows", {"Weapon 1": "Bows", "Weapon 2": "Quivers"}),
    ("Bows", "Quivers", {"Weapon 1": "Bows", "Weapon 2": "Quivers"}),
    ("Quivers", "Crossbows", {"Weapon 1": "Crossbows"}),
    ("Crossbows", "Quivers", {"Weapon 2": "Quivers"}),
    ("Quivers", "One Hand Maces", {"Weapon 1": "One Hand Maces"}),
    ("Bows", "Shields", {"Weapon 2": "Shields"}),
    ("Wands", "Foci", {"Weapon 1": "Wands", "Weapon 2": "Foci"}),
])
def test_a_filed_weapon_clears_the_hand_it_cannot_share(tmp_path, first, second, left):
    w = wg.WornGear(tmp_path / "worn_gear.json")
    w.wear("Tester", _held("Rings"))
    assert w.wear("Tester", _held(first)) and w.wear("Tester", _held(second))
    for store in (w, wg.WornGear(tmp_path / "worn_gear.json")):
        got = {s: e["class"] for s, e in store.worn("Tester").items()}
        assert got.pop("Ring 1") == "Rings"
        assert got == left


def test_an_unidentified_item_is_never_filed(tmp_path):
    w = wg.WornGear(tmp_path / "worn_gear.json")
    w.wear("Tester", _held("Gloves"))
    before = w.worn("Tester")
    text = "Item Class: Gloves\nRarity: Rare\nStocky Mitts\n--------\nUnidentified\n"
    assert w.wear("Tester", text) is None
    assert w.wear("Tester", text, slot="Gloves") is None
    assert w.worn("Tester") == before


# -- the file may hold any JSON: nothing in it stops the core

ODD = [None, True, 0, -1, 1.5, float("nan"), 10 ** 400, "", "x", "\ud800", "a\nb", [], [[]],
       [None, 1, "x", {}], {}, {"x": 1}, {"text": 1}, [{"text": "+5 to Strength", "section": []}]]


def _shapes(odd):
    """The good document with every value, one at a time, replaced by `odd`."""
    good = {"schema": 1, "characters": {"Tester": {"n": 1, "slots": {"Weapon 1": {
        "class": "Bows", "rarity": "RARE", "base": "Short Bow", "n": 1,
        "mods": [{"text": "+5 to Strength", "section": "explicit"}],
        "printed": {"quality": 20, "armour": 1, "damage": [{"type": "fire", "min": 1, "max": 2}],
                    "flask_recovery": {"life": 5, "mana": 5, "seconds": 3}},
        "state": ["corrupted"], "runes": 2, "props": {"Charm Slots": "2"},
        "lines": ["Runic Ward: 40"]}}}}}

    def paths(node, at=()):
        yield at
        items = (node.items() if isinstance(node, dict)
                 else enumerate(node) if isinstance(node, list) else ())
        for k, v in items:
            yield from paths(v, at + (k,))

    for path in paths(good):
        doc = json.loads(json.dumps(good))
        if not path:
            yield path, odd
            continue
        node = doc
        for k in path[:-1]:
            node = node[k]
        node[path[-1]] = odd
        yield path, doc


@pytest.mark.parametrize("odd", ODD, ids=range(len(ODD)))
def test_no_shape_of_the_file_raises(tmp_path, monkeypatch, odd):
    monkeypatch.setattr(jsonfile.os, "fsync", lambda fd: None)  # hundreds of saves
    p = tmp_path / "worn_gear.json"
    bad = []
    for path, doc in _shapes(odd):
        jsonfile.bak_path(p).unlink(missing_ok=True)
        p.write_text(json.dumps(doc), encoding="utf-8")
        try:
            w = wg.WornGear(p)
            for name in w.characters():
                for slot in w.worn(name):
                    item_parser.parse(w.item(name, slot).text)
            w.wear("Other", _held("Rings"))  # the next save holds all of it
        except Exception as e:  # noqa: BLE001 - the test names every shape
            bad.append((path, type(e).__name__))
    assert bad == []


def _planned(*nodes):
    spec = model.TreeSpec(nodes=(1, 2) + nodes)
    return model.Build(raw_xml="", specs=(spec,), active_spec_index=0)


GIANTS, INSTRUMENTS, ARCHERY, WILDS = 32349, 20701, 55208, 61942


@pytest.mark.parametrize("main,off,node,both", [
    ("Two Hand Maces", "Shields", GIANTS, True),
    ("Two Hand Axes", "Foci", GIANTS, True),
    ("Two Hand Swords", "One Hand Maces", GIANTS, True),
    ("Two Hand Maces", "Quivers", GIANTS, False),
    ("Crossbows", "Shields", GIANTS, False),
    ("Quarterstaves", "Shields", GIANTS, False),
    ("Staves", "Foci", INSTRUMENTS, True),
    ("Staves", "Shields", INSTRUMENTS, False),
    ("Quarterstaves", "Foci", INSTRUMENTS, False),
    ("Bows", "Wands", ARCHERY, True),
    ("Bows", "Quivers", ARCHERY, True),
    ("Bows", "Shields", ARCHERY, False),
    ("Talismans", "Sceptres", WILDS, True),
    ("Talismans", "Foci", WILDS, False),
    ("Two Hand Maces", "Shields", WILDS, False),
])
def test_a_passive_of_the_build_keeps_its_pair(tmp_path, main, off, node, both):
    for i, order in enumerate((((main, "Weapon 1"), (off, "Weapon 2")),
                               ((off, "Weapon 2"), (main, "Weapon 1")))):
        w = wg.WornGear(tmp_path / f"{i}.json")
        for cls, slot in order:
            assert w.wear("Tester", _held(cls), slot=slot, build=_planned(node)) == slot
        assert len(w.worn("Tester")) == (2 if both else 1)
    if both and off != "Quivers":  # without the passive the first one clears
        w = wg.WornGear(tmp_path / "plain.json")
        w.wear("Tester", _held(off), slot="Weapon 2", build=_planned())
        w.wear("Tester", _held(main), build=_planned())
        assert list(w.worn("Tester")) == ["Weapon 1"]


def test_a_unique_sceptre_never_goes_with_a_talisman(tmp_path):
    w = wg.WornGear(tmp_path / "worn_gear.json")
    w.wear("Tester", _held("Sceptres").replace("Rare", "Unique"), slot="Weapon 2")
    w.wear("Tester", _held("Talismans"), build=_planned(WILDS))
    assert list(w.worn("Tester")) == ["Weapon 1"]


@pytest.mark.parametrize("main,off,node", [("Bows", "Wands", ARCHERY),
                                           ("Talismans", "Sceptres", WILDS)])
def test_the_passives_off_hand_is_filed_beside_the_worn_weapon(tmp_path, main, off, node):
    w = wg.WornGear(tmp_path / "worn_gear.json")
    b = _planned(node)
    w.wear("Tester", _held(main), build=b)
    first, second = _held(off), _held(off, "b").replace("+5", "+9")
    w.note_compared("Tester", "Weapon 1", first)  # the check's headline was the other hand
    assert w.wear("Tester", first, build=b) == "Weapon 2"
    assert w.wear("Tester", second, build=b) == "Weapon 2"  # a new one replaces the old one
    assert w.worn("Tester")["Weapon 1"]["class"] == main
    assert w.wear("Tester", second, slot="Weapon 1", build=b) == "Weapon 1"  # asked for
    w.wear("Tester", _held(main), build=b)
    assert w.wear("Tester", first, build=_planned()) == "Weapon 1"  # no such passive


def test_a_unique_sceptre_replaces_the_talisman(tmp_path):
    w = wg.WornGear(tmp_path / "worn_gear.json")
    w.wear("Tester", _held("Talismans"), build=_planned(WILDS))
    for rarity in ("Unique", "Relic"):
        text = _held("Sceptres").replace("Rare", rarity)
        assert w.choose_slot("Tester", text, build=_planned(WILDS)) == "Weapon 1"


@pytest.mark.parametrize("off", ["Spears", "Wands"])
def test_giants_blood_does_not_allow_every_off_hand(tmp_path, off):
    w = wg.WornGear(tmp_path / "worn_gear.json")
    w.wear("Tester", _held(off), slot="Weapon 2")
    w.wear("Tester", _held("Two Hand Maces"), build=_planned(GIANTS))
    assert list(w.worn("Tester")) == ["Weapon 1"]


# -- what an item is besides its numbers and modifiers (2026-12-24)

def _all(text):
    """Everything two items are compared by. The printed numbers count as
    numbers (_facts): "1,012 (augmented)" and "1012" are one."""
    p = item_parser.parse(text)
    props = {k: v for k, v in p.properties.items()
             if k.lower() not in ("armour", "evasion rating", "energy shield", "spirit",
                                  "attacks per second") and not k.endswith(" Damage")
             or any(u["text"].startswith(k + ":") for u in p.unread)}
    return dict(_facts(text), base=p.base, props=props, runes=p.rune_sockets,
                flags={k: v for k, v in p.flags.items() if v},
                unread=[(u["kind"], u["text"]) for u in p.unread],
                mods=[(m.text, m.section) for m in p.mods])


def _full(*sections, cls="Body Armours", rarity="Rare", names=("Test Shelter", "Example Mail")):
    return facts.item(cls, rarity, list(names), *sections)


FULL = [
    _full("Armour: 90\nRunic Ward: 40 (augmented)", "Sockets: S S ", "Item Level: 20",
          "+9 to maximum Life", "Corrupted"),
    _full("Armour: many", "Item Level: 20", "+9 to maximum Life", "Twice Corrupted"),
    _full("Physical Damage: 4 to 9\nAttacks per Second: 1.2", "Item Level: 20",
          "Grants Skill: Level 5 Example Bolt", "+9 to maximum Life", "Mirrored",
          cls="Wands", names=("Test Song", "Example Wand")),
    _full("Item Level: 20", "Cannot be Frozen", "+9 to maximum Life", "Unmodifiable"),
    _full("Item Level: 20", "+7% to Cold Resistance (implicit)", "Knocks back.",
          "Quality (Life Modifiers): +20% (augmented)", "+9 to maximum Life",
          cls="Rings", names=("Test Band", "Example Ring")),
    _full("Charm Slots: 2 (augmented)", "Item Level: 20", "+9 to maximum Life",
          cls="Belts", names=("Test Cord", "Example Belt")),
    facts.SPEAR, facts.BOW_MULTI, facts.ROBE, facts.SCEPTRE, facts.EXCEPTIONAL, RARE_GLOVES,
]


@pytest.mark.parametrize("text", FULL)
def test_a_filed_item_reads_back_whole(tmp_path, text):
    s = _store(tmp_path)
    slot = s.wear("Hero", text)
    again = _store(tmp_path)  # after a restart
    assert _all(again.item("Hero", slot).text) == _all(text)
    assert wg.Baseline(again, "Hero").complete(slot) is True
    assert wg.entry_of(wg.item_text(again.entry("Hero", slot))) == again.entry("Hero", slot)
    raw = (tmp_path / wg.FILE_NAME).read_text(encoding="ascii")
    assert (item_parser.parse(text).name or "Item Level") not in raw


def _magic(name, *sections, cls="Crossbows"):
    return facts.item(cls, "Magic", [name], *sections)


@pytest.mark.parametrize("names", [None, {"makeshift crossbow": "Makeshift Crossbow"}])
def test_a_stored_magic_base_is_never_parsed_again(tmp_path, names):
    text = _magic("Tested Makeshift Crossbow of Trial",
                  "Physical Damage: 7-14\nAttacks per Second: 1.6", "Item Level: 20",
                  "+9 to Strength\n+9 to Dexterity")
    pressed = item_parser.parse(text)
    assert pressed.base == "Makeshift Crossbow"
    s = _store(tmp_path)
    s.wear("Hero", text)
    held = _store(tmp_path).item("Hero", "Weapon 1").text
    back = item_parser.parse(held, names=names)
    assert back.base == "Makeshift Crossbow" and back.unread == [] and len(back.mods) == 2
    assert back.display_name == "Makeshift Crossbow"
    assert wg.entry_of(held) == s.entry("Hero", "Weapon 1")
    entry = dict(s.entry("Hero", "Weapon 1"), base=None)  # filed without a base
    assert item_parser.BASE_LINE not in wg.item_text(entry)
    assert item_parser.parse(wg.item_text(entry)).base is None


def test_a_better_base_list_still_corrects_a_stored_magic_base(tmp_path):
    s = _store(tmp_path)  # one modifier: the shape can't tell the prefix
    s.wear("Hero", _magic("Tested Makeshift Crossbow of Trial", "Item Level: 20",
                          "+9 to Strength"))
    held = s.item("Hero", "Weapon 1").text
    assert item_parser.parse(held).base == "Tested Makeshift Crossbow"
    assert item_parser.parse(held, names={
        "makeshift crossbow": "Makeshift Crossbow"}).base == "Makeshift Crossbow"


def test_a_stored_white_base_keeps_its_first_word(tmp_path):
    s = _store(tmp_path)
    s.wear("Hero", facts.item("Gloves", "Normal", ["Exceptional Mitts"], "Armour: 9"))
    first = s.entry("Hero", "Gloves")["base"]
    doc = dict(s.entry("Hero", "Gloves"), base="Exceptional Mitts")  # filed with the list
    assert first == "Mitts"
    assert item_parser.parse(wg.item_text(doc)).base == "Exceptional Mitts"


def test_complete_needs_every_field_of_a_worn_item(tmp_path):
    s = _store(tmp_path)
    s.wear("Hero", RARE_GLOVES)
    doc = json.loads((tmp_path / wg.FILE_NAME).read_text(encoding="ascii"))
    entry = doc["characters"]["Hero"]["slots"]["Gloves"]
    for name, bad in [(n, None) for n in wg.RECORDED] + [
            ("state", ["corrupted", 5]), ("state", ["shiny"]), ("runes", -1), ("runes", True),
            ("props", {"Ward": 5}), ("props", {"a": "b"}), ("props", {"Ward: 1\nArmour": "2"}),
            ("lines", ["a\nb"]), ("lines", "x"), ("lines", ["x"] * item_parser.MAX_UNREAD)]:
        slots = {"Gloves": dict(entry, **{name: bad})}
        jsonfile.write_json(tmp_path / wg.FILE_NAME, {
            "schema": 1, "characters": {"Hero": {"n": 1, "slots": slots}}})
        s = _store(tmp_path)
        assert name not in s.worn("Hero")["Gloves"], (name, bad)
        assert wg.Baseline(s, "Hero").complete("Gloves") is False
    assert wg.Baseline(s, "Hero").complete("Boots") is False
    assert wg.Baseline(None, "Hero").complete("Gloves") is False


def test_an_item_with_too_many_modifiers_is_not_complete(tmp_path):
    s = _store(tmp_path)
    mods = "\n".join("+%d to maximum Life" % i for i in range(1, wg.MAX_MODS + 2))
    assert s.wear("Hero", _full("Item Level: 20", mods)) == "Body Armour"
    assert wg.Baseline(s, "Hero").complete("Body Armour") is False


# -- an entry filed before its corrupted / mirrored state was recorded

BOW = _full("Physical Damage: 20-30\nAttacks per Second: 1.2", "Item Level: 20",
            "+9 to maximum Life", "Corrupted", cls="Bows", names=("Test Barrage", "Crude Bow"))


def _older(tmp_path, text, slot, *drop):
    entry = {k: v for k, v in wg.entry_of(text).items() if k not in wg.RECORDED + drop}
    jsonfile.write_json(tmp_path / wg.FILE_NAME, {
        "schema": 1, "characters": {"Hero": {"n": 1, "slots": {slot: dict(entry, n=1)}}}})
    s = _store(tmp_path)
    return wg.Baseline(s, "Hero"), s.item("Hero", slot).text


@pytest.mark.parametrize("drop", [(), ("printed",)])
def test_the_same_item_filed_earlier_is_no_change(tmp_path, drop):
    base, old = _older(tmp_path, BOW, "Weapon 1", *drop)
    text, as_is = base.compared("Weapon 1", old + "\n+5 to Strength", BOW)
    assert as_is is False  # its state is known now: it is the pressed item
    assert _all(text)["flags"] == {"corrupted": True}
    assert _all(text)["damage"] == _all(BOW)["damage"]
    assert text.endswith("\n+5 to Strength")  # a probe line stays
    assert base.compared("Weapon 1", BOW, BOW) == (BOW, False)


def test_another_item_against_an_unknown_state_raises_no_quality(tmp_path):
    base, old = _older(tmp_path, BOW, "Weapon 1", "printed")
    new = BOW.replace("Physical", "Quality: +12%\nPhysical").replace("+9 to", "+30 to")
    assert base.compared("Weapon 1", new, new) == (new, True)
    text, as_is = base.compared("Weapon 1", old, new)
    assert as_is is True and item_parser.parse(text).quality == 12  # unknown: no difference
    # a slot with a whole entry, or none, is left alone
    s = _store(tmp_path)
    s.wear("Hero", RARE_GLOVES)
    base = wg.Baseline(s, "Hero")
    for slot in ("Gloves", "Boots"):
        assert base.compared(slot, new, new) == (new, False)


def test_a_granted_skill_never_filed_is_unknown_not_absent(tmp_path):
    wand = _full("Item Level: 20", "Grants Skill: Level 5 Example Bolt", "+9 to maximum Life",
                 cls="Wands", names=("Test Song", "Example Wand"))
    base, old = _older(tmp_path, wand, "Weapon 1")
    assert base.complete("Weapon 1") is False and "Grants" not in old
    new = wand.replace("+9", "+30")
    text, _as_is = base.compared("Weapon 1", old, new)
    assert item_parser.parse(text).properties["Grants Skill"] == "Level 5 Example Bolt"
    other = new.replace("Example Wand", "Other Wand")  # its own base has its own skill
    assert "Grants" not in base.compared("Weapon 1", old, other)[0]
