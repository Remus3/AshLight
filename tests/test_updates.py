"""DEP-16: the release check client (server/al/updates.py, decision 0065).
REL-UPDATE-WIRE: the core tick, the acknowledgement POST, the settings
import rule and the snapshot 'update' block.
REL-UPDATE-TRIGGER: the installer start by itself while the game is idle,
'Update now' and the click-only switch (injected spawner only: no test
starts a process).

Transport and clock are injected: no test touches the network."""

import http.client
import json
import threading
from pathlib import Path

import pytest

from server.al import VERSION, settingsio, updates, webfetch
from server.al import core as core_mod
from server.al.http import serve

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "u" * 48

# TEST-UPDATES-NINJA-STUB: a background thread that raises (the al-ninja
# league read hitting a GitHub-only fake) fails the test, never a warning.
pytestmark = pytest.mark.filterwarnings(
    "error::pytest.PytestUnhandledThreadExceptionWarning")

REPO = "example-owner/example-app"
T0 = 1_800_000_000.0
DAY = updates.DAY_S
CHECK = updates.CHECK_S


def release(tag="v9.0.0", prerelease=False, **extra):
    doc = {"tag_name": tag, "prerelease": prerelease, "draft": False,
           "published_at": "2026-11-19T00:00:00Z",
           "html_url": f"https://github.com/{REPO}/releases/tag/{tag}",
           "assets": [{"name": "SHA256SUMS.txt", "size": 300,
                       "digest": "sha256:" + "a" * 64,
                       "browser_download_url": f"https://github.com/{REPO}/releases/download/{tag}/SHA256SUMS.txt"}]}
    doc.update(extra)
    return json.dumps(doc).encode()


class Fake:
    """fetch(method, url, headers, body) recording every call."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []

    def __call__(self, method, url, headers, body=None):
        self.calls.append((method, url, dict(headers)))
        if not self.answers:
            return 200, {"ETag": '"e1"'}, release()
        return self.answers.pop(0)


def client(fake, enabled=True, acked=updates.WORDING_VERSION, repo=REPO, cache=None,
           changelog=None, installed="1.0.0"):
    return updates.UpdateClient(lambda: enabled, lambda: acked, repo=repo, fetch=fake,
                                clock=lambda: T0, cache_dir=cache, changelog=changelog,
                                installed=installed)


def test_disabled_never_calls_the_transport(tmp_path):
    fake = Fake()
    c = client(fake, enabled=False, cache=tmp_path)
    for i in range(5):
        assert c.tick(T0 + i * DAY) is False
    assert fake.calls == []
    assert not (tmp_path / updates.STATE_NAME).exists()
    assert c.view()["ack_needed"] is False


def test_enabled_and_acked_makes_one_call_per_6_h():
    # REL-UPDATE-CHECK-6H (decision 0102 item 5): every 6 h, 4 a day
    assert updates.CHECK_S == 6 * 3600
    assert updates.MAX_READS_DAY == 4
    fake = Fake()
    c = client(fake)
    assert c.tick(T0) is True
    for dt in (1, 3600, CHECK - 1):
        assert c.tick(T0 + dt) is False
    assert len(fake.calls) == 1
    assert c.tick(T0 + CHECK) is True
    assert len(fake.calls) == 2
    for i in range(2, 9):
        assert c.tick(T0 + i * CHECK) is True
    assert len(fake.calls) == 9  # 4 a day over two days, plus the first


def test_never_more_than_4_reads_in_24_h_whatever_next_at_says(tmp_path):
    # a next_at written under a clock that ran ahead makes the check due
    # at once (F8); the rolling cap still holds the day to 4 reads
    fake = Fake()
    c = client(fake, cache=tmp_path)
    for i in range(4):
        assert c.tick(T0 + i * 60) is True
        c.state["next_at"] = T0 + i * 60 + 2 * updates.FUTURE_MAX_S
    assert c.tick(T0 + 300) is False
    assert c.tick(T0 + DAY - 1) is False
    assert len(fake.calls) == 4
    assert c.tick(T0 + DAY) is True  # the first read left the window
    assert len(fake.calls) == 5
    # the recent reads survive a restart
    doc = json.loads((tmp_path / updates.STATE_NAME).read_text(encoding="ascii"))
    assert len(doc["reads"]) == updates.MAX_READS_DAY
    again = client(Fake(), cache=tmp_path)
    again.state["next_at"] = None
    assert again.tick(T0 + DAY + 1) is False


def test_a_bad_reads_list_in_the_state_file_is_dropped(tmp_path):
    (tmp_path / updates.STATE_NAME).write_text(json.dumps(
        {"repo": REPO, "reads": ["x", True, None, -5, T0] + [T0] * 50}),
        encoding="ascii")
    c = client(Fake(), cache=tmp_path)
    assert all(isinstance(t, float) for t in c.state["reads"])
    assert len(c.state["reads"]) <= updates.MAX_READS_DAY


def test_clock_is_used_when_tick_gets_no_time():
    fake = Fake()
    c = client(fake)
    assert c.tick() is True
    assert c.view()["checked_at"] == T0


def test_earlier_opt_in_without_the_acknowledgement_makes_no_request():
    for acked in (None, 0, False, True, "1", updates.WORDING_VERSION - 1):
        fake = Fake()
        c = client(fake, acked=acked)
        assert c.tick(T0) is False
        assert fake.calls == []
        assert c.view()["ack_needed"] is True


def test_empty_or_missing_repository_constant_is_off(tmp_path):
    for repo in ("", "   ", "no-slash", "a/b/c", "-x/y", "a/..", "a/b c", 42):
        fake = Fake()
        c = client(fake, repo=repo)
        assert c.tick(T0) is False
        assert fake.calls == []
        v = c.view()
        assert v["releases_url"] is None and v["ack_needed"] is False
    assert updates.load_repo(tmp_path / "missing.json") == ""
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="ascii")
    assert updates.load_repo(bad) == ""
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"repo": REPO}), encoding="ascii")
    assert updates.load_repo(good) == REPO
    good.write_text(json.dumps({"repo": ""}), encoding="ascii")
    assert updates.load_repo(good) == ""


def test_request_goes_only_to_api_github_with_the_user_agent_and_no_cookie():
    fake = Fake()
    client(fake).tick(T0)
    (method, url, headers), = fake.calls
    assert method == "GET"
    assert url == f"https://api.github.com/repos/{REPO}/releases/latest"
    assert headers["User-Agent"] == webfetch.user_agent(updates.UA_PURPOSE)
    assert headers["User-Agent"].startswith(f"AshLight/{VERSION} ")
    assert "contact" not in headers["User-Agent"]
    assert not any(k.lower() in ("cookie", "authorization") for k in headers)
    assert updates.ALLOWED_HOSTS == ("api.github.com",)


def test_a_redirect_off_the_allow_list_is_never_followed():
    fake = Fake((302, {"Location": "https://evil.example/latest"}, b""))
    c = client(fake)
    assert c.tick(T0) is True
    assert len(fake.calls) == 1
    assert c.view()["error"]
    assert c.tick(T0 + 60) is False  # the failed attempt used the day's read


def test_304_keeps_the_cached_answer_and_parses_nothing(tmp_path, monkeypatch):
    fake = Fake((200, {"ETag": '"abc"'}, release("v2.0.0")),
                (304, {"ETag": '"abc"'}, b"not json at all"))
    c = client(fake, cache=tmp_path)
    c.tick(T0)
    assert c.view()["latest"] == "2.0.0"

    def boom(body):
        raise AssertionError("a 304 must not be parsed")
    monkeypatch.setattr(updates, "_parse_release", boom)
    assert c.tick(T0 + DAY) is True
    assert fake.calls[1][2]["If-None-Match"] == '"abc"'
    v = c.view()
    assert v["latest"] == "2.0.0" and v["newer"] is True and v["error"] is None
    assert v["checked_at"] == T0 + DAY


def test_403_with_a_rate_limit_reset_is_honoured():
    reset = int(T0 + 30 * 3600)
    fake = Fake((403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(reset)}, b"{}"))
    c = client(fake)
    assert c.tick(T0) is True
    assert c.tick(T0 + DAY + 3600) is False  # past the 6 h slot, before the reset
    assert len(fake.calls) == 1
    assert c.tick(reset) is True
    assert len(fake.calls) == 2


def test_retry_after_is_honoured():
    fake = Fake((429, {"Retry-After": str(3 * DAY)}, b""))
    c = client(fake)
    c.tick(T0)
    assert c.tick(T0 + 2 * DAY) is False
    assert c.tick(T0 + 3 * DAY) is True
    assert len(fake.calls) == 2


def test_a_wait_past_seven_days_is_capped():
    fake = Fake((403, {"Retry-After": str(400 * DAY)}, b""))
    c = client(fake)
    c.tick(T0)
    assert c.tick(T0 + updates.WAIT_MAX_S) is True


def test_network_failure_uses_the_day_and_never_raises():
    def broken(method, url, headers, body=None):
        broken.n += 1
        raise webfetch.FetchError("network: down")
    broken.n = 0
    c = updates.UpdateClient(lambda: True, lambda: updates.WORDING_VERSION, repo=REPO,
                             fetch=broken, clock=lambda: T0)
    assert c.tick(T0) is True
    assert c.tick(T0 + 3600) is False
    assert broken.n == 1
    assert c.view()["error"].startswith("request failed")


def test_state_survives_a_restart_and_a_new_repo_starts_fresh(tmp_path):
    fake = Fake((200, {"ETag": '"x"'}, release("v3.1.0")))
    client(fake, cache=tmp_path).tick(T0)
    again = Fake()
    c2 = client(again, cache=tmp_path)
    assert c2.tick(T0 + 60) is False
    assert again.calls == []
    assert c2.view()["latest"] == "3.1.0"
    other = client(again, cache=tmp_path, repo="other-owner/other-app")
    assert other.view()["latest"] is None
    assert other.tick(T0 + 60) is True


def test_cached_answer_keeps_assets_for_the_installer(tmp_path):
    client(Fake(), cache=tmp_path).tick(T0)
    doc = json.loads((tmp_path / updates.STATE_NAME).read_text(encoding="ascii"))
    a, = doc["latest"]["assets"]
    assert a["name"] == "SHA256SUMS.txt" and a["size"] == 300
    assert a["digest"] == "sha256:" + "a" * 64


def test_404_draft_and_garbage_give_no_latest():
    for answer in ((404, {}, b'{"message": "Not Found"}'),
                   (200, {}, release(draft=True)),
                   (200, {}, b"[1, 2]"),
                   (200, {}, b"\xff\xfe")):
        c = client(Fake(answer))
        c.tick(T0)
        v = c.view()
        assert v["latest"] is None and v["newer"] is False


def test_prerelease_never_counts_as_newer_than_a_release():
    assert updates.is_newer("v1.1.0", "1.0.0") is True
    assert updates.is_newer("v1.1.0-rc.1", "1.0.0") is False
    assert updates.is_newer("v1.1.0", "1.0.0", latest_prerelease=True) is False
    assert updates.is_newer("v1.0.0", "1.0.0-rc.2") is True
    assert updates.is_newer("v1.0.0", "1.0.0") is False
    assert updates.is_newer("v0.9.9", "1.0.0") is False
    assert updates.is_newer("junk", "1.0.0") is False
    c = client(Fake((200, {}, release("v5.0.0-rc.1"))))
    c.tick(T0)
    v = c.view()
    assert v["latest"] == "5.0.0-rc.1" and v["newer"] is False and v["prerelease"] is True
    c = client(Fake((200, {}, release("v5.0.0", prerelease=True))))
    c.tick(T0)
    assert c.view()["newer"] is False


def test_semver_precedence():
    order = ["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta",
             "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0"]
    keys = [updates.version_key(updates.parse_version(v)) for v in order]
    assert keys == sorted(keys) and len(set(keys)) == len(keys)
    assert updates.parse_version("1.0.0-01") is None
    assert updates.parse_version("v1.2.3+build.5")[:3] == (1, 2, 3)


CHANGELOG = """# Changelog

