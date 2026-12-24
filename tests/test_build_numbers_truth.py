"""BUILD-NUMBERS-TRUTH: the build's numbers belong to the tree in use, and
an item compared with itself changes nothing.

Part A (decision 0089): when the tree spec follows the character level, the
PlayerStat and FullDPSSkill values saved in the pasted XML belong to another
tree, so no reader may show them; PoB's own outputs for the followed build
stand in once the optional calc has them.

Part B (decision 0024): the item comparison raises quality on both sides, so
the worn item and the checked item are measured alike.

Synthetic build XML; the live tests use the public reference build and skip
without the optional calc component.
"""

import re

import pytest

from server.al import campaign
from server.al.core import Core
from server.al.theorycraft import (bridge, calcwire, codec, delta, health, model, searchstr,
                                   specfollow, store, waystone)
from tc_live_util import LIVE_CALC, LIVE_REF, reference
from test_tc_spec_follow import lvl, spec_xml

SAVED = {"FullDPS": 35532, "CombinedDPS": 35532, "TotalDPS": 30000, "TotalEHP": 32072,
         "Life": 1887, "EnergyShield": 900, "FireResist": 75, "ColdResist": 20,
         "Spirit": 100, "SpiritUnreserved": 10, "BleedDPS": 500}
POB = {"CombinedDPS": 3425.0, "TotalDPS": 3000.0, "TotalEHP": 4497.0, "Life": 480.0,
       "FireResist": 12.0, "Spirit": 40.0, "SpiritUnreserved": 5.0,
       "FullDPS": 3425.0}
BANDS = ["Level 1-30", "Level 31-69", "Endgame"]


def saved_xml(titles=BANDS, active=3):
    """spec_xml with PoB's saved numbers, which belong to the active spec."""
    stats = "".join(f'<PlayerStat stat="{k}" value="{v}"/>' for k, v in SAVED.items())
    stats += '<FullDPSSkill stat="Example Strike" value="35532" skillPart="" source=""/>'
    xml = spec_xml(titles, active)
    head = 'ascendClassName="None"/>'
    assert xml.count(head) == 1
    return xml.replace(head, f'ascendClassName="None">{stats}</Build>')


def followed(level=21):
    return specfollow.follow(model.parse(saved_xml()), level)


# -- A. the followed build never carries the saved tree's numbers

def test_follow_drops_the_saved_stats_and_gives_them_back():
    b = model.parse(saved_xml())
    f = specfollow.follow(b, 21)
    assert f.active_spec.title == "Level 1-30" and f.stats == {}
    assert f.to_code() == b.to_code() == codec.encode(saved_xml())
    back = specfollow.follow(f, 90)  # PoB's own spec again: its numbers fit
    assert back.active_spec.title == "Endgame" and back.stats == b.stats


def test_no_reader_of_the_followed_build_sees_a_saved_number():
    f = followed()
    assert campaign.build_facts(f)["res"] == {k: None for k in campaign.build_facts(f)["res"]}
    bare = model.parse(spec_xml(BANDS, 1))
    assert searchstr.strings(f) == searchstr.strings(bare)  # as with no numbers at all
    assert waystone._stats(f) == {}
    assert f.to_dict()["stats"] == {}


def make_store(tmp_path, level=21, outputs=None, active=None):
    s = store.BuildStore(tmp_path / "build" / "last-code.txt")
    s.level_of = lambda: level
    s.calc_outputs = outputs
    s.calc_active = active
    s.load_code(codec.encode(saved_xml()))
    return s


def test_snapshot_with_the_calc_off_hides_the_numbers_and_says_why(tmp_path):
    snap = make_store(tmp_path).snapshot()
    assert snap["build"]["stats"] == {}
    assert snap["skill_split"]["skills"] == [] and snap["skill_split"]["ailments"] == []
    assert snap["health"]["values"] == [] and snap["health"]["warnings"] == []
    assert snap["health"]["message"] == snap["stats_note"] == health.OTHER_TREE_OFF
    assert "35" not in snap["stats_note"]


def test_snapshot_with_the_calc_on_but_not_ready_hides_them_too(tmp_path):
    snap = make_store(tmp_path, outputs=lambda b: None, active=lambda: True).snapshot()
    assert snap["build"]["stats"] == {} and snap["skill_split"]["skills"] == []
    assert snap["stats_note"] == health.OTHER_TREE_PENDING


def test_snapshot_with_the_calc_ready_shows_pob_outputs_for_the_followed_tree(tmp_path):
    asked = []

    def outputs(build):
        asked.append(build.raw_xml)
        return dict(POB)

    s = make_store(tmp_path, outputs=outputs, active=lambda: True)
    snap = s.snapshot()
    assert snap["build"]["stats"] == POB and snap["stats_note"] == ""
    assert {v["id"]: v["value"] for v in snap["health"]["values"]}["Life"] == 480
    assert snap["skill_split"]["skills"] == []  # PoB's saved split is another tree's
    assert 'activeSpec="1"' in asked[-1]
    assert s.build.stats == POB  # campaign, waystone and progression read these


