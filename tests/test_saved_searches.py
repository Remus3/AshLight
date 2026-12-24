"""UTIL-SAVED-SEARCHES (decision 0036 amendment 2026-12-02): the player's
saved search strings and trade links (server/al/savedsearches.py), its
token-gated GET / POST /api/saved-searches plug route
(server/al/plug/savedsearches.py), the settings backup block (only when
picked) and the cut-over migrate entry.

The server binds an ephemeral port (0) so a running AshLight is never
touched; runtime state goes to tmp_path.
"""

import http.client
import json
import threading
from pathlib import Path

import pytest

from server.al import http as al_http
from server.al import jsonfile, plug, savedsearches, settingsio
from server.al.core import Core
from server.al.install import migrate
from server.al.plug import savedsearches as plug_searches
from server.al.plug import stores
from server.al.text import savedsearch as words

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "s" * 48
PATH = "/api/saved-searches"
HOSTS = ("pathofexile.com", "poe.ninja", "www.pathofexile.com")
TRADE = "https://www.pathofexile.com/trade2/search/poe2/Standard?q=abc"


def _core(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    return Core(runtime=tmp_path / "rt", log_path=str(log), poll_s=0.05,
                config_path=tmp_path / "local.json")


@pytest.fixture
def srv(tmp_path, monkeypatch):
    monkeypatch.setattr(al_http, "DRAIN_TIMEOUT_S", 0.05)
    core = _core(tmp_path)
    server = al_http.serve(core, TOKEN, port=0, web_root=ROOT / "web",
                           tokens_css=ROOT / "ops" / "fleet_kit" / "tokens.css")
    t = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05},
                         daemon=True)
    t.start()
    yield server
    server.stop()
    core.close()


