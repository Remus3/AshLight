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

import hashlib
import json
import re
import types
import xml.etree.ElementTree as ET

import pytest

from server.al import acts, paths
from server.al.plug import kindler as plug
from server.al.theorycraft import (archetypes, attrpick, datacredit, gemadvice, gemdetail,
                                   genstore, kindler, kindlerplan, pobtext, treedata)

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


TABLE_STAGE = {_where(t, st): st for t, st in STAGES}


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

def _cand(weapon):
    stages = [{"id": "s", "label": "Act 2", "level": 31, "skills": [
        {"gem": {"name": "Slam"}}, {"gem": {"name": "Quake"}}]}]
    return {"template": {"id": "t", "label": "Slams and more", "class": "Warrior",
                         "stages": stages, "weapon": weapon},
            "variant": 1, "stage": 0, "skill": "Quake"}


def test_a_scored_result_names_what_was_scored():
    """The class, the one skill scored, the stage with its level and the
    gear: never a skill the scored stage lacks."""
    cand = _cand({"name": "Wooden Club", "checked": True})
    assert kindler._entry(cand)["label"] == "Slams and more"
    assert kindler._entry(cand, {"dps": 1.0, "ehp": 2.0})["label"] == (
        "Warrior Quake (Act 2, level 31, Wooden Club only)")
    for weapon in (None, {"name": "Glass Mallet", "checked": False}):
        assert kindler._entry(_cand(weapon), {"dps": 1.0, "ehp": 2.0})["label"] == (
            "Warrior Quake (Act 2, level 31, no gear)")


def _summ(**over):
    return dict({"template": "t", "at": 5, "stage": "s", "variant": 1, "scored": True,
                 "partial": False, "dps": 999.0, "ehp": 888.0, "stale": False, "key": "",
                 "rules": genstore.SCORE_RULES}, **over)


def _restored(**over):
    return kindler.from_summary(_summ(**over), [_cand(None)["template"]])["best"]["label"]


def test_a_restored_result_is_named_like_a_new_one():
    assert _restored() == "Warrior Quake (Act 2, level 31, no gear)"
    for over in ({"stage": "gone"}, {"variant": 5}, {"scored": False}):
        assert _restored(**over) == "Slams and more", over


def test_a_score_from_older_rules_shows_no_numbers(tmp_path):
    """A score v0.10.0 stored has no rules mark: the view holds no number
    and says so, the plan keeps its template, the file keeps the old
    fields, and a new Generate's summary counts as current."""
    old = _summ()
    del old["rules"]
    path = tmp_path / "gen_builds.json"
    tab = {"id": "k1", "label": "", "class": "", "league": "", "toggles": {}, "template": "",
           "follow": True, "candidates": 1}
    path.write_text(json.dumps({"schema": genstore.SCHEMA, "shown": "k1", "next": 4, "tabs": [
        dict(tab, result=old), dict(tab, id="k2", result=_summ(rules=genstore.SCORE_RULES - 1)),
        dict(tab, id="k3", result=_summ())]}), encoding="ascii")
    store = genstore.GenStore(path)
    one, two, new = [t["result"] for t in store.view()["tabs"]]
    for res in (one, two):
        assert res["outdated"] is True and res["scored"] is False
        assert res["dps"] is None and res["ehp"] is None and res["template"] == "t"
    assert "outdated" not in new and new["dps"] == 999.0
    assert store.tab("k1")["result"]["dps"] == 999.0  # the stored fields stay
    for res in (one, store.tab("k1")["result"]):
        doc = kindler.from_summary(res, [_cand(None)["template"]])
        assert doc["best"]["label"] == "Slams and more" and doc["best"]["stage"] == "s"
    doc = {"best": dict(kindler._entry(_cand(None), {"dps": 1.0, "ehp": 2.0})),
           "scored": True, "partial": False, "key": "a" * 64}
    store.set_result("k1", kindler.summary(doc, 7), 1)
    # an export leaves the mark out: v0.10.0 refuses a field it does not
    # know, and an imported score reads as old
    block = store.export_block()
    assert all("rules" not in t["result"] for t in block["tabs"])
    store.import_tabs(genstore.check_block(block)["tabs"])
    assert store.view()["tabs"][-1]["result"]["outdated"] is True
    assert "outdated" not in store.view()["tabs"][0]["result"]


