"""TC-WORN-GAP (decision 0106): the worn gear against the plan, per slot.

Each worn item (decision 0052) is swapped into the active build's slot
through the calc and ranked by the decision 0024 blend; the Build card shows
'Biggest gap: <slot>, about N percent DPS / EHP behind the plan', at most 3
slots. A linear fake calc and a fake core only: no bridge, no clipboard, no
network, every file under tmp_path. Item texts are synthetic.
"""

import re
import threading
import types
from pathlib import Path

from server.al.plug import worngap as plug
from server.al.text import worngap as words
from server.al.theorycraft import delta as delta_mod
from server.al.theorycraft import evaluate as tc_evaluate
from server.al.theorycraft import item as item_parser
from server.al.theorycraft import model, worngear
from server.al.theorycraft import worngap
from tc_eval_fixtures import EVAL_BUILD_XML as EVAL_XML

ROOT = Path(__file__).resolve().parents[1]

DPS_PER = {"adds # to # lightning damage to attacks": 2.0, "#% increased attack speed": 3.0}
EHP_PER = {"+# to maximum life": 10.0, "+#% to cold resistance": 20.0,
           "+#% to lightning resistance": 20.0, "+#% to fire resistance": 20.0}

# within five levels of the test character (evaluate.PLAN_LEVELS)
EVAL_BUILD_XML = EVAL_XML.replace('level="80"', 'level="45"')


class FakeCalc:
    """dps / ehp linear in the gear's summed stats; records each swap."""

    def __init__(self, fail_on=None, unusable=None, gate=None):
        self.calls = []
        self.fail_on = fail_on
        self.unusable = unusable
        self.gate = gate
        self.entered = threading.Event()

    def __call__(self, build, swaps):
        self.calls.append(dict(swaps))
        self.entered.set()
        if self.gate is not None:
            assert self.gate.wait(10), "the test never opened the gate"
        if self.fail_on is not None and (self.fail_on in swaps or self.fail_on == "base"):
            raise RuntimeError("bridge gone")
        gear = {slot: it.text for slot, it in build.gear.items()}
        gear.update(swaps)
        dps, ehp = 100.0, 1000.0
        for text in gear.values():
            for key, value in tc_evaluate.stats_of(item_parser.parse(text)).items():
                dps += DPS_PER.get(key.lower(), 0) * value
                ehp += EHP_PER.get(key.lower(), 0) * value
        out = {"dps": dps, "ehp": ehp}
        if self.unusable is not None and self.unusable in swaps:
            out["weapon_unusable"] = {"skill": "Some Skill"}
        return out


def _ring(life, cold=0):
    extra = "+%d%% to Cold Resistance\n" % cold if cold else ""
    return ("Item Class: Rings\nRarity: Rare\nWorn Loop\nExample Ring\n--------\n"
            "Item Level: 70\n--------\n+%d to maximum Life\n%s" % (life, extra))


GLOVES_BETTER = ("Item Class: Gloves\nRarity: Rare\nGood Grip\nExample Gloves\n--------\n"
                 "Item Level: 70\n--------\n+90 to maximum Life\n+30% to Cold Resistance\n")
GLOVES_WORSE = ("Item Class: Gloves\nRarity: Rare\nBad Grip\nExample Gloves\n--------\n"
                "Item Level: 70\n--------\n+10 to maximum Life\n")


def _build():
    return model.parse(EVAL_BUILD_XML)


def _store(tmp_path, items):
    store = worngear.WornGear(tmp_path / "worn_gear.json")
    for slot, text in items.items():
        assert store.wear("Hero", text, slot=slot) == slot
    return store


# --- the pure parts ----------------------------------------------------------------

def test_pairs_are_slots_with_both_a_worn_and_a_planned_item(tmp_path):
    store = _store(tmp_path, {"Ring 2": _ring(20), "Boots": GLOVES_WORSE.replace(
        "Gloves", "Boots")})
    pairs = worngap.pairs(_build(), store, "Hero")
    # Boots: worn but not in the plan; Gloves / Ring 1: planned, not worn
    assert [p[0] for p in pairs] == ["Ring 2"]
    assert "+20 to maximum Life" in pairs[0][1]
    assert worngap.pairs(_build(), store, "Someone else") == []
    assert worngap.pairs(None, store, "Hero") == []
    assert worngap.pairs(_build(), None, "Hero") == []


