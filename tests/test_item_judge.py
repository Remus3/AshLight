"""JUDGE (wave 83 rulings 2, 3, 4, 12, 13; decision 0024 amendment
2026-12-24): no verdict that is wrong, or that a line or base number the
check does not score could reverse.

Constructed items only (tests/judge_fixtures.py); no clipboard, no network,
no game process, every file under tmp_path.
"""

import dataclasses
import itertools
import json

import pytest

import tc_defence_evidence as defence_evidence
from judge_fixtures import (CHARACTER, CountingCalc, as_worn, build, check, gloves, item,
                            planned, ring, wand, weapon, worn)
from server.al import playcards
from server.al.state import eval_card_text
from server.al.text.itemcheck import VERDICT_WORD
from server.al.theorycraft import evaluate as ev
from server.al.theorycraft import item as item_parser
from server.al.text.buildlive import upgrade_notice_text
from server.al.theorycraft import buildlive, live, model, printed, worngap
from server.al.theorycraft import weights as wm
from server.al.theorycraft import worngear as wg

SPEAR_94 = weapon("Spears", "Example Spear", 50, 62, 1.68, "+10 to Dexterity")
SPEAR_42 = weapon("Spears", "Other Spear", 20, 30, 1.68, "+10 to Dexterity")
REQ_22 = "Requires: Level 22"


def vs(tmp_path, new, old, slot, **kw):
    """`new` checked against `old` worn in `slot`, calc off, no build."""
    return check(new, base=worn(tmp_path, **{slot.replace(" ", "_"): old}), **kw)


def said(r):
    return r["verdict"], r["reason"]


# -- the printed numbers ------------------------------------------------------

def test_printed_dps_is_midpoints_times_attacks():
    p = item_parser.parse(SPEAR_94)
    assert printed.dps(p) == pytest.approx(56 * 1.68)
    multi = item_parser.parse(item(
        "Bows", "Example Bow", "Physical Damage: 40-66 (augmented)\n"
        "Elemental Damage: 2-10 (fire), 1-30 (lightning)\n"
        "Attacks per Second: 1.10 (augmented)", "Item Level: 20"))
    assert printed.dps(multi) == pytest.approx((53 + 6 + 15.5) * 1.1)
    broken = item_parser.parse(item(
        "Bows", "Example Bow", "Physical Damage: 40-66\nFire Damage: some\n"
        "Attacks per Second: 1.10", "Item Level: 20"))
    assert printed.dps(broken) is None
    assert printed.dps(item_parser.parse(ring(10))) is None


def test_a_defence_the_item_does_not_print_is_zero():
    p = item_parser.parse(gloves(1, printed="Energy Shield: 85"))
    assert printed.defences(p) == {"armour": 0, "evasion": 0, "es": 85}
    assert printed.defences(item_parser.parse(gloves(1, printed=""))) is None


# -- ruling 3: weapons ----------------------------------------------------------

def test_dps_94_against_42_is_an_upgrade_and_never_a_downgrade(tmp_path):
    r = vs(tmp_path, SPEAR_94, SPEAR_42, "Weapon 1")
    assert said(r) == ("upgrade", None)
    assert r["reason_data"] == {"dps_new": 94.1, "dps_old": 42}
    back = vs(tmp_path, SPEAR_42, SPEAR_94, "Weapon 1")
    assert said(back) == ("downgrade", None)


def test_the_better_base_with_worse_mods_is_mixed(tmp_path):
    worse = weapon("Spears", "Example Spear", 50, 62, 1.68)
    good = weapon("Spears", "Other Spear", 20, 30, 1.68, "+80 to maximum Life")
    r = vs(tmp_path, worse, good, "Weapon 1")
    assert said(r) == ("unsure", "dps_mixed")
    assert r["reason_data"] == {"dps_new": 94.1, "dps_old": 42}


def test_local_lines_are_no_points_on_a_weapon(tmp_path):
    """The printed DPS already holds them: 120 percent physical damage on a
    weak base is still the weaker weapon."""
    rolled = weapon("Bows", "Crude Bow", 12, 18, 1.2, "120% increased Physical Damage",
                    "Adds 5 to 8 Physical Damage", "20% increased Attack Speed")
    plain = weapon("Bows", "Obliterator Bow", 49, 91, 1.2)
    r = vs(tmp_path, rolled, plain, "Weapon 1")
    assert said(r) == ("downgrade", None) and r["score_delta"] == 0
    assert not any(s["weighted"] for s in r["comparisons"][0]["stats"])


def test_same_mods_on_a_better_base_is_an_upgrade(tmp_path):
    mods = ("+187 to Accuracy Rating", "+3.59% to Critical Hit Chance")
    crude = weapon("Bows", "Crude Bow", 6, 9, 1.2, *mods)
    great = weapon("Bows", "Obliterator Bow", 49, 91, 1.2, *mods)
    assert said(vs(tmp_path, great, crude, "Weapon 1")) == ("upgrade", None)
    assert said(vs(tmp_path, crude, great, "Weapon 1")) == ("downgrade", None)


def test_crit_the_dps_does_not_hold_blocks(tmp_path):
    old = weapon("Bows", "Crude Bow", 20, 30, 1.2, "+4% to Critical Hit Chance")
    new = weapon("Bows", "Crude Bow", 30, 40, 1.2)
    r = vs(tmp_path, new, old, "Weapon 1")
    assert said(r) == ("unsure", "unread_old")
    assert r["reason_data"]["stat"] == "+#% to Critical Hit Chance"


def test_dps_inside_the_band_does_not_settle_it(tmp_path):
    a = weapon("Bows", "Crude Bow", 20, 30, 1.2)
    b = weapon("Bows", "Other Bow", 22, 32, 1.2)
    assert said(vs(tmp_path, b, a, "Weapon 1")) == ("unsure", "dps_mixed")


def test_weapons_of_two_classes_show_both_dps(tmp_path):
    axe = weapon("One Hand Axes", "Example Axe", 50, 62, 1.5)
    r = vs(tmp_path, axe, SPEAR_42, "Weapon 1")
    assert said(r) == ("unsure", "dps_mixed") and r["reason_data"]["dps_new"] == 84


def test_a_wand_pair_ignores_dps(tmp_path):
    old = wand("+40 to maximum Mana", "10% increased Spell Damage")
    new = item("Wands", "Volatile Wand", "Physical Damage: 1-2\nAttacks per Second: 1.4",
               "Item Level: 20", "+40 to maximum Mana\n30% increased Spell Damage")
    assert said(vs(tmp_path, new, old, "Weapon 1")) == ("upgrade", None)


def test_two_hands_against_one_is_unsure_both_ways(tmp_path):
    staff = item("Staves", "Voltaic Staff", "Item Level: 20", "60% increased Spell Damage")
    one = wand("30% increased Spell Damage")
    assert said(vs(tmp_path, staff, one, "Weapon 1")) == ("unsure", "two_handed")
    assert said(vs(tmp_path, one, staff, "Weapon 1")) == ("unsure", "two_handed")


def test_a_stale_shield_beside_a_worn_staff_changes_nothing(tmp_path):
    """An older worn file can hold a staff and a shield at once."""
    staff = item("Staves", "Voltaic Staff", "Item Level: 20", "60% increased Spell Damage")
    weak = item("Staves", "Voltaic Staff", "Item Level: 20", "20% increased Spell Damage")
    shield = item("Shields", "Example Shield", "Armour: 40", "Item Level: 20",
                  "+20 to maximum Life")
    base = worn(tmp_path, Weapon_2=shield)
    base.store._by[CHARACTER]["slots"]["Weapon 1"] = dict(wg.entry_of(weak), n=9)
    assert base.worn("Weapon 1") is not None and base.worn("Weapon 2") is not None
    r = check(staff, base=base)
    assert r["slot"] == "Weapon 1" and said(r) == ("upgrade", None)


def test_a_weapon_against_a_plan_with_no_damage_line_is_unsure():
    b = build(Weapon_1=planned("Example Spear", "+10 to Dexterity"))
    assert said(check(SPEAR_94, b)) == ("unsure", "base_missing")


# -- ruling 3: armour and Spirit -------------------------------------------------

@pytest.mark.parametrize("life,way", [(80, "unsure"), (5, "downgrade")])
def test_a_lost_energy_shield_blocks_an_upgrade_only(tmp_path, life, way):
    r = vs(tmp_path, gloves(life, printed="Energy Shield: 40"),
           gloves(40, printed="Energy Shield: 85"), "Gloves")
    assert r["verdict"] == way
    if way == "unsure":
        assert r["reason"] == "defence_conflict"
        assert r["reason_data"] == {"defence": "es", "def_new": 40, "def_old": 85}


def test_a_gained_defence_blocks_a_downgrade(tmp_path):
    r = vs(tmp_path, gloves(5, printed="Armour: 90"), gloves(40), "Gloves")
    assert said(r) == ("unsure", "defence_conflict")
    assert said(vs(tmp_path, gloves(80, printed="Armour: 90"), gloves(40), "Gloves")) == (
        "upgrade", None)


def test_sceptre_spirit_gates_and_is_never_points(tmp_path):
    def sceptre(spirit, mana):
        return item("Sceptres", "Example Sceptre", "Spirit: %d" % spirit, "Item Level: 20",
                    "+%d to maximum Mana" % mana)
    assert said(vs(tmp_path, sceptre(100, 90), sceptre(138, 10), "Weapon 1")) == (
        "unsure", "defence_conflict")
    assert said(vs(tmp_path, sceptre(130, 90), sceptre(138, 10), "Weapon 1")) == ("upgrade", None)
    assert said(vs(tmp_path, sceptre(100, 90), wand("+10 to maximum Mana"), "Weapon 1")) == (
        "unsure", "base_missing")


def test_quality_is_named_when_a_printed_number_counted(tmp_path):
    r = vs(tmp_path, gloves(80, printed="Quality: +20%\nEnergy Shield: 40"),
           gloves(40, printed="Energy Shield: 85"), "Gloves")
    assert (r["reason_data"].get("quality_new"), r["reason_data"].get("quality_old")) == (20, 0)


# -- one item better in everything, and a defence tie (adjudicator ruling 2026-12-24) --

BOW = ("Bows", "Crude Bow")
REGEN = "%s Life Regeneration per second"


def both_ways(tmp_path, better, other, slot):
    return (said(vs(tmp_path, better, other, slot)), said(vs(tmp_path, other, better, slot)))


UP_DOWN = (("upgrade", None), ("downgrade", None))


