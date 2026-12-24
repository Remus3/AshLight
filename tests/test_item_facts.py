"""Package PARSE (wave 83, rulings 3, 4, 13): the facts an item text prints.

CONSTRUCTED texts only (item_facts_fixtures.py); no clipboard, no network.
"""

import json
import time

import item_facts_fixtures as F
import pytest

from server.al.theorycraft import basetypes as bt
from server.al.theorycraft import item as it


def kinds(p):
    return [u["kind"] for u in p.unread]


# -- requirements (ruling 4)

def test_unmet_requirement_keeps_its_value_and_its_mark():
    p = it.parse(F.SPEAR)
    assert p.requirements == {"level": 72, "str": 149, "dex": 31}
    assert p.required_level == 72 and p.unmet == ("str",)
    p = it.parse(F.BOW_MULTI)
    assert p.requirements == {"level": 77, "dex": 163} and p.unmet == ("level",)


def test_full_attribute_word_without_a_level():
    p = it.parse(F.UNID_BOOTS)
    assert p.requirements == {"int": 78} and p.unmet == ("int",)
    assert p.required_level is None and p.unread == []


def test_requirements_block_keeps_the_mark():
    p = it.parse("Item Class: Wands\nRarity: Rare\nA\nB\n--------\nRequirements:\n"
                 "Level: 21 (unmet)\nInt: 81 (unmet)\nStr: 20\n")
    assert p.requirements == {"level": 21, "int": 81, "str": 20}
    assert p.unmet == ("level", "int")


def test_an_unknown_requirement_is_reported():
    p = it.parse(F.SPEAR.replace("31 (augmented) Dex", "31 Luck"))
    assert p.requirements == {"level": 72, "str": 149}
    assert p.unread == [{"kind": "requirement", "text": "31 Luck"}]


def test_identified_and_cannot_use():
    assert it.parse(F.SPEAR).identified and not it.parse(F.UNID_BOOTS).identified
    assert not it.parse(F.SPEAR).cannot_use
    for text in (F.CANNOT_USE_UNSEEN, F.CANNOT_USE_SPLIT_UNSEEN):
        p = it.parse(text)
        assert p.cannot_use and p.flags["cannot_use"] is True
        assert (p.name, p.base) == ("Test Track", "Example Shoes")
        assert p.required_level == 60 and [m.text for m in p.mods] == ["+30 to maximum Life"]
        assert p.warnings == [] and p.unread == []


# -- two-line modifiers and the "Unscalable Value" suffix

def test_second_line_keeps_the_modifiers_type_and_tier():
    a, b, c = it.parse(F.SPEAR).mods
    assert (b.section, b.kind, b.name, b.tier) == ("explicit", "prefix", "Testing", 4)
    assert (a.kind, a.tier) == ("prefix", 4) and (c.kind, c.tier) == ("suffix", 2)
    x, y = it.parse(F.ROBE).mods
    assert (y.section, y.kind, y.tier) == ("desecrated", "prefix", 1) and x.section == y.section
    assert [m.section for m in it.parse(F.IMPLICIT_PAIR).mods] == [
        "implicit", "implicit", "explicit"]


def test_a_header_ends_with_its_section_and_at_a_rune_line():
    text = F.IMPLICIT_PAIR + "20% increased Armour (rune)\n--------\n+5 to Strength\n"
    mods = it.parse(text).mods
    assert (mods[-2].section, mods[-2].kind, mods[-2].tier) == ("rune", None, None)
    assert (mods[-1].section, mods[-1].kind, mods[-1].tier) == ("explicit", None, None)


def test_a_reminder_over_two_lines_is_no_mod():
    text = F.IMPLICIT_PAIR.rstrip("\n") + "\n(Example reminder with 2 rows\nand 5 words)\n"
    assert len(it.parse(text).mods) == 3


def test_unscalable_value_and_word_ranges_leave_the_text():
    p = it.parse(F.UNSCALABLE)
    assert [m.text for m in p.mods] == ["Strikes deal Splash Damage", "Legacy of Topaz",
                                        "200% increased effect of Socketed Runes"]
    p = it.parse("Item Class: Rings\nRarity: Rare\nA\nB\n--------\nItem Level: 5\n--------\n"
                 "+5 to Strength (implicit) " + F.EM + " Unscalable Value\n"
                 "+6 to Strength - Unscalable Value (rune)\n")
    assert [(m.text, m.section) for m in p.mods] == [("+5 to Strength", "implicit"),
                                                     ("+6 to Strength", "rune")]


