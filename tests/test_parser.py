"""Client.txt parser: prefix, every event type, anti-spoofing."""

from pathlib import Path

from server.al import parser

FIXTURE = Path(__file__).parent / "fixtures" / "client_sample.txt"
P = "2026/11/16 20:00:00 1000 1a2b3c4d [INFO Client 4242] "


def _events():
    return parser.parse_lines(FIXTURE.read_text(encoding="ascii").splitlines())


def _one(body):
    return parser.parse_line(P + body)


def test_prefix_fields():
    ev = _one(": Trade accepted.")
    assert ev["type"] == "trade_accepted"
    assert ev["ts_local"] == "2026-11-16T20:00:00"
    assert ev["counter"] == 1000
    assert ev["pid"] == 4242
    assert ev["level_tag"] == "INFO"
    assert ev["source"] == "client_log"
    assert "raw" not in ev
    assert parser.parse_line(P + ": Trade accepted.", keep_raw=True)["raw"].startswith("2026")


def test_no_prefix_is_ignored():
    assert parser.parse_line("this line has no prefix") is None
    assert parser.parse_line("") is None


def test_crlf_tolerated():
    assert _one(": Trade accepted.\r\n")["type"] == "trade_accepted"


def test_scene_changed_null_and_hideout():
    ev = _one("[SCENE] Set Source [(null)]")
    assert ev["type"] == "scene_changed" and ev["is_null"] and ev["scene"] is None
    assert not ev["is_hideout"]
    ev = _one("[SCENE] Set Source [Felled Hideout]")
    assert ev["scene"] == "Felled Hideout" and ev["is_hideout"] and not ev["is_null"]
    ev = _one("[SCENE] Set Source [The Riverbank]")
    assert ev["scene"] == "The Riverbank" and not ev["is_hideout"]
    assert _one("[SCENE] Load Source [Clearfell]")["scene"] == "Clearfell"
    assert _one("[RENDER] Shader uses incorrect vertex layout") is None
    # OVL-HIDEOUT-AREA (F-118): the area id of the generation line decides;
    # the scene word is only the English fallback. A translated hideout
    # scene name misses the word but its area id is still a hideout.
    gen = _one('Generating level 2 area "HideoutFelled" with seed 1')
    assert gen["type"] == "area_generated" and gen["area_id"] == "HideoutFelled"
    assert parser.is_hideout_area(gen["area_id"])
    assert not parser.is_town_area(gen["area_id"])
    ev = _one("[SCENE] Set Source [Versteck der Gefallenen]")
    assert ev["scene"] == "Versteck der Gefallenen" and not ev["is_hideout"]
    town = _one('Generating level 15 area "G1_town" with seed 1')
    assert parser.is_town_area(town["area_id"])
    assert not parser.is_hideout_area(town["area_id"])
    for aid in ("G1_2", "MapCrypt", "", None, 7):
        assert not parser.is_hideout_area(aid) and not parser.is_town_area(aid)


def test_area_generated():
    ev = _one('Generating level 12 area "G1_4" with seed 99887766')
    assert ev == {**ev, "type": "area_generated", "area_level": 12,
                  "area_id": "G1_4", "seed": "99887766"}


def test_area_entered():
    ev = _one(": You have entered The Riverbank.")
    assert ev["type"] == "area_entered" and ev["name"] == "The Riverbank"


def test_level_up():
    ev = _one(": Emberwright (Witch) is now level 3")
    assert (ev["type"], ev["character"], ev["class"], ev["level"]) == (
        "level_up", "Emberwright", "Witch", 3)
    ev = _one(": Odd (Name) Here (Mercenary) is now level 40")
    assert ev["character"] == "Odd (Name) Here" and ev["class"] == "Mercenary"


def test_death_and_suicide():
    ev = _one(": Emberwright has been slain.")
    assert ev["type"] == "death" and ev["character"] == "Emberwright" and not ev["suicide"]
    ev = _one(": Emberwright has committed suicide.")
    assert ev["type"] == "death" and ev["suicide"]


