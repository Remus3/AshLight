"""TC-CAMPAIGN-KEEP (decision 0057): keep or vendor with no build loaded.

Fixture items at levels 10, 30 and 60 give the expected verdict and the
thresholds met, with the exact card words; a broken rule file keeps the
last good copy with a Checks note; every entry carries src and checked;
the boots band agrees with campaign.DEFAULT_BOOTS_LEVEL; a compared item
gives no keep part; card lines fit 26 characters (CARD-LINE-LIMIT-COPY).
LEVEL-RULES (0057 amendment 2026-12-24): offence checks by item class, and
Vendor only for armour or a belt with nothing of worth on it. Mod wordings
are the 1.0 ones (CONSTRUCTED items)."""

import json
import os

import pytest

from level_rules_util import CAPS
from server.al import campaign, hotreload
from server.al.core import Core
from server.al.state import eval_card_text
from server.al.text import levelling
from server.al.theorycraft import cardparts, codec, evaluate, item, levelrules, live
from server.al.theorycraft.cardparts import keep
from tc_eval_fixtures import EVAL_BUILD_XML


def gear(item_class, *mods, name="Test Piece", base="Plain Base"):
    lines = [f"Item Class: {item_class}", "Rarity: Rare", name, base, "--------",
             "Item Level: 40", "--------", *mods]
    return "\n".join(lines) + "\n"


GLOVES_10 = gear("Gloves", "+12 to maximum Life", "+9% to Fire Resistance")
RING_30 = gear("Rings", "+20 to maximum Life", "+13% to all Elemental Resistances")
HELMET_30 = gear("Helmets", "+30 to maximum Life", "10% increased Armour")
ARMOUR_60 = gear("Body Armours", "+70 to maximum Life", "+26% to Cold Resistance",
                 "+5% to Fire Resistance")
BOOTS_60 = gear("Boots", "+80 to maximum Life", "+30% to Fire Resistance")
FAST_BOOTS_60 = gear("Boots", "+80 to maximum Life", "+30% to Fire Resistance",
                     "15% increased Movement Speed")
BOOTS_10 = gear("Boots", "+8 to maximum Life", "+4% to Cold Resistance")
UNID = ("Item Class: Gloves\nRarity: Rare\nTest Piece\nPlain Base\n--------\n"
        "Item Level: 40\n--------\nUnidentified\n")


@pytest.fixture(autouse=True)
def fresh_parts():
    cardparts.reset()
    yield
    cardparts.reset()


def ctx_for(text, level, build=None, worn=False):
    return {"text": text, "parsed": item.parse(text),
            "result": evaluate.evaluate(text, build, None), "build": build,
            "character": "Tester", "level": level, "area_id": None,
            "config": lambda: {"worn_gear": worn}}


def card_for(text, level, build=None, worn=False):
    ctx = ctx_for(text, level, build, worn)
    card = live.compact(ctx["result"])
    card["parts"] = cardparts.compute(ctx)
    return card, eval_card_text(card)


# -- verdicts and exact words -------------------------------------------------

def test_level_10_gloves_keep():
    card, t = card_for(GLOVES_10, 10)
    value = card["parts"]["keep"]
    assert [value[k] for k in ("status", "why", "level", "need", "of", "count")] == [
        "keep", "count", 10, 1, 6, 2]
    assert [(r["label"], r["min"], r["have"]) for r in value["met"]] == [
        ("life", 10, 12), ("fire res", 8, 9)]
    assert (t["word"], t["tone"], t["answers"]) == ("Keep", "upgrade", True)
    assert t["head"] == "Keep - 2 of 6 met, Lv 10"
    assert t["item"] == "Test Piece"
    assert t["line"] == "No build to compare"
    assert t["notes"] == [
        "Worth keeping: it meets 2 of 6 levelling thresholds for level 10.",
        "Thresholds met: life 10+, fire res 8+."]


def test_level_30_ring_keep_counts_all_elemental_for_each():
    _card, t = card_for(RING_30, 30)
    assert t["head"] == "Keep - 3 of 6 met, Lv 30"
    assert t["notes"] == [
        "Worth keeping: it meets 3 of 6 levelling thresholds for level 30.",
        "Thresholds met: fire res 12+, cold res 12+, lightning res 12+."]


def test_level_30_helmet_with_one_check_met_is_not_vendor():
    card, t = card_for(HELMET_30, 30)
    assert card["parts"]["keep"]["status"] == "cant_tell"
    assert (t["word"], t["tone"], t["answers"]) == ("Can't tell", "note", True)
    assert t["head"] == "Can't tell - 1 of 6 met"
    assert t["notes"] == [
        "Can't tell: it meets 1 of 6 levelling thresholds for level 30, and 2 are needed.",
        "Thresholds met: life 25+."]


def test_level_60_armour_keep():
    _card, t = card_for(ARMOUR_60, 60)
    assert t["head"] == "Keep - 2 of 6 met, Lv 60"
    assert t["notes"] == [
        "Worth keeping: it meets 2 of 6 levelling thresholds for level 60.",
        "Thresholds met: life 65+, cold res 25+."]


def test_level_60_boots_without_speed_cant_tell():
    _card, t = card_for(BOOTS_60, 60)
    assert (t["word"], t["head"]) == ("Can't tell", "Can't tell - no move speed")
    assert t["notes"] == [
        "Can't tell: it lacks move speed 10+, which this levelling rule needs at level 60.",
        "Thresholds met: life 65+, fire res 25+."]
    _card, t = card_for(FAST_BOOTS_60, 60)
    assert t["head"] == "Keep - 3 of 7 met, Lv 60"
    assert t["notes"][1] == "Thresholds met: life 65+, fire res 25+, move speed 10+."