def test_a_better_copy_of_a_weapon_needs_no_20_percent(tmp_path):
    old = weapon(*BOW, 20, 30, 1.2, "+4% to Critical Hit Chance")
    new = weapon(*BOW, 22, 32, 1.2, "+5% to Critical Hit Chance")
    assert both_ways(tmp_path, new, old, "Weapon 1") == UP_DOWN


def test_a_better_copy_with_an_unscored_line_is_settled(tmp_path):
    new, old = gloves(41, REGEN % 6.1), gloves(40, REGEN % 4.2)
    assert both_ways(tmp_path, new, old, "Gloves") == UP_DOWN
    # and with a line the other one lacks
    assert both_ways(tmp_path, new, gloves(40), "Gloves") == UP_DOWN


def test_a_copy_that_is_better_by_nothing_much_is_a_sidegrade(tmp_path):
    new, old = gloves(40, printed="Armour: 1001"), gloves(40, printed="Armour: 1000")
    assert both_ways(tmp_path, new, old, "Gloves") == (("sidegrade", None),) * 2


@pytest.mark.parametrize("new,old", [
    # one thing worse, of each kind a line or number can be
    (gloves(40, REGEN % 6.1), gloves(40, REGEN % 4.2, "+3 to maximum Runic Ward")),
    (gloves(40, REGEN % 6.1, printed="Armour: 45"), gloves(40, REGEN % 4.2)),
    (gloves(40, REGEN % 6.1, "10% reduced Movement Speed"), gloves(40, REGEN % 4.2)),
    (gloves(40, REGEN % 6.1, "5% increased Effect of Curses on you"), gloves(40, REGEN % 4.2)),
    (gloves(40, REGEN % 6.1), gloves(40, REGEN % 4.2, "Example line with no number")),
    (gloves(40, REGEN % 6.1, "Regenerate 2 Life every 9 seconds"),
     gloves(40, REGEN % 4.2, "Regenerate 2 Life every 12 seconds")),
    (gloves(40, REGEN % 6.1, base="Other Gloves"),
     gloves(40, REGEN % 4.2, "3% increased Light Radius")),
])
def test_one_worse_thing_is_not_better_in_everything(tmp_path, new, old):
    p, q = (ev._Side(item_parser.parse(t)) for t in (new, old))
    assert 1 not in ev._ways(p, q, "Gloves")


def test_a_damage_type_that_falls_is_not_better_in_everything(tmp_path):
    def bow(phys, fire):
        return item(*BOW, "Physical Damage: %s\nFire Damage: %s\nAttacks per Second: 1.2"
                    % (phys, fire), "Item Level: 20")
    assert said(vs(tmp_path, bow("20-30", "9-15"), bow("22-32", "5-7"), "Weapon 1")) == (
        "unsure", "dps_mixed")


def test_a_granted_skill_must_be_the_same_on_both():
    def side(skill):
        head = ("Grants Skill: %s" % skill,) if skill else ()
        return ev._Side(item_parser.parse(item("Wands", "Volatile Wand", *head, "Item Level: 20",
                                               "+9 to maximum Life")))
    bolt = side("Level 5 Example Bolt")
    assert ev._ways(bolt, bolt, "Weapon 1") == ev._ways(side(""), side(""), "Weapon 1") == (1, -1)
    assert ev._ways(bolt, side("Level 4 Example Bolt"), "Weapon 1") == (1,)
    for other in ("Level 5 Example Hex", "Example Bolt"):
        assert ev._ways(bolt, side(other), "Weapon 1") == ()
        assert ev._ways(bolt, side(other), "Weapon 1", {"example spark"}) == (
            (1, -1) if "Hex" in other else ())
    # gained: a downgrade could be wrong; lost: an upgrade could
    assert ev._ways(bolt, side(""), "Weapon 1") == (1,)
    assert ev._ways(side(""), bolt, "Weapon 1") == (-1,)


def test_two_bases_compare_only_where_the_base_hides_nothing(tmp_path):
    def two(cls, *props):
        return tuple(item(cls, base, *props, "Item Level: 20", "+%d to maximum Life" % life)
                     for base, life in (("Example One", 41), ("Example Two", 40)))
    for cls, ways in (("Rings", (1,)), ("Belts", (1,)), ("Quivers", (1,)), ("Amulets", ()),
                      ("Shields", ()), ("Body Armours", ())):
        p, q = (ev._Side(item_parser.parse(t)) for t in two(cls, "Armour: 9"))
        assert ev._ways(p, q, ev.slots_for_class(cls)[0]) == ways, cls
    p = ev._Side(item_parser.parse(two("Belts", "Charm Slots: 2")[0]))
    q = ev._Side(item_parser.parse(two("Belts", "Charm Slots: 1")[1]))
    assert ev._ways(p, q, "Belt") == ()


@pytest.mark.parametrize("good", [
    "Gain 3 Life per enemy killed", "Gain 3 Mana per Enemy Hit with Attacks",
    "9% increased Mana Cost Efficiency"])
def test_a_gain_from_enemies_is_plainly_good(good):
    p, q = (ev._Side(item_parser.parse(t)) for t in (ring(41, good), ring(40)))
    assert ev._ways(p, q, "Ring 1") == (1,)


@pytest.mark.parametrize("bad", [
    "4% increased Damage taken", "10% of Damage from Hits is taken as Chaos Damage",
    "Cannot Evade", "10% increased Flask Charges used", "8% increased Duration of Curses",
    "Reflects 3 Physical Damage to you"])
def test_a_line_where_more_is_worse_is_never_better(bad):
    p, q = (ev._Side(item_parser.parse(t)) for t in (ring(41, bad), ring(40)))
    assert ev._ways(p, q, "Ring 1") == ()


def test_off_hands_of_two_kinds_are_not_compared(tmp_path):
    focus = item("Foci", "Example Focus", "Energy Shield: 30", "Item Level: 20",
                 "+9 to maximum Life")
    quiver = item("Quivers", "Example Quiver", "Item Level: 20", "+5 to maximum Life")
    for a, b in ((focus, quiver), (quiver, focus)):
        assert vs(tmp_path, a, b, "Weapon 2")["verdict"] == "unsure"


@pytest.mark.parametrize("main,want", [
    (item("Staves", "Voltaic Staff", "Item Level: 20", "+9 to maximum Life"), "unsure"),
    (wand("+9 to maximum Life"), "upgrade")])
def test_a_planned_off_hand_beside_a_worn_two_hander(tmp_path, main, want):
    focus = item("Foci", "Example Focus", "Energy Shield: 90", "Item Level: 20",
                 "+80 to maximum Life")
    b = build(21, Weapon_2=planned("Example Focus", "Energy Shield: 80", "+9 to maximum Life"))
    r = check(focus, b, worn(tmp_path, b, Weapon_1=main), level=21)
    assert r["verdict"] == want and r["reason"] == (None if want == "upgrade" else "hands_clash")


def test_a_minion_build_gets_no_answer_from_damage_alone(tmp_path):
    doc = ev.without_offence(wm.defaults())
    new, old = weapon(*BOW, 22, 32, 1.2), weapon(*BOW, 20, 30, 1.2)
    assert vs(tmp_path, new, old, "Weapon 1", weights=doc)["verdict"] == "unsure"
    assert said(vs(tmp_path, weapon(*BOW, 22, 32, 1.2, REGEN % 5), old, "Weapon 1",
                   weights=doc)) == ("upgrade", None)


def test_a_defence_tie_goes_to_the_higher_defence(tmp_path):
    new = gloves(40, printed="Armour: 90", base="Other Gloves")
    r = vs(tmp_path, new, gloves(40), "Gloves")
    assert said(r) == ("upgrade", None)
    assert r["reason_data"] == {"defence": "armour", "def_new": 90, "def_old": 50}
    assert said(vs(tmp_path, gloves(40), new, "Gloves")) == ("downgrade", None)


@pytest.mark.parametrize("new,old", [
    # another defence falls, by however little
    (gloves(40, printed="Armour: 90\nEvasion Rating: 48", base="Other Gloves"),
     gloves(40, printed="Armour: 50\nEvasion Rating: 50")),
    # the points lean the other way inside the band
    (gloves(100, printed="Armour: 90", base="Other Gloves"), gloves(101)),
    # an unscored line points the other way
    (gloves(40, printed="Armour: 90", base="Other Gloves"), gloves(40, REGEN % 4.2)),
])
def test_a_defence_tie_with_anything_against_it_stays_unsure(tmp_path, new, old):
    assert vs(tmp_path, new, old, "Gloves")["verdict"] == "unsure"


def test_body_armour_of_two_bases_is_no_tie(tmp_path):
    def body(base, armour):
        return item("Body Armours", base, "Armour: %d" % armour, "Item Level: 20",
                    "+40 to maximum Life")
    assert said(vs(tmp_path, body("Heavy Example", 90), body("Light Example", 50),
                   "Body Armour")) == ("unsure", "defence_conflict")


def test_an_answer_without_points_says_what_settled_it(tmp_path):
    tie = vs(tmp_path, gloves(40, printed="Armour: 90"), gloves(40), "Gloves")
    out = eval_card_text(tie)
    assert (out["head"], out["line"]) == ("Upgrade vs Gloves", "Armour 90, yours 50")
    assert out["sentence"].startswith("Upgrade: printed Armour 90, yours 50. ")
    regen = vs(tmp_path, gloves(40, REGEN % 6.1), gloves(40, REGEN % 4.2), "Gloves")
    out = eval_card_text(regen)
    assert (out["head"], out["line"]) == ("Upgrade vs Gloves", "Nothing on it is worse")
    assert out["sentence"].startswith("Upgrade: no number or mod on it is worse, and some are better. ")
    back = eval_card_text(vs(tmp_path, gloves(40, REGEN % 4.2), gloves(40, REGEN % 6.1),
                             "Gloves"))
    assert back["line"] == "Nothing on it is better"
    for r, want in ((tie, "Armour 90, yours 50"), (regen, "with nothing worse")):
        n = buildlive.notice(r, {}, None)
        assert upgrade_notice_text(n)["line"].endswith(", %s." % want)
        assert "point" not in playcards._gain(n)


# -- ruling 12: unscored lines ----------------------------------------------------

def test_audit_volatile_wand_is_no_downgrade(tmp_path):
    old = wand("20% increased Cast Speed", "+40 to maximum Mana")
    new = wand("31% more Spell Damage", "+1 to Level of all Lightning Spell Skills",
               "40% increased Critical Hit Chance for Spells")
    r = vs(tmp_path, new, old, "Weapon 1")
    assert said(r) == ("unsure", "unread_new")


UNSCORED = "12% increased Chaos Damage"