def test_a_build_on_its_own_tree_keeps_the_saved_numbers(tmp_path):
    snap = make_store(tmp_path, level=90, outputs=lambda b: dict(POB),
                      active=lambda: True).snapshot()
    assert snap["build"]["stats"]["CombinedDPS"] == SAVED["CombinedDPS"]
    assert snap["stats_note"] == "" and snap["skill_split"]["total"] == 35532


def test_the_level_moving_on_drops_the_last_trees_numbers(tmp_path):
    level = {"n": 21}
    table = {"doc": dict(POB)}
    s = make_store(tmp_path, outputs=lambda b: table["doc"], active=lambda: True)
    s.level_of = lambda: level["n"]
    s.snapshot()
    assert s.build.stats == POB
    level["n"], table["doc"] = 22, None
    s.sync()
    assert s.build.stats == POB  # the same tree: PoB's numbers still fit it
    level["n"] = 40
    assert s.sync() == "spec" and s.build.stats == {}


def test_core_shows_pob_outputs_and_refreshes_the_campaign_facts(tmp_path):
    class Calc:
        def __call__(self, build, swaps):
            return {"dps": 1.0, "ehp": 1.0}

        def raw(self, build, keys):
            assert {"FullDPS", "TotalEHP", "Life", "FireResist"} <= set(keys)
            return dict(POB)

    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    core = Core(runtime=tmp_path / "rt", log_path=str(log), poll_s=0.05)
    core.tc_calc = Calc()
    try:
        core.pob_outputs._sync = True
        core.state.apply(lvl("Sable", 21))
        core.tick_build()
        core.builds.load_code(codec.encode(saved_xml()))
        assert core.builds.build.stats == POB
        assert core.state.campaign_facts["res"]["fire"] == 12
    finally:
        core.close()


# -- B. both sides of a comparison are raised alike

class Bridge:
    """A bridge double that logs its commands; `gain`: how many equipped
    items raise_gear_quality changes."""

    def __init__(self, gain=1):
        self.log, self.gain = [], gain

    def load_build(self, xml):
        self.log.append("load")

    def raise_gear_quality(self):
        self.log.append("raise")
        return self.gain

    def set_item(self, text, slot=None):
        self.log.append("set " + slot)

    def outputs(self, keys=None):
        self.log.append("outputs")
        return {"TotalDPS": 1.0, "TotalEHP": 2.0}


def gear_build():
    return model.Build(raw_xml="<x/>", gear={"Belt": model.Item(id=1, text="Belt")})


def test_a_comparison_raises_the_worn_gear_before_the_swap():
    b = Bridge()
    calc = calcwire.make_calc(lambda: b)
    calc(gear_build(), {})
    calc(gear_build(), {"Belt": "New Belt"})
    assert b.log == ["load", "raise", "outputs", "load", "raise", "set Belt", "outputs"]


def test_the_build_views_own_numbers_stay_as_the_build_is():
    b = Bridge()
    calc = calcwire.make_calc(lambda: b)
    calc.raw(gear_build(), ["Life"])
    calc(gear_build(), {})          # the loaded build is raised in place
    calc.raw(gear_build(), ["Life"])  # and loaded again as it is
    assert b.log == ["load", "outputs", "raise", "outputs", "load", "outputs"]


def test_gear_already_at_full_quality_costs_no_reload():
    b = Bridge(gain=0)
    calc = calcwire.make_calc(lambda: b)
    calc(gear_build(), {})
    calc.raw(gear_build(), ["Life"])
    calc(gear_build(), {})
    assert b.log == ["load", "raise", "outputs", "outputs", "outputs"]


def test_a_composed_xml_without_gear_is_scored_as_written():
    class Xml:  # kindler._Xml: raw_xml only
        raw_xml = "<x/>"

    b = Bridge()
    calcwire.make_calc(lambda: b)(Xml(), {})
    assert b.log == ["load", "outputs"]


try:
    _SRC = bridge.component_paths()["pob_src"]
except (OSError, ValueError, KeyError):
    _SRC = None


@pytest.mark.skipif(_SRC is None or not (_SRC / "Classes" / "Item.lua").is_file(),
                    reason="pinned PoB checkout absent (setup.ps1 -TcCalc)")
@pytest.mark.parametrize("rel,pattern", [
    ("Classes/Item.lua", r"elseif not self\.uniqueID and not self\.corrupted and not "
                         r"self\.mirrored and .*self\.quality < self\.base\.quality then"),
    ("Classes/Item.lua", r"function ItemClass:BuildModList\("),
    ("Classes/ItemsTab.lua", r"function ItemsTabClass:AddItem\("),
    ("Classes/ItemsTab.lua", r"itemSet\[slotName\]\.selItemId = "),
])
def test_pinned_pob_keeps_the_quality_rule_the_bridge_uses(rel, pattern):
    text = (_SRC / rel).read_text(encoding="utf-8", errors="replace")
    assert re.search(pattern, text), f"PoB drift: {rel} no longer has {pattern}"


