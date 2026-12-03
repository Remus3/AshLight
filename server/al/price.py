"""PRICE-1 / PRICE-TRADE-LINK (decision 0017): one trade-search link per
AshLight hotkey press (server side).

The item text comes from the app's ONE clipboard read per press of the item
hotkey (app/eval_hotkey.js -> POST /api/eval, decision 0003); this module
never reads the clipboard and never sends anything to the game. On that same
POST the server calls `PriceChecker.request(text)`, which builds, offline,
the trade2 search URL for the item (trade.search_link: name, base type and
rarity; the league from config/local.json, else Standard) and publishes it.

The app calls no trade-site endpoint (decision 0017): there is no search,
no fetch, no stat or league table, and nothing here touches the network, so
the web-data opt-in and the contact do not gate the link. The core never
opens the URL; the dashboard shows it as a link the user may click. Prices
shown by the app come from poe.ninja only (decision 0013 item 3).

The checker keeps its own result doc (decision 0015: id, status link |
skipped, reason, item, league, url, at) and pushes it through `card_of()`
(a pure adapter) into the decision 0016 card (status link | error, url,
item, league, error; wait_s / count / listings stay empty) via the `card`
callable (the core passes `SessionState.set_price`) with at=<press time>,
so the overlay merges it with the item check of that press.

PRICE-UNIQUE / PRICE-STACKABLES: the same press also reads the cached
poe.ninja price (`lookup`, the core passes RatesClient.lookup: cache only,
never a request; None while web data is off) and the card carries it as
`ninja` {kind, name, value, unit, listings, few, change, league, checked_at,
league_changed_at}.

DATA-PRICE-NINJA-LINK (decision 0016 amendment 2026-11-23): the card also
carries `ninja_url`, the poe.ninja category page of that cached price's
overview type in its league (ninjalink.url_for, a table of page forms read
from poe.ninja's public pages), else None. It is a link the player opens in
their own browser; the app requests nothing for it.
"""

import threading
import time

from . import ninjalink, trade, tradestats
from .theorycraft import item as item_mod
from .theorycraft import weights as weights_mod

DEFAULT_LEAGUE = trade.DEFAULT_LEAGUE

# the exact source strings card_of matches (trade.build_query); anything
# else is free text
NOT_AN_ITEM = "not an item"
NO_BASE_TYPE = "item has no base type"


def card_of(doc):
    """The decision 0016 card for a decision 0015 result doc (pure).
    link with a trade search URL -> link with `url`; skipped with reason
    "not an item" -> error "not an item"; "item has no base type" -> error
    "no base type"; anything else (a link without a valid URL included) ->
    error, free text."""
    doc = doc if isinstance(doc, dict) else {}
    raw = doc.get("item") if isinstance(doc.get("item"), dict) else {}
    item = {"name": raw.get("name"), "base": raw.get("base"), "rarity": raw.get("rarity")}
    status = doc.get("status")
    card = {"status": "error", "wait_s": None, "item": item, "league": doc.get("league"),
            "count": None, "listings": [], "error": None, "url": None,
            "ninja": ninja_of(doc.get("ninja")), "ninja_url": None, "reroll_url": None}
    if status == "link" and trade.is_search_link(doc.get("reroll_url")):
        card["reroll_url"] = doc["reroll_url"]
    if ninjalink.is_page_url(doc.get("ninja_url")):
        card["ninja_url"] = doc["ninja_url"]
    if status == "link" and trade.is_search_link(doc.get("url")):
        card.update(status="link", url=doc["url"])
    elif status == "skipped" and doc.get("reason") == NOT_AN_ITEM:
        card["error"] = NOT_AN_ITEM
    elif status == "skipped" and doc.get("reason") == NO_BASE_TYPE:
        card["error"] = "no base type"
    else:
        err = doc.get("error") or doc.get("reason")
        card["error"] = err[:200] if isinstance(err, str) and err else "price check failed"
    return card


# DATA-PRICE-CARD-TEXT: checked_at (when the cache was read from poe.ninja)
# and league_changed_at (when the priced league last changed), epoch
# seconds or None; the card text ages the price and names a new league
NINJA_KEYS = ("kind", "name", "value", "unit", "listings", "few", "change", "league",
              "checked_at", "league_changed_at")


def ninja_of(found):
    """The card's `ninja` part: a cached poe.ninja price with a finite
    value, else None (pure)."""
    if not isinstance(found, dict):
        return None
    v = found.get("value")
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or v in (
            float("inf"), float("-inf")) or v < 0:
        return None
    return {k: found.get(k) for k in NINJA_KEYS}