@pytest.mark.parametrize("new,old,want", [
    (ring(5, UNSCORED), ring(60), ("unsure", "unread_new")),
    (ring(60, UNSCORED), ring(5), ("upgrade", None)),
    (ring(60), ring(5, UNSCORED), ("unsure", "unread_old")),
    (ring(5), ring(60, UNSCORED), ("downgrade", None)),
    # an extra line and nothing worse settles it, beside a worse one it can't
    (ring(40, UNSCORED), ring(40), ("upgrade", None)),
    (ring(40, UNSCORED), ring(40, "15% increased Light Radius"),
     ("unsure", "unread_new")),
    (ring(40), ring(40, UNSCORED), ("downgrade", None)),
    (ring(40, "15% increased Light Radius"), ring(40, UNSCORED),
     ("unsure", "unread_old")),
    (ring(40, UNSCORED), ring(40, "8% increased Projectile Damage"), ("unsure", "unread_both")),
    # a penalty works the other way round
    (ring(60, "12% reduced Chaos Damage"), ring(5), ("unsure", "unread_new")),
    (ring(5, "12% reduced Chaos Damage"), ring(60), ("downgrade", None)),
    # the same line on both sides changes nothing
    (ring(60, UNSCORED), ring(5, UNSCORED), ("upgrade", None)),
    # a line that is no damage, life, speed or resistance never blocks
    (ring(5, "15% increased Light Radius"), ring(60), ("downgrade", None)),
])
def test_an_unscored_line_blocks_the_verdict_it_could_reverse(tmp_path, new, old, want):
    r = vs(tmp_path, new, old, "Ring 1")
    assert said(r) == want
    if want[0] == "unsure" and want[1] != "unread_both":
        assert "Chaos Damage" in r["reason_data"]["stat"]


def test_a_line_whose_direction_is_unclear_blocks_both_ways(tmp_path):
    odd = "Enemies near you deal 5% increased Damage"
    assert vs(tmp_path, ring(60, odd), ring(5), "Ring 1")["verdict"] == "unsure"
    assert vs(tmp_path, ring(5, odd), ring(60), "Ring 1")["verdict"] == "unsure"


def test_only_a_dropped_line_that_could_be_a_mod_counts(tmp_path):
    def with_lines(*lines):
        p = item_parser.parse(ring(5))
        p.unread = [{"kind": "line", "text": t} for t in lines]
        return ev._Side(p)
    old = ev._Side(item_parser.parse(ring(60)))
    known, gate = ev._known(None), printed.Gate()
    help_lines = ("Can only be equipped if you are wielding a Bow.", "Block chance: 26%",
                  "Place into an item socket.")
    assert ev._unscored(with_lines(*help_lines), old, known, gate)[0] == []
    up, _down = ev._unscored(with_lines("Your Spells deal extra Damage"), old, known, gate)
    assert [r[0] for r in up] == ["Your Spells deal extra Damage"]


def test_a_printed_defence_nobody_reads_yet_blocks(tmp_path):
    new = gloves(5, printed="Armour: 50\nRunic Ward: 40")
    r = vs(tmp_path, new, gloves(60), "Gloves")
    assert said(r) == ("unsure", "unread_new") and "Runic Ward" in r["reason_data"]["stat"]
    new = gloves(5, printed="Armour: 50\nBlock chance: 26%\nCritical Hit Chance: 5%")
    assert said(vs(tmp_path, new, gloves(60), "Gloves")) == ("downgrade", None)


def test_a_row_the_player_set_is_judged(tmp_path):
    doc = wm.defaults()
    doc["weights"][UNSCORED.replace("12", "#")] = 0
    r = vs(tmp_path, ring(5, UNSCORED), ring(60), "Ring 1", weights=doc)
    assert said(r) == ("downgrade", None)


def test_armour_of_two_bases_without_numbers_is_unsure():
    b = build(Gloves=planned("Other Gloves", "+40 to maximum Life"))
    assert said(check(gloves(80), b)) == ("unsure", "base_missing")
    same = build(Gloves=planned("Example Gloves", "+40 to maximum Life"))
    assert said(check(gloves(80), same)) == ("upgrade", None)


@pytest.mark.parametrize("new,old", [("Unique", "Rare"), ("Rare", "Unique"),
                                     ("Unique", "Unique")])
def test_a_unique_on_either_side_is_unsure(tmp_path, new, old):
    def belt(rarity, life):
        return item("Belts", "Example Belt", "Item Level: 20", "+%d to maximum Life" % life,
                    rarity=rarity)
    assert said(vs(tmp_path, belt(new, 90), belt(old, 10), "Belt")) == ("unsure", "unique")


# -- the item against itself ------------------------------------------------------

@pytest.mark.parametrize("text,slot", [
    (SPEAR_94, "Weapon 1"), (wand("31% more Spell Damage"), "Weapon 1"),
    (gloves(40, "20% increased Armour and Energy Shield", UNSCORED), "Gloves"),
    (ring(40, UNSCORED), "Ring 1"),
    (weapon("Bows", "Crude Bow", 6, 9, 1.2, "+4% to Critical Hit Chance",
            "50% increased Physical Damage"), "Weapon 1"),
])
def test_an_item_against_itself_is_a_sidegrade(tmp_path, text, slot):
    r = vs(tmp_path, text, text, slot)
    assert said(r) == ("sidegrade", None) and r["score_delta"] == 0


# -- ruling 2: which plan is a comparator ------------------------------------------

LOW = planned("Example Gloves", "+10 to maximum Life")


def test_a_plan_judges_within_five_levels_only():
    for plan_level, ok in ((25, True), (26, True), (27, False), (92, False)):
        r = check(gloves(80), build(plan_level, Gloves=LOW), level=21)
        assert r["ok"] is ok, plan_level
        assert r["error"] == (None if ok else "plan ahead")
    assert r["reason_data"] == {"plan_level": 92, "level": 21} and r["comparisons"] == []
    # a build below the character still judges, and so does an unknown level
    assert check(gloves(80), build(10, Gloves=LOW), level=21)["ok"]
    assert check(gloves(80), build(92, Gloves=LOW))["ok"]


def test_a_planned_item_the_character_could_not_wear_is_no_comparator():
    b = build(25, Gloves=planned("Example Gloves", "+10 to maximum Life", req=24))
    assert check(gloves(80), b, level=21)["error"] == "slot unknown"
    assert check(gloves(80), b, level=24)["verdict"] == "upgrade"


def test_an_empty_or_unknown_slot_is_no_comparator():
    assert check(gloves(80), build(21), level=21)["error"] == "slot unknown"
    r = check(ring(80), build(21, Ring_2=planned("Example Ring", "+10 to maximum Life")))
    assert [c["slot"] for c in r["comparisons"]] == ["Ring 2"]
    assert check(gloves(80), None)["error"] == "no build loaded"


def test_a_plan_ahead_runs_no_calc_and_the_worn_item_judges(tmp_path):
    b, calc = build(92, Gloves=planned("Example Gloves", "+200 to maximum Life")), CountingCalc()
    base = worn(tmp_path, b, Gloves=gloves(40))
    r = check(gloves(80), b, base, calc=calc, level=21)
    assert said(r) == ("upgrade", None) and calc.calls == 0
    assert r["comparisons"][0]["source"] == "worn" and r["plan"] is None


# -- ruling 4: unidentified and requirements ------------------------------------------

def test_unidentified_gets_no_comparison_or_points(tmp_path):
    text = item("Rings", "Example Ring", "Item Level: 20",
                "+25% to Lightning Resistance (implicit)", "Unidentified")
    r = vs(tmp_path, text, ring(5), "Ring 1")
    assert r["error"] == "unidentified" and r["verdict"] is None and not r["ok"]
    assert r["comparisons"] == [] and r["score"] is None and r["unweighted"] == []


def test_the_level_requirement_against_the_log_level(tmp_path):
    text = gloves(80, needs=REQ_22)
    r = vs(tmp_path, text, gloves(10), "Gloves", level=21)
    assert said(r) == ("later", "need_level")
    assert r["reason_data"] == {"need": 22, "level": 21, "attrs": [], "would": "upgrade"}
    assert said(r["comparisons"][0]) == ("later", "need_level")
    assert said(vs(tmp_path, text, gloves(10), "Gloves", level=22)) == ("upgrade", None)
    assert said(vs(tmp_path, text, gloves(10), "Gloves")) == ("upgrade", None)  # level unknown


@pytest.mark.parametrize("needs,reason,attrs", [
    ("Requires: Level 10, 149 (unmet) Str", "need_str", ["str"]),
    ("Requires: Level 10, 30 (unmet) Dex, 30 (unmet) Int", "need_dex", ["dex", "int"]),
])
def test_an_attribute_the_item_marks_unmet(tmp_path, needs, reason, attrs):
    r = vs(tmp_path, gloves(80, needs=needs), gloves(10), "Gloves", level=21)
    assert said(r) == ("later", reason) and r["reason_data"]["attrs"] == attrs


def test_the_games_own_cannot_use_line(tmp_path):
    text = gloves(80).replace("Rarity: Rare\n", "Rarity: Rare\nYou cannot use this item. "
                              "Its stats will be ignored\n")
    assert item_parser.parse(text).cannot_use
    assert said(vs(tmp_path, text, gloves(10), "Gloves")) == ("later", "cannot_use")


def test_unmet_with_nothing_to_compare_is_an_error():
    text = gloves(80, needs="Requires: Level 72, 149 (unmet) Str")
    for b in (None, build(21), build(92, Gloves=LOW)):
        r = check(text, b, level=21)
        assert (r["ok"], r["error"], r["reason"]) == (False, "not yet", "need_level")


def test_unmet_with_a_build_and_a_calc_stays_not_yet_in_every_stage():
    """The "I wear this" button hides on these codes."""
    b = build(21, Gloves=LOW)
    text = gloves(80, needs="Requires: Level 10, 149 (unmet) Str")
    got = list(ev.stages(text, b, calc=CountingCalc(130.0), level=21))
    assert [n for n, _r in got] == ["weights", "pob", "mods"]
    for _n, r in got:
        assert said(r) == ("later", "need_str")
    assert got[-1][1]["reason_data"]["would"] == "upgrade"


# -- rulings 12 and 13: the calc decides, and what it can't judge -------------------------

def test_a_calc_result_decides_over_every_gate():
    b = build(21, Weapon_1=planned("Example Spear", "+10 to Dexterity"))
    r = check(SPEAR_94, b, calc=CountingCalc(130.0), level=21)
    assert said(r) == ("upgrade", None) and r["calc"]["source"] == "pob"


