"""A build Path of Building refuses to load (decision 0022, amendment of
2026-12-24): no numbers from it, no process started again and again for it,
and the player reads why. The bridge runs against the fake; the live cases
are in tests/test_tc_bridge.py.
"""

import dataclasses
import logging
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from server.al import playview
from server.al.core import Core
from server.al.plug import calcwhy
from server.al.text import refused as text
from server.al.text.itemcheck import CALC_CACHED_TEXT, CALC_NOTICE_TEXT
from server.al.theorycraft import bridge, health, model, pobout, refused, specfollow
from server.al.theorycraft.cardparts import refusedbuild
from spec_follow_util import spec_xml

ROOT = Path(__file__).resolve().parents[1]
FAKE = ROOT / "tests" / "fixtures" / "tc_bridge" / "fake_bridge.py"
GOOD = '<PathOfBuilding2><Build level="1" targetVersion="0_1"/></PathOfBuilding2>'
NEWER = GOOD.replace("</Path", '<Tree><Spec title="a" treeVersion="9_9"/></Tree></Path')
ODD = "<PathOfBuilding2><refused/></PathOfBuilding2>"


@pytest.fixture(autouse=True)
def _nothing_refused():
    refused.clear()
    yield
    refused.clear()


@pytest.fixture
def fake(tmp_path):
    marker = tmp_path / "starts.txt"
    b = bridge.Bridge([sys.executable, "-I", str(FAKE)], cwd=str(tmp_path), timeout=10.0,
                      env=dict(os.environ, ALB_FAKE_MARKER=str(marker)),
                      env_allow=("ALB_FAKE_MARKER",))
    b.starts = lambda: marker.read_text(encoding="ascii").count("start")
    yield b
    b.close()


def test_a_newer_build_starts_path_of_building_once(fake):
    copy = NEWER.replace('level="1"', 'level="2"')  # a composed copy of it
    for xml in (NEWER, NEWER, copy, NEWER):
        with pytest.raises(bridge.BuildRefused):
            fake.load_build(xml)
        assert not fake.running() and fake.starts() == 1
    assert fake.load_build(GOOD) and fake.starts() == 2
    with pytest.raises(bridge.BuildRefused):
        fake.load_build(NEWER)
    assert fake.running() and fake.starts() == 2  # a good build's process stays


def test_any_other_refusal_is_asked_again_later(fake, monkeypatch):
    for _ in range(3):
        with pytest.raises(bridge.BuildRefused):
            fake.load_build(ODD)
    assert fake.starts() == 1
    monkeypatch.setattr(refused, "RETRY_S", 0.0)
    with pytest.raises(bridge.BuildRefused):
        fake.load_build(ODD)
    assert fake.starts() == 2


def test_the_memory_is_bounded_and_forgets():
    for i in range(refused.MAX_KEPT + 5):
        refused.note("<a n='%d'/>" % i)
    assert len(refused._kept) == refused.MAX_KEPT
    refused.note(ODD)
    assert refused.blocked(ODD) == refused.OTHER
    refused.loaded(ODD)
    assert refused.blocked(ODD) is None
    refused.note(NEWER, refused.NEWER, ("tree", "9_9"))
    refused.component("pob-1")
    refused.note(NEWER, refused.NEWER, ("tree", "9_9"))
    refused.component("pob-1")
    assert refused.blocked(NEWER) == refused.NEWER
    refused.component("pob-2")
    assert refused.blocked(NEWER) is None


def test_a_mark_the_build_does_not_carry_blocks_no_other_build():
    refused.note(ODD, refused.NEWER, ("tree", "9_9"))
    assert refused.blocked(NEWER) is None and refused.blocked(ODD) == refused.NEWER


def test_a_missing_target_version_is_its_own_mark():
    bare = GOOD.replace(' targetVersion="0_1"', "")
    refused.note(bare, refused.OTHER, ("target", ""))
    assert refused.blocked(bare.replace('"1"', '"7"')) == refused.OTHER
    assert refused.blocked(GOOD) is None


def _saved(tree="0_4"):
    xml = spec_xml(["Level 1-30", "Endgame"], 2).replace('treeVersion="0_3"',
                                                         f'treeVersion="{tree}"')
    return model.parse(xml.replace(
        'ascendClassName="None"/>',
        'ascendClassName="None"><PlayerStat stat="Life" value="1887"/></Build>'))


@pytest.mark.parametrize("why", [refused.NEWER, refused.OTHER])
def test_the_build_cards_say_why(why):
    b = _saved("9_9")
    assert b.stats
    followed = specfollow.follow(b, 21)
    assert followed.stats == {}
    assert health.stats_note(followed, True) == health.OTHER_TREE_PENDING
    refused.note(b.raw_xml, why, ("tree", "9_9"))
    h = health.health(b, None, True)
    assert h["message"] == text.BUILD[why] and h["calc_pending"] is False and h["values"]
    assert h["calc_refused"] is True
    empty = dataclasses.replace(b, stats={})
    assert health.health(empty, None, True)["message"] == text.BUILD[why]
    assert health.stats_note(followed, True) == text.OTHER_TREE[why]
    assert health.health(followed, None, True)["message"] == text.OTHER_TREE[why]
    # with the calc off the reason is not the player's question
    assert health.health(b)["message"] is None
    assert health.stats_note(followed) == health.OTHER_TREE_OFF


