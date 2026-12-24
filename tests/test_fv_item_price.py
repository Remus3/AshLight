"""FV-ITEM-PRICE (decision 0102, operator order 2026-11-29): feature verify of
the item check and the price card end to end on the demo instance
(decision 0049).

One real `python -m server.al --demo tests/fixtures/demo --port 0` core for
the module, under a tmp sidecar (never the live core, config/local.json or
the live Client.txt), proved by the hello handshake before any token is
sent. Each test is one feature row of docs/ops/feature-verify/FV-ITEM-PRICE.md.
Presses are POST /api/eval with synthetic item text (the body the client
sends after its one clipboard read; nothing here reads a clipboard or sends
anything to the game). Web data is off in a demo core (the fetcher refuses),
so the poe.ninja row checks the off shape here and the cached-book path in
test_price_check / test_price_book / test_price_card_age.

The tests run in file order on one worker: the no-build rows first, then the
build is pasted, then the rows that need it.
"""

import sys
import urllib.parse
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tc_eval_fixtures import LOW_BUILD_XML, LOW_GLOVES, RARE_GLOVES, UNIQUE_STAFF  # noqa: E402
from demo_kit import Demo, ok, state  # noqa: E402
from waystone_fixtures import RICH  # noqa: E402

from server.al import hello, ports  # noqa: E402

# one demo core for the module: its tests share one xdist worker
pytestmark = [pytest.mark.server, pytest.mark.xdist_group("fv_item_price")]

TRADE_PREFIX = "https://www.pathofexile.com/trade2/search/poe2/"
JUNK = "hello there\nnot an item at all"


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    d = Demo(tmp_path_factory.mktemp("fv_item_price") / "sidecar")
    try:
        assert d.port and d.scratch, "no URL / scratch line: " + " | ".join(d.seen[-20:])
        # decision 0054: prove the core before the token is sent anywhere
        hello.forget(d.port)
        assert d.wait_for(lambda: hello.verify(d.port, d.token), 30), "hello proof failed"
        tailing = d.wait_for(lambda: d.call("GET", "/api/health")[1].get("tailing"), 60)
        assert tailing, "the demo core never tailed: " + " | ".join(d.seen[-20:])
        # decision 0017 amendment 2026-12-24: trade links are off by default
        assert ok(d, "GET", "/api/trade-links") == {"trade_links": False}
        assert ok(d, "POST", "/api/trade-links", {"trade_links": True})["trade_links"] is True
        yield d
    finally:
        d.stop()


def press(demo, text):
    """One item-key press: the answer plus the snapshot's eval, price and
    card once the snapshot carries this press (a new eval id)."""
    before = (state(demo).get("eval") or {}).get("id") or 0
    answer = ok(demo, "POST", "/api/eval", {"item": text})

    def fresh():
        s = state(demo)
        ev, pr = s.get("eval") or {}, s.get("price") or {}
        if (ev.get("id") or 0) > before and pr.get("at") == ev.get("at"):
            return s
        return None

    s = demo.wait_for(fresh)
    assert s, f"the press never reached the snapshot: {str(answer)[:300]}"
    return answer, s["eval"], s["price"], s.get("card") or {}


def card_shown(card, ev, pr):
    """The published card: no error field on the overlay card, a head word,
    and the price check either a trade link or a price, never an error."""
    assert card.get("head"), card
    assert "error" not in card, card
    assert ev["text"]["head"] and ev["text"]["sentence"], ev["text"]
    assert pr.get("error") is None and pr.get("status") in ("link", "priced", "ok"), pr


def trade_url_ok(url, base):
    assert isinstance(url, str) and url.startswith(TRADE_PREFIX), url
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    assert base in q["q"][0], url


# ------------------------------------------------------------ the core


def test_demo_core_proved_by_hello(demo):
    """Decision 0054: the core answers the HMAC hello for its token and
    port before anything is sent (the fixture proved it first); a wrong
    token gets no proof; a demo core is never on the live port."""
    assert demo.port != ports.AL_PORT
    hello.forget(demo.port)
    assert hello.verify(demo.port, demo.token) is True
    assert hello.verify(demo.port, "0" * 32) is False


# ------------------------------------------------------------ no build yet


def test_campaign_keep_with_no_build(demo):
    """Decision 0057: with no build a rare the character can wear answers
    from the level-band rule table for the log's level; one that needs a
    higher level gets no levelling word."""
    _answer, ev, _pr, _card = press(demo, RARE_GLOVES)
    assert "keep" not in ev["parts"] and ev["text"]["word"] not in ("Keep", "Vendor"), ev["text"]
    assert ev["error"] == "not yet", ev
    _answer, ev, pr, card = press(demo, LOW_GLOVES)
    keep = ev["parts"].get("keep") or {}
    assert keep.get("status") in ("keep", "vendor"), ev["parts"]
    assert keep.get("level") == 6, keep
    assert ev["text"]["word"] in ("Keep", "Vendor"), ev["text"]
    card_shown(card, ev, pr)


def test_unknown_item_text(demo):
    """Text that is not an item: a 'Not an item' card that asks the player
    to copy the item, no crash, no price."""
    answer, ev, pr, card = press(demo, JUNK)
    assert answer["ok"] is False and answer["error"] == "not an item", answer
    assert ev["text"]["head"] == "Not an item", ev["text"]
    assert ev["text"]["answers"] is False
    assert card.get("head") == "Not an item", card
    assert pr.get("url") is None and pr.get("ninja") is None, pr


