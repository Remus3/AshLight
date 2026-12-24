"""TRADE-LINKS-OPT-IN (decision 0017 amendment 2026-12-24): the "Show trade
links" setting, off by default.

Off: no trade-site URL in any snapshot or response, no "Trade link ready"
value, no trade words in the price text; poe.ninja amounts and the trade
whisper cards from the log stay. On: today's output, at once, with no new
press, and an old overlay card never comes back because of the switch.

The server binds an ephemeral port (0); runtime state goes to tmp_path; no
request leaves this computer.
"""

import http.client
import json
import threading
import time
from pathlib import Path

import pytest

from server.al import http as al_http
from server.al import diag, jsonfile, ninja, playcards, settingsio, upgrade
from server.al.core import Core
from server.al.plug import tradelinks
from server.al.state import SessionState
from server.al.theorycraft import live
from server.al.text.price import (PRICE_OLD_S, PRICE_TEXT, hide_trade_links,
                                  price_card_text)

import judge_fixtures as jf
from tc_eval_fixtures import EVAL_BUILD_XML, RARE_GLOVES, UNIQUE_STAFF
from waystone_fixtures import RICH

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "l" * 48
PATH = "/api/trade-links"
SITE = "pathofexile.com/trade"
URL = "https://www.pathofexile.com/trade2/search/poe2/Standard?q=%7B%7D"
NINJA = {"kind": "unique", "name": "Example Unique", "value": 3.5, "unit": "exalted",
         "listings": 20, "few": False, "change": None, "league": "Standard",
         "checked_at": 90.0, "league_changed_at": None}
PAGE = "https://poe.ninja/poe2/economy/standard/unique-weapons"
WHISPER = {"type": "whisper_in", "from": "Buyer", "text": "Hi, I would like to buy",
           "trade": {"kind": "priced", "item": "Example Ring", "price_amount": 5,
                     "price_currency": "exalted"}}


def _core(tmp_path, cfg=None):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    config = tmp_path / "local.json"
    if cfg is not None:
        config.write_text(json.dumps(cfg), encoding="ascii")
    return Core(runtime=tmp_path / "rt", log_path=str(log), poll_s=0.05, config_path=config)


@pytest.fixture
def core(tmp_path):
    c = _core(tmp_path)
    yield c
    c.close()


def _card(**kw):
    out = {"status": "link", "url": URL, "reroll_url": URL, "ninja_url": None, "ninja": None,
           "item": {"name": "Example Unique", "base": "Example Staff", "rarity": "UNIQUE"},
           "league": "Standard", "count": None, "listings": [], "error": None, "wait_s": None}
    return dict(out, **kw)


# -- the words and the card (pure) -------------------------------------------

def test_a_priced_card_keeps_its_amount_and_loses_the_trade_words():
    on = dict(_card(ninja=NINJA, ninja_url=PAGE), at=100.0)
    off = hide_trade_links(on)
    assert off["status"] == "price" and off["url"] is None and off["reroll_url"] is None
    assert off["ninja"] == NINJA and off["ninja_url"] == PAGE
    a, b = price_card_text(on), price_card_text(off)
    assert (b["line"], b["detail"], b["head"]) == (a["line"], a["detail"], a["head"])
    assert b["sentence"] == ("poe.ninja puts this at about 3.5 exalted in Standard, "
                             "from 20 listings.")
    assert "trade" not in json.dumps(b).lower()
    assert on["url"] == URL  # the caller's card is not changed


def test_a_card_with_only_a_link_goes_away():
    assert hide_trade_links(_card()) is None
    for err in ("no base type", "price check failed", "boom"):
        assert hide_trade_links(_card(status="error", error=err, url=None)) is None


def test_a_press_that_held_no_item_still_says_so():
    card = _card(status="error", error="not an item", url=None, reroll_url=None, item={})
    assert hide_trade_links(card) == card


def test_a_day_old_price_says_so_without_trade_words():
    old = dict(NINJA, checked_at=100.0)
    t = price_card_text(dict(hide_trade_links(_card(ninja=old)), at=100.0 + PRICE_OLD_S + 1))
    assert t["line"] == PRICE_TEXT["old_only"][0] and len(t["line"]) <= 26
    assert t["sentence"] == PRICE_TEXT["old_only"][2]
    assert "trade" not in json.dumps(t).lower() and "exalted" not in json.dumps(t)


