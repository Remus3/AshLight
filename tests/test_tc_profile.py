"""Weight profile from the main skill's gem tags (decision 0024 amendment
2026-12-23, ruling 5 of wave 83).

Invented gems, items and builds; only the field names, tag words and stat
wordings are real. Temp dirs only; nothing is fetched and no calc runs.
"""

import json

import pytest

from server.al.theorycraft import evaluate, model, profile
from server.al.theorycraft import weights as wm

GEM = "Metadata/Items/Gems/"
ATTACK_SPEED = "#% increased Attack Speed"
CAST_SPEED = "#% increased Cast Speed"
SPELL_DAMAGE = "#% increased Spell Damage"
MORE_SPELL = "#% more Spell Damage"
LIGHTNING_LEVELS = "+# to Level of all Lightning Spell Skills"
COLD_LEVELS = "+# to Level of all Cold Spell Skills"
FIRE_TO_ATTACKS = "Adds # to # Fire damage to Attacks"
LIFE = "+# to maximum Life"


def _entry(name, tags, gid, support=False, crafting=("Any",), skill=None):
    return {gid: {"base_item": {"display_name": name, "id": gid,
                                "release_state": "released"},
                  "crafting_types": list(crafting) if crafting else None,
                  "gem_type": "support" if support else "active",
                  "grants_skills": [skill or gid.rsplit("/", 1)[-1] + "Player"],
                  "tags": list(tags)}}


GEMS = {}
for _row in (
        _entry("Example Bolt", ["grants_active_skill", "spell", "projectile", "lightning"],
               GEM + "SkillGemExampleBolt"),
        _entry("Example Hex Cloud", ["spell", "area", "chaos"], GEM + "SkillGemExampleHex"),
        _entry("Example Shot", ["attack", "projectile", "cold"], GEM + "SkillGemExampleShot"),
        _entry("Example Slam", ["attack", "melee", "slam"], GEM + "SkillGemExampleSlam"),
        _entry("Example Both", ["attack", "spell", "area"], GEM + "SkillGemExampleBoth"),
        _entry("Example Bones", ["minion", "persistent"], GEM + "SkillGemExampleBones"),
        _entry("Example Pact", ["minion", "spell"], GEM + "SkillGemExamplePact"),
        _entry("Example Trigger", ["meta", "trigger", "buff"], GEM + "SkillGemExampleTrigger"),
        _entry("Example Boost", ["support", "attack"], GEM + "SupportGemExampleBoost",
               support=True),
        _entry("Example Totem", ["meta", "spell", "totem"], GEM + "SkillGemExampleTotem"),
        # one name, two gems: a craftable one and an item-only one
        _entry("Example Twin", ["spell", "lightning"], GEM + "SkillGemExampleTwin"),
        _entry("Example Twin", ["attack", "cold"], GEM + "SkillGemExampleTwinUnique",
               crafting=None),
        # one name, two craftable gems of different kinds
        _entry("Example Clash", ["spell"], GEM + "SkillGemExampleClashA"),
        _entry("Example Clash", ["attack"], GEM + "SkillGemExampleClashB")):
    GEMS.update(_row)
INDEX = profile.index_from_doc(GEMS)

# the audit's caster case (finding 2), on an invented base
WORN_WAND = "Rarity: MAGIC\nExample Wand\n20% increased Cast Speed\n+40 to maximum Mana"
NEW_WAND = ("Item Class: Wands\nRarity: Rare\nExample Song\nExample Wand\n--------\n"
            "Item Level: 21\n--------\n31% more Spell Damage\n"
            "+1 to Level of all Lightning Spell Skills\n"
            "40% increased Critical Hit Chance for Spells\n")


def _gem(name, gid=None, enabled=True, skill=None):
    return model.Gem(name=name, gem_id=gid, enabled=enabled, skill_id=skill)


def _build(*gems, main=1, enabled=True, worn=None, class_name="Example"):
    gear = {"Weapon 1": model._item(1, worn)} if worn else {}
    return model.Build(raw_xml="<x/>", class_name=class_name, level=21,
                       main_skill_index=main,
                       skills=(model.SkillGroup(gems=tuple(gems), enabled=enabled),), gear=gear)


def _doc(*gems, doc=None):
    return profile.apply(doc or wm.defaults(), profile.choose(_build(*gems), INDEX))


