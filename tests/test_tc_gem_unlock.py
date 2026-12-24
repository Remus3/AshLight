"""TC-GEM-UNLOCK (research 0064 G3, decision 0095): the gem unlock card and
next-up steps for a pasted build.

On the player's own level-up line, when a skill or support gem of the
loaded build has a gems snapshot level requirement that the new level now
meets, the core publishes one card naming it (at most one card per
level-up, however many gems unlock), for the decision 0014 card time,
with a row in the recent events list as its dashboard twin.

- no build, or no gems snapshot: no card and no row;
- two gems at one level: one card naming both, one row;
- the card leaves by itself after the card time (20 s, or the layout's
  card_s), a press drops it, parts.moment off hides it;
- another player's level-up, a disabled gem and a gem of another level
  show nothing;
- the plug feeds the build's gems and the cached snapshot index into the
  state, the index read only while a build is loaded;
- the Progression next-up strip gets one step per gem whose snapshot level
  is the player's level (progression.add_next_source), at most 2 steps of
  52 characters, never for a Kindler plan, never claiming the gem is owned.

The log lines, builds and snapshots are invented fixtures; no game file
is read and nothing is sent.
"""

import json
from pathlib import Path

import pytest

from gem_unlock_util import (CURVE, DOC, RELOG, _Levels, _doc, _level, _pass, _xml,  # noqa: F401
                             full, kindled)
from server.al import gemunlock, layout, overlayview, parser
from server.al.plug import gemadvice as advice_plug
from server.al.plug import gemunlock as plug
from server.al.state import SessionState
from server.al.text import gemunlock as words
from server.al.text.common import CARD_LINE
from server.al.theorycraft import gemadvice, model, progression

T0 = 50000.0


INDEX = gemadvice.with_levels(gemadvice.table(DOC), CURVE)


class Clock:
    def __init__(self, t=T0):
        self.t = t

    def __call__(self):
        return self.t


def _state(build_gems=("Spark", "Frost Bomb", "Flame Wall", "Arcane Surge"), index=INDEX):
    clock = Clock()
    st = SessionState(clock=clock)
    if build_gems is not None:
        st.set_gem_unlock(gems=list(build_gems))
    if index is not None:
        st.set_gem_unlock(index=index)
    return st, clock


def _feed(st, clock, *lines, at=None):
    if at is not None:
        clock.t = at
    for line in lines:
        ev = parser.parse_line(line)
        assert ev is not None, line
        ev["recv_ts"] = clock.t
        st.apply(ev)


def _card(st, at):
    st._clock.t = at
    return st.snapshot()["card"]


def _rows(st):
    return [r for r in st.snapshot()["recent_events"] if r.get("type") == "gem_unlock"]


# -- the pure parts --------------------------------------------------------

def test_build_gems_reads_enabled_gems_once_in_build_order():
    build = model.parse(_xml("Spark", "Frost Bomb", "Spark", "Ice Nova",
                             disabled=("Ice Nova",)))
    assert gemunlock.build_gems(build) == ["Spark", "Frost Bomb"]
    assert gemunlock.build_gems(None) == []


def _names(rows):
    return [r["name"] for r in rows]


def test_unlocked_names_the_gems_the_new_level_now_meets():
    gems = ["Spark", "Frost Bomb", "Flame Wall", "Arcane Surge"]
    assert gemunlock.unlocked(13, 14, gems, INDEX) == [
        {"name": "Frost Bomb", "inferred": False}, {"name": "Flame Wall", "inferred": False}]
    assert _names(gemunlock.unlocked(14, 15, gems, INDEX)) == ["Arcane Surge"]
    # a skipped level counts every level passed; an unknown one only this one
    assert _names(gemunlock.unlocked(13, 15, gems, INDEX)) == ["Frost Bomb", "Flame Wall",
                                                               "Arcane Surge"]
    assert _names(gemunlock.unlocked(None, 14, gems, INDEX)) == ["Frost Bomb", "Flame Wall"]
    assert gemunlock.unlocked(15, 16, gems, INDEX) == []
    assert gemunlock.unlocked(13, 14, gems, None) == []
    assert gemunlock.unlocked(13, 14, [], INDEX) == []
    # a gem whose cut is AshLight's reading carries the flag
    assert gemunlock.unlocked(13, 14, ["Bone Archer"], INDEX) == [
        {"name": "Bone Archer", "inferred": True}]