# -- live: PoB itself

LOW = "Level 1-30"


def ref_xml():
    return reference()[1]


def two_spec_xml():
    """The reference export with a 20-node "Level 1-30" spec added
    (constructed; real exports title specs like this, research 0064)."""
    xml = ref_xml()
    spec = re.search(r"<Spec .*?</Spec>", xml, re.S)[0]
    low = re.sub(r'nodes="([^"]*)"',
                 lambda m: 'nodes="%s"' % ",".join(m[1].split(",")[:20]), spec)
    low = re.sub(r' title="[^"]*"', "", low).replace("<Spec ", f'<Spec title="{LOW}" ', 1)
    return xml.replace(spec, spec + low, 1)


def quality(xml, line):
    """The build with every item's Quality line replaced by `line`."""
    out, n = re.subn(r"\nQuality: \d+(?=\n)", "\n" + line if line else "", xml)
    assert n
    return out


@LIVE_CALC
@LIVE_REF
@pytest.mark.slow
def test_live_followed_build_shows_pobs_numbers(warm_bridge, tmp_path):
    calc = calcwire.make_calc(lambda: warm_bridge)
    s = store.BuildStore(tmp_path / "build" / "last-code.txt")
    s.level_of = lambda: 21
    s.calc_outputs = lambda b: calc.raw(b, health.VIEW_KEYS)
    s.calc_active = lambda: True
    s.load_code(codec.encode(two_spec_xml()))
    saved = model.parse(two_spec_xml()).stats
    snap = s.snapshot()
    assert snap["build"]["tree"]["title"] == LOW
    got = snap["build"]["stats"]
    assert got["FullDPS"] < saved["FullDPS"] / 5
    assert got["TotalEHP"] < saved["TotalEHP"] / 3
    assert got["Life"] < saved["Life"] / 2
    # every number the views read from a saved build is there for this one
    # too, except PoB's per-hand accuracy (kept in its per-hand tables)
    missing = {k for k in health.VIEW_KEYS if k in saved and k not in got}
    assert missing <= {"MainHandAccuracy", "OffHandAccuracy"}


@LIVE_CALC
@LIVE_REF
@pytest.mark.slow
@pytest.mark.parametrize("line,part", [
    ("Quality: 0", 0), ("Quality: 0", 1), ("Quality: 0", 2), ("", None), ("Quality: 27", None),
    ("Quality: 0\nCorrupted", None), ("Quality: 0\nMirrored", None)])
def test_live_an_identical_item_changes_nothing_in_any_slot(warm_bridge, line, part):
    build = model.parse(quality(ref_xml(), line))
    calc = calcwire.make_calc(lambda: warm_bridge)
    base = delta.outputs(calc, build)
    moved = {}
    # every slot at quality 0 (the reported case), a third of them per case
    # (TEST-SLOW-BUDGET); the other rules on the two items whose numbers
    # quality moves most
    slots = ("Weapon 1", "Body Armour") if part is None else sorted(build.gear)[part::3]
    assert len(build.gear) >= 14
    for slot in slots:
        worn = build.gear[slot]
        text = re.sub(r"(?m)^Unique ID:.*\n", "", worn.text)  # the game's copy has none
        d = delta.item_delta(calc, build, slot, text, base=base)
        if d["dps"]["delta"] or d["ehp"]["delta"]:
            moved[slot] = (d["dps"]["pct"], d["ehp"]["pct"])
    assert moved == {}


@LIVE_CALC
@LIVE_REF
@pytest.mark.slow
def test_live_quality_rule_keeps_its_purpose(warm_bridge):
    """A found bow with no quality is judged as it can be, not marked down
    against a finished worn one; a bow that cannot be improved is."""
    calc = calcwire.make_calc(lambda: warm_bridge)
    full, none = model.parse(ref_xml()), model.parse(quality(ref_xml(), "Quality: 0"))
    slot = "Weapon 1"
    low = none.gear[slot].text
    stuck = low.replace("\nQuality: 0", "\nQuality: 0\nCorrupted", 1)
    over = low.replace("\nQuality: 0", "\nQuality: 27", 1)

    def dps(build, *texts):
        base = delta.outputs(calc, build)
        return [delta.item_delta(calc, build, slot, t, base=base)["dps"]["pct"] for t in texts]

    same, marked_down, better = dps(full, low, stuck, over)
    assert same == 0
    assert marked_down < -1 < 1 < better
    # the worn bow's own quality 0 is raised too, so the answers agree
    assert dps(none, stuck, over) == pytest.approx([marked_down, better], abs=0.01)