def test_a_weapon_the_main_skill_cannot_use(tmp_path):
    text = weapon("Spears", "Checked Spear", 50, 62, 1.68)
    b = build(21, Weapon_1=planned("Example Bow"))
    r = check(text, b, calc=CountingCalc(unusable=True), level=21)
    assert said(r) == ("unusable", "weapon_type")
    assert r["reason_data"] == {"skill": "Example Shot"}
    # never under a worn "Upgrade": the plan line stays silent, the card says it
    base = worn(tmp_path, b, Weapon_1=SPEAR_42)
    r = check(text, b, base, calc=CountingCalc(unusable=True), level=21)
    assert r["verdict"] == "unusable" and r["plan"] is None
    # a requirement comes first
    r = check(text.replace("Item Level: 20", "Requires: Level 30\n--------\nItem Level: 20"),
              b, calc=CountingCalc(unusable=True), level=21)
    assert said(r) == ("later", "need_level") and r["reason_data"]["would"] == "unusable"
    assert eval_card_text(live.compact(r))["word"] == "Not yet"


def test_the_plan_line_follows_the_same_rules(tmp_path):
    b = build(21, Gloves=planned("Other Gloves", "+40 to maximum Life"))
    r = check(gloves(80), b, worn(tmp_path, b, Gloves=gloves(10)), level=21)
    assert r["verdict"] == "upgrade"
    assert (r["plan"]["verdict"], r["plan"]["reason"]) == ("unsure", "base_missing")


def flask(life, cls="Life Flasks", base="Lesser Life Flask"):
    return item(cls, base, "Recovers %d Life over 3 Seconds" % life, "Item Level: 1",
                rarity="Normal")


def test_a_flask_pair_gets_both_numbers_and_no_verdict(tmp_path):
    calc, b = CountingCalc(), build(21, Flask_1=planned("Transcendent Life Flask"))
    r = check(flask(50), b, worn(tmp_path, b, Flask_1=flask(840)), calc=calc, level=21)
    assert (r["ok"], r["error"], r["reason"]) == (False, "not judged", "flask")
    assert r["reason_data"] == {"recovers_new": 50, "recovers_old": 840}
    assert calc.calls == 0 and r["comparisons"] == []
    assert check(flask(50), b, calc=calc)["reason_data"] == {}


@pytest.mark.parametrize("cls,base,reason", [
    ("Charms", "Thawing Charm", "charm"), ("Jewels", "Emerald", "jewel"),
    ("Mana Flasks", "Lesser Mana Flask", "flask")])
def test_jewels_charms_and_flasks_are_not_judged(cls, base, reason):
    text = item(cls, base, "Item Level: 20", "+10 to maximum Life", rarity="Magic")
    for b in (None, build(21, Charm_1=planned(base)), build(92)):
        r = check(text, b, level=21)
        assert (r["error"], r["reason"], r["verdict"]) == ("not judged", reason, None)


def test_things_that_are_no_gear_keep_their_error():
    text = item("Stackable Currency", "Orb of Example", "Stack Size: 1/20", rarity="Currency")
    assert check(text, build())["error"] == "no gear slot for this item class"


# -- several slots ------------------------------------------------------------------

def test_a_slot_that_cannot_be_told_beats_a_downgrade(tmp_path):
    odd = "Enemies near you deal 5% increased Damage"
    base = worn(tmp_path, Ring_1=ring(60), Ring_2=ring(70, odd))
    r = check(ring(5), base=base)
    assert (r["slot"], r["verdict"]) == ("Ring 2", "unsure")
    base = worn(tmp_path, Ring_1=ring(1), Ring_2=ring(1, odd))
    assert check(ring(9), base=base)["slot"] == "Ring 1"


# -- the live card ------------------------------------------------------------------

class _State:
    character = CHARACTER

    def __init__(self, level=21):
        self.level, self.eval, self.upgrades = level, None, None

    def set_eval(self, card, keep_time=False, at=None):
        self.eval = card

    def set_upgrades(self, view):
        self.upgrades = view


class _Builds:
    def __init__(self, the_build=None):
        self.build = the_build


class _Weights:
    def get(self):
        return wm.defaults()


def last_eval(tmp_path, the_build=None, level=21, **gear):
    base = worn(tmp_path, the_build, **gear)
    st = _State(level)
    return st, live.LastEval(_Builds(the_build), _Weights(), st, worn=base.store)


def test_the_card_keeps_the_reason_the_source_and_the_skill(tmp_path):
    st, last = last_eval(tmp_path, Ring_1=ring(60))
    last.run(ring(5, UNSCORED))
    card = json.loads(json.dumps(st.eval))
    c = card["comparisons"][0]
    for d in (card, c):
        assert (d["verdict"], d["reason"]) == ("unsure", "unread_new")
        assert d["reason_data"] == {"stat": "#% increased Chaos Damage"}
    assert c["source"] == "worn"
    out = eval_card_text(card)
    assert out["head"] == "Can't tell vs Ring 1" and out["line"] == "New mod not scored"
    assert "your worn Ring 1" in out["sentence"]
    b = build(21, Weapon_1=planned("Example Bow"))
    r = check(weapon("Spears", "Checked Spear", 5, 6, 1), b, calc=CountingCalc(unusable=True))
    c = live.compact(r)["comparisons"][0]
    assert c["weapon_unusable"] == {"skill": "Example Shot"} and c["source"] == "plan"


def test_a_level_up_turns_not_yet_into_a_new_upgrade(tmp_path):
    st, last = last_eval(tmp_path, Gloves=gloves(10))
    last.run(gloves(80, needs=REQ_22))
    assert st.eval["verdict"] == "later" and st.upgrades["items"] == []
    assert last.level_changed() is False  # nothing new
    st.level = 22
    assert last.level_changed() is True
    assert st.eval["verdict"] == "upgrade"
    assert [n["new"] for n in st.upgrades["items"]] == [True]
    assert last.level_changed() is False


def test_a_level_up_brings_a_plan_into_reach(tmp_path):
    st, last = last_eval(tmp_path, build(26, Gloves=LOW), level=20)
    last.run(gloves(80))
    assert st.eval["error"] == "plan ahead" and st.upgrades is None
    st.level = 21
    assert last.level_changed() is True
    assert st.eval["verdict"] == "upgrade"


def test_no_notice_while_the_plan_is_ahead(tmp_path):
    st, last = last_eval(tmp_path, build(92, Gloves=LOW), Gloves=gloves(10))
    last.run(gloves(80))
    assert st.eval["verdict"] == "upgrade" and st.upgrades["items"] == []
    assert eval_card_text(st.eval)["sentence"].count("your worn Gloves")


def test_a_dps_upgrade_is_said_in_dps_everywhere(tmp_path):
    st, last = last_eval(tmp_path, Weapon_1=SPEAR_42)
    last.run(SPEAR_94)
    out = eval_card_text(st.eval)
    assert (out["head"], out["line"]) == ("Upgrade vs Weapon 1", "DPS 94.1, yours 42")
    assert out["sentence"] == ("Upgrade: printed DPS 94.1, yours 42. Its other mods do "
                               "not change that. Compared with your worn Weapon 1 (Other Spear).")
    n = st.upgrades["items"][0]
    assert upgrade_notice_text(n)["line"] == "Replaces Other Spear, DPS 94.1, yours 42."
    assert upgrade_notice_text(n)["fit"] == "Judged against the item you wear."
    assert playcards._gain(n) == "DPS 94.1 vs 42"


def test_the_way_out_is_named_only_when_the_item_can_be_filed(tmp_path):
    st, last = last_eval(tmp_path)
    last.run(gloves(80))
    assert st.eval["error"] == "no build loaded" and st.eval["can_file"] is True
    assert eval_card_text(st.eval)["sentence"].endswith(
        "Check what you wear here, pick I wear this, then check this again.")
    last.worn_on = lambda: False
    last.rerun()
    assert "I wear this" not in eval_card_text(st.eval)["sentence"]
    card = dict(st.eval, error="slot unknown", can_file=True)
    assert eval_card_text(card)["sentence"] == (
        "Can't tell: AshLight does not know what you wear there. "
        "Check what you wear here, pick I wear this, then check this again.")


def test_the_way_out_is_said_once(tmp_path):
    st, last = last_eval(tmp_path)
    last.run(gloves(80))
    out = eval_card_text(st.eval)
    said_ = " ".join([out["sentence"]] + out["notes"])
    assert st.eval["parts"]["keep"]["wear"] is True and said_.count("I wear this") == 1


def test_a_planned_item_is_never_called_yours():
    b = build(21, Gloves=planned("Other Gloves", "+40 to maximum Life").replace(
        "Implicits: 0", "Energy Shield: 85\nImplicits: 0"))
    r = check(gloves(80), b)
    assert said(r) == ("unsure", "defence_conflict")
    out = eval_card_text(live.compact(r))
    assert out["line"] == "Armour up, ES down" and "Energy shield: 0, plan 85" in out["sentence"]
    assert "yours" not in out["sentence"]


def test_a_profile_is_applied_and_named(tmp_path):
    from server.al.theorycraft import profile
    st, last = last_eval(tmp_path, build(21), Ring_1=ring(5))
    last.gems_file = lambda: tmp_path / "none.json"
    last.run(ring(60))
    assert st.eval["weighted_for"] is None  # no snapshot: the plain weights
    choice = {"basis": "spell", "skill": "Example Bolt", "elements": ["lightning"],
              "tags": ["spell"], "why": None}
    old, profile.choose = profile.choose, lambda *_a: choice
    try:
        last.run(ring(60, "20% increased Attack Speed"))
    finally:
        profile.choose = old
    assert st.eval["weighted_for"] == {"basis": "spell", "skill": "Example Bolt"}
    assert eval_card_text(st.eval)["calc"].startswith("Weighted for Example Bolt (spell). ")
    row = [s for s in st.eval["comparisons"][0]["stats"] if "Attack Speed" in s["key"]]
    assert row[0]["score_delta"] == 0


