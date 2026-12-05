"""TC-CONFIG-HONEST (decision 0105): the build's DPS with none of its PoB
condition check boxes, and the two that add the most.

A fake calc stands in for the bridge: its load_read reads the composed
copy's ticked conditions back (rotxml.set_conditions) and answers a DPS
from an invented table, so every number here is the fake "PoB" output.
Synthetic PoB2 build XML only.
"""

import threading

import pytest

from server.al.plug import confighonest as plug
from server.al.text import confighonest as words
from server.al.theorycraft import confighonest as ch
from server.al.theorycraft import rotxml

BASE_DPS = 1000.0
ADDS = {"conditionEnemyShocked": 300.0, "conditionFullLife": 50.0,
        "conditionOnConsecratedGround": 120.0, "conditionLowLife": 0.0}


def build_xml(conds=("conditionEnemyShocked", "conditionFullLife",
                     "conditionOnConsecratedGround", "conditionLowLife"), extra=""):
    inputs = "".join('\t\t\t<Input name="%s" boolean="true"/>\n' % c for c in conds)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<PathOfBuilding2>\n'
            '\t<Build level="70" className="Witch" ascendClassName="None" '
            'mainSocketGroup="1" viewMode="CALCS">\n'
            '\t</Build>\n'
            '\t<Skills>\n'
            '\t\t<Skill enabled="true" mainActiveSkill="1">\n'
            '\t\t\t<Gem nameSpec="Strike A" skillId="X0" level="20" quality="0" enabled="true"/>\n'
            '\t\t</Skill>\n'
            '\t</Skills>\n'
            '\t<Config activeConfigSet="1">\n'
            '\t\t<ConfigSet id="1" title="Default">\n'
            '\t\t\t<Input name="enemyIsBoss" string="Pinnacle"/>\n'
            '\t\t\t<Input name="usePowerCharges" boolean="true"/>\n'
            + inputs + extra +
            '\t\t</ConfigSet>\n'
            '\t</Config>\n'
            '\t<Notes>x</Notes>\n'
            '</PathOfBuilding2>\n')


class FakeCalc:
    def __init__(self, fail_at=None, on_load=None):
        self.loads = []
        self.fail_at = fail_at
        self.on_load = on_load

    def load_read(self, xml, keys):
        self.loads.append(xml)
        assert "FullDPS" in keys
        if self.fail_at is not None and len(self.loads) == self.fail_at:
            raise RuntimeError("bridge died")
        if self.on_load is not None:
            self.on_load(len(self.loads))
        ticked = rotxml.set_conditions(xml)
        # every copy keeps the build's other inputs
        assert '<Input name="usePowerCharges" boolean="true"/>' in xml
        assert '<Input name="enemyIsBoss" string="Pinnacle"/>' in xml
        dps = BASE_DPS + sum(ADDS.get(c, 0.0) for c in ticked)
        return {"FullDPS": dps, "Life": 1}, {"found": True}


# -- the read


def test_read_loads_base_then_one_copy_per_condition():
    calc = FakeCalc()
    doc = ch.read(calc.load_read, build_xml())
    assert doc["state"] == ch.FINAL and doc["loads"] == 5
    assert doc["base"] == BASE_DPS
    assert [rotxml.set_conditions(x) for x in calc.loads] == [
        (), ("conditionEnemyShocked",), ("conditionFullLife",),
        ("conditionOnConsecratedGround",), ("conditionLowLife",)]
    assert doc["conditions"] == [
        {"name": "conditionEnemyShocked", "dps": 1300.0},
        {"name": "conditionFullLife", "dps": 1050.0},
        {"name": "conditionOnConsecratedGround", "dps": 1120.0},
        {"name": "conditionLowLife", "dps": 1000.0}]
    assert ch.top(doc) == [
        {"name": "conditionEnemyShocked", "dps": 1300.0, "pct": 30.0},
        {"name": "conditionOnConsecratedGround", "dps": 1120.0, "pct": 12.0}]


def test_a_build_with_no_ticked_condition_loads_nothing():
    calc = FakeCalc()
    doc = ch.read(calc.load_read, build_xml(conds=()))
    assert doc["state"] == ch.FINAL and doc["loads"] == 0 and doc["base"] is None
    assert calc.loads == [] and ch.top(doc) == []


def test_not_a_build_fails():
    assert ch.read(FakeCalc().load_read, "<x/>")["state"] == ch.FAILED
    assert ch.read(FakeCalc().load_read, None)["why"] == "build"


def test_at_most_eight_loads():
    conds = tuple("conditionThing%s" % c for c in "ABCDEFGHIJ")
    calc = FakeCalc()
    doc = ch.read(calc.load_read, build_xml(conds=conds))
    assert len(calc.loads) == ch.MAX_LOADS == 8
    assert doc["state"] == ch.PARTIAL and doc["why"] == ch.WHY_LOADS
    assert [c["name"] for c in doc["conditions"]] == list(conds[:7])
    assert doc["unread"] == list(conds[7:])


