"""KINDLER-ENGINE live checks (decision 0081 point 13, decision 0028):
the reference build scored through Kindler's XML path matches the
bridge's direct numbers within 0.1 percent, and real templates composed
as PoB XML score through the bridge with byte-identical repeats, and the
attack templates score above 0 DPS with their authored weapon base.

Opt-in like the other live calc tests: each carries the calc mark
(tc_live_util.LIVE_CALC) and skips while the optional calc component, the
PoB GUI reference or the cached tree export is absent."""

import copy
import json
import math
import os

import pytest

import tc_live_util
from tc_live_util import LIVE_CALC
from server.al import paths
from server.al.theorycraft import (archetypes, calcwire, datacredit, genstore, kindler,
                                   pobtext)

TEMPLATE_IDS = [t["id"] for t in archetypes.load(archetypes.PATH)["templates"]]


@LIVE_CALC
@pytest.mark.slow  # two full PoB reference-build loads, ~3 s after other live calc files (TEST-SLOW-BUDGET)
def test_live_reference_build_through_kindler_matches_the_bridge(warm_bridge):
    ref = tc_live_util.reference()
    if ref is None:
        pytest.skip("PoB GUI reference absent (sidecar Cache\\tc_bridge)")
    want_ref, xml = ref
    warm_bridge.load_build(xml)
    direct = calcwire.map_outputs(warm_bridge.outputs(list(calcwire.OUTPUT_KEYS)))
    calc = calcwire.make_calc(lambda: warm_bridge)
    got = kindler.score_xml(calc, xml)
    for key in ("dps", "ehp"):
        assert got[key] == pytest.approx(direct[key], rel=1e-3), key
    if want_ref["pob"] == tc_live_util.tested_tag():
        outs = want_ref["outputs"]
        assert got["dps"] == pytest.approx(outs["FullDPS"], rel=1e-3)
        assert got["ehp"] == pytest.approx(outs["TotalEHP"], rel=1e-3)


@LIVE_CALC
@pytest.mark.slow  # six PoB builds through the live calc (TEST-SLOW-BUDGET)
def test_live_real_templates_score_and_repeat_byte_identical(warm_bridge):
    inputs = kindler.Sources().inputs()
    if inputs["tree"] is None or not inputs["view"]["templates"]:
        pytest.skip("cached tree export or template table absent")
    calc = calcwire.make_calc(lambda: warm_bridge)
    tab = {"class": "", "toggles": dict(genstore.default_toggles(), melee="yes")}
    one = kindler.generate(inputs, tab, 30, calc, limit=2)
    assert one["scored"] and not one["partial"], one
    for row in one["candidates"]:
        assert math.isfinite(row["dps"]) and row["dps"] >= 0
        assert math.isfinite(row["ehp"]) and row["ehp"] > 0
    two = kindler.generate(inputs, tab, 30, calc, limit=2)
    assert kindler.dumps(one) == kindler.dumps(two)
    # KINDLER-WEAPON-BASE: with the authored weapon base composed, every
    # attack template (melee, bow) scores above 0 DPS: its best variant
    # (live finding: the mace template's Boneshatter read 0 with no
    # weapon). KINDLER-GEM-VARIANT: every named skill of the early stages
    # scores too.
    if not inputs["view"]["bases"]:
        return
    attack = {t["id"] for t in inputs["view"]["templates"]
              if set(t["toggles"]) & {"melee", "bow"}}
    assert attack
    seen = set()
    runs = [(one, None)]
    for toggle, level in (("melee", 50), ("bow", 30)):
        tab = {"class": "", "toggles": dict(genstore.default_toggles(), **{toggle: "yes"})}
        runs.append((kindler.generate(inputs, tab, level, calc, limit=1), level))
    for doc, level in runs:
        assert doc["scored"] and not doc["partial"], doc
        rows = [r for r in doc["candidates"] if r["template"] in attack]
        assert rows, doc
        for tid in {r["template"] for r in rows}:
            assert max(r["dps"] for r in rows if r["template"] == tid) > 0, (tid, rows)
            seen.add(tid)
        if level == 50:
            assert [r["skill"] for r in rows] == ["Boneshatter"] and rows[0]["dps"] > 0
    assert seen == attack