def test_a_minion_build_gets_no_firm_verdict_from_damage_lines(tmp_path, monkeypatch):
    """The default damage weights agree with PoB on a third of the pairs
    there, so they count as unscored (ruling 12)."""
    from server.al.theorycraft import profile
    spell = "40% increased Spell Damage"
    st, last = last_eval(tmp_path, build(21), Ring_1=ring(5), Weapon_1=SPEAR_42)
    last.gems_file = lambda: tmp_path / "none.json"
    last.run(ring(5, spell))
    assert st.eval["verdict"] == "upgrade"  # another main skill
    monkeypatch.setattr(profile, "choose", lambda *_a: {
        "basis": None, "skill": "Example Minion", "elements": [],
        "tags": ["minion"], "why": "no_kind"})
    last.run(ring(5, spell))
    assert (st.eval["verdict"], st.eval["reason"]) == ("unsure", "unread_new")
    assert st.eval["weighted_for"] is None
    last.run(ring(40))
    assert st.eval["verdict"] == "upgrade"  # life is judged as before
    last.run(SPEAR_94)
    assert (st.eval["verdict"], st.eval["reason"]) == ("unsure", "dps_mixed")
    # a row the player set himself counts
    doc = wm.defaults()
    doc["weights"]["#% increased Spell Damage"] = 3
    last.weights.get = lambda: doc
    last.run(ring(5, spell))
    assert st.eval["verdict"] == "upgrade"


def test_the_tick_reads_the_gem_table_and_a_press_never_stores_weights(tmp_path, monkeypatch):
    """The first parse of the gems snapshot (1.8 MB) is the tick's, on the
    core's own path; the fitted document is only scored with, never saved:
    the profile's rows would become the player's edits."""
    from types import SimpleNamespace

    from server.al.plug import evallevel
    from server.al.theorycraft import gemadvice, profile
    st, last = last_eval(tmp_path, build(21), Ring_1=ring(5))
    ticks, read, stored = {}, [], []
    path = tmp_path / "gems.json"
    monkeypatch.setattr(gemadvice, "gems_file", lambda _core: path)
    monkeypatch.setattr(profile, "index", lambda p: read.append(p))
    last.weights.put = stored.append
    evallevel.attach(SimpleNamespace(last_eval=last, add_tick=ticks.__setitem__))
    assert read == []
    ticks[evallevel.TICK]()
    assert set(read) == {path} and last.gems_file() == path
    before = json.dumps(last.weights.get())
    last.run(ring(60))
    last.rescore()
    assert stored == [] and json.dumps(last.weights.get()) == before


# -- worn gap -----------------------------------------------------------------------

def test_worn_gap_pairs_only_real_comparators(tmp_path):
    def pairs(level_of_plan, level):
        b = build(level_of_plan, Gloves=LOW, Flask_1=planned("Lesser Life Flask"),
                  Boots=planned("Example Boots", req=24))
        base = worn(tmp_path, b, Gloves=gloves(10), Flask_1=flask(50),
                    Boots=item("Boots", "Example Boots", "Item Level: 20", "+1 to maximum Life"))
        return [s for s, _t in worngap.pairs(b, base.store, CHARACTER, level)]
    assert pairs(92, 21) == []
    assert pairs(25, 21) == ["Gloves"]
    assert pairs(25, 24) == ["Gloves", "Boots"]


# -- the whole live path: evaluate, compact, words (review of package A) ----------------

def notices(st):
    return (st.upgrades or {}).get("items") or []


def live_words(st):
    """The card, notice and kept-check words of the last press."""
    card = json.loads(json.dumps(st.eval))
    return card, eval_card_text(card)


def test_live_an_unusable_weapon_says_so_and_nothing_contradicts_it(tmp_path):
    b = build(21, Weapon_1=planned("Example Bow"))
    st, last = last_eval(tmp_path, b)
    last.calc = lambda: CountingCalc(unusable=True)
    last.run(weapon("Spears", "Checked Spear", 50, 62, 1.68, "+30 to maximum Life"))
    card, out = live_words(st)
    assert (out["head"], out["line"]) == ("Not for this build", "Main skill can't use it")
    assert "Example Shot" in out["calc"]
    assert card["verdict"] == "unusable" and card["value"] is None
    assert notices(st) == [] and last.last_result["plan"] is None


def test_live_an_unidentified_item_is_in_no_list_and_has_no_number(tmp_path):
    text = item("Rings", "Example Ring", "Item Level: 20",
                "+60% to Lightning Resistance (implicit)", "Unidentified",
                "Note: ~price 4 exalted")
    st, last = last_eval(tmp_path, build(21, Ring_1=planned("Example Ring")),
                         Ring_2=ring(5))
    last.rates = lambda: {"rates": {}}
    last.run(text)
    card, out = live_words(st)
    assert out["head"] == "Can't tell - identify it" and card["ok"] is False
    assert notices(st) == [] and not card.get("upgrade")
    assert card["score"] is None and card["comparisons"] == []
    assert not (card["value"] or {}).get("score_per_primary")


@pytest.mark.parametrize("text", [
    ring(5, UNSCORED), gloves(80, needs=REQ_22),
    item("Belts", "Example Belt", "Item Level: 20", "+90 to maximum Life", rarity="Unique"),
])
def test_live_no_number_or_notice_beside_a_card_with_no_answer(tmp_path, text):
    st, last = last_eval(tmp_path, Ring_1=ring(60), Gloves=gloves(10), Belt=item(
        "Belts", "Example Belt", "Item Level: 20", "+5 to maximum Life"))
    last.run(text.rstrip("\n") + "\n--------\nNote: ~price 4 exalted\n")
    card, out = live_words(st)
    assert out["word"] in ("Can't tell", "Not yet") and out["line"] != "See the dashboard"
    assert notices(st) == []
    assert (card["value"] or {}).get("score_per_primary") is None


def test_live_a_flask_and_a_charm_with_a_build_are_not_judged(tmp_path):
    b = build(21, Flask_1=planned("Lesser Life Flask"), Charm_1=planned("Thawing Charm"))
    st, last = last_eval(tmp_path, b)
    last.calc = lambda: CountingCalc()
    for text in (flask(50), item("Charms", "Thawing Charm", "Item Level: 20", rarity="Magic")):
        last.run(text)
        assert live_words(st)[1]["word"] == "Not checked" and notices(st) == []


def test_live_every_compared_slot_and_the_plan_carry_their_reason(tmp_path):
    b = build(21, Ring_1=planned("Example Ring", "+5 to maximum Life", UNSCORED))
    st, last = last_eval(tmp_path, b, Ring_1=ring(5), Ring_2=ring(60))
    r = last.run(ring(40))
    assert r["verdict"] == "upgrade" and r["plan"]["reason"] == "unread_old"
    last.run(ring(4, UNSCORED))
    card, _out = live_words(st)
    assert {c["slot"] for c in card["comparisons"]} == {"Ring 1", "Ring 2"}
    for c in card["comparisons"]:
        assert c["reason"] == "unread_new" and c["reason_data"]["stat"] and c["source"] == "worn"


# -- the review of 2026-12-24 -----------------------------------------------------

def test_a_two_element_resistance_line_scores_both(tmp_path):
    two = "+13% to Fire and Chaos Resistances"
    parsed = item_parser.parse(ring(5, two, "+5% to Fire Resistance"))
    assert ev.stats_of(parsed) == {"+# to maximum Life": 5, "+#% to Fire Resistance": 18,
                                   "+#% to Chaos Resistance": 13}
    r = vs(tmp_path, ring(60), ring(20, two, "15% increased Light Radius"), "Ring 1")
    assert r["reason"] not in ("unread_old", "unread_both")


def test_a_plan_ahead_with_the_calc_on_says_the_true_reason(tmp_path):
    def calc(*_a, **_k):
        raise AssertionError("no calc run against a plan ahead")
    b = build(92, Gloves=LOW)
    base = worn(tmp_path, b, Gloves=gloves(10))
    for how in (calc, None):  # setting the calc up would not change it
        text = eval_card_text(check(gloves(80), b, base, level=21, calc=how))["calc"]
        assert "planned for a much higher level" in text and "Set up the calc" not in text
    assert "Set up the calc" in eval_card_text(check(gloves(80), None, base))["calc"]


def test_no_points_stand_beside_a_word_they_did_not_settle(tmp_path):
    # the DPS says upgrade while the points lean the other way inside the band
    new = weapon("Spears", "Example Spear", 50, 62, 1.68, "+100 to maximum Life")
    old = weapon("Spears", "Other Spear", 20, 30, 1.68, "+101 to maximum Life")
    r = vs(tmp_path, new, old, "Weapon 1")
    assert r["verdict"] == "upgrade" and r["score_delta"] < 0 and not ev.by_points(r)
    n = buildlive.notice(r, {}, None)
    assert n["score_delta"] is None
    small = dict(n, name="Small", dps_new=None, dps_old=None, score_delta=9)
    view = playcards.kept_view({"build": {"loaded": True}, "upgrades": {"items": [small, n]}})
    assert [k["gain"] for k in view["rows"]] == ["DPS 94.1 vs 42", "+9 points"]


def test_a_character_switch_drops_the_old_list_before_the_level_is_known(tmp_path):
    st, last = last_eval(tmp_path, Gloves=gloves(10))
    last.run(gloves(80))
    assert st.upgrades["items"]
    st.character, st.level = "Another", None
    assert last.level_changed() is True
    assert st.upgrades["items"] == [] and st.upgrades["character"] == "Another"
    assert last.level_changed() is False


class HurtingCalc(CountingCalc):
    """Path of Building finds the swap much worse than its lines read."""

    def __call__(self, the_build, swaps):
        self.dps = 60.0 if any("+80 to maximum Life" in t for t in swaps.values()) else 100.0
        return super().__call__(the_build, swaps)


def test_the_upgrade_list_waits_for_the_card_and_agrees_with_it(tmp_path):
    b = build(21, Gloves=planned("Example Gloves", "+5 to maximum Life"))
    base = worn(tmp_path, b, Gloves=gloves(10))
    st, calc, lists = _State(21), HurtingCalc(), []
    st.set_upgrades = lambda view: (lists.append(view), setattr(st, "upgrades", view))
    last = live.LastEval(_Builds(b), _Weights(), st, calc=lambda: calc, staged=True,
                         worn=base.store)
    try:
        last.run(gloves(80))
        assert last.wait(10)
        assert st.eval["verdict"] == "downgrade" and lists[-1]["items"] == []
        assert all(not v["items"] for v in lists)
        # an answer scored with another build is never used again
        last.builds.build = build(21, Gloves=planned("Example Gloves", "+6 to maximum Life"))
        last.pob_weights = None  # the stat weights then answer
        assert len(last.rescore(fresh=False)["items"]) == 1
    finally:
        last.close()


def test_a_defence_trade_names_both_sides(tmp_path):
    r = vs(tmp_path, gloves(80, printed="Armour: 90"),
           gloves(40, printed="Energy Shield: 60"), "Gloves")
    assert said(r) == ("unsure", "defence_conflict")
    out = eval_card_text(live.compact(r))
    assert out["line"] == "Armour up, ES down"
    assert "Energy shield: 0, yours 60. Armour: 90, yours 0." in out["sentence"]
    assert "one defence is higher and another lower." in out["sentence"]


