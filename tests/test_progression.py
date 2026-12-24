"""PROGRESSION-VIEW (decision 0092): the Progression view model, its plug
and its words.

Invented demo data only (tests/progression_fixtures.py). Covers: the
tree export's drawing fields, positions and kinds, the node states from a
Kindler plan and from a PoB spec, the move on a level change (and the
"new" list), the TC-SPEC-FOLLOW adapter and its fallback, the fallback
with no tree export and with the calc off, the guide's point books (never
claimed taken), the next-up hook, the size bounds, the plug's tick (a
rebuild only on a change, the published summary) and its route, and the
exact word templates.
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import progression_fixtures as pf  # noqa: E402
from server.al import state as state_mod  # noqa: E402
from server.al.plug import progression as plug  # noqa: E402
from server.al.text import progression as words  # noqa: E402
from server.al.theorycraft import progression, treedata  # noqa: E402


@pytest.fixture(scope="module")
def tree():
    return pf.tree()


def kmodel(tree, level, stage=2, prev=None, **kw):
    plan = kw.pop("plan", None) or pf.plan(tree)
    return progression.build_model(tree=tree, level=level, area_id="G1_4", zone="Demo Woods",
                                   guide=pf.GUIDE, kindler={"plan": plan, "stage": stage,
                                                            "label": "Demo"}, prev=prev, **kw)


# --- the export's drawing fields ------------------------------------------------

def test_the_tree_export_keeps_positions_links_and_mastery(tree):
    n = tree.nodes[1001]
    assert n.x == pytest.approx(1950.0) and n.y == pytest.approx(0.0)
    assert 1002 in n.links and all(isinstance(i, int) for i in n.links)
    assert tree.nodes[9999].mastery is True and tree.nodes[1001].mastery is False
    # a start lists only "root" in its in list: no numeric link from it
    assert pf.START_ID not in tree.nodes[pf.START_ID].links
    # to_dict is unchanged (the drawing fields are not part of it)
    assert set(n.to_dict()) == {"id", "name", "stats", "ascendancy", "notable", "keystone",
                                "jewel_socket", "class_start"}


def test_the_export_arcs_attributes_and_hidden_links_are_read(tree):
    """TREE-INGAME-LOOK (research 0069): edges orbitX / orbitY give an arc
    centre per link pair; isGenericAttribute and hideConnection are kept."""
    assert tree.arcs[(1001, 1002)] == (0.0, 0.0)
    assert all(a < b for a, b in tree.arcs)
    attrs = [n for n in tree.nodes.values() if n.attribute]
    assert attrs and all(not (n.notable or n.keystone or n.jewel_socket) for n in attrs)
    assert tree.nodes[5011].hide_links is True and tree.nodes[5010].hide_links is False
    # malformed, root and centre-less entries give no arc, never an error
    t = treedata.parse({"nodes": {"1": {"skill": 1, "x": 0, "y": 0, "out": ["2"]},
                                  "2": {"skill": 2, "x": 5, "y": 0, "in": ["1"]}},
                        "edges": [{"from": "root", "to": 1, "orbitX": 0, "orbitY": 0},
                                  {"from": 1, "to": 2, "orbit": 0},
                                  {"from": 1, "to": 2, "orbitX": True, "orbitY": 0},
                                  "junk", {"from": 2, "to": 2, "orbitX": 1, "orbitY": 1}]})
    assert t.arcs == {}
    assert treedata.parse({"nodes": {}, "edges": "junk"}).arcs == {}


def test_the_view_sends_arcs_kinds_hub_and_frame(tree):
    """The main view's ring links carry their arc centre, Attribute nodes
    read "t", the hub circle runs through the class starts and the
    ascendancy view has a round frame holding every node inside its box;
    a hidden node's links are not sent."""
    m = kmodel(tree, 29, stage=2)
    v = m["tree"]
    rows = v["n"]
    arcs = [e for e in v["e"] if len(e) == 5]
    assert arcs and all(e[3:] == [0, 0] for e in arcs)
    for e in arcs:  # both ends sit on one ring around the centre
        assert tree.nodes[rows[e[0]][0]].links and             abs((rows[e[0]][1] ** 2 + rows[e[0]][2] ** 2) ** 0.5 -
                (rows[e[1]][1] ** 2 + rows[e[1]][2] ** 2) ** 0.5) < 2
    assert "t" in {r[3] for r in rows}
    for r in rows:
        if r[3] == "t":
            assert tree.nodes[r[0]].attribute
    assert v["hub"] == [0, 0, 1300]
    asc = m["asc"]
    cx, cy, r = asc["frame"]
    x0, y0, w, h = asc["box"]
    assert x0 <= cx - r and y0 <= cy - r and x0 + w >= cx + r and y0 + h >= cy + r
    for row in asc["n"]:
        assert (row[1] - cx) ** 2 + (row[2] - cy) ** 2 < r * r
    sent = {row[0]: i for i, row in enumerate(asc["n"])}
    if 5011 in sent:
        assert all(sent[5011] not in e[:2] for e in asc["e"])
    assert "hub" not in asc and "frame" not in v


def test_an_arc_centre_off_both_ends_is_a_straight_line():
    a = treedata.Node(id=1, x=100.0, y=0.0)
    b = treedata.Node(id=2, x=0.0, y=100.0)
    assert progression._arc(a, b, (0.0, 0.0)) == [0, 0]
    assert progression._arc(a, b, (0.0, 40.0)) is None   # the ends are not on one circle
    assert progression._arc(a, b, None) is None
    near = treedata.Node(id=3, x=0.4, y=0.0)
    assert progression._arc(near, near, (0.0, 0.0)) is None  # under one unit


def test_a_node_without_numbers_has_no_position():
    t = treedata.parse({"nodes": {"7": {"skill": 7, "x": "1", "y": True, "out": ["root", "8"]},
                                  "8": {"skill": 8, "x": 1.5, "y": -2}}})
    assert t.nodes[7].x is None and t.nodes[7].y is None and t.nodes[7].links == (8,)
    assert (t.nodes[8].x, t.nodes[8].y) == (1.5, -2.0)


# --- positions, kinds and states ------------------------------------------------

def test_the_view_sends_export_positions_and_own_kinds(tree):
    m = kmodel(tree, 29)
    rows = {r[0]: r for r in m["tree"]["n"]}
    n = tree.nodes[1001]
    assert rows[1001][1:3] == [round(n.x), round(n.y)]
    kinds = {r[3] for r in m["tree"]["n"]}
    assert kinds <= set(progression.KINDS) and {"s", "n", "c"} <= kinds
    assert 9999 not in rows  # a mastery is never drawn
    assert all(not tree.nodes[i].ascendancy for i in rows)
    # every edge joins two sent nodes, by index, with a state
    for e in m["tree"]["e"]:
        i, j, st = e[:3]
        assert 0 <= i < len(rows) and 0 <= j < len(rows) and st in progression.STATES
        assert len(e) in (3, 5)
    # names only for planned and notable nodes, at most two stat lines
    for k, v in m["tree"]["names"].items():
        assert 1 <= len(v) <= 1 + progression.MAX_STATS