def test_whisper_in_with_guild_and_trade():
    ev = _one('@From <GLD> Tradewind: Hi, I would like to buy your Grim Bane Ruby Ring '
              'listed for 5 exalted in Standard (stash tab "Sale"; position: left 3, top 7)')
    assert ev["type"] == "whisper_in" and ev["from"] == "Tradewind"
    assert ev["guild_tag"] == "GLD"
    tr = ev["trade"]
    assert tr["item"] == "Grim Bane Ruby Ring"
    assert tr["price_amount"] == 5 and tr["price_currency"] == "exalted"
    assert tr["league"] == "Standard" and tr["stash_tab"] == "Sale"
    assert (tr["left"], tr["top"]) == (3, 7)


def test_whisper_trade_unpriced_and_exchange():
    ev = _one('@From Quietfox: Hi, I would like to buy your Plain Belt in Standard '
              '(stash tab "Dump"; position: left 1, top 2)')
    assert ev["trade"]["item"] == "Plain Belt" and ev["trade"]["price_amount"] is None
    ev = _one("@From Coinmonger: Hi, I'd like to buy your 10 Chaos Orb for my 1 Divine Orb "
              "in Standard.")
    tr = ev["trade"]
    assert tr["kind"] == "exchange" and tr["item"] == "Chaos Orb"
    assert tr["want_amount"] == 10 and tr["price_amount"] == 1
    assert tr["price_currency"] == "Divine Orb" and tr["league"] == "Standard"


def test_plain_whisper_and_out():
    ev = _one("@From Pal: hey there")
    assert ev["type"] == "whisper_in" and "trade" not in ev and ev["text"] == "hey there"
    ev = _one("@To Tradewind: omw")
    assert ev["type"] == "whisper_out" and ev["to"] == "Tradewind" and ev["text"] == "omw"


def test_chat_channels():
    got = {_one(b)["channel"] for b in ("#A: x", "$B: x", "%C: x", "&D: x")}
    assert got == {"global", "trade", "party", "guild"}
    ev = _one("$<MKT> Merchant: WTS stuff")
    assert ev["guild_tag"] == "MKT" and ev["character"] == "Merchant"


def test_chat_cannot_spoof_system_events():
    ev = _one("%Partyguy: Emberwright (Witch) is now level 99")
    assert ev["type"] == "chat"
    assert _one("Tradewind has joined the area.") is None


def test_afk_dnd():
    ev = _one(': AFK mode is now ON. Autoreply "back soon"')
    assert ev["type"] == "afk_changed" and ev["on"] and "back soon" in ev["autoreply"]
    assert _one(": AFK mode is now OFF.")["on"] is False
    assert _one(": DND mode is now ON.")["type"] == "dnd_changed"
    assert _one(": DND mode is now OFF.")["on"] is False


def test_join_leave_trade_accepted_unknown():
    assert _one(": Tradewind has joined the area.")["type"] == "player_joined_area"
    assert _one(": Tradewind has left the area.")["character"] == "Tradewind"
    assert _one(": Trade accepted.")["type"] == "trade_accepted"
    ev = _one(": Some brand new system message")
    assert ev == {**ev, "type": "unknown_system_line", "body": "Some brand new system message"}


def test_unknown_system_body_is_capped():
    from server.al import langguard, logshapes
    cap = parser.UNKNOWN_BODY_CAP
    assert cap > logshapes.LONG_LINE
    ev = _one(": " + "x" * 8000)
    assert ev["type"] == "unknown_system_line" and len(ev["body"]) == cap
    assert _one(": " + "y" * 100)["body"] == "y" * 100
    # a foreign letter inside the kept prefix still trips langguard's check
    ev = _one(": " + "a" * 10 + "\u0436" + "b" * 3000)
    assert langguard._foreign_letters(ev["body"])
    # a long body still classes as long
    long_ev = _one(": " + "x" * 3000)
    assert logshapes.classify(P + ": " + "x" * 3000, long_ev)[0] == "long"


def test_session_connect():
    ev = _one("Connecting to instance server at 10.0.0.1:6112")
    assert ev["type"] == "session_connect" and ev["port"] == 6112