# -- the review of 686ee276: signs, quality, ties, facts, idle lines ----------------

def sides(new, old):
    return tuple(ev._Side(item_parser.parse(t)) for t in (new, old))


@pytest.mark.parametrize("line,other", [
    ("-25% to Fire Resistance", "+25% to Fire Resistance"),
    ("10% reduced Movement Speed", "10% increased Movement Speed"),
    ("4% reduced Damage taken", "4% increased Damage taken"),
])
def test_a_sign_or_direction_is_never_read_as_the_same_line(line, other):
    for a, b in ((line, other), (other, line)):
        assert ev._ways(*sides(ring(41, a), ring(40, b)), "Ring 1") == ()
        assert ev._ways(*sides(ring(40, a), ring(40, b)), "Ring 1") == ()
    assert ev._ways(*sides(ring(41, line), ring(40, line)), "Ring 1") == (1,)


def test_signed_numbers_of_one_line_are_compared_as_signed():
    a, b = sides(ring(40, "-10% to Fire Resistance"), ring(40, "-20% to Fire Resistance"))
    assert ev._ways(a, b, "Ring 1") == ()  # a minus sign stops the rule
    assert ev._line_diffs(a, a) == []


QUALITY_20 = "Quality: +20%%\nArmour: %d"


def test_quality_alone_never_decides(tmp_path):
    # one roll, at 20 percent and at none: 60 = 50 * 1.2
    high, low = gloves(40, printed=QUALITY_20 % 60), gloves(40)
    for a, b in ((high, low), (low, high)):
        r = vs(tmp_path, a, b, "Gloves")
        assert said(r) not in UP_DOWN
        assert {r["reason_data"]["quality_new"], r["reason_data"]["quality_old"]} == {0, 20}
        assert "Quality differs:" in eval_card_text(r)["sentence"]


def test_a_better_roll_wins_through_a_lower_quality():
    p, q = sides(gloves(41), gloves(40, printed=QUALITY_20 % 60))
    # better at the quality both can reach, lower as it is now: no firm answer
    assert ev._ways(p, q, "Gloves") == ()
    p, q = sides(gloves(41, printed="Armour: 61"), gloves(40, printed=QUALITY_20 % 60))
    assert ev._ways(p, q, "Gloves") == (1,)


def test_quality_of_unknown_effect_must_not_be_the_winners():
    def one(life, quality):
        return item("Wands", "Volatile Wand", *(("Quality: +%d%%" % quality,) if quality else ()),
                    "Item Level: 20", "+%d to maximum Life" % life)
    assert ev._ways(*sides(one(41, 20), one(40, 0)), "Weapon 1") == ()
    assert ev._ways(*sides(one(41, 0), one(40, 20)), "Weapon 1") == (1,)


def test_a_corrupted_item_stays_at_its_quality():
    parsed = item_parser.parse(gloves(40) + "--------\nCorrupted\n")
    assert printed.fixed(parsed) and printed._reach(parsed) == 0
    assert printed._reach(item_parser.parse(gloves(40))) == 20
    # not changeable any more, so better rolls alone are not better in everything
    p, q = sides(gloves(41) + "--------\nCorrupted\n", gloves(40))
    assert ev._ways(p, q, "Gloves") == ()
    assert ev._ways(q, p, "Gloves") == ()
    assert ev._ways(*sides(gloves(41), gloves(40) + "--------\nCorrupted\n"),
                    "Gloves") == (1,)


def test_a_defence_tie_made_by_quality_is_no_tie(tmp_path):
    # 78 at 20 percent is 65 at none: 30 percent over 60 now, 8 at one quality
    r = vs(tmp_path, gloves(40, printed=QUALITY_20 % 78, base="Other Gloves"),
           gloves(40, "15% increased Light Radius", printed="Armour: 60"), "Gloves")
    assert said(r) == ("unsure", "defence_conflict")


def test_a_defence_tie_names_the_quality(tmp_path):
    r = vs(tmp_path, gloves(40, printed="Quality: +10%\nArmour: 150"), gloves(40), "Gloves")
    assert said(r) == ("upgrade", None)
    sentence = eval_card_text(r)["sentence"]
    assert "Armour 150, yours 50" in sentence and "Quality differs: 10%, yours 0%." in sentence


def test_a_defence_tie_never_hides_a_lost_line(tmp_path):
    new = gloves(60, printed="Armour: 90", base="Other Gloves")
    old = gloves(40, "+20% to Fire Resistance")
    for a, b in ((new, old), (old, new)):
        assert vs(tmp_path, a, b, "Gloves")["verdict"] not in ("upgrade", "downgrade")
    # a weightless line lost counts too
    lost = gloves(40, "15% increased Light Radius")
    r = vs(tmp_path, gloves(40, printed="Armour: 90", base="Other Gloves"), lost, "Gloves")
    assert said(r) == ("unsure", "defence_conflict")


def test_an_upgrade_its_mods_won_keeps_its_points(tmp_path):
    new = weapon(*BOW, 21, 30, 1.2, "+80 to maximum Life")
    old = weapon(*BOW, 20, 30, 1.2, "+10 to maximum Life")
    r = vs(tmp_path, new, old, "Weapon 1")
    assert said(r) == ("upgrade", None)
    assert ev.by_points(r) and "dps_new" not in r["reason_data"]
    assert buildlive.notice(r, {}, None)["score_delta"] == r["score_delta"] > 0
    assert "points more than" in eval_card_text(r)["sentence"]


def test_fewer_rune_sockets_are_worse():
    def one(life, sockets):
        return gloves(life, printed="Armour: 50" + (
            "\n--------\nSockets: %s" % sockets if sockets else ""))
    assert ev._ways(*sides(one(41, "S S"), one(40, "S")), "Gloves") == (1,)
    assert ev._ways(*sides(one(41, ""), one(40, "S")), "Gloves") == ()
    assert ev._ways(*sides(one(40, "S"), one(40, "")), "Gloves") == (1,)


def test_a_worn_entry_with_unknown_facts_gets_no_firm_answer(tmp_path):
    new = weapon(*BOW, 22, 32, 1.2)
    old = weapon(*BOW, 20, 30, 1.2)
    assert said(check(new, base=worn(tmp_path, Weapon_1=old))) == ("upgrade", None)
    assert said(check(new, base=worn(tmp_path, complete=False, Weapon_1=old))) == (
        "unsure", "dps_mixed")
    tie = gloves(40, printed="Armour: 90")
    assert said(check(tie, base=worn(tmp_path, complete=False, Gloves=gloves(40)))) == (
        "unsure", "defence_conflict")
    base = worn(tmp_path, Gloves=gloves(40))
    base.complete = None  # a store that does not know
    assert said(check(tie, base=base)) == ("unsure", "defence_conflict")


@pytest.mark.parametrize("line", [
    "4% increased Damage taken", "10% increased Physical Damage taken"])
def test_a_line_that_harms_blocks_the_upgrade(tmp_path, line):
    assert vs(tmp_path, ring(60, line), ring(5), "Ring 1")["verdict"] == "unsure"


def test_a_measured_zero_judges_plain_damage_lines_only():
    known = ev._cached_known({
        "#% increased Fire Damage": 0, "# Life Regeneration per second": 0, "+# to Spirit": 0,
        "#% increased Movement Speed": 0, "#% increased Damage while Shocked": 0,
        "+# to maximum Life": 0.4})
    assert known == {"#% increased fire damage", "+# to maximum life", ev._PRINTED_DPS}


def test_two_element_resistances_keep_their_potential():
    from server.al.theorycraft import potential
    got = potential.split_key("+#% to Fire and Chaos Resistances")
    assert got == ["+#% to Fire Resistance", "+#% to Chaos Resistance"]
    assert potential.split_key("+# to maximum Life") == ["+# to maximum Life"]


MINION_LEVELS = "+2 to Level of all Minion Skills"
ALLY_LINE = "Allies in your Presence deal 20% increased Damage"
OWN_ALLY_LINE = "You and Allies in your Presence deal 20% increased Damage"


def test_a_line_no_gem_can_use_does_not_block(tmp_path):
    idle = dict(wm.defaults(), idle=["minion", "allies", "trap"])
    for line in (MINION_LEVELS, ALLY_LINE):
        assert vs(tmp_path, ring(60), ring(5, line), "Ring 1")["verdict"] == "unsure"
        r = vs(tmp_path, ring(60), ring(5, line), "Ring 1", weights=idle)
        assert said(r) == ("upgrade", None), line
        row = next(s for s in r["comparisons"][0]["stats"] if s.get("idle"))
        assert row["weighted"] is False
        assert "not counted for your skills" in json.dumps(eval_card_text(r))
    # what only looks like one still blocks
    for line in (OWN_ALLY_LINE, "Minions deal 20% increased Damage"):
        assert vs(tmp_path, ring(60), ring(5, line), "Ring 1",
                  weights=idle)["verdict"] == "unsure", line
    # and an item better in everything still counts it
    p, q = sides(ring(41), ring(40, MINION_LEVELS))
    assert ev._ways(p, q, "Ring 1") == ()


@pytest.mark.parametrize("error,start", [
    ("no build loaded", "No build."), ("plan ahead", "Plan too high."),
    ("slot unknown", "Your worn item is unknown.")])
def test_play_names_the_reason_beside_the_way_out(tmp_path, error, start):
    st, last = last_eval(tmp_path)
    last.run(gloves(80))
    card = dict(st.eval, error=error, can_file=True)
    card["text"] = dict(eval_card_text(card), answers=False)
    view = playcards.item_view({"eval": card})
    assert view["full"].startswith(start) and "I wear this" in view["full"]
    assert len([r for r in view["sentence"] if r]) <= 2 and "..." not in " ".join(view["sentence"])


# -- facts and harmful lines the points never hold ----------------------------------

BOLT = "Grants Skill: Level 5 Example Bolt"


def one_glove(life, *mods, extra=""):
    return gloves(life, *mods, printed="Armour: 50" + extra)


def text_of(r):
    return eval_card_text(live.compact(r))


def full(new, old, slot):
    return as_worn(new, slot, old)


