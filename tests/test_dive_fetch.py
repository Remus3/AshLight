"""AUTO-04 DIVE-FLOOR (decision 0050, ruling Q-07): a research dive has no
free web tools; every fetch goes through tools/webfetch.py behind one host
allow-list, with the AshLight User-Agent and a host log. Pure: no socket
(the transport is a fake callable), logs under tmp_path."""

import io
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import loop_base  # noqa: E402
import loop_prompts  # noqa: E402
import webfetch as divefetch  # noqa: E402

from server.al import NAME, webfetch  # noqa: E402

REFERENCE = "https://www.pathofexile.com/developer/docs/reference"
DATA = "https://www.pathofexile.com/developer/docs/data"
REPO = "https://api.github.com/repos/someone/some-tool/releases"
FORUM_HOST = re.compile(r"pathofexile2?\.com/forum|forum\.pathofexile|/forum/view", re.I)


class FakeFetch:
    def __init__(self, replies=None):
        self.calls = []
        self.replies = list(replies or [])

    def __call__(self, method, url, headers, body=None):
        self.calls.append((method, url, dict(headers)))
        if self.replies:
            return self.replies.pop(0)
        return 200, {"Content-Type": "text/html"}, b"<html><main><p>ok</p></main></html>"


def _get(url, tmp_path, fetch, on=True, contact=None):
    return divefetch.get(url, enabled=lambda: on, contact=contact, fetch=fetch,
                         logs=tmp_path / "logs", now=lambda: 1795000000.0)


def _log(tmp_path):
    p = tmp_path / "logs" / divefetch.LOG_NAME
    return p.read_text(encoding="ascii").splitlines() if p.exists() else []


def test_allow_list_refuses_forum_trade_changelog_poe2db_and_wiki():
    assert divefetch.A01_OTHER_DOCS_PAGES is False  # operator decision A-01, default no
    refused = (
        "https://www.pathofexile.com/forum/view-forum/patch-notes",
        "https://www.pathofexile.com/forum/view-thread/1234567",
        "https://pathofexile.com/forum/view-forum/2212",
        "https://www.pathofexile.com/trade2/search/poe2/Standard",
        "https://www.pathofexile.com/api/trade2/fetch/abc",
        "https://www.pathofexile.com/developer/docs/changelog",
        "https://www.pathofexile.com/developer/docs",
        "https://www.pathofexile.com/developer/docs/authorization",
        "https://www.pathofexile.com/developer/docs/game",
        "https://www.pathofexile.com/",
        "https://www.pathofexile.com/developer/docs/reference?x=1",
        "https://www.pathofexile.com/developer/docs/reference/../changelog",
        "https://www.pathofexile.com/developer/docs/%72eference",
        "https://api.pathofexile.com/league",
        "https://pathofexile2.com/",
        "https://web.poecdn.com/public/news/x.png",
        "https://poe2db.tw/us/",
        "https://www.poe2wiki.net/wiki/Path_of_Exile_2",
        "https://www.poewiki.net/wiki/Item",
        "https://pathofexile.fandom.com/wiki/X",
        "https://github.com/someone/some-tool",
        "https://api.github.com/search/code?q=x",
        "https://api.github.com/repos/grindinggear/x/releases",
        "https://poe.ninja/poe2/economy",
        "http://www.pathofexile.com/developer/docs/reference",
        "https://www.pathofexile.com:8443/developer/docs/reference",
        "https://user" + chr(64) + "www.pathofexile.com/developer/docs/reference",
        "https://127.0.0.1/developer/docs/reference",
    )
    for url in refused:
        ok, reason = divefetch.allowed(url)
        assert not ok, url
        assert reason, url
    assert "forum" in divefetch.allowed(refused[0])[1]
    assert "A-01" in divefetch.allowed(refused[5])[1]
    assert "trade" in divefetch.allowed(refused[3])[1]


def test_allow_list_passes_reference_and_data_pages():
    for url in (REFERENCE, DATA, REFERENCE + "/", DATA + "#exports", REPO,
                "https://api.github.com/repos/someone/some-tool/commits?per_page=5"):
        assert divefetch.allowed(url) == (True, "ok"), url
    out = io.StringIO()
    assert divefetch.main(["check", REFERENCE], out=out) == divefetch.EXIT_OK
    assert out.getvalue().startswith("allowed")
    out = io.StringIO()
    assert divefetch.main(["check", "https://www.pathofexile.com/forum/x"],
                          out=out) == divefetch.EXIT_REFUSED