Intro line.

## [0.4.0] - 2026-12-03
<!-- lead: hand-written -->
Lead of four.
Second line.
<!-- /lead -->

### Added
- not shown while a lead exists

## [0.3.0] - 2026-12-02

### Added
- Thing A
- Thing B

## [0.2.0] - 2026-12-01
- Two

## [0.1.0] - 2026-11-19
- One
"""


def test_view_carries_installed_latest_notes_url_checked_at_and_ack(tmp_path):
    log = tmp_path / "CHANGELOG.md"
    log.write_text(CHANGELOG, encoding="ascii")
    c = client(Fake((200, {}, release("v0.4.0"))), changelog=log, installed="0.3.0")
    before = c.view()
    assert before["checked_at"] is None and before["latest"] is None
    c.tick(T0)
    v = c.view()
    assert v["installed"] == "0.3.0"
    assert v["latest"] == "0.4.0" and v["newer"] is True
    assert v["releases_url"] == f"https://github.com/{REPO}/releases"
    assert v["checked_at"] == T0
    assert v["ack_needed"] is False
    assert [n["version"] for n in v["notes"]] == ["0.4.0", "0.3.0", "0.2.0"]
    assert v["notes"][0] == {"version": "0.4.0", "date": "2026-12-03",
                             "text": "Lead of four. Second line."}
    assert v["notes"][1]["text"] == "Thing A; Thing B"
    assert set(v) >= {"installed", "latest", "notes", "releases_url", "checked_at", "ack_needed"}


def test_notes_from_the_shipped_changelog_and_a_missing_file(tmp_path):
    notes = updates.changelog_notes()
    assert notes and notes[0]["version"] == VERSION
    assert updates.changelog_notes(tmp_path / "none.md") == []


def test_view_is_json_and_ascii(tmp_path):
    c = client(Fake(), cache=tmp_path)
    c.tick(T0)
    json.dumps(c.view()).encode("ascii")


@pytest.mark.parametrize("value", ["a/b", "Owner-1/repo.name_x"])
def test_clean_repo_accepts_github_names(value):
    assert updates.clean_repo(value) == value


# ------------------------------------------------- REL-UPDATE-WIRE: the core

class GitHubOnly(Fake):
    """Answers the release read; any other host fails the test."""

    def __call__(self, method, url, headers, body=None):
        assert url.startswith("https://api.github.com/"), url
        return super().__call__(method, url, headers, body)


def _core(tmp_path, monkeypatch, fake, cfg=None, repo=REPO):
    def no_read(path=None):
        raise AssertionError("a test core never reads config/public_repo.json")
    monkeypatch.setattr(updates, "load_repo", no_read)
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    path = tmp_path / "local.json"
    path.write_text(json.dumps(cfg or {"web_data": False}), encoding="ascii")
    core = core_mod.Core(runtime=tmp_path / "rt", log_path=str(log), tail=False,
                         config_path=path, web_fetch=fake, update_repo=repo)
    # TEST-UPDATES-NINJA-STUB: turning web data on starts the al-ninja
    # refresh (league list, overviews) on its own thread; these tests cover
    # the release check only, so the poe.ninja refresh is stubbed out and
    # no ninja request (fake or real) is ever made.
    core.ninja_refreshes = []
    monkeypatch.setattr(core.rates, "refresh_async",
                        lambda: core.ninja_refreshes.append(True) or False)
    clock = [T0]
    core.updates.clock = lambda: clock[0]
    return core, path, clock


def _run(core, now=None):
    thread = core.tick_update(now)
    if thread is not None:
        thread.join(10)
        assert not thread.is_alive()
    return thread


def test_core_tick_drives_the_client_once_a_day_only_when_on_and_acked(tmp_path, monkeypatch):
    fake = GitHubOnly()
    core, cfg, clock = _core(tmp_path, monkeypatch, fake)
    assert core.updates.state_file().parent == tmp_path / "rt" / "cache" / "updates"
    assert core.updates.changelog == tmp_path / "rt" / "CHANGELOG.md"
    for _ in range(3):  # web data off: never a request, whatever the day
        assert _run(core) is None
        clock[0] += DAY
    assert fake.calls == []
    core.set_web_data(True)  # an opt-in with no acknowledgement
    assert core.ninja_refreshes == [True]  # asked for, stubbed: no thread
    assert core.web_data_acked() is None
    for _ in range(3):
        assert _run(core) is None
        clock[0] += DAY
    assert fake.calls == []
    assert core.state.snapshot()["update"]["ack_needed"] is True
    core.set_web_data(None, ack=updates.WORDING_VERSION)
    assert core.web_data_acked() == updates.WORDING_VERSION
    assert core.web_data_enabled() is True
    assert _run(core) is not None
    assert len(fake.calls) == 1
    for dt in (1, 3600, CHECK - 1):  # at most once per 6 h
        assert _run(core, clock[0] + dt) is None
    assert len(fake.calls) == 1
    clock[0] += DAY
    assert _run(core) is not None
    assert len(fake.calls) == 2
    core.set_web_data(False)  # off again: due, but no request
    clock[0] += DAY
    assert _run(core) is None
    assert len(fake.calls) == 2
    saved = json.loads(cfg.read_text(encoding="ascii"))
    assert saved["web_data_ack"] == updates.WORDING_VERSION and saved["web_data"] is False


@pytest.mark.parametrize("old", [0, True, "1", updates.WORDING_VERSION - 1])
def test_an_old_wording_version_in_the_config_makes_no_request(tmp_path, monkeypatch, old):
    fake = GitHubOnly()
    core, _, _ = _core(tmp_path, monkeypatch, fake, cfg={"web_data": True, "web_data_ack": old})
    assert _run(core) is None
    assert fake.calls == []
    assert core.state.snapshot()["update"]["ack_needed"] is True


def test_set_web_data_refuses_another_wording_version(tmp_path, monkeypatch):
    core, cfg, _ = _core(tmp_path, monkeypatch, GitHubOnly())
    before = cfg.read_text(encoding="ascii")
    for bad in (0, True, "1", 1.0, updates.WORDING_VERSION + 1):
        with pytest.raises(ValueError):
            core.set_web_data(True, ack=bad)
    assert cfg.read_text(encoding="ascii") == before


def test_tick_sources_starts_the_read_and_never_waits_for_it(tmp_path, monkeypatch):
    gate, seen = threading.Event(), []

    def slow(method, url, headers, body=None):
        seen.append(url)
        assert gate.wait(10)
        return 200, {}, release("v9.0.0")
    core, _, _ = _core(tmp_path, monkeypatch, slow,
                       cfg={"web_data": True, "web_data_ack": updates.WORDING_VERSION})
    core.tick_sources()  # returns while the request is still open
    thread = core._update_thread
    assert thread is not None and thread.is_alive()
    assert core.tick_update() is None  # a read in flight is never doubled
    gate.set()
    thread.join(10)
    assert seen == [f"https://api.github.com/repos/{REPO}/releases/latest"]
    assert core.state.snapshot()["update"]["latest"] == "9.0.0"


def test_snapshot_update_block_carries_the_view_and_no_event_text(tmp_path, monkeypatch):
    fake = GitHubOnly((200, {"ETag": '"e"'}, release("v9.0.0")))
    core, _, _ = _core(tmp_path, monkeypatch, fake,
                       cfg={"web_data": True, "web_data_ack": updates.WORDING_VERSION})
    before = core.state.snapshot()
    assert before["update"] is None
    _run(core)
    snap = core.state.snapshot()
    block = snap["update"]
    assert set(block) >= {"installed", "latest", "notes", "releases_url", "checked_at",
                          "ack_needed"}
    assert block["installed"] == VERSION and block["latest"] == "9.0.0"
    assert block["releases_url"] == f"https://github.com/{REPO}/releases"
    assert block["checked_at"] == T0 and block["ack_needed"] is False
    assert block["notes"] == []  # a test core never reads the shipped CHANGELOG.md
    assert "text" not in block  # no card or event text, only the view
    assert snap["recent_events"] == before["recent_events"]
    assert snap["events_seen"] == before["events_seen"]
    view = core.updates.view()
    assert {k: block[k] for k in view} == view
    # REL-UPDATE-TRIGGER: the two added keys (a checkout: nothing staged)
    assert set(block) - set(view) == {"staged", "click_only"}
    assert block["staged"] is None and block["click_only"] is False
    # an unchanged view bumps no version, so SSE pushes nothing new
    version = core.state.version
    assert core.publish_update() is False and core.state.version == version
    json.dumps(block).encode("ascii")


def test_a_test_core_without_a_repository_stays_off(tmp_path, monkeypatch):
    fake = GitHubOnly()
    core, _, _ = _core(tmp_path, monkeypatch, fake, repo=None,
                       cfg={"web_data": True, "web_data_ack": updates.WORDING_VERSION})
    assert core.updates.repo == ""
    assert _run(core) is None and fake.calls == []
    block = core.state.snapshot()["update"]
    assert block["releases_url"] is None and block["ack_needed"] is False


def test_settings_import_never_sets_web_data_ack(tmp_path, monkeypatch):
    assert "web_data_ack" in settingsio.NEVER and "web_data_ack" not in settingsio.ALLOWED
    doc = {"kind": settingsio.KIND, "schema": settingsio.SCHEMA,
           "settings": {"web_data_ack": updates.WORDING_VERSION, "league": "L"}}
    update, report = settingsio.parse_import(doc, {"web_data": True})
    assert update == {"league": "L"} and "web_data_ack" in report["ignored"]
    assert "web_data_ack" not in settingsio.export_doc(
        {"web_data_ack": updates.WORDING_VERSION}, "v")["settings"]
    core, cfg, _ = _core(tmp_path, monkeypatch, GitHubOnly(), cfg={"web_data": True})
    core.import_settings(doc)
    saved = json.loads(cfg.read_text(encoding="ascii"))
    assert "web_data_ack" not in saved and saved["league"] == "L"
    assert core.web_data_acked() is None


def _req(port, method, path, body=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    raw = json.dumps(body).encode("ascii") if body is not None else None
    headers = {"Host": f"127.0.0.1:{port}", "X-AL-Token": TOKEN}
    if raw is not None:
        headers.update({"Content-Type": "application/json", "Content-Length": str(len(raw))})
    conn.request(method, path, body=raw, headers=headers)
    r = conn.getresponse()
    out = (r.status, json.loads(r.read().decode("ascii")))
    conn.close()
    return out


def test_post_web_data_with_ack_stores_the_wording_version(tmp_path, monkeypatch):
    core, cfg, _ = _core(tmp_path, monkeypatch, GitHubOnly())
    server = serve(core, TOKEN, port=0, web_root=ROOT / "web",
                   tokens_css=ROOT / "ops" / "fleet_kit" / "tokens.css")
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05},
                     daemon=True).start()
    try:
        status, doc = _req(server.port, "GET", "/api/web-data")
        assert status == 200
        assert doc["wording_version"] == updates.WORDING_VERSION
        assert doc["ack_needed"] is False and doc["acked"] is False
        assert any("update check" in u for u in doc["uses"])
        # an opt-in from a page without the new sentence: no acknowledgement
        status, doc = _req(server.port, "POST", "/api/web-data", {"enabled": True})
        assert status == 200 and doc["web_data"] is True and doc["ack_needed"] is True
        assert "web_data_ack" not in json.loads(cfg.read_text(encoding="ascii"))
        before = cfg.read_text(encoding="ascii")
        for bad in (0, True, "1", None, 1.5, updates.WORDING_VERSION + 1):
            status, _ = _req(server.port, "POST", "/api/web-data",
                             {"enabled": False, "ack": bad})
            assert status == 400, bad
        assert cfg.read_text(encoding="ascii") == before  # nothing written
        status, doc = _req(server.port, "POST", "/api/web-data",
                           {"enabled": True, "ack": updates.WORDING_VERSION})
        assert status == 200 and doc["acked"] is True and doc["ack_needed"] is False
        saved = json.loads(cfg.read_text(encoding="ascii"))
        assert saved["web_data_ack"] == updates.WORDING_VERSION and saved["web_data"] is True
        # the acknowledgement alone is accepted too and keeps the switch
        status, doc = _req(server.port, "POST", "/api/web-data", {"enabled": False})
        assert status == 200
        status, doc = _req(server.port, "POST", "/api/web-data",
                           {"ack": updates.WORDING_VERSION})
        assert status == 200 and doc["web_data"] is False and doc["acked"] is True
    finally:
        server.shutdown()
        server.server_close()


# -- REL-UPDATE-TRIGGER (F-077, DEP-17) ---------------------------------------

ON = {"web_data": True, "web_data_ack": updates.WORDING_VERSION}


class Child:
    """A started process stand-in: poll() is None while it runs."""

    def __init__(self):
        self.code = None

    def poll(self):
        return self.code


class Spawner:
    """The injected spawner: records every start, never runs anything."""

    def __init__(self, fail=False):
        self.calls = []
        self.children = []
        self.fail = fail

    def __call__(self, argv, creationflags=0):
        self.calls.append((list(argv), creationflags))
        if self.fail:
            raise OSError("no such file")
        child = Child()
        self.children.append(child)
        return child

    def finish(self):
        for child in self.children:
            child.code = 0


def _installed(tmp_path, monkeypatch):
    """An installed copy by its home (AL_HOME); no marker, nothing staged."""
    home = tmp_path / "home"
    (home / "staged").mkdir(parents=True)
    monkeypatch.setenv("AL_HOME", str(home))
    return home


def _trigger_core(tmp_path, monkeypatch, cfg=ON, installed=True, idle=True, spawn=None):
    """A test core whose cached answer names v9.0.0 (newer than VERSION)."""
    if not installed:
        monkeypatch.delenv("AL_HOME", raising=False)
    fake = GitHubOnly((200, {"ETag": '"e"'}, release("v9.0.0")))
    core, path, clock = _core(tmp_path, monkeypatch, fake, cfg=dict(ON))
    core.update_spawn = spawn if spawn is not None else Spawner()
    _run(core)  # the day's read (web data on, acknowledged): latest 9.0.0
    assert core.updates.newer_version() == "9.0.0"
    assert core.update_spawn.calls == []  # the read pass starts nothing
    home = _installed(tmp_path, monkeypatch) if installed else None
    path.write_text(json.dumps(cfg), encoding="ascii")
    core.state.set_tailer(consented=True, idle=idle)
    return core, path, clock, home


def test_idle_installed_copy_starts_the_installer_once_hidden_below_normal(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    assert core.game_idle() is True
    spawn = core.update_spawn
    _run(core)
    assert len(spawn.calls) == 1
    argv, flags = spawn.calls[0]
    assert Path(argv[1]).name == "boot.py"
    # REL-UPDATE-AUTO-IDLE: the automatic start is not a click
    assert argv[2:] == ["server.al.install", "update", "--yes", "--home", str(home),
                        updates.AUTO_ARG]
    assert Path(argv[0]).name.lower() in ("pythonw.exe", "python.exe", "pythonw", "python")
    assert flags == updates.creation_flags()
    if updates.os.name == "nt":
        for bit in (updates.BELOW_NORMAL, updates.NO_WINDOW, updates.DETACHED):
            assert flags & bit
    for _ in range(3):  # never beside a run still going
        _run(core)
    assert len(spawn.calls) == 1
    spawn.finish()
    _run(core, clock[0] + 3600)  # ended, same day: once a day per version
    assert len(spawn.calls) == 1
    clock[0] += DAY
    _run(core)
    assert len(spawn.calls) == 2
    spawn.finish()
    # staged now: never started for that version again
    (home / "staged" / "9.0.0.json").write_text(json.dumps({"version": "9.0.0"}),
                                                encoding="ascii")
    clock[0] += DAY
    _run(core)
    assert len(spawn.calls) == 2
    assert core.state.snapshot()["update"]["staged"] == "9.0.0"


def _report(home, status, stage, version="9.0.0"):
    folder = home / "logs" / "reports"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "last-update.json").write_text(json.dumps({
        "kind": "update", "status": status, "stage": stage, "version": version,
        "from": VERSION, "reason": "x", "at": "2026-11-20T10:00:00Z"}), encoding="ascii")


def test_a_download_failure_or_deferral_retries_after_1_h_then_4_h_then_daily(
        tmp_path, monkeypatch):
    # REL-DOWNLOAD-RESUME (research 0066 F1)
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    spawn = core.update_spawn
    _run(core)
    assert len(spawn.calls) == 1
    start = clock[0]
    _report(home, "failed", "download")
    spawn.finish()
    _run(core, start + 3599)       # the end is seen; the hold is now 1 h
    assert len(spawn.calls) == 1
    _run(core, start + 3600)
    assert len(spawn.calls) == 2
    start = start + 3600
    _report(home, "deferred", "gate")   # the game woke during the run
    spawn.finish()
    _run(core, start + 4 * 3600 - 1)
    assert len(spawn.calls) == 2
    _run(core, start + 4 * 3600)
    assert len(spawn.calls) == 3
    start = start + 4 * 3600
    _report(home, "failed", "download")  # the soon retries are used up
    spawn.finish()
    _run(core, start + DAY - 1)
    assert len(spawn.calls) == 3
    _run(core, start + DAY)
    assert len(spawn.calls) == 4


def test_any_other_failure_keeps_the_daily_hold(tmp_path, monkeypatch):
    for stage, status, version in (("verify", "failed", "9.0.0"),
                                   ("space", "failed", "9.0.0"),
                                   ("download", "failed", "8.0.0")):
        sub = tmp_path / stage / version
        sub.mkdir(parents=True)
        core, _, clock, home = _trigger_core(sub, monkeypatch)
        spawn = core.update_spawn
        _run(core)
        start = clock[0]
        _report(home, status, stage, version)
        spawn.finish()
        _run(core, start + 4 * 3600)
        assert len(spawn.calls) == 1, stage
        _run(core, start + DAY)
        assert len(spawn.calls) == 2, stage


def test_game_not_idle_never_starts(tmp_path, monkeypatch):
    core, _, clock, _ = _trigger_core(tmp_path, monkeypatch, idle=False)
    for _ in range(3):
        _run(core)
        clock[0] += DAY
    assert core.update_spawn.calls == []
    core.state.set_tailer(consented=False, idle=True)  # no consent: not idle
    _run(core)
    assert core.update_spawn.calls == []


def test_click_only_waits_for_update_now(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch,
                                         cfg=dict(ON, update_click_only=True))
    assert core.update_click_only() is True
    for _ in range(3):
        _run(core)
        clock[0] += DAY
    assert core.update_spawn.calls == []
    assert core.state.snapshot()["update"]["click_only"] is True
    core.state.set_tailer(idle=False)  # a click needs no idle game
    assert core.update_now() == updates.STARTED
    assert len(core.update_spawn.calls) == 1
    assert core.update_spawn.calls[0][0][2:5] == ["server.al.install", "update", "--yes"]
    assert updates.AUTO_ARG not in core.update_spawn.calls[0][0]  # a click
    assert core.update_now() == updates.RUNNING  # never doubled
    assert len(core.update_spawn.calls) == 1


def test_web_data_off_or_unacknowledged_never_starts(tmp_path, monkeypatch):
    for cfg in ({"web_data": False, "web_data_ack": updates.WORDING_VERSION},
                {"web_data": True}):
        sub = tmp_path / str(len(cfg))
        sub.mkdir()
        core, _, clock, _ = _trigger_core(sub, monkeypatch, cfg=cfg)
        for _ in range(3):
            _run(core)
            clock[0] += DAY
        assert core.update_now() == updates.OFF
        assert core.update_spawn.calls == []


def test_checkout_never_starts(tmp_path, monkeypatch):
    core, _, clock, _ = _trigger_core(tmp_path, monkeypatch, installed=False)
    assert updates.update_command() is None
    for _ in range(3):
        _run(core)
        clock[0] += DAY
    assert core.update_now() == updates.CHECKOUT
    assert core.update_spawn.calls == []
    assert core.state.snapshot()["update"]["staged"] is None


def test_client_start_rules_without_a_core(tmp_path):
    spawn = Spawner()
    fake = Fake((200, {}, release("v9.0.0")))
    c = client(fake)
    c.command = lambda: ["py", "boot.py", "server.al.install", "update", "--yes"]
    assert c.maybe_start(T0, True, spawn) is False  # nothing cached yet
    c.tick(T0)
    for idle in (False, None, 1, "yes"):  # only an exact True is idle
        assert c.maybe_start(T0, idle, spawn) is False
    c.click_only = lambda: True
    assert c.maybe_start(T0, True, spawn) is False
    c.click_only = False
    assert c.maybe_start(T0, True, spawn, staged=lambda: "9.0.0") is False
    assert spawn.calls == []
    assert c.maybe_start(T0, True, spawn, staged=lambda: "8.0.0") is True
    assert len(spawn.calls) == 1
    # a pre-release is never started; a failed start never raises
    pre = client(Fake((200, {}, release("v9.1.0", prerelease=True))))
    pre.command = c.command
    pre.tick(T0)
    assert pre.update_now(spawn) == updates.CURRENT
    bad = client(Fake((200, {}, release("v9.0.0"))))
    bad.command = c.command
    bad.tick(T0)
    assert bad.update_now(Spawner(fail=True)) == updates.FAILED
    assert len(spawn.calls) == 1


def _post(port, path, body=b"{}", headers=None, ctype="application/json"):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    h = {"Host": f"127.0.0.1:{port}", "X-AL-Token": TOKEN, "Content-Type": ctype,
         "Content-Length": str(len(body))}
    h.update(headers or {})
    h = {k: v for k, v in h.items() if v is not None}
    conn.request("POST", path, body=body, headers=h)
    r = conn.getresponse()
    out = (r.status, r.read())
    conn.close()
    return out


def test_post_update_now_needs_the_token_the_host_checks_and_no_fields(tmp_path, monkeypatch):
    core, _, _, _ = _trigger_core(tmp_path, monkeypatch, cfg=dict(ON, update_click_only=True))
    server = serve(core, TOKEN, port=0, web_root=ROOT / "web",
                   tokens_css=ROOT / "ops" / "fleet_kit" / "tokens.css")
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05},
                     daemon=True).start()
    port, path = server.port, "/api/update-now"
    try:
        assert _post(port, path, headers={"X-AL-Token": None})[0] == 401
        assert _post(port, path, headers={"X-AL-Token": "x" * 48})[0] == 401
        assert _post(port, path + f"?token={TOKEN}", headers={"X-AL-Token": None})[0] == 401
        assert _post(port, path, headers={"Host": "evil.example"})[0] in (400, 403)
        assert _post(port, path, headers={"Origin": "http://evil.example"})[0] == 403
        assert _post(port, path, headers={"Sec-Fetch-Site": "cross-site"})[0] == 403
        assert _post(port, path, body=b'{"version": "9.0.0"}')[0] == 400
        assert _post(port, path, body=b"[]")[0] == 400
        assert _post(port, path, body=b"x", ctype="text/plain")[0] == 415
        assert core.update_spawn.calls == []  # nothing refused started anything
        status, raw = _post(port, path)
        assert status == 200
        assert json.loads(raw.decode("ascii")) == {"started": True, "state": "started"}
        assert len(core.update_spawn.calls) == 1
        status, raw = _post(port, path, body=b"")  # no body at all: the same click
        assert status == 200 and json.loads(raw.decode("ascii"))["state"] == "running"
        assert len(core.update_spawn.calls) == 1
    finally:
        server.shutdown()
        server.server_close()


def test_update_click_only_is_on_the_settings_allow_list(tmp_path, monkeypatch):
    assert settingsio.ALLOWED["update_click_only"] is settingsio._bool
    assert settingsio.LABELS["update_click_only"]
    assert "update_click_only" not in settingsio.NEVER
    doc = settingsio.export_doc({"update_click_only": True}, "v")
    assert doc["settings"] == {"update_click_only": True}
    update, report = settingsio.parse_import(doc, {})
    assert update == {"update_click_only": True} and report["applied"] == ["update_click_only"]
    bad = dict(doc, settings={"update_click_only": "yes"})
    with pytest.raises(settingsio.SettingsError):
        settingsio.parse_import(bad, {})
    core, cfg, _ = _core(tmp_path, monkeypatch, GitHubOnly())
    assert core.update_click_only() is False
    core.import_settings(doc)
    assert json.loads(cfg.read_text(encoding="ascii"))["update_click_only"] is True
    assert core.update_click_only() is True


# REL-UPDATE-APPLY-NOW: an 'Update now' run that staged asks the client to apply

def _apply_request(core):
    return core.runtime / updates.APPLY_REQUEST


def _stage(home, version="9.0.0"):
    doc = json.dumps({"version": version})
    (home / "staged" / (version + ".json")).write_text(doc, encoding="ascii")


def test_update_now_run_that_stages_writes_the_apply_request(tmp_path, monkeypatch):
    core, _, _, home = _trigger_core(tmp_path, monkeypatch, cfg=dict(ON, update_click_only=True))
    assert core.update_now() == updates.STARTED
    _run(core)  # still running: nothing asked yet
    assert not _apply_request(core).exists()
    _stage(home)
    core.update_spawn.finish()
    _run(core)  # the run ended with 9.0.0 staged
    doc = json.loads(_apply_request(core).read_text(encoding="ascii"))
    assert doc == {"version": "9.0.0"}
    _apply_request(core).unlink()  # the client takes it once
    _run(core)
    assert not _apply_request(core).exists()  # one ask per click


def test_update_now_run_that_stages_nothing_asks_nothing(tmp_path, monkeypatch):
    core, _, _, _ = _trigger_core(tmp_path, monkeypatch, cfg=dict(ON, update_click_only=True))
    assert core.update_now() == updates.STARTED
    core.update_spawn.finish()
    _run(core)
    assert not _apply_request(core).exists()


def test_update_now_with_the_release_staged_already_asks_at_once(tmp_path, monkeypatch):
    core, _, _, home = _trigger_core(tmp_path, monkeypatch, cfg=dict(ON, update_click_only=True))
    _stage(home)
    assert core.update_now() == updates.STAGED
    assert core.update_spawn.calls == []
    doc = json.loads(_apply_request(core).read_text(encoding="ascii"))
    assert doc == {"version": "9.0.0"}


def test_an_automatic_run_never_asks_for_an_apply(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    _run(core)  # the idle start (no click)
    assert len(core.update_spawn.calls) == 1
    _stage(home)
    core.update_spawn.finish()
    _run(core, clock[0] + 60)
    assert not _apply_request(core).exists()  # it applies at the next client start


def test_refused_update_now_asks_nothing(tmp_path, monkeypatch):
    core, _, _, _ = _trigger_core(tmp_path, monkeypatch, installed=False)
    assert core.update_now() == updates.CHECKOUT
    assert not _apply_request(core).exists()


# REL-CLOCK-SKEW (research 0066 F8): the server's clock offset ------------

def _http_date(epoch):
    from email.utils import formatdate
    return formatdate(epoch, usegmt=True)


def test_the_answers_date_is_kept_as_the_servers_clock_offset(tmp_path):
    server_now = T0
    for skew in (DAY, -30 * DAY, 0.0):
        local_now = server_now + skew
        fake = Fake((200, {"ETag": '"e"', "Date": _http_date(server_now)}, release()))
        cache = tmp_path / str(int(skew))
        c = client(fake, cache=cache)
        assert c.tick(local_now) is True
        assert c.state["clock_offset"] == -skew
        doc = json.loads((cache / updates.STATE_NAME).read_text())
        assert doc["clock_offset"] == -skew
        assert client(Fake(), cache=cache).state["clock_offset"] == -skew


def test_a_304_also_refreshes_the_offset():
    fake = Fake((200, {"ETag": '"e"', "Date": _http_date(T0)}, release()),
                (304, {"Date": _http_date(T0 + DAY)}, b""))
    c = client(fake)
    c.tick(T0)
    assert c.state["clock_offset"] == 0.0
    c.tick(T0 + 2 * DAY)
    assert c.state["clock_offset"] == -DAY


@pytest.mark.parametrize("headers", [
    {}, {"Date": ""}, {"Date": "not a date"}, {"Date": "Mon, 32 Foo 2026 99:99:99 GMT"},
    {"Date": _http_date(T0 + 500 * DAY)}, {"Date": _http_date(T0 - 500 * DAY)},
    {"Date": "x" * 200}])
def test_a_missing_or_absurd_date_keeps_no_offset(headers, tmp_path):
    fake = Fake((200, {"Date": _http_date(T0 + 3600)}, release()),
                (200, dict(headers), release()))
    c = client(fake, cache=tmp_path)
    c.tick(T0)
    assert c.state["clock_offset"] == 3600.0
    c.tick(T0 + DAY)
    assert c.state["clock_offset"] is None
    assert client(Fake(), cache=tmp_path).state["clock_offset"] is None


def test_a_stored_absurd_offset_is_not_believed(tmp_path):
    f = tmp_path / updates.STATE_NAME
    for bad in (1e12, -1e12, "3600", True, None, float(updates.OFFSET_MAX_S) + 1):
        f.write_text(json.dumps({"repo": REPO, "clock_offset": bad}), encoding="ascii")
        assert client(Fake(), cache=tmp_path).state["clock_offset"] is None
    assert updates.clean_offset(-3600) == -3600.0
    assert updates.clean_offset(float("nan")) is None


# REL-UPDATE-IDLE-APPLY (decision 0102 item 5): a due staged version applies
# while the game is idle ------------------------------------------------------

def _iso(epoch):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _stage_due(home, now, version="9.0.0", apply_after=-60.0, staged_at=-2 * 3600.0):
    """A staged document as the installer writes it; times relative to now."""
    doc = {"version": version, "apply_after": _iso(now + apply_after),
           "staged_at": _iso(now + staged_at)}
    (home / "staged" / (version + ".json")).write_text(json.dumps(doc), encoding="ascii")


def _asked(core):
    path = _apply_request(core)
    return json.loads(path.read_text(encoding="ascii")) if path.exists() else None


def test_due_staged_version_applies_while_idle_once_per_version(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    _stage_due(home, clock[0])
    _run(core)
    assert core.update_spawn.calls == []  # staged already: no installer run
    assert _asked(core) == {"version": "9.0.0"}
    _apply_request(core).unlink()  # the client takes it
    for step in range(3):
        _run(core, clock[0] + (step + 1) * 120)
    assert _asked(core) is None  # once per version


def test_busy_game_never_asks(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch, idle=False)
    assert core.game_idle() is False
    _stage_due(home, clock[0])
    _run(core)
    assert _asked(core) is None  # the next client start stays the fallback
    core.state.set_tailer(consented=True, idle=True)
    _run(core, clock[0] + 1)
    assert _asked(core) == {"version": "9.0.0"}


def test_a_held_press_or_calc_waits(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    _stage_due(home, clock[0])
    core._presses = 1  # a press in flight
    _run(core)
    assert _asked(core) is None
    core._presses = 0
    core._press_end = core_mod.time.monotonic()  # ended under PRESS_HOLD_S ago
    _run(core, clock[0] + 1)
    assert _asked(core) is None
    core._press_end = core_mod.time.monotonic() - core_mod.calcwire.PRESS_HOLD_S - 1
    monkeypatch.setattr(core.tc_provider, "held", lambda: True)  # the calc holds one
    _run(core, clock[0] + 2)
    assert _asked(core) is None
    monkeypatch.setattr(core.tc_provider, "held", lambda: False)
    _run(core, clock[0] + 3)
    assert _asked(core) == {"version": "9.0.0"}


def test_a_real_press_holds_the_apply(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    _stage_due(home, clock[0])
    core.eval_press("")  # an empty-clipboard press still counts as a press
    assert core.press_held() is True
    _run(core)
    assert _asked(core) is None


def test_click_only_never_asks(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch,
                                         cfg=dict(ON, update_click_only=True))
    _stage_due(home, clock[0])
    for step in range(3):
        _run(core, clock[0] + step * 120)
    assert _asked(core) is None
    assert core.tick_idle_apply(clock[0] + 600) is False


def test_not_due_never_asks_until_due(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    now = clock[0]
    _stage_due(home, now, apply_after=3600.0)  # the 2 h hold not passed yet
    _run(core)
    assert _asked(core) is None
    _run(core, now + 30)  # inside IDLE_APPLY_EVERY_S: the files are not read again
    assert _asked(core) is None
    _run(core, now + 3601)  # due: the day's read is older, so one confirming read
    assert _asked(core) is None
    _run(core, now + 3602)  # it still names 9.0.0
    assert _asked(core) == {"version": "9.0.0"}


def test_the_staged_floor_holds_a_fresh_stage(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    now = clock[0]
    _stage_due(home, now, apply_after=-3600.0, staged_at=-600.0)  # staged 10 min ago
    _run(core)
    assert _asked(core) is None
    _run(core, now + 3001)  # 1 h after staged_at: one confirming read
    _run(core, now + 3002)
    assert _asked(core) == {"version": "9.0.0"}


def test_a_withdrawn_release_is_never_asked(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    _stage_due(home, clock[0], version="9.1.0")  # the cached latest says 9.0.0: pulled
    _run(core)
    assert _asked(core) is None


# REL-WITHDRAW-RECHECK (research 0070 F1): one confirming read when due -------

def _reads(core):
    return [c for c in core.updates.fetch.calls if c[1].endswith("/releases/latest")]


def test_pulled_after_staging_is_never_asked_and_read_once(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    now = clock[0]
    _stage_due(home, now, apply_after=3600.0)  # staged after the day's read
    assert len(_reads(core)) == 1
    core.updates.fetch.answers.append((200, {"ETag": '"p"'}, release("v8.9.0")))
    _run(core, now + 3601)  # due: one confirming read, the release was pulled
    assert len(_reads(core)) == 2
    assert _reads(core)[1][2]["User-Agent"] == _reads(core)[0][2]["User-Agent"]
    assert core.updates.confirmation("9.0.0", now + 3600, now + 3601) == updates.PULLED
    for step in range(4):
        _run(core, now + 3700 + step * 120)
    assert _asked(core) is None
    assert len(_reads(core)) == 2  # at most one confirming read per staged version
    # the state file keeps the answer and the used read across a restart, so
    # the installer's withdraw check sees it (tests/test_update_switch.py)
    doc = json.loads(core.updates.state_file().read_text(encoding="ascii"))
    assert doc["latest"]["tag"] == "v8.9.0" and doc["confirm"] == "9.0.0"
    again = updates.UpdateClient(lambda: True, lambda: updates.WORDING_VERSION, repo=REPO,
                                 fetch=Fake(), cache_dir=core.updates.cache_dir)
    assert again.confirmation("9.0.0", now + 3600, now + 4000) == updates.PULLED


def _capture_confirms(core, monkeypatch):
    """TEST-UPDATES-CONFIRM-FLAKE: record every confirming-read thread
    _start_confirm starts and join it there (bounded), so the test never
    depends on tick_update catching the thread still alive. That one-shot
    look raced: a fast fake read could end before tick_update's is_alive
    check, which then returned None. The join makes that early end happen
    every time, so the race path is the one tested."""
    started = []
    original = core._start_confirm

    def start(version, due, when):
        thread = original(version, due, when)
        if thread is not None:
            started.append(thread)
            thread.join(10)
            assert not thread.is_alive()
        return thread

    monkeypatch.setattr(core, "_start_confirm", start)
    return started


def test_still_latest_at_the_confirming_read_is_asked(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    now = clock[0]
    _stage_due(home, now, apply_after=3600.0)
    core.updates.fetch.answers.append((304, {}, b""))  # unchanged: still 9.0.0
    confirms = _capture_confirms(core, monkeypatch)
    _run(core, now + 3601)
    assert [t.name for t in confirms] == ["al-update-confirm"]
    assert len(_reads(core)) == 2
    assert _reads(core)[1][2].get("If-None-Match") == '"e"'
    assert core.updates.state["next_at"] == T0 + updates.CHECK_S  # the 6 h slot is untouched
    _run(core, now + 3602)
    assert _asked(core) == {"version": "9.0.0"}
    assert len(_reads(core)) == 2


def test_web_data_off_reads_nothing_and_the_idle_game_applies_nothing(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch, cfg={"web_data": False})
    now = clock[0]
    _stage_due(home, now, apply_after=3600.0)
    for step in range(4):
        _run(core, now + 3601 + step * 120)
    assert len(_reads(core)) == 1  # only the day's read made while it was on
    assert _asked(core) is None
    # a read already made at or after the due time does not stand in either
    core.updates.state["ok_at"] = now + 3601
    _run(core, now + 4200)
    assert _asked(core) is None


def test_a_failed_confirming_read_is_not_repeated(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    now = clock[0]
    _stage_due(home, now, apply_after=3600.0)
    core.updates.fetch.answers.append((500, {}, b""))
    _run(core, now + 3601)
    for step in range(3):
        _run(core, now + 3700 + step * 120)
    assert len(_reads(core)) == 2 and _asked(core) is None
    # the next regular read that still names it confirms it
    core.updates.fetch.answers.append((200, {"ETag": '"e2"'}, release("v9.0.0")))
    _run(core, T0 + DAY)
    assert len(_reads(core)) == 3
    _run(core, T0 + DAY + updates.IDLE_APPLY_EVERY_S)  # the next idle-apply look
    assert _asked(core) == {"version": "9.0.0"}


def test_a_server_wait_holds_the_confirming_read(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    now = clock[0]
    core.updates.state["wait_until"] = now + 7200  # a Retry-After from the last read
    _stage_due(home, now, apply_after=3600.0)
    _run(core, now + 3601)
    assert len(_reads(core)) == 1 and _asked(core) is None
    _run(core, now + 7201)
    _run(core, now + 7202)
    assert len(_reads(core)) == 2 and _asked(core) == {"version": "9.0.0"}


def test_a_404_at_the_confirming_read_counts_as_pulled():
    fake = Fake((404, {}, b""))
    c = client(fake)
    c.state["latest"] = {"tag": "v9.0.0", "prerelease": False}
    assert c.confirmation("9.0.0", T0, T0 + 1) == updates.NEED_READ
    assert c.confirm("9.0.0", T0, T0 + 1) is True
    assert c.confirmation("9.0.0", T0, T0 + 2) == updates.PULLED


def test_a_retry_after_on_the_regular_read_is_kept_as_wait_until():
    fake = Fake((429, {"Retry-After": "600"}, b""))
    c = client(fake)
    c.tick(T0)
    assert c.state["wait_until"] == T0 + 600
    assert c.confirmation("9.0.0", T0 - 1, T0 + 10) == updates.NO_READ


def test_names_version_rule():
    assert updates.names_version({"tag": "v1.2.0"}, "1.2.0") is True
    assert updates.names_version({"tag": "v1.2.1"}, "1.2.0") is False
    assert updates.names_version({"tag": "v1.2.0", "prerelease": True}, "1.2.0") is False
    assert updates.names_version(None, "1.2.0") is False
    assert updates.names_version({"tag": "v"}, "") is False


def test_a_checkout_never_asks(tmp_path, monkeypatch):
    core, _, clock, _ = _trigger_core(tmp_path, monkeypatch, installed=False)
    assert core.tick_idle_apply(clock[0]) is False
    assert _asked(core) is None


def test_staged_due_rule():
    now = T0
    assert updates.staged_due(None, None, now) is False
    assert updates.staged_due(now - 1, None, now) is True
    assert updates.staged_due(now + 1, None, now) is False
    assert updates.staged_due(now - 1, now - 3599, now) is False  # the 1 h floor
    assert updates.staged_due(now - 1, now - 3600, now) is True
    far = now + updates.STAGED_FUTURE_MAX_S + 10  # staged_at written under a clock ahead
    assert updates.staged_due(now - 1, far, now) is True
    assert updates.staged_due(True, None, now) is False


def test_withdrawn_by_rule():
    assert updates.withdrawn_by({"tag": "v1.0.0"}, "1.1.0") is True
    assert updates.withdrawn_by({"tag": "v1.1.0"}, "1.1.0") is False
    assert updates.withdrawn_by({"tag": "v1.0.0", "prerelease": True}, "1.1.0") is False
    assert updates.withdrawn_by({"tag": "v1.0.0"}, "1.1.0-rc.1") is False
    assert updates.withdrawn_by(None, "1.1.0") is False
    assert updates.withdrawn_by({"tag": "junk"}, "1.1.0") is False


# --- ADJ-REL-CHECK-6H: the read cap beside the REL-46-P2 far-ahead rule ---------------

def test_a_state_with_no_read_list_is_due_by_its_times_alone():
    client = updates.UpdateClient.__new__(updates.UpdateClient)
    now = 1_800_000_000.0
    client.state = {"checked_at": now + 30 * DAY, "next_at": now + 31 * DAY}
    assert client.due(now) is True       # no "reads" key: no KeyError, F8 frees it
    client.state = {"checked_at": now - 3600, "next_at": None}
    assert client.due(now) is False      # checked_at + CHECK_S still ahead
    client.state = {"checked_at": now - CHECK - 1, "next_at": None}
    assert client.due(now) is True


def test_reads_stamped_far_ahead_do_not_hold_the_far_ahead_rule():
    client = updates.UpdateClient.__new__(updates.UpdateClient)
    now = 1_800_000_000.0
    ahead = now + 30 * DAY
    client.state = {"checked_at": ahead, "next_at": ahead + CHECK,
                    "reads": [ahead - 3 * CHECK, ahead - 2 * CHECK, ahead - CHECK, ahead]}
    assert client.due(now) is True       # the clock was put right: the day is free
    client.state["reads"] = [now - 4 * 3600, now - 3 * 3600, now - 2 * 3600, now - 3600]
    assert client.due(now) is False      # four reads in the last day: the cap holds


def test_a_full_read_day_holds_the_confirming_read_too():
    client = updates.UpdateClient.__new__(updates.UpdateClient)
    now = 1_800_000_000.0
    client.repo, client.enabled, client.acked = "o/r", (lambda: True), (lambda: updates.WORDING_VERSION)
    client.state = {"ok_at": None, "confirm": None, "wait_until": None, "latest": None,
                    "reads": [now - 4 * 3600, now - 3 * 3600, now - 2 * 3600, now - 3600]}
    assert client.confirmation("9.0.0", now - 60, now) == updates.NO_READ
    client.state["reads"] = client.state["reads"][1:]
    assert client.confirmation("9.0.0", now - 60, now) == updates.NEED_READ


# REL-APPLY-LOOP-BOUND: the idle apply asks the client at most 3 times per
# staged version per local day, counted across core restarts --------------

def _asked_record(core):
    path = core.runtime / updates.APPLY_ASKED
    return json.loads(path.read_text(encoding="ascii")) if path.exists() else None


def _restarted(tmp_path, monkeypatch, at):
    """A new core on the same runtime dir and home (the restart applyNow
    makes), idle, its clock at `at`; the cached answer survives in the
    release check's state file."""
    core, _path, clock = _core(tmp_path, monkeypatch, GitHubOnly(), cfg=dict(ON))
    core.update_spawn = Spawner()
    clock[0] = at
    core.state.set_tailer(consented=True, idle=True)
    return core