def test_supports_tier_one_and_untiered_gems_never_open():
    tab = gemadvice.table(DOC)
    assert {r["need"] for r in tab.values()} == {None}   # the export states no level
    assert INDEX["sharp edge"]["need"] is None and INDEX["spark"]["need"] is None
    for level in range(1, 101):
        assert gemunlock.unlocked(level - 1, level, ["Sharp Edge", "Spark"], INDEX) == []
        assert gemunlock.unlocked(level - 1, level, ["Frost Bomb"], tab) == []
    odd = gemadvice.with_levels(gemadvice.table(_doc({"Odd": 0})), CURVE)
    assert odd["odd"]["need"] is None
    assert gemadvice.with_levels(tab, {}) is None and gemadvice.with_levels(None, CURVE) is None


def test_card_and_row_words_fit_and_name_every_gem():
    one = words.card_lines(14, ["Frost Bomb"])
    two = words.card_lines(14, ["Frost Bomb", {"name": "Bone Archer", "inferred": True}])
    many = words.card_lines(100, ["A Very Long Gem Name Of Many Words", "B", "C"])
    assert words.HEAD_ONE == "Plan gem at level {level}"
    assert words.HEAD_MANY == "{n} plan gems at level {level}"
    assert one == ("Plan gem at level 14", "Frost Bomb", "")
    assert two == ("2 plan gems at level 14", "Frost Bomb", "Check: Bone Archer")
    assert many[0] == "3 plan gems at level 100" and many[2] == "and 2 more"
    assert words.card_lines(100, [f"G{i}" for i in range(64)])[0] == "64 plan gems at level 100"
    assert words.card_lines(14, ["Fr\u00f6st Bomb"])[1] == "Frst Bomb"
    hedged = words.card_lines(14, [{"name": "Long Name " * 5, "inferred": True}])
    for lines in (one, two, many, hedged):
        assert all(len(x) <= CARD_LINE and x.isascii() for x in lines), lines
    assert words.ROW_TEXT == ("Level {level} opens your plan's {names}; attributes are not "
                              "checked.")
    assert (words.row_text(14, ["Frost Bomb"])
            == "Level 14 opens your plan's Frost Bomb; attributes are not checked.")
    assert (words.row_text(14, ["Frost Bomb", {"name": "Bone Archer", "inferred": True}])
            == "Level 14 opens your plan's Frost Bomb and Bone Archer (check in game); "
               "attributes are not checked.")
    assert (words.row_text(14, ["A", "B", "C"])
            == "Level 14 opens your plan's A, B and 1 more; attributes are not checked.")
    for text in (*one, words.row_text(14, ["Frost Bomb"])):
        assert "usable" not in text


# -- the ACCEPT cases --------------------------------------------------------

def test_no_build_shows_no_card_and_no_row():
    st, clock = _state(build_gems=None)
    _feed(st, clock, _level(13), _level(14))
    assert st.snapshot()["card"] is None or st.snapshot()["card"]["kind"] != "gem"
    assert _rows(st) == []
    # a build without gems is the same
    st.set_gem_unlock(gems=[])
    _feed(st, clock, _level(15))
    assert _rows(st) == []


def test_no_snapshot_shows_no_card_and_no_row():
    st, clock = _state(index=None)
    _feed(st, clock, _level(13), _level(14))
    card = st.snapshot()["card"]
    assert card is None or card["kind"] != "gem"
    assert _rows(st) == []