def test_github_wiki_and_raw_docs_pass_and_everything_else_on_them_is_refused():
    # decision 0050 addendum 2026-11-27: repository wikis and raw .md / .txt only
    raw = "https://raw.githubusercontent.com"
    for url in ("https://github.com/o/r/wiki", "https://github.com/o/r/wiki/Page",
                raw + "/o/r/main/docs/x.md", raw + "/o/r/v1.2/notes.txt"):
        assert divefetch.allowed(url) == (True, "ok"), url
    refused = {
        "https://github.com/o/r": "only repository wiki pages",
        "https://github.com/o/r/issues": "only repository wiki pages",
        "https://github.com/o/r/wiki/Page/history": "only repository wiki pages",
        "https://github.com/o/r/wiki?x=1": "query",
        "https://github.com/o/r/wiki/%2e%2e": "encoded or dot",
        "https://github.com/o/r/wiki/../issues": "",
        "https://github.com/grindinggear/r/wiki": "GGG",
        raw + "/GrindingGear/r/main/README.md": "GGG",
        raw + "/o/r/main/logo.png": ".md or .txt",
        raw + "/o/r/main/app.js": ".md or .txt",
        raw + "/o/r/x.md": ".md or .txt",
        raw + "/o/r/main/x.md?token=1": "query",
        "https://www.poe2wiki.net/wiki/Path_of_Exile_2": "wiki hosts",
        "https://gist.github.com/o/abc": "host not allowed",
    }
    for url, word in refused.items():
        ok, reason = divefetch.allowed(url)
        assert not ok, url
        assert word in reason, (url, reason)
    out = io.StringIO()
    assert divefetch.main(["hosts"], out=out) == divefetch.EXIT_OK
    # whole words of the listing, not a substring test (CodeQL
    # py/incomplete-url-substring-sanitization, alert 12)
    words = out.getvalue().split()
    assert "https://github.com/<owner>/<repo>/wiki[/<page>]" in words
    assert "https://raw.githubusercontent.com/<owner>/<repo>/<ref>/<path>" in words


def test_every_fetch_is_logged_with_the_ashlight_user_agent(tmp_path):
    fake = FakeFetch()
    for url in (REFERENCE, DATA, REPO):
        status, _h, _b = _get(url, tmp_path, fake, contact="issues page")
        assert status == 200
    assert [c[1] for c in fake.calls] == [REFERENCE, DATA, REPO]
    for _m, _u, headers in fake.calls:
        ua = headers["User-Agent"]
        assert ua.startswith(NAME + "/") and "research dive" in ua and "(contact: " in ua
        assert "Cookie" not in headers
    lines = _log(tmp_path)
    assert len(lines) == 3
    for line, host in zip(lines, ("www.pathofexile.com", "www.pathofexile.com",
                                  "api.github.com")):
        assert f"host={host} " in line and "status=200" in line
        assert "ua=" + NAME + "/" in line


def test_refused_url_sends_nothing_and_is_logged(tmp_path):
    fake = FakeFetch()
    with pytest.raises(webfetch.UrlNotAllowed):
        _get("https://www.pathofexile.com/forum/view-thread/1", tmp_path, fake)
    assert fake.calls == []
    (line,) = _log(tmp_path)
    assert "refused=" in line and "sent=no" in line


def test_redirect_off_the_allow_list_is_refused_per_hop(tmp_path):
    fake = FakeFetch([(302, {"Location": "/forum/view-forum/patch-notes"}, b"")])
    with pytest.raises(webfetch.UrlNotAllowed):
        _get(REFERENCE, tmp_path, fake)
    assert [c[1] for c in fake.calls] == [REFERENCE]  # the forum hop was never sent
    lines = _log(tmp_path)
    assert "status=302" in lines[0] and "refused=" in lines[1]


def test_web_data_off_sends_nothing(tmp_path):
    fake = FakeFetch()
    with pytest.raises(webfetch.WebDataOff):
        _get(REFERENCE, tmp_path, fake, on=False)
    assert fake.calls == [] and _log(tmp_path) == []
    out = io.StringIO()
    rc = divefetch.main(["get", REFERENCE], fetch=fake, logs=tmp_path / "logs",
                        config={"web_data": "yes"}, out=out)  # strictly True only
    assert rc == divefetch.EXIT_OFF and fake.calls == []


def test_retry_after_is_obeyed_per_host(tmp_path):
    fake = FakeFetch([(429, {"Retry-After": "120"}, b"")])
    with pytest.raises(divefetch.RateLimited):
        _get(REFERENCE, tmp_path, fake)
    with pytest.raises(divefetch.RateLimited):
        _get(DATA, tmp_path, fake)
    assert len(fake.calls) == 1  # the second read waited, nothing sent