@LIVE_CALC
@pytest.mark.slow  # up to eight PoB builds through the live calc (TEST-SLOW-BUDGET)
def test_live_every_early_attack_skill_scores_above_zero(warm_bridge):
    """KINDLER-GEM-VARIANT: each attack template's named skill of the first
    zone and the first act stage scores above 0 DPS with its weapon base
    (live finding: Mace Strike by name read 0, by skill id 5.96).
    KINDLER-RAIN-OVERLAP: a skill on OVERLAP_SKILLS is never a candidate,
    but it still composes and scores above 0 as the main skill."""
    inputs = kindler.Sources().inputs()
    view = inputs["view"]
    if inputs["tree"] is None or not view["templates"] or not view["bases"]:
        pytest.skip("cached tree export, template table or base_items absent")
    calc = calcwire.make_calc(lambda: warm_bridge)
    attack = [t for t in view["templates"] if set(t["toggles"]) & {"melee", "bow"}]
    assert attack
    for t in attack:
        toggle = sorted(set(t["toggles"]) & {"melee", "bow"})[0]
        tab = {"class": t["class"],
               "toggles": dict(genstore.default_toggles(), **{toggle: "yes"})}
        for level in (5, 20):
            si = kindler.stage_index(t, {"level": level})
            skills = t["stages"][si]["skills"]
            doc = kindler.generate(inputs, tab, level, calc, limit=len(skills))
            assert doc["scored"] and not doc["partial"], doc
            rows = [r for r in doc["candidates"] if r["template"] == t["id"]]
            names = [sk["gem"]["name"] for sk in skills]
            assert sorted(r["skill"] for r in rows) == sorted(
                n for n in names if n not in kindler.OVERLAP_SKILLS), (t["id"], level, rows)
            for r in rows:
                assert math.isfinite(r["dps"]) and r["dps"] > 0, (t["id"], level, r)
            for vi, name in enumerate(names):
                if name in kindler.OVERLAP_SKILLS:
                    xml = kindler.compose_xml(t, si, vi, kindler.tree_ids(inputs["tree"], t))
                    assert kindler.score_xml(calc, xml)["dps"] > 0, (t["id"], level, name)


@LIVE_CALC
@pytest.mark.slow  # one PoB build through the live calc (TEST-SLOW-BUDGET)
def test_live_a_gem_with_weapon_variants_scores_by_its_skill_id(warm_bridge):
    """KINDLER-GEM-VARIANT: Mace Strike is the weapon's own attack, so no
    template names it since KINDLER-TRUTH; the composer still names the one
    PoB skill id the weapon picks for such a gem."""
    sources = kindler.Sources()
    view = sources.inputs()["view"]
    tree = sources.inputs()["tree"]
    mace = [t for t in view["templates"] if (t["weapon"] or {}).get("checked")
            and "melee" in t["toggles"]]
    if tree is None or not mace:
        pytest.skip("cached tree export, template table or base_items absent")
    pins = json.loads(paths.tc_pins_file().read_text(encoding="ascii"))
    variants = pobtext.load_gem_variants(pobtext.checkout_root(pins), pins)
    table = copy.deepcopy(archetypes.load(archetypes.PATH))
    raw = next(t for t in table["templates"] if t["id"] == mace[0]["id"])
    raw["stages"][0].update(skills=[{"name": "Mace Strike", "sockets": 0, "supports": []}],
                            gem_levels={"Mace Strike": 2})
    bases = archetypes.load_bases(datacredit.cache_dir() / "base_items.json")
    t = next(x for x in archetypes.resolve(table, bases=bases, variants=variants)["templates"]
             if x["id"] == raw["id"])
    assert t["stages"][0]["skills"][0]["gem"].get("skill_id"), "check the Gems.lua pin"
    calc = calcwire.make_calc(lambda: warm_bridge)
    got = kindler.score_xml(calc, kindler.compose_xml(t, 0, 0, kindler.tree_ids(tree, t)))
    assert got["dps"] > 0