def test_a_lost_granted_skill_blocks_the_upgrade():
    def staff(life, skill=""):
        return item("Wands", "Volatile Wand", *((skill,) if skill else ()), "Item Level: 20",
                    "+%d to maximum Life" % life)
    r = full(staff(70), staff(40, BOLT), "Weapon 1")
    assert said(r) == ("unsure", "skill")
    assert text_of(r)["sentence"].startswith(
        "Better numbers: you lose Example Bolt. Skills are not scored. ")
    assert said(full(staff(40, BOLT), staff(70), "Weapon 1")) == ("unsure", "skill")
    # a skill gained turns no upgrade round, one lost no downgrade
    assert said(full(staff(70, BOLT), staff(40), "Weapon 1")) == ("upgrade", None)
    assert said(full(staff(40), staff(70, BOLT), "Weapon 1")) == ("downgrade", None)
    # the same skill at a lower level, and another skill
    assert said(full(staff(70, BOLT.replace("5", "4")), staff(40, BOLT),
                   "Weapon 1")) == ("unsure", "skill")
    assert said(full(staff(70, BOLT.replace("5", "6")), staff(40, BOLT),
                   "Weapon 1")) == ("upgrade", None)
    # another skill, and no build to say if it is used
    for a, b in ((70, 40), (40, 70), (41, 40)):
        assert said(full(staff(a, BOLT), staff(b, HEX), "Weapon 1")) == ("unsure", "skill")


HEX = BOLT.replace("Bolt", "Hex")


@pytest.mark.parametrize("gems,up,down", [
    ("", "unsure", "unsure"),  # no list
    ("Example Spark", "upgrade", "downgrade"),
    ("Example Bolt", "upgrade", "unsure"),  # the new item's skill is in use
    ("Example Hex", "unsure", "downgrade"),
])
def test_a_swap_of_skills_blocks_only_what_the_build_uses(gems, up, down):
    group = model.SkillGroup(gems=(model.Gem(name=gems, skill_id="X"),)) if gems else None
    b = dataclasses.replace(build(21), skills=(group,) if group else ())
    for life, want in ((70, up), (10, down)):
        r = as_worn(wand(BOLT, "+%d to maximum Life" % life), "Weapon 1",
                    wand(HEX, "+40 to maximum Life"), b, level=21)
        assert r["verdict"] == want, (gems, life, r["reason"])
        if want in ("upgrade", "downgrade"):
            unused = "Example Hex" if want == "upgrade" else "Example Bolt"
            assert ("It grants level 5 Example Bolt, yours level 5 Example Hex. "
                    "Your build does not use %s." % unused) in text_of(r)["sentence"]
    ahead = dataclasses.replace(b, level=60)  # a plan far ahead is no evidence
    r = as_worn(wand(BOLT, "+70 to maximum Life"), "Weapon 1",
                wand(HEX, "+40 to maximum Life"), ahead, level=21)
    assert said(r) == ("unsure", "skill")


def test_a_planned_item_that_names_no_skill_is_not_said_to_have_none(tmp_path):
    new = item("Wands", "Volatile Wand", BOLT, "Item Level: 20", "+10 to maximum Life")
    b = build(21, Weapon_1=planned("Volatile Wand", "+40 to maximum Life"))
    assert said(check(new, b, level=21)) == ("downgrade", None)
    b = build(21, Weapon_1=planned("Volatile Wand", HEX, "+40 to maximum Life"))
    assert said(check(new, b, level=21)) == ("unsure", "skill")


def test_the_level_of_one_granted_skill_is_one_more_number():
    def w(level, *mods):
        return wand("Grants Skill: Level %d Example Bolt" % level, *mods)
    crit = "%d%% more Example Thing"
    assert said(full(w(6, crit % 20), w(5, crit % 10), "Weapon 1")) == ("upgrade", None)
    assert said(full(w(5, crit % 10), w(6, crit % 20), "Weapon 1")) == ("downgrade", None)
    assert said(full(w(6), w(5), "Weapon 1")) == ("upgrade", None)
    assert said(full(w(5), w(6), "Weapon 1")) == ("downgrade", None)
    # the level against the other numbers, and another skill
    assert full(w(5, crit % 20), w(6, crit % 10), "Weapon 1")["verdict"] == "unsure"
    assert full(w(6, crit % 20), wand(HEX, crit % 10), "Weapon 1")["verdict"] == "unsure"


CHAOS = "Grants Skill: Level 9 Chaos Bolt"
DRAIN = "Grants Skill: Level 9 Mana Drain"


def life_wand(skill, life, *mods, extra=""):
    return item("Wands", "Volatile Wand", skill, "Item Level: 20",
                "\n".join(("+%d to maximum Life" % life,) + mods), *((extra,) if extra else ()))


def test_a_skill_that_alone_blocks_reads_as_numbers():
    for life, word, tail in ((70, "Better numbers", "better"), (10, "Worse numbers", "worse")):
        r = full(life_wand(CHAOS, life), life_wand(DRAIN, 40), "Weapon 1")
        assert said(r) == ("unsure", "skill") and r["reason_data"]["numbers"] == tail
        assert r["reason_data"]["uses"] == []
        assert buildlive.notice(r, {"text": "x", "slot": None}, None) is None
        t = text_of(r)
        assert (t["word"], t["tone"]) == (word, "note")
        assert t["head"] == word + " vs Weapon 1" and t["line"] == "You lose Mana Drain"
        assert t["sentence"] == (
            word + ": you lose Mana Drain and get Chaos Bolt. Skills are not scored. "
            "Compared with your worn Weapon 1 (Volatile Wand).")
        item_card = playcards.item_view({"eval": dict(live.compact(r), at=1.0, text=t)})
        assert (item_card["word"], item_card["glyph"]) == (word, "[ ]")
        assert item_card["sentence"][0].startswith("You lose Mana Drain")


@pytest.mark.parametrize("new,old,reason", [
    (life_wand(CHAOS, 70, "Take 9 Fire Damage when you use a Skill"),
     life_wand(DRAIN, 40), "unread_new"),
    (life_wand(CHAOS, 70), life_wand(DRAIN, 40, extra="Sockets: S"), "sockets"),
    (life_wand(CHAOS, 70), life_wand(DRAIN, 40).replace("Rare", "Unique"), "unique"),
    (life_wand(CHAOS, 40), life_wand(DRAIN, 40), "skill"),  # about the same
])
def test_a_skill_beside_another_block_still_cannot_tell(new, old, reason):
    r = full(new, old, "Weapon 1")
    assert said(r) == ("unsure", reason) and "numbers" not in r["reason_data"]
    assert text_of(r)["word"] == VERDICT_WORD["unsure"]


def test_the_card_names_the_skill_the_build_uses():
    b = dataclasses.replace(build(21), skills=(model.SkillGroup(
        gems=(model.Gem(name="Mana Drain", skill_id="X"),)),))
    r = as_worn(life_wand(CHAOS, 70), "Weapon 1", life_wand(DRAIN, 40), b, level=21)
    assert " Skills are not scored. Your build uses Mana Drain. Compared" in text_of(r)["sentence"]


def test_a_plan_comparison_never_says_you_lose():
    b = build(21, Weapon_1=planned("Volatile Wand", DRAIN, "+40 to maximum Life"))
    t = text_of(check(life_wand(CHAOS, 70), b, level=21))
    assert (t["word"], t["line"]) == ("Better numbers", "Plan's skill: Mana Drain")
    assert t["sentence"].startswith("Better numbers: it grants Chaos Bolt, the planned one "
                                    "grants Mana Drain. Skills are not scored.")
    assert "you lose" not in (t["line"] + t["sentence"]).lower()


def test_the_calc_answers_a_skill_swap_as_before():
    def calc(_build, swaps):
        better = any("Chaos Bolt" in t for t in swaps.values())
        return {"dps": 130.0 if better else 100.0, "ehp": 1000.0}
    r = as_worn(life_wand(CHAOS, 70), "Weapon 1", life_wand(DRAIN, 40), build(21), level=21,
                calc=calc)
    assert said(r) == ("upgrade", None) and r["calc"]["source"] == "pob"
    assert text_of(r)["word"] == "Upgrade"


def test_a_level_blocked_item_stays_not_yet():
    new = life_wand(CHAOS, 70).replace("Item Level: 20", "Requires: Level 60\n--------\n"
                                       "Item Level: 60")
    r = as_worn(new, "Weapon 1", life_wand(DRAIN, 40), build(21), level=21)
    assert r["verdict"] == "later" and text_of(r)["word"] == "Not yet"


def test_lost_rune_sockets_block_the_upgrade():
    two = "\n--------\nSockets: S S"
    r = full(one_glove(70), one_glove(40, extra=two), "Gloves")
    assert said(r) == ("unsure", "sockets")
    out = text_of(r)
    assert out["line"] == "Sockets 0, yours 2"
    assert "the rune socket count is 0, yours 2. Empty ones are not scored." in out["sentence"]
    assert said(full(one_glove(70, extra=two), one_glove(40), "Gloves")) == (
        "upgrade", None)
    # a filled socket is scored by its rune line
    filled = one_glove(40, "+9 to maximum Mana (rune)", extra="\n--------\nSockets: S")
    assert said(full(one_glove(70), filled, "Gloves")) == ("upgrade", None)


def test_a_lost_runic_ward_line_blocks_the_upgrade():
    for old in (one_glove(40, extra="\nRunic Ward: 30"),
                one_glove(40, "+20 to maximum Runic Ward")):
        r = full(one_glove(70), old, "Gloves")
        assert said(r) == ("unsure", "unread_old")
        assert "Runic Ward" in text_of(r)["sentence"]


def test_an_older_worn_entry_never_makes_a_loss(tmp_path):
    old = item("Wands", "Volatile Wand", BOLT + "\nSockets: S S", "Item Level: 20",
               "+40 to maximum Life")
    new = item("Wands", "Volatile Wand", "Item Level: 20", "+70 to maximum Life")
    r = check(new, base=worn(tmp_path, complete=False, Weapon_1=old))
    assert said(r) == ("upgrade", None)
    out = text_of(r)
    assert not any(w in out["sentence"].lower() for w in ("skill", "socket"))


@pytest.mark.parametrize("bad", [
    "You take 10% of Damage from hits as Chaos", "Take 100 Fire Damage when you use a Skill",
    "10% increased Mana Cost of Skills", "10% increased Effect of Curses on you",
    "10% reduced Light Radius", "Cannot be used with Example Gems",
    "An example line with no number"])
def test_an_added_line_that_is_no_gain_blocks_the_upgrade(tmp_path, bad):
    r = vs(tmp_path, ring(70, bad), ring(40), "Ring 1")
    assert said(r) == ("unsure", "unread_new")
    assert "Not scored: " in text_of(r)["sentence"]
    p, q = sides(ring(70, bad), ring(40))
    assert ev._ways(p, q, "Ring 1") == ()