def test_char_select_on_the_login_host_only():
    # a relog through character select writes no log file opening marker
    ev = _one("Async connecting to xyz.login.pathofexile2.com:21262")
    assert ev["type"] == "char_select"
    ev = _one("Async connecting to a-b.c.login.pathofexile2.com:1")
    assert ev["type"] == "char_select"
    # other hosts and look-alikes are ignored
    assert _one("Async connecting to 192.0.2.1:6112") is None
    assert _one("Async connecting to xyz.login.pathofexile2.com.evil.net:1") is None
    assert _one("Async connecting to login.pathofexile2.com:21262") is None
    assert _one("Async connecting to xyz.login.pathofexile2.com:21262 x") is None
    # a chat line cannot spoof it
    ev = _one("#Spammer: Async connecting to xyz.login.pathofexile2.com:1")
    assert ev["type"] == "chat"


def test_fixture_covers_every_event_type():
    types = {e["type"] for e in _events()}
    want = {"session_connect", "scene_changed", "area_generated", "area_entered",
            "level_up", "death", "whisper_in", "whisper_out", "chat", "afk_changed",
            "dnd_changed", "player_joined_area", "player_left_area", "trade_accepted",
            "unknown_system_line"}
    assert want <= types, want - types


def test_fixture_is_ascii_lf():
    data = FIXTURE.read_bytes()
    data.decode("ascii")
    assert b"\r" not in data


# --- LIVE-1 (2026-11-16): shapes seen in a real PoE2 Client.txt. The fixture
# is synthetic and anonymised (made-up names, TEST-NET addresses, fake seeds);
# only the line SHAPES come from the live log.
LIVE = Path(__file__).parent / "fixtures" / "client_live_shapes.txt"


def _live():
    return parser.parse_lines(LIVE.read_text(encoding="ascii").splitlines())


def test_live_fixture_is_ascii_lf():
    data = LIVE.read_bytes()
    data.decode("ascii")
    assert b"\r" not in data


def test_live_unknown_scene_is_transient_not_a_zone():
    # "(unknown)" is the login / character-select / full-screen panel scene.
    ev = _one("[SCENE] Set Source [(unknown)]")
    assert ev["type"] == "scene_changed" and ev["is_transient"]
    assert ev["scene"] is None and not ev["is_null"] and not ev["is_hideout"]


def test_live_act_scene_is_transient_not_a_zone():
    # "Act <N>" shows for a few seconds (world map) and the same zone returns.
    ev = _one("[SCENE] Set Source [Act 1]")
    assert ev["is_transient"] and ev["scene"] == "Act 1" and not ev["is_null"]
    assert not _one("[SCENE] Set Source [The Riverbank]")["is_transient"]
    assert not _one("[SCENE] Set Source [(null)]")["is_transient"]
    assert not _one("[SCENE] Set Source [Actor Hideout]")["is_transient"]


def test_live_debug_level_and_short_hex_prefix():
    line = '2026/11/16 21:00:01 59200 2a3b4c5 [DEBUG Client 5150] Generating level 1 area "G1_1" with seed 1'
    ev = parser.parse_line(line)
    assert ev["type"] == "area_generated" and ev["level_tag"] == "DEBUG"


def test_live_trade_cancelled():
    assert _one(": Trade cancelled.")["type"] == "trade_cancelled"


def test_live_npc_dialogue_and_engine_lines_ignored():
    assert _one("Riverside Miller: Grind you down!") is None
    assert _one("[WINDOW] Gained focus") is None


def test_live_fixture_event_types():
    evs = _live()
    types = [e["type"] for e in evs]
    for t in ("scene_changed", "session_connect", "area_generated", "level_up", "chat",
              "unknown_system_line", "trade_cancelled"):
        assert t in types, t
    lv = [e for e in evs if e["type"] == "level_up"][0]
    assert (lv["character"], lv["class"], lv["level"]) == ("Cinderwisp", "Sorceress", 2)
    chans = sorted(e["channel"] for e in evs if e["type"] == "chat")
    assert chans == ["global", "trade"]
    areas = [(e["area_level"], e["area_id"]) for e in evs if e["type"] == "area_generated"]
    assert areas == [(1, "G1_1"), (15, "G1_town")]
    assert "area_entered" not in types  # PoE2 does not log "You have entered"


