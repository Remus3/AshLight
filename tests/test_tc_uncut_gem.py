"""TC-UNCUT-GEM (research 0064 G2, decision 0094): uncut gem advice on the
item-check press, from the build's gems (PoB build or Kindler stage) and
the cached gems snapshot. The item texts in tests/fixtures/uncut_gems are
SYNTHETIC (see its README): the snapshot's own base names and lines in the
item-text structure the item parser handles."""

import json
from pathlib import Path

import pytest

from server.al import gemunlock
from server.al.core import Core
from server.al.state import eval_card_text
from server.al.plug import gemadvice as gemplug
from server.al.text import gemadvice as gemwords
from server.al.theorycraft import cardparts, codec, evaluate, gemadvice, item, live, model
from server.al.theorycraft.cardparts import uncut

FIX = Path(__file__).parent / "fixtures" / "uncut_gems"
SKILL_10 = (FIX / "uncut_skill_10.txt").read_text(encoding="ascii")
SUPPORT_3 = (FIX / "uncut_support_3.txt").read_text(encoding="ascii")
SPIRIT_14 = (FIX / "uncut_spirit_14.txt").read_text(encoding="ascii")
SKILL_PROP_5 = (FIX / "uncut_skill_prop_5.txt").read_text(encoding="ascii")
ROOT = Path(__file__).resolve().parents[1]

PLAIN_GEM = """Item Class: Skill Gems
Rarity: Gem
Example Strike
--------
Level: 5
--------
Requires: Level 15
"""


def _levels(n):
    return {str(i): {"requirements": {"level": i * 3}} for i in range(1, n + 1)}


# A repoe-fork shaped gems snapshot (DATA-GEMS-SNAP); names invented.
GEMS_DOC = {
    "Metadata/Items/Gems/SkillGemEmberBolt": {
        "base_item": {"display_name": "Ember Bolt", "id": "Metadata/Items/Gems/SkillGemEmberBolt",
                      "release_state": "released"},
        "is_support": False, "tags": ["spell", "fire"], "crafting_level": 1, "per_level": _levels(20)},
    "Metadata/Items/Gems/SkillGemFrostLance": {
        "base_item": {"display_name": "Frost Lance", "id": "x", "release_state": "released"},
        "is_support": False, "tags": ["spell"], "crafting_level": 5, "per_level": _levels(20)},
    "Metadata/Items/Gems/SkillGemStormCall": {
        "base_item": {"display_name": "Storm Call", "id": "x", "release_state": "released"},
        "is_support": False, "tags": ["spell"], "crafting_level": 13, "per_level": _levels(20)},
    "Metadata/Items/Gems/SkillGemAshWard": {
        "base_item": {"display_name": "Ash Ward", "id": "x", "release_state": "released"},
        "is_support": False, "tags": ["buff", "persistent"], "crafting_level": 4,
        "per_level": _levels(20)},
    "Metadata/Items/Gems/SkillGemHiddenOne": {
        "base_item": {"display_name": "Hidden One", "id": "x", "release_state": "unreleased"},
        "is_support": False, "tags": ["spell"], "crafting_level": 1, "per_level": _levels(20)},
    "Metadata/Items/Gems/SupportGemSharpEdge": {
        "base_item": {"display_name": "Sharp Edge", "id": "Metadata/Items/Gems/SupportGemSharpEdge",
                      "release_state": "released"},
        "is_support": True, "tags": ["support"], "crafting_level": 2, "per_level": _levels(1)},
    "Metadata/Items/Gems/SupportGemSwiftCast": {
        "base_item": {"display_name": "Swift Cast", "id": "Metadata/Items/Gems/SupportGemSwiftCast",
                      "release_state": "released"},
        "is_support": True, "tags": ["support"], "crafting_level": 3, "per_level": _levels(1)},
    "Metadata/Items/Gems/SupportGemHeavyHand": {
        "base_item": {"display_name": "Heavy Hand", "id": "Metadata/Items/Gems/SupportGemHeavyHand",
                      "release_state": "released"},
        "is_support": True, "tags": ["support"], "crafting_level": 4, "per_level": _levels(1)},
    # no crafting_level: the snapshot gives no tier, so it is never claimed makeable
    "Metadata/Items/Gems/SkillGemQuietSpark": {
        "base_item": {"display_name": "Quiet Spark", "id": "x", "release_state": "released"},
        "is_support": False, "tags": ["spell"], "per_level": _levels(20)},
}
GEMS = gemadvice.table(GEMS_DOC)
# The export's real shape (field names, types, null habits), invented values:
# see tests/fixtures/gems_shape/README.md. GEMS_DOC above also carries
# is_support, per_level and requirements, which the export has never had.
REAL_SHAPE = json.loads((Path(__file__).parent / "fixtures" / "gems_shape" / "gems.json")
                        .read_text(encoding="ascii"))
