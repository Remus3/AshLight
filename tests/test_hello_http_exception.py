"""HELLO-HTTP-EXCEPTION: a non-HTTP or cut-off answer on the core port is
"no core", never an exception.

http.client raises BadStatusLine / IncompleteRead (HTTPException, neither an
OSError nor a ValueError) for such answers. One escaping health_check ends
the supervisor, because Keepalive.run has no guard around step().

Every listener binds an ephemeral loopback port; state goes to tmp_path.
"""

import io
import json
import re
import socket
import threading
import time

import pytest

from server.al import hello, paths, ports, probe
from server.al import keepalive as ka
from server.al.install import switch

TOKEN = "e" * 48
GARBAGE = b"SSH-2.0-not-http\r\n\r\n"
CUT_CHUNK = (b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
             b"Transfer-Encoding: chunked\r\nConnection: close\r\n\r\n"
             b"40\r\n{\"po")
ANSWERS = pytest.mark.parametrize("raw", [GARBAGE, CUT_CHUNK],
                                  ids=["non-http", "cut-chunk"])


class RawListener:
    """Answers every request with the raw bytes and closes. With
    prove=True /api/hello gets the true answer, so the raw bytes meet the
    request that follows it."""

    def __init__(self, raw, prove=False):
        self.raw = raw
        self.prove = prove
        self.paths = []
        self.sock = socket.create_server((ports.LOOPBACK, 0))
        self.port = self.sock.getsockname()[1]
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            with conn:
                conn.settimeout(5)
                try:
                    self._answer(conn)
                except OSError:
                    pass

    def _answer(self, conn):
        head = b""
        while b"\r\n\r\n" not in head:
            data = conn.recv(4096)
            if not data:
                return
            head += data
        path = head.split(b" ", 2)[1].decode("ascii")
        self.paths.append(path)
        if not (self.prove and path == hello.PATH):
            conn.sendall(self.raw)
            return
        nonce = re.search(rb"(?im)^" + hello.NONCE_HEADER.encode("ascii")
                          + rb": ([0-9a-f]{32})", head).group(1).decode("ascii")
        body = json.dumps(hello.answer(TOKEN, nonce, self.port)).encode("ascii")
        conn.sendall(b"HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Length: "
                     + str(len(body)).encode("ascii") + b"\r\n\r\n" + body)

    def close(self):
        # ends a blocked accept(): close() on Windows, shutdown() elsewhere
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()
        self.thread.join(5)


@pytest.fixture(autouse=True)
def _fresh_cache():
    hello.forget()
    yield
    hello.forget()


@pytest.fixture
def listen():
    made = []

    def start(raw, prove=False):
        made.append(RawListener(raw, prove))
        return made[-1]
    yield start
    for one in made:
        one.close()


def _home(tmp_path, port):
    data = tmp_path / "home" / paths.DATA_DIR
    data.mkdir(parents=True)
    (data / "token").write_text(TOKEN + "\n", encoding="ascii")
    (data / ka.HEARTBEAT_FILE).write_text(json.dumps(
        {"pid": 4242, "port": port, "updated": time.time()}), encoding="ascii")
    return tmp_path / "home", data


@ANSWERS
def test_verify_reads_a_broken_answer_as_no_core(listen, raw):
    srv = listen(raw)
    assert hello.verify(srv.port, TOKEN, timeout=5) is False
    assert srv.paths == [hello.PATH]
    assert not hello.is_verified(srv.port, TOKEN)


@ANSWERS
@pytest.mark.parametrize("prove", [False, True], ids=["at-hello", "after-hello"])
def test_every_client_reads_a_broken_answer_as_no_core(listen, raw, prove,
                                                       tmp_path, monkeypatch):
    srv = listen(raw, prove)
    home, data = _home(tmp_path, srv.port)
    monkeypatch.setattr(paths, "token_file", lambda: data / "token")

    def asked(route):
        """The request the broken answer met; and the proof is dropped."""
        assert srv.paths == ([hello.PATH, route] if prove else [hello.PATH])
        assert not hello.is_verified(srv.port, TOKEN)
        srv.paths.clear()

    # detail=True is the supervisor's own call: it reads the body too
    assert ka.health_check(data, srv.port, timeout=5, detail=True) == {
        "ok": False, "loop_age_s": None}
    asked("/api/health")
    if not (prove and raw is CUT_CHUNK):
        # without detail a 200 status is enough and the body is never read
        assert ka.health_check(data, srv.port, timeout=5) is False
        asked("/api/health")
    assert switch.default_health(home, timeout=5) is None
    asked("/api/health")
    assert switch.default_idle(home, timeout=5) is None
    asked("/api/state")
    out = io.StringIO()
    assert probe.probe(srv.port, out, timeout=5) == 1
    assert out.getvalue().startswith("core: stopped\n")
    asked("/api/health")


@ANSWERS
def test_the_supervisor_poll_outlives_a_broken_answer(listen, raw, tmp_path):
    srv = listen(raw)
    (tmp_path / "token").write_text(TOKEN + "\n", encoding="ascii")
    sup = ka.Keepalive(runtime=tmp_path, port=srv.port, launch=lambda: 1,
                       pid_alive=lambda p: False, now=lambda: 1000.0)
    assert not ka.answered(sup._health())
    sup.step()