def test_level_10_boots_have_no_speed_rule_and_none_met():
    _card, t = card_for(BOOTS_10, 10)
    assert t["head"] == "Vendor - 0 of 6 met, Lv 10"
    assert t["notes"] == [
        "Vendor: it meets 0 of 6 levelling thresholds for level 10, and 1 is needed.",
        "Nearest: life 8, under 10 for level 10.",
        "Judged on mods only; base defence is not checked."]


def test_missing_level_or_unidentified_names_the_input():
    card, t = card_for(GLOVES_10, None)
    assert card["parts"]["keep"] == {"status": "no_level"}
    assert (t["word"], t["head"], t["answers"]) == ("Can't tell", "Can't tell - level unknown", False)
    assert t["notes"] == ["Keep or vendor needs your character level from Client.txt."]
    card, t = card_for(UNID, 30)
    assert card["error"] == "unidentified" and "keep" not in card["parts"]
    assert t["notes"] == []
    assert t["answers"] is False


def test_no_part_for_items_the_table_does_not_cover():
    flask = "Item Class: Life Flasks\nRarity: Normal\nSmall Life Flask\n--------\n"
    jewel = "Item Class: Jewels\nRarity: Rare\nX\nRuby\n--------\n+10 to maximum Life\n"
    for text in (flask, jewel, "not an item at all"):
        card, _t = card_for(text, 30)
        assert "keep" not in card["parts"]


# -- a loaded build -----------------------------------------------------------

def test_a_compared_item_gives_no_keep_part():
    ctx = ctx_for(GLOVES_10, 30)
    ctx["result"] = dict(ctx["result"], ok=True, error=None)
    assert keep.compute(ctx) is None


@pytest.mark.parametrize("error", ["no build loaded", "plan ahead", "slot unknown"])
def test_part_answers_for_every_error_without_a_comparator(error):
    """A plan far above the character is loaded, yet compares nothing."""
    ctx = ctx_for(GLOVES_10, 10)
    ctx.update(build=object(), result=dict(ctx["result"], error=error))
    assert keep.compute(ctx)["status"] == "keep"


@pytest.mark.parametrize("error", ["not judged", "unidentified", "not yet", "not an item",
                                   "no gear slot for this item class", None])
def test_part_is_silent_for_every_other_error(error):
    ctx = ctx_for(GLOVES_10, 10)
    ctx["result"] = dict(ctx["result"], error=error)
    assert keep.compute(ctx) is None


def test_press_with_and_without_build(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    core = Core(runtime=tmp_path / "rt", log_path=str(log), poll_s=0.05)
    try:
        core.state.level = 30
        core.last_eval.run(RING_30)
        ev = core.state.snapshot()["eval"]
        assert ev["error"] == "no build loaded"
        assert ev["parts"]["keep"]["status"] == "keep"
        assert ev["text"]["head"] == "Keep - 3 of 6 met, Lv 30"
        core.builds.load_code(codec.encode(
            EVAL_BUILD_XML.replace('level="80"', 'level="30"')))
        ev = core.state.snapshot()["eval"]
        assert ev["ok"] and "keep" not in ev["parts"]
        assert not ev["text"]["head"].startswith(("Keep", "Vendor"))
    finally:
        core.close()


# -- card line lengths --------------------------------------------------------

def test_card_lines_fit_26():
    """CARD-LINE-LIMIT-COPY: the head fits 26 at every level and count (HEAD_MAX
    is 26 since CARD-LINE-LIMIT-FLIP); level 100 with a word Vendor drops
    the level, never the count."""
    assert levelling.HEAD_MAX == levelling.HEAD_FIT == 26
    for level in range(1, 101):
        for status in ("keep", "vendor"):
            for of in range(1, 7):
                value = {"status": status, "why": "count", "level": level, "need": 2, "of": of,
                         "count": of, "met": [], "missed": []}
                h = levelling.head(value)
                assert len(h) <= 26 and f"{of} of {of} met" in h, h
    value = {"status": "vendor", "why": "count", "level": 100, "need": 2, "of": 6, "count": 0,
             "met": [], "missed": []}
    assert levelling.head(value) == "Vendor - 0 of 6 met"
    value["status"], value["count"] = "keep", 6
    assert levelling.head(value) == "Keep - 6 of 6 met, Lv 100"
    for text, level in ((GLOVES_10, 10), (RING_30, 30), (HELMET_30, 30),
                        (ARMOUR_60, 60), (BOOTS_60, 60), (BOOTS_10, 10)):
        _card, t = card_for(text, level)
        assert len(t["head"]) <= 26 and len(t["line"]) <= 26, t
        for note in t["notes"]:
            assert note.isascii() and "!" not in note and len(note.split()) <= 20, note


# -- the rule file ------------------------------------------------------------

def test_every_entry_has_src_and_checked():
    doc = json.loads(levelrules.PATH.read_text(encoding="ascii"))
    checks = [c for band in doc["bands"] + doc["families"] for c in band["checks"]]
    checks += doc["notable"]
    assert checks
    for c in checks:
        assert isinstance(c.get("src"), str) and c["src"].strip(), c
        assert isinstance(c.get("checked"), str) and len(c["checked"]) == 10, c
    assert levelrules.validate(doc)["bands"]
    assert levelrules._watch.error is None and levelrules.table()["bands"]


def test_boots_band_agrees_with_campaign_default():
    doc = levelrules.table()
    speed_bands = [b for b in doc["bands"]
                   if any(c["id"] == "speed" and c["slots"] == ["Boots"] for c in b["checks"])]
    assert speed_bands
    assert min(b["min_level"] for b in speed_bands) == campaign.DEFAULT_BOOTS_LEVEL == 16
    assert all(any(c["id"] == "speed" for c in b["checks"])
               for b in doc["bands"] if b["min_level"] >= campaign.DEFAULT_BOOTS_LEVEL)
    assert levelrules.band_for(doc, 15)["max_level"] == 15


def test_rule_file_is_watched_by_the_core_registry():
    assert levelrules._watch in hotreload.REGISTRY.watches()


def _bump(path, text):
    path.write_text(text, encoding="ascii")
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 2_000_000_000))


