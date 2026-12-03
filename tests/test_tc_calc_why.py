"""TC-CALC-WHY (decision 0104): Path of Building's own breakdown of the
build's DPS or EHP behind the Build card's figures.

- bridge.lua: one read-only calc_why command over PoB's calcs-tab
  breakdown table, its entries the same as calcwire's, grouped only by
  PoB's own line labels;
- calcwire: the reply checked and bounded (3 groups, 24 rows, 80
  characters, 16 KB cut at a row boundary, partial marked), the calc's
  why() and the provider's use stamp;
- server/al/text/calcwhy.py: every sentence pinned to its copy sheet;
- server/al/plug/calcwhy.py: click only, one read at a time, cached per
  build hash (16 keys), a build change drops the cache, a partial or
  failed answer never cached, calc off and no build said so, the route's
  stat check;
- web/panels/build.js wires the DPS and EHP figures to the popover
  (tests/test_iteminfo_ui.py drives the popover body).

The live read on the reference build is in
tests/test_tc_pob_drift_guard.py.
"""

import json
import re
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

import srcpaths
from server.al.plug import calcwhy as plug
from server.al.text import calcwhy as words
from server.al.theorycraft import bridge, calcwire

ROOT = Path(__file__).resolve().parents[1]
LUA = bridge.SCRIPT.read_text(encoding="ascii")


def _handler():
    m = re.search(r'handlers\["calc_why"\] = function\(req\)\n(.*?)\nend\n', LUA, re.S)
    assert m, "bridge.lua lost the calc_why handler"
    return m.group(1)


def _row(part="Life", text="1700 (base)", hand=None):
    r = {"part": part, "text": text}
    if hand:
        r["hand"] = hand
    return r


# --- bridge.lua -------------------------------------------------------------

def test_lua_entries_match_calcwire():
    m = re.search(r"local WHY_ENTRIES = \{(.*?)\n\}", LUA, re.S)
    assert m
    got = {}
    for stat, body in re.findall(r"(\w+) = \{(.*?)\}", m.group(1), re.S):
        got[stat] = tuple(re.findall(r'"(\w+)"', body))
    assert got == calcwire.WHY_PARTS_BY_STAT
    assert re.search(r'local WHY_PASSES = \{ "", "MainHand", "OffHand" \}', LUA)
    assert "local WHY_MAX_ROWS = %d" % calcwire.WHY_MAX_ROWS in LUA
    assert "local WHY_MAX_TEXT = %d" % calcwire.WHY_TEXT_MAX in LUA


def test_lua_groups_only_by_pobs_own_labels():
    assert re.search(r'local WHY_LABELS = \{ \{ "\(base\)", "base" \}, '
                     r'\{ "\(increased/reduced\)", "increased" \},\s*'
                     r'\{ "\(more/less\)", "more" \} \}', LUA)
    body = _handler()
    assert "build.calcsTab.calcsEnv" in body and "env.player.breakdown" in body
    assert 'error("stat must be dps or ehp", 0)' in body
    # a label is the line's end, PoB's line kept as written (colour codes out)
    assert "text:sub(-#tail) == tail" in body
    assert "text = text" in body


def test_lua_handler_only_reads():
    body = _handler()
    code = "\n".join(line.split("--", 1)[0] for line in body.splitlines())
    # no assignment into PoB's tables, no recalculation, no file / process use
    for bad in ("os.", "io.", "require", "loadstring", "dofile", "BuildOutput",
                "buildFlag", "SetSelItemId", "AddItem"):
        assert bad not in code, bad
    for line in code.splitlines():
        m = re.match(r"\s*([\w.\[\]]+)\s*=[^=]", line)
        if m:
            target = m.group(1)
            assert target.startswith(("local", "partial", "bd", "rows[")) or "." not in target, line
    assert '"calc_why" {stat}' in LUA.split("local PREFIX", 1)[0]


# --- calcwire ---------------------------------------------------------------

