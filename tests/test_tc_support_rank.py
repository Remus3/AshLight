"""TC-SUPPORT-RANK (decision 0103): PoB-scored single-swap support ranking.

Synthetic PoB2 build XML only (element and attribute names as PoB saves
them; every skill and value is invented). The calc is a fake load_fit that
reads the composed copy back with model.parse, so each test checks what
the copy really holds; no bridge, no process.
"""

import threading

import pytest

from server.al.plug import supportrank as plug
from server.al.text import supportrank as words
from server.al.theorycraft import calcwire, delta, model, supportrank

SKILL = "Strike A"

# support name -> (DPS percent while on, EHP percent while on)
EFFECT = {"Sup Weak": (2.0, 0.0), "Sup Mid": (20.0, 0.0), "Sup Big": (40.0, 0.0),
          "Sup Alt1": (10.0, 0.0), "Sup Alt2": (30.0, 0.0), "Sup Alt3": (5.0, 10.0),
          "Sup Alt4": (1.0, 0.0), "Sup NoFit": (90.0, 0.0)}
NO_FIT = {"Sup NoFit"}


def gem(name, enabled=True, support=True, i=0):
    sid = ("Support%s" % name.replace(" ", "")) if support else "Active%d" % i
    return ('\t\t\t\t<Gem nameSpec="%s" skillId="%s" level="20" quality="0" enabled="%s"/>\n'
            % (name, sid, "true" if enabled else "false"))


def build_xml(main_gems=None, other=None, main=1):
    main_gems = main_gems if main_gems is not None else [
        (SKILL, True, False), ("Sup Weak", True, True), ("Sup Mid", True, True),
        ("Sup Big", True, True), ("Sup Alt4", False, True)]
    other = other if other is not None else [
        ("Aura C", True, False), ("Sup Alt1", True, True), ("Sup Alt2", True, True),
        ("Sup Alt3", True, True), ("Sup NoFit", True, True), ("Sup Mid", True, True)]
    g1 = "".join(gem(n, e, s, i) for i, (n, e, s) in enumerate(main_gems))
    g2 = "".join(gem(n, e, s, 9) for n, e, s in other)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<PathOfBuilding2>\n'
            '\t<Build level="70" className="Witch" ascendClassName="None" '
            'mainSocketGroup="%d" viewMode="CALCS">\n'
            '\t</Build>\n'
            '\t<Skills activeSkillSet="1">\n'
            '\t\t<SkillSet id="1" title="Now">\n'
            '\t\t\t<Skill enabled="true" label="Main" mainActiveSkill="1">\n%s\t\t\t</Skill>\n'
            '\t\t\t<Skill enabled="true" label="Other">\n%s\t\t\t</Skill>\n'
            '\t\t</SkillSet>\n'
            '\t</Skills>\n'
            '</PathOfBuilding2>\n') % (main, g1, g2)


class FakeCalc:
    """load_fit over the composed copy: DPS and EHP from the main group's
    enabled supports (EFFECT), support_fit from the same list."""

    def __init__(self, dps_base=1000.0, ehp_base=5000.0, hook=None):
        self.calls = []
        self.dps_base, self.ehp_base = dps_base, ehp_base
        self.hook = hook

    def __call__(self, xml, keys):
        self.calls.append(xml)
        if self.hook is not None:
            self.hook(len(self.calls))
        b = model.parse(xml)
        group = b.skills[b.main_skill_index - 1]
        dps, ehp = self.dps_base, self.ehp_base
        fit = {}
        for g in group.gems:
            if g.enabled and supportrank.is_support(g):
                d, e = EFFECT.get(g.name, (0.0, 0.0))
                dps *= 1 + d / 100.0
                ehp *= 1 + e / 100.0
                fit[g.name] = g.name not in NO_FIT
        return ({"FullDPS": dps, "TotalEHP": ehp},
                {"found": True, "disabled": False, "name": SKILL}, {SKILL: fit})


