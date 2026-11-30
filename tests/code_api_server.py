"""Shared TC-CODE API test server: the env fixture (a core plus server on
an ephemeral port with a tmp runtime) and the req helper, used by
tests/test_tc_code_api.py and tests/test_tc_json.py (TEST-IMPORT-ALLOW-2:
no test module imports another). A running AshLight is never touched."""

import http.client
import json
import threading
from pathlib import Path

import pytest

from server.al.core import Core
from server.al.http import serve

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "b" * 48


def start_server(runtime, log):
    core = Core(runtime=runtime, log_path=str(log), poll_s=0.05)
    server = serve(core, TOKEN, port=0, web_root=ROOT / "web",
                   tokens_css=ROOT / "ops" / "fleet_kit" / "tokens.css")
    t = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05},
                         daemon=True)
    t.start()
    return core, server


@pytest.fixture
def env(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    started = []

    def start():
        core, server = start_server(tmp_path / "rt", log)
        started.append((core, server))
        return server
    yield start
    for core, server in started:
        server.stop()
        core.close()


def req(server, method, path, body=None, token=TOKEN, ctype="application/json"):
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
    h = {"Host": f"127.0.0.1:{server.port}"}
    if token:
        h["X-AL-Token"] = token
    if body is not None:
        h["Content-Type"] = ctype
        if not isinstance(body, bytes):
            body = json.dumps(body).encode("ascii")
    conn.request(method, path, body=body, headers=h)
    r = conn.getresponse()
    data = r.read()
    conn.close()
    return r.status, (json.loads(data) if data[:1] == b"{" else data)