def req(server, method, path, headers=None, body=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
    h = {"Host": f"127.0.0.1:{server.port}"}
    h.update(headers or {})
    if body is not None and not isinstance(body, bytes):
        body = json.dumps(body).encode("ascii")
        h.setdefault("Content-Type", "application/json")
    conn.request(method, path, body=body, headers=h)
    r = conn.getresponse()
    data = r.read()
    conn.close()
    return r.status, data


def auth():
    return {"X-AL-Token": TOKEN}


def _store(tmp_path, name="saved_searches.json"):
    return savedsearches.SavedSearches(tmp_path / name, hosts=HOSTS)


# -- the store ----------------------------------------------------------------

def test_missing_file_means_no_entry_and_a_read_writes_nothing(tmp_path):
    store = _store(tmp_path)
    assert store.view() == {"schema": 1, "max": 20, "entries": []}
    assert store.export_block() is None
    assert not (tmp_path / "saved_searches.json").exists()


def test_add_saves_with_one_bak_and_reloads(tmp_path):
    path = tmp_path / "saved_searches.json"
    store = _store(tmp_path)
    a = store.add("search", "  Life rings ", '"maximum life" ring')
    b = store.add("link", "My trade", TRADE)
    assert a == {"id": "s1", "kind": "search", "label": "Life rings",
                 "text": '"maximum life" ring'}
    assert b["id"] == "s2" and b["kind"] == "link"
    doc = json.loads(path.read_text(encoding="ascii"))
    assert doc["schema"] == 1 and [e["id"] for e in doc["entries"]] == ["s1", "s2"]
    assert jsonfile.bak_path(path).is_file()
    again = _store(tmp_path).view()["entries"]
    assert again == [a, b]
    raw = path.read_bytes()
    assert b"\r" not in raw and raw.decode("ascii")


def test_remove_and_ids_are_not_reused_below_the_highest(tmp_path):
    store = _store(tmp_path)
    for i in range(3):
        store.add("search", f"n{i}", f"text {i}")
    store.remove("s2")
    assert [e["id"] for e in store.view()["entries"]] == ["s1", "s3"]
    assert store.add("search", "n", "text new")["id"] == "s4"
    with pytest.raises(savedsearches.SearchError) as e:
        store.remove("s2")
    assert str(e.value) == savedsearches.GONE


def test_at_most_twenty_and_no_duplicates(tmp_path):
    store = _store(tmp_path)
    for i in range(savedsearches.MAX_ENTRIES):
        store.add("search", f"n{i}", f"t{i}")
    with pytest.raises(savedsearches.SearchError) as e:
        store.add("search", "x", "another")
    assert str(e.value) == savedsearches.FULL
    store.remove("s1")
    with pytest.raises(savedsearches.SearchError) as e:
        store.add("search", "again", "t2")
    assert str(e.value) == savedsearches.SAME
    assert len(store.view()["entries"]) == 19


@pytest.mark.parametrize("kind,label,text", [
    ("search", "", "x"),
    ("search", "x" * 41, "x"),
    ("search", "bad\nlabel", "x"),
    ("search", "ok", ""),
    ("search", "ok", "x" * 251),
    ("search", "ok", "two\nlines"),
    ("search", 5, "x"),
    ("search", "ok", 5),
    ("note", "ok", "x"),
    ("link", "ok", "http://www.pathofexile.com/trade2"),
    ("link", "ok", "https://example.org/x"),
    ("link", "ok", "https://poe.ninja.evil.example/x"),
    ("link", "ok", "https://notpoe.ninja/x"),
    ("link", "ok", "https://user" + chr(64) + "poe.ninja/x"),  # no literal for the leak sweep
    ("link", "ok", "https://poe.ninja:8443/x"),
    ("link", "ok", "https://poe.ninja/a b"),
    ("link", "ok", "javascript:alert(1)"),
    ("link", "ok", "https://poe.ninja/" + "x" * 2000),
])
def test_bad_entries_are_refused_and_change_nothing(tmp_path, kind, label, text):
    store = _store(tmp_path)
    with pytest.raises(savedsearches.SearchError):
        store.add(kind, label, text)
    assert store.view()["entries"] == []
    assert not (tmp_path / "saved_searches.json").exists()


def test_links_follow_the_link_hosts_file_and_subdomains():
    hosts = savedsearches.load_hosts()
    listed = json.loads((ROOT / "config" / "link_hosts.json").read_text(encoding="ascii"))
    assert list(hosts) == listed["hosts"]
    assert savedsearches.link_ok("https://poe.ninja/poe2/builds", hosts)
    assert savedsearches.link_ok(TRADE, hosts)
    assert savedsearches.link_ok("https://sub.poe2db.tw/us/x", hosts)
    assert not savedsearches.link_ok("https://example.org/", hosts)
    # a missing or broken file refuses every link (fail closed)
    assert savedsearches.load_hosts(ROOT / "config" / "no-such-file.json") == ()
    assert not savedsearches.link_ok("https://poe.ninja/x", ())


def test_file_bounds_drop_bad_rows(tmp_path):
    path = tmp_path / "saved_searches.json"
    good = {"id": "s1", "kind": "search", "label": "a", "text": "b"}
    path.write_text(json.dumps({"schema": 1, "entries": [
        good,
        {"id": "s1", "kind": "search", "label": "dup id", "text": "c"},
        {"id": "s2", "kind": "search", "label": "same text", "text": "b"},
        {"id": "s3", "kind": "link", "label": "off list", "text": "https://example.org/"},
        {"id": "s4", "kind": "search", "label": "extra", "text": "d", "x": 1},
        {"id": "bad", "kind": "search", "label": "id", "text": "e"},
    ] + [{"id": f"s{10 + i}", "kind": "search", "label": "n", "text": f"t{i}"}
         for i in range(30)]}), encoding="ascii")
    rows = _store(tmp_path).view()["entries"]
    assert rows[0] == good and len(rows) == 20
    for bad in ('{"schema": 2, "entries": []}', "[1]", "not json",
                '{"schema": 1, "entries": {}}'):
        path.write_text(bad, encoding="ascii")
        assert _store(tmp_path).view()["entries"] == [], bad


def test_trailing_newline_id_and_host_are_refused(tmp_path):
    # '$' also matches before a trailing newline; the checks use fullmatch
    row = {"id": "s1\n", "kind": "search", "label": "a", "text": "b"}
    with pytest.raises(savedsearches.SearchError):
        savedsearches.clean_row(row, HOSTS)
    good = dict(row, id="s1")
    assert savedsearches.clean_row(good, HOSTS) == good
    doc = {"schema": 1, "entries": [row, dict(good, id="s2", text="c")]}
    assert [r["id"] for r in savedsearches.clean(doc, HOSTS)] == ["s2"]
    hosts_file = tmp_path / "link_hosts.json"
    hosts_file.write_text(json.dumps({"hosts": ["poe.ninja\n", "poe.ninja"]}),
                          encoding="ascii")
    assert savedsearches.load_hosts(hosts_file) == ("poe.ninja",)


def test_damaged_file_is_restored_from_its_bak(tmp_path):
    path = tmp_path / "saved_searches.json"
    _store(tmp_path).add("search", "keep", "me")
    jsonfile.pop_restored()
    path.write_text("{broken", encoding="ascii")
    assert [e["label"] for e in _store(tmp_path).view()["entries"]] == ["keep"]
    assert str(path) in jsonfile.pop_restored()


# -- the plug: attach, Saver retry, Checks words ------------------------------

def test_attach_makes_the_store_saver_and_tick(tmp_path):
    core = _core(tmp_path)
    try:
        assert isinstance(core.saved_searches, savedsearches.SavedSearches)
        assert core.saved_searches.path == Path(core.runtime) / "saved_searches.json"
        assert plug_searches.SAVER in core.savers
        assert plug_searches.tick(core) is True
    finally:
        core.close()


def test_store_words_name_the_saved_searches():
    assert stores.unsaved_text(["searches"]) == (
        "AshLight couldn't save your saved searches yet. It keeps trying on its own.")
    assert stores.restored_text(["saved_searches.json"]) == (
        "Saved searches were damaged and restored from the last good copy.")


def test_failed_write_keeps_the_change_and_retries(srv, monkeypatch):
    core = srv.core
    real = jsonfile.write_json
    fail = {"on": True}

    def flaky(path, doc, **kw):
        if fail["on"] and Path(path).name == "saved_searches.json":
            raise OSError("disk full")
        return real(path, doc, **kw)

    monkeypatch.setattr(jsonfile, "write_json", flaky)
    status, data = req(srv, "POST", PATH, auth(),
                       {"op": "add", "kind": "search", "label": "a", "text": "b"})
    body = json.loads(data)
    assert status == 200 and body["saved"] is False and len(body["entries"]) == 1
    saver = core.savers[plug_searches.SAVER]
    assert saver.dirty
    rows = stores.rows(stores.facts(core, 0), 0)
    assert rows and "saved searches" in rows[0]["detail"]
    fail["on"] = False
    assert saver.flush(force=True) is True
    path = Path(core.runtime) / "saved_searches.json"
    assert json.loads(path.read_text(encoding="ascii"))["entries"][0]["text"] == "b"


# -- the routes ---------------------------------------------------------------

def test_routes_are_plug_routes():
    assert ("GET", PATH) in plug.all_routes() and ("POST", PATH) in plug.all_routes()
    assert PATH not in al_http.GET_ROUTES


def test_routes_need_the_token(srv):
    assert req(srv, "GET", PATH)[0] == 401
    status, _ = req(srv, "POST", PATH, None,
                    {"op": "add", "kind": "search", "label": "a", "text": "b"})
    assert status == 401
    assert srv.core.saved_searches.view()["entries"] == []


def test_add_remove_round_trip_and_refusals(srv):
    status, data = req(srv, "GET", PATH, auth())
    assert status == 200 and json.loads(data)["entries"] == []
    status, data = req(srv, "POST", PATH, auth(),
                       {"op": "add", "kind": "link", "label": "trade", "text": TRADE})
    assert status == 200 and json.loads(data)["entries"][0]["text"] == TRADE
    status, data = req(srv, "POST", PATH, auth(),
                       {"op": "add", "kind": "link", "label": "x",
                        "text": "https://example.org/"})
    assert status == 400 and json.loads(data)["error"] == savedsearches.BAD_LINK
    for bad in ({"op": "add", "kind": "search", "label": "a"}, {"op": "zap"}, [],
                {"op": "remove", "id": "s1", "x": 1}):
        assert req(srv, "POST", PATH, auth(), bad)[0] == 400, bad
    status, data = req(srv, "POST", PATH, auth(), {"op": "remove", "id": "s1"})
    assert status == 200 and json.loads(data)["entries"] == []


# -- the settings backup: only when picked --------------------------------------

def test_export_carries_the_block_only_when_picked(srv):
    srv.core.saved_searches.add("search", "rings", "ring life")
    status, data = req(srv, "GET", "/api/settings-export", auth())
    assert status == 200 and settingsio.SEARCHES_KEY not in json.loads(data)
    status, data = req(srv, "GET", "/api/settings-export?searches=1", auth())
    doc = json.loads(data)
    assert doc[settingsio.SEARCHES_KEY] == {"entries": [
        {"kind": "search", "label": "rings", "text": "ring life"}]}
    assert settingsio.SEARCHES_LEFT_OUT not in doc
    assert settingsio.SEARCHES_KEY not in doc["settings"]


def test_export_fits_the_import_cap_and_counts_the_rest(tmp_path):
    store = savedsearches.SavedSearches(tmp_path / "s.json")
    for i in range(20):
        store.add("link", f"trade {i}", "https://www.pathofexile.com/trade2/search/poe2/"
                  + str(i) + "x" * 1900)
    doc = settingsio.with_saved_searches(
        settingsio.export_doc({}, "0.1.0"), store.export_block(), store.hosts)
    kept = len(doc[settingsio.SEARCHES_KEY]["entries"])
    assert 0 < kept < 20 and doc[settingsio.SEARCHES_LEFT_OUT] == 20 - kept
    assert len(settingsio._text(doc).encode("ascii")) <= settingsio.MAX_BYTES


def test_import_adds_after_the_players_own_and_never_replaces(tmp_path):
    core = _core(tmp_path)
    try:
        core.saved_searches.add("search", "mine", "same text")
        doc = settingsio.export_doc({}, "0.1.0")
        doc[settingsio.SEARCHES_KEY] = {"entries": [
            {"kind": "search", "label": "theirs", "text": "same text"},
            {"kind": "link", "label": "trade", "text": TRADE}]}
        report = core.import_settings(json.loads(json.dumps(doc)))
        assert report["searches_added"] == 1 and report["searches_full"] == 0
        rows = core.saved_searches.view()["entries"]
        assert [r["label"] for r in rows] == ["mine", "trade"]
        saved = json.loads((Path(core.runtime) / "saved_searches.json").read_text("ascii"))
        assert len(saved["entries"]) == 2
    finally:
        core.close()


def test_import_bad_block_applies_nothing(tmp_path):
    core = _core(tmp_path)
    try:
        doc = settingsio.export_doc({"theme": "light"}, "0.1.0")
        doc[settingsio.SEARCHES_KEY] = {"entries": [
            {"kind": "link", "label": "x", "text": "https://example.org/"}]}
        with pytest.raises(settingsio.SettingsError):
            core.import_settings(doc)
        assert core._config().get("theme") is None
        assert core.saved_searches.view()["entries"] == []
    finally:
        core.close()


def test_import_without_a_block_leaves_them_alone(tmp_path):
    core = _core(tmp_path)
    try:
        core.saved_searches.add("search", "mine", "x")
        report = core.import_settings(settingsio.export_doc({}, "0.1.0"))
        assert "searches_added" not in report
        assert len(core.saved_searches.view()["entries"]) == 1
    finally:
        core.close()


# -- the cut-over migrate table -------------------------------------------------

def test_saved_searches_join_the_migrate_table():
    assert "saved_searches.json" in migrate.RUNTIME_FILES
    assert not migrate._never("saved_searches.json")


def test_text_module_bounds_match_the_store():
    assert words.MAX_ENTRIES == savedsearches.MAX_ENTRIES
    assert words.MAX_LABEL == savedsearches.MAX_LABEL
    assert words.MAX_SEARCH == savedsearches.MAX_SEARCH
    assert savedsearches.FULL is words.FULL and savedsearches.BAD_LINK is words.BAD_LINK


def test_core_sentences_are_on_the_copy_sheet():
    sheet = " ".join((ROOT / "docs" / "design" / "copy" / "savedsearch.md")
                     .read_text(encoding="ascii").split())
    for text in (savedsearches.BAD_BODY, savedsearches.BAD_LABEL, savedsearches.BAD_SEARCH,
                 savedsearches.BAD_LINK, savedsearches.FULL, savedsearches.SAME,
                 savedsearches.GONE):
        assert text in sheet, text


def test_modules_are_stdlib_ascii_lf():
    for mod in (savedsearches, plug_searches):
        raw = Path(mod.__file__).read_bytes()
        assert b"\r" not in raw
        text = raw.decode("ascii")
        for bad in ("subprocess", "socket", "urlopen", "requests", "clipboard"):
            assert bad not in text, (mod.__name__, bad)


def test_attaching_a_core_opens_no_link_hosts_file(tmp_path, monkeypatch):
    """Decision 0049 / 0036 amendment 2026-12-02: the host list is read on
    the first link check, never when a core attaches, so a demo or isolated
    core opens nothing outside its own folders."""
    import builtins
    import io
    import os
    seen = []
    real_open, real_os_open = io.open, os.open

    def open_spy(f, mode="r", *a, **k):
        if isinstance(f, (str, os.PathLike)):
            seen.append(os.fspath(f))
        return real_open(f, mode, *a, **k)

    def os_open_spy(p, flags, *a, **k):
        seen.append(os.fspath(p))
        return real_os_open(p, flags, *a, **k)

    loads = []
    real_load = savedsearches.load_hosts
    monkeypatch.setattr(savedsearches, "load_hosts",
                        lambda path=None: loads.append(1) or real_load(path))
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    monkeypatch.setattr(builtins, "open", open_spy)
    monkeypatch.setattr(io, "open", open_spy)
    monkeypatch.setattr(os, "open", os_open_spy)
    core = Core(runtime=tmp_path / "rt", log_path=str(log), tail=False, poll_s=0.05,
                config_path=tmp_path / "local.json")
    try:
        store = core.saved_searches
        assert isinstance(store, savedsearches.SavedSearches)
        assert not [p for p in seen if p.endswith(savedsearches.HOSTS_FILE)]
        assert loads == []
        store.add("search", "maps", "delirium")  # a search string reads no host list
        assert loads == []
        store.add("link", "ninja", "https://poe.ninja/poe2/builds")
        assert loads == [1]  # read on the first link check, then kept
        store.add("link", "trade", TRADE)
        assert loads == [1]
    finally:
        core.close()