def test_broken_rule_file_keeps_last_good_copy_with_a_checks_note(tmp_path):
    good = json.loads(levelrules.PATH.read_text(encoding="ascii"))
    f = tmp_path / "level_rules.json"
    reg = hotreload.Registry()
    w = levelrules.watch(f, registry=reg)
    _bump(f, json.dumps(good))
    first = w.get()
    assert first["bands"] and w.error is None
    _bump(f, "{half written")
    assert w.get() is first
    assert w.error == ("Levelling rules did not load (not valid JSON at line 1). "
                       "The last good copy stays in use.")
    assert reg.notes() == [w.error]
    bad = json.loads(json.dumps(good))
    del bad["bands"][1]["checks"][0]["src"]
    _bump(f, json.dumps(bad))
    assert w.get() is first and "has no src" in w.error
    gap = json.loads(json.dumps(good))
    gap["bands"][1]["min_level"] = 17
    _bump(f, json.dumps(gap))
    assert w.get() is first and "does not start at level 16" in w.error
    code = json.loads(json.dumps(good))
    code["bands"][0]["checks"][0]["min"] = "__import__('os')"
    _bump(f, json.dumps(code))
    assert w.get() is first and "has no positive min" in w.error
    _bump(f, json.dumps(good))
    assert w.get()["bands"] and w.error is None and reg.notes() == []


def test_no_table_gives_no_part(monkeypatch):
    monkeypatch.setattr(levelrules, "table", dict)
    assert keep.compute(ctx_for(GLOVES_10, 30)) is None


def test_missed_must_head_names_the_check_and_fits_26():
    """Design review TCK-3: a missed must check is named, never a count that
    reads like a pass; every must label of the table fits."""
    doc = levelrules.table()
    labels = {c["label"] for b in doc["bands"] for c in b["checks"] if c["must"]}
    assert labels == {"move speed"}
    value = {"status": "cant_tell", "why": "missed", "level": 20, "need": 2, "of": 6, "count": 5,
             "met": [], "missed": [{"label": "move speed", "min": 10, "have": 0}]}
    assert levelling.head(value) == "Can't tell - no move speed"


# -- LEVEL-RULES: the check family follows the item class ----------------------

ATTACK = ("Bows", "Crossbows", "One Hand Maces", "Two Hand Maces", "One Hand Swords",
          "Two Hand Swords", "One Hand Axes", "Two Hand Axes", "Claws", "Daggers", "Flails",
          "Spears", "Quarterstaves", "Talismans", "Traps")
CASTER = ("Wands", "Staves", "Foci")
SHIELDS = ("Shields", "Bucklers")
VENDOR = ("Helmets", "Body Armours", "Gloves", "Boots", "Belts")
EVERY = ATTACK + CASTER + SHIELDS + VENDOR + ("Sceptres", "Quivers", "Amulets", "Rings")


def text_of(cls, rarity, *lines, base="Plain Base", before=()):
    names = ["Test Piece", base] if rarity in ("Rare", "Unique") else [base]
    head = [f"Item Class: {cls}", f"Rarity: {rarity}", *names]
    parts = ["\n".join(head)] + ["\n".join(b) for b in before] + ["Item Level: 21"]
    return "\n--------\n".join(parts + (["\n".join(lines)] if lines else [])) + "\n"


def answer(text, level=21, worn=False):
    card, t = card_for(text, level, worn=worn)
    return card["parts"].get("keep"), t


KEEPS = [
    ("Sceptres", "38% increased Spirit", "Spirit"),
    ("Sceptres", "+1 to Level of all Minion Skills", "minion levels"),
    ("Sceptres", "Minions have 20% increased maximum Life", "a minion mod"),
    ("Sceptres", "Allies in your Presence deal 12% increased Damage", "an ally mod"),
    ("Amulets", "+1 to Level of all Trap Skills", "skill levels"),
    ("Amulets", "+16 to Spirit", "Spirit"),
]


@pytest.mark.parametrize("cls,line,label", KEEPS)
def test_a_listed_line_keeps_a_sceptre_or_an_amulet(cls, line, label):
    for level in (1, 21, 70, None):
        value, t = answer(text_of(cls, "Magic", line), level)
        assert value["found"] == [label]
        assert (t["word"], t["tone"], t["head"]) == ("Keep", "upgrade", f"Keep - {label}")
        assert t["notes"][0] == f"Worth keeping: it has {label}." and t["answers"]