@LIVE_CALC
@pytest.mark.slow  # one PoB build per template stage (TEST-SLOW-BUDGET)
@pytest.mark.parametrize("tid", TEMPLATE_IDS)
def test_live_every_stage_uses_its_act_settings_and_fitting_supports(warm_bridge, tid):
    """KINDLER-TRUTH: PoB loads the authored tree, the act's resistance
    penalty, the quest rewards of the areas done, and takes every authored
    support on its skill."""
    inputs = kindler.Sources().inputs()
    if inputs["tree"] is None or not inputs["view"]["templates"]:
        pytest.skip("cached tree export or template table absent")
    calc = calcwire.make_calc(lambda: warm_bridge)
    for t in (x for x in inputs["view"]["templates"] if x["id"] == tid):
        ids = kindler.tree_ids(inputs["tree"], t)
        for si, st in enumerate(t["stages"]):
            where = (t["id"], st["id"])
            xml = kindler.compose_xml(t, si, 0, ids)
            fit = calcwire.build_fit(calc, kindler._Xml(xml))
            for sk in st["skills"]:  # not the skills an ascendancy node grants
                rows = fit.get(sk["gem"]["name"], {})
                assert set(rows) >= {s["name"] for s in sk["supports"]}, (where, rows)
                assert all(rows.values()), (where, sk["gem"]["name"], rows)
            if st["id"] == "first_zone":
                raw = calc.raw(kindler._Xml(xml), ["FireResist", "Spirit"])
                spirit = 100 if "minion" in t["toggles"] else 0  # the sceptre's own
                assert raw["FireResist"] == 0 and 0 <= raw["Spirit"] - spirit <= 1, (where, raw)
            left = calc.raw(kindler._Xml(xml), ["SpiritUnreserved"])["SpiritUnreserved"]
            assert left >= 0, (where, left)
            _dps(calc, xml)  # loaded already: the support check reads it again


@LIVE_CALC
@pytest.mark.slow  # two PoB builds per support swap (TEST-SLOW-BUDGET)
def test_live_a_support_swap_does_not_lower_the_skill_it_serves(warm_bridge):
    """KINDLER-TRUTH: where a plan swaps one support for another, the skill
    scores at least what it would with the old one kept."""
    inputs = kindler.Sources().inputs()
    if inputs["tree"] is None or not inputs["view"]["templates"]:
        pytest.skip("cached tree export or template table absent")
    calc = calcwire.make_calc(lambda: warm_bridge)
    for t in inputs["view"]["templates"]:
        ids, known = kindler.tree_ids(inputs["tree"], t), {}
        for si, st in enumerate(t["stages"]):
            for g in (g for g in st["gems"] if g["action"] == "swap" and g["for"] in known):
                for vi, sk in enumerate(st["skills"]):
                    at = [s["name"] for s in sk["supports"]]
                    if g["name"] not in at:
                        continue
                    old = copy.deepcopy(t)
                    old["stages"][si]["skills"][vi]["supports"][at.index(g["name"])] = \
                        known[g["for"]]
                    new_dps, old_dps = (_dps(calc, kindler.compose_xml(x, si, vi, ids))
                                        for x in (t, old))
                    assert new_dps >= old_dps, (t["id"], st["id"], sk["gem"]["name"], g)
            known.update({s["name"]: s for sk in st["skills"] for s in sk["supports"]})


# (template, stage, skill, support): a support PoB scores lower with than
# without that stays by decision; each names its ROADMAP row. Meat Shield I
# makes minions deal and take 35 percent less damage; the score has no
# minion life in it (row KINDLER-MEAT-SHIELD).
SUPPORT_EXCEPTIONS = {
    ("witch_skeletons", stage, "Skeletal Arsonist", "Meat Shield I")
    for stage in ("act1", "act2", "act3", "act4", "interludes", "maps", "endgame")}