def test_changed_scoring_needs_a_new_rules_number():
    """Stored scores are told apart by genstore.SCORE_RULES. When this
    digest changes, a stored score no longer matches a new one: raise
    SCORE_RULES and update the digest."""
    keep = [[t["id"], t["class"], t["ascendancy"], t["weapon"],
             [[s["id"], s["trigger"], s["level"], s["skills"], s["gem_levels"],
               sorted(s["passives"]), s["ascendancy"]] for s in t["stages"]]]
            for t in TABLE["templates"]]
    doc = [keep, kindler.TREE_VERSION, kindler.GEM_LEVEL_NEEDS, kindler.ACT_STARTS,
           kindler.ACT_PENALTIES, kindler.QUEST_REWARDS, sorted(kindler.OVERLAP_SKILLS)]
    digest = hashlib.sha256(json.dumps(doc, sort_keys=True).encode("ascii")).hexdigest()[:16]
    assert (genstore.SCORE_RULES, digest) == (3, "568dc0f5a2cbf231")


# --- the Spirit a stage has ----------------------------------------------

def test_the_planned_minions_fit_the_spirit_of_the_stage():
    """Base cost only (the live test asks PoB with the supports): a
    sceptre's own 100 Spirit and the Spirit quest rewards of the stage."""
    bases = _cached("base_items.json")
    look = gemdetail.GemDetails(datacredit.cache_dir() / gemdetail.DIR_NAME).lookup
    if look(gemdetail.key("Skeletal Sniper"), 1) is None:
        pytest.skip("no cached gem details")
    rewards = {"questAct 1FreythornKing In The Mists": 30, "questAct 3Azak BogIgnagduk": 30,
               "questInterlude 3Kriar VillageLythara": 40}
    sceptres = {b["name"] for b in bases.values() if b.get("item_class") == "Sceptre"}
    for t, st in STAGES:
        have = 100 if t["weapon"] in sceptres else 0
        have += sum(rewards.get(n, 0) for n, on in kindler.config_inputs(st)[1:] if on)
        cost = sum((look(gemdetail.key(s["name"]), st["gem_levels"][s["name"]]) or {})
                   .get("spirit") or 0 for s in st["skills"])
        assert cost <= have, (_where(t, st), cost, have)


def test_generate_scores_the_stage_play_shows(tmp_path):
    """The core's engine reads the player's place, not the level alone."""
    core = types.SimpleNamespace(gen_builds=genstore.GenStore(tmp_path / "gen_builds.json"),
                                 state=types.SimpleNamespace(area_id="G2_1", area_level=17,
                                                             level=14))
    plug.attach(core)
    tab = core.gen_builds.add(cls="Sorceress")
    _state, doc = core.kindler.generate(tab, wait=True)  # calc off: no number
    assert doc["best"]["stage"] == "act2"


# --- when a gem becomes usable -------------------------------------------

def _plan_rows(known):
    view = archetypes.resolve(TABLE)["templates"]
    ranger = next(t for t in view if t["id"] == "ranger_lightning_arrow")
    plan = plug._with_levels(kindlerplan.build_plan(ranger), known)
    return [g for st in plan["stages"] for g in st["gems"]]


def test_the_plan_card_says_when_a_gem_becomes_usable():
    """Known without the calc component: the cached export's crafting_level
    on the sourced curve. A support has no level in that data."""
    _cached("gems.json")
    known = plug._known_levels(gemadvice.index(archetypes.gems_path()), None)
    rows = {g["name"]: g for g in _plan_rows(known)}
    assert (rows["Rain of Arrows"]["level"], rows["Rain of Arrows"]["checked"]) == (31, True)
    assert rows["Tornado Shot"]["level"] == 41
    assert rows["Elemental Penetration"]["level"] is None
    for none in (None, {}):
        assert all(g["level"] is None for g in _plan_rows(none))