# --- the choice ---------------------------------------------------------------------

def test_the_first_enabled_active_gem_decides():
    b = _build(_gem("Example Boost", GEM + "SupportGemExampleBoost"),
               _gem("Example Slam", GEM + "SkillGemExampleSlam", enabled=False),
               _gem("Example Bolt", GEM + "SkillGemExampleBolt"),
               _gem("Example Shot", GEM + "SkillGemExampleShot"))
    got = profile.choose(b, INDEX)
    assert got == {"basis": "spell", "skill": "Example Bolt", "elements": ["lightning"],
                   "tags": ["projectile", "spell"], "why": None}
    json.dumps(got)


def test_a_gem_is_found_by_id_then_skill_id_then_name():
    assert profile.choose(_build(_gem("x", GEM + "SkillGemExampleTwinUnique")),
                          INDEX)["basis"] == "attack"
    assert profile.choose(_build(_gem("x", skill="SkillGemExampleShotPlayer")),
                          INDEX)["basis"] == "attack"
    # a name two gems share means the craftable one
    assert profile.choose(_build(_gem("Example Twin")), INDEX)["basis"] == "spell"
    assert profile.choose(_build(_gem("example bolt")), INDEX)["basis"] == "spell"


@pytest.mark.parametrize("build, why", [
    (None, "no_build"),
    (_build(_gem("Example Bolt"), main=None), "no_group"),
    (_build(_gem("Example Bolt"), main=2), "no_group"),
    (_build(_gem("Example Bolt"), main=0), "no_group"),
    (_build(_gem("Example Bolt"), enabled=False), "no_group"),
    (_build(), "no_gem"),
    (_build(_gem("Example Bolt", enabled=False)), "no_gem"),
    (_build(_gem("Example Boost", GEM + "SupportGemExampleBoost")), "no_gem"),
    # an unknown gem is never skipped for a later one
    (_build(_gem("Nobody Knows"), _gem("Example Bolt")), "unknown_gem"),
    (_build(_gem("Example Clash")), "ambiguous"),
    (_build(_gem("Example Both")), "ambiguous"),
    (_build(_gem("Example Bones")), "no_kind"),
    (_build(_gem("Example Pact")), "ambiguous"),
    (_build(_gem("Example Trigger")), "no_kind"),
])
def test_anything_unclear_keeps_the_defaults(build, why):
    got = profile.choose(build, INDEX)
    assert (got["basis"], got["why"]) == (None, why)
    assert profile.apply(wm.defaults(), got) == wm.defaults()


def test_no_snapshot_gives_the_defaults(tmp_path):
    index = profile.index(tmp_path / "gems.json")
    got = profile.choose(_build(_gem("Example Bolt")), index)
    assert (got["basis"], got["why"]) == (None, "no_data")
    assert profile.apply(wm.defaults(), got) == wm.defaults()


def test_the_class_never_decides():
    for cls in ("Sorceress", "Warrior", None):
        b = _build(_gem("Example Shot"), class_name=cls)
        assert profile.choose(b, INDEX)["basis"] == "attack"
        assert profile.choose(_build(class_name=cls), INDEX)["basis"] is None


def test_the_snapshot_file_is_read_and_hot_reloaded(tmp_path):
    path = tmp_path / "gems.json"
    path.write_text(json.dumps(GEMS), encoding="utf-8")
    assert profile.choose(_build(_gem("Example Bolt")),
                          profile.index(path))["basis"] == "spell"
    path.write_text("{ damaged", encoding="utf-8")  # the last good copy stays
    assert profile.choose(_build(_gem("Example Bolt")),
                          profile.index(path))["basis"] == "spell"


def test_a_junk_snapshot_never_raises():
    for doc in (None, [], {"a": 1}, {"a": {"base_item": {"display_name": 5}, "tags": "x"}},
                {"a": {"base_item": {"display_name": "Example Bolt"}, "tags": [1, None]}}):
        got = profile.choose(_build(_gem("Example Bolt")), profile.index_from_doc(doc))
        assert got["basis"] is None


# --- the rows -----------------------------------------------------------------------