# {template: {(skill, support): stage}}: the stage where the full sweep of
# 2026-12-24 found the support's smallest gain; on a tie, a stage another
# support of the skill uses too (fewer builds to load), then the last one.
# The default run scores each support there; AL_KINDLER_LIVE=1 also runs
# every stage (decision 0081 says when).
SUPPORT_STAGE = {
    "warrior_mace_slam": {
        ("Boneshatter", "Brutality I"): "act3",
        ("Boneshatter", "Stun I"): "endgame",
        ("Boneshatter", "Close Combat I"): "endgame",
        ("Boneshatter", "Execute I"): "endgame",
        ("Rolling Slam", "Concentrated Area"): "act1",
        ("Earthquake", "Concentrated Area"): "endgame",
        ("Earthquake", "Aftershock I"): "endgame",
        ("Earthquake", "Enduring Impact I"): "endgame",
        ("Earthquake", "Fist of War I"): "endgame",
    },
    "sorceress_spark": {
        ("Spark", "Pierce I"): "endgame",
        ("Spark", "Elemental Penetration"): "endgame",
        ("Spark", "Lightning Attunement"): "maps",
        ("Arc", "Chain I"): "endgame",
        ("Arc", "Rapid Casting I"): "endgame",
        ("Arc", "Arcane Surge"): "endgame",
        ("Arc", "Overamplification"): "endgame",
        ("Orb of Storms", "Controlled Destruction"): "interludes",
    },
    "witch_skeletons": {
        ("Unearth", "Concentrated Area"): "act1",
        ("Skeletal Arsonist", "Meat Shield I"): "act2",
        ("Skeletal Arsonist", "Elemental Army"): "endgame",
        ("Skeletal Arsonist", "Infernal Legion I"): "endgame",
        ("Skeletal Sniper", "Rapid Attacks I"): "act4",
        ("Skeletal Sniper", "Heavy Projectiles I"): "act2",
        ("Skeletal Sniper", "Feeding Frenzy I"): "act4",
        ("Skeletal Sniper", "Hulking Minions"): "act3",
        ("Skeletal Sniper", "Minion Mastery"): "interludes",
        ("Skeletal Sniper", "Crazed Minions"): "endgame",
        ("Skeletal Frost Mage", "Muster"): "act3",
        ("Skeletal Frost Mage", "Bidding I"): "endgame",
    },
    "ranger_lightning_arrow": {
        ("Lightning Arrow", "Pierce I"): "endgame",
        ("Lightning Arrow", "Elemental Penetration"): "endgame",
        ("Lightning Arrow", "Lightning Attunement"): "maps",
        ("Lightning Rod", "Concentrated Area"): "act1",
        ("Rain of Arrows", "Concentrated Area"): "act2",
        ("Rain of Arrows", "Rapid Attacks I"): "act2",
        ("Tornado Shot", "Concentrated Area"): "maps",
        ("Tornado Shot", "Rapid Attacks I"): "maps",
        ("Tornado Shot", "Projectile Acceleration"): "maps",
        ("Tornado Shot", "Elemental Focus"): "maps",
    },
}
SUPPORT_CASES = sorted({(tid, skill) for tid, rows in SUPPORT_STAGE.items()
                        for skill, _support in rows})
KINDLER_SWEEP = pytest.mark.skipif(
    os.environ.get("AL_KINDLER_LIVE") != "1",
    reason="the sweep of every support at every stage is opt-in (AL_KINDLER_LIVE=1)")
SWEEP_PARTS = 3
SWEEP_HINT = ("run AL_KINDLER_LIVE=1 on tests/test_kindler_live.py with -s and take "
              "SUPPORT_STAGE from the printed gains (decision 0081)")


_SCORES = {}  # composed XML -> dps, so no test here loads one build twice


def _dps(calc, xml):
    if xml not in _SCORES:
        _SCORES[xml] = kindler.score_xml(calc, xml)["dps"]
    return _SCORES[xml]


def _uses(t, name):
    """{(skill, support): [stage id]} of one template, in stage order;
    `name` reads a skill's and a support's name."""
    out = {}
    for st in t["stages"]:
        for sk in st["skills"]:
            for sup in sk["supports"]:
                out.setdefault((name(sk), name(sup)), []).append(st["id"])
    return out