def test_two_gems_at_one_level_make_one_card_naming_both():
    st, clock = _state()
    _feed(st, clock, _level(13), at=T0)
    assert _rows(st) == []
    _feed(st, clock, _level(14), at=T0 + 5)
    card = _card(st, T0 + 5)
    assert card["kind"] == "gem"
    assert (card["head"], card["line2"], card["line3"]) == (
        "2 plan gems at level 14", "Frost Bomb", "Flame Wall")
    assert card["expires_at"] == T0 + 5 + layout.CARD_S[0]
    rows = _rows(st)
    assert len(rows) == 1
    assert rows[0]["text"] == (
        "Level 14 opens your plan's Frost Bomb and Flame Wall; attributes are not checked.")
    # it expires by itself
    assert _card(st, T0 + 5 + layout.CARD_S[0] - 0.1)["kind"] == "gem"
    assert _card(st, T0 + 5 + layout.CARD_S[0]) is None
    # the next level names only its own gem, in its own card
    _feed(st, clock, _level(15), at=T0 + 100)
    card = _card(st, T0 + 100)
    assert (card["head"], card["line2"]) == ("Plan gem at level 15", "Arcane Surge")
    assert len(_rows(st)) == 2


# -- the edges ---------------------------------------------------------------

def test_the_layout_card_time_and_moment_switch_apply():
    st, clock = _state()
    st.set_overlay_layout(layout.normalize({"card_s": 60}))
    _feed(st, clock, _level(13), _level(14), at=T0)
    assert _card(st, T0)["expires_at"] == T0 + 60
    st.set_overlay_layout(layout.normalize({"parts": {"moment": False}}))
    assert _card(st, T0 + 1) is None
    assert len(_rows(st)) == 1  # the dashboard row stays


def test_another_players_level_up_shows_nothing():
    st, clock = _state()
    _feed(st, clock, _level(13), at=T0)
    _feed(st, clock, _level(14, who="Partyfriend"), at=T0 + 1)
    assert _rows(st) == []
    assert _card(st, T0 + 1) is None


def test_a_press_drops_the_gem_card():
    st, clock = _state()
    _feed(st, clock, _level(13), _level(14), at=T0)
    assert _card(st, T0)["kind"] == "gem"
    st.overlay.on_press(T0 + 1)
    assert _card(st, T0 + 2) is None


def test_the_holder_declares_its_twin_and_card_time():
    holder = next(h for h in overlayview.CARD_HOLDERS if h["kind"] == "gem")
    assert holder["twin"] == ("events",)
    assert holder["life_s"] == layout.CARD_S[0]
    kinds = [h["kind"] for h in overlayview.CARD_HOLDERS]
    assert kinds.index("moment") < kinds.index("gem") < kinds.index("hint")


# -- the plug ----------------------------------------------------------------

class _Builds:
    def __init__(self, build=None):
        self.build = build
        self.listeners = []

    def add_listener(self, fn):
        self.listeners.append(fn)


class _Names:
    def __init__(self, path):
        self.path = path


class _Core:
    def __init__(self, tmp_path, build=None, calc=True):
        self.state = SessionState(clock=Clock())
        self.builds = _Builds(build)
        self.base_names = _Names(tmp_path / "base_items.json")
        self.ticks = []
        self.calc = calc

    def tc_calc_enabled(self):
        return self.calc

    def add_tick(self, name, fn=None):
        self.ticks.append((name, fn))


def _attach(core, curve=CURVE):
    plug.attach(core)
    core.gem_unlock.levels = _Levels(curve)
    return core.ticks[0][1]


def _snapshot_file(tmp_path):
    (tmp_path / "gems.json").write_text(json.dumps(DOC), encoding="utf-8")


def test_the_plug_feeds_build_gems_and_levels(tmp_path):
    _snapshot_file(tmp_path)
    core = _Core(tmp_path)
    tick = _attach(core)
    assert [n for n, _ in core.ticks] == ["gem_unlock"]
    assert core.gem_unlock.path == tmp_path / "gems.json"
    tick()
    # no plan: neither the snapshot nor PoB's files are read
    assert core.gem_unlock.levels.reads == 0 and core.state.gem_unlock.gems == []
    core.builds.build = model.parse(_xml("Spark", "Frost Bomb"))
    tick()
    assert core.state.gem_unlock.gems == ["Spark", "Frost Bomb"]
    index = core.state.gem_unlock.index
    assert index["frost bomb"]["need"] == 14
    tick()
    assert core.state.gem_unlock.index is index      # joined once
    st, clock = core.state, core.state._clock
    _feed(st, clock, _level(13), _level(14))
    assert [r["text"] for r in _rows(st)] == [
        "Level 14 opens your plan's Frost Bomb; attributes are not checked."]