REAL = gemadvice.table(REAL_SHAPE)


def gem(name, level, enabled=True):
    return model.Gem(name=name, level=level, enabled=enabled)


BUILD = model.Build(raw_xml="", skills=(
    model.SkillGroup(gems=(gem("Ember Bolt", 7), gem("Sharp Edge", 1),
                           gem("Swift Cast", 1, enabled=False))),
    model.SkillGroup(gems=(gem("Frost Lance", 12), gem("Heavy Hand", 1))),
    model.SkillGroup(gems=(gem("Storm Call", 1),)),
    model.SkillGroup(gems=(gem("Quiet Spark", 2),)),
    model.SkillGroup(gems=(gem("Ash Ward", 3), gem("Unknown Gem", 1)), enabled=False),
))


@pytest.fixture(autouse=True)
def fresh_parts():
    cardparts.reset()
    yield
    cardparts.reset()



# -- the uncut gem text --------------------------------------------------------

def test_fixture_shapes_parse_kind_and_level():
    assert gemadvice.parse_uncut(SKILL_10) == {"kind": "skill", "level": 10}
    assert gemadvice.parse_uncut(SUPPORT_3) == {"kind": "support", "level": 3}
    assert gemadvice.parse_uncut(SPIRIT_14) == {"kind": "spirit", "level": 14}
    assert gemadvice.parse_uncut(SKILL_PROP_5) == {"kind": "skill", "level": 5}
    crlf = SKILL_10.replace("\n", "\r\n")
    assert gemadvice.parse_uncut(crlf) == {"kind": "skill", "level": 10}


def test_fixtures_are_marked_synthetic():
    readme = (FIX / "README.md").read_text(encoding="ascii")
    assert readme.splitlines()[2].startswith("SYNTHETIC")


def test_other_items_are_not_uncut_gems():
    assert gemadvice.parse_uncut(PLAIN_GEM) is None
    assert gemadvice.parse_uncut("") is None
    assert gemadvice.parse_uncut(None) is None
    assert gemadvice.parse_uncut("x" * 9000) is None
    # a kind with no level is no answer (the item level is not the cut level)
    assert gemadvice.parse_uncut("Item Class: Uncut Skill Gems\nRarity: Currency\n"
                                 "Uncut Skill Gem\n--------\nItem Level: 12\n") is None


def test_item_parser_still_reads_the_uncut_text():
    parsed = item.parse(SKILL_10)
    assert parsed.item_class == "Uncut Skill Gems"
    assert parsed.base == "Uncut Skill Gem (Level 10)"


# -- the snapshot table ----------------------------------------------------------

def test_snapshot_kinds_tiers_needs_and_releases():
    assert GEMS["ember bolt"]["kind"] == "skill"
    assert GEMS["ash ward"]["kind"] == "spirit"
    assert GEMS["sharp edge"]["kind"] == "support"
    assert GEMS["frost lance"]["tier"] == 5
    assert GEMS["quiet spark"]["tier"] is None
    assert GEMS["ember bolt"]["max_level"] == 20
    assert "hidden one" not in GEMS


def test_the_shape_fixture_adds_no_field_the_export_lacks():
    common = {"base_item", "color", "crafting_level", "crafting_types", "gem_type",
              "grants_skills", "icon_dds_file", "requirement_weights", "skill_name",
              "support_name", "support_text", "tags", "tutorial_video", "ui_image"}
    for key, entry in REAL_SHAPE.items():
        own = "is_lineage" if entry["gem_type"] == "support" else "recommended_supports"
        assert set(entry) == common | {own}, key
        assert (entry["crafting_level"] == 0) == (entry["crafting_types"] is None), key


