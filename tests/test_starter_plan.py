"""STARTER-PLAN (wave 83 ruling 8, decision 0096 amendment 2026-12-24): one
click makes a Kindler plan for the character's own class and puts it in
use. A real build store, Kindler tabs store and engine over the invented
fixtures of tests/kindler_fixtures.py; a fake calc counts its calls."""

import json
import threading

import pytest

import build_source_util as bs
import judge_fixtures as jf
import kindler_fixtures as fx
import srcpaths
from server.al import playview
from server.al import state as state_mod
from server.al.plug import buildsource as source_plug
from server.al.plug import kindler as kindler_plug
from server.al.plug import progression as prog_plug
from server.al.plug import starter as plug
from server.al.text import buildsource as words
from server.al.theorycraft import (archetypes, buildsource, codec, evaluate, genstore,
                                   kindler, model, worngear)

NAME = bs.NAME


def _core(tmp_path, cls="Warrior", calc=None, paste=False):
    core = bs.SourceCore(tmp_path, calc or bs.CountCalc())
    core.state.char_class = cls
    plug.attach(core)
    core.kindler.sources = bs.FixedSources(bs.kindler_inputs())
    core.kindler_plan.sources = core.kindler.sources
    core.builds.sync()
    if paste:
        core.builds.load_code(codec.encode(bs.PASTED_XML))
    _tick(core)
    return core


def _tick(core):
    core.build_source.tick(force=True)
    core.starter.tick()


def _view(core):
    return core.state.snapshot()["starter_plan"]


def _post(core, body=None):
    req = bs.FakeReq(core, {} if body is None else body)
    plug.post_starter(req, {}, None)
    return req.sent


def _line(core):
    snap = core.state.snapshot()
    b = core.builds.build
    snap["build"] = {"loaded": b is not None,
                     "class_name": b.class_name if b else None,
                     "ascendancy": b.ascendancy if b else None,
                     "level": b.level if b else None}
    snap["build_alert"] = None
    return playview.build_view(snap)


def _click(core):
    code, doc = _post(core)
    assert code == 200, doc
    core.kindler.join(10)
    _tick(core)
    return doc


# --- before the click ---------------------------------------------------------

def test_nothing_is_made_before_the_click(tmp_path):
    core = _core(tmp_path)
    for _ in range(3):
        _tick(core)
    assert core.tc_calc.calls == 0 and core.kindler.running() is None
    assert core.gen_builds.view()["tabs"] == [] and core.builds.build is None
    assert _view(core)["state"] == "offer"
    line = _line(core)
    assert line["state"] == "none" and line["can_paste"] is False
    assert line["switch"] == {"label": "Use a Warrior starter plan", "use": "starter",
                              "id": None}
    assert line["row2"] == words.STARTER_OFFER


@pytest.mark.parametrize("cls", ["Sorceress", "Witch", "Monk", None, "Pyromancer"])
def test_a_class_without_a_template_gets_no_button(tmp_path, cls):
    """The only template is a Warrior's: nobody else is ever offered it."""
    core = _core(tmp_path, cls=cls)
    assert _view(core)["state"] == ""
    line = _line(core)
    assert line["switch"] is None and line["can_paste"] is True
    code, doc = _post(core)
    assert code == 400 and doc == {"error": words.REASONS["not_offered"],
                                   "reason": "not_offered"}
    assert core.gen_builds.view()["tabs"] == []


def test_a_pasted_build_or_a_chosen_plan_means_no_starter(tmp_path):
    core = _core(tmp_path, paste=True)
    assert _view(core)["state"] == ""
    assert _post(core)[0] == 400


def test_no_tree_data_says_what_is_missing(tmp_path):
    core = _core(tmp_path)
    core.kindler.sources._inputs = dict(bs.kindler_inputs(), tree=None, tree_version="")
    core.starter._inputs_at = None
    _tick(core)
    assert _view(core)["state"] == "tree"
    line = _line(core)
    assert line["switch"] is None and line["can_paste"] is True
    assert line["row2"] == words.STARTER_TREE
    snap = {"build": {"loaded": False}, "starter_plan": _view(core),
            "diag": {"checks": [{"id": "web_data", "status": "off"}]}}
    assert playview.build_view(snap)["row2"] == words.STARTER_TREE_OFF