# (class, line with {} for the roll, label, the minimum per level band)
STRONG = [
    ("Wands", "{}% more Spell Damage", "spell damage", (23, 27, 32, 37)),
    ("Wands", "{}% increased Spell Damage", "spell damage", (35, 45, 55, 65)),
    ("Wands", "{}% increased Cold Damage", "elemental damage", (35, 45, 55, 65)),
    ("Wands", "Gain {}% of Damage as Extra Fire Damage", "extra damage", (13, 16, 19, 22)),
    ("Wands", "{}% increased Cast Speed", "cast speed", (9, 13, 16, 19)),
    ("Wands", "+{} to Level of all Lightning Spell Skills", "spell levels", (1, 1, 2, 2)),
    ("Staves", "{}% increased Spell Damage", "spell damage", (69, 89, 109, 129)),
    ("Staves", "{}% more Spell Damage", "spell damage", (37, 44, 51, 58)),
    ("Staves", "Gain {}% of Damage as Extra Cold Damage", "extra damage", (26, 31, 37, 43)),
    ("Staves", "{}% increased Cast Speed", "cast speed", (14, 19, 24, 29)),
    ("Foci", "{}% more Spell Damage", "spell damage", (10, 10, 13, 16)),
    ("Foci", "{}% increased Cast Speed", "cast speed", (9, 9, 13, 16)),
    ("Bows", "{}% increased Physical Damage", "physical damage", (49, 65, 85, 110)),
    ("Spears", "Adds {0} to {0} Lightning Damage", "added damage", (3.5, 8, 12, 18)),
    ("Quarterstaves", "{}% increased Attack Speed", "attack speed", (5, 8, 14, 17)),
    ("Two Hand Maces", "+{} to Level of all Melee Skills", "skill levels", (1, 1, 1, 2)),
    ("Quivers", "Adds {0} to {0} Fire damage to Attacks", "added damage", (3.5, 5, 8, 12)),
    ("Quivers", "{}% increased Attack Speed", "attack speed", (5, 5, 5, 8)),
]


@pytest.mark.parametrize("cls,line,label,mins", STRONG)
def test_a_weapon_line_is_strong_from_its_band_minimum(cls, line, label, mins):
    for levels, low in zip(((1, 15), (16, 32), (33, 52), (53, 100)), mins):
        for level in levels:
            value, t = answer(text_of(cls, "Magic", line.format(low)), level)
            assert (value["found"], t["head"]) == ([label], f"Keep - {label}")
            if low > 1:
                under = line.format(int(low - 0.5))
                value, t = answer(text_of(cls, "Magic", under), level)
                assert (value["status"], t["head"]) == ("cant_tell", "Can't tell - low rolls")
                assert t["notes"] == [
                    f"Under {low}{' average' if 'Adds' in under else ''} for level {level}: {under}."]


def test_a_rare_weapon_needs_two_strong_lines():
    more, cast = "30% more Spell Damage", "20% increased Cast Speed"
    value, t = answer(text_of("Wands", "Rare", more, cast, "+30 to maximum Mana"))
    assert t["head"] == "Keep - cast speed"  # the strongest: highest over its minimum
    assert t["notes"] == ["Worth keeping: it has cast speed and spell damage."]
    value, t = answer(text_of("Wands", "Rare", more, "9% increased Cast Speed"))
    assert (value["status"], t["head"]) == ("cant_tell", "Can't tell - 1 good line")
    assert t["notes"] == ["It has one strong line, spell damage; a rare needs 2."]
    value, t = answer(text_of("Wands", "Rare", "25% more Spell Damage",
                              "9% increased Cast Speed"))
    assert (value["status"], t["head"]) == ("cant_tell", "Can't tell - low rolls")
    assert t["notes"] == [
        "Under 27 for level 21: 25% more Spell Damage."]


def test_strong_lines_count_stat_keys_not_checks():
    two = text_of("Bows", "Rare", "Adds 6 to 12 Fire Damage", "Adds 6 to 12 Cold Damage")
    assert answer(two)[1]["head"] == "Keep - added damage"
    assert answer(two)[0]["found"] == ["added damage"]


def test_plus_one_level_is_strong_at_21_and_not_at_40():
    text = text_of("Wands", "Magic", "+1 to Level of all Spell Skills")
    assert answer(text, 21)[1]["head"] == "Keep - spell levels"
    assert answer(text, 40)[1]["head"] == "Can't tell - low rolls"
    text = text_of("Bows", "Magic", "+1 to Level of all Projectile Skills")
    assert answer(text, 40)[1]["head"] == "Keep - skill levels"
    assert answer(text, 53)[1]["head"] == "Can't tell - low rolls"


def test_a_best_possible_roll_never_reads_low_rolls():
    mins = {(f["id"], c["id"]): c["min"] for f in levelrules.table()["families"]
            for c in f["checks"] if c["min"]}
    assert set(CAPS) <= set(mins)
    over = {k: (mins[k], cap) for k, cap in CAPS.items()
            if any(c is not None and m > c for m, c in zip(mins[k], cap))}
    assert over == {}


def test_low_rolls_needs_a_line_the_rule_counts():
    for cls in ("Rings", "Shields", "Amulets", "Wands", "Foci"):
        value, t = answer(text_of(cls, "Magic", "+10 to Strength"))
        assert (value["status"], t["head"]) == ("cant_tell", "Can't tell - no mod counts")
        assert t["notes"] == ["None of its mods counts toward the levelling rule for this item."]
    for line in ("+9 to maximum Life", "+6% to Fire and Chaos Resistances"):
        assert answer(text_of("Rings", "Magic", line))[1]["head"] == "Can't tell - low rolls"


def test_an_unread_line_is_named_on_a_weapon_too():
    _v, t = answer(text_of("Wands", "Magic", "Something new and unknown"))
    assert t["head"] == "Can't tell - unread line"


# -- LEVEL-RULES: the focus, combined resistances, energy shield ---------------