def test_kindler_states_follow_the_level_budget(tree):
    plan = pf.plan(tree)
    order = [p["id"] for st in plan["stages"] for p in st["passives"]]
    m = kmodel(tree, 29, plan=plan)
    states = {r[0]: r[4] for r in m["tree"]["n"]}
    # level 29 has 28 points: the 28th is the one this level brings, so it
    # is due (LEVELUP-POINT); the 27 before it are planned
    assert [states[i] for i in order[:27]] == ["h"] * 27
    assert [states[i] for i in order[27:30]] == ["d"] * 3
    assert all(states[i] == "l" for i in order[30:])
    assert m["counts"] == {"have": 27, "due": 3, "later": 30, "asc_have": 0, "asc_due": 2}
    assert m["points"][0] == "Passives: 28 planned by level 29"
    # the budget line only repeats the planned count here: left out (PG-15)
    assert not any("not counting books" in p for p in m["points"])


def test_a_level_up_moves_the_due_nodes_and_lists_the_new_ones(tree):
    plan = pf.plan(tree)
    order = [p["id"] for st in plan["stages"] for p in st["passives"]]
    before = kmodel(tree, 29, plan=plan)
    after = kmodel(tree, 30, plan=plan, prev=before)
    assert before["key"] != after["key"]
    states = {r[0]: r[4] for r in after["tree"]["n"]}
    assert states[order[27]] == "h" and states[order[30]] == "d"
    assert after["new"] == [order[30]]
    # the first model of a core lists nothing as new (nothing to compare)
    assert before["new"] == []
    # an unchanged input gives the same key (the page reads nothing new)
    assert kmodel(tree, 30, plan=plan, prev=before)["key"] == after["key"]


def test_the_ascendancy_view_has_its_own_box_and_trial_states(tree):
    m = kmodel(tree, 29, stage=2)
    asc = m["asc"]
    assert asc["name"] == pf.ASC
    st = {r[0]: r[4] for r in asc["n"]}
    assert st[5001] == st[5002] == "d" and st[5003] == "l"
    assert {r[3] for r in asc["n"]} >= {"a"}
    assert asc["box"][0] < -19000  # framed on the ascendancy, apart from the main tree
    assert any(s["kind"] == "ascendancy" and s["text"].startswith("After ascendancy trial 1: ")
               for s in m["next"])
    # with follow off (no stage) nothing is planned or due, all later
    off = kmodel(tree, 29, stage=None)
    assert {r[4] for r in off["asc"]["n"] if r[0] in (5001, 5002, 5003, 5004)} == {"l"}


def test_no_level_means_nothing_planned_and_an_honest_line(tree):
    m = kmodel(tree, None)
    assert m["counts"]["have"] == 0 and m["counts"]["due"] == 0
    assert m["points"][0] == words.PASSIVES_NO_LEVEL.format(have=0)


# --- PoB source and the TC-SPEC-FOLLOW adapter ----------------------------------------

def test_a_pob_build_shows_its_active_spec_with_no_due_nodes(tree):
    b = pf.build(tree, 30, stats={"Spirit": 100, "SpiritUnreserved": 40},
                 weapon_sets={1: [1001, 1002], 2: [1003]})
    m = progression.build_model(build=b, tree=tree, level=30, area_id="G1_4",
                                zone="Demo Farm", guide=pf.GUIDE)
    assert m["source"] == "pob" and m["source_line"] == words.SOURCE_POB
    assert m["counts"]["have"] == 30 and m["counts"]["due"] == 0
    assert m["counts"]["asc_have"] == 2
    assert words.SPIRIT.format(spirit="100", free="40") in m["points"]
    assert words.WEAPON_SETS.format(one=2, two=1) in m["points"]
    # the gem row: the active gem with its two supports
    row = m["skills"][0]
    assert row["name"] == "Demo Strike" and [s["name"] for s in row["supports"]] == [
        "Demo Support 0", "Demo Support 1"]
    assert row["meta"] == "gem level 20, unchecked"
    assert row["with"] == "with Demo Support 0 (unchecked), Demo Support 1 (unchecked)"
    # the zone's bonus is Right now's line; the strip never repeats it
    assert m["next"] == []


@pytest.mark.parametrize("sets, line", [
    ({1: [1001, 1002], 2: [1003], 3: [1004, 1005, 1006]},
     "Weapon set points: 2 on set 1, 1 on set 2, 3 on set 3"),
    ({3: [1004]}, "Weapon set points: 0 on set 1, 0 on set 2, 1 on set 3"),
    # a build without a third set reads as before
    ({1: [1001, 1002], 2: [1003]}, "Weapon set points: 2 on set 1, 1 on set 2"),
    ({1: [1001]}, "Weapon set points: 1 on set 1, 0 on set 2"),
    (None, None),
])
def test_every_weapon_set_is_kept_and_counted(tree, sets, line):
    """TC-WEAPON-SET-3: PoB's WeaponSet3 nodes keep their set."""
    b = pf.build(tree, 30, weapon_sets=sets)
    assert b.active_spec.weapon_sets == {n: k for k, ids in (sets or {}).items()
                                         for n in ids}
    m = progression.build_model(build=b, tree=tree, level=30, area_id="G1_4",
                                zone="Demo Farm", guide=pf.GUIDE)
    assert [p for p in m["points"] if p.startswith("Weapon set")] == ([line] if line else [])


def test_pick_specs_falls_back_to_the_active_spec(tree):
    nodes = pf.path_from_start(tree, 40)
    b = pf.model.parse(pf.build_xml(tree, nodes, specs=[("Level 1-20", nodes[:15]),
                                                        ("Level 21-40", nodes[:30]),
                                                        ("Level 41-60", nodes)]))
    assert progression.pick_specs(b, 25) == (0, None)
    assert progression.pick_specs(b, 25, picker=lambda bb, lv: None) == (0, None)
    assert progression.pick_specs(b, 25, picker=lambda bb, lv: 99) == (0, None)

    def boom(bb, lv):
        raise RuntimeError("x")
    assert progression.pick_specs(b, 25, picker=boom) == (0, None)

    def band(bb, lv):
        return 0 if lv <= 20 else 1 if lv <= 40 else 2
    assert progression.pick_specs(b, 25, picker=band) == (1, 2)
    assert progression.pick_specs(b, 50, picker=band) == (2, None)
    m = progression.build_model(build=b, tree=tree, level=25, picker=band)
    assert m["counts"]["have"] == 30 and m["counts"]["due"] == 10
    assert m["source_line"] == words.SOURCE_POB_SPEC.format(title="Level 21-40")
    assert m["next"][0] == {"kind": "passive", "text": "Next tree: 10 more passives"}
    # a level-up into the next band: the next spec shows, its new nodes were due
    m2 = progression.build_model(build=b, tree=tree, level=41, picker=band, prev=m)
    assert m2["counts"]["have"] == 40 and m2["counts"]["due"] == 0