def test_measure_ranks_only_slots_behind_the_plan_by_the_blend(tmp_path):
    # Ring 2 plan: +80 life, 9 cold, 40 light, 40 fire; worn: +20 life
    # Gloves plan: +40 life, 20 cold; worn better; Ring 1 plan +20 life 7 cold
    store = _store(tmp_path, {"Ring 2": _ring(20), "Gloves": GLOVES_BETTER,
                              "Ring 1": _ring(5)})
    calc = FakeCalc()
    doc = worngap.measure(calc, _build(), worngap.pairs(_build(), store, "Hero"))
    assert doc["state"] == worngap.FINAL
    assert len(calc.calls) == 4  # base + one swap per pair
    assert calc.calls[0] == {}
    ranked = worngap.rank(doc)
    assert [g["slot"] for g in ranked] == ["Ring 2", "Ring 1"]
    first = ranked[0]
    assert first["dps"] == 0 and first["ehp"] > 0
    assert first["score"] < -delta_mod.SIDEGRADE_PCT
    # a slot inside the 1 percent band is no gap; a better worn item neither
    assert all(g["slot"] != "Gloves" for g in ranked)


def test_rank_keeps_at_most_three_slots_worst_first():
    doc = {"state": worngap.FINAL, "why": "", "calls": 6, "slots": [
        {"slot": s, "dps": 0.0, "ehp": e, "score": -e / 2}
        for s, e in (("Helmet", 4.0), ("Boots", 20.0), ("Belt", 8.0), ("Amulet", 30.0),
                     ("Gloves", 1.0))]}
    assert [g["slot"] for g in worngap.rank(doc)] == ["Amulet", "Boots", "Belt"]
    assert worngap.MAX_SLOTS == 3


def test_a_weapon_the_skill_cannot_use_or_a_failing_swap_is_left_out(tmp_path):
    store = _store(tmp_path, {"Ring 2": _ring(20), "Ring 1": _ring(5)})
    pairs = worngap.pairs(_build(), store, "Hero")
    doc = worngap.measure(FakeCalc(unusable="Ring 2"), _build(), pairs)
    assert doc["state"] == worngap.FINAL
    assert [g["slot"] for g in doc["slots"]] == ["Ring 1"]
    doc = worngap.measure(FakeCalc(fail_on="Ring 1"), _build(), pairs)
    assert [g["slot"] for g in doc["slots"]] == ["Ring 2"]


def test_a_failing_base_calc_fails_the_whole_read(tmp_path):
    store = _store(tmp_path, {"Ring 2": _ring(20)})
    doc = worngap.measure(FakeCalc(fail_on="base"), _build(),
                          worngap.pairs(_build(), store, "Hero"))
    assert doc["state"] == worngap.FAILED and doc["slots"] == []


def test_caps_and_a_cancel_make_a_partial_read(tmp_path):
    store = _store(tmp_path, {"Ring 2": _ring(20), "Ring 1": _ring(5),
                              "Gloves": GLOVES_WORSE})
    pairs = worngap.pairs(_build(), store, "Hero")
    calc = FakeCalc()
    doc = worngap.measure(calc, _build(), pairs, max_calls=2)
    assert doc["state"] == worngap.PARTIAL and doc["why"] == worngap.WHY_CALLS
    assert len(calc.calls) == 2 and len(doc["slots"]) == 1
    doc = worngap.measure(FakeCalc(), _build(), pairs, cancelled=lambda: True)
    assert doc["state"] == worngap.PARTIAL and doc["why"] == worngap.WHY_CANCEL
    ticks = iter([0.0, 0.0, 100.0, 100.0, 100.0, 100.0])
    doc = worngap.measure(FakeCalc(), _build(), pairs, clock=lambda: next(ticks))
    assert doc["state"] == worngap.PARTIAL and doc["why"] == worngap.WHY_TIME
    assert worngap.MAX_CALLS == delta_mod.MAX_PROBES