@pytest.mark.parametrize("good", [
    "15% increased Light Radius", "20% reduced Attribute Requirements", "Cannot be Poisoned",
    "Cannot be Light Stunned",
    "10% reduced Effect of Curses on you", "10% reduced Flask Charges used",
    "Hits against you have 20% reduced Critical Damage Bonus",
    "5% chance to Blind Enemies on Hit with Attacks"])
def test_an_added_gain_the_weights_do_not_read_blocks_nothing(tmp_path, good):
    assert said(vs(tmp_path, ring(70, good), ring(40), "Ring 1")) == ("upgrade", None)


# -- the last review: a skill not at stake, block chance, charm slots ---------------

SPARK_BUILD = dataclasses.replace(build(21), skills=(model.SkillGroup(
    gems=(model.Gem(name="Example Spark", skill_id="X"),)),))


def test_a_skill_not_at_stake_blocks_no_shortcut():
    def glove(armour, skill):
        return item("Gloves", "Example Gloves", "Armour: %d" % armour, skill, "Item Level: 20",
                    "+40 to maximum Life")

    def spear(aps, skill):
        return item("Spears", "Example Spear", "Physical Damage: 20-30\nAttacks per Second: "
                    "%.2f" % aps, skill, "Item Level: 20", "+40 to maximum Life")
    for slot, better, other in (("Gloves", glove(130, CHAOS), glove(100, DRAIN)),
                                ("Weapon 1", spear(1.38, CHAOS), spear(1.2, DRAIN))):
        up = as_worn(better, slot, other, SPARK_BUILD, level=21)
        assert said(up) == ("upgrade", None)
        assert ("It grants level 9 Chaos Bolt, yours level 9 Mana Drain. Your build does not "
                "use Mana Drain.") in text_of(up)["sentence"]
        assert said(as_worn(other, slot, better, SPARK_BUILD, level=21)) == ("downgrade", None)
        assert as_worn(better, slot, other, level=21)["verdict"] == "unsure"  # no build
    # the same numbers and another skill: nothing says which is better
    same = as_worn(glove(100, CHAOS), "Gloves", glove(100, DRAIN), level=21)
    assert said(same) == ("unsure", "skill")
    gained = as_worn(glove(100, CHAOS), "Gloves", glove(100, "Item Level: 20"), level=21)
    assert said(gained) == ("unsure", "skill")


def shield(life, block, armour=100):
    return item("Shields", "Example Shield", "Armour: %d%s" % (
        armour, "" if block is None else "\nBlock chance: %d%% (augmented)" % block),
        "Item Level: 20", "+%d to maximum Life" % life)


def test_block_chance_is_a_printed_number():
    r = full(shield(70, 20), shield(40, 30), "Weapon 2")
    assert said(r) == ("unsure", "defence_conflict")
    assert text_of(r)["line"] == "Block 20%, yours 30%"
    assert "Block chance: 20%, yours 30%." in text_of(r)["sentence"]
    assert buildlive.notice(r, {"text": "x", "slot": None}, None) is None
    assert said(full(shield(40, 30), shield(70, 20), "Weapon 2")) == ("unsure",
                                                                      "defence_conflict")
    # inside the 20 percent band the points stand, as for armour
    assert said(full(shield(70, 27), shield(40, 30), "Weapon 2")) == ("upgrade", None)
    # better or worse in everything, block alone included
    assert said(full(shield(70, 30), shield(40, 20), "Weapon 2")) == ("upgrade", None)
    assert said(full(shield(40, 30), shield(40, 20), "Weapon 2")) == ("upgrade", None)
    assert said(full(shield(40, 20), shield(40, 30), "Weapon 2")) == ("downgrade", None)
    assert said(full(shield(41, 27), shield(40, 30), "Weapon 2"))[0] != "upgrade"
    # a trade between armour and block names both
    r = full(shield(40, 20, 150), shield(40, 30, 100), "Weapon 2")
    assert said(r) == ("unsure", "defence_conflict")
    assert text_of(r)["line"] == "Armour up, Block down"
    assert "Block chance: 20%, yours 30%." in text_of(r)["sentence"]
    assert "Armour: 150, yours 100." in text_of(r)["sentence"]


def test_a_shield_against_a_focus_loses_its_block(tmp_path):
    focus = item("Foci", "Example Focus", "Energy Shield: 100", "Item Level: 20",
                 "+70 to maximum Life")
    old = item("Shields", "Example Shield", "Energy Shield: 100\nBlock chance: 25%",
               "Item Level: 20", "+40 to maximum Life")
    assert said(full(focus, old, "Weapon 2")) == ("unsure", "defence_conflict")
    # an older worn entry and a plan that print none say nothing about it
    r = check(shield(70, 20), base=worn(tmp_path, complete=False, Weapon_2=shield(40, None)))
    assert said(r) == ("upgrade", None)
    b = build(21, Weapon_2=planned("Example Shield\nArmour: 100", "+40 to maximum Life"))
    assert said(check(shield(10, 30), b, level=21)) == ("downgrade", None)


def belt(life, slots, base="Example Belt"):
    return item("Belts", base, *(["Charm Slots: %d" % slots] if slots else []),
                "Item Level: 20", "+%d to maximum Life" % life)


def test_a_lost_charm_slot_blocks_the_upgrade(tmp_path):
    for base in ("Example Belt", "Other Belt"):
        r = full(belt(70, 1, base), belt(40, 2), "Belt")
        assert said(r) == ("unsure", "charms")
        assert text_of(r)["line"] == "Charm slots 1, yours 2"
        assert "the charm slot count is 1, yours 2. Charm slots are not scored." in (
            text_of(r)["sentence"])
    assert said(full(belt(70, None), belt(40, 1), "Belt")) == ("unsure", "charms")
    assert said(full(belt(10, 2), belt(40, 1), "Belt")) == ("unsure", "charms")
    assert said(full(belt(70, 2), belt(40, 1), "Belt")) == ("upgrade", None)
    r = check(belt(70, 1), base=worn(tmp_path, complete=False, Belt=belt(40, 2)))
    assert said(r) == ("upgrade", None)


@pytest.mark.parametrize("bad", [  # shapes of the pinned mod data
    "Reserves 15% of Life", "+10% chance to be Poisoned", "+10% chance to be Ignited",
    "20% increased effect of Curses on you", "20% increased Elemental Ailment Duration on you",
    "20% increased Stun Duration on you", "20% increased Effect of Exposure on you"])
def test_harm_the_mod_data_holds_blocks_the_upgrade(tmp_path, bad):
    assert said(vs(tmp_path, ring(70, bad), ring(40), "Ring 1")) == ("unsure", "unread_new")
    reduced = bad.replace("increased", "reduced")
    if reduced != bad:
        assert said(vs(tmp_path, ring(70, reduced), ring(40), "Ring 1")) == ("upgrade", None)


def test_a_chance_to_avoid_is_no_harm(tmp_path):
    good = "10% chance to Avoid being Poisoned"
    assert said(vs(tmp_path, ring(70, good), ring(40), "Ring 1")) == ("upgrade", None)


# -- DEFENCE-UNUSED (decision 0024 amendment 2026-12-24): the rule "ignore a
# defence the build does not use" against Path of Building's recorded swaps

UNUSED_COUNTS = {
    # build: {reading of "unused": (the defences, settled, agree, about_same, contradicted)}
    "reference": {"total": ("armour", 592, 538, 48, 6), "gear": ("armour", 592, 538, 48, 6)},
    "iron_reflexes": {"total": ("evasion", 560, 352, 184, 24),
                      "gear": ("armour", 592, 381, 211, 0)},
    "eldritch_battery": {"total": ("armour es", 1261, 951, 278, 32),
                         "gear": ("armour", 592, 333, 211, 48)},
    "chaos_inoculation": {"total": ("armour", 592, 528, 53, 11),
                          "gear": ("armour", 592, 528, 53, 11)},
    "ruinic_helm": {"total": ("armour", 592, 496, 82, 14), "gear": ("armour", 592, 496, 82, 14)},
    "leather_bound_gauntlets": {"total": ("armour", 592, 438, 124, 30),
                                "gear": ("armour", 592, 438, 124, 30)},
}


@pytest.mark.parametrize("name", defence_evidence.VARIANTS)
def test_ignoring_an_unused_defence_contradicts_path_of_building(name):
    """One contradiction keeps the rule out, and each build has some."""
    table = defence_evidence.load()
    for rule, want in UNUSED_COUNTS[name].items():
        drop = defence_evidence.unused(table["builds"][name], rule)
        count, bad = defence_evidence.compare(table, name, rule)
        assert (count["pairs"], count["trades"]) == (2208, 1921)
        assert (" ".join(sorted(drop)), count["settled"], count["agree"], count["about_same"],
                count["contradicted"]) == want, rule
        assert len(bad) == count["contradicted"]
    assert any(want[-1] for want in UNUSED_COUNTS[name].values())


@pytest.mark.parametrize("name", defence_evidence.VARIANTS)
def test_the_check_as_it_is_contradicts_no_recorded_swap(name):
    table = defence_evidence.load()
    items, swaps, firm = table["items"], table["builds"][name]["swaps"], 0
    for (i, new), (j, old) in itertools.permutations(enumerate(items), 2):
        if new[0] != old[0]:
            continue
        verdict = defence_evidence.judge(defence_evidence.item_text(new),
                                         defence_evidence.item_text(old), new[0])[0]
        firm += verdict != "unsure"
        assert defence_evidence.OPPOSITE.get(verdict) != defence_evidence.pob_verdict(
            swaps[i], swaps[j]), (new, old)
    assert firm == 287


def test_a_helmet_with_an_unused_defence_stays_unsure():
    """The reference bow build has no armour at all, and still gains 2.4
    percent EHP from this helmet's 445 armour for 40 life."""
    table = defence_evidence.load()
    new, old = (next(i for i in table["items"] if i[1] == base and i[3:] == roll) for base, roll in (
        ("Gladiatorial Helm", [40, 80]), ("Freebooter Cap", [80, 0])))
    a, b = defence_evidence.item_text(new), defence_evidence.item_text(old)
    assert defence_evidence.judge(a, b, "Helmet") == ("unsure", "defence_conflict")
    assert defence_evidence.judge(a, b, "Helmet", frozenset({"armour"})) == ("downgrade", None)
    swaps = table["builds"]["reference"]["swaps"]
    got = [swaps[table["items"].index(i)] for i in (new, old)]
    assert defence_evidence.pob_verdict(*got) == "upgrade"