def test_a_spec_from_another_id_space_shows_no_nodes(tree):
    b = pf.model.parse(pf.build_xml(tree, [60001, 60002, 60003]))
    m = progression.build_model(build=b, tree=tree, level=10)
    assert m["note"] == words.NO_IDS and m["counts"]["have"] == 0


# --- fallbacks -------------------------------------------------------------------

def test_no_tree_export_still_gives_skills_points_and_a_note(tree):
    m = kmodel(None, 29, plan=pf.plan(tree))
    assert m["tree"] is None and m["asc"] is None and m["note"] == words.NO_TREE
    assert m["skills"] and m["points"]
    s = progression.summary(m)
    assert s["tree"] is False and s["key"] == m["key"]


def test_the_calc_off_plan_shows_applies_as_not_reported(tree):
    plan = pf.plan(tree, supports=3)
    for st in plan["stages"]:
        for sk in st["skills"]:
            for s in sk["supports"]:
                s["applies"] = None  # kindlerplan without a fit callable (calc off)
    m = kmodel(tree, 29, plan=plan)
    assert all(s["applies"] is None for r in m["skills"] for s in r["supports"])
    assert "doesn't fit" not in json.dumps(m["skills"])
    # with PoB's answer a support that does not apply says so
    m2 = kmodel(tree, 29)
    assert "Demo Support 1 (doesn't fit)" in m2["skills"][0]["with"]


def test_nothing_loaded_is_source_none_with_no_points(tree):
    m = progression.build_model(tree=tree, level=12)
    assert m["source"] == "none" and m["tree"] is None and m["points"] == []
    assert m["source_line"] == words.SOURCE_NONE


def test_gem_timing_reads_the_gems_snapshot_and_marks_the_next_one(tree):
    gems = {"demo strike": {"name": "Demo Strike", "level": 1},
            "demo support 0": {"name": "Demo Support 0", "level": 8},
            "demo support 1": {"name": "Demo Support 1", "level": 33}}
    b = pf.build(tree, 30)
    m = progression.build_model(build=b, tree=tree, level=30, gems=gems)
    row = m["skills"][0]
    assert row["ready"] and row["meta"] == "gem level 20, ready"
    assert row["with"] == "with Demo Support 0 (ready), Demo Support 1 (from Lv 33)"
    assert {"kind": "gem", "text": "Support at level 33: Demo Support 1"} in m["next"]


def test_kindler_gem_steps_say_ready_or_the_level(tree):
    m = kmodel(tree, 31)
    gem = [s for s in m["next"] if s["kind"] == "gem"]
    assert gem == [{"kind": "gem", "text": "Support ready: Demo Support 0"}]
    m = kmodel(tree, 30)
    gem = [s for s in m["next"] if s["kind"] == "gem"]
    assert gem == [{"kind": "gem", "text": "Support at level 31: Demo Support 0"}]


# --- books -------------------------------------------------------------------------

def test_books_are_counted_from_the_guide_and_never_claimed():
    assert progression.books(pf.GUIDE, "G1_4") == ("Act 1", ["Demo Woods", "Demo Farm"])
    assert progression.books(pf.GUIDE, None) == (None, [])
    assert progression.books(pf.GUIDE, "G2_1") == ("Act 2", [])
    for text in (words.BOOKS_ACT, words.BOOKS_NONE, words.BOOKS_UNKNOWN):
        low = text.lower()
        assert "taken" not in low and "picked" not in low and "got" not in low


# --- the next-up hook -------------------------------------------------------------

def test_a_next_up_source_adds_steps_in_its_order(tree):
    try:
        progression.add_next_source("demo-first", lambda ctx: [
            {"kind": "uncut", "text": "Demo uncut gem at level %d" % ctx["level"]}], order=5)
        progression.add_next_source("demo-bad", lambda ctx: [{"kind": "x", "text": "caf\u00e9"},
                                                             "junk", {"kind": "", "text": "y"}])

        def boom(ctx):
            raise RuntimeError("broken source")
        progression.add_next_source("demo-boom", boom)
        m = kmodel(tree, 29)
        assert m["next"][0] == {"kind": "uncut", "text": "Demo uncut gem at level 29"}
        assert len(m["next"]) == progression.NEXT_MAX
        assert all(s["text"].isascii() for s in m["next"])
    finally:
        for name in ("demo-first", "demo-bad", "demo-boom"):
            progression.remove_next_source(name)
    with pytest.raises(ValueError):
        progression.add_next_source("", lambda ctx: [])


# --- bounds -----------------------------------------------------------------------

def test_a_big_tree_stays_within_the_node_edge_and_byte_caps():
    big = pf.tree(rings=30, long_names=True)
    order = pf.path_from_start(big, 400)
    plan = {"class": "Warrior", "ascendancy": pf.ASC, "stages": [
        {"level": 1, "budget": 0, "passives": [{"id": n} for n in order], "skills": [],
         "gems": [], "ascendancy": None}]}
    m = progression.build_model(tree=big, level=90, kindler={"plan": plan, "stage": 0,
                                                            "label": "big"})
    assert len(m["tree"]["n"]) <= progression.MAX_NODES
    assert len(m["tree"]["e"]) <= progression.MAX_EDGES
    assert len(m["tree"]["names"]) <= progression.MAX_NAMED
    assert len(json.dumps(m, separators=(",", ":"))) <= progression.MAX_BYTES
    # every planned node is kept before any unplanned one
    sent = {r[0] for r in m["tree"]["n"]}
    assert set(order) <= sent
    s = progression.summary(m)
    assert len(json.dumps(s)) < 2048


def test_the_render_budget_is_ten_elements_a_tree():
    """Decision 0002 dashboard budget (tests/test_dash_perf.py, 1,500
    elements): web/panels/tree.js draws a whole tree in one fixed set of
    paths (4 link states, 1 ring, 4 node states, 1 new), whatever its
    size."""
    src = (ROOT / "web" / "panels" / "tree.js").read_text(encoding="ascii")
    assert 'var STATES = ["o", "l", "h", "d"];' in src
    assert src.count('el(doc, "path"') == 4
    assert "createElementNS(NS, name)" in src


