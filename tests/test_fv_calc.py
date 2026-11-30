"""FV-CALC (decision 0102, FEATURE-VERIFY): the demo-instance probe of the
optional Path of Building calc.

A real `python -m server.al --demo tests/fixtures/demo --port 0` process
(decision 0049: scratch config, web data off, never 8960) is the player's
first start, before any calc opt-in. The probe checks the calc-off path end
to end over the token API, the way the dashboard and the hotkey press use
it:

- the Checks report names the calc component as Off with the setup step
  (diag.check_calc), never as a failure;
- a pasted PoB build code loads (TC-CODE, local codec, no request);
- an item press against that build is scored by the stat weights
  (decision 0024: "stat weights when the calc is off"), its calc source
  is "weights", and the reply never waits on a calc;
- the same press with no build still answers with a weight score.

The calc-on half (live bridge, PoB deltas, Kindler, augment stage, drift
guard, confinement) is the area's named test files; the record of both is
docs/ops/feature-verify/FV-CALC.md.
"""

import http.client
import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT))

from server.al.theorycraft import codec  # noqa: E402
from tc_eval_fixtures import EVAL_BUILD_XML, RARE_GLOVES  # noqa: E402
from demo_kit import DemoProcess, live_paths, _stat  # noqa: E402

pytestmark = pytest.mark.server

RECORD = ROOT / "docs" / "ops" / "feature-verify" / "FV-CALC.md"


def _post(proc, path, body):
    conn = http.client.HTTPConnection("127.0.0.1", proc.port, timeout=15)
    data = json.dumps(body).encode("ascii")
    conn.request("POST", path, body=data, headers={
        "Host": f"127.0.0.1:{proc.port}", "X-AL-Token": proc.token,
        "Content-Type": "application/json"})
    r = conn.getresponse()
    raw = r.read()
    conn.close()
    return r.status, json.loads(raw.decode("utf-8"))


def _calc_line(report):
    lines = [ln for ln in report.splitlines() if "Calc component" in ln]
    assert len(lines) == 1, report
    return lines[0]


@pytest.fixture(scope="module")
def probe(tmp_path_factory):
    base = tmp_path_factory.mktemp("fv_calc")
    before = {k: _stat(p) for k, p in live_paths().items()}
    proc = DemoProcess(base / "sidecar")
    try:
        proc.wait_for(lambda: proc.get("/api/health").get("tailing"), "tailing")
        out = {"report_before": proc.get("/api/report")["report"]}
        out["press_no_build"] = _post(proc, "/api/eval", {"item": RARE_GLOVES})
        t0 = time.monotonic()
        out["load"] = _post(proc, "/api/build-code",
                            {"code": codec.encode(EVAL_BUILD_XML)})
        out["press"] = _post(proc, "/api/eval", {"item": RARE_GLOVES})
        out["press_s"] = time.monotonic() - t0
        out["state"] = proc.get("/api/state")
        out["report_after"] = proc.get("/api/report")["report"]
        out["rc"] = proc.stop()
    finally:
        proc.kill()
    out["before"], out["after"] = before, {k: _stat(p) for k, p in live_paths().items()}
    return out


def test_checks_report_names_the_calc_off_with_its_step(probe):
    for key in ("report_before", "report_after"):
        line = _calc_line(probe[key])
        assert "Off" in line and "stat weights" in line, line
        assert "FAIL" not in line.upper().split("CALC COMPONENT")[-1][:8], line


def test_pasted_build_loads_in_the_demo(probe):
    status, doc = probe["load"]
    assert status == 200, doc


def test_press_with_a_build_is_scored_by_weights_with_the_calc_off(probe):
    status, doc = probe["press"]
    assert status == 200 and doc.get("ok") is True, doc
    assert doc.get("calc", {}).get("source") == "weights", doc.get("calc")
    assert isinstance(doc.get("score"), (int, float)), doc
    # the reply never waits on a calc (none runs): well under the press budget
    assert probe["press_s"] < 10.0, probe["press_s"]


def test_press_with_no_build_still_scores(probe):
    status, doc = probe["press_no_build"]
    assert status == 200 and doc.get("error") == "no build loaded", doc
    assert isinstance(doc.get("score"), (int, float)), doc


def test_demo_probe_left_live_files_alone_and_stopped_clean(probe):
    assert probe["rc"] == 0
    assert probe["before"] == probe["after"]


def test_record_lists_every_feature_as_pass_or_fail_with_a_fix_row():
    text = RECORD.read_text(encoding="ascii")
    rows = [ln for ln in text.splitlines() if ln.startswith("- F")]
    assert len(rows) >= 10, rows
    for ln in rows:
        assert ": PASS" in ln or ": FAIL" in ln, ln
        if ": FAIL" in ln:
            assert "FIX-FV-CALC-" in ln, ln