# -- Superior / Exceptional

def test_superior_and_exceptional_leave_the_base():
    p = it.parse(F.SUPERIOR, names={})
    assert (p.name, p.base, p.quality) == (None, "Golden Mail", 20)
    assert p.base_prefix == "Superior" and p.display_name == "Superior Golden Mail"
    p = it.parse(F.EXCEPTIONAL, names={})
    assert (p.base, p.base_prefix) == ("Spiked Spear", "Exceptional")
    assert it.parse(F.UNID_BOOTS.replace("Example S", "Superior Example S"),
                    names={}).base == "Example Sandals"


def test_a_base_really_called_exceptional_stays():
    names = {"exceptional idol": "Exceptional Idol"}
    assert bt.strip_quality_word("Exceptional Idol", names) == ("Exceptional Idol", None)
    assert bt.strip_quality_word("Superior", {}) == ("Superior", None)
    # a rare's own two name lines are never touched
    p = it.parse(F.SPEAR.replace("Test Thorn", "Superior Thorn"), names={})
    assert (p.name, p.base) == ("Superior Thorn", "Example Spear")


# -- printed numbers (rulings 3 and 13)

def test_weapon_numbers():
    p = it.parse(F.SPEAR)
    assert p.damage == ({"type": "physical", "min": 41, "max": 76},
                        {"type": "lightning", "min": 3, "max": 190})
    assert p.attacks_per_second == 1.68 and p.quality == 20 and p.unread == []
    p = it.parse(F.BOW_MULTI)
    assert p.damage == ({"type": "physical", "min": 97, "max": 1012},
                        {"type": "fire", "min": 66, "max": 125},
                        {"type": "lightning", "min": 4, "max": 135})
    assert p.unread == []


def test_defences_and_spirit():
    p = it.parse(F.ROBE)
    assert (p.armour, p.evasion, p.energy_shield, p.spirit) == (1647, 583, 85, None)
    assert it.parse(F.SCEPTRE).spirit == 152
    assert p.damage == () and p.attacks_per_second is None and p.flask_recovery is None


def test_flask_recovery():
    p = it.parse(F.MANA_FLASK)
    assert p.flask_recovery == {"mana": 1155, "seconds": 3.4}
    p = it.parse(F.MANA_FLASK.replace("(augmented) Mana over", "Life and 20 Mana over"))
    assert p.flask_recovery == {"life": 1155, "mana": 20, "seconds": 3.4}
    p = it.parse(F.MANA_FLASK.replace("1,155 (augmented) Mana", "3 Wishes"))
    assert p.flask_recovery is None and kinds(p) == ["recovery"]


@pytest.mark.parametrize("old,new,kind,field,empty", [
    ("Physical Damage: 41-76", "Physical Damage: 41", "damage", "damage", ()),
    ("Lightning Damage: 3-190", "Lightning Damage: 3-190 (void)", "damage", "damage", ()),
    ("Lightning Damage: 3-190 (lightning)", "Void Damage: 3-190", "damage", "damage", ()),
    ("Attacks per Second: 1.68", "Attacks per Second: fast", "attacks_per_second",
     "attacks_per_second", None),
    ("Quality: +20%", "Quality: fine", "quality", "quality", None),
])
def test_a_number_that_does_not_parse_is_unread(old, new, kind, field, empty):
    """One bad damage line leaves no damage at all: never half a DPS."""
    p = it.parse(F.SPEAR.replace(old, new))
    assert kinds(p) == [kind] and getattr(p, field) == empty
    assert len(p.unread[0]["text"]) <= it.MAX_UNREAD_TEXT


@pytest.mark.parametrize("line,kind", [
    ("Armour: lots", "armour"), ("Evasion Rating: 5 to 6", "evasion"),
    ("Energy Shield: -", "energy_shield"), ("Spirit: many", "spirit")])
def test_a_defence_that_does_not_parse_is_unread(line, kind):
    p = it.parse(F.ROBE.replace("Energy Shield: 85", line))
    assert kinds(p) == [kind] and getattr(p, kind) != 85


def test_a_dropped_line_of_plain_gear_is_unread():
    text = ("Item Class: Rings\nRarity: Rare\nA\nB\n--------\nItem Level: 5\n--------\n"
            "Cannot be Tested\n+5 to Strength\n")
    p = it.parse(text)
    assert p.unread == [{"kind": "line", "text": "Cannot be Tested"}]
    # a unique's flavour text looks the same, so it is not reported
    assert it.parse(text.replace("Rare", "Unique")).unread == []