def test_full_tabs_say_so_before_the_click(tmp_path):
    core = _core(tmp_path)
    for _ in range(genstore.MAX_TABS):
        core.gen_builds.add(cls="Witch")
    _tick(core)
    assert _view(core)["state"] == "full"
    line = _line(core)
    assert line["switch"] is None and line["can_paste"] is True
    assert line["row2"] == words.STARTER_FULL


# --- the click ------------------------------------------------------------------

def test_one_click_makes_the_plan_and_puts_it_in_use(tmp_path):
    core = _core(tmp_path)
    _click(core)
    assert core.builds.source == "kindler" and core.builds.build.class_name == "Warrior"
    tabs = core.gen_builds.view()["tabs"]
    assert [(t["label"], t["class"]) for t in tabs] == [("Warrior starter", "Warrior")]
    assert core.build_source.store.get(NAME)["tab"] == tabs[0]["id"]
    line = _line(core)
    assert line["row1"] == "Kindler: Warrior starter, Early acts"
    assert line["row2"] == words.NOTE_ROW["scored"] and line["switch"] is None
    assert _view(core)["state"] == ""
    # it survives a restart like any chosen plan
    assert buildsource.SourceStore(buildsource.default_path(tmp_path)).get(NAME)


def test_the_calc_off_result_says_it_is_not_scored(tmp_path):
    core = _core(tmp_path)
    core.tc_calc = None
    core.tc_provider = lambda: None
    code, _doc = _post(core)
    assert code == 200
    # nothing to wait for with the calc off: the click itself ends it
    assert core.builds.source == "kindler"
    assert core.state.snapshot()["build_source"]["note"] == "calc_off"
    assert _line(core)["row2"] == words.NOTE_ROW["calc_off"]


def test_the_wait_shows_elapsed_time_and_the_budget(tmp_path):
    gate = threading.Event()

    def slow(build, swaps):
        gate.wait(10)
        return {"dps": 1.0, "ehp": 1.0}
    core = _core(tmp_path, calc=slow)
    now = [100.0]
    core.starter.clock = lambda: now[0]
    try:
        assert _post(core)[0] == 200
        assert _view(core)["state"] == "working"
        now[0] = 117.0
        _tick(core)
        line = _line(core)
        assert line["row2"] == "Making your plan: 15 s of 60 s."
        assert line["switch"] is None and line["can_paste"] is False
        now[0] = 170.0
        _tick(core)
        assert _line(core)["row2"] == words.STARTER_LATE
        assert _post(core)[1]["reason"] == "busy"
    finally:
        gate.set()
    core.kindler.join(10)
    _tick(core)
    assert core.builds.source == "kindler"


def test_a_failed_run_says_so_and_offers_the_click_again(tmp_path):
    core = _core(tmp_path)

    def broken(tab, wait=False):
        return "started", None
    real, core.kindler.generate = core.kindler.generate, broken
    assert _post(core)[0] == 200
    _tick(core)
    assert _view(core)["state"] == "failed" and core.builds.build is None
    line = _line(core)
    assert line["row2"] == words.STARTER_FAILED and line["switch"]["use"] == "starter"
    core.kindler.generate = real
    _click(core)
    assert core.builds.source == "kindler"
    assert len(core.gen_builds.view()["tabs"]) == 1, "the empty tab is used again"


def test_a_paste_during_the_run_wins(tmp_path):
    gate = threading.Event()

    def slow(build, swaps):
        gate.wait(10)
        return {"dps": 1.0, "ehp": 1.0}
    core = _core(tmp_path, calc=slow)
    try:
        assert _post(core)[0] == 200
        core.builds.load_code(codec.encode(bs.PASTED_XML))
    finally:
        gate.set()
    core.kindler.join(10)
    _tick(core)
    assert core.builds.build.class_name == "Witch"
    assert core.build_source.store.get(NAME) is None