def test_a_gem_level_the_calc_data_disputes_is_left_out():
    row = {"name": "Slam", "kind": "skill", "tier": 5, "inferred": False}
    table = {"a": row, "b": dict(row, name="Echo", kind="support"),
             "c": dict(row, name="Quake", tier=None), "d": dict(row, name="Roar", inferred=True)}
    # "inferred" is about which uncut gem makes it (skill or spirit), not
    # about the level: the tier is the export's own
    assert plug._known_levels(table, None) == {
        "slam": {"name": "Slam", "level": 14}, "roar": {"name": "Roar", "level": 14}}
    for level, said in ((14, True), (18, False)):
        index = {"slam": {"name": "Slam", "level": level}}
        assert ("slam" in plug._known_levels(table, index)) is said
    assert plug._known_levels(None, None) == {}


def test_the_cached_gem_levels_agree_with_the_calc_component():
    _cached("gems.json")
    pins = json.loads(paths.tc_pins_file().read_text(encoding="ascii"))
    curve = pobtext.load_level_curve(pobtext.checkout_root(pins), pins)
    if not curve:
        pytest.skip("no pinned Path of Building checkout")
    table = gemadvice.index(archetypes.gems_path())
    index = {r["name"].lower(): {"name": r["name"], "level": r["need"]}
             for r in gemadvice.with_levels(table, curve).values()
             if r["need"] is not None}
    known = plug._known_levels(table, None)
    assert known["skeletal arsonist"]["level"] == 6
    assert known["skeletal frost mage"]["level"] == 14
    assert known == {k: index[k] for k in known}


# --- what the plan needs that it does not hold ----------------------------