def test_a_focus_keeps_by_the_bands_or_by_strong_lines():
    _v, t = answer(text_of("Foci", "Rare", "+40 to maximum Life", "+14% to Fire Resistance"))
    assert t["head"] == "Keep - 2 of 6 met, Lv 21"
    _v, t = answer(text_of("Foci", "Rare", "+12% to Fire Resistance", "+12% to Cold Resistance",
                           "10% more Spell Damage", "9% increased Cast Speed"))
    assert t["head"] == "Keep - spell damage"
    value, t = answer(text_of("Foci", "Rare", "+5 to Strength"))
    assert (value["status"], t["head"]) == ("cant_tell", "Can't tell - no mod counts")


@pytest.mark.parametrize("lines,level,res", [
    (("+7% to Fire Resistance", "+7% to Cold Resistance", "+7% to Lightning Resistance"), 1, 21),
    (("+11% to Fire Resistance", "+11% to Cold Resistance", "+4% to Chaos Resistance"), 21, 26),
    (("+11% to Fire and Cold Resistances", "+4% to Chaos Resistance"), 21, 26),
    (("+6% to Fire and Chaos Resistances", "+11% to Cold Resistance", "+3% to Fire Resistance"),
     21, 26),
    (("+8% to all Elemental Resistances",), 21, 24)])
def test_near_threshold_resistances_count_together(lines, level, res):
    for cls in ("Gloves", "Rings", "Foci", "Shields"):
        value, t = answer(text_of(cls, "Rare", *lines), level)
        assert (value["why"], t["head"]) == ("resist", f"Keep - {res}% resistances")
        assert t["notes"][0].startswith(f"Its resistances total {res}%; level {level} needs ")


def test_combined_resistances_do_not_replace_a_must_check():
    _v, t = answer(text_of("Boots", "Rare", "+8% to all Elemental Resistances"))
    assert t["head"] == "Can't tell - no move speed"


def test_maximum_and_minion_resistances_are_not_added():
    value, _t = answer(text_of("Gloves", "Rare", "+30% to Maximum Fire Resistance",
                               "Minions have +30% to all Elemental Resistances"))
    assert value["status"] == "cant_tell" and value["res"] is None


def test_flat_energy_shield_is_a_band_check():
    _v, t = answer(text_of("Gloves", "Rare", "+25 to maximum Energy Shield",
                           "+25 to maximum Life"))
    assert t["head"] == "Keep - 2 of 6 met, Lv 21"
    _v, t = answer(text_of("Gloves", "Rare", "+20 to maximum Energy Shield"))
    assert t["head"] == "Can't tell - energy shield"
    assert t["notes"][1] == "Nearest: energy shield 20, under 25 for level 21."


# -- LEVEL-RULES: white items --------------------------------------------------

def test_white_gloves_are_vendor_from_level_16():
    text = text_of("Gloves", "Normal")
    value, t = answer(text, 15)
    assert (value["status"], t["head"]) == ("cant_tell", "Can't tell - plain base")
    assert t["notes"] == ["Can't tell: a white item has no added mods to judge.",
                          "If that slot is empty, wear it."]
    value, t = answer(text, 16)
    assert (value["status"], t["head"]) == ("vendor", "Vendor - no added mods")
    assert t["notes"] == ["Vendor: a white item has no added mods to judge.",
                          "If that slot is empty, wear it.",
                          "Base defence is not checked."]


@pytest.mark.parametrize("base,before", [
    ("Exceptional Stocky Mitts", ()), ("Superior Stocky Mitts", ()),
    ("Stocky Mitts", (["Quality: +5% (augmented)"],))])
def test_an_exceptional_or_quality_white_is_never_vendor(base, before):
    for level in (1, 16, 60, 100):
        value, t = answer(text_of("Gloves", "Normal", base=base, before=before), level)
        assert (value["status"], t["head"]) == ("cant_tell", "Can't tell - base bonus")
        assert t["notes"][0] == "Quality or base bonus: the rule does not judge it."


@pytest.mark.parametrize("cls,line", [
    ("Wands", "+12 to Dexterity"), ("Wands", "8% increased Attack Speed"),
    ("Bows", "10% increased Cast Speed"), ("Bows", "31% more Spell Damage"),
    ("Maces", "+12 to Strength"), ("Spears", "10% reduced Attack Speed"),
    ("Sceptres", "+30 to maximum Mana")])
def test_a_weapon_without_a_line_of_its_own_family_reads_cant_tell(cls, line):
    cls = "One Hand Maces" if cls == "Maces" else cls
    value, t = answer(text_of(cls, "Magic", line))
    assert value["status"] == "cant_tell" and value["found"] == []
    assert (t["word"], t["head"]) == ("Can't tell", "Can't tell - no mod counts")
    assert t["notes"] == ["None of its mods counts toward the levelling rule for this item."]


def test_a_granted_skill_is_no_keep_line():
    for cls, line in (("Sceptres", "Grants Skill: Level 5 Skeletal Warrior Minion (implicit)"),
                      ("Wands", "Grants Skill: Level 5 Chaos Bolt (implicit)")):
        assert answer(text_of(cls, "Normal", line))[0]["status"] == "cant_tell"


def test_a_base_types_own_line_never_keeps_but_still_blocks_vendor():
    """Every quiver of a base prints it, so it says nothing of this drop."""
    line = "Adds 1 to 3 Physical Damage to Attacks (implicit)"
    assert answer(text_of("Quivers", "Magic", line))[1]["head"] == "Can't tell - no mod counts"
    value, t = answer(text_of("Amulets", "Normal", "+12 to Spirit (implicit)"))
    assert (value["found"], t["head"]) == ([], "Can't tell - Spirit")
    value, _t = answer(text_of("Belts", "Normal", "10% increased Cast Speed (implicit)"))
    assert (value["status"], value["notable"]) == ("cant_tell", "cast speed")
    # the thresholds still count it: a resistance is a resistance
    value, _t = answer(text_of("Rings", "Normal", "+20% to Fire Resistance (implicit)"), 10)
    assert value["status"] == "keep"