def test_the_plans_scoring_weapon_is_no_item_to_compare_with(tmp_path):
    """Ruling 8: a plan with no items supplies weights and progression only.
    The bare weapon base PoB scores with never makes a drop an upgrade."""
    path = tmp_path / "bases.json"
    path.write_text(json.dumps(fx.bases_doc()), encoding="ascii")
    table = archetypes.validate(fx.table_doc(fx.template()))
    view = archetypes.resolve(table, tree=archetypes.tree_graph(fx.tree_doc()),
                              bases=kindler._load_bases(path))
    core = _core(tmp_path)
    core.kindler.sources = bs.FixedSources(dict(bs.kindler_inputs(), view=view))
    _click(core)
    build = core.builds.build
    assert model.parse(build.raw_xml).equipped("Weapon 1"), "PoB still scores with it"
    assert evaluate.plan_item(build, "Weapon 1", 6) is None


# --- whose plan it is -------------------------------------------------------------

def test_a_relog_during_the_run_keeps_the_plan_with_its_character(tmp_path):
    gate = threading.Event()

    def slow(build, swaps):
        gate.wait(10)
        return {"dps": 1.0, "ehp": 1.0}
    core = _core(tmp_path, calc=slow)
    try:
        assert _post(core)[0] == 200
        core.state.character = "Other"
        core.builds.sync()
        _tick(core)
        assert _view(core)["state"] != "working", "the wait is the other character's"
    finally:
        gate.set()
    core.kindler.join(10)
    _tick(core)
    assert core.build_source.store.get(NAME) and core.build_source.store.get("Other") is None
    assert core.builds.build is None
    assert core.state.snapshot()["build_source"]["offer"] is None
    line = _line(core)
    assert line["row1"] == "" and line["switch"]["use"] == "starter"


def test_a_plan_is_offered_only_to_its_own_character(tmp_path):
    core, tab = bs.source_core(tmp_path, paste=False)
    pick = core.build_source
    pick.store.note_made(tab, "Someone Else", 5)
    pick.tick(force=True)
    assert core.state.snapshot()["build_source"]["offer"] is None
    pick.store.note_made(tab, NAME, 6)
    pick.tick(force=True)
    assert core.state.snapshot()["build_source"]["offer"]["id"] == tab


def test_an_older_plan_with_no_maker_is_offered_only_to_its_class(tmp_path):
    core, tab = bs.source_core(tmp_path, paste=False)
    for cls, want in (("Warrior", tab), ("Titan", tab), ("Witch", None)):
        core.state.char_class = cls
        core.build_source.tick(force=True)
        offer = core.state.snapshot()["build_source"]["offer"]
        assert (offer or {}).get("id") == want, cls


def test_the_maker_survives_a_restart_and_stays_out_of_the_export(tmp_path):
    path = buildsource.default_path(tmp_path)
    s = buildsource.SourceStore(path)
    s.note_made("k3", NAME, 5)
    s.set("B", "k3", 6)
    again = buildsource.SourceStore(path)
    assert again.maker("k3") == NAME and again.get("B")["tab"] == "k3"
    assert again.maker("k4") is None
    with pytest.raises(ValueError):
        s.note_made("nope", NAME, 5)
    for i in range(20):
        s.note_made(f"k{i + 10}", NAME, 10 + i)
    assert buildsource.SourceStore(path).maker("k3") is None, "bounded"
    core = _core(tmp_path / "x")
    _click(core)
    assert NAME not in str(core.gen_builds.export_block())


def test_play_never_shows_another_characters_plan():
    snap = {"character": "B", "level": 6,
            "build": {"loaded": True, "class_name": "Warrior", "level": 6},
            "build_source": {"use": "kindler", "tab": "k1", "label": "A plan", "offer": None,
                             "pasted": False, "character": "A"}}
    line = playview.build_view(snap)
    assert line["state"] == "none" and line["row1"] == "" and line["switch"] is None
    snap["build_source"]["character"] = "B"
    assert playview.build_view(snap)["row1"] == "Kindler: A plan, level 6"
    late = {"character": "B", "build": {"loaded": False},
            "starter_plan": {"state": "offer", "cls": "Warrior", "character": "A"}}
    assert playview.build_view(late)["switch"] is None