MAX_REROLL_STATS = 12


def reroll_stats(parsed, ids):
    """UTIL-UNIQUE-REROLL-LINK: [(explicit trade id, rolled value)] for the
    explicit one-number modifiers of a parsed unique that have a trade id in
    the decision 0037 index `ids` (tradestats.load_index). Never guesses: a
    modifier with no id, no or several numbers, a value that is not positive
    (a "reduced" line reads negative), or a "(Local)" twin (the slot is not
    known here, so the global id could be the wrong stat) gets no filter."""
    out = []
    if not ids or not getattr(parsed, "is_item", False):
        return out
    for mod in parsed.mods:
        if mod.section != "explicit" or len(mod.values) != 1:
            continue
        key, value = weights_mod.stat_key(mod.text)
        v = mod.values[0]
        if (key is None or isinstance(v, bool) or not isinstance(v, (int, float))
                or v <= 0 or value != v):
            continue
        if tradestats.lookup(ids, key + tradestats.LOCAL_SUFFIX) is not None:
            continue
        tid = tradestats.lookup(ids, key)
        if tid is not None and all(tid != t for t, _ in out):
            out.append((tid, v))
        if len(out) >= MAX_REROLL_STATS:
            break
    return out


class PriceChecker:
    """One per core. league: a callable read at call time (the configured
    league or None). publish(doc): receives every decision 0015 doc
    (internal; tests). card(card, at=, keep_time=): receives its decision
    0016 card (the core passes SessionState.set_price)."""

    def __init__(self, league=lambda: None, publish=None, card=None, clock=time.time,
                 lookup=None, trade_ids=None):
        self.league = league
        self.trade_ids = trade_ids  # callable: the decision 0037 id index, or None
        self.lookup = lookup  # cached poe.ninja price for a parsed item, or None
        self.publish = publish or (lambda doc: None)
        self.card = card or (lambda card, at=None, keep_time=False: None)
        self.clock = clock
        self._lock = threading.Lock()
        self._gen = 0
        self.doc = None

    def _new_doc(self, status, at, **fields):
        with self._lock:
            self._gen += 1
            self.doc = dict({"id": self._gen, "status": status, "reason": None,
                             "item": None, "league": None, "url": None, "at": float(at)},
                            **fields)
            doc = dict(self.doc)
            # inside the lock: two presses publish in doc order
            self.publish(doc)
            self.card(card_of(doc), at=doc["at"], keep_time=False)
        return doc

    def latest(self):
        with self._lock:
            return {"price": dict(self.doc) if self.doc else None}

    def request(self, text, at=None):
        """Build the trade link for one hotkey press. `at` is the press
        time (the same value that stamps the item check); default now.
        Returns the published doc, None for non-text. Never raises for a
        bad item; never touches the network."""
        if not isinstance(text, str):
            return None
        press = self.clock() if at is None else float(at)
        parsed = item_mod.parse(text)
        if not parsed.is_item:
            return self._new_doc("skipped", press, reason=NOT_AN_ITEM)
        item = {"name": parsed.name, "base": parsed.base, "rarity": parsed.rarity}
        configured = self.league() if callable(self.league) else self.league
        league = trade.league_or_default(configured)
        try:
            url = trade.search_link(parsed, league)
        except ValueError as e:
            return self._new_doc("skipped", press, reason=str(e), item=item)
        hit = self._hit(parsed)
        found = ninja_of(hit)
        page = ninjalink.url_for(hit.get("type"), hit.get("league")) if found else None
        return self._new_doc("link", press, item=item, league=league, url=url,
                             ninja=found, ninja_url=page,
                             reroll_url=self._reroll(parsed, league))

    def _reroll(self, parsed, league):
        """The second link of a unique press (each modifier at least the
        pressed roll), or None: another rarity, no id index, no modifier
        with an id. Offline text only (decision 0017)."""
        if (parsed.rarity or "").upper() != "UNIQUE" or not callable(self.trade_ids):
            return None
        try:
            return trade.reroll_link(parsed, league,
                                     reroll_stats(parsed, self.trade_ids()))
        except Exception:  # noqa: BLE001 - the second link never breaks the first
            return None

    def _hit(self, parsed):
        if not callable(self.lookup):
            return None
        try:
            hit = self.lookup(parsed)
        except Exception:  # noqa: BLE001 - a cache read never breaks the link
            return None
        return hit if isinstance(hit, dict) else None