def test_the_key_follows_worn_gear_build_and_level_band(tmp_path):
    store = _store(tmp_path, {"Ring 2": _ring(20)})
    b = _build()
    pairs = worngap.pairs(b, store, "Hero")
    k = worngap.result_key(b.raw_xml, pairs, 41, "pin")
    assert k == worngap.result_key(b.raw_xml, pairs, 49, "pin")  # same band
    assert k != worngap.result_key(b.raw_xml, pairs, 51, "pin")  # band moved
    assert k != worngap.result_key(b.raw_xml + " ", pairs, 41, "pin")
    assert k != worngap.result_key(b.raw_xml, pairs, 41, "other pin")
    store.wear("Hero", _ring(25), slot="Ring 2")
    assert k != worngap.result_key(b.raw_xml, worngap.pairs(b, store, "Hero"), 41, "pin")


# --- the words ---------------------------------------------------------------------

def test_rows_name_the_biggest_gap_first_with_pob_figures():
    gaps = [{"slot": "Ring 2", "dps": 0.0, "ehp": 31.6, "score": -15.8},
            {"slot": "Boots", "dps": 12.4, "ehp": 4.2, "score": -8.3},
            {"slot": "Belt", "dps": 2.6, "ehp": 0.2, "score": -1.4}]
    rows = words.rows(gaps, partial=False)
    assert rows == ["Biggest gap: Ring 2, about 32 percent EHP behind the plan",
                    "Then: Boots, about 12 percent DPS / 4 percent EHP behind",
                    "Then: Belt, about 3 percent DPS behind"]
    assert words.rows([], partial=False) == []
    # only the slot name takes the ellipsis; the figures and "behind" stay
    long = words.rows([{"slot": "X" * 90, "dps": 100.0, "ehp": 100.0, "score": -100}])
    assert len(long[0]) == words.ROW_MAX
    assert long[0].endswith("..., about 100 percent DPS / 100 percent EHP behind the plan")
    part = words.rows(gaps, partial=True)
    assert len(part) == 3 and part[-1] == words.PARTIAL
    for r in rows + part:
        assert r.isascii() and "!" not in r and len(r) <= words.ROW_MAX


def test_the_copy_sheet_lists_every_template():
    sheet = (ROOT / "docs" / "design" / "copy" / "worngap.md").read_text(encoding="ascii")
    for name in ("FIRST", "NEXT", "BOTH", "DPS", "EHP", "PARTIAL"):
        assert "`%s`" % getattr(words, name) in sheet, name


# --- the plug ----------------------------------------------------------------------

class FakeState:
    def __init__(self):
        self.character = "Hero"
        self.level = 42  # band 41-50
        self.views = {}

    def publish(self, key, view):
        self.views[key] = view
        return True


class FakeCore:
    def __init__(self, tmp_path, calc, items, idle=False):
        self.state = FakeState()
        self.builds = types.SimpleNamespace(build=_build())
        self.worn = _store(tmp_path, items)
        self.tc_calc = calc
        self.idle = idle
        self.worn_on = True
        self.press_hooks = []
        self.ticks = []

    def worn_enabled(self):
        return self.worn_on

    def game_idle(self):
        return self.idle

    def add_tick(self, name, fn):
        self.ticks.append((name, fn))


def _holder(core, now):
    plug.attach(core)
    holder = core.worn_gap
    holder.clock = lambda: now[0]
    holder.pin = lambda: "pin"
    return holder


def _settle(holder):
    holder.tick()
    holder.join(10)
    holder.tick()


def test_the_plug_publishes_the_ranked_rows_and_caches_them(tmp_path):
    calc = FakeCalc()
    core = FakeCore(tmp_path, calc, {"Ring 2": _ring(20)})
    now = [1000.0]
    holder = _holder(core, now)
    assert core.ticks and core.ticks[0][0] == plug.TICK
    assert holder.on_press in core.press_hooks
    _settle(holder)
    view = core.state.views[plug.VIEW]
    assert view["state"] == worngap.FINAL
    assert view["rows"][0].startswith("Biggest gap: Ring 2, about ")
    assert view["slots"][0]["slot"] == "Ring 2"
    n = len(calc.calls)
    holder.tick()
    holder.tick()
    assert len(calc.calls) == n  # cached: nothing is measured again