@pytest.mark.parametrize("calc,curve", [(False, CURVE), (True, {})])
def test_without_the_calc_or_its_files_nothing_shows(tmp_path, calc, curve):
    _snapshot_file(tmp_path)
    core = _Core(tmp_path, build=model.parse(_xml("Frost Bomb")), calc=calc)
    tick = _attach(core, curve)
    tick()
    assert core.gem_unlock.needs_calc() is True
    assert core.gem_unlock.levels.reads == 0 or calc
    assert core.state.gem_unlock.index is None
    _feed(core.state, core.state._clock, _level(13), _level(14))
    assert _rows(core.state) == [] and _card(core.state, T0) is None


class _Holder:
    def __init__(self, doc):
        self.doc = doc

    def shown(self):
        return self.doc, gemunlock.ANY, None, True


def test_a_kindler_plan_in_use_feeds_its_stage_gems(tmp_path):
    _snapshot_file(tmp_path)
    # the build store holds the plan's composed stage at the same time
    core = _Core(tmp_path, build=model.parse(_xml("Flame Wall")))
    tick = _attach(core)
    core.progression = _Holder({"source": "kindler", "skills": [
        {"name": "Frost Bomb", "supports": [{"name": "Sharp Edge"}]}, {"name": "Frost Bomb"}]})
    tick()
    assert core.state.gem_unlock.gems == ["Frost Bomb", "Sharp Edge"]
    _feed(core.state, core.state._clock, _level(13), _level(14), at=T0)
    card = _card(core.state, T0)
    assert (card["head"], card["line2"], card["line3"]) == ("Plan gem at level 14",
                                                            "Frost Bomb", "")
    assert len(_rows(core.state)) == 1
    core.progression.doc = {"source": "pob", "skills": []}
    tick()
    assert core.state.gem_unlock.gems == ["Flame Wall"]


@pytest.mark.parametrize("body", ["not json", json.dumps([1, 2]), None])
def test_the_plug_reads_a_bad_or_missing_snapshot_as_none(tmp_path, body):
    if body is not None:
        (tmp_path / "gems.json").write_text(body, encoding="utf-8")
    core = _Core(tmp_path, build=model.parse(_xml("Frost Bomb")))
    _attach(core)()
    assert core.state.gem_unlock.index is None
    _feed(core.state, core.state._clock, _level(13), _level(14))
    assert _rows(core.state) == []


# -- the next-up steps (decision 0092 hook) -----------------------------------

def _build(*gems, disabled=()):
    return model.parse(_xml(*gems, disabled=disabled))


def _ctx(level, build, source="pob"):
    return {"level": level, "area_id": None, "zone": None, "act": None, "source": source,
            "build": build, "plan": None, "stage": None}


def test_step_words_are_pinned_and_fit_52():
    assert words.STEP_ONE == "Level {level} opens {name}, if attributes allow"
    assert words.STEP_MORE == "Level {level} opens {name} (+{n}), if attributes allow"
    assert words.STEP_CHECK == "Level {level} may open {name}: check in game"
    assert words.STEP_CHECK_MORE == "Level {level} may open {name} (+{n}): check in game"
    assert words.STEP_CHARS == progression.STEP_CHARS == 52
    assert words.step_lines(14, ["Frost Bomb"]) == [
        "Level 14 opens Frost Bomb, if attributes allow"]
    assert words.step_lines(14, ["A", {"name": "B", "inferred": True}, "C", "D"]) == [
        "Level 14 opens A, if attributes allow", "Level 14 may open B (+2): check in game"]
    long = words.step_lines(100, ["Very Long Gem Name " * 5] * 3)
    assert len(long) == 2
    for line in long:
        assert len(line) <= 52 and "..." in line and line.isascii()
    assert words.step_lines(14, []) == [] and words.step_lines(14, [" "]) == []


def test_the_copy_sheet_lists_every_template():
    sheet = (Path(__file__).resolve().parents[1] / "docs" / "design" / "copy"
             / "gemunlock.md").read_text(encoding="ascii")
    for name in dir(words):
        v = getattr(words, name)
        if isinstance(v, str) and name.isupper():
            assert f"`{v}`" in sheet, name