def test_a_spell_build_weighs_casting():
    w = _doc(_gem("Example Bolt"))["weights"]
    assert w[LIGHTNING_LEVELS] == w["+# to Level of all Spell Skills"] > 0
    for key in (ATTACK_SPEED, "+# to Accuracy Rating", "#% increased Physical Damage",
                "Adds # to # Physical Damage", "Adds # to # Fire Damage", FIRE_TO_ATTACKS,
                COLD_LEVELS, "#% increased Cold Damage", "+# to Level of all Melee Skills"):
        assert w[key] == 0, key
    for key in (CAST_SPEED, MORE_SPELL, SPELL_DAMAGE, "#% increased Lightning Damage",
                "Gain #% of Damage as Extra Cold Damage",
                "#% increased Critical Hit Chance for Spells",
                "+# to Level of all Projectile Skills"):
        assert w[key] > 0, key
    assert w[LIFE] == wm.DEFAULT_WEIGHTS[LIFE]


def test_a_chaos_spell_does_not_weigh_elemental_damage():
    w = _doc(_gem("Example Hex Cloud"))["weights"]
    assert w["#% increased Elemental Damage"] == 0 < w["#% increased Chaos Damage"]
    assert w["+# to Level of all Chaos Spell Skills"] > 0 == w[LIGHTNING_LEVELS]
    assert w["+# to Level of all Projectile Skills"] == 0


def test_a_spell_without_an_element_tag_leaves_the_element_lines_unread():
    doc = _doc(_gem("Example Totem"))
    assert LIGHTNING_LEVELS not in doc["weights"]
    assert doc["weights"]["#% increased Elemental Damage"] > 0
    assert profile.unread_offence({LIGHTNING_LEVELS: 1, MORE_SPELL: 5}, doc) == [LIGHTNING_LEVELS]


def test_an_attack_build_weighs_attacking():
    w = _doc(_gem("Example Shot"))["weights"]
    for key in (CAST_SPEED, SPELL_DAMAGE, MORE_SPELL, "+# to Level of all Spell Skills",
                LIGHTNING_LEVELS, "#% increased Critical Hit Chance for Spells",
                "+# to Level of all Melee Skills"):
        assert w[key] == 0, key
    for key in (ATTACK_SPEED, FIRE_TO_ATTACKS, "Gain #% of Damage as Extra Fire Damage",
                "+# to Level of all Projectile Skills", "Adds # to # Fire Damage"):
        assert w[key] > 0, key
    # an element the tags do not name may still ride on added damage
    assert w["#% increased Cold Damage"] > 0 and "#% increased Fire Damage" not in w
    slam = _doc(_gem("Example Slam"))["weights"]
    assert slam["+# to Level of all Melee Skills"] > 0
    assert slam["+# to Level of all Projectile Skills"] == 0


def test_the_input_document_is_not_changed_and_the_result_validates():
    doc = wm.defaults()
    out = _doc(_gem("Example Bolt"), doc=doc)
    assert doc == wm.defaults() != out
    assert wm.validate(out)["weights"] == out["weights"]
    assert out["sidegrade"] == doc["sidegrade"]


def test_the_players_rows_always_win(tmp_path):
    store = wm.WeightsStore(tmp_path / "w.json")
    doc = store.get()
    doc["weights"][ATTACK_SPEED] = 3.5              # an edited default row
    doc["weights"][LIGHTNING_LEVELS.lower()] = 7    # an added row, other case
    doc["weights"][FIRE_TO_ATTACKS] = 0             # an added row set to 0
    del doc["weights"]["+# to Accuracy Rating"]     # a removed row
    store.put(doc)
    for gem in ("Example Bolt", "Example Shot"):
        w = _doc(_gem(gem), doc=wm.WeightsStore(tmp_path / "w.json").get())["weights"]
        assert w[ATTACK_SPEED] == 3.5
        assert w[LIGHTNING_LEVELS.lower()] == 7 and LIGHTNING_LEVELS not in w
        assert w[FIRE_TO_ATTACKS] == 0
        assert "+# to Accuracy Rating" not in w


# --- the audit's cases --------------------------------------------------------------

def _verdict(text, build, doc):
    return evaluate.evaluate(text, build, doc)


def test_the_caster_wand_is_no_downgrade():
    b = _build(_gem("Example Bolt"), worn=WORN_WAND)
    before = _verdict(NEW_WAND, b, wm.defaults())
    assert (before["verdict"], before["score_delta"]) == ("unsure", -52)  # ruling 12
    after = _verdict(NEW_WAND, b, profile.apply(wm.defaults(), profile.choose(b, INDEX)))
    assert after["verdict"] == "upgrade"
    assert after["unweighted"] == []


