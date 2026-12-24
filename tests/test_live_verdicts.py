"""RUN-VERDICTS-CORE (F-062, OPEN-27; decision 0040 amendment 2026-11-18):
the 'Tried in game' verdict store, its token routes GET / POST
/api/verdicts (plug seam, decision 0056) and tools/live_verdicts.py, the
read-back script that drafts the ROADMAP flips.

The server binds an ephemeral port (0) so a running AshLight is never
touched; runtime state goes to tmp_path.
"""

import http.client
import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from server.al import http as al_http
from server.al import plug, verdicts
from server.al.core import Core

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import live_verdicts  # noqa: E402
from installed_data_util import files, two_homes  # noqa: E402

TOKEN = "v" * 48
PATH = "/api/verdicts"
DAY = 1795000000  # a fixed epoch second for stored rows


@pytest.fixture
def srv(tmp_path):
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    core = Core(runtime=tmp_path / "rt", log_path=str(log), poll_s=0.05)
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
    if isinstance(body, dict):
        body = json.dumps(body)
        h.setdefault("Content-Type", "application/json")
    conn.request(method, path, body=body, headers=h)
    r = conn.getresponse()
    data = r.read()
    conn.close()
    return r.status, (json.loads(data) if data and r.getheader("Content-Type", "")
                      .startswith("application/json") else data)


def auth():
    return {"X-AL-Token": TOKEN}


def vfile(server):
    return Path(server.core.runtime) / verdicts.FILE_NAME