# --- TEST-LIVE-RESTART (live check 2026-11-17): a game start writes the
# opening marker with no [LEVEL Client pid] prefix; it is the run boundary.
RESTART = Path(__file__).parent / "fixtures" / "client_live_restart.txt"


def test_live_marker_is_log_opened_event():
    ev = parser.parse_line("2026/11/17 10:00:03 ***** LOG FILE OPENING *****")
    assert ev["type"] == "log_opened"
    assert ev["ts_local"] == "2026-11-17T10:00:03"
    assert ev["source"] == "client_log" and "pid" not in ev


def test_live_restart_fixture_is_ascii_lf():
    data = RESTART.read_bytes()
    data.decode("ascii")
    assert b"\r" not in data


def test_live_restart_fixture_events():
    evs = parser.parse_lines(RESTART.read_text(encoding="ascii").splitlines())
    types = [e["type"] for e in evs]
    assert types.count("log_opened") == 2
    assert types[-2:] == ["log_opened", "scene_changed"]


# --- RUN-LEDGER-CORE: the parse ledger reads the scene operation and the
# trade template kind from the event (fields only, no pattern change).

def test_scene_op_set_and_load():
    assert _one("[SCENE] Set Source [The Riverbank]")["scene_op"] == "set"
    assert _one("[SCENE] Load Source [Clearfell]")["scene_op"] == "load"
    assert _one("[SCENE] Set Source [(null)]")["scene_op"] == "set"
    assert _one("[SCENE] Load Source [(unknown)]")["scene_op"] == "load"


def test_trade_template_kind():
    priced = parser.parse_trade('Hi, I would like to buy your Ring listed for 5 exalted '
                                'in Standard (stash tab "S"; position: left 3, top 7)')
    unpriced = parser.parse_trade('Hi, I would like to buy your Belt in Standard '
                                  '(stash tab "D"; position: left 1, top 2)')
    exchange = parser.parse_trade("Hi, I'd like to buy your 10 Chaos Orb for my 1 "
                                  "Divine Orb in Standard.")
    assert [t["template"] for t in (priced, unpriced, exchange)] == list(
        parser.TRADE_TEMPLATES)
    assert priced["kind"] == unpriced["kind"] == "item" and exchange["kind"] == "exchange"


# --- C26 (research 0050 R11): lines that carry a known anchor but match no
# pattern are counted by the ledger's drift counter; the live shapes never.

def test_c26_anchor_lines_in_their_known_shape_parse():
    for body, kind in (('Generating level 3 area "G1_2" with seed 5', "area_generated"),
                       ("[SCENE] Set Source [The Riverbank]", "scene_changed"),
                       (": Emberwright (Witch) is now level 3", "level_up"),
                       (": Emberwright has been slain.", "death")):
        assert _one(body)["type"] == kind, body


def test_c26_changed_anchor_lines_are_counted_once_each():
    from server.al import logshapes
    drift = logshapes.Drift()
    changed = ["Generating level 3 area G1_2 seed 5",
               "[SCENE] Set Zone [The Riverbank]",
               ": Emberwright is now level 3",
               ": Emberwright has been slain by a Zombie."]
    for body in changed:
        ev = _one(body)
        assert ev is None or ev["type"] == "unknown_system_line", body
        assert drift.observe(P + body, ev), body
    assert drift.run == 4 and drift.due
    # chat that quotes an anchor phrase is never a miss
    for body in ("%Pal: Emberwright (Witch) is now level 99", "#Pal: x has been slain"):
        assert not drift.observe(P + body, _one(body))
    # a new game run starts a fresh count
    drift.observe("2026/11/17 10:00:03 ***** LOG FILE OPENING *****",
                  parser.parse_line("2026/11/17 10:00:03 ***** LOG FILE OPENING *****"))
    assert drift.run == 0 and not drift.due and drift.total == 4


def test_c26_live_shapes_fixture_counts_no_miss():
    from server.al import logshapes
    drift = logshapes.Drift()
    for ln in LIVE.read_text(encoding="ascii").splitlines():
        drift.observe(ln, parser.parse_line(ln))
    for ln in RESTART.read_text(encoding="ascii").splitlines():
        drift.observe(ln, parser.parse_line(ln))
    assert drift.total == 0