def test_unread_is_bounded_and_the_dict_is_json():
    text = ("Item Class: Rings\nRarity: Rare\nA\nB\n--------\n"
            + "\n".join("Word%s here" % ("x" * i) for i in range(230)) + "\n")
    p = it.parse(text)
    assert len(p.unread) == it.MAX_UNREAD
    assert max(len(u["text"]) for u in p.unread) <= it.MAX_UNREAD_TEXT
    doc = json.loads(json.dumps(it.parse(F.SPEAR).to_dict()))
    assert doc["damage"][0] == {"type": "physical", "min": 41, "max": 76}
    assert doc["unmet"] == ["str"] and doc["identified"] is True


def test_absurd_numbers_are_unread():
    p = it.parse(F.ROBE.replace("Energy Shield: 85", "Energy Shield: " + "9" * 400))
    assert p.energy_shield is None and kinds(p) == ["energy_shield"]


def test_a_gem_keeps_its_own_properties():
    p = it.parse("Item Class: Skill Gems\nRarity: Gem\nExample Shot\n--------\nLevel: 21\n"
                 "Attack Damage: 164%\n--------\nRequires: Level 90, 157 Dex\nRequires: Bow\n")
    assert p.unread == [] and p.requirements == {"level": 90, "dex": 157}
    assert p.damage == () and p.properties["Requires"] == "Bow"


# -- review of 7a62654d (constructed texts, as every fixture here)

GEAR = ("Item Class: Gloves\nRarity: Rare\nTest Grip\nStocky Mitts\n--------\n"
        "Armour: 15\n--------\nItem Level: 40\n--------\n%s\n")


def test_an_unclosed_bracket_line_hides_nothing_after_it():
    p = it.parse(GEAR % "+30 to maximum Life\n(Leech something\n+12 to Strength\n"
                        "Adds 2 to 5(4-6) Fire Damage\n+9 to Dexterity (rune)")
    assert [m.text for m in p.mods] == ["+30 to maximum Life", "+12 to Strength",
                                        "Adds 2 to 5 Fire Damage", "+9 to Dexterity"]
    assert p.unread == [{"kind": "line", "text": "(Leech something"}]


def test_a_reminder_ends_at_its_own_bracket():
    p = it.parse(GEAR % "+30 to maximum Life\n(Leech (of any kind)\nrecovers over time)\n"
                        "+12 to Strength")
    assert [m.text for m in p.mods] == ["+30 to maximum Life", "+12 to Strength"]
    assert p.unread == []


def test_a_header_ends_an_unclosed_bracket():
    p = it.parse(GEAR % "{ Prefix Modifier }\n(Leech something\n{ Suffix Modifier }\n"
                        "+12 to Strength (once)")
    assert [m.text for m in p.mods] == ["+12 to Strength (once)"]
    assert kinds(p) == ["line"]


def test_a_sentence_on_plain_gear_is_unread():
    text = GEAR % "+30 to maximum Life\nHits always do a new thing."
    p = it.parse(text)
    assert p.unread == [{"kind": "line", "text": "Hits always do a new thing."}]
    assert it.parse(text.replace("Rare", "Unique")).unread == []


@pytest.mark.parametrize("line", [
    "Right click to drink. Can only hold charges while in belt.",
    "Used automatically when condition is met. Can only hold charges while in belt.",
    "Can only be equipped if you are wielding a Bow.",
    "Place into an allocated Jewel Socket on the Passive Skill Tree. Right click to "
    "remove from the Socket.",
    "Can be used in a Map Device, allowing you to enter a Map.",
    "An old saying about the sea...",
    '"An old saying about the sea."',
])
def test_known_help_and_flavour_is_not_unread(line):
    assert it.parse(GEAR % "+30 to maximum Life" + "--------\n" + line + "\n").unread == []


def test_an_unknown_property_is_unread_and_kept():
    text = (GEAR % "+30 to maximum Life").replace(
        "Armour: 15", "Armour: 15\nRunic Ward: 40\nBlock chance: 25%\n"
                      "Grants Skill: Level 5 Test Bolt")
    p = it.parse(text)
    assert p.unread == [{"kind": "line", "text": "Runic Ward: 40"}]
    assert p.properties["Runic Ward"] == "40"
    # Path of Building's own keys (its text has no item class) are not item lines
    pob = "Rarity: RARE\nTest Grip\nStocky Mitts\nSelected Variant: 2\nImplicits: 0\n+5 to Strength\n"
    assert it.parse(pob).unread == []