# -- the state: hidden at once, back at once ---------------------------------

def test_the_state_hides_and_restores_with_no_new_press():
    now = [1000.0]
    st = SessionState(clock=lambda: now[0])
    st.set_eval({"ok": False, "error": "no build loaded", "upgrade": {"url": URL}}, at=1000.0)
    st.set_price(_card(), at=1000.0)
    before = st.snapshot()
    v = st.version
    st.set_trade_links(False)
    off = st.snapshot()
    assert st.version > v
    assert off["price"] is None and off["eval"]["upgrade"] is None
    assert SITE not in json.dumps(off)
    st.set_trade_links(False)
    assert st.version == v + 1  # no change, no push
    st.set_trade_links(True)
    back = st.snapshot()
    assert back["price"] == before["price"] and back["eval"] == before["eval"]


def test_the_switch_never_brings_an_old_overlay_card_back():
    now = [1000.0]
    st = SessionState(clock=lambda: now[0])
    st.set_trade_links(False)
    st.set_price(_card(ninja=NINJA), at=1000.0)
    now[0] = 1500.0
    assert st.snapshot()["card"] is None
    st.set_trade_links(True)
    snap = st.snapshot()
    assert snap["card"] is None and snap["price"]["url"] == URL
    assert snap["price"]["at"] == 1000.0


def test_the_overlay_shows_the_item_check_when_only_a_link_was_there():
    st = SessionState(clock=lambda: 1000.0)
    st.set_trade_links(False)
    st.set_eval({"ok": False, "error": "no build loaded", "upgrade": None}, at=1000.0)
    st.set_price(_card(), at=1000.0)
    card = st.snapshot()["card"]
    assert card["kind"] == "eval" and "Price" not in card["head"]


def test_trade_whispers_stay():
    st = SessionState(clock=lambda: 1000.0)
    rows = []
    for on in (True, False):
        st.set_trade_links(on)
        st.apply(dict(WHISPER))
        rows.append(st.snapshot()["trade_requests"][-1]["text"])
    assert rows[0] == rows[1] and "Example Ring" in rows[0]


# -- the core ----------------------------------------------------------------

def _press_all(core):
    """Press a unique, a waystone and gloves with a build in use: every
    snapshot, every direct result and the build answer, as one text."""
    core.builds.load_code(BUILD_XML_CODE)
    out = []
    for text in (UNIQUE_STAFF, RICH, RARE_GLOVES):
        out.append(core.eval_press(text))
        core.last_eval.wait(10)
        snap = core.state.snapshot()
        out += [snap, playcards.item_view(snap)]
    out.append(core.builds.snapshot())
    return out


def _code():
    from server.al.theorycraft import codec
    # one resistance short, so "look for next" has rows
    head = 'targetVersion="0_1"/>'
    assert EVAL_BUILD_XML.count(head) == 1, "the fixture's Build line changed"
    xml = EVAL_BUILD_XML.replace(
        head, head[:-2] + '><PlayerStat stat="ColdResist" value="20"/></Build>')
    return codec.encode(xml)


BUILD_XML_CODE = _code()


def test_off_by_default_and_no_trade_url_anywhere(core):
    assert core.trade_links_enabled() is False
    docs = json.dumps(_press_all(core), default=str)
    assert SITE not in docs and "Trade link ready" not in docs
    assert playcards.TRADE_LINK not in docs and playcards.UPGRADE_LINK not in docs
    assert core.builds.snapshot()["next_look"]["slots"], "the rows themselves stay"


def test_on_gives_the_links_back(core):
    core.set_trade_links(True)
    docs = _press_all(core)
    snap = core.state.snapshot()
    assert snap["price"]["status"] == "link" and SITE in snap["price"]["url"]
    assert snap["price"]["text"]["line"] == "Trade link ready"
    assert snap["eval"]["upgrade"] == upgrade.link(core.last_eval.last_result, None, {})
    assert [r["url"] for r in docs[-1]["next_look"]["slots"] if r.get("url")]