def test_the_plug_recomputes_on_a_worn_build_or_band_change(tmp_path):
    calc = FakeCalc()
    core = FakeCore(tmp_path, calc, {"Ring 2": _ring(20)})
    now = [1000.0]
    holder = _holder(core, now)
    _settle(holder)
    n = len(calc.calls)
    core.state.level = 45  # same band
    _settle(holder)
    assert len(calc.calls) == n
    core.state.level = 52  # band moved
    _settle(holder)
    assert len(calc.calls) == n + 2
    core.worn.wear("Hero", _ring(30), slot="Ring 2")
    _settle(holder)
    assert len(calc.calls) == n + 4
    core.builds.build = model.parse(EVAL_BUILD_XML.replace("+20 to maximum Life",
                                                           "+25 to maximum Life"))
    _settle(holder)
    assert len(calc.calls) == n + 6


def test_no_read_while_a_press_holds_or_the_game_is_idle(tmp_path):
    calc = FakeCalc()
    core = FakeCore(tmp_path, calc, {"Ring 2": _ring(20)})
    now = [1000.0]
    holder = _holder(core, now)
    holder.on_press("some text", 0)
    _settle(holder)
    assert calc.calls == []  # inside the press hold
    now[0] += plug.PRESS_HOLD_S + 1
    core.idle = True
    _settle(holder)
    assert calc.calls == []  # game idle (TC-CALC-IDLE would stop the calc)
    core.idle = False
    _settle(holder)
    assert calc.calls and core.state.views[plug.VIEW]["state"] == worngap.FINAL


def test_a_press_cancels_a_read_in_flight_and_it_reruns_after_the_hold(tmp_path):
    gate = threading.Event()
    calc = FakeCalc(gate=gate)
    core = FakeCore(tmp_path, calc, {"Ring 2": _ring(20), "Ring 1": _ring(5)})
    now = [1000.0]
    holder = _holder(core, now)
    holder.tick()
    assert calc.entered.wait(10)
    holder.on_press("text", 0)
    gate.set()
    holder.join(10)
    holder.tick()
    assert core.state.views[plug.VIEW] is None or \
        core.state.views[plug.VIEW]["state"] != worngap.FINAL
    n = len(calc.calls)
    assert n <= 2  # the base and at most the swap already in flight
    now[0] += plug.PRESS_HOLD_S + 1
    _settle(holder)
    assert core.state.views[plug.VIEW]["state"] == worngap.FINAL


def test_nothing_shows_without_worn_gear_calc_build_or_with_the_switch_off(tmp_path):
    core = FakeCore(tmp_path, FakeCalc(), {"Ring 2": _ring(20)})
    now = [1000.0]
    holder = _holder(core, now)
    _settle(holder)
    assert core.state.views[plug.VIEW]["rows"]
    core.worn_on = False
    _settle(holder)
    assert core.state.views[plug.VIEW] is None
    core.worn_on = True
    core.tc_calc = None
    core.tc_calc_enabled = lambda: False  # the calc is off: not even the cached read
    _settle(holder)
    assert core.state.views[plug.VIEW] is None
    core.tc_calc = FakeCalc()
    core.builds.build = None
    _settle(holder)
    assert core.state.views[plug.VIEW] is None


class FakeProvider:
    """calcwire.Provider's shape: running() and __call__ (which would start
    the calc process; counted)."""

    def __init__(self, calc, up):
        self.calc = calc
        self.up = up
        self.calls = 0

    def running(self):
        return self.up

    def __call__(self):
        self.calls += 1
        self.up = True
        return self.calc


def test_the_read_never_starts_the_calc_and_ends_when_it_is_reaped(tmp_path):
    calc = FakeCalc()
    core = FakeCore(tmp_path, None, {"Ring 2": _ring(20), "Ring 1": _ring(5)})
    core.tc_calc_enabled = lambda: True
    core.tc_provider = FakeProvider(calc, up=False)
    now = [1000.0]
    holder = _holder(core, now)
    _settle(holder)
    assert core.tc_provider.calls == 0 and calc.calls == []  # decision 0103 window
    assert core.state.views.get(plug.VIEW) is None
    # the calc comes up (a press, a build load): the read runs on it
    gate = threading.Event()
    calc.gate = gate
    core.tc_provider.up = True
    holder.tick()
    assert calc.entered.wait(10)
    core.tc_provider.up = False  # TC-CALC-IDLE reaps it mid-read
    gate.set()
    holder.join(10)
    assert len(calc.calls) == 1  # no call after the reap
    holder.tick()
    assert core.state.views.get(plug.VIEW) is None
    core.tc_provider.up = True
    calc.gate = None
    _settle(holder)
    assert core.state.views[plug.VIEW]["state"] == worngap.FINAL