# --- the plug -----------------------------------------------------------------------

class _Builds:
    def __init__(self, tree, build=None):
        self.build = build
        self.tree = _Cache(tree)


class _Cache:
    def __init__(self, tree):
        self.t = tree

    def best_for(self, ids):
        return self.t


class _Core:
    def __init__(self, tree, build=None):
        self.state = state_mod.SessionState()
        self.builds = _Builds(tree, build)
        self.ticks = []

    def add_tick(self, name, fn=None):
        self.ticks.append((name, fn))


def test_the_tick_publishes_only_on_a_change(tree):
    core = _Core(tree)
    plug.attach(core)
    holder = core.progression
    clock = [0.0]
    holder.clock = lambda: clock[0]
    assert [n for n, _ in core.ticks] == ["progression"]
    # nothing loaded: no snapshot key at all
    assert holder.tick() is True
    assert "progression" not in core.state.snapshot()
    v0 = core.state.version
    assert holder.tick() is False and core.state.version == v0
    # a build appears: the summary is published by itself
    core.builds.build = pf.build(tree, 30)
    assert holder.tick() is True
    snap = core.state.snapshot()
    assert snap["progression"]["source"] == "pob"
    key = snap["progression"]["key"]
    assert holder.get()["key"] == key
    # the same inputs: no rebuild, no version bump
    v1 = core.state.version
    clock[0] += plug.FULL_EVERY_S + 1
    assert holder.tick() is False and core.state.version == v1
    # a level change moves it on
    core.state.level = 31
    assert holder.tick() is True
    assert core.state.snapshot()["progression"]["level"] == 31
    # the build goes: the view is published empty
    core.builds.build = None
    assert holder.tick() is True and core.state.snapshot()["progression"] is None


def test_the_spec_picker_is_none_without_specfollow(monkeypatch):
    monkeypatch.setattr(plug, "_specfollow", lambda: None)
    assert plug.spec_picker(object()) is None
    assert plug.ROUTES == {("GET", "/api/progression"): plug.get_progression}


def test_the_spec_picker_follows_specfollow_pick(tree, monkeypatch):
    """TC-SPEC-FOLLOW (decision 0089): the chooser is specfollow.pick() with
    PoB's own active spec as the fallback; the next band's new nodes are
    due."""
    asked = []

    class SF:
        @staticmethod
        def pick(specs, active_index, level):
            asked.append((active_index, level))
            return (0 if level <= 20 else 1 if level <= 40 else 2), True
    monkeypatch.setattr(plug, "_specfollow", lambda: SF)
    nodes = pf.path_from_start(tree, 40)
    b = pf.model.parse(pf.build_xml(tree, nodes, specs=[("Level 1-20", nodes[:15]),
                                                        ("Level 21-40", nodes[:30]),
                                                        ("Level 41-60", nodes)]))
    picker = plug.spec_picker(object())
    assert picker(b, 25) == 1 and asked[0] == (0, 25)
    m = progression.build_model(build=b, tree=tree, level=25, picker=picker)
    assert m["counts"]["have"] == 30 and m["counts"]["due"] == 10
    assert m["next"][0]["text"] == "Next tree: 10 more passives"


def test_the_spec_picker_drives_the_real_specfollow(tree):
    """The live path: the real theorycraft/specfollow.py (no stand-in), with
    the build as the core holds it after specfollow.follow() moved its active
    spec to the level's band; the next band's new nodes show as due."""
    from server.al.theorycraft import specfollow
    assert plug._specfollow() is specfollow
    nodes = pf.path_from_start(tree, 40)
    raw = pf.model.parse(pf.build_xml(tree, nodes, specs=[("Level 1-20", nodes[:15]),
                                                          ("Level 21-40", nodes[:30]),
                                                          ("Level 41-60", nodes)]))
    assert raw.pob_spec_index == 0
    live = specfollow.follow(raw, 25)
    assert live.active_spec_index == 1 and live.pob_spec_index == 0
    picker = plug.spec_picker(object())
    assert picker is not None
    for b in (raw, live):
        assert picker(b, 25) == 1 and picker(b, 10) == 0 and picker(b, 45) == 2
        assert progression.pick_specs(b, 25, picker) == (1, 2)
        m = progression.build_model(build=b, tree=tree, level=25, picker=picker)
        assert m["counts"]["have"] == 30 and m["counts"]["due"] == 10
        assert m["next"][0]["text"] == "Next tree: 10 more passives"
    # a level with no band keeps PoB's own active spec, nothing due
    assert picker(live, 75) == 0
    m = progression.build_model(build=live, tree=tree, level=75, picker=picker)
    assert m["counts"]["due"] == 0


def test_the_route_answers_the_last_model(tree):
    core = _Core(tree, pf.build(tree, 20))
    plug.attach(core)

    class Req:
        class server:
            pass

        def _json(self, code, body, extra):
            return code, body
    req = Req()
    req.server.core = core
    assert plug.get_progression(req, {}, {}) == (200, {"key": None})
    core.progression.tick()
    code, body = plug.get_progression(req, {}, {})
    assert code == 200 and body["key"] == core.progression.get()["key"]
    assert body["source"] == "pob" and body["tree"]["n"]


# --- words ---------------------------------------------------------------------------

def test_the_words_are_pinned_exactly():
    assert words.TAKE_NEXT == "Take next: {name}."
    assert words.TAKE_NEXT_TOWARD == "Take next: {name}, toward {toward}."
    assert words.NOTABLES == "Your build's notables, in no order: {names}."
    assert words.NOTABLES_MORE == "Your build's notables, in no order: {names} and {n} more."
    assert words.NOTABLE_ONE == "Your build's one notable: {names}."
    assert words.TREE_LEVEL == "Passive tree: {have} of {total} planned by level {level}."
    assert words.TREE_ALL == "Passive tree: {total} planned."
    assert words.TREE_ALL_POINTS == ("Passive tree: {total} planned. Points by level "
                                     "{level}: {budget}, plus books.")
    assert words.NEXT_BAND == "Next tree: {n} more {passives}"
    assert words.GEM_NOW == "{kind} ready: {name}"
    assert words.GEM_LATER == "{kind} at level {level}: {name}"
    assert words.ASC_TRIAL == "After ascendancy trial {trial}: {names}"
    assert words.SOURCE_KINDLER_VIEW == "Kindler tab {label}, not in use for this character"
    assert words.NOT_IN_USE == ("To follow this plan with this character, open its Kindler tab "
                                "and pick Use this plan for Play.")
    assert words.NOTHING_NEXT == "Nothing new is due at this level."
    assert words.SOURCE_NONE == "No build yet. Paste one on Build and items."
    assert words.names_line(["A", "A", "B", "C"], 2, "(+{n}) {names}",
                            "{names}") == "(+1) A (2), B"
    assert words.names_line(["A"], 2, "(+{n}) {names}", "{names}") == "A"
    for name in dir(words):
        v = getattr(words, name)
        if isinstance(v, str) and not name.startswith("_"):
            assert v.isascii() and "!" not in v, name