def test_a_minion_skill_is_named_as_one():
    """evaluate.without_offence() hangs on this tag."""
    for gem in ("Example Bones", "Example Pact"):
        assert "minion" in profile.choose(_build(_gem(gem)), INDEX)["tags"]
    assert "minion" not in profile.choose(_build(_gem("Example Bolt")), INDEX)["tags"]


def test_an_attack_weapon_scores_nothing_for_a_caster():
    b = _build(_gem("Example Bolt"))
    bow = ("Item Class: Bows\nRarity: Rare\nExample Song\nExample Bow\n--------\n"
           "Item Level: 21\n--------\nAdds 9 to 16 Physical Damage\n"
           "12% increased Attack Speed\n+50 to Accuracy Rating\n")
    doc = profile.apply(wm.defaults(), profile.choose(b, INDEX))
    assert _verdict(bow, b, wm.defaults())["score"] > 0
    assert _verdict(bow, b, doc)["score"] == 0


# --- unread offence lines (ruling 12) -----------------------------------------------

@pytest.mark.parametrize("key", [
    MORE_SPELL, LIGHTNING_LEVELS, FIRE_TO_ATTACKS, "+# to Level of all Minion Skills",
    "#% increased Attack and Cast Speed", "+#% to Critical Hit Chance", "#% increased Spirit",
    "Gain #% of Damage as Extra Fire Damage", "Damage Penetrates #% Fire Resistance",
    "Bow Attacks fire an additional Arrow", "Minions deal #% increased Damage",
    "#% increased Damage with Bow Skills", "Critical Hits Poison the enemy"])
def test_offence_lines(key):
    assert profile.is_offence(key) and profile.is_offence(key.upper())


@pytest.mark.parametrize("key", [
    LIFE, "+#% to Fire Resistance", "#% increased Light Radius", "#% increased Projectile Speed",
    "#% of Damage taken Recouped as Life", "Hits against you have #% increased Critical Damage Bonus",
    "#% additional Physical Damage Reduction", "#% more damage taken while on Low Life",
    "+#% of Armour also applies to Elemental Damage", "#% increased Movement Speed",
    "Leeches #% of Physical Damage as Life", "#% of Damage is taken from Mana before Life",
    "Prevent +#% of Damage from Deflected Hits", "", None])
def test_not_offence_lines(key):
    assert not profile.is_offence(key)


def test_unread_offence_names_only_lines_without_a_row():
    stats = {MORE_SPELL: 31, LIGHTNING_LEVELS: 1, "#% increased Light Radius": 10,
             ATTACK_SPEED: 5, "+#% to Critical Hit Chance": 2, LIFE: 10}
    assert profile.unread_offence(stats, wm.defaults()) == [
        "#% more Spell Damage", "+# to Level of all Lightning Spell Skills",
        "+#% to Critical Hit Chance"]
    # a row at 0 was judged: it does not count here, so it is not unread
    assert profile.unread_offence(stats, _doc(_gem("Example Bolt"))) == [
        "+#% to Critical Hit Chance"]


def test_a_row_the_player_removed_is_not_unread():
    doc = wm.defaults()
    del doc["weights"][ATTACK_SPEED]
    assert profile.unread_offence({ATTACK_SPEED: 5}, doc) == []
    # a bare table (PoB's measured weights) has no removed rows
    assert profile.unread_offence({ATTACK_SPEED: 5}, doc["weights"]) == [ATTACK_SPEED]


# --- the authored table -------------------------------------------------------------

def test_every_new_row_is_a_reachable_key_with_a_source():
    for key, (size, twin, _source) in profile.NEW_ROWS.items():
        line = key.replace("+#", "+5").replace("#", "5")
        assert wm.stat_key(line)[0] == key
        assert key not in wm.DEFAULT_WEIGHTS and 0 < size <= 15, key
        assert twin in wm.DEFAULT_WEIGHTS, key


def test_the_decision_lists_every_new_row():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1]
            / "docs/decisions/0024-tc-delta.md").read_text(encoding="utf-8")
    text = " ".join(text.split())
    for key, (size, _twin, _source) in profile.NEW_ROWS.items():
        assert f"`{key}` {size:g}" in text, key