def _assert_no_support_lowers_its_skill(bridge, tid, wanted):
    """`wanted(stage index, stage id, skill, support)` picks what is scored."""
    inputs = kindler.Sources().inputs()
    if inputs["tree"] is None or not inputs["view"]["templates"]:
        pytest.skip("cached tree export or template table absent")
    calc = calcwire.make_calc(lambda: bridge)
    t = next(x for x in inputs["view"]["templates"] if x["id"] == tid)
    ids, lower, seen = kindler.tree_ids(inputs["tree"], t), {}, set()
    for si, st in enumerate(t["stages"]):
        for vi, sk in enumerate(st["skills"]):
            skill = sk["gem"]["name"]
            picked = [n for n, sup in enumerate(sk["supports"])
                      if wanted(si, st["id"], skill, sup["name"])]
            if not picked:
                continue
            have = _dps(calc, kindler.compose_xml(t, si, vi, ids))
            for n in picked:
                key = (tid, st["id"], skill, sk["supports"][n]["name"])
                bare = copy.deepcopy(t)
                del bare["stages"][si]["skills"][vi]["supports"][n]
                without = _dps(calc, kindler.compose_xml(bare, si, vi, ids))
                seen.add(key)
                print(*key, have, without)  # the gains, with pytest -s
                if have < without:
                    lower[key] = (have, without)
    assert seen
    assert set(lower) == SUPPORT_EXCEPTIONS & seen, "\n".join(
        f"{k}: {v}" for k, v in sorted(lower.items()))


def test_every_authored_support_has_its_stage_in_the_live_check():
    """No Path of Building needed: the short live check leaves no support
    out, and each exception names a support a plan still uses."""
    uses = {t["id"]: _uses(t, lambda x: x["name"] if isinstance(x, dict) else x)
            for t in archetypes.load(archetypes.PATH)["templates"]}
    assert {t: set(rows) for t, rows in SUPPORT_STAGE.items()} == {
        t: set(rows) for t, rows in uses.items()}, SWEEP_HINT
    for tid, rows in SUPPORT_STAGE.items():
        for key, stage in rows.items():
            assert stage in uses[tid][key], (tid, key, SWEEP_HINT)
    for tid, stage, skill, support in SUPPORT_EXCEPTIONS:
        assert stage in uses[tid][(skill, support)]


def test_a_missing_support_row_says_how_to_find_its_stage(monkeypatch):
    monkeypatch.delitem(SUPPORT_STAGE["sorceress_spark"], ("Arc", "Chain I"))
    with pytest.raises(AssertionError) as err:
        test_every_authored_support_has_its_stage_in_the_live_check()
    assert ("run AL_KINDLER_LIVE=1 on tests/test_kindler_live.py with -s and take "
            "SUPPORT_STAGE from the printed gains (decision 0081)") in str(err.value)


@LIVE_CALC
@pytest.mark.slow  # two PoB builds or fewer per authored support (TEST-SLOW-BUDGET)
@pytest.mark.parametrize("tid, name", SUPPORT_CASES)
def test_live_every_support_scores_at_least_as_high_as_without_it(warm_bridge, tid, name):
    """KINDLER-MULTISHOT-SCORE: no authored support lowers its skill's score,
    checked at the stage where it gains least."""
    rows = SUPPORT_STAGE[tid]
    _assert_no_support_lowers_its_skill(
        warm_bridge, tid, lambda si, stage, skill, sup: (
            skill == name and rows[(skill, sup)] == stage))


@KINDLER_SWEEP
@LIVE_CALC
@pytest.mark.slow  # one PoB build per support and stage (TEST-SLOW-BUDGET)
@pytest.mark.parametrize("part", range(SWEEP_PARTS))
@pytest.mark.parametrize("tid", TEMPLATE_IDS)
def test_live_sweep_every_support_at_every_stage(warm_bridge, tid, part):
    """Each part takes every SWEEP_PARTS-th stage."""
    _assert_no_support_lowers_its_skill(
        warm_bridge, tid, lambda si, stage, skill, sup: si % SWEEP_PARTS == part)