def test_an_answer_that_needs_the_level_says_so():
    for cls, rarity, line in (("Wands", "Magic", "31% more Spell Damage"),
                              ("Bows", "Rare", "+12 to Dexterity"),
                              ("Amulets", "Magic", "+20 to maximum Life")):
        value, t = answer(text_of(cls, rarity, line), None)
        assert value == {"status": "no_level"} and t["head"] == "Can't tell - level unknown"
    assert answer(text_of("Wands", "Normal"), None)[1]["head"] == "Can't tell - plain base"
    assert answer(text_of("Sceptres", "Magic", "+30 to maximum Mana"), None)[1]["head"] == (
        "Can't tell - no mod counts")


def test_amulet_and_ring_use_the_thresholds():
    value, t = answer(text_of("Amulets", "Rare", "+39 to maximum Life",
                              "+15% to Fire Resistance"))
    assert (value["status"], t["head"]) == ("keep", "Keep - 2 of 6 met, Lv 21")
    for cls in ("Rings", "Amulets", "Shields"):
        value, t = answer(text_of(cls, "Rare", "+5 to Strength"))
        assert (value["status"], t["head"]) == ("cant_tell", "Can't tell - no mod counts")
    _v, t = answer(text_of("Rings", "Rare", "10% increased Cast Speed"))
    assert t["head"] == "Can't tell - cast speed"


def test_printed_dps_is_a_fact_on_an_attack_weapon():
    facts = ["Physical Damage: 40-66 (augmented)", "Elemental Damage: 2-30 (lightning)",
             "Attacks per Second: 1.10"]
    value, t = answer(text_of("Bows", "Magic", "Adds 2 to 30 Lightning Damage", before=[facts]))
    assert value["dps"] == 75.9
    assert t["notes"] == ["Worth keeping: it has added damage.",
                          "Printed DPS: 75.9. The levelling rule does not use it."]
    value, t = answer(text_of("Bows", "Normal", before=[facts]))
    assert value["status"] == "cant_tell" and value["dps"] == 75.9
    half = [facts[0], "Elemental Damage: 2 to 30", facts[2]]
    for cls, block in (("Bows", half), ("Bows", facts[:2]), ("Wands", facts)):
        assert answer(text_of(cls, "Normal", before=[block]))[0]["dps"] is None


# -- LEVEL-RULES: Vendor -------------------------------------------------------

LINES = ["+12 to Dexterity", "+3 to maximum Life", "10% increased Light Radius",
         "+20 to Accuracy Rating", "25% increased Armour", "31% more Spell Damage",
         "+30 to maximum Energy Shield", "Adds 1 to 2 Physical Damage to Attacks"]


@pytest.mark.parametrize("rarity", ["Normal", "Magic", "Rare", "Unique"])
def test_only_plain_armour_and_belts_can_read_vendor(rarity):
    """No weapon, off-hand, ring, amulet or unique can produce Vendor."""
    got = set()
    for cls in EVERY:
        for level in (1, 21, 60):
            for lines in [()] + [(ln,) for ln in LINES]:
                value, t = answer(text_of(cls, rarity, *lines), level)
                assert value is not None, cls
                assert (value["status"] == "vendor") == (t["word"] == "Vendor")
                if value["status"] == "vendor":
                    got.add(cls)
    assert got == (set() if rarity == "Unique" else set(VENDOR))


def test_a_rule_file_cannot_widen_vendor():
    """The Vendor limits are code, so an edited table cannot lift them."""
    assert levelrules.VENDOR_SLOTS == {"Helmet", "Body Armour", "Gloves", "Boots", "Belt"}
    assert levelrules.VENDOR_RARITIES == {"NORMAL", "MAGIC", "RARE"}


def test_gloves_with_nothing_of_worth_read_vendor():
    value, t = answer(text_of("Gloves", "Rare", "+12 to Dexterity", "+20 to Accuracy Rating"))
    assert value["status"] == "vendor"
    assert (t["word"], t["tone"], t["head"]) == ("Vendor", "note", "Vendor - 0 of 6 met, Lv 21")
    assert t["notes"][-1] == "Judged on mods only; base defence is not checked."


NOTABLE = [
    ("Gloves", "+1 to Level of all Melee Skills", "skill levels"),
    ("Helmets", "+1 to Level of all Minion Skills", "skill levels"),
    ("Body Armours", "+17 to Spirit", "Spirit"),
    ("Body Armours", "+15 to maximum Energy Shield", "energy shield"),
    ("Body Armours", "42% increased Armour and Energy Shield", "energy shield"),
    ("Boots", "15% increased Movement Speed", "move speed"),
    ("Gloves", "Adds 3 to 5 Cold damage to Attacks", "added damage"),
    ("Gloves", "7% increased Attack Speed", "attack speed"),
    ("Body Armours", "10% increased Cast Speed", "cast speed"),
    ("Body Armours", "20% increased Spell Damage", "a damage mod"),
    ("Body Armours", "15% increased Lightning Damage", "a damage mod"),
    ("Helmets", "15% increased Critical Hit Chance", "a crit mod"),
    ("Helmets", "Grants Skill: Level 5 Example Aura", "a skill grant"),
    ("Helmets", "Grants Skill: Level 5 Example Aura (implicit)", "a skill grant"),
    ("Belts", "Minions have 12% increased maximum Life", "a minion mod"),
]


