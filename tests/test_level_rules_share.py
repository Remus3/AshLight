"""LEVEL-RULES (decision 0057): how often each levelling word is the answer.

tools/level_rules_share.py makes items from cached modifier data. The first
tests use a tiny made-up data set; the last ones guard the shares on the
cached Path of Building data and are skipped where it is not installed (CI).
The shares are of made-up items, not drop rates (see the tool)."""

import pytest

from server.al.theorycraft import levelrules
from test_tc_levelrules import CAPS
from tools import level_rules_share as lrs

MODS = '''	["LifeA1"] = { type = "Prefix", affix = "Hale", "+(10-19) to maximum Life", statOrder = { 1 }, level = 1, group = "Life", weightKey = { "gloves", "default", }, weightVal = { 1, 0 }, modTags = { }, },
	["LifeA2"] = { type = "Prefix", affix = "Hearty", "+(90-99) to maximum Life", statOrder = { 1 }, level = 40, group = "Life", weightKey = { "gloves", "default", }, weightVal = { 1, 0 }, modTags = { }, },
	["NoGloves"] = { type = "Prefix", affix = "Other", "+(1-2) to Armour", statOrder = { 2 }, level = 1, group = "Armour", weightKey = { "gloves", "default", }, weightVal = { 0, 1 }, modTags = { }, },
	["Dex"] = { type = "Suffix", affix = "of the Test", "+(5-8) to Dexterity", "(1.5-2.5) Life Regeneration per second", statOrder = { 3, 4 }, level = 1, group = "Dex", weightKey = { "default", }, weightVal = { 1 }, modTags = { }, },
	["Own"] = { type = "Corrupted", affix = "", "+1 to Level of all Skills", statOrder = { 5 }, level = 1, group = "X", weightKey = { }, weightVal = { }, },
'''
BASES = '''itemBases["a/b"] = {
	name = "Plain Mitts",
	type = "Gloves",
	tags = { default = true, gloves = true, },
	implicit = "+(5-6) to Strength\\n+1 to Intelligence",
	req = { },
}
itemBases["a/c"] = {
	name = "Late Mitts",
	type = "Gloves",
	tags = { gloves = true, },
	req = { level = 45, dex = 9, },
}
itemBases["a/d"] = {
	name = "Some Flask",
	type = "Flask",
	tags = { flask = true, },
}
'''


@pytest.fixture
def small():
    return {"affixes": lrs.parse_affixes(MODS), "uniques": [],
            "bases": {"Gloves": lrs.parse_bases(BASES)}}


def test_the_cached_shapes_are_read(small):
    assert [a["kind"] for a in small["affixes"]] == ["Prefix", "Prefix", "Prefix", "Suffix"]
    assert small["affixes"][3]["lines"] == ["+(5-8) to Dexterity",
                                            "(1.5-2.5) Life Regeneration per second"]
    assert small["affixes"][0]["weights"] == [("gloves", 1), ("default", 0)]
    assert [(b["name"], b["level"], b["implicits"]) for b in small["bases"]["Gloves"]] == [
        ("Plain Mitts", 1, ["+(5-6) to Strength", "+1 to Intelligence"]), ("Late Mitts", 45, [])]
    with pytest.raises(ValueError, match="did not parse"):
        lrs.parse_affixes('\t["New"] = { type = "Prefix", shape = "changed" },')


def test_a_unique_gives_its_newest_variant():
    text = ("[[\nTest Band\nPlain Ring\nVariant: Old\nVariant: Current\nLevelReq: 5\n"
            "{variant:1}+1 to Armour\n{variant:2}+(3-4) to Armour\n{tags:life}+5 to Strength\n]]")
    assert lrs.parse_uniques(text, "Rings") == [
        ("Rings", ["Test Band", "Plain Ring"], ["+3 to Armour", "+5 to Strength"])]


def test_only_affixes_the_base_can_roll_are_drawn(small):
    """The first weight key the base has decides; a 0 there bars the affix."""
    tags = small["bases"]["Gloves"][0]["tags"]
    groups = [a["group"] for a, _w in lrs.pool(small["affixes"], tags, 10)]
    assert groups == ["Life", "Dex"]
    assert len(lrs.pool(small["affixes"], tags, 40)) == 3
    assert dict((a["level"], w) for a, w in lrs.skew(lrs.pool(small["affixes"], tags, 40))
                if a["group"] == "Life") == {1: 1, 40: 0.5}