def test_posted_verdict_appears_in_the_readback(srv):
    status, doc = req(srv, "GET", PATH, auth())
    assert status == 200
    assert [c["id"] for c in doc["checks"]] == list(verdicts.CHECK_IDS)
    assert all(c["verdict"] is None for c in doc["checks"]) and doc["rows"] == []
    status, doc = req(srv, "POST", PATH, auth(),
                      {"check": "TC-BUILDFILE-LIVE", "result": "worked",
                       "note": "  loaded fine, tree matched  "})
    assert status == 200, doc
    assert doc["verdict"]["check"] == "TC-BUILDFILE-LIVE"
    assert doc["verdict"]["note"] == "loaded fine, tree matched"
    status, doc = req(srv, "GET", PATH, auth())
    first = next(c for c in doc["checks"] if c["id"] == "TC-BUILDFILE-LIVE")
    assert first["verdict"]["result"] == "worked"
    # the read-back script sees the same verdict in the file
    text, back = live_verdicts.report(vfile(srv))
    assert "- TC-BUILDFILE-LIVE: worked " in text
    assert "(note: loaded fine, tree matched)" in text
    assert "- LIVE-FILTER: not tried" in text
    assert back["rows"][0]["check"] == "TC-BUILDFILE-LIVE"
    # ... also as a process, by --file, in text and in JSON
    out = subprocess.run([sys.executable, str(ROOT / "tools" / "live_verdicts.py"),
                          "--file", str(vfile(srv))],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert "- TC-BUILDFILE-LIVE: worked " in out.stdout
    out = subprocess.run([sys.executable, str(ROOT / "tools" / "live_verdicts.py"),
                          "--file", str(vfile(srv)), "--json"],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout)["flips"][0]["row"] == "RUN-BUILDFILE-LIVE-CLOSE"
    # a new core over the same runtime dir reads the verdict back
    again = verdicts.VerdictStore(vfile(srv))
    assert again.snapshot()["rows"][0]["note"] == "loaded fine, tree matched"


def _row_known(row_id):
    """A ROADMAP row id that is open, closed by a done file, or archived.

    The /done fold prunes done rows into docs/roadmap/archive/*.md as
    "- [x] <id> (" lines, so an archived row is still a real row.
    """
    text = (ROOT / "ROADMAP.md").read_text(encoding="utf-8")
    if (f"- [ ] {row_id} (" in text
            or (ROOT / live_verdicts.DONE_DIR / f"{row_id}.md").is_file()):
        return True
    needle = f"- [x] {row_id} ("
    return any(needle in p.read_text(encoding="utf-8")
               for p in sorted((ROOT / "docs" / "roadmap" / "archive")
                               .glob("*.md")))


def test_script_drafts_the_matching_roadmap_flip(tmp_path):
    path = tmp_path / verdicts.FILE_NAME
    store = verdicts.VerdictStore(path)
    # nothing tried: no flip, every row waits, no fix row
    d = live_verdicts.drafts(store.rows)
    assert d["flips"] == [] and d["fixes"] == []
    assert {w["row"] for w in d["waiting"]} == set(live_verdicts.ROWS.values())
    # every row the script can flip is a real ROADMAP row (open or done)
    for row_id in set(live_verdicts.ROWS.values()):
        assert _row_known(row_id), row_id
    assert set(live_verdicts.ROWS) == set(verdicts.CHECK_IDS)
    store.add("TC-BUILDFILE-LIVE", "worked", now=DAY)
    store.add("LIVE-SEARCHSTR", "worked", now=DAY + 10)
    store.add("LIVE-FILTER", "worked", now=DAY + 20)
    store.add("LIVE-FILTER-MERGE", "refused", "game said bad filter", now=DAY + 30)
    text, doc = live_verdicts.report(path)
    flips = {f["row"]: f for f in doc["flips"]}
    assert set(flips) == {"RUN-BUILDFILE-LIVE-CLOSE"}
    f = flips["RUN-BUILDFILE-LIVE-CLOSE"]
    day = live_verdicts.day(DAY)
    assert f["file"] == "docs/roadmap/done/RUN-BUILDFILE-LIVE-CLOSE.md"
    assert f["line"] == f" -- done {day} (in-game verdict: TC-BUILDFILE-LIVE worked {day})"
    assert f"- RUN-BUILDFILE-LIVE-CLOSE: {f['file']}:{f['line']}" in text
    waits = {w["row"]: w["checks"] for w in doc["waiting"]}
    assert waits["RUN-VERDICTS-CLOSE"] == ["LIVE-FILTER-MERGE"]
    assert waits["OVL-FPS"] == ["OVL-FPS"]
    # the refusal drafts a fix row in the ROADMAP row format
    [fix] = doc["fixes"]
    assert fix["check"] == "LIVE-FILTER-MERGE"
    assert fix["line"].startswith("- [ ] LIVE-FILTER-MERGE-FIX (build) ")
    assert "Player note: game said bad filter." in fix["line"]
    assert " ACCEPT: " in fix["line"] and " ZERO-CLICK: " in fix["line"]
    assert fix["line"] in text
    # the newest verdict wins: a later worked try flips the shared row
    store.add("LIVE-FILTER-MERGE", "worked", now=DAY + 86400)
    _, doc = live_verdicts.report(path)
    flips = {f["row"]: f for f in doc["flips"]}
    assert set(flips) == {"RUN-BUILDFILE-LIVE-CLOSE", "RUN-VERDICTS-CLOSE"}
    assert flips["RUN-VERDICTS-CLOSE"]["line"].startswith(
        f" -- done {live_verdicts.day(DAY + 86400)} (in-game verdict: LIVE-SEARCHSTR worked")
    assert doc["fixes"] == []
    # the script writes nothing: the only files are the store's own
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        verdicts.FILE_NAME, verdicts.FILE_NAME + ".bak"]