# --- composition ---------------------------------------------------------------------

def test_plan_lists_candidates_from_the_build_only():
    build, main, on, cands = supportrank.plan(build_xml())
    assert main == 1
    assert [g.name for _i, g in on] == ["Sup Weak", "Sup Mid", "Sup Big"]
    # off in the main group first, then the other group; on ones and repeats left out
    assert [g.name for _t, g in cands] == ["Sup Alt4", "Sup Alt1", "Sup Alt2",
                                           "Sup Alt3", "Sup NoFit"]


def test_plan_refuses_a_build_without_a_main_skill():
    assert supportrank.plan(build_xml(main=7)) is None
    assert supportrank.plan(build_xml(main_gems=[("Sup Weak", True, True)])) is None
    assert supportrank.plan("<nope/>") is None


def test_disable_and_swap_change_one_gem_tag_only():
    xml = build_xml()
    build = model.parse(xml)
    off = supportrank.disable(xml, build, 1, 1)
    assert off is not None
    assert off.replace('nameSpec="Sup Weak" skillId="SupportSupWeak" level="20" '
                       'quality="0" enabled="false"',
                       'nameSpec="Sup Weak" skillId="SupportSupWeak" level="20" '
                       'quality="0" enabled="true"', 1) == xml
    _b, _m, _on, cands = supportrank.plan(xml)
    tag, donor = cands[1]
    copy = supportrank.swap(xml, build, 1, 1, tag, donor)
    got = model.parse(copy)
    assert [g.name for g in got.skills[0].gems] == [SKILL, "Sup Alt1", "Sup Mid",
                                                    "Sup Big", "Sup Alt4"]
    assert got.skills[1] == build.skills[1]
    assert copy.count("Sup Weak") == 0
    assert len(copy) - len(xml) == len(tag) - len(
        '<Gem nameSpec="Sup Weak" skillId="SupportSupWeak" level="20" quality="0" '
        'enabled="true"/>')


def test_compose_refuses_a_gem_with_children():
    xml = build_xml().replace(
        '<Gem nameSpec="Sup Mid" skillId="SupportSupMid" level="20" quality="0" enabled="true"/>',
        '<Gem nameSpec="Sup Mid" skillId="SupportSupMid" level="20" quality="0" '
        'enabled="true"><X/></Gem>', 1)
    build = model.parse(xml)
    assert supportrank.disable(xml, build, 1, 1) is None
    assert supportrank.plan(xml) is None


# --- the run -------------------------------------------------------------------------

def test_rank_finds_the_weakest_and_ranks_applying_swaps():
    calc = FakeCalc()
    doc = supportrank.rank(calc, build_xml())
    assert doc["state"] == supportrank.FINAL and doc["why"] == ""
    assert doc["skill"] == SKILL
    assert doc["weakest"] == "Sup Weak"  # its removal loses least
    # 1 base + 3 ablations + 5 swap probes
    assert doc["calls"] == 9 and doc["tried"] == 5 and doc["candidates"] == 5
    names = [r["name"] for r in doc["rows"]]
    assert names == ["Sup Alt2", "Sup Alt3", "Sup Alt1"]  # top 3 by blend, NoFit left out
    best = doc["rows"][0]
    want = round(delta.combined({"dps": delta.pct(1.0, 1.3 / 1.02), "ehp": 0.0}), 4)
    assert best["score"] == pytest.approx(want, abs=1e-3)
    assert best["ehp"] == 0.0
    assert all(r["name"] != "Sup NoFit" for r in doc["rows"])


def test_rank_is_bounded_by_max_probes():
    extra = [("Sup X%d" % i, True, True) for i in range(40)]
    base_other = [("Aura C", True, False)] + extra
    calc = FakeCalc()
    doc = supportrank.rank(calc, build_xml(other=base_other))
    assert doc["state"] == supportrank.PARTIAL and doc["why"] == supportrank.WHY_CALLS
    assert doc["calls"] == delta.MAX_PROBES == supportrank.MAX_CALLS
    assert len(calc.calls) == delta.MAX_PROBES
    assert len(doc["rows"]) <= supportrank.TOP