def test_the_copy_sheet_lists_every_template():
    sheet = (ROOT / "docs" / "design" / "copy" / "progression.md").read_text(encoding="ascii")
    for name in dir(words):
        v = getattr(words, name)
        if isinstance(v, str) and name.isupper():
            assert f"`{v}`" in sheet, name
    js = (ROOT / "web" / "panels" / "progression.js").read_text(encoding="ascii")
    for word in ("Next up", "Item check", "Progression", "Back to build",
                 "Skills and supports",
                 "Click a passive to plan it. Drag to move. Click, then scroll to zoom.",
                 "Planned here: {a} added, {r} taken out. Only on this page, never in game.",
                 "Undo my changes", " {n} past the {cap} points you have at this level.",
                 "Also planned {k} on the way."):
        assert word in js and f"`{word}`" in sheet, word


def test_one_tree_build_says_it_has_no_order_by_level(tree):
    """PROGRESSION-NEXTUP-ORDER (decision 0097): a pasted build with one tree
    holds no order by level, so the strip says so in fixed words and orders
    nothing (no distance order from the class start, never a guess)."""
    b = pf.build(tree, count=60)
    assert len(b.specs) == 1
    m = progression.build_model(build=b, tree=tree, level=12)
    assert m["empty"] == words.ONE_TREE
    assert m["counts"]["due"] == 0 and m["counts"]["later"] == 0
    assert not [s for s in m["next"] if s["kind"] == "passive"]
    assert progression.summary(m)["empty"] == words.ONE_TREE
    # the point lines still give the count and the budget, never "taken"
    assert any(p.startswith("Passives: ") for p in m["points"])
    assert len(words.ONE_TREE) <= progression.STEP_CHARS
    # a build with level-banded trees keeps the plain empty words
    nodes = pf.path_from_start(tree, 40)
    multi = pf.model.parse(pf.build_xml(tree, nodes, specs=[("Level 1-20", nodes[:15]),
                                                            ("Level 21-40", nodes)]))
    assert progression.build_model(build=multi, tree=tree, level=50)["empty"] == \
        words.NOTHING_NEXT
    # a Kindler plan keeps its own order and the plain empty words
    assert kmodel(tree, 29)["empty"] == words.NOTHING_NEXT


def test_the_ascendancy_box_says_why_it_is_empty(tree):
    """PROGRESSION-ASC-EMPTY: with nothing to draw the model carries one
    short line for the ascendancy box instead of an empty frame."""
    import dataclasses
    b = pf.build(tree)
    drawn = progression.build_model(build=b, tree=tree, level=30)
    assert drawn["asc"] is not None and drawn["asc_note"] == ""
    none = progression.build_model(build=dataclasses.replace(b, ascendancy=None), tree=tree,
                                   level=30)
    assert none["asc"] is None and none["asc_note"] == words.ASC_NONE
    gone = progression.build_model(build=dataclasses.replace(b, ascendancy="Nowhere Walker"),
                                   tree=tree, level=30)
    assert gone["asc"] is None
    assert gone["asc_note"] == words.ASC_NOT_IN_TREE.format(name="Nowhere Walker")
    # no tree data: the tree note says it, the box adds nothing
    notree = progression.build_model(build=b, tree=None, level=30)
    assert notree["note"] == words.NO_TREE and notree["asc_note"] == ""
    # a Kindler plan with no ascendancy says plan
    plan = pf.plan(tree)
    plan = dict(plan, ascendancy=None, stages=[{k: v for k, v in st.items() if k != "ascendancy"}
                                              for st in plan["stages"]])
    kin = progression.build_model(tree=tree, level=29, kindler={"plan": plan, "stage": 2,
                                                                "label": "Demo"})
    assert kin["asc"] is None and kin["asc_note"] == words.ASC_NONE_PLAN
    assert words.ASC_NONE_PLAN == "No ascendancy in this plan yet."
    # nothing loaded: nothing to say
    assert progression.build_model(tree=tree, level=30)["asc_note"] == ""
    assert words.ASC_NONE == "No ascendancy in this build yet."
    assert words.ASC_NOT_IN_TREE == "{name} isn't in the saved tree data yet."
    assert words.ONE_TREE == "Your build has one tree, with no order by level."


# --- the level-up line (LEVELUP-POINT, decisions 0092 and 0097 amended) ----------

ORDER_WORDS = ("next", "first", "then", "take any", "toward", "start with", "before", "after")
TAKEN_WORDS = ("taken", "you have", "allocated", "missing", "left to take", "already")


def _named_tree(names):
    """A line of passives from one start: names[i] = (name, kind)."""
    nodes = {"100": {"skill": 100, "name": "WARRIOR", "classStartIndex": [0], "x": 0, "y": 0,
                     "out": ["1"], "in": ["root"]}}
    for i, (name, kind) in enumerate(names, 1):
        nodes[str(i)] = {"skill": i, "name": name, "stats": ["+1 demo"], "x": 100 * i, "y": 0,
                         "isNotable": kind == "n", "isKeystone": kind == "k",
                         "isGenericAttribute": kind == "t",
                         "out": [str(i + 1)] if i < len(names) else [],
                         "in": [str(i - 1) if i > 1 else "100"]}
    return treedata.parse({"classes": [{"name": "Warrior", "ascendancies": []}],
                           "nodes": nodes, "edges": []})


def _line_model(names, level, prev=None):
    t = _named_tree(names)
    plan = {"class": "Warrior", "ascendancy": None, "stages": [
        {"level": 1, "budget": 0, "passives": [{"id": i} for i in range(1, len(names) + 1)],
         "skills": [], "gems": [], "ascendancy": None}]}
    return progression.build_model(tree=t, level=level, prev=prev,
                                   kindler={"plan": plan, "stage": 0, "label": "Demo"})


ROUTE = ([("Attribute", "t")] * 3 + [("Demo Damage", "s")] * 2 + [("Demo Peak", "n")]
         + [("Demo Speed", "s"), ("Demo Rush", "n"), ("Demo Oath", "k"), ("Demo Tail", "s")])