def test_real_shape_tiers_come_from_crafting_level():
    assert {k: r["tier"] for k, r in REAL.items()} == {
        "ember bolt": 1, "frost lance": 5, "storm call": 13, "ash ward": 4,
        "bone archer": 3, "echo totem": 7, "cinder pact": 8, "quick release": 1,
        "sharp edge": 2, "heavy hand": 4,
        # crafting_level 0: the export names no cut, so no tier is made up
        "relic flare": None, "old bloodline": None}
    # the export states no level requirement: unknown stays unknown
    assert {r["need"] for r in REAL.values()} == {None}
    assert gemadvice.table({"x": dict(REAL_SHAPE["Metadata/Items/Gems/SkillGemEmberBolt"],
                                      crafting_level=None)})["ember bolt"]["tier"] is None


def test_real_shape_kinds_follow_the_uncut_gem_that_makes_them():
    kinds = {k: r["kind"] for k, r in REAL.items()}
    assert kinds["ember bolt"] == "skill"            # the export says "active"
    assert kinds["ash ward"] == kinds["cinder pact"] == "spirit"
    # a persistent minion and a meta totem at a skill cut's tier: AshLight's
    # reading, so they are the only ones flagged
    assert kinds["bone archer"] == kinds["echo totem"] == "skill"
    assert {k for k, r in REAL.items() if r["inferred"]} == {"bone archer", "echo totem"}
    # what no uncut gem makes: a granted skill, a lineage support
    assert {k for k, r in REAL.items() if r["cut"] is not True} == {"relic flare",
                                                                    "old bloodline"}
    assert REAL["relic flare"]["cut"] is False and REAL["old bloodline"]["cut"] is False
    assert GEMS["quiet spark"]["cut"] is None        # no value at all: not known
    # one name, a granted skill first and a support second: the cuttable one
    assert kinds["quick release"] == "support"
    assert REAL["sharp edge"]["max_level"] == 1 and REAL["ember bolt"]["max_level"] is None


@pytest.mark.parametrize("flip", [False, True])
def test_a_shared_name_reads_as_the_gem_with_a_tier(flip):
    rows = list(REAL_SHAPE.items())
    tab = gemadvice.table(dict(reversed(rows) if flip else rows))
    assert (tab["quick release"]["kind"], tab["quick release"]["tier"]) == ("support", 1)
    assert tab["frost lance"]["tier"] == 5


def test_support_names_match_with_or_without_the_word():
    assert gemadvice.norm("Support: Sharp Edge") == "sharp edge"
    assert gemadvice.norm("Sharp Edge Support") == "sharp edge"
    assert gemadvice.lookup(GEMS, {"name": "Sharp Edge Support"})["name"] == "Sharp Edge"
    assert gemadvice.lookup(GEMS, {"name": "Unknown Gem"}) is None


# -- the advice ------------------------------------------------------------------

def advise(text, build, tab=GEMS):
    return gemadvice.cut_options(text, gemadvice.pob_gems(build), tab)


def names(answer):
    return [g["name"] for g in answer["gems"]]


def test_skill_10_names_gems_it_can_make_and_raise():
    answer = advise(SKILL_10, BUILD)
    # Ember Bolt (tier 1, shown at 7) gains; Frost Lance already 12; Storm
    # Call is tier 13; Ash Ward is a spirit gem; Unknown Gem is not in the
    # snapshot and is never guessed; Quiet Spark has no tier: unchecked
    assert answer["kind"] == "skill" and answer["level"] == 10
    assert names(answer) == ["Ember Bolt"]
    assert answer["gems"][0] == {"name": "Ember Bolt", "level": 10, "have": 7}
    assert answer["unchecked"] == ["Quiet Spark"]


def test_support_3_names_disabled_supports_within_its_tier():
    answer = advise(SUPPORT_3, BUILD)
    # Sharp Edge is socketed and enabled at its one level; Swift Cast is
    # disabled in PoB, so not shown as socketed; Heavy Hand is tier 4
    assert names(answer) == ["Swift Cast"]
    assert answer["gems"][0]["level"] == 1


def test_spirit_14_counts_a_disabled_group_as_not_socketed():
    answer = advise(SPIRIT_14, BUILD)
    assert names(answer) == ["Ash Ward"]
    assert answer["gems"][0] == {"name": "Ash Ward", "level": 14, "have": 0}


def _skills(*groups, level=None):
    return model.Build(raw_xml="", level=level, skills=tuple(
        model.SkillGroup(gems=tuple(gem(n, lv) for n, lv in g)) for g in groups))