def test_rank_stops_at_the_time_cap():
    t = [0.0]
    calc = FakeCalc(hook=lambda n: t.__setitem__(0, t[0] + 6.0))
    doc = supportrank.rank(calc, build_xml(), clock=lambda: t[0])
    assert doc["state"] == supportrank.PARTIAL and doc["why"] == supportrank.WHY_TIME
    assert supportrank.TIME_S == 20.0
    assert doc["calls"] == 4  # 0, 6, 12, 18 s; the fifth would start at 24 s


def test_rank_cancel_stops_before_the_next_call():
    stop = threading.Event()
    calc = FakeCalc(hook=lambda n: stop.set() if n == 2 else None)
    doc = supportrank.rank(calc, build_xml(), cancelled=stop.is_set)
    assert doc["state"] == supportrank.PARTIAL and doc["why"] == supportrank.WHY_CANCEL
    assert len(calc.calls) == 2 and doc["rows"] == []


def test_rank_ends_when_the_calc_is_reaped():
    def hook(n):
        if n == 7:
            raise calcwire.CalcDown("reaped")
    doc = supportrank.rank(FakeCalc(hook=hook), build_xml())
    assert doc["state"] == supportrank.PARTIAL and doc["why"] == supportrank.WHY_DOWN
    assert [r["name"] for r in doc["rows"]] == ["Sup Alt1", "Sup Alt4"]  # before the reap


@pytest.mark.parametrize("dps,ehp", [(-1.0, 5000.0), (1000.0, 0.0)])
def test_nonsense_pob_numbers_show_nothing(dps, ehp):
    doc = supportrank.rank(FakeCalc(dps_base=dps, ehp_base=ehp), build_xml())
    assert doc["state"] == supportrank.FAILED and doc["why"] == supportrank.WHY_IMPLAUSIBLE
    assert doc["rows"] == [] and words.rows(doc) == []


def test_a_probe_at_zero_dps_shows_nothing():
    calc = FakeCalc()
    orig = calc.__call__

    def zero(xml, keys):
        out, st, fit = orig(xml, keys)
        if len(calc.calls) == 6:
            out = dict(out, FullDPS=0.0)
        return out, st, fit
    doc = supportrank.rank(zero, build_xml())
    assert doc["state"] == supportrank.FAILED and doc["rows"] == []


def test_no_supports_or_no_candidates_is_final_and_quiet():
    calc = FakeCalc()
    doc = supportrank.rank(calc, build_xml(other=[("Aura C", True, False)],
                                           main_gems=[(SKILL, True, False),
                                                      ("Sup Big", True, True)]))
    assert doc["state"] == supportrank.FINAL and calc.calls == []
    assert words.rows(doc) == []


# --- the worker and the cache ------------------------------------------------------------

def test_ranker_caches_final_runs_per_build_pin_and_gems():
    pin, gems = ["abc"], ["g1"]
    r = supportrank.Ranker(pin=lambda: pin[0], gems_sha=lambda: gems[0])
    calc = FakeCalc()
    xml = build_xml()
    got = r.want(xml, calc, wait=True)
    assert got["state"] == supportrank.FINAL and len(calc.calls) == 9
    assert got["key"][1:] == ("abc", "g1")
    assert r.want(xml, calc, wait=True)["state"] == supportrank.FINAL
    assert len(calc.calls) == 9  # cached: no call
    gems[0] = "g2"
    r.want(xml, calc, wait=True)
    assert len(calc.calls) == 18
    pin[0] = "def"
    r.want(xml, calc, wait=True)
    assert len(calc.calls) == 27


