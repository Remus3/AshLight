"""AUDIT-46-P3 P3-8 (docs/reviews/audit/2026-11-28.md): HEAD on /events and
on the /api/ routes answers 405 (Allow: GET) after the Host, Origin and
token checks, so no route work runs and no SSE slot is taken. HEAD keeps
working on the static assets and on /api/health (HEAD_TOKEN_OK).

Ephemeral port, runtime under tmp_path; a running AshLight is never touched.
"""

import http.client
import threading
from pathlib import Path

import pytest

from server.al import http as al_http
from server.al.core import Core
from server.al.http import Handler, serve

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "q" * 48


@pytest.fixture
def srv(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    core = Core(runtime=tmp_path / "rt", log_path=str(log), poll_s=0.05)
    server = serve(core, TOKEN, port=0, web_root=ROOT / "web",
                   tokens_css=ROOT / "ops" / "fleet_kit" / "tokens.css")
    t = threading.Thread(target=server.serve_forever,
                         kwargs={"poll_interval": 0.05}, daemon=True)
    t.start()
    yield server
    server.stop()
    core.close()


def req(server, method, path, headers=None, host=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
    h = {"Host": host or f"127.0.0.1:{server.port}"}
    h.update(headers or {})
    conn.request(method, path, headers=h)
    r = conn.getresponse()
    data = r.read()
    conn.close()
    return r, data


def auth():
    return {"X-AL-Token": TOKEN}


def _boom(*_a, **_k):
    raise AssertionError("a HEAD ran route work")


def test_head_events_is_405_at_once_and_takes_no_slot(srv, monkeypatch):
    monkeypatch.setattr(Handler, "_sse", _boom)
    before = srv.sse_slots._value
    r, data = req(srv, "HEAD", f"/events?token={TOKEN}")
    assert r.status == 405 and data == b""
    assert r.getheader("Allow") == "GET"
    assert srv.sse_slots._value == before
    # every slot is still free: as many GETs could open as before
    assert before == al_http.MAX_SSE_CLIENTS


@pytest.mark.parametrize("path, name", [
    ("/api/state", "_get_state"),
    ("/api/settings-export", "_get_settings_export"),
    ("/api/build", "_get_build"),
])
def test_head_on_an_api_route_is_405_without_running_it(srv, monkeypatch, path, name):
    monkeypatch.setattr(Handler, name, _boom)
    r, data = req(srv, "HEAD", path, auth())
    assert r.status == 405 and data == b""
    assert r.getheader("Allow") == "GET"
    assert r.getheader("Content-Security-Policy")


def test_head_on_a_plug_route_or_unknown_api_path_is_405(srv):
    for path in ("/api/iteminfo?name=x", "/api/no-such-route", "/api/consent"):
        r, _ = req(srv, "HEAD", path, auth())
        assert r.status == 405, path


def test_head_keeps_every_guard_ahead_of_the_405(srv):
    r, _ = req(srv, "HEAD", "/api/state")
    assert r.status == 401
    r, _ = req(srv, "HEAD", "/events")
    assert r.status == 401
    r, _ = req(srv, "HEAD", "/api/state", {**auth(), "Sec-Fetch-Site": "cross-site"})
    assert r.status == 403
    r, _ = req(srv, "HEAD", "/api/state", {**auth(), "Origin": "http://evil.example"})
    assert r.status == 403
    r, _ = req(srv, "HEAD", "/api/state", auth(), host="evil.example")
    assert r.status == 400
    # the app origin's GET-only exception does not cover HEAD
    r, _ = req(srv, "HEAD", "/events", {**auth(), "Origin": al_http.APP_ORIGIN,
                                        "Sec-Fetch-Site": "cross-site"})
    assert r.status == 403


def test_head_still_answers_the_health_route_and_static_assets(srv):
    r, data = req(srv, "HEAD", "/api/health", auth())
    assert r.status == 200 and data == b""
    for path in ("/", "/web/app.js", "/tokens.css", "/favicon.ico"):
        r, data = req(srv, "HEAD", path)
        assert r.status == 200 and data == b"", path
    assert al_http.HEAD_TOKEN_OK == frozenset([Handler._get_health])