class ProcBridge:
    """A bridge double whose "process" starts on the first command, as the
    real Bridge does; counts the starts."""

    def __init__(self):
        self.up = False
        self.starts = 0

    def _need(self):
        if not self.up:
            self.up, self.starts = True, self.starts + 1

    def load_build(self, xml):
        self._need()

    def set_item(self, text, slot=None):
        self._need()

    def outputs(self, keys=None):
        self._need()
        return {"FullDPS": 100.0, "Life": 1000.0}

    def running(self):
        return self.up

    def stop(self):
        self.up = False


def test_a_reaped_calc_plus_a_provider_call_starts_no_process(tmp_path):
    """AUDIT-61-WORNGAP-GATE (audit 2026-12-03 P2-3): after a TC-CALC-IDLE
    reap, a provider() call (a dashboard read, a zone entry) holds a calc
    object again with no process; the worn-gap read waits for the process
    and starts none (decision 0106), then runs once a press brings it up."""
    from server.al.theorycraft import calcwire
    t, b = [0.0], ProcBridge()
    p = calcwire.Provider(lambda: True, available=lambda: True, get_bridge=lambda: b,
                          clock=lambda: t[0], stop=b.stop)
    core = FakeCore(tmp_path, None, {"Ring 2": _ring(20)})
    core.tc_calc_enabled = lambda: True
    core.tc_provider = p
    now = [1000.0]
    holder = _holder(core, now)
    p()(_build(), {})  # a press started the process
    assert b.starts == 1
    t[0] = calcwire.IDLE_STOP_S + 1
    assert p.reap() is True and not b.up
    assert callable(p()) and p.running()  # the dashboard read: object, no process
    for _ in range(3):
        _settle(holder)
    assert b.starts == 1 and not b.up  # no cold luajit start
    assert core.state.views.get(plug.VIEW) is None
    # the next press starts the process: the read runs by itself
    p()(_build(), {})
    assert b.starts == 2
    _settle(holder)
    assert core.state.views[plug.VIEW]["state"] == worngap.FINAL
    assert b.starts == 2


def test_a_better_worn_set_publishes_no_rows(tmp_path):
    core = FakeCore(tmp_path, FakeCalc(), {"Gloves": GLOVES_BETTER})
    now = [1000.0]
    holder = _holder(core, now)
    _settle(holder)
    view = core.state.views.get(plug.VIEW)
    assert view is None or view["rows"] == []


def test_a_real_core_attaches_the_plug_and_runs_it_with_its_calc(tmp_path):
    from server.al.core import Core
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    core = Core(runtime=tmp_path / "rt", log_path=str(log), tail=False, poll_s=0.05,
                config_path=tmp_path / "local.json")
    try:
        holder = core.worn_gap
        assert isinstance(holder, plug.Holder)
        assert holder.on_press in core.press_hooks
        holder.pin = lambda: "pin"
        holder.tick()
        assert core.state.snapshot().get(plug.VIEW) is None  # no build, no worn gear
        core.tc_calc = FakeCalc()
        from server.al.theorycraft import codec
        core.builds.load_code(codec.encode(EVAL_BUILD_XML))
        assert core.worn.wear(core.state.character, _ring(20), slot="Ring 2") == "Ring 2"
        _settle(holder)
        view = core.state.snapshot()[plug.VIEW]
        assert view["state"] == worngap.FINAL
        assert view["rows"][0].startswith("Biggest gap: Ring 2, about ")
    finally:
        core.close()


def test_the_plug_reads_no_clipboard_and_fetches_nothing():
    for path in (ROOT / "server" / "al" / "plug" / "worngap.py",
                 ROOT / "server" / "al" / "theorycraft" / "worngap.py",
                 ROOT / "server" / "al" / "text" / "worngap.py"):
        src = path.read_text(encoding="ascii")
        assert not re.search(r"clipboard|urllib|http\.client|socket", src), path
