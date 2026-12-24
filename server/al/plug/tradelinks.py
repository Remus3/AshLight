"""TRADE-LINKS-OPT-IN (decision 0017 amendment 2026-12-24): the "Show trade
links" switch, off by default, through the plug seam (decision 0056).

GET /api/trade-links answers {"trade_links": bool}; POST takes the same body
and stores it as "trade_links" in config/local.json (Core.set_trade_links).
Off, no snapshot or response holds a trade-site URL; poe.ninja prices and
the trade requests from Client.txt stay. The core never calls the trade site
either way: the switch only decides whether links the player may open are
shown. It never changes web data.

The tick applies an edited or imported config with no restart. The Checks
row names the switch while it is off, so a player who used the links before
it existed finds it.
"""

from ..text.setup import PRICES_INSTALLED

ORDER = 105  # after charpin (100)
ROW_ID = "trade_links"
LABEL = "Trade links"
OFF_TEXT = ("Off. To open trade searches for your items, tick Show trade links under "
            "Settings, Appearance and tools.")
# a copy with no price source (decision 0072) says so here, once
OFF_TEXT_NO_PRICES = f"{OFF_TEXT} {PRICES_INSTALLED}."
SAVE_FAILED = "AshLight couldn't save that choice."
BAD_BODY = "Send trade_links as true or false."


def attach(core):
    core.add_tick("tick_trade_links")


def facts(core, now):
    return {ROW_ID: core.state.trade_links, "price_source": core.state.price_source}


def rows(f, now):
    if f.get(ROW_ID) is not False:
        return None
    detail = OFF_TEXT_NO_PRICES if f.get("price_source") is False else OFF_TEXT
    return {"id": ROW_ID, "label": LABEL, "status": "off", "detail": detail}


def get_links(req, query, extra):
    return req._json(200, {"trade_links": req.server.core.trade_links_enabled()}, extra)


def post_links(req, query, extra):
    body = req._read_json()
    if body is None:
        return None
    if set(body) != {"trade_links"} or not isinstance(body["trade_links"], bool):
        return req._json(400, {"error": BAD_BODY}, extra)
    try:
        on = req.server.core.set_trade_links(body["trade_links"])
    except OSError:
        return req._json(500, {"error": SAVE_FAILED}, extra)
    return req._json(200, {"trade_links": on}, extra)


ROUTES = {
    ("GET", "/api/trade-links"): get_links,
    ("POST", "/api/trade-links"): post_links,
}