def _attribute_need(t, st, weights, raw):
    """Attribute points the stage's gems ask for beyond the class and the
    route: PoB's own requirement formula, +5 per support; needs (points
    short / 5, Attribute nodes taken)."""
    names = ("strength", "dexterity", "intelligence")
    have = [15 if n == {"Warrior": "strength", "Ranger": "dexterity"}.get(
        t["class"], "intelligence") else 7 for n in names]
    taken, nodes = 0, list(st["passives"])
    if st["kind"] != archetypes.ENDGAME:
        upto = t["stages"][:t["stages"].index(st) + 1]
        nodes = [n for x in upto for n in x["passives"]]
    for n in nodes:
        if raw[str(n)]["name"] == "Attribute":
            taken += 1
        for line in raw[str(n)].get("stats", []):
            for i, name in enumerate(names):
                hit = re.search(r"\+(\d+) to .*(%s|all .*Attributes)" % name.capitalize(), line)
                have[i] += int(hit[1]) if hit else 0
    short = 0
    for i, name in enumerate(names):
        need = 0
        for sk in st["skills"]:
            level = kindler.GEM_LEVEL_NEEDS[st["gem_levels"][sk["name"]] - 1]
            w = weights[sk["name"]][name]
            need = max(need, int((5 + (level - 3) * 1.7) * (w / 100) ** 0.9 + 0.5) + 4 if w else 0)
        need = max(need, 5 * sum(weights[x][name] > 0 for sk in st["skills"]
                                 for x in sk["supports"]))
        short += -(-max(0, need - have[i]) // 5)
    return short, taken


def test_a_stage_short_of_attributes_says_so():
    """The authored attributes_short mark sits on exactly the stages whose
    gems ask for more than the route can give."""
    if not treedata.default_path().is_file():
        pytest.skip("no cached tree export")
    weights = {}
    for row in _cached("gems.json").values():
        name = (row.get("base_item") or {}).get("display_name")
        if name and row.get("crafting_level"):
            weights.setdefault(name, row["requirement_weights"])
    raw = json.loads(treedata.default_path().read_bytes())["nodes"]
    want = set()
    for t, st in STAGES:
        short, taken = _attribute_need(t, st, weights, raw)
        if short > taken:
            want.add(_where(t, st))
    assert {_where(t, st) for t, st in STAGES if st["attributes_short"]} == want
    assert "witch_skeletons act2" in want and "witch_skeletons act1" not in want
    plan = kindlerplan.build_plan(archetypes.resolve(TABLE)["templates"][0])
    assert plan["stages"][0]["attributes_short"] is False


def test_the_requirement_formula_is_the_pinned_pobs():
    """KINDLER-ATTRIBUTE-PICK: attrpick holds Path of Building's own gem
    requirement formula and its 5 per support gem."""
    text = _pob("Modules/CalcTools.lua")
    start = text.index("function calcLib.getGemStatRequirement(level, multi, isSupport)")
    body = " ".join(text[start:text.index("\nend\n", start)].split())
    assert "round( ( 5 + ( level - 3 ) * 1.7 ) * ( multi / 100 ) ^ 0.9 ) + 4" in body
    assert "return req < 8 and 0 or req" in body
    assert f"(reqSource[attr]/{attrpick.SUPPORT_NEED})" in _pob("Modules/CalcPerform.lua")
    assert [attrpick.gem_need(lv, 100) for lv in (0, 3, 6, 31, 90)] == [0, 9, 14, 57, 157]
    assert attrpick.gem_need(90, 0) == 0


def test_the_real_plans_name_only_attributes_their_gems_ask_for():
    """On the cached exports every requirement is known, every gem a stage
    picks up is one it uses (so none is left uncounted), and a stage still
    short after its picks is one marked attributes_short."""
    _cached("gems.json"), _cached("base_items.json")
    inputs = kindler.Sources().inputs()
    if inputs["tree"] is None:
        pytest.skip("no cached tree export")
    for t in inputs["view"]["templates"]:
        asked = {attrpick.ATTRS[i] for st in t["stages"] for sk in st["skills"]
                 for g in [sk["gem"]] + sk["supports"] for i, w in enumerate(g["weights"]) if w}
        plan = kindlerplan.build_plan(t, tree=inputs["tree"])
        for st, raw in zip(plan["stages"], t["stages"]):
            where = _where(t, raw)
            assert st["attribute_need"] in (attrpick.MET, attrpick.SHORT), where
            assert st["attribute_need"] == attrpick.MET or st["attributes_short"], where
            named = {n["attribute"] for n in st["passives"] if "attribute" in n}
            assert named <= asked, where
            assert {n["name"] for n in st["passives"] if "attribute" in n} <= {"Attribute"}
            used = {name for name, _support in _in_use(TABLE_STAGE[where])}
            assert {g["name"] for g in st["gems"] if g["action"] != "drop"} <= used, where


def test_the_plan_names_the_sceptre_its_minions_need():
    bases = archetypes.load_bases(archetypes.bases_path())
    if not bases:
        pytest.skip("no cached base_items")
    for t in archetypes.resolve(TABLE, bases=bases)["templates"]:
        want = "Rattling Sceptre" if t["class"] == "Witch" else ""
        assert {st["spirit_weapon"] for st in kindlerplan.build_plan(t)["stages"]} == {want}


def test_the_plan_names_a_granted_skill_of_unknown_spirit_cost():
    for t in archetypes.resolve(TABLE)["templates"]:
        got = {st["id"]: st["spirit_unknown"] for st in kindlerplan.build_plan(t)["stages"]}
        early = ("first_zone", "act1")
        assert got == {i: "Demon Magus" if t["class"] == "Witch" and i not in early else ""
                       for i in got}
    if not treedata.default_path().is_file():
        pytest.skip("no cached tree export")
    raw = json.loads(treedata.default_path().read_bytes())["nodes"]
    for nid, skill in kindlerplan.SPIRIT_UNKNOWN.items():
        assert any("Grants Skill" in s and skill in s for s in raw[str(nid)]["stats"])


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