def test_made_items_repeat_and_keep_the_affix_limits(small):
    def some(seed):
        maker = lrs.Maker(small, seed)
        return [maker.make("Gloves", r, 10) for r in lrs.RARITIES for _ in range(20)]
    assert some(1) == some(1) != some(2)
    for text in some(3):
        assert text.count("maximum Life") <= 1 and "Late Mitts" not in text
        assert "(5-6)" not in text and "to Armour" not in text


def test_the_script_says_when_there_is_no_data(monkeypatch, capsys):
    monkeypatch.setattr(lrs, "checkout", lambda: None)
    assert lrs.main([]) == 2
    assert "no cached modifier data" in capsys.readouterr().err


# -- the shipped rules on the cached data --------------------------------------

# (class group, rarity, word): the shares in percent at levels 21 and 40, for
# flat and low tiers, as measured on 2026-12-24. The items are seeded, so the
# same rules and data give the same numbers: a rule change moves these on
# purpose. Run the tool, look at the answers, then write the new numbers here.
# Ruling targets: rare weapons Keep 20-65, magic 20-60.
LEVELS, N = (21, 40), 60
MEASURED = {
    ("armour", "Normal", "Vendor"): (96.9, 97.3),
    ("armour", "Magic", "Keep"): (1.5, 1.2),
    ("armour", "Magic", "Vendor"): (59.2, 60.6),
    ("armour", "Rare", "Keep"): (12.5, 6.9),
    ("armour", "Rare", "Vendor"): (19.8, 22.1),
    ("belt", "Magic", "Vendor"): (65.0, 60.8),
    ("belt", "Rare", "Keep"): (5.8, 0.0),
    ("belt", "Rare", "Vendor"): (22.5, 25.0),
    ("ring", "Magic", "Keep"): (15.8, 16.7),
    ("ring", "Rare", "Keep"): (22.5, 20.0),
    ("shield", "Magic", "Keep"): (2.5, 1.7),
    ("shield", "Rare", "Keep"): (27.5, 7.5),
    ("amulet", "Magic", "Keep"): (11.7, 20.8),
    ("amulet", "Rare", "Keep"): (47.5, 50.8),
    ("attack", "Magic", "Keep"): (27.7, 16.0),
    ("attack", "Rare", "Keep"): (24.3, 11.1),
    ("caster", "Magic", "Keep"): (28.1, 20.6),
    ("caster", "Rare", "Keep"): (21.4, 14.2),
    ("sceptre", "Magic", "Keep"): (87.5, 84.2),
    ("sceptre", "Rare", "Keep"): (100.0, 100.0),
}


def width(want):
    """Points either way: 3, and a third of a small share, so none of them
    can fall to 0 unnoticed."""
    return min(3, max(want / 3, 0.5))


@pytest.fixture(scope="module", params=["flat", "low"])
def cached(request):
    root = lrs.checkout()
    if root is None:
        pytest.skip("the pinned Path of Building checkout is not installed")
    data = lrs.load(root)
    return request.param, lrs.shares(data, (15, *LEVELS), n=N, tiers=request.param)[0]


def test_shares_stay_where_they_were_measured(cached):
    column = ("flat", "low").index(cached[0])
    off = {}
    for key, wants in MEASURED.items():
        got = 100 * lrs.share(cached[1], *key, levels=LEVELS)
        if abs(got - wants[column]) > width(wants[column]):
            off[key] = (round(got, 1), wants[column])
    assert off == {}


def test_vendor_only_for_armour_and_belts_and_no_word_for_a_unique(cached):
    table = cached[1]
    vendor = {(g, r) for (g, r, _lv), words in table.items() if words["Vendor"]}
    assert vendor <= {(g, r) for g in ("armour", "belt") for r in lrs.RARITIES}
    assert not any(words["Vendor"] for (_g, r, lv), words in table.items()
                   if r == "Normal" and lv == 15)
    uniques = [words for (g, _r, _lv), words in table.items() if g == "unique"]
    assert uniques and all(set(words) == {"Can't tell"} for words in uniques)
    assert all("no answer" not in words for words in table.values())


def test_the_caps_are_the_pinned_datas(cached):
    root = lrs.checkout()
    got = lrs.caps(lrs.load(root), levelrules.table())
    assert {k: tuple(v) for k, v in got.items()} == CAPS