def test_a_click_applies_to_the_card_on_show(core):
    core.set_trade_links(True)
    _press_all(core)
    on = core.state.snapshot()
    rev = on["build"].get("calc_rev") or 0
    core.set_trade_links(False)
    off = core.state.snapshot()
    assert SITE not in json.dumps(off, default=str)
    assert off["build"]["calc_rev"] == rev + 1  # the page reads the build rows again
    core.set_trade_links(True)
    back = core.state.snapshot()
    assert back["price"] == on["price"] and back["eval"]["upgrade"] == on["eval"]["upgrade"]


def test_the_choice_survives_a_restart(tmp_path):
    c = _core(tmp_path)
    c.set_trade_links(True)
    c.close()
    c = _core(tmp_path)
    try:
        assert c.trade_links_enabled() is True
        assert c.state.trade_links is True
    finally:
        c.close()


def test_only_true_turns_it_on(tmp_path):
    for i, bad in enumerate(("yes", 1, None, [])):
        d = tmp_path / str(i)
        d.mkdir()
        c = _core(d, {"trade_links": bad})
        try:
            assert c.trade_links_enabled() is False and c.state.trade_links is False
        finally:
            c.close()


def test_a_config_edit_applies_from_the_tick(core):
    assert core.tick_trade_links() is False
    jsonfile.write_json(core.config_path, {"trade_links": True})
    deadline = time.monotonic() + 5
    while not core.tick_trade_links() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert core.state.trade_links is True


# -- settings backup ---------------------------------------------------------

def test_the_backup_carries_it_and_an_import_never_touches_web_data(tmp_path):
    a = _core(tmp_path)
    a.set_trade_links(True)
    doc = json.loads(json.dumps(a.export_settings()))
    a.close()
    assert doc["settings"]["trade_links"] is True and "web_data" not in doc["settings"]
    other = tmp_path / "b"
    other.mkdir()
    b = _core(other)
    try:
        report = b.import_settings(doc)
        assert "trade_links" in report["applied"] and not report["web_data_offered"]
        assert b.state.trade_links is True  # at once, no restart
        assert b.web_data_enabled() is False
        b.set_trade_links(False)
        assert b.web_data_enabled() is False
    finally:
        b.close()


def test_a_bad_value_refuses_the_file_in_words():
    doc = {"kind": settingsio.KIND, "schema": 2, "settings": {"trade_links": "yes"}}
    with pytest.raises(settingsio.SettingsError) as e:
        settingsio.parse_import(doc, {})
    assert str(e.value) == "The trade links switch in that file must be true or false."


# -- the route and the Checks row --------------------------------------------

@pytest.fixture
def srv(core, monkeypatch):
    monkeypatch.setattr(al_http, "DRAIN_TIMEOUT_S", 0.05)
    server = al_http.serve(core, TOKEN, port=0, web_root=ROOT / "web",
                           tokens_css=ROOT / "ops" / "fleet_kit" / "tokens.css")
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05},
                     daemon=True).start()
    yield server
    server.stop()


def _req(server, method, path, body=None, token=TOKEN):
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
    h = {"Host": f"127.0.0.1:{server.port}"}
    if token:
        h["X-AL-Token"] = token
    raw = None
    if body is not None:
        raw = json.dumps(body).encode("ascii")
        h["Content-Type"] = "application/json"
    conn.request(method, path, body=raw, headers=h)
    r = conn.getresponse()
    data = r.read()
    conn.close()
    return r.status, data


@pytest.mark.server
def test_the_route_reads_and_sets_it_behind_the_token(srv, core):
    assert _req(srv, "GET", PATH, token=None)[0] == 401
    assert _req(srv, "POST", PATH, {"trade_links": True}, token=None)[0] == 401
    assert core.trade_links_enabled() is False
    status, data = _req(srv, "GET", PATH)
    assert status == 200 and json.loads(data) == {"trade_links": False}
    status, data = _req(srv, "POST", PATH, {"trade_links": True})
    assert status == 200 and json.loads(data) == {"trade_links": True}
    for bad in ({}, {"trade_links": "yes"}, {"trade_links": 1}, {"trade_links": True, "x": 1}):
        assert _req(srv, "POST", PATH, bad)[0] == 400
    assert core.trade_links_enabled() is True


@pytest.mark.server
def test_no_response_holds_a_trade_url_while_off(srv, core):
    core.builds.load_code(BUILD_XML_CODE)
    for text in (UNIQUE_STAFF, RICH, RARE_GLOVES):
        status, data = _req(srv, "POST", "/api/eval", {"item": text})
        assert status == 200 and SITE.encode() not in data
    for path in ("/api/state", "/api/build", "/api/settings-export"):
        status, data = _req(srv, "GET", path)
        assert status == 200 and SITE.encode() not in data, path