def test_a_login_in_doubt_shows_no_plan_and_takes_no_click(tmp_path):
    """After a login that may be another character: no plan, no button, one
    line that says how to get on; a level-up brings the button back."""
    core = _core(tmp_path)
    core.state._plan_doubt = lambda: True
    assert _post(core) == (400, {"error": words.DOUBT, "reason": "doubt"})
    code, doc = bs.post_source(core, {"use": "pasted"})
    assert code == 400 and doc["reason"] == "doubt"
    assert core.gen_builds.view()["tabs"] == []
    line = _line(core)  # the real snapshot carries character_doubt
    assert line["switch"] == {
        "label": "Pin it", "use": "pin", "id": "Hero",
        "title": "Stays on Hero, even when you play another. Undo on Run, Characters."}
    assert line["row2"] == "Hero? Level up, or pin it." and line["can_paste"] is False
    core.state._plan_doubt = lambda: False
    assert _line(core)["switch"]["use"] == "starter"
    v = playview.build_view(dict(_kin(), character_doubt=True, character="A"))
    assert (v["state"], v["word"], v["row1"]) == ("doubt", "New login", "")
    assert v["switch"]["use"] == "pin" and v["can_paste"] is False
    # a login that began in the first zone is a new character: no pin
    v = playview.build_view(dict(_kin(new_login=True), character_doubt=True, character="A"))
    assert v["switch"] is None and v["row2"] == words.WHO
    core.state._login_first = True
    _tick(core)
    assert core.state.snapshot()["build_source"]["new_login"] is True
    # nobody known before the login: nothing to pin, the line alone
    v = playview.build_view({"character_doubt": True, "build": {"loaded": False}})
    assert v["switch"] is None and v["can_paste"] is True and v["row2"] == words.WHO


def test_the_pin_ends_the_doubt_at_once():
    st = state_mod.SessionState()
    st.character = "Hero"
    st._login_open = st._login_first = True
    assert st.snapshot()["character_doubt"] is True
    st.character_fixed = True  # what Core.pin_character applies
    assert st.snapshot()["character_doubt"] is False


def test_a_plan_with_nothing_worn_says_once_how_to_compare(tmp_path):
    snap = dict(_kin(pasted=False, worn=False), eval={"error": "slot unknown", "can_file": True})
    assert playview.build_view(snap)["row2"] == words.WEAR
    assert playview.build_view(dict(snap, eval=None))["row2"] == words.NOTE_ROW["scored"]
    snap["build_source"]["worn"] = True
    assert playview.build_view(snap)["row2"] == words.NOTE_ROW["scored"]
    core = _core(tmp_path)
    assert core.build_source.view()["worn"] is False
    core.worn = worngear.WornGear(tmp_path / worngear.FILE_NAME)
    assert core.worn.wear(NAME, jf.gloves(40))
    assert core.build_source.view()["worn"] is True


def test_a_character_the_log_has_not_named_gets_a_way_on():
    snap = {"zone": "Clearfell", "character": None, "build": {"loaded": False},
            "tailer": {"consented": True}}
    v = playview.build_view(snap)
    assert v["row2"] == words.WHO and v["can_paste"] is True
    assert playview.build_view(dict(snap, zone=None))["row2"] == playview.BUILD_FIX


# --- the build line's words --------------------------------------------------------

def _kin(label="Sorceress starter", **kw):
    src = {"use": "kindler", "tab": "k1", "label": label, "offer": None, "pasted": True,
           "note": "scored"}
    src.update(kw)
    return {"level": 21, "build": {"loaded": True, "class_name": "Sorceress", "level": 24},
            "sources": {"calc_on": True}, "build_source": src}


def _ends(level, before):
    """Stages of the fixture's first template: one ending at `before`, the
    next at `level`."""
    return [{"label": "Act 1", "level": before}, {"label": "Act 2", "level": level}]


@pytest.mark.parametrize("by,since", [("zone", 1), ("act", 1), ("area_level", 1),
                                      ("level", 16), ("nearest", 16), (None, 16)])
def test_a_stage_is_current_from_its_own_start_or_the_players_place(by, since):
    assert buildsource.current_from(_ends(31, 15), 1, by) == since
    assert buildsource.current_from(_ends(31, 15), 0, by) == 1


def test_a_stage_build_keeps_the_plan_and_drops_the_gear():
    b = buildsource.stage_build(jf.build(31, Gloves=jf.planned("Example Gloves")),
                                _ends(31, 15), 1)
    assert (b.level, b.gear, b.stage_label, b.current_from) == (31, {}, "Act 2", 16)
    assert isinstance(b, model.Build) and b.class_name == "Ranger"