def test_real_shape_names_what_a_cut_makes():
    build = _skills([("Ember Bolt", 3), ("Heavy Hand", 1)], [("Frost Lance", 3)],
                    [("Storm Call", 3)], [("Relic Flare", 3), ("Old Bloodline", 1)])
    skill_5 = SKILL_10.replace("10", "5")
    answer = gemadvice.cut_options(skill_5, gemadvice.pob_gems(build), REAL)
    assert names(answer) == ["Ember Bolt", "Frost Lance"]   # Storm Call is tier 13
    # a gem no uncut gem makes is left out, never "check the cut"
    assert answer["unchecked"] == [] and answer["inferred"] == []
    only = _skills([("Relic Flare", 3), ("Old Bloodline", 1)])
    for text in (skill_5, SUPPORT_3):
        got = gemadvice.cut_options(text, gemadvice.pob_gems(only), REAL)
        assert got["none"] == "none" and got["unchecked"] == []


def test_inferred_gems_are_hedged_and_never_in_the_can_make_note():
    build = _skills([("Ember Bolt", 3)], [("Bone Archer", 3)], [("Echo Totem", 3)])
    answer = gemadvice.cut_options(SKILL_10, gemadvice.pob_gems(build), REAL)
    assert names(answer) == ["Ember Bolt"]
    assert answer["unchecked"] == answer["inferred"] == ["Bone Archer", "Echo Totem"]
    assert gemwords.cut_notes(answer) == [
        "A level 10 skill cut can make your build's Ember Bolt.",
        "A level 10 skill cut should make your build's Bone Archer and Echo Totem, so "
        "check in game."]
    # the same gems on a spirit press: the plain "none" would state the reading flatly
    spirit = gemadvice.cut_options(SPIRIT_14, gemadvice.pob_gems(build), REAL)
    assert spirit["none"] == "unsure" and spirit["gems"] == spirit["inferred"] == []
    assert gemwords.cut_notes(spirit) == [
        "A level 14 spirit cut should make none of your build's gems, so check in game."]


SOURCE_XML = """<PathOfBuilding2><Build level="20" className="Sorceress"/>
<Tree activeSpec="1"><Spec nodes=""/></Tree><Skills>
<Skill enabled="true" slot="Weapon 1" source="Item:1:Example Staff">
<Gem nameSpec="Frost Lance" level="4" enabled="true"/>
<Gem nameSpec="Sharp Edge" level="1" enabled="false"/></Skill>
<Skill enabled="true"><Gem nameSpec="Ember Bolt" level="3" enabled="true"/></Skill>
</Skills></PathOfBuilding2>"""


def test_a_granted_skill_is_not_advised_though_a_gem_shares_its_name():
    """PoB marks a group an item, passive or default attack grants with
    `source`; only its first gem is granted, the rest are sockets."""
    build = model.parse(SOURCE_XML)
    assert [g.source for g in build.skills] == ["Item:1:Example Staff", None]
    assert "source" not in build.skills[0].to_dict()
    gems = gemadvice.pob_gems(build)
    assert [g["name"] for g in gems] == ["Sharp Edge", "Ember Bolt"]
    assert names(gemadvice.cut_options(SKILL_10, gems, REAL)) == ["Ember Bolt"]
    assert names(gemadvice.cut_options(SUPPORT_3, gems, REAL)) == ["Sharp Edge"]


def test_a_build_ahead_of_the_player_is_a_plan_not_sockets():
    build = _skills([("Frost Lance", 20), ("Sharp Edge", 1)], level=90)
    # level 21 with a level 90 build: its level 20 gem is not socketed yet
    ahead = gemadvice.pob_gems(build, 21)
    assert [g["level"] for g in ahead] == [None, None]
    assert names(gemadvice.cut_options(SKILL_10, ahead, REAL)) == ["Frost Lance"]
    assert names(gemadvice.cut_options(SUPPORT_3, ahead, REAL)) == ["Sharp Edge"]
    # at the build's own level, or with either level unknown, PoB's levels count
    for player in (90, 95, None):
        same = gemadvice.pob_gems(build, player)
        assert [g["level"] for g in same] == [20, 1]
        assert names(gemadvice.cut_options(SKILL_10, same, REAL)) == []
        assert names(gemadvice.cut_options(SUPPORT_3, same, REAL)) == []
    assert gemadvice.pob_gems(_skills([("Frost Lance", 20)]), 21)[0]["level"] == 20


def test_no_build_or_no_snapshot_shows_nothing():
    assert advise(SKILL_10, None) is None
    assert advise(SKILL_10, BUILD, None) is None
    assert advise(SKILL_10, BUILD, {}) is None
    assert advise(PLAIN_GEM, BUILD) is None