def test_why_reply_keeps_checked_rows_in_their_groups():
    got = {"found": True, "partial": False, "groups": {
        "base": [_row(), _row("Speed", "1.20 (base)", "MainHand")],
        "increased": [_row(text="x 1.11 (increased/reduced)"),
                      _row("NotAPart", "x 2 (increased/reduced)"),
                      _row(text="x 1.5 (increased/reduced) " + chr(0x2013)),
                      _row(hand="Left"), "line", {"part": "Life"}],
        "more": {}}}
    out = calcwire.why_reply(got)
    assert out == {"found": True, "partial": False, "groups": {
        "base": [{"part": "Life", "hand": None, "text": "1700 (base)"},
                 {"part": "Speed", "hand": "MainHand", "text": "1.20 (base)"}],
        "increased": [{"part": "Life", "hand": None, "text": "x 1.11 (increased/reduced)"}],
        "more": []}}


def test_why_reply_caps_rows_text_and_bytes(monkeypatch):
    many = [_row(text="x %d.00 (more/less)" % i) for i in range(30)]
    out = calcwire.why_reply({"found": True, "groups": {"more": many}})
    assert len(out["groups"]["more"]) == calcwire.WHY_MAX_ROWS and out["partial"] is True
    long = _row(text="x" * 81)
    assert calcwire.why_reply({"groups": {"base": [long]}})["groups"]["base"] == []
    fat = [_row("LightningResist", ("%02d" % i) + "y" * 71 + " (base)", "OffHand")
           for i in range(24)]
    whole = calcwire.why_reply({"found": True,
                                "groups": {"base": fat, "increased": fat, "more": fat}})
    size = len(json.dumps(whole, separators=(",", ":")).encode("ascii"))
    # the row caps keep a full reply under 16 KB
    assert size <= calcwire.WHY_MAX_BYTES and whole["partial"] is False
    # a smaller byte cap: cut at a row boundary, from the end, marked partial
    monkeypatch.setattr(calcwire, "WHY_MAX_BYTES", size // 2)
    out = calcwire.why_reply({"found": True,
                              "groups": {"base": fat, "increased": fat, "more": fat}})
    size = len(json.dumps(out, separators=(",", ":")).encode("ascii"))
    assert size <= calcwire.WHY_MAX_BYTES and out["partial"] is True
    assert out["groups"]["base"] == calcwire.why_reply(
        {"groups": {"base": fat}})["groups"]["base"]  # the first group whole
    assert len(out["groups"]["more"]) < 24
    assert calcwire.why_reply(None) == {"found": False, "partial": False,
                                        "groups": {"base": [], "increased": [], "more": []}}


class FakeBridge:
    def __init__(self, reply=None):
        self.calls = []
        self.reply = reply if reply is not None else {
            "found": True, "partial": False, "groups": {"base": [_row()], "increased": {},
                                                        "more": {}}}

    def load_build(self, xml):
        self.calls.append(("load_build", xml))

    def request(self, cmd, **args):
        self.calls.append((cmd, args))
        return self.reply


def test_calc_why_sends_one_command_and_refuses_other_stats():
    b = FakeBridge()
    out = calcwire.calc_why(b, "ehp")
    assert b.calls == [("calc_why", {"stat": "ehp"})]
    assert out["groups"]["base"][0]["text"] == "1700 (base)"
    with pytest.raises(ValueError):
        calcwire.calc_why(b, "life")


def test_make_calc_why_loads_the_build_once():
    b = FakeBridge()
    calc = calcwire.make_calc(lambda: b)
    build = SimpleNamespace(raw_xml="<PathOfBuilding/>")
    calc.why(build, "dps")
    calc.why(build, "ehp")
    assert b.calls == [("load_build", "<PathOfBuilding/>"), ("calc_why", {"stat": "dps"}),
                       ("calc_why", {"stat": "ehp"})]
    with pytest.raises(calcwire.OutputError):
        calc.why(SimpleNamespace(raw_xml=""), "dps")
    with pytest.raises(ValueError):
        calc.why(build, "mana")


def test_provider_stamps_the_why_call():
    b = FakeBridge()
    clock = [100.0]
    p = calcwire.Provider(lambda: True, available=lambda: True, get_bridge=lambda: b,
                          clock=lambda: clock[0], stop=lambda: None)
    calc = p()
    clock[0] = 500.0
    calc.why(SimpleNamespace(raw_xml="<x/>"), "dps")
    assert p.last_used == 500.0 and p.held()  # TC-CALC-IDLE: a fresh call holds the calc


# --- the words --------------------------------------------------------------

SHEET = (ROOT / "docs" / "design" / "copy" / "calcwhy.md").read_text(encoding="ascii")


def test_every_sentence_is_pinned_and_on_the_sheet():
    assert words.TITLES == {"dps": "Damage per second (DPS)", "ehp": "Effective health (EHP)"}
    assert words.GROUP_TITLES == (("base", "Base"), ("increased", "Increased and reduced"),
                                  ("more", "More and less"))
    assert words.CREDIT == "Path of Building's own numbers for your build."
    assert words.OFF == ("Turn on the Path of Building calc in Settings, Checks "
                         "to see this breakdown.")
    assert words.NO_BUILD == "Paste a build first to see this breakdown."
    assert words.PENDING == ("Path of Building is still working. "
                             "Click the figure again in a moment.")
    assert words.NONE == ("Path of Building gives no Base, Increased and reduced, "
                          "or More and less lines for this figure.")
    assert words.FAILED == "Path of Building can't answer right now. Try again in a moment."
    assert words.PARTIAL == "Only part of the breakdown fits here."
    assert words.BAD_STAT == "Ask for stat=dps or stat=ehp."
    # the page's own words (web/iteminfo.js), on the same sheet
    js = srcpaths.read("iteminfo.js")
    reading = re.search(r'var WHY_READING = "([^"]+)";', js).group(1)
    failed = re.search(r'var WHY_FAILED = "([^"]+)";', js).group(1)
    assert reading == "Asking Path of Building for the breakdown."
    assert failed == words.FAILED  # one failure, one voice
    flat = " ".join(SHEET.split())
    for s in (*words.TITLES.values(), *(t for _, t in words.GROUP_TITLES), words.CREDIT,
              words.OFF, words.NO_BUILD, words.PENDING, words.NONE, words.FAILED,
              words.PARTIAL, words.BAD_STAT, reading, failed):
        assert s in flat, s


def test_part_words_cover_every_entry_and_hands():
    assert set(words.PART_WORDS) == set(calcwire.WHY_PARTS)
    assert words.part_label({"part": "Speed", "hand": "MainHand"}) == \
        "Attack or cast speed, main hand"
    assert words.part_label({"part": "Life"}) == "Life"
    assert words.part_label({"part": "Nope"}) == ""
    g = words.groups({"groups": {"base": [{"part": "Life", "text": "1700 (base)"}],
                                 "increased": [], "more": [{"part": "X", "text": "x 2"}]}})
    assert g == [{"title": "Base", "rows": [{"label": "Life", "value": "1700 (base)"}]}]


# --- the plug ---------------------------------------------------------------

class Calc:
    def __init__(self, reply=None, fail=False, gate=None):
        self.calls = []
        self.reply = reply
        self.fail = fail
        self.gate = gate

    def __call__(self, build, swaps):  # the delta calc itself (unused here)
        raise AssertionError("no swap calc for a breakdown")

    def why(self, build, stat):
        self.calls.append((build.raw_xml, stat))
        if self.gate is not None:
            self.gate.wait(5)
        if self.fail:
            raise calcwire.OutputError("bridge down")
        if self.reply is not None:
            return self.reply
        return calcwire.why_reply({"found": True, "groups": {
            "base": [_row()], "increased": [_row(text="x 1.11 (increased/reduced)")]}})


def _core(xml="<a/>", calc=None):
    return SimpleNamespace(builds=SimpleNamespace(build=SimpleNamespace(raw_xml=xml)
                                                  if xml else None),
                           tc_calc=calc, tc_provider=lambda: None)


def _inline(fn):
    fn()


def test_ready_answer_is_worded_and_cached_per_build():
    calc = Calc()
    core = _core(calc=calc)
    h = plug.Holder(core, start=_inline)
    a = h.ask("ehp")
    assert a == {"stat": "ehp", "state": "ready", "title": "Effective health (EHP)",
                 "groups": [{"title": "Base", "rows": [{"label": "Life", "value": "1700 (base)"}]},
                            {"title": "Increased and reduced",
                             "rows": [{"label": "Life", "value": "x 1.11 (increased/reduced)"}]}],
                 "note": None, "partial": False, "credit": words.CREDIT}
    assert h.ask("ehp") == a and len(calc.calls) == 1  # cached
    h.ask("dps")
    assert len(calc.calls) == 2
    core.builds.build = SimpleNamespace(raw_xml="<b/>")  # a build change drops the cache
    h.ask("ehp")
    core.builds.build = SimpleNamespace(raw_xml="<a/>")
    h.ask("ehp")
    assert [c[0] for c in calc.calls] == ["<a/>", "<a/>", "<b/>", "<a/>"]


def test_cache_is_bounded_and_holds_only_the_loaded_build():
    assert plug.CACHE_KEYS == 16
    h = plug.Holder(_core(calc=Calc()), start=_inline)
    for i in range(20):
        h.core.builds.build = SimpleNamespace(raw_xml="<b%d/>" % i)
        h.ask("dps")
        h.ask("ehp")
    # each build change dropped the last build's answers
    assert sorted(k[1] for k in h._cache) == ["dps", "ehp"]
    assert {k[0] for k in h._cache} == {plug.build_hash("<b19/>")}


def test_partial_and_failed_answers_are_never_cached():
    part = calcwire.why_reply({"found": True, "partial": True,
                               "groups": {"base": [_row()]}})
    calc = Calc(reply=part)
    h = plug.Holder(_core(calc=calc), start=_inline)
    a = h.ask("dps")
    assert a["state"] == "ready" and a["partial"] is True and a["note"] == words.PARTIAL
    h.ask("dps")
    assert len(calc.calls) == 2
    bad = Calc(fail=True)
    h = plug.Holder(_core(calc=bad), start=_inline)
    assert h.ask("dps")["state"] == "failed" and h.ask("dps")["note"] == words.FAILED
    assert len(bad.calls) == 2


def test_no_lines_off_and_no_build_say_so():
    empty = calcwire.why_reply({"found": True, "groups": {}})
    a = plug.Holder(_core(calc=Calc(reply=empty)), start=_inline).ask("dps")
    assert (a["state"], a["note"], a["groups"], a["credit"]) == ("none", words.NONE, [], None)
    a = plug.Holder(_core(calc=None), start=_inline).ask("dps")
    assert (a["state"], a["note"], a["title"]) == ("off", words.OFF, "Damage per second (DPS)")
    calc = Calc()
    a = plug.Holder(_core(xml=None, calc=calc), start=_inline).ask("ehp")
    assert (a["state"], a["note"]) == ("no_build", words.NO_BUILD) and calc.calls == []


def test_one_read_at_a_time_and_pending_past_the_wait():
    gate = threading.Event()
    calc = Calc(gate=gate)
    h = plug.Holder(_core(calc=calc), wait_s=0.05)
    assert h.ask("dps")["state"] == "pending"
    other = h.ask("ehp")  # another stat while a read runs: no second read
    assert other["state"] == "pending" and other["note"] == words.PENDING
    assert h.ask("dps")["state"] == "pending"  # the same read, not a new one
    gate.set()
    h.wait_s = 5.0
    assert h.ask("dps")["state"] == "ready"
    assert h.ask("ehp")["state"] == "ready"
    assert calc.calls == [("<a/>", "dps"), ("<a/>", "ehp")]


class Req:
    def __init__(self, core):
        self.server = SimpleNamespace(core=core)
        self.sent = None

    def _json(self, code, doc, extra):
        self.sent = (code, doc)


def test_route_checks_the_stat_and_answers_the_holder():
    assert plug.ROUTES == {("GET", "/api/calcwhy"): plug.get_calcwhy}
    core = _core(calc=None)
    for q in ({}, {"stat": ["life"]}, {"stat": ["dps", "ehp"]}):
        r = Req(core)
        plug.get_calcwhy(r, q, {})
        assert r.sent == (400, {"error": words.BAD_STAT})
    r = Req(core)
    plug.get_calcwhy(r, {"stat": ["dps"]}, {})
    assert r.sent[0] == 200 and r.sent[1]["state"] == "off"
    plug.attach(core)
    assert isinstance(core.calc_why, plug.Holder)


# --- the Build card ---------------------------------------------------------

def test_build_card_figures_open_the_breakdown():
    js = srcpaths.read("panels/build.js")
    assert "I.whyButton(document, s.value, s.why, s.label)" in js
    assert "I.sync()" in js
    tc = srcpaths.read("tc.js")
    assert '["TotalDPS", "Total DPS", "", "dps"]' in tc
    assert '["TotalEHP", "Effective health", "", "ehp"]' in tc
    assert '["CombinedDPS", "Combined DPS", "", "dps"]' in tc
