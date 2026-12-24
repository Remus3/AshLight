"""LEVEL-RULES (decision 0057): how often each levelling word is the answer.

tools/level_rules_share.py makes items from cached modifier data. The first
tests use a tiny made-up data set; the last ones guard the shares on the
cached Path of Building data and are skipped where it is not installed (CI).
The shares are of made-up items, not drop rates (see the tool)."""

import pytest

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

# (class group, rarity, word): the share in percent at levels 21 and 40, the
# middle of the two tier assumptions, as measured on 2026-12-24. A rule change
# moves these on purpose: run the tool, look at the answers, then write the
# new numbers here. Ruling targets: rare weapons Keep 20-65, magic 20-60.
LEVELS = (21, 40)
MEASURED = {
    ("armour", "Normal", "Vendor"): 95, ("armour", "Magic", "Vendor"): 57,
    ("armour", "Rare", "Vendor"): 20, ("armour", "Rare", "Keep"): 10,
    ("belt", "Rare", "Vendor"): 23, ("belt", "Rare", "Keep"): 3,
    ("shield", "Rare", "Keep"): 17, ("ring", "Rare", "Keep"): 27,
    ("amulet", "Rare", "Keep"): 48,
    ("attack", "Magic", "Keep"): 22, ("attack", "Rare", "Keep"): 18,
    ("caster", "Magic", "Keep"): 22, ("caster", "Rare", "Keep"): 24,
    ("sceptre", "Magic", "Keep"): 83, ("sceptre", "Rare", "Keep"): 100}
WIDTH = 13  # points either way: sampling, and the two tier assumptions


@pytest.fixture(scope="module", params=["flat", "low"])
def cached(request):
    root = lrs.checkout()
    if root is None:
        pytest.skip("the pinned Path of Building checkout is not installed")
    return lrs.shares(lrs.load(root), (15, *LEVELS), n=60, tiers=request.param)[0]


def test_shares_stay_where_they_were_measured(cached):
    got = {k: round(100 * lrs.share(cached, *k, levels=LEVELS)) for k in MEASURED}
    off = {k: (got[k], want) for k, want in MEASURED.items() if abs(got[k] - want) > WIDTH}
    assert off == {}


def test_vendor_only_for_armour_and_belts_and_no_word_for_a_unique(cached):
    vendor = {(g, r) for (g, r, _lv), words in cached.items() if words["Vendor"]}
    assert vendor <= {(g, r) for g in ("armour", "belt") for r in lrs.RARITIES}
    assert not any(words["Vendor"] for (_g, r, lv), words in cached.items()
                   if r == "Normal" and lv == 15)
    uniques = [words for (g, _r, _lv), words in cached.items() if g == "unique"]
    assert uniques and all(set(words) == {"Can't tell"} for words in uniques)
    assert all("no answer" not in words for words in cached.values())