@pytest.mark.parametrize("value,want,unmet", [
    ("Level 40,62 Str", {"level": 40, "str": 62}, ()),
    ("Level 40,162 Str", {"level": 40, "str": 162}, ()),
    ("Level 40 Str 62", {"level": 40, "str": 62}, ()),
    ("Level 40 (unmet) Str 62 (unmet) Dex 9", {"level": 40, "str": 62, "dex": 9},
     ("level", "str")),
    ("Level 72, 1,012 Str", {"level": 72, "str": 1012}, ()),
])
def test_other_requirement_shapes(value, want, unmet):
    p = it.parse("Item Class: Gloves\nRarity: Normal\nStocky Mitts\n--------\nRequires: "
                 + value + "\n")
    assert (p.requirements, p.unmet, p.unread) == (want, unmet, [])


def test_a_number_of_thousands_of_digits_does_not_raise():
    big = "9" * 5000
    p = it.parse(f"Item Class: Rings\nRarity: Rare\nTest Loop\nGold Ring\n--------\n"
                 f"Quality: +{big}%\n--------\nItem Level: {big}\n--------\n"
                 f'{{ Prefix Modifier "Test" (Tier: {big}) }}\n+30 to maximum Life\n')
    assert p.item_level is None and p.quality is None and p.mods[0].tier is None
    assert kinds(p) == ["quality"]


# -- hostile clipboard text: the work grows with the text, not its square

class _Counted:
    """A pattern that counts its match() calls."""

    def __init__(self, pattern):
        self.pattern, self.calls = pattern, 0

    def match(self, *args):
        self.calls += 1
        return self.pattern.match(*args)


@pytest.mark.parametrize("line", ["(", "(x", "(a (b) c", "x)", "+5 to Strength (rune)"])
def test_brackets_are_matched_in_one_pass(monkeypatch, line):
    counted = _Counted(it._ADV_HEADER_RE)
    monkeypatch.setattr(it, "_ADV_HEADER_RE", counted)
    n = 1500
    it.parse(GEAR % "\n".join([line] * n))
    assert counted.calls <= 3 * n


@pytest.mark.parametrize("blank", [" ", "\t", chr(0xA0)])
def test_a_long_blank_run_in_a_header_is_cheap(blank):
    # processor time, not the clock: it was over 10 s, and is a few ms
    start = time.process_time()
    p = it.parse(GEAR % ('{ Prefix Modifier "Test' + blank * 60000 + 'Name" (Tier: 3) }\n'
                         "+12 to Strength"))
    assert time.process_time() - start < 3
    assert (p.mods[0].kind, p.mods[0].tier, p.mods[0].name) == ("prefix", 3, "Test Name")


def test_nested_and_neighbouring_reminders():
    p = it.parse(GEAR % "+30 to maximum Life\n(a\n(b\nc)\nd)\n+12 to Strength\n(open\n(e\nf)\n"
                        "+9 to Dexterity")
    assert [m.text for m in p.mods] == ["+30 to maximum Life", "+12 to Strength",
                                        "+9 to Dexterity"]
    assert p.unread == [{"kind": "line", "text": "(open"}]


def test_waystone_monster_counts_are_known():
    p = it.parse("Item Class: Waystones\nRarity: Normal\nTest Waystone\n--------\n"
                 "Magic Monsters: +20% (augmented)\nRare Monsters: +10% (augmented)\n")
    assert p.unread == [] and len(p.properties) == 2


def _cpu(call):
    start = time.process_time()
    out = call()
    return out, time.process_time() - start


@pytest.mark.parametrize("lead", ["{range:", "{range: ", "{range:1.", "{range:."])
def test_a_range_mark_with_thousands_of_digits_is_cheap(lead):
    # it was about 40 s of processor time, and is a few ms
    p, cpu = _cpu(lambda: it.parse(GEAR % (lead + "9" * 60000 + '"}+(40-60) to maximum Life')))
    assert cpu < 3
    assert p.mods[0].text == "+50 to maximum Life"


@pytest.mark.parametrize("mark,want", [("0", 40), ("1", 60), (".5", 50), (" 0.25 ", 45),
                                       ("0.50000000000000001", 50), ("5.", 50), ("x", 50)])
def test_a_range_mark_reads_as_before(mark, want):
    p = it.parse(GEAR % ("{range:%s}+(40-60) to maximum Life" % mark))
    assert p.mods[0].text == f"+{want} to maximum Life"