def test_ranker_never_caches_a_partial_and_retries_a_cancelled_run():
    r = supportrank.Ranker()
    stop_at = [2]
    calc = FakeCalc(hook=lambda n: r.cancel() if n == stop_at[0] else None)
    xml = build_xml()
    first = r.want(xml, calc, wait=True)
    assert first["state"] == supportrank.PARTIAL
    assert first["result"]["why"] == supportrank.WHY_CANCEL
    stop_at[0] = -1
    again = r.want(xml, calc, wait=True)
    assert again["state"] == supportrank.FINAL


def test_ranker_keeps_a_capped_run_without_retrying():
    extra = [("Sup X%d" % i, True, True) for i in range(40)]
    xml = build_xml(other=[("Aura C", True, False)] + extra)
    r = supportrank.Ranker()
    calc = FakeCalc()
    assert r.want(xml, calc, wait=True)["state"] == supportrank.PARTIAL
    n = len(calc.calls)
    assert r.want(xml, calc, wait=True)["state"] == supportrank.PARTIAL
    assert len(calc.calls) == n


def test_ranker_starts_nothing_without_a_running_calc():
    r = supportrank.Ranker()
    got = r.want(build_xml(), None)
    assert got["state"] == supportrank.PENDING and r.running() is None


def test_ranker_runs_on_a_daemon_worker():
    r = supportrank.Ranker()
    calc = FakeCalc()
    r.want(build_xml(), calc)
    r.join(10)
    assert r.peek(build_xml())["state"] == supportrank.FINAL


# --- calcwire: quiet calls never start or hold the calc ---------------------------------------

class FakeBridge:
    def __init__(self, up=True):
        self.up = up
        self.sent = []

    def running(self):
        return self.up

    def load_build(self, xml):
        self.sent.append("load_build")

    def outputs(self, keys=None):
        self.sent.append("outputs")
        return {"FullDPS": 10.0, "TotalEHP": 20.0}

    def main_skill(self):
        self.sent.append("main_skill")
        return {"found": True, "name": SKILL}

    def request(self, cmd, **args):
        self.sent.append(cmd)
        return {"skills": [{"skill": SKILL, "supports": [{"name": "Sup Mid", "applies": True}]}]}


def test_load_fit_answers_from_one_load():
    b = FakeBridge()
    calc = calcwire.make_calc(lambda: b)
    out, skill, fit = calc.load_fit("<x/>", ["FullDPS"], only_running=True)
    assert b.sent == ["load_build", "outputs", "main_skill", "support_fit"]
    assert fit == {SKILL: {"Sup Mid": True}} and skill["name"] == SKILL
    assert out["FullDPS"] == 10.0


def test_load_fit_never_starts_a_stopped_calc():
    b = FakeBridge(up=False)
    calc = calcwire.make_calc(lambda: b)
    with pytest.raises(calcwire.CalcDown):
        calc.load_fit("<x/>", ["FullDPS"], only_running=True)
    assert b.sent == []


def test_provider_quiet_never_makes_or_holds_the_calc():
    t = [100.0]
    b = FakeBridge()
    stopped = []
    p = calcwire.Provider(lambda: True, available=lambda: True, get_bridge=lambda: b,
                          clock=lambda: t[0], stop=lambda: stopped.append(1))
    assert p.quiet() is None  # no calc held: nothing is made
    assert not p.running()
    p()  # a press made the calc
    stamp = p.last_used
    t[0] += calcwire.IDLE_STOP_S + 1
    quiet = p.quiet()
    quiet("<x/>", ["FullDPS"])
    assert p.last_used == stamp and not p.held()  # no stamp, no busy count
    assert p.reap() is True and stopped == [1]  # idle stop unchanged by it
    with pytest.raises(calcwire.CalcDown):
        quiet("<x/>", ["FullDPS"])  # reaped: never adopted or restarted
    assert p.quiet() is None and not p.running()