# --- RUN-LIVE1-FIXTURES (wave 23): LIVE-1 items the parse ledger marked
# VERIFIED live on 2026-11-21 (tools/live1_report.py: DEATH, JOINED,
# ACCEPTED). Each line is built from the ledger's masked shape (a pattern id
# hit, never a raw line): made-up names, the live prefix form. The lines stay
# here, not in client_live_shapes.txt, because that file's exact event and
# pattern-id counts are pinned by test_logshapes, test_ledger_wire,
# test_bus_state and test_resume.
LIVE1_VERIFIED = {
    "death": "2026/11/21 23:10:00 9100 4c5d6e7f [INFO Client 6262] : Emberline has been slain.",
    "joined": "2026/11/21 22:30:00 9200 4c5d6e7f [INFO Client 6262] : Tradewind has joined the area.",
    "left": "2026/11/21 22:31:00 9300 4c5d6e7f [INFO Client 6262] : Tradewind has left the area.",
    "trade_accepted": "2026/11/21 22:32:00 9400 4c5d6e7f [INFO Client 6262] : Trade accepted.",
}


def test_live1_verified_death():
    ev = parser.parse_line(LIVE1_VERIFIED["death"])
    assert ev["type"] == "death" and ev["character"] == "Emberline"
    assert ev["suicide"] is False and ev["level_tag"] == "INFO"


def test_live1_verified_joined_and_left():
    ev = parser.parse_line(LIVE1_VERIFIED["joined"])
    assert (ev["type"], ev["character"]) == ("player_joined_area", "Tradewind")
    ev = parser.parse_line(LIVE1_VERIFIED["left"])
    assert (ev["type"], ev["character"]) == ("player_left_area", "Tradewind")


def test_live1_verified_trade_accepted():
    assert parser.parse_line(LIVE1_VERIFIED["trade_accepted"])["type"] == "trade_accepted"


def test_live1_verified_lines_hit_the_ledger_ids_and_no_drift():
    from server.al import logshapes
    led = logshapes.Ledger()
    drift = logshapes.Drift()
    for ln in LIVE1_VERIFIED.values():
        ev = parser.parse_line(ln)
        led.observe(ln, ev, now=1000.0)
        assert not drift.observe(ln, ev), ln
    assert set(LIVE1_VERIFIED) <= set(led.hits)
    for item in ("DEATH", "JOINED", "ACCEPTED"):
        assert any(i in led.hits for i in logshapes.LIVE1_ITEMS[item]), item
    assert led.shapes == {}  # matched events keep no shape


def test_live1_verified_ids_left_the_unverified_comments():
    src = Path(parser.__file__).read_text(encoding="utf-8")
    for word in ("has been slain. - VERIFIED live", "has left the area. - VERIFIED live",
                 "Trade accepted. - VERIFIED live"):
        assert word in src, word


# --- ENGINE-PARSER-SYSTEM-DISPATCH: _system checks a cheap prefix / suffix
# before each regex. The reference below is the old regex-in-a-row chain;
# every corpus line must give the same event through both.

_SYSTEM_REGEXES = ("LEVEL_UP", "DEATH", "ENTERED", "AFK", "DND", "JOINED", "LEFT",
                   "TRADE_ACCEPTED", "TRADE_CANCELLED")


def _reference_system(body):
    p = parser
    m = p.LEVEL_UP.match(body)
    if m:
        return {"type": "level_up", "character": m.group(1), "class": m.group(2),
                "level": int(m.group(3))}
    m = p.DEATH.match(body)
    if m:
        return {"type": "death", "character": m.group(1),
                "suicide": m.group(2) == "committed suicide"}
    m = p.ENTERED.match(body)
    if m:
        return {"type": "area_entered", "name": m.group(1)}
    for rx, kind in ((p.AFK, "afk_changed"), (p.DND, "dnd_changed")):
        m = rx.match(body)
        if m:
            ev = {"type": kind, "on": m.group(1) == "ON"}
            if m.group(2):
                ev["autoreply"] = m.group(2)
            return ev
    m = p.JOINED.match(body)
    if m:
        return {"type": "player_joined_area", "character": m.group(1)}
    m = p.LEFT.match(body)
    if m:
        return {"type": "player_left_area", "character": m.group(1)}
    if p.TRADE_ACCEPTED.match(body):
        return {"type": "trade_accepted"}
    if p.TRADE_CANCELLED.match(body):
        return {"type": "trade_cancelled"}
    return {"type": "unknown_system_line", "body": body}