def test_nothing_to_gain_is_an_empty_list():
    built = model.Build(raw_xml="", skills=(
        model.SkillGroup(gems=(gem("Ember Bolt", 20),)),))
    answer = advise(SKILL_10, built)
    assert answer["gems"] == [] and answer["unchecked"] == [] and answer["more"] == 0
    assert answer["none"] == "shown"
    assert advise(SKILL_10, BUILD)["none"] is None


def test_the_answer_keys_are_stable():
    """The Play card reads this shape (decision 0094)."""
    assert set(advise(SKILL_10, BUILD)) == {
        "kind", "level", "none", "gems", "more", "unchecked", "unchecked_more", "inferred"}


def test_kindler_stage_gems_are_read_with_no_level():
    rows = [{"name": "Ember Bolt", "supports": [{"name": "Swift Cast"}]},
            {"name": "Storm Call", "supports": []}]
    gems = gemadvice.stage_gems(rows)
    assert [g["name"] for g in gems] == ["Ember Bolt", "Swift Cast", "Storm Call"]
    assert all(g["level"] is None and g["on"] for g in gems)
    answer = gemadvice.cut_options(SKILL_10, gems, GEMS)
    assert answer["gems"] == [{"name": "Ember Bolt", "level": 10, "have": 0}]
    plan = {"stages": [{"skills": rows[1:]}, {"skills": rows[:1]}]}
    assert [g["name"] for g in gemadvice.plan_stage_gems(plan, 1)] == ["Ember Bolt",
                                                                      "Swift Cast"]
    assert [g["name"] for g in gemadvice.plan_stage_gems(plan, None)] == ["Storm Call"]
    assert gemadvice.plan_stage_gems(None, 0) == []


# -- the words -------------------------------------------------------------------

def test_notes_are_pinned_exactly():
    assert gemwords.CUT_MAKES == "A level {level} {kind} cut can make your build's {names}."
    assert gemwords.CUT_MAKES_MORE == ("A level {level} {kind} cut can make your build's "
                                       "{names} and {n} more.")
    assert gemwords.CUT_MAKES_COUNT == ("A level {level} {kind} cut can make {n} {gems} of "
                                        "your build.")
    assert gemwords.CUT_NONE == "A level {level} {kind} cut makes none of your build's gems."
    assert gemwords.CUT_SHOWN == ("Your build already shows every gem a level {level} {kind} "
                                  "cut can make for it.")
    assert gemwords.CUT_NONE_UNSURE == ("A level {level} {kind} cut should make none of your "
                                        "build's gems, so check in game.")
    assert gemwords.CUT_SHOULD == ("A level {level} {kind} cut should make your build's "
                                   "{names}, so check in game.")
    assert gemwords.CUT_SHOULD_MORE == ("A level {level} {kind} cut should make your build's "
                                        "{names} and {n} more, so check in game.")
    assert gemwords.CUT_SHOULD_COUNT == ("A level {level} {kind} cut should make {n} {gems} "
                                         "of your build, so check in game.")
    assert gemwords.CUT_UNCHECKED == ("The skill gem list gives no tier for {names}, so "
                                      "check the cut in game.")
    assert gemwords.CUT_UNCHECKED_COUNT == ("The skill gem list gives no tier for {n} {gems}, "
                                            "so check the cut in game.")
    assert (gemwords.GEM, gemwords.GEMS) == ("gem", "gems")
    assert gemwords.cut_notes(advise(SKILL_10, BUILD)) == [
        "A level 10 skill cut can make your build's Ember Bolt.",
        "The skill gem list gives no tier for Quiet Spark, so check the cut in game."]
    built = model.Build(raw_xml="", skills=(model.SkillGroup(gems=(gem("Ember Bolt", 20),)),))
    assert gemwords.cut_notes(advise(SKILL_10, built)) == [
        "Your build already shows every gem a level 10 skill cut can make for it."]
    late = model.Build(raw_xml="", skills=(model.SkillGroup(gems=(gem("Storm Call", 1),)),))
    assert gemwords.cut_notes(advise(SKILL_10, late)) == [
        "A level 10 skill cut makes none of your build's gems."]
    three = {"kind": "skill", "level": 4, "more": 0,
             "gems": [{"name": "A"}, {"name": "B"}, {"name": "C\u00e9"}]}
    assert gemwords.cut_notes(three) == ["A level 4 skill cut can make your build's A, B and C."]
    one = {"kind": "skill", "level": 4, "gems": [{"name": " ".join(["Long"] * 30)}],
           "unchecked": [" ".join(["Odd"] * 30)]}
    assert gemwords.cut_notes(one) == [
        "A level 4 skill cut can make 1 gem of your build.",
        "The skill gem list gives no tier for 1 gem, so check the cut in game."]
    assert gemwords.cut_notes(None) == [] and gemwords.cut_notes({"kind": "x"}) == []


