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
    (live finding: Mace Strike by name read 0, by skill id 5.96)."""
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
            assert sorted(r["skill"] for r in rows) == sorted(
                sk["gem"]["name"] for sk in skills), (t["id"], level, rows)
            for r in rows:
                assert math.isfinite(r["dps"]) and r["dps"] > 0, (t["id"], level, r)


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
                    new_dps, old_dps = (kindler.score_xml(calc, kindler.compose_xml(
                        x, si, vi, ids))["dps"] for x in (t, old))
                    assert new_dps >= old_dps, (t["id"], st["id"], sk["gem"]["name"], g)
            known.update({s["name"]: s for sk in st["skills"] for s in sk["supports"]})


# (template, stage, skill, support): a support PoB scores lower with than
# without that stays by decision; each names its ROADMAP row. Meat Shield I
# makes minions deal and take 35 percent less damage; the score has no
# minion life in it (row KINDLER-MEAT-SHIELD).
SUPPORT_PARTS = 3
SUPPORT_EXCEPTIONS = {
    ("witch_skeletons", stage, "Skeletal Arsonist", "Meat Shield I")
    for stage in ("act1", "act2", "act3", "act4", "interludes", "maps", "endgame")}


@LIVE_CALC
@pytest.mark.slow  # one PoB build per authored support (TEST-SLOW-BUDGET)
@pytest.mark.parametrize("part", range(SUPPORT_PARTS))
@pytest.mark.parametrize("tid", TEMPLATE_IDS)
def test_live_every_support_scores_at_least_as_high_as_without_it(warm_bridge, tid, part):
    """KINDLER-MULTISHOT-SCORE: no authored support lowers its skill's score.
    Each part takes every SUPPORT_PARTS-th stage."""
    inputs = kindler.Sources().inputs()
    if inputs["tree"] is None or not inputs["view"]["templates"]:
        pytest.skip("cached tree export or template table absent")
    calc = calcwire.make_calc(lambda: warm_bridge)
    t = next(x for x in inputs["view"]["templates"] if x["id"] == tid)
    ids, lower = kindler.tree_ids(inputs["tree"], t), {}
    mine = [(si, st) for si, st in enumerate(t["stages"]) if si % SUPPORT_PARTS == part]
    for si, st in mine:
        for vi, sk in enumerate(st["skills"]):
            if not sk["supports"]:
                continue
            have = kindler.score_xml(calc, kindler.compose_xml(t, si, vi, ids))["dps"]
            for n, sup in enumerate(sk["supports"]):
                bare = copy.deepcopy(t)
                del bare["stages"][si]["skills"][vi]["supports"][n]
                without = kindler.score_xml(
                    calc, kindler.compose_xml(bare, si, vi, ids))["dps"]
                if have < without:
                    lower[(tid, st["id"], sk["gem"]["name"], sup["name"])] = (have, without)
    allowed = {k for k in SUPPORT_EXCEPTIONS
               if k[0] == tid and k[1] in {st["id"] for _si, st in mine}}
    assert set(lower) == allowed, "\n".join(f"{k}: {v}" for k, v in sorted(lower.items()))
