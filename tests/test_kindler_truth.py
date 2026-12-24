"""KINDLER-TRUTH (decision 0081 amendment 2026-12-23): Kindler scores a
stage as Path of Building would for a character of that stage, and names no
gem before a gem of that level exists for it.

- the composed Spec names the tree the authored routes are on, and that
  tree is the pinned PoB checkout's newest one, with every route node under
  the same name and on the same links as the cached export;
- gem levels, the act's resistance penalty and the quest rewards come from
  constants that match the pinned checkout's own data;
- a scored result names the gear it assumes;
- the authored gems fit the cached gems export's crafting_level.

The checkout and the caches are optional: a missing one skips its test. PoB
files are read as text, never run; nothing is fetched.
"""

import json
import re
import xml.etree.ElementTree as ET

import pytest

from server.al import acts, paths
from server.al.theorycraft import archetypes, datacredit, kindler, pobtext, treedata

TABLE = archetypes.load(archetypes.PATH)
STAGES = [(t, st) for t in TABLE["templates"] for st in t["stages"]]


def _cached(name):
    path = datacredit.cache_dir() / name
    if not path.is_file():
        pytest.skip(f"no cached {name}")
    return json.loads(path.read_text(encoding="utf-8"))


def _pob(rel):
    pins = json.loads(paths.tc_pins_file().read_text(encoding="ascii"))
    root = pobtext.checkout_root(pins)
    path = root / "src" / rel if root else None
    if path is None or not path.is_file():
        pytest.skip("no pinned PoB checkout (optional calc component)")
    return path.read_text(encoding="utf-8")


def _where(t, st):
    return f"{t['id']} {st['id']}"


# --- the tree version ---------------------------------------------------

def test_the_composed_spec_names_the_tree_version():
    t = archetypes.resolve(TABLE)["templates"][0]
    root = ET.fromstring(kindler.compose_xml(t, 0, 0, (0, "Warrior1")))
    assert root.find("Tree/Spec").get("treeVersion") == kindler.TREE_VERSION


def test_the_tree_version_is_the_pinned_pobs_newest():
    """A PoB pin with a newer tree fails here until the routes are checked
    against it and TREE_VERSION moves."""
    listed = re.search(r"treeVersionList\s*=\s*\{([^}]*)\}", _pob("GameVersions.lua"))
    assert re.findall(r'"([0-9_]+)"', listed.group(1))[-1] == kindler.TREE_VERSION


def _pob_nodes(text):
    """{node id: (name, {linked ids})} of PoB's tree.lua, read by indent."""
    out = {}
    for m in re.finditer(r"^\t\t\[(\d+)\]=\{\n(.*?)^\t\t\}", text, re.S | re.M):
        body = m.group(2)
        name = re.search(r'^\t\t\tname="([^"]*)"', body, re.M)
        links = re.search(r"^\t\t\tconnections=\{\n(.*?)^\t\t\t\}", body, re.S | re.M)
        ids = re.findall(r"^\t+id=(\d+)", links.group(1), re.M) if links else ()
        out[int(m.group(1))] = (name.group(1) if name else None, {int(i) for i in ids})
    return out


def test_every_route_node_is_the_same_on_the_scored_tree():
    """The routes are authored on the cached export and scored on PoB's
    TREE_VERSION: each node keeps its name, and each link the export has
    between two route nodes is one PoB has too."""
    path = treedata.default_path()
    if not path.is_file():
        pytest.skip("no cached tree export")
    export = archetypes.tree_graph(json.loads(path.read_bytes()))
    raw = json.loads(path.read_bytes())["nodes"]
    pob = _pob_nodes(_pob(f"TreeData/{kindler.TREE_VERSION}/tree.lua"))
    assert len(pob) > 1000
    for t in TABLE["templates"]:
        nodes = {n for st in t["stages"] for n in st["passives"]}
        nodes |= {n for st in t["stages"] if st["ascendancy"] for n in st["ascendancy"]["nodes"]}
        for n in nodes:
            assert n in pob, f"{t['id']}: node {n} is not on tree {kindler.TREE_VERSION}"
            # the export marks keywords ([Jewel], [Critical|Critical Hit])
            name = re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", raw[str(n)]["name"])
            assert pob[n][0] == name, (t["id"], n)
            for other in export.adj.get(n, set()) & nodes:
                assert other in pob[n][1] or n in pob[other][1], (t["id"], n, other)