@pytest.mark.parametrize("level, text", [
    # a level brings one point, so one passive is named, never "(3)"
    (2, "Take next: Attribute, toward Demo Peak."),
    (4, "Take next: Attribute, toward Demo Peak."),
    (6, "Take next: Demo Damage, toward Demo Peak."),
    # the point is the notable itself: the aim after it is a new one
    (7, "Take next: Demo Peak, toward Demo Rush."),
    (9, "Take next: Demo Rush, toward Demo Oath."),
    (10, "Take next: Demo Oath."),
    (11, "Take next: Demo Tail."),
])
def test_a_kindler_plan_names_this_levels_point_and_its_aim(level, text):
    m = _line_model(ROUTE, level)
    assert m["next"][0] == {"kind": "passive", "text": text}
    # the drawing's dashed ring is the passive the line names first
    due = [r[0] for r in m["tree"]["n"] if r[4] == "d"]
    assert due[0] == max(1, level - 1)


@pytest.mark.parametrize("level", [None, 1, 12])
def test_no_point_or_a_finished_order_names_nothing(level):
    m = _line_model(ROUTE, level)
    assert m["due"] == [] and not [s for s in m["next"] if s["kind"] == "passive"]


def test_the_passive_line_says_attribute_and_never_which():
    text = _line_model(ROUTE, 2)["next"][0]["text"].lower()
    for w in ("strength", "dexterity", "intelligence"):
        assert w not in text


def test_a_long_passive_line_drops_the_aim_before_it_cuts_a_name():
    long = "Critical Damage and reduced Armour, Evasion and Energy Shield"[:60]
    for aim, text in (("First Teachings of the Keeper",
                       f"Take next: {long}, toward First Teachings of the Keeper."),
                      ("K" * 60, f"Take next: {long}.")):
        m = _line_model([(long, "s"), (aim, "n")], 2)
        assert m["next"][0]["text"] == text and len(text) <= progression.PASSIVE_CHARS


def _branch_model(order, level, links):
    """The line over a tree with the given links; ids 1-9, notables 5 and 9."""
    names = [("Demo " + str(i), "n" if i in (5, 9) else "s") for i in range(1, 10)]
    doc_tree = _named_tree(names)
    import dataclasses
    near = {i: set() for i in list(range(1, 10)) + [100]}
    for a, b in links:
        near[a].add(b)
        near[b].add(a)
    for i, node in list(doc_tree.nodes.items()):
        doc_tree.nodes[i] = dataclasses.replace(node, links=tuple(sorted(near[i])))
    plan = {"class": "Warrior", "ascendancy": None, "stages": [
        {"level": 1, "budget": 0, "passives": [{"id": i} for i in order],
         "skills": [], "gems": [], "ascendancy": None}]}
    return progression.build_model(tree=doc_tree, level=level, kindler={
        "plan": plan, "stage": 0, "label": "Demo"})["next"][0]["text"]


def test_the_aim_is_named_only_when_the_passive_leads_to_it():
    # 100 - 1 - 2 - 5*, and a side branch 1 - 3 - 4 - 9*
    links = [(100, 1), (1, 2), (2, 5), (1, 3), (3, 4), (4, 9)]
    order = [1, 3, 2, 5, 4, 9]
    assert _branch_model(order, 2, links) == "Take next: Demo 1, toward Demo 5."
    # 3 comes before 5 in the plan but leads to 9 alone
    assert _branch_model(order, 3, links) == "Take next: Demo 3, toward Demo 9."
    # 5 leads nowhere further: it is named alone
    assert _branch_model(order, 5, links) == "Take next: Demo 5."
    # a dead end leads to nothing
    assert _branch_model([1, 6, 2, 5], 3, links + [(1, 6)]) == "Take next: Demo 6."
    # a detour that joins the way again is not the way: 2 already reaches 5
    assert _branch_model([1, 2, 7, 5], 4, links + [(2, 7), (7, 5)]) == "Take next: Demo 7."


def test_the_real_templates_name_only_an_aim_the_passive_leads_to():
    """Every level of every template, over the cached export when this
    computer has one: the named aim is reached from the named passive by
    links through passives the plan has not taken yet."""
    from server.al.theorycraft import archetypes, kindlerplan
    path = treedata.default_path()
    if not path.exists():
        pytest.skip("no cached tree export")
    doc = json.loads(path.read_bytes())
    t = treedata.parse(doc)
    adj = archetypes.tree_graph(doc).adj
    checked = 0
    table = archetypes.validate(json.loads(archetypes.PATH.read_text(encoding="utf-8")))
    for tpl in archetypes.resolve(table, tree=archetypes.tree_graph(doc))["templates"]:
        plan = kindlerplan.build_plan(tpl, tree=t)
        order = progression._kindler_order(plan)
        for i in range(len(order)):
            name, aim = progression._passive_step(t, plan, order[i:i + 3])
            assert name == progression._due_names(t, order[i:i + 1])[0]
            if aim is None:
                continue
            seen, todo = {order[i]}, [order[i]]
            while todo:
                for o in adj[todo.pop()]:
                    if o in order[i:] and o not in seen:
                        seen.add(o)
                        todo.append(o)
            assert aim in [t.nodes[n].name for n in seen - {order[i]}], (tpl["id"], i + 2, name, aim)
            checked += 1
    assert checked > 50


def test_the_model_and_the_summary_carry_the_passive_steps_names(tree):
    """LEVELUP-OVERLAY-LINE: the overlay's level-up card reads the name and
    the aim apart, uncut by the sentence; only a Kindler plan has them."""
    for level, take in ((2, {"name": "Attribute", "toward": "Demo Peak"}),
                        (11, {"name": "Demo Tail", "toward": None}), (12, None), (None, None)):
        m = _line_model(ROUTE, level)
        take = dict(take, doubtful=False) if take else None
        assert m["take"] == take and progression.summary(m)["take"] == take
    names = [("K" * 60, "s"), ("L" * 60, "n")]
    m = _line_model(names, 2)
    assert m["take"] == {"name": "K" * 60, "toward": "L" * 60, "doubtful": False}
    assert "toward" not in m["next"][0]["text"]
    # two passives of the tree that read the same once cut to a card line
    m = _line_model([("Channelling Damage and Speed", "s"),
                     ("Channelling Damage and Defences", "s")], 2)
    assert m["take"]["doubtful"] is True
    for pob in (_one_tree(tree, ROUTE, 5),
                progression.build_model(build=pf.build(tree), tree=tree, level=30)):
        assert pob["source"] == "pob" and pob["take"] is None
        assert progression.summary(pob)["take"] is None


def _one_tree(tree, names, level):
    """A one-tree pasted build over the named line."""
    t = _named_tree(names)
    b = pf.model.parse(pf.build_xml(t, [100] + list(range(1, len(names) + 1))))
    assert len(b.specs) == 1
    return progression.build_model(build=b, tree=t, level=level)