def test_default_report_also_reads_the_installed_copy(tmp_path, monkeypatch, capsys):
    """LIVE-DATA-INSTALLED: with no --file the script merges the checkout's
    verdicts with the installed copy's, and never writes there."""
    _root, runtime, data = two_homes(tmp_path, monkeypatch)

    def rows(folder, *items):
        (folder / verdicts.FILE_NAME).write_text(json.dumps({"schema": 1, "rows": [
            {"check": c, "result": r, "note": n, "at": at} for c, r, n, at in items]}),
            encoding="ascii")

    # the cut-over copied the checkout's note-less refusal; the player gave
    # its reason, and a newer verdict, in the installed copy
    rows(runtime, ("LIVE-FILTER", "refused", "", DAY), ("OVL-FPS", "worked", "", DAY + 5))
    rows(data, ("LIVE-FILTER", "refused", "did not import", DAY),
         ("TC-BUILDFILE-LIVE", "worked", "", DAY + 10))
    before = files(data)
    assert live_verdicts.main(["--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert [(r["check"], r["note"]) for r in doc["rows"]] == [
        ("TC-BUILDFILE-LIVE", ""), ("OVL-FPS", ""), ("LIVE-FILTER", "did not import")]
    assert doc["reask"] == []
    assert {f["row"] for f in doc["flips"]} == {"RUN-BUILDFILE-LIVE-CLOSE", "OVL-FPS"}
    assert files(data) == before
    # --file reads that one file only
    assert live_verdicts.main(["--file", str(runtime / verdicts.FILE_NAME), "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)["rows"]) == 2

    # a torn installed file is read from its .bak, but never restored
    (data / verdicts.FILE_NAME).rename(data / (verdicts.FILE_NAME + ".bak"))
    (data / verdicts.FILE_NAME).write_bytes(b"{half")
    before = files(data)
    assert live_verdicts.main([]) == 0
    assert "- TC-BUILDFILE-LIVE: worked " in capsys.readouterr().out
    assert files(data) == before


def test_default_report_without_an_installed_copy(tmp_path, monkeypatch, capsys):
    two_homes(tmp_path, monkeypatch, installed=False)
    assert live_verdicts.main([]) == 0
    assert "(0 recorded" in capsys.readouterr().out
    assert not (tmp_path / "sidecar").exists()


def test_unknown_check_id_is_refused(srv, tmp_path):
    h = auth()
    bad = [
        {"check": "ZZQ-NOT-A-CHECK", "result": "worked"},
        {"check": "tc-buildfile-live", "result": "worked"},
        {"check": None, "result": "worked"},
        {"result": "worked"},
        {"check": "OVL-FPS", "result": "maybe"},
        {"check": "OVL-FPS", "result": "worked", "note": "x" * (verdicts.MAX_NOTE + 1)},
        {"check": "OVL-FPS", "result": "worked", "note": "caf" + chr(0xe9)},
        {"check": "OVL-FPS", "result": "worked", "note": "two\nlines"},
        {"check": "OVL-FPS", "result": "worked", "note": 5},
    ]
    for body in bad:
        status, doc = req(srv, "POST", PATH, h, body)
        assert status == 400, body
        assert isinstance(doc["error"], str) and doc["error"], body
    status, doc = req(srv, "POST", PATH, h, bad[0])
    assert doc == {"error": "unknown check id"}
    # nothing was recorded or written
    assert not vfile(srv).exists()
    assert req(srv, "GET", PATH, h)[1]["rows"] == []
    # a JSON body is required and capped like every small POST
    assert req(srv, "POST", PATH, {**h, "Content-Type": "text/plain"}, b"x")[0] == 415
    assert req(srv, "POST", PATH, {**h, "Content-Type": "application/json"},
               b"[" + b" " * 4096)[0] == 413
    # the store refuses the same way, and a hand-edited row is dropped on load
    store = verdicts.VerdictStore(tmp_path / verdicts.FILE_NAME)
    with pytest.raises(verdicts.VerdictError):
        store.add("ZZQ-NOT-A-CHECK", "worked")
    assert store.rows == []
    (tmp_path / "hand.json").write_text(json.dumps({"schema": 1, "rows": [
        {"check": "ZZQ", "result": "worked", "note": "", "at": DAY},
        {"check": "OVL-FPS", "result": "worked", "note": "", "at": True},
        {"check": "OVL-FPS", "result": "refused", "note": "ok", "at": DAY}]}),
        encoding="ascii")
    assert verdicts.load(tmp_path / "hand.json") == [
        {"check": "OVL-FPS", "result": "refused", "note": "ok", "at": DAY}]


def test_refused_verdict_needs_a_reason(srv, tmp_path):
    """AL-1 (W48): a refused verdict with no note is rejected, on the route
    and in the store; worked stays note-optional, the pick list is
    published, and an old note-less refusal in the file still loads."""
    h = auth()
    for body in ({"check": "LIVE-FILTER", "result": "refused"},
                 {"check": "LIVE-FILTER", "result": "refused", "note": ""},
                 {"check": "LIVE-FILTER", "result": "refused", "note": "   "},
                 {"check": "LIVE-FILTER", "result": "refused", "note": None}):
        status, doc = req(srv, "POST", PATH, h, body)
        assert status == 400, body
        assert doc == {"error": verdicts.REASON_NEEDED}, body
    assert not vfile(srv).exists()
    status, doc = req(srv, "POST", PATH, h, {"check": "LIVE-FILTER", "result": "refused",
                                             "note": verdicts.REASONS[0]})
    assert status == 200 and doc["verdict"]["note"] == "did not import"
    assert doc["verdicts"]["reasons"] == list(verdicts.REASONS)
    assert req(srv, "POST", PATH, h, {"check": "OVL-FPS", "result": "worked"})[0] == 200
    store = verdicts.VerdictStore(tmp_path / verdicts.FILE_NAME)
    with pytest.raises(verdicts.VerdictError):
        store.add("OVL-FPS", "refused")
    assert store.rows == []
    (tmp_path / "old.json").write_text(json.dumps({"schema": 1, "rows": [
        {"check": "OVL-FPS", "result": "refused", "note": "", "at": DAY}]}),
        encoding="ascii")
    assert verdicts.load(tmp_path / "old.json") == [
        {"check": "OVL-FPS", "result": "refused", "note": "", "at": DAY}]


def test_reasonless_refusal_is_asked_once(srv):
    """AL-W49-3: refusals saved before AL-1 (no note) are listed in "reask";
    POST {check, reask: true, note} records the reason once, keeping the
    refusal's first date, and live_verdicts then lists the note."""
    old = [{"check": c, "result": "refused", "note": "", "at": DAY + i}
           for i, c in enumerate(("TC-BUILDFILE-LIVE", "LIVE-FILTER", "LIVE-FILTER-MERGE",
                                  "LIVE-SEARCHSTR"))]
    path = vfile(srv)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schema": 1, "rows": old}), encoding="ascii")
    srv.core.verdicts = verdicts.VerdictStore(path)
    h = auth()
    status, doc = req(srv, "GET", PATH, h)
    assert doc["reask"] == ["TC-BUILDFILE-LIVE", "LIVE-SEARCHSTR", "LIVE-FILTER",
                            "LIVE-FILTER-MERGE"]
    text, _ = live_verdicts.report(path)
    assert "- LIVE-FILTER: refused " in text and "the Checks card asks once" in text
    # a reason is required; OVL-FPS has no refusal to re-ask; bad ids refused
    for body, err in (({"check": "LIVE-FILTER", "reask": True}, verdicts.REASON_NEEDED),
                      ({"check": "LIVE-FILTER", "reask": True, "note": "  "},
                       verdicts.REASON_NEEDED),
                      ({"check": "OVL-FPS", "reask": True, "note": "x"}, verdicts.REASK_DONE),
                      ({"check": "ZZQ", "reask": True, "note": "x"}, "unknown check id")):
        assert req(srv, "POST", PATH, h, body) == (400, {"error": err}), body
    for i, (_, cid) in enumerate(sorted((r["at"], r["check"]) for r in old)):
        status, doc = req(srv, "POST", PATH, h, {"check": cid, "reask": True,
                                                 "note": f"reason {i}"})
        assert status == 200, doc
        assert doc["verdict"] == {"check": cid, "result": "refused",
                                  "note": f"reason {i}", "at": DAY + i}
        assert cid not in doc["verdicts"]["reask"]
    assert doc["verdicts"]["reask"] == []
    # asked once: a second reason is refused
    assert req(srv, "POST", PATH, h, {"check": "LIVE-FILTER", "reask": True,
                                      "note": "again"}) == (400, {"error": verdicts.REASK_DONE})
    text, back = live_verdicts.report(path)
    assert "asks once" not in text
    for c in back["checks"]:
        if c["id"] != "OVL-FPS":
            assert c["verdict"]["note"].startswith("reason "), c
    assert len(back["fixes"]) == 4 and all("Player note: reason " in f["line"]
                                           for f in back["fixes"])


def test_file_stays_bounded_and_ascii(tmp_path):
    path = tmp_path / verdicts.FILE_NAME
    store = verdicts.VerdictStore(path)
    for i in range(verdicts.MAX_ROWS * 3):
        cid = verdicts.CHECK_IDS[i % len(verdicts.CHECK_IDS)]
        store.add(cid, verdicts.RESULTS[i % 2], "n" * verdicts.MAX_NOTE, now=DAY + i)
    raw = path.read_bytes()
    raw.decode("ascii")
    assert b"\r" not in raw and raw.endswith(b"\n")
    assert len(raw) < verdicts.MAX_BYTES
    doc = json.loads(raw)
    assert doc["schema"] == verdicts.SCHEMA
    assert len(doc["rows"]) == verdicts.MAX_ROWS
    # the newest rows are kept, oldest first in the file
    assert [r["at"] for r in doc["rows"]] == list(
        range(DAY + verdicts.MAX_ROWS * 2, DAY + verdicts.MAX_ROWS * 3))
    assert store.snapshot()["rows"][0]["at"] == DAY + verdicts.MAX_ROWS * 3 - 1
    # one .bak of the last good copy; a broken main file falls back to it
    bak = path.with_name(path.name + ".bak")
    assert bak.read_bytes() == raw
    path.write_bytes(b"{half")
    assert len(verdicts.load(path)) == verdicts.MAX_ROWS
    # a hand-grown file is cut to the bound on load, an oversized one ignored
    path.write_text(json.dumps({"schema": 1, "rows": [
        {"check": "OVL-FPS", "result": "worked", "note": "", "at": DAY + i}
        for i in range(500)]}), encoding="ascii")
    assert len(verdicts.load(path)) == verdicts.MAX_ROWS
    path.write_bytes(b'{"rows": [' + b" " * verdicts.MAX_BYTES + b"]}")
    bak.unlink()
    assert verdicts.load(path) == []


def test_route_needs_the_token(srv):
    assert ("GET", PATH) in plug.all_routes() and ("POST", PATH) in plug.all_routes()
    body = {"check": "OVL-FPS", "result": "worked"}
    for method in ("GET", "POST"):
        for h in ({}, {"X-AL-Token": "wrong"}, {"Authorization": "Bearer wrong"}):
            status, doc = req(srv, method, PATH, h, body if method == "POST" else None)
            assert status == 401, (method, h)
            assert doc == {"error": "token required"}
        # ?token= opens only /events, never an /api route
        status, _ = req(srv, method, f"{PATH}?token={TOKEN}", {},
                        body if method == "POST" else None)
        assert status == 401, method
    # cross-site and a foreign origin are refused before the token
    assert req(srv, "POST", PATH, {**auth(), "Sec-Fetch-Site": "cross-site"}, body)[0] == 403
    assert req(srv, "POST", PATH, {**auth(), "Origin": "http://evil.example"}, body)[0] == 403
    assert not vfile(srv).exists()
    # with the token (header or bearer) it records
    assert req(srv, "POST", PATH, auth(), body)[0] == 200
    status, doc = req(srv, "GET", PATH, {"Authorization": "Bearer " + TOKEN})
    assert status == 200 and doc["rows"][0]["check"] == "OVL-FPS"
    # other verbs stay refused
    assert req(srv, "PUT", PATH, auth(), body)[0] == 405
    assert req(srv, "DELETE", PATH, auth())[0] == 405