# --- gem levels ---------------------------------------------------------

@pytest.mark.parametrize("level,want", [
    (1, 1), (2, 1), (3, 2), (15, 5), (31, 9), (45, 11), (53, 13), (56, 13), (70, 16),
    (90, 20), (100, 20)])
def test_gem_level_a_character_can_use(level, want):
    assert kindler.gem_level_at(level) == want


def test_the_gem_level_rule_is_pobs_level_requirement():
    for rel, skill in (("Data/Skills/act_int.lua", "SparkPlayer"),
                       ("Data/Skills/act_dex.lua", "LightningArrowPlayer"),
                       ("Data/Skills/act_str.lua", "BoneshatterPlayer")):
        text = _pob(rel)
        start = text.index(f'skills["{skill}"]')
        needs = re.findall(r"^\t+\[(\d+)\] = \{.*?levelRequirement = (\d+)",
                           text[start:start + 60000], re.M)[:20]
        assert [int(n) for n, _r in needs] == list(range(1, 21)), skill
        assert tuple(int(r) for _n, r in needs) == kindler.GEM_LEVEL_NEEDS, skill


def test_authored_skill_gem_levels_follow_the_rule_and_reach_the_xml():
    view = archetypes.resolve(TABLE)["templates"]
    for t in view:
        for i, st in enumerate(t["stages"]):
            want = kindler.gem_level_at(st["level"])
            root = ET.fromstring(kindler.compose_xml(t, i, 0, (0, "x")))
            for sk in root.find("Skills/SkillSet"):
                active, *supports = [g.get("level") for g in sk.findall("Gem")]
                assert active == str(want), _where(t, st)
                assert set(supports) <= {"1"}, _where(t, st)


# --- the act's settings -------------------------------------------------

def _stage(level, **trigger):
    return {"level": level, "trigger": trigger or {"kind": "area_level", "min": level,
                                                    "max": level}}


@pytest.mark.parametrize("stage,act,penalty", [
    (_stage(3, kind="zone", zone="G1_1"), 1, 0),
    (_stage(15, kind="act", act=1), 1, 0),
    (_stage(31, kind="act", act=2), 2, -10),
    (_stage(45, kind="act", act=3), 3, -20),
    (_stage(53, kind="act", act=4), 4, -30),
    (_stage(56), 5, -40), (_stage(61), 6, -50), (_stage(65), 7, -60), (_stage(90), 7, -60)])
def test_the_resistance_penalty_is_the_stages_act(stage, act, penalty):
    assert kindler.stage_act(stage) == act
    assert kindler.config_inputs(stage)[0] == ("resistancePenalty", penalty)


def test_quest_rewards_count_from_their_area_level():
    def on(stage):
        return [n for n, v in kindler.config_inputs(stage)[1:] if v]
    assert on(_stage(3, kind="zone", zone="G1_1")) == []
    assert len(on(_stage(15, kind="act", act=1))) == 3
    assert len(on(_stage(31, kind="act", act=2))) == 4
    assert on(_stage(90)) == [n for n, _lv in kindler.QUEST_REWARDS]


def test_the_config_is_written_for_pob_and_names_every_default():
    t = archetypes.resolve(TABLE)["templates"][0]
    cfg = ET.fromstring(kindler.compose_xml(t, 1, 0, (0, "x"))).find("Config")
    got = {i.get("name"): i.get("number") or i.get("boolean")
           for i in cfg.find("ConfigSet").findall("Input")}
    assert got["resistancePenalty"] == "0"
    assert got["questAct 1ClearfellBeira"] == "true"
    assert got["questAct 3Azak BogIgnagduk"] == "false"
    assert len(got) == 1 + len(kindler.QUEST_REWARDS)


def test_the_act_settings_match_the_pinned_pob():
    line = next(x for x in _pob("Modules/ConfigOptions.lua").splitlines()
                if 'var = "resistancePenalty"' in x)
    assert tuple(int(v) for v in re.findall(r"\{val=(-?\d+),", line)) == kindler.ACT_PENALTIES
    rewards = []
    for body in re.findall(r"^\t\{\n(.*?)^\t\}", _pob("Data/QuestRewards.lua"), re.S | re.M):
        f = dict(re.findall(r'^\t\t\["(\w+)"\] = "?(.*?)"?,?$', body, re.M))
        if f["useConfig"] == "true" and "Stat" in f:
            rewards.append(("quest" + f["Description"] + f["Area"] + f.get("Info", ""),
                            int(f["AreaLevel"])))
    assert sorted(rewards) == sorted(kindler.QUEST_REWARDS)