def test_a_one_tree_build_lists_its_notables_in_no_order(tree):
    names = [("Zeal", "n"), ("Attribute", "t"), ("Echo", "n"), ("alder", "n"), ("Oath", "k"),
             ("Moss", "n"), ("Birch", "n"), ("Fern", "n"), ("Cedar", "n")]
    m = _one_tree(tree, names, 5)
    assert m["notables"] == ("Your build's notables, in no order: alder, Birch, Cedar "
                             "and 4 more.")
    assert m["empty"] == words.ONE_TREE and m["next"] == []
    assert m["counts"]["due"] == 0 and m["due"] == [] and m["new"] == []
    for w in ORDER_WORDS + TAKEN_WORDS:
        assert w not in m["notables"].lower(), w
    assert progression.summary(m)["notables"] == m["notables"]
    # few notables: no "more"; one: its own sentence; none: nothing
    assert _one_tree(tree, names[:3], 5)["notables"] == \
        "Your build's notables, in no order: Echo, Zeal."
    assert _one_tree(tree, names[:2], 5)["notables"] == "Your build's one notable: Zeal."
    assert _one_tree(tree, names[1:2], 5)["notables"] == ""


def test_only_a_one_tree_build_gets_the_notables_line(tree):
    assert kmodel(tree, 29)["notables"] == ""
    nodes = pf.path_from_start(tree, 40)
    multi = pf.model.parse(pf.build_xml(tree, nodes, specs=[("Level 1-20", nodes[:15]),
                                                            ("Level 21-40", nodes)]))
    assert progression.build_model(build=multi, tree=tree, level=25)["notables"] == ""
    # ids of another tree version name nothing
    b = pf.model.parse(pf.build_xml(tree, [60001, 60002, 60003]))
    assert progression.build_model(build=b, tree=tree, level=10)["notables"] == ""


def test_the_tree_label_says_when_the_plan_passes_the_points(tree):
    names = [("Demo %d" % i, "s") for i in range(28)]
    assert _one_tree(tree, names, 21)["tree_label"] == (
        "Passive tree: 28 planned. Points by level 21: 20, plus books.")
    # the plan fits the points: just its size; the class start is no passive
    assert _one_tree(tree, names, 29)["tree_label"] == "Passive tree: 28 planned."
    assert _one_tree(tree, names, None)["tree_label"] == "Passive tree: 28 planned."
    assert _line_model(ROUTE, 5)["tree_label"] == "Passive tree: 4 of 10 planned by level 5."
    assert _line_model(ROUTE, None)["tree_label"] == "Passive tree: 10 planned."
    assert progression.build_model(tree=tree, level=5)["tree_label"] == ""
    s = progression.summary(_line_model(ROUTE, 5))
    assert s["tree_label"] == "Passive tree: 4 of 10 planned by level 5."


def test_the_strip_never_repeats_the_zone_bonus(tree):
    for zone in ("Demo Woods", "Demo Farm"):
        b = pf.build(tree, 30)
        for m in (progression.build_model(build=b, tree=tree, level=30, area_id="G1_4",
                                          zone=zone, guide=pf.GUIDE), kmodel(tree, 29)):
            assert not [s for s in m["next"] if "book" in s["text"].lower()]
            # the zones that hold one stay on the Points list
            assert any("Demo Woods, Demo Farm" in p for p in m["points"])


# --- a Kindler plan's gem levels (GEM-LEVEL-POB, decision 0095) -------------------

def _gem_plan(*names, picks=()):
    """A one-stage plan as the real templates resolve: every gem named, no
    level stated ("checked" with level None)."""
    return {"class": "Warrior", "ascendancy": None, "stages": [
        {"level": 15, "budget": 14, "passives": [], "ascendancy": None,
         "skills": [{"name": n, "level": None, "checked": True, "sockets": 1, "supports": [
             {"name": "Demo Support 0", "level": None, "checked": True, "applies": None}]}
                    for n in names],
         "gems": [{"name": n, "action": "pick", "for": None, "level": lv, "checked": True}
                  for n, lv in picks]}]}


GEM_LEVELS = {"demo arc": {"name": "Demo Arc", "level": 14},
              "demo rain": {"name": "Demo Rain", "level": 31}}


def _gem_model(level, plan, gems):
    return progression.build_model(level=level, gems=gems,
                                   kindler={"plan": plan, "stage": 0, "label": "Demo"})


def test_kindler_gem_rows_show_a_known_level_and_else_unchecked():
    from server.al.text.gemunlock import LEVELS_FROM
    plan = _gem_plan("Demo Arc", "Demo Rain", "Demo Spark")
    m = _gem_model(21, plan, GEM_LEVELS)
    # the level only, met or not: attributes are not checked, so never "ready"
    assert [r["meta"] for r in m["skills"]] == [
        words.NEED_LEVEL.format(level=14), words.NEED_LEVEL.format(level=31), "unchecked"]
    assert not any(r["ready"] for r in m["skills"])
    assert all(r["with"] == "with Demo Support 0 (unchecked)" for r in m["skills"])
    # the source is named, as for a pasted build
    assert m["note"].endswith(LEVELS_FROM)
    assert {"kind": "gem", "text": "Gem at level 31: Demo Rain"} in m["next"]
    # without the calc there is no index: as before, and nothing credited
    off = _gem_model(21, plan, None)
    assert {r["meta"] for r in off["skills"]} == {"unchecked"}
    assert LEVELS_FROM not in off["note"] and off["next"] == []


def test_the_level_up_steps_never_name_one_gem_twice():
    from server.al import gemunlock
    index = {k: {"name": v["name"], "kind": "skill", "need": v["level"], "inferred": False}
             for k, v in GEM_LEVELS.items()}
    progression.add_next_source("demo-unlock", lambda ctx: gemunlock.next_steps(ctx, index),
                                order=gemunlock.ORDER_STEP)
    try:
        for picks in ((), (("Demo Arc", 14),), (("Demo Arc", 15),), (("Demo Rain", 14),)):
            plan = _gem_plan("Demo Arc", "Demo Rain", picks=picks)
            for level in range(10, 33):
                text = [s["text"] for s in _gem_model(level, plan, GEM_LEVELS)["next"]]
                for name in ("Demo Arc", "Demo Rain"):
                    assert sum(name in t for t in text) <= 1, (picks, level, text)
        plan = _gem_plan("Demo Arc", "Demo Rain")
        assert [s["text"] for s in _gem_model(14, plan, GEM_LEVELS)["next"]] == [
            "Level 14 opens Demo Arc, if attributes allow", "Gem at level 31: Demo Rain"]
    finally:
        progression.remove_next_source("demo-unlock")