@pytest.mark.parametrize("level,since,state", [
    (21, 1, "fits"), (2, 1, "fits"), (21, 16, "fits"), (15, 16, "ahead"), (27, 71, "fits"),
    (21, None, "ahead")])
def test_the_line_judges_a_stage_by_its_own_range(level, since, state):
    snap = dict(_kin(stage="Act 2", current_from=since, pasted=False), level=level)
    snap["build"]["level"] = 31
    v = playview.build_view(snap)
    assert (v["state"], v["row1"]) == (state, "Kindler: Sorceress starter, Act 2")


def test_the_starter_plan_names_its_stage(tmp_path):
    core = _core(tmp_path)
    _click(core)
    v, src = _line(core), core.build_source.view()
    assert src["stage"] and v["row1"].endswith(", " + src["stage"])
    assert core.builds.build.current_from == src["current_from"]


@pytest.mark.parametrize("level,area,want,since", [
    (21, "G1_4", "Act 2", 16),   # back in Act 1: a place it has outgrown
    (14, "G2_3", "Act 2", 1),    # ahead by place, as before
    (14, "G1_4", "Act 1", 1), (21, "HideoutX", "Act 2", 16)])
def test_every_view_names_the_same_stage(tmp_path, level, area, want, since):
    """The build line, the build the item check reads and Next up agree."""
    core = _core(tmp_path)
    core.kindler.sources = core.kindler_plan.sources = bs.FixedSources(
        bs.kindler_inputs(fx.template(stages=[
            fx.stage(label="Act 1", trigger={"kind": "act", "act": 1}, level=15),
            fx.stage(id="act2", label="Act 2", trigger={"kind": "act", "act": 2},
                     level=31, passives=[104])])))
    core.state.level, core.state.area_id = level, area
    _click(core)
    prog_plug.attach(core)
    core.progression.tick()
    b, v = core.builds.build, _line(core)
    assert (b.stage_label, b.current_from) == (want, since)
    assert v["row1"].endswith(", " + want) and v["state"] == "fits"
    assert not evaluate.plan_ahead(b, level)
    tab = core.build_source.kindler_tab()
    assert core.progression._kindler(tab)["stage"] == ["Act 1", "Act 2"].index(want)


def test_with_a_switch_row_two_carries_the_whole_name():
    """At 1024 px row 1 has room for the state word and the button only."""
    v = playview.build_view(_kin())
    assert v["row1"] == "" and v["switch"]["use"] == "pasted"
    assert v["row2"] == "Kindler: Sorceress starter, level 24"
    assert playview.build_view(_kin("Kindler 1"))["row2"] == "Kindler 1, level 24"
    pasted = _kin(use="pasted", tab=None, label="", offer={"id": "k1", "label": "x"})
    assert playview.build_view(pasted)["row2"] == "Pasted build: Sorceress, level 24"


def test_a_plan_far_above_the_character_reads_as_ahead():
    assert playview.PLAN_LEVELS == evaluate.PLAN_LEVELS
    snap = {"level": 21, "build": {"loaded": True, "class_name": "Sorceress", "level": 92}}
    v = playview.build_view(snap)
    assert (v["state"], v["glyph"], v["word"]) == ("ahead", "[-]", "Plan is ahead")
    assert v["row1"] == "Sorceress, level 92" and v["row2"] == playview.BUILD_AHEAD
    snap["build"]["level"] = 26
    assert playview.build_view(snap)["state"] == "fits"
    snap["build"]["level"], snap["level"] = 92, None
    assert playview.build_view(snap)["state"] == "fits"


def test_a_plan_of_the_wrong_class_names_its_own_remedy():
    snap = dict(_kin(pasted=False), build_alert={"kind": "class"})
    v = playview.build_view(snap)
    assert v["word"] == "Wrong class" and v["row2"] == "Pick a plan for your class."
    snap["build_alert"] = {"kind": "level"}
    assert playview.build_view(snap)["row2"] == words.KINDLER_OLD
    # a pasted build keeps the paste remedy
    snap["build_source"]["use"] = "pasted"
    assert playview.build_view(snap)["row2"] == playview.build_fix(snap)