def _saved_wait(tmp_path):
    import json
    doc = json.loads((tmp_path / "logs" / divefetch.RATE_NAME).read_text(encoding="utf-8"))
    return doc["www.pathofexile.com"] - 1795000000.0


@pytest.mark.parametrize("value", [chr(0xB2), chr(0x663) + chr(0x660), "12" + chr(0xB2)])
def test_retry_after_unicode_digit_is_no_header(tmp_path, value):
    # WEBFETCH-RETRY-AFTER-GUARD: isdigit() is true for U+00B2, int() raises
    fake = FakeFetch([(429, {"Retry-After": value}, b"")])
    with pytest.raises(divefetch.RateLimited):
        _get(REFERENCE, tmp_path, fake)
    assert _saved_wait(tmp_path) == divefetch.RATE_MIN_S


@pytest.mark.parametrize("value", ["999999999999", "9" * 40,
                                   "Fri, 31 Dec 9999 23:59:59 GMT"])
def test_retry_after_wait_is_capped(tmp_path, value):
    fake = FakeFetch([(503, {"Retry-After": value}, b"")])
    with pytest.raises(divefetch.RateLimited):
        _get(REFERENCE, tmp_path, fake)
    assert divefetch.RATE_MIN_S <= _saved_wait(tmp_path) <= divefetch.RATE_MAX_S
    assert divefetch.RATE_MAX_S <= 24 * 3600


def test_retry_after_plain_seconds_still_obeyed(tmp_path):
    fake = FakeFetch([(429, {"Retry-After": " 7200 "}, b"")])
    with pytest.raises(divefetch.RateLimited):
        _get(REFERENCE, tmp_path, fake)
    assert _saved_wait(tmp_path) == 7200


def test_cli_get_prints_page_text(tmp_path):
    fake = FakeFetch([(200, {"Content-Type": "text/html"},
                       b"<html><script>x()</script><h1>API Reference</h1><p>a b</p></html>")])
    out = io.StringIO()
    rc = divefetch.main(["get", REFERENCE], fetch=fake, logs=tmp_path / "logs",
                        config={"web_data": True}, out=out)
    assert rc == divefetch.EXIT_OK
    text = out.getvalue()
    assert "API Reference\na b" in text and "x()" not in text


def test_no_forum_host_in_the_dive_prompt_or_the_runbook(tmp_path):
    (tmp_path / "docs" / "research").mkdir(parents=True)
    prompt = loop_prompts.deep_dive_prompt(tmp_path, "20261118", 1, {})
    runbook = (ROOT / "docs" / "ops" / "1.0-launch-runbook.md").read_text(encoding="ascii")
    for text in (prompt, runbook):
        assert not FORUM_HOST.search(text)
        assert "forum" not in text.lower()
        assert "/developer/docs/reference" in text and "/developer/docs/data" in text
        assert "tools/webfetch.py" in text
    assert "patch notes" not in prompt.lower()
    assert "WebFetch or WebSearch" in prompt  # it is told it has neither
    step1 = runbook.split("## 1. ", 1)[1].split("\n## ", 1)[0]
    assert "operator-pasted text only" in step1 and "changelog" not in step1


def test_dive_spawn_arguments_hold_no_free_web_tool():
    joined = " ".join(loop_base.DEEP_EXTRA)
    assert "WebFetch" not in joined and "WebSearch" not in joined
    assert loop_base.DIVE_FETCH_TOOL in joined


# --- decision 0050 addendum 2026-11-30: one local extra dive host ---------

EXTRA = "example.org"
NO_ENV = {}


def _extra(cfg, env=NO_ENV):
    return divefetch.extra_hosts(cfg, env)


def test_extra_host_absent_key_changes_nothing():
    assert _extra({}) == ((), [])
    assert _extra({"web_data": True}) == ((), [])
    assert divefetch.allowed("https://" + EXTRA + "/")[0] is False
    hosts, _ = _extra({})
    assert divefetch.allowed("https://" + EXTRA + "/", hosts)[0] is False