def test_a_long_notables_line_names_fewer():
    long = ["First Teachings of the Keeper", "First Principle of the Hollow",
            "Teachings of the Brotherhood", "Z"]
    assert words.notables_line(long, 3) == (
        "Your build's notables, in no order: First Principle of the Hollow, "
        "First Teachings of the Keeper and 2 more.")
    assert words.notables_line(["C", "A", "B", "D"], 3).endswith("A, B, C and 1 more.")
    assert "X" * 200 in words.notables_line(["X" * 200, "Y"], 3)


# --- a plan belongs to the character that put it in use (LEVELUP-POINT) ----------------

from test_tc_gem_unlock import RELOG, _level, _pass, full, kindled  # noqa: E402,F401


def _shown(core):
    return core.state.snapshot().get("progression")


def _is_nobodys(core):
    """The Progression page may show the plan; nothing in it is about the
    played character, and Play is told not to show it."""
    sm, m = _shown(core), core.progression.get()
    assert sm["in_use"] is False and sm["level"] is None
    assert sm["source_line"].endswith(", not in use for this character")
    assert sm["next"] == [] and sm["empty"] == words.NOT_IN_USE and m["due"] == []
    assert not any("level" in p or "guide" in p.lower() for p in m["points"])


@pytest.mark.parametrize("used", [False, True])
def test_a_relog_never_shows_another_characters_plan(kindled, used):  # noqa: F811
    core = kindled
    if used:
        assert core.use()[0] == 200
        _pass(core)
        assert _shown(core)["in_use"] is True and _shown(core)["character"] == "Emberwright"
        assert _shown(core)["next"]
    core.say(RELOG, _level(14, "Newcomer"))
    # before the next pass the snapshot names Newcomer and the view Emberwright:
    # the page hides it (test_progression_ui)
    snap = core.state.snapshot()
    assert snap["character"] == "Newcomer"
    assert snap["progression"]["character"] == "Emberwright"
    for _ in range(3):
        _pass(core)
        assert _shown(core)["character"] == "Newcomer"
        _is_nobodys(core)
    assert core.progression.get()["new"] == []
    # her own click makes it hers, with no other change
    assert core.use()[0] == 200
    _pass(core)
    assert _shown(core)["in_use"] is True and _shown(core)["level"] == 14
    assert _shown(core)["next"]
    # and the first one gets her own back
    core.say(RELOG, _level(14, "Emberwright"))
    _pass(core)
    back = _shown(core)
    assert back["character"] == "Emberwright" and back["source"] == ("kindler" if used else "pob")


# --- after a login the log names nobody (state.character_doubt) ------------------------

def _doubt(*lines):
    import test_town_card as tc
    st = tc._state()
    tc._feed(st, tc.OPEN, *lines)
    return st.snapshot()["character_doubt"]


def test_a_solo_player_never_waits_after_a_login():
    import test_town_card as tc
    up, way = tc._up(9, tc.OLD), tc._route("G1_town", "G1_2")
    assert _doubt() is False
    assert _doubt(up, *way) is False
    assert _doubt(up, tc.RELOG) is False              # one known character: his
    assert _doubt(up, tc.RELOG, *way) is False
    assert _doubt(up, tc.OPEN, *way) is False         # a new game run
    # a later walk back to the first zone is no new character
    assert _doubt(up, tc.RELOG, *way, *tc._route("G1_1")) is False


def test_a_login_that_may_be_another_character_is_in_doubt():
    import test_town_card as tc
    up, first = tc._up(9, tc.OLD), tc._route("G1_1")
    for login in (tc.RELOG, tc.OPEN):
        # the first zone right after a login: a new character, until named
        assert _doubt(up, login, *first) is True
        assert _doubt(up, login, *first, *tc._route("G1_2")) is True
        assert _doubt(up, login, *first, tc._up(2, tc.ALT)) is False
        # two known characters: either may be the one
        both = (up, tc.RELOG, *first, tc._up(2, tc.ALT))
        assert _doubt(*both, login, *tc._route("G1_town")) is True
        assert _doubt(*both, login, *tc._route("G1_town"), tc._up(10, tc.OLD)) is False


def test_a_pinned_character_is_never_in_doubt():
    import test_town_card as tc
    st = tc._state()
    st.character = tc.OLD
    st.character_fixed = True
    tc._feed(st, tc.OPEN, tc.RELOG, *tc._route("G1_1"))
    assert st.snapshot()["character_doubt"] is False


def test_a_core_restart_keeps_the_doubt(tmp_path):
    import test_town_card as tc
    lines = [tc.OPEN, tc._up(9, tc.OLD), *tc._route("G1_town"), tc.RELOG, *tc._route("G1_1")]
    assert tc._restart(tmp_path, lines).snapshot()["character_doubt"] is True
    lines[-2:] = tc._route("G1_town")
    assert tc._restart(tmp_path, lines).snapshot()["character_doubt"] is False


def test_the_full_core_marks_the_old_plan_doubtful_until_a_name(kindled):  # noqa: F811
    core = kindled
    assert core.use()[0] == 200
    _pass(core)
    assert core.state.snapshot()["character_doubt"] is False
    core.say(RELOG)
    _pass(core)
    snap = core.state.snapshot()
    # still Emberwright's plan in the snapshot; the page keeps it off Play
    assert snap["progression"]["character"] == "Emberwright" and snap["character_doubt"] is True
    core.say(_level(15, "Emberwright"))
    _pass(core)
    snap = core.state.snapshot()
    assert snap["character_doubt"] is False and snap["progression"]["in_use"] is True


def test_the_full_core_puts_the_plans_passive_on_the_level_up_card(kindled):  # noqa: F811
    """LEVELUP-OVERLAY-LINE through the real tick: the level-up line comes
    before the new model, the next pass fills the same card."""
    core = kindled
    t = core.kindler.sources.inputs()["tree"]
    core.progression._tree = lambda build: t           # this core has no export
    core.say(RELOG, _level(3, "Newcomer"))
    _pass(core)
    assert core.use()[0] == 200
    _pass(core)
    core.say(_level(4, "Newcomer"))
    before = core.state.snapshot()
    # level 3's model names level 3's passive: nothing to say yet
    assert before["progression"]["level"] == 3 and before["progression"]["take"]["name"]
    assert before["card"] is None or before["card"]["kind"] != "gem"
    _pass(core)
    snap = core.state.snapshot()
    take, card = snap["progression"]["take"], snap["card"]
    assert snap["progression"]["level"] == 4 and take != before["progression"]["take"]
    assert (card["kind"], card["head"]) == ("gem", "Level 4")
    assert card["line2"] == "Passive: " + take["name"]