def test_the_act_starts_match_the_cached_world_areas():
    starts = {}
    for aid, row in _cached(acts.FILE_NAME).items():
        m = re.match(r"^G([1-6])_", aid)
        if m and not row["is_town"]:
            starts.setdefault(int(m.group(1)), []).append(row["area_level"])
    low = {act: min(v) for act, v in starts.items()}
    # the export's lowest level counts scenes at level 1, so an act starts
    # where the act before it ends
    top = {act: max(v) for act, v in starts.items()}
    assert low[1] == kindler.ACT_STARTS[0]
    for act in range(2, 7):
        assert abs(kindler.ACT_STARTS[act - 1] - top[act - 1]) <= 2, act
        assert kindler.ACT_STARTS[act - 1] in starts[act], act


# --- the gear a result assumes ------------------------------------------

def test_a_scored_result_names_the_gear_it_assumes():
    cand = {"template": {"id": "t", "label": "Hammer", "stages": [
        {"id": "s", "label": "S", "skills": [{"gem": {"name": "G"}}]}],
        "weapon": {"name": "Wooden Club", "checked": True}},
            "variant": 0, "stage": 0, "skill": "G"}
    assert kindler._entry(cand)["label"] == "Hammer"
    assert kindler._entry(cand, {"dps": 1.0, "ehp": 2.0})["label"] == (
        "Hammer (S, Wooden Club, no other gear)")
    for weapon in (None, {"name": "Glass Mallet", "checked": False}):
        cand["template"]["weapon"] = weapon
        assert kindler._entry(cand, {"dps": 1.0, "ehp": 2.0})["label"] == "Hammer (S, no gear)"
    summ = {"template": "t", "stage": "s", "scored": True}
    assert kindler.from_summary(summ, [cand["template"]])["best"]["label"] == "Hammer (S, no gear)"
    summ["stage"] = "gone"
    assert kindler.from_summary(summ, [cand["template"]])["best"]["label"] == "Hammer (no gear)"
    summ["scored"] = False
    assert kindler.from_summary(summ, [cand["template"]])["best"]["label"] == "Hammer"


# --- gems the player can have -------------------------------------------

def _in_use(st):
    return [(s["name"], False) for s in st["skills"]] + [
        (n, True) for s in st["skills"] for n in s["supports"]]


def _crafting():
    out = {}
    for row in _cached("gems.json").values():
        base = row.get("base_item") or {}
        level = row.get("crafting_level")
        if base.get("display_name") and level:
            out[base["display_name"]] = level
    return out


def test_no_skill_gem_is_planned_below_its_crafting_level():
    """crafting_level is the lowest uncut gem level that makes the gem; a
    gem with none (a weapon's own attack, a sceptre's minion) is never one
    a player picks from an uncut gem."""
    crafting = _crafting()
    for t, st in STAGES:
        for name, support in _in_use(st):
            assert name in crafting, f"{_where(t, st)}: {name} cannot be cut"
            if not support:
                assert crafting[name] <= kindler.gem_level_at(st["level"]), (_where(t, st), name)


def test_no_support_is_planned_before_its_tiers_uncut_gem_level():
    """AshLight's planning rule, not a claim about drops: a support waits
    for the stage whose level reaches the item level the cached base_items
    gives the uncut support gem of its tier."""
    tier = {}
    for row in _cached("base_items.json").values():
        m = re.match(r"^Uncut Support Gem \(Level (\d+)\)$", row.get("name") or "")
        if m:
            tier[int(m.group(1))] = row["drop_level"]
    assert tier, "no uncut support gems in the export"
    crafting = _crafting()
    for t, st in STAGES:
        for name, support in _in_use(st):
            if support:
                assert tier[crafting[name]] <= st["level"], (_where(t, st), name)


def test_the_first_two_trials_are_in_the_acts_that_have_them():
    for t in TABLE["templates"]:
        trials = {st["id"]: st["ascendancy"]["trial"] for st in t["stages"] if st["ascendancy"]}
        assert (trials["act2"], trials["act3"]) == (1, 2), t["id"]
    areas = _cached(acts.FILE_NAME)
    assert areas["G2_13"]["name"] == "Trial of the Sekhemas"
    assert areas["G3_10"]["name"] == "The Trial of Chaos"