@pytest.mark.parametrize("note, checks, want", [
    ("scored", [], "scored"), ("partial", [], "partial"),
    ("outdated", [], "outdated"), ("calc_off", [], "unscored"),
    ("calc_off", [{"id": "calc", "status": "fail"}], "calc_missing"),
    ("no_score", [], "no_score"), ("", [], "unscored"), ("odd", [], "unscored")])
def test_the_result_note_is_plain(note, checks, want):
    snap = dict(_kin(pasted=False, note=note), diag={"checks": checks})
    assert playview.build_view(snap)["row2"] == words.NOTE_ROW[want]
    if want == "unscored":
        snap["sources"] = {"calc_on": False}
        assert playview.build_view(snap)["row2"] == words.NOTE_ROW["calc_off"]


def test_every_new_line_fits_and_stands_on_the_copy_sheet():
    sheet = srcpaths.ROOT.joinpath("docs", "design", "copy", "buildsource.md").read_text(
        encoding="ascii")
    rows = [words.STARTER_OFFER, words.STARTER_TREE, words.STARTER_TREE_OFF,
            words.STARTER_FULL, words.STARTER_LATE, words.STARTER_MAKING,
            words.STARTER_FAILED, words.WHO, words.WEAR, words.REPLACED, words.KINDLER_WRONG, words.KINDLER_OLD,
            playview.BUILD_AHEAD] + list(words.NOTE_ROW.values())
    for text in rows + [words.STARTER_WAIT.format(s=55, budget=60)]:
        assert len(text) <= playview.CAP_BUILD_ROW, text
        assert text.isascii()
    for text in rows + [words.STARTER_WAIT, words.STARTER_USE, words.STARTER_LABEL, words.PIN_ROW,
                        words.REPLACED_USING,
                        words.PIN_TITLE]:
        assert f"`{text}`" in sheet, text
    label = words.STARTER_LABEL.format(cls="Mercenary")
    assert genstore.clean_label(label) == label
    for reason, text in words.REASONS.items():
        assert len(("The build didn't switch. " + text).split()) <= 12, reason


# --- the route -----------------------------------------------------------------------

def test_the_route_takes_an_empty_body_only(tmp_path):
    core = _core(tmp_path)
    assert _post(core, {"class": "Witch"}) == (400, {"error": words.BAD, "reason": "bad"})
    core.state.character = core.builds.character = None
    assert _post(core)[1]["reason"] == "no_character"
    assert plug.ROUTES == {("POST", "/api/starter-plan"): plug.post_starter}


# --- Generate on the Kindler tab ----------------------------------------------

def _generate(core, tab_id):
    req = bs.FakeReq(core, {"id": tab_id})
    kindler_plug.post_generate(req, {}, None)
    core.kindler.join(10)
    _tick(core)
    return req.sent


def test_generate_on_the_tab_notes_the_character_that_clicked(tmp_path):
    core = _core(tmp_path, calc=bs.CountCalc())
    _click(core)
    tab, store = core.gen_builds.view()["tabs"][0]["id"], core.build_source.store
    core.build_source.wall = lambda: 0.0
    core.state.character = "Other"
    core.builds.character_of = lambda: "Other"
    core.builds.sync()
    code, doc = _generate(core, tab)
    assert code == 200 and store.maker(tab) == "Other"
    # in doubt nobody is named, and the maker is unknown
    core.state._plan_doubt = lambda: True
    _generate(core, tab)
    assert store.maker(tab) is None


def _play(core, name, cls="Warrior"):
    core.state.character, core.state.char_class = name, cls
    core.builds.character_of = lambda: name
    core.builds.sync()
    _tick(core)


def test_a_generate_that_made_nothing_keeps_the_older_plans_maker(tmp_path):
    """Same second or not: only a run that filed a result names a maker."""
    core = _core(tmp_path)
    core.build_source.wall = core.kindler._wall = lambda: 1000.0
    _click(core)
    tab, store = core.gen_builds.view()["tabs"][0]["id"], core.build_source.store
    core.kindler._last.clear()  # a restart: the summary is all there is
    _play(core, "Other")
    core.kindler.generate = lambda tab, wait=False: ("started", None)
    _generate(core, tab)
    assert store.maker(tab) == NAME and store.get(NAME)["tab"] == tab