def test_next_steps_name_each_gem_usable_at_this_level():
    build = _build("Spark", "Frost Bomb", "Flame Wall", "Arcane Surge")
    assert gemunlock.next_steps(_ctx(14, build), INDEX) == [
        {"kind": "gem-unlock", "text": "Level 14 opens Frost Bomb, if attributes allow"},
        {"kind": "gem-unlock", "text": "Level 14 opens Flame Wall, if attributes allow"}]
    assert gemunlock.next_steps(_ctx(15, build), INDEX) == [
        {"kind": "gem-unlock", "text": "Level 15 opens Arcane Surge, if attributes allow"}]
    # a level with nothing new, no build, no table, no source: nothing
    assert gemunlock.next_steps(_ctx(16, build), INDEX) == []
    assert gemunlock.next_steps(_ctx(14, None), INDEX) == []
    assert gemunlock.next_steps(_ctx(14, build), None) == []
    assert gemunlock.next_steps(_ctx(None, build), INDEX) == []
    assert gemunlock.next_steps(_ctx(14, build, source="none"), INDEX) == []
    # a disabled gem is not in the plan's use
    assert gemunlock.next_steps(_ctx(14, _build("Frost Bomb", disabled=("Frost Bomb",))),
                                INDEX) == []


def test_kindler_steps_leave_out_what_the_plans_own_step_shows():
    def ctx(gems):
        plan = {"stages": [{"skills": [{"name": "Frost Bomb", "supports": []},
                                       {"name": "Flame Wall", "supports": []}], "gems": gems}]}
        return dict(_ctx(14, None, source="kindler"), plan=plan, stage=0)
    flame = {"kind": "gem-unlock", "text": "Level 14 opens Flame Wall, if attributes allow"}
    bomb = {"kind": "gem-unlock", "text": "Level 14 opens Frost Bomb, if attributes allow"}
    assert gemunlock.next_steps(ctx([]), INDEX) == [bomb, flame]
    # the plan's own step is "Gem ready: Frost Bomb"
    own = [{"name": "Frost Bomb", "action": "pick", "level": 14}]
    assert gemunlock.next_steps(ctx(own), INDEX) == [flame]
    assert gemunlock.next_steps(ctx(own), None) == []


def test_steps_never_claim_the_gem_is_owned():
    build = _build("Frost Bomb", "Flame Wall", "Ice Nova")
    for st in gemunlock.next_steps(_ctx(14, build), INDEX):
        low = st["text"].lower()
        for word in ("you have", "owned", "your gem", "socketed", "got", "found", "usable"):
            assert word not in low, st


def test_the_progression_strip_carries_the_steps(tmp_path):
    _snapshot_file(tmp_path)
    core = _Core(tmp_path)
    try:
        _attach(core)
        advice_plug.attach(core)
        build = _build("Spark", "Frost Bomb")
        model_ = progression.build_model(build=build, level=14)
        steps = [s for s in model_["next"] if s["kind"] == "gem-unlock"]
        assert steps == [{"kind": "gem-unlock",
                          "text": "Level 14 opens Frost Bomb, if attributes allow"}]
        assert all(len(s["text"]) <= 52 for s in model_["next"])
        core.calc = False
        for level in (13, 14):
            model_ = progression.build_model(build=build, level=level)
            assert not [s for s in model_["next"] if s["kind"] == "gem-unlock"]
    finally:
        progression.remove_next_source(advice_plug.SOURCE)


def test_an_inferred_gem_inside_a_count_hedges_the_count():
    rows = ["A", "B", {"name": "C", "inferred": True}]
    assert words.row_text(14, rows) == (
        "Level 14 opens your plan's A, B and 1 more (check in game); attributes are not checked.")
    assert words.step_lines(14, rows)[1] == "Level 14 may open B (+1): check in game"