def test_time_cap_and_cancel_stop_before_the_next_call():
    t = [0.0]
    calc = FakeCalc(on_load=lambda n: t.__setitem__(0, t[0] + 5.0))
    doc = ch.read(calc.load_read, build_xml(), clock=lambda: t[0])
    assert doc["state"] == ch.PARTIAL and doc["why"] == ch.WHY_TIME
    assert len(calc.loads) == 2
    flag = []
    calc = FakeCalc(on_load=lambda n: flag.append(1))
    doc = ch.read(calc.load_read, build_xml(), cancelled=lambda: bool(flag))
    assert doc["why"] == ch.WHY_CANCEL and len(calc.loads) == 1


def test_a_calc_failure_is_a_failed_read():
    doc = ch.read(FakeCalc(fail_at=3).load_read, build_xml())
    assert doc["state"] == ch.FAILED and doc["why"] == "calc"
    assert doc["base"] is None and doc["conditions"] == []


def test_no_dps_output_fails():
    def load_read(xml, keys):
        return {"Life": 5}, {"found": True}
    doc = ch.read(load_read, build_xml())
    assert doc["state"] == ch.FAILED and doc["why"] == "outputs" and doc["loads"] == 1


def test_top_leaves_out_what_adds_nothing_and_ties_by_name():
    doc = {"base": 100.0, "conditions": [
        {"name": "conditionBb", "dps": 150.0}, {"name": "conditionAa", "dps": 150.0},
        {"name": "conditionCc", "dps": 90.0}, {"name": "bad", "dps": 999.0}]}
    assert [r["name"] for r in ch.top(doc)] == ["conditionAa", "conditionBb"]
    assert ch.top({"base": 0, "conditions": doc["conditions"]}) == []
    assert ch.top(None) == []


# -- the Reader


def test_reader_caches_per_build_hash_and_pin():
    calc = FakeCalc()
    r = ch.Reader(calc=lambda: calc, pin=lambda: "pin1")
    first = r.want(build_xml(), wait=True)
    assert first["state"] == ch.FINAL and len(calc.loads) == 5
    assert r.want(build_xml(), wait=True)["result"] is first["result"]
    assert len(calc.loads) == 5
    r.want(build_xml(conds=("conditionFullLife",)), wait=True)
    assert len(calc.loads) == 7


def test_reader_off_without_a_calc():
    assert ch.Reader(calc=lambda: None).want(build_xml())["state"] == ch.OFF
    assert ch.Reader(calc=lambda: object()).want(build_xml())["state"] == ch.OFF


def test_reader_runs_on_its_own_worker_and_a_press_cancels():
    gate, entered = threading.Event(), threading.Event()

    def on_load(n):
        entered.set()
        gate.wait(5)
    calc = FakeCalc(on_load=on_load)
    r = ch.Reader(calc=lambda: calc)
    ans = r.want(build_xml())
    assert ans["state"] == ch.PENDING
    assert entered.wait(5)
    assert r._thread is not threading.current_thread()
    assert r.cancel() is True
    gate.set()
    r.join(5)
    got = r.result(ans["key"])
    assert got["state"] == ch.PARTIAL and got["result"]["why"] == ch.WHY_CANCEL
    assert len(calc.loads) == 1
    # a cancelled read is asked again, and then finishes
    calc.on_load = None
    r.want(build_xml(), wait=True)
    assert r.result(ans["key"])["state"] == ch.FINAL


# -- the words


def test_condition_words_come_from_the_pob_name():
    assert words.condition_words("conditionEnemyShocked") == "enemy shocked"
    assert words.condition_words("conditionFullLife") == "full life"
    assert words.condition_words("enemyIsBoss") == ""


def test_rows():
    doc = ch.read(FakeCalc().load_read, build_xml())
    rows = words.rows(ch.FINAL, doc, ch.top(doc))
    # the second item does not fit whole: it is dropped, never cut
    assert rows == ["DPS with PoB conditions off: 1,000",
                    "Biggest DPS gains: enemy shocked +30%"]
    assert all(len(r) <= words.ROW_MAX and r.isascii() and "!" not in r for r in rows)
    two = [{"name": "conditionEnemyShocked", "pct": 30.0},
           {"name": "conditionFullLife", "pct": 0.4}]
    assert words.rows(ch.FINAL, {"base": 2e6}, two) == [
        "DPS with PoB conditions off: 2,000,000",
        "Biggest DPS gains: enemy shocked +30%"]  # "full life under +1%" does not fit
    short = [{"name": "conditionFullLife", "pct": 5.2}, {"name": "conditionLowLife", "pct": 2}]
    assert words.rows(ch.FINAL, {"base": 10}, short)[1] == \
        "Biggest DPS gains: full life +5%, low life +2%"
    long_one = [{"name": "condition" + "Word" * 12, "pct": 9}]
    row = words.rows(ch.FINAL, {"base": 10}, long_one)[1]
    assert len(row) <= words.ROW_MAX and row.endswith(words.CLIP)
    assert words.rows(ch.PARTIAL, {"base": 1000.0}, []) == [
        "DPS with PoB conditions off: 1,000 (partial)",
        "PoB stopped before every condition was read."]
    assert words.rows(ch.FINAL, {"base": 1000.0}, []) == [
        "DPS with PoB conditions off: 1,000", "No ticked condition adds DPS in PoB."]
    for state in (ch.OFF, ch.PENDING, ch.FAILED):
        assert words.rows(state, doc, ch.top(doc)) == []
    assert words.rows(ch.FINAL, {"base": None}, []) == []