class BlockingBridge(FakeBridge):
    """A bridge whose load blocks until `release` is set, as a real load
    holds the bridge lock that shutdown waits on."""

    def __init__(self):
        super().__init__()
        self.entered = threading.Event()
        self.release = threading.Event()

    def load_build(self, xml):
        self.entered.set()
        assert self.release.wait(10)
        super().load_build(xml)


def test_reap_during_a_quiet_call_returns_at_once_and_stops_on_the_next_tick():
    # AUDIT-61-REAP-QUIET (P3-5): a reap never closes the bridge under a
    # quiet call (the close would wait on the bridge lock); it flags the
    # stop and closes on the next tick once no quiet call is in flight
    t = [100.0]
    b = BlockingBridge()
    stopped = []

    def stop():  # a stop under a load would block like the real shutdown
        assert b.release.is_set(), "bridge stopped under a quiet call"
        stopped.append(1)

    p = calcwire.Provider(lambda: True, available=lambda: True, get_bridge=lambda: b,
                          clock=lambda: t[0], stop=stop)
    p()
    t[0] += calcwire.IDLE_STOP_S + 1
    quiet = p.quiet()
    errors = []

    def run():
        try:
            quiet("<x/>", ["FullDPS"])
        except Exception as exc:  # noqa: BLE001 - surfaced by the assert below
            errors.append(exc)

    th = threading.Thread(target=run, daemon=True)
    th.start()
    assert b.entered.wait(5)
    assert not p.held()  # a quiet call still never holds the calc
    for idle in (False, True):
        assert p.reap(idle=idle) is False  # at once: no close under the call
    assert stopped == [] and p.running()
    with pytest.raises(calcwire.CalcDown):
        quiet("<x/>", ["FullDPS"])  # a stop is flagged: no new quiet call
    b.release.set()
    th.join(5)
    assert not th.is_alive() and errors == []
    assert p.reap() is True and stopped == [1]  # the next tick closes it
    assert not p.running() and p.quiet() is None


def test_a_press_clears_a_flagged_stop():
    t = [100.0]
    b = BlockingBridge()
    stopped = []
    p = calcwire.Provider(lambda: True, available=lambda: True, get_bridge=lambda: b,
                          clock=lambda: t[0], stop=lambda: stopped.append(1))
    p()
    t[0] += calcwire.IDLE_STOP_S + 1
    quiet = p.quiet()
    th = threading.Thread(target=lambda: quiet("<x/>", ["FullDPS"]), daemon=True)
    th.start()
    assert b.entered.wait(5)
    assert p.reap() is False
    b.release.set()
    th.join(5)
    p().fit(type("Build", (), {"raw_xml": "<x/>"})())  # a press call uses the calc: held, the flag is dropped
    assert p.reap() is False and stopped == []
    quiet("<x/>", ["FullDPS"])  # quiet calls work again after the press


# --- the plug -------------------------------------------------------------------------------

class FakeState:
    def __init__(self):
        self.views = []

    def publish(self, key, view):
        self.views.append((key, view))


class FakeCore:
    def __init__(self, xml):
        self.builds = type("B", (), {"build": type("Bd", (), {"raw_xml": xml})()})()
        self.state = FakeState()
        self.press_hooks = []
        self.ticks = []

    def add_tick(self, name, fn):
        self.ticks.append((name, fn))


def holder(xml=None, on=True, idle=False, quiet=None, clock=None):
    core = FakeCore(build_xml() if xml is None else xml)
    calc = FakeCalc()
    flags = {"on": on, "idle": idle}
    h = plug.Holder(core, ranker=supportrank.Ranker(), enabled=lambda: flags["on"],
                    idle=lambda: flags["idle"],
                    quiet=quiet if quiet is not None else (lambda: calc),
                    clock=clock or (lambda: 0.0))
    return h, core, calc, flags