def test_the_view_shows_a_pasted_builds_levels_and_one_note(tmp_path):
    from server.al.plug import progression as view
    _snapshot_file(tmp_path)
    core = _Core(tmp_path, build=_build("Frost Bomb", "Arcane Surge", "Spark", "Bone Archer"))
    _attach(core)
    core.state.level = 14
    for calc, needs, said in ((True, [14, 15, None, None], words.LEVELS_FROM),
                              (False, [None] * 4, words.NEED_CALC)):
        core.calc = calc
        holder = view.Holder(core)
        holder.tick()
        got = holder.get()
        assert [r["need"] for r in got["skills"]] == needs
        assert got["note"] == progression.words.NO_TREE + " " + said
        assert not any("ready" in r["meta"] for r in got["skills"])
        if calc:
            assert got["skills"][0]["meta"] == "gem level 1, from Lv 14"
            assert got["skills"][3]["meta"].endswith("unchecked")


# -- the plan belongs to a character (review of 6ec77a35) ----------------------


def _texts(core):
    return [r["text"] for r in _rows(core.state)]


FLAME = "Level 14 opens your plan's Flame Wall; attributes are not checked."
FROST = "Level 14 opens your plan's Frost Bomb; attributes are not checked."


def test_a_level_up_after_a_relog_names_only_that_characters_gems(full):
    # Frostwright is loaded; Emberwright's first line after the relog
    full.say(RELOG, _level(14, "Emberwright"))
    assert full.state.character == "Emberwright"
    assert _texts(full) == []            # her plan is not loaded yet: wait
    full.tick_all()
    assert full.builds.character == "Emberwright"
    assert _texts(full) == [FLAME]       # her own due gem, not lost
    assert full.state.snapshot()["card"]["line2"] == "Flame Wall"
    full.tick_all()
    assert _texts(full) == [FLAME]
    # and back: a different character's gem again waits for its own plan
    full.say(RELOG, _level(14, "Frostwright"))
    assert _texts(full) == [FLAME]
    full.tick_all()
    assert _texts(full) == [FLAME, FROST]


def test_a_due_gem_waits_across_a_second_level_up(full):
    full.say(RELOG, _level(13, "Emberwright"), _level(14, "Emberwright"))
    full.tick_all()
    assert _texts(full) == [FLAME]


def test_a_relog_to_a_character_without_a_plan_shows_nothing(full):
    full.say(RELOG, _level(14, "Newcomer"))
    full.tick_all()
    full.tick_all()
    assert _texts(full) == []


def test_the_same_level_line_twice_makes_one_row():
    st, clock = _state()
    _feed(st, clock, _level(13), _level(14), _level(14))
    assert len(_rows(st)) == 1
    st, clock = _state()                 # the first line of all, twice
    _feed(st, clock, _level(14), _level(14))
    assert len(_rows(st)) == 1


def test_a_stage_that_brings_a_gem_of_a_passed_level_names_it_once():
    st, clock = _state(build_gems=None)

    def show(stage, *gems, plan="p"):
        st.set_gem_unlock(gems=list(gems), owner="Emberwright", stage=(plan, stage))
    _feed(st, clock, _level(14), at=T0)
    show(0, "Spark", "Flame Wall")
    assert _rows(st) == []               # the stage shown first is not news
    show(1, "Flame Wall", "Frost Bomb", "Spark", "Arcane Surge")
    text = ("Your plan's new stage adds Frost Bomb, already open at level 14; "
            "attributes are not checked.")
    assert [r["text"] for r in _rows(st)] == [text]
    card = _card(st, T0)
    assert (card["head"], card["line2"], card["line3"]) == ("New plan stage: 1 gem",
                                                            "Frost Bomb", "")
    # back to an earlier zone and forward again: nothing twice
    show(0, "Spark", "Flame Wall", "Ice Nova")
    show(1, "Flame Wall", "Frost Bomb", "Spark", "Arcane Surge")
    assert len(_rows(st)) == 1
    # its gem of a later level keeps its own level-up card
    _feed(st, clock, _level(15), at=T0 + 50)
    assert [r["text"] for r in _rows(st)][1:] == [
        "Level 15 opens your plan's Arcane Surge; attributes are not checked."]
    # another plan starts silent
    show(3, "Ice Nova", plan="q")
    assert len(_rows(st)) == 2