@pytest.mark.server
def test_a_failed_save_changes_nothing(srv, core, monkeypatch):
    def broken(change):
        raise OSError("disk full")
    monkeypatch.setattr(core, "_write_config", broken)
    status, data = _req(srv, "POST", PATH, {"trade_links": True})
    assert status == 500 and json.loads(data)["error"] == tradelinks.SAVE_FAILED
    assert core.state.trade_links is False


def test_checks_names_the_switch_only_while_it_is_off(core):
    row = tradelinks.rows(tradelinks.facts(core, 0.0), 0.0)
    assert row["id"] == "trade_links" and row["status"] == "off"
    assert "Show trade links" in row["detail"] and "Appearance and tools" in row["detail"]
    core.set_trade_links(True)
    assert tradelinks.rows(tradelinks.facts(core, 0.0), 0.0) is None


# -- no price line where the copy has no price source (review F6) -------------

EMPTY = {"value": "", "source": ""}


@pytest.mark.parametrize("installed,links,line", [
    (True, False, ""),
    (True, True, None),                       # the trade link's own words
    (False, False, playcards.NO_PRICE),       # a source exists: no match
])
def test_the_price_line_of_a_check(tmp_path, monkeypatch, installed, links, line):
    from server.al.theorycraft import codec
    monkeypatch.setattr(ninja.RatesClient, "release_blocked", lambda self: installed)
    c = _core(tmp_path, {"trade_links": links})
    try:
        c.builds.load_code(codec.encode(EVAL_BUILD_XML))
        c.eval_press(RARE_GLOVES)
        snap = c.state.snapshot()
        item = snap["play"]["item"]
        if line is None:
            assert item["price"]["value"] == "Trade link ready" and item["links"]
        else:
            assert item["price"] == {"value": line, "source": ""} and not item["links"]
            assert snap["price"] is None
            assert "No price" not in json.dumps(snap["card"])  # nor on the overlay
    finally:
        c.close()


def test_the_switch_moves_the_price_line_at_once(tmp_path, monkeypatch):
    monkeypatch.setattr(ninja.RatesClient, "release_blocked", lambda self: True)
    c = _core(tmp_path)
    try:
        c.eval_press(RARE_GLOVES)
        assert c.state.snapshot()["play"]["item"]["price"] == EMPTY
        c.eval_press("not an item at all")
        assert c.state.snapshot()["play"]["item"]["price"] == EMPTY
        c.set_trade_links(True)
        assert c.state.snapshot()["play"]["item"]["price"]["value"]
    finally:
        c.close()


def test_a_price_that_is_there_still_shows(core):
    core.state.price_source = False
    core.state.set_price(_card(ninja=NINJA, ninja_url=PAGE), at=time.time())
    price = core.state.snapshot()["play"]["item"]["price"]
    assert price["value"] and price["value"] != playcards.NO_PRICE


def test_checks_says_once_that_this_copy_has_no_prices(tmp_path, monkeypatch):
    monkeypatch.setattr(ninja.RatesClient, "release_blocked", lambda self: True)
    for web in (True, False):
        home = tmp_path / str(web)
        home.mkdir()
        c = _core(home, {"web_data": web, "contact": "test-contact"})
        try:
            checks = {r["id"]: r["detail"] for r in diag.checks(c.diag_facts(0.0), 0.0)}
        finally:
            c.close()
        assert checks["prices"] == "Prices: not in this version."
        assert checks["trade_links"] == tradelinks.OFF_TEXT
        assert [k for k, d in checks.items() if "rices" in d] == ["prices"]


@pytest.mark.server
@pytest.mark.parametrize("release", [True, False])
def test_the_web_data_answer_says_a_release_build_has_no_prices(srv, core, monkeypatch, release):
    """Settings reads this answer: without the reason an installed copy
    promised hourly prices and asked for a contact (web/prices.js)."""
    monkeypatch.setattr(ninja.RatesClient, "release_blocked", lambda self: release)
    core._write_config({"web_data": True, "contact": "test-contact"})
    doc = json.loads(_req(srv, "GET", "/api/web-data")[1])
    assert doc["blocked"] == (ninja.REASON_RELEASE if release else None)
    core._write_config({"web_data": False})
    off = json.loads(_req(srv, "GET", "/api/web-data")[1])
    assert off["blocked"] == "web data off"
    # the off reason comes first, so the copy kind has its own key
    assert doc["price_source"] is off["price_source"] is not release