@pytest.mark.parametrize("cls,line,label", NOTABLE)
def test_a_notable_line_blocks_vendor(cls, line, label):
    value, t = answer(text_of(cls, "Magic", line), 10)
    assert (value["status"], value["notable"]) == ("cant_tell", label)
    assert t["head"] == f"Can't tell - {label}"
    assert t["notes"][0] == f"Can't tell: it has {label}, so it may be worth keeping."


@pytest.mark.parametrize("rarity", ["Normal", "Magic", "Rare"])
@pytest.mark.parametrize("cls", ["Rings", "Shields", "Amulets"])
def test_a_notable_line_on_an_item_that_is_never_vendor(cls, rarity):
    """LEVEL-RULES-NOTABLE-WORDS: Vendor is no answer here, so no note names it."""
    for line, label in (("10% increased Cast Speed (implicit)", "cast speed"),
                        ("15% increased Critical Hit Chance (implicit)", "a crit mod")):
        value, t = answer(text_of(cls, rarity, line), worn=True)
        assert (value["why"], value["can_vendor"]) == ("notable", False)
        assert t["head"] == f"Can't tell - {label}"
        assert t["notes"] == [f"Can't tell: it has {label}; compare it yourself.", WEAR]
        assert not any("vendor" in note.lower() for note in t["notes"])


def test_a_notable_line_on_a_focus_gets_the_same_note():
    _v, t = answer(text_of("Foci", "Rare", "15% increased Critical Hit Chance"))
    assert t["notes"][0] == "Can't tell: it has a crit mod; compare it yourself."


def test_an_older_answer_without_the_vendor_flag_keeps_its_note():
    value, t = answer(text_of("Gloves", "Magic", "7% increased Attack Speed"), 10)
    assert value.pop("can_vendor") is True
    assert levelling.verdict_note(value) == t["notes"][0]


@pytest.mark.parametrize("line", [
    "10% reduced Movement Speed", "+20% of Armour also applies to Elemental Damage",
    "3 to 5 Physical Thorns damage"])
def test_a_penalty_or_defence_line_does_not_block_vendor(line):
    assert answer(text_of("Body Armours", "Magic", line))[0]["status"] == "vendor"


def test_speed_only_boots_past_level_16_read_cant_tell():
    value, t = answer(text_of("Boots", "Magic", "15% increased Movement Speed"))
    assert (value["status"], t["head"]) == ("cant_tell", "Can't tell - 1 of 7 met")


def test_an_unread_line_blocks_vendor():
    text = text_of("Gloves", "Rare", "Something new and unknown", "+12 to Dexterity")
    parsed = item.parse(text)
    assert [u["kind"] for u in parsed.unread] == ["line"]
    value, t = answer(text)
    assert (value["status"], value["why"]) == ("cant_tell", "unread")
    assert t["head"] == "Can't tell - unread line"
    assert t["notes"][0] == "Can't tell: AshLight could not read one of its lines."


# -- LEVEL-RULES: uniques, unmet requirements ----------------------------------

def test_a_unique_gets_no_verdict():
    head_hunter = text_of("Belts", "Unique", "+50 to maximum Life", "+30 to Strength",
                          "When you kill a Rare monster, you gain its Modifiers for 60 seconds",
                          base="Heavy Belt")
    for text in (head_hunter, text_of("Wands", "Unique", "31% more Spell Damage"),
                 text_of("Boots", "Unique", "+80 to maximum Life", "+40% to Fire Resistance",
                         "30% increased Movement Speed")):
        for level in (None, 21, 90):
            value, t = answer(text, level)
            assert value == {"status": "unique"}
            assert (t["word"], t["tone"], t["head"]) == (
                "Can't tell", "note", "Can't tell - unique")
            assert t["notes"] == ["Unique: its effect is not judged."] and t["answers"]


def test_unidentified_wins_over_unique():
    text = "Item Class: Belts\nRarity: Unique\nHeavy Belt\n--------\nUnidentified\n"
    value, t = answer(text)
    assert value is None and t["head"] == "Can't tell - identify it"


@pytest.mark.parametrize("block,level", [
    (["Requires: Level 22"], 21), (["Requires: Level 12, 40 (unmet) Str"], 21),
    (["You cannot use this item. Its stats will be ignored"], 21)])
def test_an_item_the_character_cannot_use_gets_no_levelling_word(block, level):
    """evaluate() answers these with "not yet"; the part never says Keep."""
    text = text_of("Gloves", "Rare", "+90 to maximum Life", "+30% to Fire Resistance",
                   before=[block])
    value, t = answer(text, level)
    assert value is None and t["word"] not in ("Keep", "Vendor")
    text = text.replace("Level 22", "Level 21").replace(" (unmet)", "")
    if "cannot use" not in text:
        assert answer(text, level)[0]["status"] == "keep"


# -- LEVEL-RULES: the table ----------------------------------------------------

def test_every_gear_class_has_one_family():
    doc = levelrules.table()
    for cls in EVERY:
        assert levelrules.family_for(doc, cls) is not None, cls
        assert levelrules.family_for(doc, cls.upper()) is not None
    for cls in ("Jewels", "Life Flasks", "Charms", "Waystones", "", None):
        assert levelrules.family_for(doc, cls) is None
    names = [c for f in doc["families"] for c in f["classes"]]
    assert len(names) == len(set(names))


