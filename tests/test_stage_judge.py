"""STARTER-PLAN item 7 (decision 0096): a Kindler stage the character is in
is judged as the current plan; the calc waits until its end is near."""

import dataclasses

import judge_fixtures as jf
from server.al import state
from server.al.text import itemcheck as words
from server.al.theorycraft import evaluate, live, model, store, weights, worngear
from test_item_judge import CountingCalc, check, gloves, worn


@dataclasses.dataclass(frozen=True)
class _StageBuild(model.Build):
    """What the judge reads of a Kindler stage (theorycraft/buildsource.py)."""

    current_from: int = 1


def _stage(since=16):
    """A stage for levels 16 to 31, or current from `since`."""
    b = jf.build(31)
    return _StageBuild(**{f.name: getattr(b, f.name) for f in dataclasses.fields(model.Build)},
                       current_from=since)


def test_a_current_stage_has_no_ahead_words_and_no_calc(tmp_path):
    b, calc = _stage(), CountingCalc()
    r = check(gloves(80), b, worn(tmp_path, b, Gloves=gloves(40)), calc=calc, level=21)
    assert (r["verdict"], r["plan_ahead"], r["calc_waits"], calc.calls) == (
        "upgrade", False, True, 0)
    assert r["calc"]["notice"] == evaluate.NOTICE_STAGE_LATER
    assert evaluate.NOTICE_STAGE_LATER in words.CALC_NOTICE_TEXT
    r = check(gloves(80), b, None, calc=calc, level=21)
    assert (r["error"], r["plan_ahead"]) == ("slot unknown", False)


def test_the_calc_runs_near_the_end_of_the_stage(tmp_path):
    b, calc = _stage(), CountingCalc()
    r = check(gloves(80), b, worn(tmp_path, b, Gloves=gloves(40)), calc=calc, level=26)
    assert calc.calls and r["calc_waits"] is False


def test_only_the_range_or_the_place_makes_a_stage_current():
    assert evaluate.plan_ahead(_stage(), 14) is True
    assert evaluate.plan_ahead(_stage(1), 14) is False
    assert evaluate.plan_ahead(jf.build(31), 21) is True  # a pasted plan, gear or not


def test_the_level_up_that_opens_the_calc_checks_the_item_again(tmp_path):
    calc, st = CountingCalc(), state.SessionState()
    st.character, st.level = jf.CHARACTER, 21
    builds = store.BuildStore(store.default_path(tmp_path), per_character=True)
    builds.character_of = lambda: st.character
    builds.sync()
    gear = worngear.WornGear(tmp_path / worngear.FILE_NAME)
    assert gear.wear(jf.CHARACTER, gloves(40))
    last = live.attach(builds, weights.WeightsStore(tmp_path / "w.json"), st,
                       calc=lambda: calc, worn=gear)
    builds.use_override(_stage(), "Ranger starter")
    last.run(gloves(80))
    last.level_changed()
    assert calc.calls == 0 and last.last_result["calc_waits"] is True
    st.level = 26
    assert last.level_changed() is True
    assert calc.calls and last.last_result["calc_waits"] is False