@pytest.mark.parametrize("why", [refused.NEWER, refused.OTHER])
def test_the_item_card_says_why(why):
    b = _saved("9_9")
    ctx = {"build": b, "result": {"calc": {"notice": "failed"}}}
    assert refusedbuild.compute(ctx) is None
    refused.note(b.raw_xml, why, ("tree", "9_9"))
    value = refusedbuild.compute(ctx)
    for table in (CALC_NOTICE_TEXT, CALC_CACHED_TEXT):
        out = {"calc": table["failed"]}
        refusedbuild.words(value, {}, out)
        assert out["calc"].endswith("are not shown because " + text.CARD[why])
        assert "reached" not in out["calc"] and "again" not in out["calc"]
    for notice in ("off", "implausible", None):
        assert refusedbuild.compute(dict(ctx, result={"calc": {"notice": notice}})) is None


def test_the_build_view_logs_a_failing_build_once(caplog):
    now = [0.0]

    def calc():
        raise AssertionError

    def raw(build, keys):
        raise bridge.BuildRefused("no")

    calc.raw = raw
    cache = pobout.OutputsCache(lambda: calc, ["Life"], clock=lambda: now[0], sync=True)
    b = _saved()
    with caplog.at_level(logging.WARNING, logger="al.theorycraft"):
        for _ in range(4):
            assert cache.get(b) is None
            now[0] += pobout.RETRY_S + 1
    assert len(caplog.records) == 1


def _view(raw):
    """(cache, build, clock, repaints): each repaint reads the outputs again
    and once more later, the way the core's build view does."""
    b, now, repaints = _saved("9_9"), [0.0], []

    def calc():
        raise AssertionError

    def ready():
        repaints.append(refused.why(b))
        assert len(repaints) < 9, "a repaint loop"
        cache.get(b)

    calc.raw = raw
    cache = pobout.OutputsCache(lambda: calc, ["Life"], on_ready=ready,
                                clock=lambda: now[0], sync=True)
    return cache, b, now, repaints


def test_the_first_refusal_repaints_the_build_cards_once():
    calls = []

    def raw(build, keys):
        calls.append(1)
        refused.note(build.raw_xml, refused.NEWER, ("tree", "9_9"))
        raise bridge.BuildRefused("no")

    cache, b, now, repaints = _view(raw)
    for _ in range(5):
        cache.get(b)
        cache.get(b)
        now[0] += pobout.RETRY_S + 1
    assert repaints == [refused.NEWER] and len(calls) == 5  # one ask a minute


def test_a_refusal_after_another_failure_repaints_too():
    calls = []

    def raw(build, keys):
        calls.append(1)
        if len(calls) > 1:
            refused.note(build.raw_xml, refused.NEWER, ("tree", "9_9"))
        raise bridge.BridgeError("no")

    cache, b, now, repaints = _view(raw)
    for _ in range(4):
        cache.get(b)
        now[0] += pobout.RETRY_S + 1
    assert repaints == [None, refused.NEWER]


@pytest.mark.parametrize("why", [refused.NEWER, refused.OTHER, None])
def test_the_breakdown_popover_says_why(why):
    b = _saved("9_9")

    def read(build, stat):
        if why:
            refused.note(b.raw_xml, why, ("tree", "9_9"))
        raise bridge.BridgeError("no")

    core = SimpleNamespace(tc_calc=SimpleNamespace(why=read), builds=SimpleNamespace(build=b))
    got = calcwhy.Holder(core, start=lambda fn: fn()).ask("dps")
    assert got["state"] == calcwhy.FAILED and got["groups"] == []
    assert got["note"] == (text.WHY[why] if why else calcwhy.words.FAILED)


def test_plays_build_line_never_claims_path_of_building_numbers(tmp_path):
    core = Core(runtime=tmp_path / "rt", log_path=str(tmp_path / "none.txt"), tail=False)
    try:
        core.tc_calc_enabled = lambda: True
        b = core.builds.build = _saved("9_9")
        core.tick_sources(0.0)
        assert core.state.sources["calc_refused"] is False
        snap = {"build": {"loaded": True, "class_name": "Monk", "level": 60}, "level": 60}
        assert playview.build_view(dict(snap, sources=core.state.sources))["row2"] == \
            playview.BUILD_CALC_ON
        refused.note(b.raw_xml, refused.NEWER, ("tree", "9_9"))
        core.tick_sources(1.0)
        assert core.state.sources["calc_refused"] is True
        assert playview.build_view(dict(snap, sources=core.state.sources))["row2"] == \
            playview.BUILD_CALC_OFF
    finally:
        core.close()


def test_every_text_is_on_the_copy_sheet():
    sheet = (ROOT / "docs/design/copy/refused.md").read_text(encoding="ascii")
    rows = [line for line in sheet.splitlines() if line.startswith("- `")]
    want = [f"- `{t[why]}` ({why})" for t in (text.CARD, text.BUILD, text.OTHER_TREE,
                                                          text.WHY)
            for why in ("newer", "other")]
    assert rows[:-1] == want
    page = (ROOT / "web/health.js").read_text(encoding="utf-8").replace('" +\n    "', "")
    assert f'var NO_CALC_REFUSED = "{rows[-1][3:-1]}";' in page
