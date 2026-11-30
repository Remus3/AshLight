"""Shared poe.ninja fakes for the price book tests (tests/test_price_book.py,
tests/test_lootfilter_tiers.py; TEST-IMPORT-ALLOW-2: no test module imports
another).

Mocked fetch only; no request ever reaches the network. Bodies are
synthetic, trimmed to the real shapes of research 0019 / 0013 (invented
item names). Tmp cache only."""

import json

from server.al import ninja, pricebook

LEAGUES = json.dumps([{"id": "Example League", "name": "Example League"},
                      {"id": "Standard", "name": "Standard"}]).encode()
CORE = {"items": [{"id": "divine", "name": "Divine Orb", "category": "Currency"}],
        "rates": {"exalted": 531.0}, "primary": "divine", "secondary": "chaos"}
CURRENCY = json.dumps({
    "core": CORE,
    "lines": [{"id": "exalted", "primaryValue": 0.002, "volumePrimaryValue": 30.0},
              {"id": "divine", "primaryValue": 1}],
    "items": [{"id": "exalted", "name": "Exalted Orb"}]}).encode()
UNIQUES = json.dumps({
    "core": CORE,
    "lines": [
        {"id": 1, "itemId": 11, "detailsId": "ember-veil", "name": "Ember Veil",
         "baseType": "Silk Robe", "category": "Body Armour", "levelRequired": 40,
         "primaryValue": 12.5, "listingCount": 342, "corrupted": False,
         "sparkLine": {"totalChange": 8.2, "data": [0, 1.5, None, 8.2]}},
        {"id": 2, "name": "Ember Veil", "baseType": "Silk Robe",
         "primaryValue": 20.0, "listingCount": 3, "corrupted": True,
         "sparkLine": {"totalChange": -40.0, "data": []}},
        {"id": 3, "name": "Ember Veil", "baseType": "Runemastered Silk Robe",
         "primaryValue": 55.0, "listingCount": 30, "corrupted": False,
         "sparkLine": {"totalChange": None, "data": []}},
        {"id": 4, "name": "Hollow Crown", "baseType": "Iron Circlet",
         "primaryValue": 0.004, "listingCount": 900, "corrupted": False,
         "sparkLine": {"totalChange": -25.5, "data": []}},
        {"id": 5, "name": "", "primaryValue": 1}, {"id": 6, "name": "Bad"}, "junk"]}
).encode()
ESSENCES = json.dumps({
    "core": CORE,
    "lines": [{"id": "greater-ruin", "primaryValue": 0.35, "volumePrimaryValue": 40.0,
               "sparkline": {"totalChange": 61.0, "data": [1, 2]}},
              {"id": "lesser-ash", "primaryValue": 0.01, "volumePrimaryValue": 0.2,
               "sparkline": {"totalChange": 300.0, "data": [1, 2]}},
              {"id": "nameless", "primaryValue": 3.0}],
    "items": [{"id": "greater-ruin", "name": "Greater Essence of Ruin"},
              {"id": "lesser-ash", "name": "Lesser Essence of Ash"}]}).encode()


class FakeNet:
    def __init__(self):
        self.calls = []
        self.status = {}
        self.headers = {}  # per status key, e.g. a Retry-After
        self.leagues = LEAGUES  # the league list body; a test may swap it

    def __call__(self, method, url, headers, body=None):
        self.calls.append((method, url, dict(headers)))
        if url.endswith(ninja.LEAGUES_PATH):
            return 200, {}, self.leagues
        for key, code in self.status.items():
            if key in url:
                return code, dict(self.headers.get(key) or {}), b""
        etag = '"e-' + url.rsplit("type=", 1)[-1] + '"'
        if headers.get("If-None-Match") == etag:
            return 304, {"ETag": etag}, b""
        if "type=Currency" in url:
            return 200, {"ETag": etag}, CURRENCY
        if "type=UniqueArmours" in url:
            return 200, {"ETag": etag}, UNIQUES
        if "type=Essences" in url:
            return 200, {"ETag": etag}, ESSENCES
        return 200, {"ETag": etag}, json.dumps({"core": CORE, "lines": []}).encode()


class Clock:
    def __init__(self, t=1_800_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def make_client(tmp_path, net, clock, on=True, league=None, sleep=None):
    state = {"on": on, "league": league}
    d = tmp_path / "ninja"
    c = ninja.RatesClient(d, enabled=lambda: state["on"],
                          league=lambda: state["league"], fetch=net, clock=clock,
                          contact=lambda: "test-contact",
                          book=pricebook.PriceBook(d), sleep=sleep)
    return c, state
