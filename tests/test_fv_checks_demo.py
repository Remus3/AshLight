"""FV-CHECKS (decision 0102, operator order 2026-11-29): the demo-instance
probe of the Checks, security and diagnostics area. One real
`python -m server.al --demo tests/fixtures/demo --port 0` process (decision
0049) is probed end to end over loopback HTTP: the Host / Origin /
cross-site / token guard, HEAD 405, the CSP header, the core hello
(decision 0054), the Checks card in the snapshot (decision 0040), the
redacted report route, the verdicts route and the /api/debug counters
(decision 0067). The record is docs/ops/feature-verify/FV-CHECKS.md.

The demo core runs in a tmp sidecar scratch folder; nothing here reads or
writes the live runtime dir or config/local.json, and no request leaves
loopback."""

import http.client
import json
import secrets

import pytest

from server.al import diag, hello, ports
from demo_kit import CHARACTER, DemoProcess

pytestmark = pytest.mark.server

STATUSES = {diag.PASS, diag.FAIL, diag.UNKNOWN, diag.OFF, diag.NOTE}


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    proc = DemoProcess(tmp_path_factory.mktemp("fv_checks") / "sidecar")
    try:
        proc.wait_for(lambda: proc.get("/api/health").get("tailing"),
                      "health with tailing")
        yield proc
    finally:
        try:
            proc.stop()
        finally:
            proc.kill()


def call(demo, path, method="GET", headers=None, body=None, token=True, host=None):
    """(status, headers dict lower-cased, body bytes) of one loopback request."""
    conn = http.client.HTTPConnection(ports.LOOPBACK, demo.port, timeout=10)
    h = {"Host": host or f"{ports.LOOPBACK}:{demo.port}"}
    if token:
        h["X-AL-Token"] = demo.token
    h.update(headers or {})
    try:
        conn.request(method, path, body=body, headers=h)
        resp = conn.getresponse()
        data = resp.read()
        return resp.status, {k.lower(): v for k, v in resp.getheaders()}, data
    finally:
        conn.close()


def call_json(demo, path, **kw):
    status, hdrs, data = call(demo, path, **kw)
    return status, json.loads(data.decode("utf-8")) if data else None


# ------------------------------------------------------------ the guard

def test_token_routes_refuse_a_missing_or_wrong_token(demo):
    assert call(demo, "/api/state", token=False)[0] == 401
    assert call(demo, "/api/state", headers={"X-AL-Token": "x" * 32})[0] == 401
    assert call(demo, "/api/report", token=False)[0] == 401
    assert call(demo, "/api/debug", token=False)[0] == 401
    # a token in an /api URL is not a credential (AUDIT-HTTP-HARDEN S3)
    assert call(demo, f"/api/state?token={demo.token}", token=False)[0] == 401
    assert call(demo, "/api/state")[0] == 200


def test_bad_host_bad_origin_and_cross_site_are_refused(demo):
    assert call(demo, "/api/state", host="evil.example")[0] == 400
    assert call(demo, "/api/state",
                headers={"Origin": "http://evil.example"})[0] == 403
    assert call(demo, "/api/state",
                headers={"Sec-Fetch-Site": "cross-site"})[0] == 403


def test_head_on_api_is_405_with_allow_get(demo):
    status, hdrs, _ = call(demo, "/api/state", method="HEAD")
    assert status == 405 and hdrs.get("allow") == "GET"


def test_dashboard_carries_the_csp_and_nosniff(demo):
    status, hdrs, _ = call(demo, "/", token=False)
    assert status == 200
    csp = hdrs.get("content-security-policy", "")
    assert "default-src" in csp and "frame-ancestors 'none'" in csp
    assert hdrs.get("x-content-type-options") == "nosniff"


# ------------------------------------------------------------ core hello

def test_hello_proves_the_core_without_the_token(demo):
    nonce = hello.new_nonce()
    proof = hello.client_proof(demo.token, nonce)
    status, body = call_json(demo, hello.PATH, token=False,
                             headers={hello.NONCE_HEADER: nonce, hello.PROOF_HEADER: proof})
    assert status == 200
    assert body == {"port": demo.port,
                    "proof": hello.server_proof(demo.token, nonce, demo.port)}
    # a wrong proof is refused, and the token header alone is not the gate
    bad = hello.client_proof("not-the-token", nonce)
    assert call(demo, hello.PATH, token=False,
                headers={hello.NONCE_HEADER: nonce, hello.PROOF_HEADER: bad})[0] == 401
    assert call(demo, hello.PATH)[0] == 401
    assert hello.verify(demo.port, demo.token)


# ------------------------------------------------------------ Checks card

def test_checks_card_rows_are_well_formed_and_hold_no_path(demo):
    snap = demo.wait_for(
        lambda: (lambda s: s if (s.get("diag") or {}).get("checks") else None)(
            demo.get("/api/state")), "a Checks card in the snapshot")
    rows = snap["diag"]["checks"]
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids)) and len(ids) >= 5
    for r in rows:
        assert r["status"] in STATUSES, r
        text = json.dumps(r)
        assert str(demo.scratch) not in text and str(demo.sidecar) not in text
        assert demo.token not in text
    assert snap["diag"]["failed"] == sum(1 for r in rows if r["status"] == diag.FAIL)


# ------------------------------------------------------------ report

def test_report_route_is_redacted(demo):
    status, body = call_json(demo, "/api/report")
    assert status == 200 and isinstance(body.get("report"), str) and body["report"]
    report = body["report"]
    assert demo.token not in report
    assert str(demo.scratch) not in report and str(demo.sidecar) not in report
    assert CHARACTER not in report


# ------------------------------------------------------------ verdicts

def test_verdicts_list_the_fixed_checks_and_refuse_a_bad_note(demo):
    status, view = call_json(demo, "/api/verdicts")
    assert status == 200 and view["checks"]
    check = view["checks"][0]["id"]
    hdr = {"Content-Type": "application/json"}
    bad = json.dumps({"check": check, "result": "worked", "note": "caf" + chr(0xE9)},
                     ensure_ascii=False)
    assert call(demo, "/api/verdicts", method="POST", headers=hdr,
                body=bad.encode("utf-8"))[0] == 400
    assert call(demo, "/api/verdicts", method="POST", headers=hdr,
                body=json.dumps({"check": check, "result": "refused"}).encode())[0] == 400
    note = "fv probe " + secrets.token_hex(4)
    good = json.dumps({"check": check, "result": "worked", "note": note})
    status, data = call_json(demo, "/api/verdicts", method="POST", headers=hdr,
                             body=good.encode("ascii"))
    assert status == 200 and data["verdict"]["note"] == note
    status, view = call_json(demo, "/api/verdicts")
    assert view["rows"][0]["note"] == note
    # the verdict file lands in the demo scratch runtime, never the live one
    assert (demo.scratch / "runtime" / "verdicts.json").is_file()


# ------------------------------------------------------------ /api/debug

def test_debug_counts_the_401s_and_holds_no_token(demo):
    call(demo, "/api/state", token=False)
    status, hdrs, data = call(demo, "/api/debug")
    assert status == 200
    text = data.decode("utf-8")
    assert demo.token not in text and str(demo.scratch) not in text
    doc = json.loads(text)
    assert doc["http"]["unauthorized"] >= 1
    assert doc["uptime_s"] is not None and doc["process"]