def test_the_copy_sheet_lists_every_template():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    sheet = (root / "docs" / "design" / "copy" / "confighonest.md").read_text(encoding="ascii")
    for name in dir(words):
        v = getattr(words, name)
        if isinstance(v, str) and name.isupper():
            assert f"`{v}`" in sheet, name


# -- the plug


class FakeState:
    def __init__(self):
        self.published = []

    def publish(self, key, view):
        self.published.append((key, view))


class FakeCore:
    def __init__(self, xml, calc):
        self.state = FakeState()
        self.builds = type("B", (), {})()
        self.builds.build = type("Build", (), {"raw_xml": xml})()
        self.tc_calc = calc
        self.press_hooks = []
        self.ticks = []

    def add_tick(self, name, fn):
        self.ticks.append((name, fn))


class SyncReader(ch.Reader):
    def want(self, xml, wait=False):
        return super().want(xml, wait=True)


def test_plug_publishes_rows_after_a_build_load_with_no_click():
    calc = FakeCalc()
    core = FakeCore(build_xml(), calc)
    plug.attach(core)
    assert [n for n, _ in core.ticks] == ["config_honest"]
    assert core.press_hooks == [core.config_honest.on_press]
    holder = core.config_honest
    holder.reader = SyncReader(calc=holder._calc)
    holder.tick()
    key, view = core.state.published[-1]
    assert key == "config_honest" and view["state"] == ch.FINAL
    assert view["rows"][0] == "DPS with PoB conditions off: 1,000"
    holder.tick()
    assert len(calc.loads) == 5  # cached: the same build loads nothing again
    # a new build (a spec change rewrites the XML) runs again by itself
    core.builds.build = type("Build", (), {"raw_xml": build_xml(conds=("conditionFullLife",))})()
    holder.tick()
    assert len(calc.loads) == 7
    # no build: the view goes
    core.builds.build = None
    holder.tick()
    assert core.state.published[-1] == ("config_honest", None)


def test_plug_holds_after_a_press_and_never_publishes_with_the_calc_off():
    t = [100.0]
    calc = FakeCalc()
    core = FakeCore(build_xml(), calc)
    holder = plug.Holder(core, reader=SyncReader(calc=lambda: core.tc_calc),
                         clock=lambda: t[0])
    holder.on_press("text", 1.0)
    holder.tick()
    assert calc.loads == [] and core.state.published == []
    t[0] += plug.PRESS_HOLD_S
    holder.tick()
    assert len(calc.loads) == 5
    off = FakeCore(build_xml(), None)
    h2 = plug.Holder(off, reader=SyncReader(calc=lambda: None))
    h2.tick()
    assert off.state.published == [] and h2.get() is None


def test_plug_cancels_and_starts_no_load_while_the_game_is_idle():
    # AUDIT-61-CALC-IDLE-READS: an idle game (decision 0029) cancels a read
    # in flight and starts no load, so TC-CALC-IDLE's reap is not undone;
    # the read resumes by itself once the game wakes.
    calc = FakeCalc()
    core = FakeCore(build_xml(), calc)
    idle = [True]
    core.game_idle = lambda: idle[0]
    reader = SyncReader(calc=lambda: core.tc_calc)
    cancels = []
    real_cancel = reader.cancel
    reader.cancel = lambda: (cancels.append(1), real_cancel())[1]
    holder = plug.Holder(core, reader=reader)
    holder.tick()
    holder.tick()
    assert calc.loads == [] and core.state.published == []
    assert len(cancels) >= 1
    idle[0] = False
    holder.tick()
    assert len(calc.loads) == 5
    assert core.state.published[-1][1]["state"] == ch.FINAL
    # a broken idle read counts as not idle
    core.game_idle = lambda: 1 / 0
    assert holder.game_idle() is False


def test_item_check_is_unchanged():
    import inspect
    from server.al.theorycraft import delta, evaluate, press
    for mod in (delta, evaluate, press):
        assert "confighonest" not in inspect.getsource(mod)


@pytest.mark.parametrize("mod", [ch, words, plug])
def test_modules_run_nothing_and_fetch_nothing(mod):
    import inspect
    text = inspect.getsource(mod)
    for word in ("subprocess", "urllib", "socket", "open(", "eval(", "exec("):
        assert word not in text