def test_plug_runs_after_a_build_load_and_publishes_the_build_card_lines():
    h, core, calc, _f = holder()
    h.tick()
    h.ranker.join(10)
    h.tick()
    assert len(calc.calls) == 9
    key, view = core.state.views[-1]
    assert key == "support_rank" and view["state"] == supportrank.FINAL
    assert view["lines"][0] == "Swaps: PoB estimate, not advice"
    assert view["lines"][1].startswith("Swap Sup Weak for Sup Alt2: +")
    assert len(view["lines"]) == 4 and view["note"] is None


def test_plug_shows_nothing_with_the_calc_off():
    h, core, calc, _f = holder(on=False)
    h.tick()
    h.ranker.join(10)
    assert calc.calls == [] and core.state.views == []


def test_plug_starts_nothing_while_the_game_is_idle():
    h, core, calc, flags = holder(idle=True)
    h.tick()
    h.ranker.join(10)
    assert calc.calls == [] and h.ranker.running() is None


def test_plug_starts_nothing_while_the_calc_is_down():
    h, core, calc, _f = holder(quiet=lambda: None)
    h.tick()
    assert h.ranker.running() is None and core.state.views == []


def test_plug_press_cancels_and_holds_new_runs():
    t = [0.0]
    h, core, calc, _f = holder(clock=lambda: t[0])
    h.on_press("Rarity: Rare", 1.0)
    h.tick()
    assert calc.calls == []  # within the press hold
    t[0] += plug.PRESS_HOLD_S
    h.tick()
    h.ranker.join(10)
    assert len(calc.calls) == 9


def test_plug_attach_adds_a_tick_and_a_press_hook_and_no_route():
    core = FakeCore(build_xml())
    core.tc_provider = calcwire.Provider(lambda: False)
    plug.attach(core)
    assert core.ticks and core.ticks[0][0] == plug.TICK
    assert core.press_hooks == [core.support_rank.on_press]
    assert not hasattr(plug, "ROUTES")
    core.support_rank.tick()  # calc off: nothing
    assert core.state.views == []


# --- words ----------------------------------------------------------------------------------

def test_rows_word_the_swaps_exactly():
    doc = {"state": "final", "weakest": "Sup Weak", "tried": 3, "candidates": 3,
           "rows": [{"name": "Sup Alt2", "score": 13.4314, "dps": 27.451, "ehp": 0.0},
                    {"name": "Sup Alt3", "score": 3.5, "dps": -2.9, "ehp": 10.0},
                    {"name": "Sup Alt1", "score": 1.0, "dps": None, "ehp": 0.0}]}
    assert words.rows(doc) == [
        "Swaps: PoB estimate, not advice",
        "Swap Sup Weak for Sup Alt2: +13.4% (DPS +27.5%, EHP +0%)",
        "Swap Sup Weak for Sup Alt3: +3.5% (DPS -2.9%, EHP +10%)",
        "Swap Sup Weak for Sup Alt1: +1%"]  # a missing figure drops the detail
    assert words.note(doc) is None
    part = dict(doc, state="partial", tried=2, candidates=5)
    assert words.note(part) == "Partial: 2 of 5 supports checked."
    assert words.rows(dict(doc, state="failed")) == []
    assert words.rows(dict(doc, rows=[])) == [] and words.note(dict(part, rows=[])) is None
    assert words.rows(None) == []


def test_rows_cut_long_names_and_refuse_non_ascii():
    doc = {"state": "final", "weakest": "A Very Long Support Gem Name",
           "rows": [{"name": "Caf" + chr(0xE9), "score": 1.0, "dps": 1.0, "ehp": 0.0},
                    {"name": "B", "score": 2.0, "dps": 1.0, "ehp": 0.0}]}
    assert words.rows(doc) == ["Swaps: PoB estimate, not advice",
                               "Swap A Very Long Suppo... for B: +2% (DPS +1%, EHP +0%)"]