def _take(core):
    """The client takes the request (launcher.takeApplyRequest)."""
    req = _apply_request(core)
    taken = json.loads(req.read_text(encoding="ascii")) if req.exists() else None
    if taken is not None:
        req.unlink()
    return taken


def test_each_idle_ask_is_recorded_in_a_private_file(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    _stage_due(home, clock[0])
    _run(core)
    assert _asked(core) == {"version": "9.0.0"}
    rec = _asked_record(core)
    assert rec == {"version": "9.0.0", "count": 1, "first_at": clock[0], "last_at": clock[0]}
    raw = (core.runtime / updates.APPLY_ASKED).read_bytes()
    assert raw.isascii() and b"\r" not in raw and b"home" not in raw


def _utc_days(monkeypatch):
    """The local day as the UTC day, so the test holds in any time zone
    (T0 is 08:00 UTC)."""
    monkeypatch.setattr(updates, "_local_day", lambda epoch: int(epoch // DAY))


def test_three_asks_a_day_across_restarts_with_a_10_min_wait(tmp_path, monkeypatch):
    _utc_days(monkeypatch)
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    t0 = clock[0]
    _stage_due(home, t0)
    _run(core)
    assert _take(core) == {"version": "9.0.0"}  # ask 1; applyNow restarts the core
    core = _restarted(tmp_path, monkeypatch, t0 + 300)
    _run(core)
    assert _take(core) is None  # under 10 min after the last ask
    assert core.tick_idle_apply(t0 + updates.APPLY_ASK_GAP_S - 1) is False
    core._idle_apply_next = None
    _run(core, t0 + updates.APPLY_ASK_GAP_S + 1)
    assert _take(core) == {"version": "9.0.0"}  # ask 2
    assert _asked_record(core)["count"] == 2
    core = _restarted(tmp_path, monkeypatch, t0 + 1300)
    _run(core)
    assert _take(core) == {"version": "9.0.0"}  # ask 3
    for at in (t0 + 2000, t0 + 4000, t0 + 9000):
        core = _restarted(tmp_path, monkeypatch, at)
        _run(core)
        assert _take(core) is None  # capped for the day
    rec = _asked_record(core)
    assert rec["count"] == updates.APPLY_ASK_MAX == 3 and rec["first_at"] == t0
    # the next local day starts a new count
    later = t0 + 1.5 * DAY
    core = _restarted(tmp_path, monkeypatch, later)
    core.updates.state["ok_at"] = later  # an answer of that day still names it
    core.updates.state["next_at"] = later + DAY  # no regular read in this test
    _run(core)
    assert _take(core) == {"version": "9.0.0"}
    assert _asked_record(core) == {"version": "9.0.0", "count": 1, "first_at": later,
                                   "last_at": later}


def test_a_request_not_yet_taken_is_neither_asked_nor_counted_again(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    t0 = clock[0]
    _stage_due(home, t0)
    _run(core)
    core = _restarted(tmp_path, monkeypatch, t0 + 700)  # no client took it
    _run(core)
    assert _asked(core) == {"version": "9.0.0"}
    assert _asked_record(core)["count"] == 1


def _end(core, word, at):
    """launcher.applyNow's end word on the ask record."""
    path = core.runtime / updates.APPLY_ASKED
    rec = json.loads(path.read_text(encoding="ascii"))
    rec.update(result=word, result_at=at)
    path.write_text(json.dumps(rec), encoding="ascii")


def test_a_busy_end_lets_the_same_core_ask_again_still_capped(tmp_path, monkeypatch):
    # AUDIT-61-IDLE-REASK (audit 2026-12-03 P3-6): an apply that ended busy
    # left the core running; it asks again after the 10 min gap, at most 3 a day
    _utc_days(monkeypatch)
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    t0 = clock[0]
    _stage_due(home, t0)
    _run(core)
    for n in range(1, 4):
        assert _take(core) == {"version": "9.0.0"}, n  # ask n
        assert _asked_record(core)["count"] == n
        last = _asked_record(core)["last_at"]
        _end(core, "busy", last + 30)  # the core did not stop: it lives on
        _run(core, last + 60)
        assert _take(core) is None  # under the 10 min gap
        _run(core, last + updates.APPLY_ASK_GAP_S + 5)
    assert _take(core) is None  # the 4th ask is capped for the day
    assert _asked_record(core)["count"] == updates.APPLY_ASK_MAX
    for step in range(4):
        _run(core, t0 + 4000 + step * 900)
    assert _take(core) is None
    assert _asked_record(core)["count"] == updates.APPLY_ASK_MAX


def test_an_old_or_other_end_word_does_not_ask_again(tmp_path, monkeypatch):
    _utc_days(monkeypatch)
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    t0 = clock[0]
    _stage_due(home, t0)
    _run(core)
    assert _take(core) == {"version": "9.0.0"}
    _end(core, "busy", t0 - 5)  # older than the ask: not this ask's end
    _run(core, t0 + updates.APPLY_ASK_GAP_S + 5)
    assert _take(core) is None
    _end(core, "rolled-back", t0 + 30)  # not busy
    _run(core, t0 + 2 * updates.APPLY_ASK_GAP_S + 5)
    assert _take(core) is None
    assert _asked_record(core)["count"] == 1


def test_the_record_is_dropped_when_the_version_is_no_longer_staged(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    _stage_due(home, clock[0])
    _run(core)
    assert _asked_record(core) is not None
    (home / "staged" / "9.0.0.json").unlink()  # switched, skipped or cleaned
    _run(core, clock[0] + updates.IDLE_APPLY_EVERY_S + 1)
    assert _asked_record(core) is None


def test_a_bad_record_reads_as_none(tmp_path):
    runtime = tmp_path / "rt"
    runtime.mkdir()
    path = runtime / updates.APPLY_ASKED
    for body in ("[]", "{", json.dumps({"version": "9.0.0", "count": "3"}),
                 json.dumps({"version": "9.0.0", "count": 3, "first_at": "x", "last_at": 1}),
                 json.dumps({"version": "../x", "count": 1, "first_at": 1, "last_at": 1}),
                 json.dumps({"version": "9.0.0", "count": 1, "first_at": 1.0, "last_at": 1.0,
                             "pad": "x" * 9000})):
        path.write_text(body, encoding="ascii")
        assert updates.read_apply_asked(runtime) is None, body
    good = {"version": "9.0.0", "count": 2, "first_at": T0, "last_at": T0 + 1,
            "result": "restarted", "result_at": T0 + 5}
    path.write_text(json.dumps(good), encoding="ascii")
    assert updates.read_apply_asked(runtime) == good
    path.write_text(json.dumps(dict(good, result="rm -rf")), encoding="ascii")
    assert updates.read_apply_asked(runtime) == dict(good, result=None)


def test_ask_gate_words(monkeypatch):
    _utc_days(monkeypatch)
    rec = {"version": "9.0.0", "count": 1, "first_at": T0, "last_at": T0}
    assert updates.ask_gate(None, "9.0.0", T0) == updates.ASK
    assert updates.ask_gate(rec, "9.1.0", T0 + 1) == updates.ASK  # another version
    assert updates.ask_gate(rec, "9.0.0", T0 + 599) == updates.ASK_WAIT
    assert updates.ask_gate(rec, "9.0.0", T0 + 600) == updates.ASK
    assert updates.ask_gate(rec, "9.0.0", T0 - 60) == updates.ASK_WAIT  # clock went back
    full = dict(rec, count=3)
    assert updates.ask_gate(full, "9.0.0", T0 + 3600) == updates.ASK_CAPPED
    assert updates.apply_capped(full, "9.0.0", T0 + 3600) is True
    assert updates.apply_capped(full, "9.1.0", T0 + 3600) is False
    assert updates.apply_capped(rec, "9.0.0", T0 + 3600) is False
    assert updates.ask_gate(full, "9.0.0", T0 + 1.5 * DAY) == updates.ASK  # a new local day
    assert updates.apply_capped(full, "9.0.0", T0 + 1.5 * DAY) is False
    nxt = updates.next_apply_asked(full, "9.0.0", T0 + 1.5 * DAY)
    assert nxt == {"version": "9.0.0", "count": 1, "first_at": T0 + 1.5 * DAY,
                   "last_at": T0 + 1.5 * DAY}
    assert updates.next_apply_asked(dict(rec, result="busy"), "9.0.0", T0 + 700) == {
        "version": "9.0.0", "count": 2, "first_at": T0, "last_at": T0 + 700}


def test_the_update_now_click_is_not_capped(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    _stage(home)
    rec = {"version": "9.0.0", "count": 3, "first_at": clock[0], "last_at": clock[0]}
    (core.runtime / updates.APPLY_ASKED).write_text(json.dumps(rec), encoding="ascii")
    assert core.update_now() == updates.STAGED
    assert _asked(core) == {"version": "9.0.0"}
    assert _asked_record(core) == rec  # the click is not counted


def test_a_launcher_end_word_keeps_the_count(tmp_path, monkeypatch):
    core, _, clock, home = _trigger_core(tmp_path, monkeypatch)
    t0 = clock[0]
    _stage_due(home, t0)
    _run(core)
    _take(core)
    # launcher.applyNow wrote the word it ended with into the same record
    path = core.runtime / updates.APPLY_ASKED
    doc = json.loads(path.read_text(encoding="ascii"))
    doc.update(result="restarted", result_at=t0 + 30)
    path.write_text(json.dumps(doc), encoding="ascii")
    core = _restarted(tmp_path, monkeypatch, t0 + 700)
    _run(core)
    assert _take(core) == {"version": "9.0.0"}
    assert _asked_record(core) == {"version": "9.0.0", "count": 2, "first_at": t0,
                                   "last_at": t0 + 700}


def test_wait_s_unicode_digit_reset_reads_as_no_wait():
    """UPDATES-WAIT-UNICODE-DIGIT: U+00B2 passes str.isdigit() but not
    int(); an odd reset header is no wait, never a ValueError."""
    headers = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": chr(178)}
    assert updates._wait_s(headers, 1_790_000_000.0) == 0


def test_procs_as_int_unicode_digit_is_zero():
    from server.al import procs
    assert procs._as_int(chr(178)) == 0
    assert procs._as_int(" 42 ") == 42