def test_another_characters_generate_on_the_tab_ends_the_choice_and_says_so(tmp_path):
    core = _core(tmp_path)
    _click(core)
    tab, store = core.gen_builds.view()["tabs"][0]["id"], core.build_source.store
    _play(core, "Other")
    _generate(core, tab)
    assert store.maker(tab) == "Other" and store.get(NAME) is None
    # kept over a restart
    assert buildsource.SourceStore(buildsource.default_path(tmp_path)).lost(NAME) is not None
    _play(core, NAME)
    line = _line(core)
    assert core.builds.build is None and line["row2"] == words.REPLACED
    assert line["switch"]["use"] == "starter"
    _click(core)
    assert core.builds.source == "kindler" and store.lost(NAME) is None
    assert store.get(NAME)["tab"] != tab and store.maker(tab) == "Other"


def test_the_replaced_line_leaves_a_build_in_use_after_a_while(tmp_path):
    core = _core(tmp_path, paste=True)
    now, store = [10.0], core.build_source.store
    core.build_source.clock = lambda: now[0]
    store.set(NAME, "k1", 5)
    store.note_made("k1", "Other", 6)
    _tick(core)
    assert core.state.snapshot()["build_source"]["lost"] is True
    assert _line(core)["row2"] == words.REPLACED
    # beside a button the name of the build in use has no room in row 1
    v = playview.build_view(_kin(use="pasted", tab=None, label="", lost=True,
                                 offer={"id": "k2", "label": "x"}))
    assert (v["row1"], v["row2"]) == ("", "Plan replaced. Using Sorceress, level 24.")
    now[0] += source_plug.LOST_SHOW_S
    _tick(core)
    assert core.state.snapshot()["build_source"]["lost"] is False
    assert store.lost(NAME) is None


@pytest.mark.parametrize("gone", ["close", "clear"])
def test_a_closed_tab_is_no_choice_and_brings_the_button_back(tmp_path, gone):
    core = _core(tmp_path)
    _click(core)
    tab, store = core.gen_builds.view()["tabs"][0]["id"], core.build_source.store
    store.set("Other", tab, 5)
    core.gen_builds.close(tab) if gone == "close" else core.gen_builds.clear()
    _tick(core)
    assert core.builds.build is None and _line(core)["switch"]["use"] == "starter"
    assert store.get(NAME) is None and store.get("Other") is None
    assert store.maker(tab) is None
    _click(core)
    assert core.builds.source == "kindler"


def test_a_choice_that_gives_no_build_does_not_hide_the_button(tmp_path):
    """The stored template left the table: the plan can't be composed."""
    core = _core(tmp_path)
    _click(core)
    tab = core.gen_builds.view()["tabs"][0]["id"]
    core.gen_builds.set_result(tab, {"template": "gone", "at": 5})
    core.kindler._last.clear()
    core.build_source._applied = None
    core.builds.clear_override()
    _tick(core)
    assert _line(core)["switch"]["use"] == "starter"
    _click(core)
    assert core.builds.source == "kindler"
    assert core.build_source.store.get(NAME)["tab"] != tab


def test_an_empty_tab_of_another_class_is_not_used_again(tmp_path):
    core = _core(tmp_path)
    tab = core.gen_builds.add(cls="Witch")
    core.build_source.store.note_made(tab, NAME, 5)
    _click(core)
    tabs = core.gen_builds.view()["tabs"]
    assert [(t["class"], bool(t["result"])) for t in tabs] == [
        ("Witch", False), ("Warrior", True)]
    assert core.builds.build.class_name == "Warrior"


def test_a_plan_of_unknown_maker_waits_for_the_class(tmp_path):
    core, tab = bs.source_core(tmp_path, paste=False)
    core.state.char_class = None
    core.build_source.tick(force=True)
    assert core.state.snapshot()["build_source"]["offer"] is None
    core.build_source.store.note_made(tab, NAME, 5)  # its own plan is still offered
    core.build_source.tick(force=True)
    assert core.state.snapshot()["build_source"]["offer"]["id"] == tab


def test_an_old_score_shows_no_number_and_asks_for_a_new_generate():
    v = playview.build_view(_kin(pasted=False, note="outdated", stage="Act 2"))
    assert v["row1"] == "Kindler: Sorceress starter, Act 2"
    assert v["row2"] == "No score. Generate: Build and items."