def test_an_unknown_stage_never_announces():
    st, clock = _state(build_gems=None)
    _feed(st, clock, _level(14))
    st.set_gem_unlock(gems=["Spark"], owner="Emberwright", stage=("p", 0))
    st.set_gem_unlock(gems=["Spark", "Frost Bomb"], owner="Emberwright", stage=None)
    assert _rows(st) == []


def test_the_stage_words_fit():
    assert words.stage_card_lines([f"G{i}" for i in range(64)])[0] == "New plan stage: 64 gems"
    lines = words.stage_card_lines(["A Very Long Gem Name Of Many Words",
                                    {"name": "Bone Archer", "inferred": True}])
    assert lines[2] == "Check: Bone Archer"
    assert all(len(x) <= CARD_LINE for x in lines)


def test_a_kindler_view_names_the_source_of_its_levels(tmp_path, monkeypatch):
    from server.al.plug import progression as view
    _snapshot_file(tmp_path)
    core = _Core(tmp_path)
    _attach(core)
    core.state.level = 14
    monkeypatch.setattr(view.Holder, "_kindler_tab", lambda self: ("t", "x", True, "k", 1))
    monkeypatch.setattr(view.Holder, "_kindler", lambda self, tab: {
        "plan": {"stages": [{"skills": [{"name": "Frost Bomb", "supports": []}], "gems": []}]},
        "stage": 0, "label": "x"})
    for calc, said in ((True, words.LEVELS_FROM), (False, words.NEED_CALC)):
        core.calc = calc
        holder = view.Holder(core)
        holder.tick()
        assert holder.get()["source"] == "kindler"
        assert holder.get()["note"].count(said) == 1


# -- only a plan in use is this character's (second review of GEM-LEVEL) --------


def _gem_steps(core):
    return [s["text"] for s in core.progression.get()["next"] if s["kind"] == "gem-unlock"]


@pytest.mark.parametrize("in_use", [False, True])
def test_a_new_character_never_gets_another_ones_kindler_gems(kindled, in_use):
    core = kindled
    if in_use:
        assert core.use()[0] == 200
        _pass(core)
    core.say(RELOG, _level(14, "Newcomer"))
    for _ in range(3):
        _pass(core)
    assert core.builds.character == "Newcomer" and core.builds.build is None
    # the view may still show the generated plan; it is not hers
    assert core.progression.get()["source"] == "kindler"
    assert _texts(core) == [] and _gem_steps(core) == []
    assert core.last_eval.ctx_extra["plan_gems"]() == []
    # back to the one who has it in use: her plan's gem, once
    core.say(RELOG, _level(14, "Emberwright"))
    _pass(core)
    texts = _texts(core)
    assert len(texts) == 1 and ("Flame Wall" in texts[0]) != in_use, texts
    assert bool(core.last_eval.ctx_extra["plan_gems"]()) is in_use
    if in_use:
        assert "Hammer Swing" in texts[0] or "Ground Crack" in texts[0]
        assert _gem_steps(core)


def test_a_plan_put_in_use_starts_silent_and_then_counts(kindled):
    core = kindled
    core.use()
    _pass(core)
    assert _texts(core) == []
    core.say(_level(14, "Emberwright"))
    assert len(_texts(core)) == 1 and "Flame Wall" not in _texts(core)[0]


# -- a relog whose level line comes before any zone line (GEM-STAGE-RELOG) ------


GROUND = "Level 7 opens your plan's Ground Crack; attributes are not checked."


def _zone(core, area, level, name):
    core.say({"type": "area_generated", "area_id": area, "area_level": level, "seed": 1},
             {"type": "scene_changed", "scene": name})


def _at_level_6(core):
    """Emberwright's plan in use at level 6, the last of its first stage; the
    next stage (to level 12, placed by Act 2) brings Ground Crack, which
    opens at level 7. No zone line yet."""
    core.gem_unlock.path.write_text(json.dumps(_doc(
        {"Hammer Swing": 1, "Ground Crack": 5, "Flame Wall": 5, "Frost Bomb": 5})) + "  ",
        encoding="utf-8")
    core.gem_unlock.levels.curve = {5: 7}
    assert core.use()[0] == 200
    core.state.level = 6
    _pass(core)