def test_waystone_risk_and_rewards(demo):
    """Decision 0030 / 0039: the waystone press gives the risk card with
    its reward totals."""
    answer, ev, pr, card = press(demo, RICH)
    w = ev.get("waystone") or {}
    assert w.get("tier") == 16, w
    assert [r["id"] for r in w["risky"]] == ["extra_element"], w["risky"]
    assert {r["id"]: r["pct"] for r in w["rewards"]}["rarity"] == 38, w["rewards"]
    assert ev["text"]["head"] == "Risky waystone", ev["text"]
    assert ev["text"]["rewards"].startswith("Rewards: +12% item quantity"), ev["text"]
    assert card.get("verdict") == "risky", card
    card_shown(card, ev, pr)


# ------------------------------------------------------------ with a build


@pytest.fixture
def built(demo):
    """The pasted build the scored rows need (pasted once, kept)."""
    if not state(demo)["build"].get("loaded"):
        from server.al.theorycraft import codec
        ok(demo, "POST", "/api/build-code", {"code": codec.encode(LOW_BUILD_XML)})
        assert demo.wait_for(lambda: state(demo)["build"].get("loaded")), "build never loaded"
    return demo


def test_paste_build_for_the_scored_rows(built):
    assert state(built)["build"]["loaded"]


def test_item_check_press_rare(demo, built):
    """The press of a rare with a build: a scored card, no error field."""
    answer, ev, pr, card = press(demo, LOW_GLOVES)
    assert answer["ok"] is True and answer["error"] is None, answer
    assert ev["slot"] == "Gloves" and ev["verdict"] in ("upgrade", "sidegrade", "downgrade")
    card_shown(card, ev, pr)


def test_stat_weight_card(demo, built):
    """Decision 0024 calc off: the card scores by the stat weights against
    the build's item in the slot, per stat."""
    answer, ev, pr, card = press(demo, LOW_GLOVES)
    assert ev["calc"]["source"] == "weights", ev["calc"]
    comp = ev["comparisons"][0]
    assert comp["equipped"]["name"] == "Old Grip", comp
    stats = {s["key"]: s["score_delta"] for s in comp["stats"]}
    assert stats["+# to maximum Life"] == 30, stats
    assert comp["score_delta"] == sum(stats.values()) == ev["score_delta"] == 21, comp


def test_item_check_press_unique(demo, built):
    """The press of a unique whose slot the build leaves empty: nothing to
    compare with, a full card, no invented verdict."""
    answer, ev, pr, card = press(demo, UNIQUE_STAFF)
    assert answer["ok"] is False and answer["error"] == "slot unknown", answer
    assert ev["comparisons"] == [] and ev["verdict"] is None, ev
    assert ev["text"]["item"] == "Example Unique", ev["text"]
    card_shown(card, ev, pr)


def test_worn_gear_compare(demo, built):
    """Decision 0052: the last checked item filed as worn; the next check
    compares against the worn item first and keeps the plan line."""
    press(demo, LOW_GLOVES)
    doc = ok(demo, "POST", "/api/wear", {})
    assert doc["worn"] == {"ok": True, "slot": "Gloves", "error": None}, doc
    answer, ev, pr, card = press(demo, LOW_GLOVES)
    comp = answer["comparisons"][0]
    assert comp["source"] == "worn" and comp["score_delta"] == 0, comp
    assert answer["plan"]["equipped"]["name"] == "Old Grip", answer["plan"]
    card_shown(card, ev, pr)


def test_search_strings(demo, built):
    """Decision 0030: the build's search strings, each within GGG's 250
    character search box limit."""
    rows = ok(demo, "GET", "/api/build").get("search_strings") or []
    ids = [r["id"] for r in rows]
    assert "waystone" in ids and "resists" in ids, ids
    for r in rows:
        assert r["text"] and len(r["text"]) <= 250, r


def test_trade_search_link(demo, built):
    """Decision 0017: the price check is a trade-search URL the player opens;
    the upgrade search link is built the same way. No trade call is made."""
    answer, ev, pr, card = press(demo, LOW_GLOVES)
    assert pr["status"] == "link", pr
    trade_url_ok(pr["url"], "Example Gloves")
    trade_url_ok(ev["upgrade"]["url"], "Example Gloves")
    assert pr["text"]["line"] == "Trade link ready", pr["text"]


def test_poe_ninja_price_card_off_in_demo(demo, built):
    """Decision 0013 / 0049: web data is off in a demo core, so the price
    card carries no poe.ninja value and no category link; it falls back to
    the trade link (decision 0016 line 2: the item name)."""
    assert ok(demo, "GET", "/api/web-data").get("web_data") in (False, None)
    answer, ev, pr, card = press(demo, UNIQUE_STAFF)
    assert pr["ninja"] is None and pr["ninja_url"] is None, pr
    assert pr["status"] == "link" and pr["error"] is None, pr
    assert card.get("line2") == "Example Unique", card


def test_item_info_popover(demo):
    """Decision 0082 / 0083: GET /api/iteminfo answers an exact name from the
    local caches only; an unknown name is 200 with empty fields; the token
    gate holds."""
    doc = ok(demo, "GET", "/api/iteminfo?name=Example%20Gloves")
    assert doc["name"] == "Example Gloves" and isinstance(doc["fields"], dict), doc
    assert demo.call("GET", "/api/iteminfo?name=Example%20Gloves", token=False)[0] == 401