def test_extra_host_drops_ggg_wiki_poe2db_github_and_bad_shapes():
    bad = ("www.pathofexile.com", "web.poecdn.com", "pathofexile2.com", "poewiki.net",
           "poe2db.tw", "github.com", "gist.github.com", "raw.githubusercontent.com",
           "api.github.com", "Example.org", "*.example.org", "1.2.3.4", "example.org:8080",
           "localhost", "", 7, None)
    for value in bad:
        hosts, notes = _extra({divefetch.EXTRA_KEY: [value]})
        assert hosts == () and len(notes) == 1, value
    assert _extra({divefetch.EXTRA_KEY: EXTRA})[0] == ()  # not a list


def test_extra_host_allows_at_most_one_entry():
    assert _extra({divefetch.EXTRA_KEY: [EXTRA]})[0] == (EXTRA,)
    hosts, notes = _extra({divefetch.EXTRA_KEY: [EXTRA, "example.net"]})
    assert hosts == () and notes
    assert divefetch.EXTRA_MAX == 1


def test_extra_host_ignored_in_ci_lanes_and_headless_runs():
    cfg = {divefetch.EXTRA_KEY: [EXTRA]}
    assert _extra(cfg, {"AL_CI": "1"})[0] == ()
    assert _extra(cfg, {"FLEET_SUBAGENT_FIRST": "off"})[0] == ()
    assert _extra(cfg, {"AL_CI": "0"})[0] == (EXTRA,)


def test_extra_host_url_shape():
    extra = (EXTRA,)
    ok = ("https://example.org/", "https://example.org/terms", "https://example.org/a/b",
          "https://example.org/changelog?page=2")
    refused = ("https://www.example.org/", "https://example.org.evil.net/",
               "http://example.org/", "https://example.org:8443/",
               "https://example.org/?q=1", "https://example.org/?page=x",
               "https://example.org/?page=1&a=2", "https://example.org/x/../y",
               "https://example.org/%2e%2e/y", "https://example.org/setup.exe",
               "https://example.org/app.zip", "https://example.org/a.msi",
               "https://example.org/#frag", "https://user@example.org/")
    for url in ok:
        assert divefetch.allowed(url, extra)[0] is True, url
    for url in refused:
        assert divefetch.allowed(url, extra)[0] is False, url
    # the extra host never loosens a listed host's own rules
    assert divefetch.allowed("https://github.com/someone/some-tool", extra)[0] is False
    assert divefetch.allowed("https://www.pathofexile.com/forum/x", extra)[0] is False


def test_extra_host_redirect_off_host_is_refused(tmp_path):
    fake = FakeFetch([(302, {"Location": "https://downloads.example.net/setup"}, b"")])
    with pytest.raises(webfetch.UrlNotAllowed):
        divefetch.get("https://example.org/download", enabled=lambda: True, fetch=fake,
                      logs=tmp_path / "logs", now=lambda: 1795000000.0, extra=(EXTRA,))
    assert len(fake.calls) == 1
    assert any("refused" in line and "downloads.example.net" in line for line in _log(tmp_path))


def test_extra_host_reads_text_only(tmp_path):
    fake = FakeFetch([(200, {"Content-Type": "application/octet-stream"}, b"MZ")])
    with pytest.raises(webfetch.UrlNotAllowed):
        divefetch.get("https://example.org/file", enabled=lambda: True, fetch=fake,
                      logs=tmp_path / "logs", now=lambda: 1795000000.0, extra=(EXTRA,))
    fake = FakeFetch()
    status, _h, _b = divefetch.get("https://example.org/", enabled=lambda: True, fetch=fake,
                                   logs=tmp_path / "logs", now=lambda: 1795000000.0,
                                   extra=(EXTRA,))
    assert status == 200
    method, _url, headers = fake.calls[0]
    assert method == "GET" and NAME in headers["User-Agent"] and "Cookie" not in headers


def test_extra_host_needs_web_data_and_cli_reads_the_local_key(tmp_path):
    with pytest.raises(webfetch.WebDataOff):
        divefetch.get("https://example.org/", enabled=lambda: False, fetch=FakeFetch(),
                      logs=tmp_path / "logs", extra=(EXTRA,))
    out = io.StringIO()
    rc = divefetch.main(["check", "https://example.org/"], config={divefetch.EXTRA_KEY: [EXTRA]},
                        out=out, environ={})
    assert rc == divefetch.EXIT_OK
    rc = divefetch.main(["check", "https://example.org/"], config={divefetch.EXTRA_KEY: [EXTRA]},
                        out=io.StringIO(), environ={"AL_CI": "1"})
    assert rc == divefetch.EXIT_REFUSED


def test_extra_host_key_has_no_tracked_value():
    example = (ROOT / "config" / "local.example.json").read_text(encoding="ascii")
    assert divefetch.EXTRA_KEY not in example