def test_every_label_fits_its_head():
    doc = levelrules.table()
    for f in doc["families"]:
        for c in f["checks"]:
            assert len(f"Keep - {c['label']}") <= 26
    for c in doc["notable"]:
        assert len(f"Can't tell - {c['label']}") <= 26


@pytest.mark.parametrize("change,why", [
    (lambda d: d["families"][0].pop("classes"), "has no classes"),
    (lambda d: d["families"][1]["classes"].append(d["families"][0]["classes"][0]), "repeats"),
    (lambda d: d["families"][0]["checks"][0].pop("src"), "has no src"),
    (lambda d: d["families"][0].update(bands="yes"), "bands is not true or false"),
    (lambda d: d["families"][0].update(checks=[], bands=False), "has no checks"),
    (lambda d: d.update(notable=[]), "notable is not a list"),
    (lambda d: d["notable"][0].update(label="a label that is too long"), "no short label"),
    (lambda d: d["notable"][0].pop("has"), "has no lines"),
    (lambda d: d.update(schema=2), "schema is not 3"),
    (lambda d: d["families"][0]["checks"][0].update(min=[1, 2, 3]), "min is not 4 positive"),
    (lambda d: d["families"][0]["checks"][0].update(min=[1, 2, 3, 0]), "min is not 4 positive"),
    (lambda d: d["families"][0]["checks"][0].update(min=[1, 2, 3, "4"]), "min is not 4 positive"),
    (lambda d: d["families"][0]["checks"][0].update(min=5), "min is not 4 positive"),
    (lambda d: d["families"][0]["checks"][0].pop("min"), "mixes strong and presence"),
    (lambda d: d["families"][0].pop("need"), "mixes strong and presence"),
    (lambda d: d["families"][0]["need"].update(RARE=0), "need is not a count"),
    (lambda d: d["bands"][1].pop("combined_res"), "no positive combined_res")])
def test_a_bad_table_is_refused(change, why):
    doc = json.loads(levelrules.PATH.read_text(encoding="ascii"))
    change(doc)
    with pytest.raises(ValueError, match=why):
        levelrules.validate(doc)


@pytest.mark.parametrize("change", [
    lambda d, worn: worn.update(bands=False, need={"MAGIC": 1, "RARE": 1},
                                checks=[dict(d["families"][0]["checks"][0])]),
    lambda d, worn: worn.update(bands=False, checks=[
        {k: v for k, v in d["families"][0]["checks"][0].items() if k != "min"}])])
def test_a_table_cannot_take_the_bands_from_armour(change):
    """Without them no line would stop Vendor."""
    doc = json.loads(levelrules.PATH.read_text(encoding="ascii"))
    change(doc, doc["families"][-1])
    with pytest.raises(ValueError, match="armour or belts without bands"):
        levelrules.validate(doc)


def test_no_vendor_without_bands_or_a_level():
    """The answer itself holds the line, whatever table it is given."""
    doc = levelrules.table()
    loose = dict(doc, families=[dict(f, bands=False) for f in doc["families"]])
    for level in (None, 21):
        for rarity in ("NORMAL", "MAGIC", "RARE"):
            got = levelrules.verdict(loose, level, "Gloves", ["Gloves"], rarity,
                                     {"#% increased Cast Speed": 10})
            assert got["status"] == "cant_tell"


# -- LEVEL-RULES: helpful notes ------------------------------------------------

WEAR = "Check what you wear here, pick I wear this, then check this again."


def test_the_nearest_line_stands_beside_the_thresholds_met():
    _v, t = answer(text_of("Helmets", "Rare", "+26 to maximum Life", "+9% to Fire Resistance"))
    assert t["head"] == "Can't tell - 1 of 6 met"
    assert t["notes"][1:3] == ["Thresholds met: life 25+.",
                               "Next closest: fire res 9, under 12 for level 21."]
    _v, t = answer(text_of("Helmets", "Rare", "+26 to maximum Life", "+13% to Fire Resistance",
                           "+9% to Cold Resistance"))
    assert t["notes"] == [  # enough met: no nearest line
        "Worth keeping: it meets 2 of 6 levelling thresholds for level 21.",
        "Thresholds met: life 25+, fire res 12+."]


def test_a_cant_tell_offers_the_worn_compare_where_the_button_is():
    ctx = ctx_for(text_of("Helmets", "Rare", "+26 to maximum Life"), 21)
    for config, shown in (({}, True), ({"worn_gear": True}, True), ({"worn_gear": False}, False)):
        ctx["config"] = lambda config=config: config
        card = live.compact(ctx["result"])
        card["parts"] = cardparts.compute(ctx)
        assert (WEAR in eval_card_text(card)["notes"]) is shown
    for text in (GLOVES_10, text_of("Gloves", "Rare", "+12 to Dexterity"), UNID,
                 text_of("Belts", "Unique", "+50 to maximum Life")):
        assert WEAR not in answer(text, 30, worn=True)[1]["notes"]


def test_no_answer_has_more_than_four_notes():
    facts = ["Physical Damage: 40-66", "Attacks per Second: 1.10"]
    for cls in ("Bows", "Foci", "Gloves", "Rings", "Belts"):
        for rarity in ("Normal", "Magic", "Rare"):
            for lines in ((), ("+26 to maximum Life", "+9% to Fire Resistance",
                               "17% more Spell Damage", "Adds 9 to 12 Fire Damage"),
                          ("+9% to Fire Resistance (implicit)",)):
                _v, t = answer(text_of(cls, rarity, *lines, before=[facts]), worn=True)
                assert 1 <= len(t["notes"]) <= 4, (cls, rarity, t["notes"])