# -- every card kind of the item judge ----------------------------------------

def _skill_wand(skill, life):
    return jf.item("Wands", "Volatile Wand", "Grants Skill: Level 5 " + skill,
                   "Item Level: 20", "+%d to maximum Life" % life)


def _shield(life, block):
    return jf.item("Shields", "Example Shield", "Armour: 100\nBlock chance: %d%%" % block,
                   "Item Level: 20", "+%d to maximum Life" % life)


def _belt(life, slots):
    return jf.item("Belts", "Example Belt", "Charm Slots: %d" % slots, "Item Level: 20",
                   "+%d to maximum Life" % life)


# (new, slot, worn, the card's word, its overlay line or None)
KINDS = {
    "better": (_skill_wand("Chaos Bolt", 70), "Weapon 1", _skill_wand("Mana Drain", 40),
               "Better numbers", "You lose Mana Drain"),
    "worse": (_skill_wand("Chaos Bolt", 10), "Weapon 1", _skill_wand("Mana Drain", 40),
              "Worse numbers", "You lose Mana Drain"),
    "block": (_shield(70, 20), "Weapon 2", _shield(40, 30), "Can't tell", "Block 20%, yours 30%"),
    "charms": (_belt(70, 1), "Belt", _belt(40, 2), "Can't tell", "Charm slots 1, yours 2"),
    "upgrade": (jf.gloves(80), "Gloves", jf.gloves(20), "Upgrade", None),
    "downgrade": (jf.gloves(20), "Gloves", jf.gloves(80), "Downgrade", None),
    "sidegrade": (jf.gloves(40), "Gloves", jf.gloves(40), "Sidegrade", None),
    "later": (jf.gloves(80, needs="Requires: Level 60"), "Gloves", jf.gloves(20),
              "Not yet", None),
}


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_no_item_card_keeps_a_trade_link_while_off(kind):
    new, slot, old, word, line = KINDS[kind]
    result = jf.as_worn(new, slot, old, jf.build(21), level=21)
    st = SessionState()
    now = time.time()
    st.set_eval(dict(live.compact(result), upgrade={"url": URL, "slot": slot}), at=now)
    st.set_price(_card(), at=now)
    on = st.snapshot()
    assert on["eval"]["text"]["word"] == on["play"]["item"]["word"] == word
    assert line is None or on["eval"]["text"]["line"] == line
    assert [x["label"] for x in on["play"]["item"]["links"]] == [
        playcards.TRADE_LINK, playcards.UPGRADE_LINK]
    st.set_trade_links(False)
    off = st.snapshot()
    doc = json.dumps(off, default=str)
    assert SITE not in doc and "Trade link ready" not in doc
    assert off["play"]["item"]["links"] == [] and off["price"] is None
    # the verdict and its words are untouched
    assert off["eval"]["text"] == on["eval"]["text"]
    assert off["play"]["item"]["word"] == word and off["card"]["head"]


def test_a_real_press_with_a_skill_card_holds_no_link(core):
    """The whole way: a planned wand with another skill, pressed."""
    from server.al.theorycraft import codec
    plan = jf.planned("Volatile Wand", "Grants Skill: Level 5 Mana Drain", "+40 to maximum Life")
    core.builds.load_code(codec.encode(
        '<PathOfBuilding2><Build level="21" className="Ranger" ascendClassName="None"/>'
        '<Items activeItemSet="1"><Item id="1">\n%s\n</Item><ItemSet id="1">'
        '<Slot name="Weapon 1" itemId="1"/></ItemSet></Items></PathOfBuilding2>' % plan))
    core.eval_press(_skill_wand("Chaos Bolt", 70))
    off = core.state.snapshot()
    assert off["eval"]["text"]["word"] == "Better numbers"
    assert SITE not in json.dumps([off, core.builds.snapshot()], default=str)
    core.set_trade_links(True)
    assert SITE in core.state.snapshot()["eval"]["upgrade"]["url"]