def test_notes_fit_20_words_with_many_names():
    value = {"kind": "skill", "level": 20, "more": 3,
             "unchecked": [f"Odd {i}" for i in range(12)],
             "gems": [{"name": f"Long Gem Name {i}", "level": 20, "have": 1}
                      for i in range(10)]}
    made, unsure = gemwords.cut_notes(value)
    assert len(made.split()) <= 20 and made.endswith("more.")
    assert made.startswith("A level 20 skill cut can make your build's Long Gem Name 0")
    assert unsure == "The skill gem list gives no tier for 12 gems, so check the cut in game."
    capped = dict(value, unchecked=["Odd"], unchecked_more=30)
    assert gemwords.cut_notes(capped)[1] == ("The skill gem list gives no tier for 31 gems, "
                                             "so check the cut in game.")
    for line in (made, unsure):
        assert line.isascii() and "!" not in line
        for word in ("owned", "have", "socketed", "you own"):
            assert word not in line


def test_the_copy_sheet_lists_every_template():
    sheet = (ROOT / "docs" / "design" / "copy" / "gemadvice.md").read_text(encoding="ascii")
    for name in dir(gemwords):
        v = getattr(gemwords, name)
        if isinstance(v, str) and name.isupper():
            assert f"`{v}`" in sheet, name


# -- the card part ---------------------------------------------------------------

def ctx_for(text, build, plan_gems=None):
    ctx = {"text": text, "parsed": item.parse(text),
           "result": evaluate.evaluate(text, build, None), "build": build,
           "character": "Tester", "level": 30, "area_id": None, "config": dict}
    if plan_gems is not None:
        ctx["plan_gems"] = plan_gems
    return ctx


def card_for(text, build, plan_gems=None):
    ctx = ctx_for(text, build, plan_gems)
    card = live.compact(ctx["result"])
    card["parts"] = cardparts.compute(ctx)
    return card, eval_card_text(card)


def test_card_names_the_gems(monkeypatch):
    monkeypatch.setattr(uncut, "_table", lambda ctx: GEMS)
    card, out = card_for(SKILL_10, BUILD)
    assert card["parts"]["uncut"]["gems"][0]["name"] == "Ember Bolt"
    assert "A level 10 skill cut can make your build's Ember Bolt." in out["notes"]
    # the verdict word and head stay the item check's own
    plain = live.compact(evaluate.evaluate(SKILL_10, BUILD, None))
    plain["parts"] = {}
    assert out["head"] == eval_card_text(plain)["head"]


def test_card_passes_the_player_level(monkeypatch):
    monkeypatch.setattr(uncut, "_table", lambda ctx: REAL)
    card, out = card_for(SKILL_10, _skills([("Frost Lance", 20)], level=90))  # player 30
    assert card["parts"]["uncut"]["gems"] == [{"name": "Frost Lance", "level": 10, "have": 0}]
    assert "A level 10 skill cut can make your build's Frost Lance." in out["notes"]


def test_card_reads_the_kindler_stage_without_a_build(monkeypatch):
    monkeypatch.setattr(uncut, "_table", lambda ctx: GEMS)
    stage = gemadvice.stage_gems([{"name": "Frost Lance", "supports": []}])
    card, _ = card_for(SKILL_10, None, plan_gems=lambda: stage)
    assert card["parts"]["uncut"]["gems"] == [{"name": "Frost Lance", "level": 10, "have": 0}]
    # a plan in use is also composed into the build at gem level 20
    composed = _skills([("Frost Lance", 20)], level=15)
    card, _ = card_for(SKILL_10, composed, plan_gems=lambda: stage)
    assert card["parts"]["uncut"]["gems"] == [{"name": "Frost Lance", "level": 10, "have": 0}]
    card, _ = card_for(SKILL_10, None, plan_gems=lambda: 1 / 0)
    assert "uncut" not in card["parts"]