@pytest.mark.parametrize("login", [RELOG, {"type": "log_opened"}])
def test_a_level_line_before_the_zone_line_names_the_next_stages_gem_once(kindled, login):
    core = kindled
    _at_level_6(core)
    core.say(login, _level(7, "Emberwright"))
    _pass(core)
    assert _gem_steps(core) == ["Level 7 opens Ground Crack, if attributes allow"]
    assert _texts(core) == [GROUND]
    card = core.state.snapshot()["card"]
    assert card["kind"] == "gem" and "Ground Crack" in card["line2"] + card["line3"]
    _zone(core, "G2_1", 16, "Second Act Zone")
    _pass(core)
    _pass(core)
    assert _texts(core) == [GROUND]
    # the same lines again: nothing new
    core.say(login, _level(7, "Emberwright"))
    _pass(core)
    _zone(core, "G2_1", 16, "Second Act Zone")
    _pass(core)
    assert _texts(core) == [GROUND]


def test_a_zone_line_that_places_the_next_stage_names_the_new_levels_gem_once():
    st, clock = _state(build_gems=None)

    def show(stage, *gems):
        st.set_gem_unlock(gems=list(gems), owner="Emberwright", stage=("p", stage))
    _feed(st, clock, _level(14), at=T0)
    show(None, "Spark")                  # placed by level alone: no zone yet
    st.apply(dict(RELOG, recv_ts=T0 + 40))
    _feed(st, clock, _level(15), at=T0 + 50)
    show(None, "Spark")
    assert _rows(st) == []
    clock.t = T0 + 90                    # the level-up's own card time is over
    show(1, "Spark", "Arcane Surge", "Frost Bomb")
    text = ("Your plan's new stage adds Arcane Surge, already open at level 15; "
            "attributes are not checked.")
    assert [r["text"] for r in _rows(st)] == [text]  # Frost Bomb opened earlier
    card = _card(st, T0 + 90)
    assert (card["head"], card["line2"], card["line3"]) == ("New plan stage: 1 gem",
                                                            "Arcane Surge", "")
    show(1, "Spark", "Arcane Surge", "Frost Bomb")
    _feed(st, clock, _level(15))
    show(1, "Spark", "Arcane Surge", "Frost Bomb")
    assert len(_rows(st)) == 1


@pytest.mark.parametrize("before", [None, ("q", None)])
def test_a_plan_put_in_use_after_the_level_up_stays_silent(before):
    st, clock = _state(build_gems=None)
    st.set_gem_unlock(gems=["Spark"], owner="Emberwright", stage=before)
    _feed(st, clock, _level(13), _level(14))
    st.set_gem_unlock(gems=["Frost Bomb"], owner="Emberwright", stage=("p", None))
    st.set_gem_unlock(gems=["Frost Bomb"], owner="Emberwright", stage=("p", 1))
    assert _rows(st) == []


def test_two_level_lines_before_the_plan_is_read_lose_no_gem():
    st, clock = _state(build_gems=None)
    _feed(st, clock, _level(13))
    st.set_gem_unlock(gems=["Spark"], owner="Emberwright", stage=("p", None))
    _feed(st, clock, _level(14), _level(15))
    st.set_gem_unlock(gems=["Frost Bomb", "Arcane Surge"], owner="Emberwright",
                      stage=("p", None))
    assert [r["text"] for r in _rows(st)] == [
        "Level 15 opens your plan's Frost Bomb and Arcane Surge; attributes are not checked."]


def test_the_last_characters_zone_never_places_the_next_ones_stage(kindled):
    core = kindled
    _at_level_6(core)
    core.say(RELOG, _level(13, "Frostwright"))
    _zone(core, "G2_1", 16, "Second Act Zone")
    _pass(core)
    core.say(RELOG, _level(7, "Emberwright"))
    _pass(core)
    assert core.state.area_id == "G2_1"  # still Frostwright's
    assert core.progression.shown()[2][1] is None
    assert _texts(core) == [GROUND]
    # her own zone line, even of the same area, places it; nothing twice
    _zone(core, "G2_1", 16, "Second Act Zone")
    _pass(core)
    assert core.progression.shown()[2][1] == 1
    assert _texts(core) == [GROUND]