_FIXTURES = Path(__file__).parent / "fixtures"
_EDGE_BODIES = (
    "Ash (Witch) is now level 7", "Ash (Witch) is now level 7.", "Ash is now level 7",
    "Ash has been slain", "Ash has been slain.", "Ash has committed suicide.",
    "Ash has been slain by a Zombie.", "You have entered Clearfell.",
    "You have entered Clearfell", "AFK mode is now ON. Autoreply \"brb\"",
    "AFK mode is now OFF.", "DND mode is now ON.", "DND mode is now OFF. x 3",
    "Pal has joined the area.", "Pal has left the area", "Trade accepted.",
    "Trade cancelled", "Trade accepted by nobody", "Trade window opened",
    "AFK mode is now ON. Ash has been slain.",
    "You have entered X (Y) is now level 5", "AFK mode is now ON. Pal has left the area.",
    "", ".", "x", "slain", "the area.", "Trade ", "Some new system message.",
    "12 items were identified",
)


def _corpus_lines():
    paths = sorted(p for p in _FIXTURES.rglob("*") if p.is_file()
                   and p.suffix == ".txt" and "client" in p.name.lower())
    assert len(paths) >= 5, paths
    lines = []
    for path in paths:
        lines.extend(path.read_text(encoding="utf-8").splitlines())
    lines.extend(P + ": " + body for body in _EDGE_BODIES)
    lines.extend(P + ":  " + body + "  " for body in _EDGE_BODIES)
    return lines


def test_system_dispatch_same_events_as_regex_chain(monkeypatch):
    lines = _corpus_lines()
    new = [parser.parse_line(ln) for ln in lines]
    monkeypatch.setattr(parser, "_system", _reference_system)
    old = [parser.parse_line(ln) for ln in lines]
    assert new == old
    assert sum(1 for e in new if e and e["type"] == "unknown_system_line") > 0
    assert sum(1 for e in new if e and e["type"] == "level_up") > 0


class _Counting:
    def __init__(self, rx, calls):
        self._rx = rx
        self._calls = calls

    def match(self, text):
        self._calls.append(self._rx.pattern)
        return self._rx.match(text)


def _count_calls(monkeypatch):
    calls = []
    for name in _SYSTEM_REGEXES:
        monkeypatch.setattr(parser, name, _Counting(getattr(parser, name), calls))
    return calls


def test_unknown_system_body_runs_at_most_one_regex(monkeypatch):
    calls = _count_calls(monkeypatch)
    for body in ("Some new system message.", "12 items were identified",
                 "Ash is now level 7", "Ash has been slain by a Zombie.",
                 "Trade window opened", "You have entered", "slain", "x", ""):
        del calls[:]
        ev = parser._system(body)
        assert ev["type"] == "unknown_system_line", body
        assert len(calls) <= 1, (body, calls)
    del calls[:]
    parser._system("Some new system message.")
    assert calls == []  # no prefix / suffix anchor: no regex at all


def test_known_system_body_runs_exactly_one_regex(monkeypatch):
    calls = _count_calls(monkeypatch)
    for body, kind in (("Ash (Witch) is now level 7", "level_up"),
                       ("Ash has been slain.", "death"),
                       ("You have entered Clearfell.", "area_entered"),
                       ("AFK mode is now ON.", "afk_changed"),
                       ("DND mode is now OFF.", "dnd_changed"),
                       ("Pal has joined the area.", "player_joined_area"),
                       ("Pal has left the area.", "player_left_area"),
                       ("Trade accepted.", "trade_accepted"),
                       ("Trade cancelled.", "trade_cancelled")):
        del calls[:]
        assert parser._system(body)["type"] == kind, body
        assert len(calls) == 1, (body, calls)