def test_card_part_absent_without_build_or_snapshot(monkeypatch):
    monkeypatch.setattr(uncut, "_table", lambda ctx: GEMS)
    card, _ = card_for(SKILL_10, None)
    assert "uncut" not in card["parts"]
    card, _ = card_for(SKILL_10, None, plan_gems=lambda: [])
    assert "uncut" not in card["parts"]
    monkeypatch.setattr(uncut, "_table", lambda ctx: None)
    card, _ = card_for(SKILL_10, BUILD)
    assert "uncut" not in card["parts"]


def test_other_items_never_read_the_snapshot(monkeypatch):
    def boom(ctx):
        raise AssertionError("snapshot read for a non-uncut press")
    monkeypatch.setattr(uncut, "_table", boom)
    card, _ = card_for(PLAIN_GEM, BUILD)
    assert "uncut" not in card["parts"]


def test_snapshot_index_reads_the_cached_file(tmp_path):
    path = tmp_path / "gems.json"
    path.write_text(json.dumps(GEMS_DOC), encoding="ascii")
    assert gemadvice.index(path)["ember bolt"]["tier"] == 1
    assert gemadvice.index(tmp_path / "missing.json") is None


def test_plug_plan_gems_reads_only_a_kindler_model():
    class Holder:
        def __init__(self, model, used=True, owner=gemunlock.ANY):
            self.told = (model, owner, None, used)

        def shown(self):
            return self.told

    class FakeCore:
        pass

    core = FakeCore()
    assert gemplug.plan_gems(core) == []
    core.progression = Holder({"source": "pob", "skills": [{"name": "Ember Bolt"}]})
    assert gemplug.plan_gems(core) == []
    plan = {"source": "kindler", "skills": [{"name": "Ember Bolt", "supports": []}]}
    core.progression = Holder(plan)
    assert [g["name"] for g in gemplug.plan_gems(core)] == ["Ember Bolt"]
    # a plan only generated, or another character's, is not read
    core.progression = Holder(plan, used=False)
    assert gemplug.plan_gems(core) == []
    core.progression = Holder(plan, owner="Someone")
    assert gemplug.plan_gems(core) == []


BUILD_XML = """<?xml version="1.0" encoding="UTF-8"?>
<PathOfBuilding2>
  <Build level="30" className="Sorceress" ascendClassName="None" mainSocketGroup="1">
  </Build>
  <Tree activeSpec="1"></Tree>
  <Items activeItemSet="1"><ItemSet id="1"/></Items>
  <Skills activeSkillSet="1">
    <SkillSet id="1">
      <Skill enabled="true"><Gem nameSpec="Ember Bolt" level="6" enabled="true"/></Skill>
    </SkillSet>
  </Skills>
  <Config></Config>
</PathOfBuilding2>
"""


def test_press_through_the_core(tmp_path, monkeypatch):
    monkeypatch.setattr(uncut, "_table", lambda ctx: GEMS)
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    core = Core(runtime=tmp_path / "rt", log_path=str(log), poll_s=0.05)
    try:
        assert callable(core.last_eval.ctx_extra.get("plan_gems"))
        assert callable(core.last_eval.ctx_extra.get("gem_table"))
        core.last_eval.run(SKILL_10)
        assert "uncut" not in core.state.snapshot()["eval"]["parts"]  # no build, no plan
        core.builds.load_code(codec.encode(BUILD_XML))
        core.last_eval.run(SKILL_10)
        ev = core.state.snapshot()["eval"]
        assert ev["parts"]["uncut"]["gems"] == [{"name": "Ember Bolt", "level": 10, "have": 6}]
        assert "A level 10 skill cut can make your build's Ember Bolt." in ev["text"]["notes"]
    finally:
        core.close()


def test_the_core_reads_its_own_cached_snapshot(tmp_path):
    rt = tmp_path / "rt"
    (rt / "gamedata").mkdir(parents=True)
    (rt / "gamedata" / "gems.json").write_text(json.dumps(GEMS_DOC), encoding="ascii")
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    core = Core(runtime=rt, log_path=str(log), poll_s=0.05)
    try:
        core.builds.load_code(codec.encode(BUILD_XML))
        core.last_eval.run(SKILL_10)
        ev = core.state.snapshot()["eval"]
        assert ev["parts"]["uncut"]["gems"] == [{"name": "Ember Bolt", "level": 10, "have": 6}]
    finally:
        core.close()
