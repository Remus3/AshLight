"""FV-LOG-HUD (decision 0102, operator order 2026-11-29): feature verify of
log tailing, LIVE-RESUME and the HUD end to end on the demo instance
(decision 0049).

One real `python -m server.al --demo tests/fixtures/demo --port 0` core for
the module, under a tmp sidecar (never the live core, config/local.json or
the live Client.txt), proven with the hello handshake (decision 0054) before
any token is sent. Each test is one feature row of
docs/ops/feature-verify/FV-LOG-HUD.md, read back from GET /api/health, the
/events snapshot frame and GET /api/state.
"""

import json
import shutil
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from capture_util import FIXTURE  # noqa: E402
from demo_kit import Demo  # noqa: E402

from server.al import hello, ports  # noqa: E402

# one demo core for the module: its tests share one xdist worker
pytestmark = [pytest.mark.server, pytest.mark.xdist_group("fv_log_hud")]


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    """The demo core on a tmp copy of the fixture dir (marker + Client.txt),
    so the live-append test can write lines without touching the tracked
    fixture (demo_kit.Demo takes the fixture folder)."""
    base = tmp_path_factory.mktemp("fv_log_hud")
    fixture = base / "demo"
    shutil.copytree(FIXTURE, fixture)
    d = Demo(base / "sidecar", fixture=fixture)
    d.log = fixture / "Client.txt"
    try:
        assert d.port and d.scratch, "no URL / scratch line: " + " | ".join(d.seen[-20:])
        # decision 0054: prove the core before the token goes out
        hello.forget(d.port)
        assert hello.verify(d.port, d.token), "the demo core failed the hello proof"
        tailing = d.wait_for(lambda: d.call("GET", "/api/health")[1].get("tailing"), 60)
        assert tailing, "the demo core never tailed: " + " | ".join(d.seen[-20:])
        yield d
    finally:
        d.stop()


def state(demo):
    return demo.call("GET", "/api/state")[1]


def leveled(demo):
    st = demo.wait_for(lambda: (lambda s: s if s.get("level") == 6 else None)(state(demo)))
    assert st, "the fixture log never reached level 6"
    return st


@pytest.fixture(scope="module")
def sse_snapshot(demo):
    """The first snapshot frame of /events after the fixture is read."""
    leveled(demo)
    req = urllib.request.Request(f"http://{ports.LOOPBACK}:{demo.port}/events",
                                 headers={"X-AL-Token": demo.token,
                                          "Accept": "text/event-stream"})
    buf = ""
    with hello.NO_PROXY_OPENER.open(req, timeout=20) as resp:
        assert resp.status == 200
        while True:
            chunk = resp.read1(65536).decode("utf-8", "replace")
            assert chunk, "the feed closed before a snapshot frame"
            buf += chunk
            for frame in buf.split("\n\n")[:-1]:
                data = "\n".join(line[5:].lstrip() for line in frame.split("\n")
                                 if line.startswith("data:"))
                if data:
                    doc = json.loads(data)
                    if isinstance(doc, dict) and "level" in doc:
                        return doc


# ------------------------------------------------------------ tail and opt-in


def test_hello_handshake_and_health(demo):
    assert hello.is_verified(demo.port, demo.token)
    doc = demo.call("GET", "/api/health")[1]
    assert doc["ok"] is True and doc["tailing"] is True and doc["port"] == demo.port


def test_tail_opt_in_indicator(demo):
    """The tail runs only under the demo consent record, and the snapshot's
    tailer block (the visible indicator's source) says consented and reading."""
    tl = leveled(demo)["tailer"]
    assert tl["consented"] is True and tl["reading"] is True
    assert tl["unreadable"] is False


def test_sse_snapshot_reads_back_the_fixture(sse_snapshot):
    s = sse_snapshot
    assert (s["character"], s["class"], s["level"]) == ("Demowisp", "Sorceress", 6)
    assert (s["zone"], s["area_id"], s["area_level"]) == ("Clearfell", "G1_2", 2)
    assert s["acts"]["current"] == "G1"


# ------------------------------------------------------------ resume


def test_live_resume_rebuilds_the_run(demo):
    """LIVE-RESUME (decision 0008): a fresh core reads level, deaths, zone
    and area level back out of the existing Client.txt."""
    st = leveled(demo)
    assert st["character"] == "Demowisp" and st["deaths"] == 2
    assert st["zone"] == "Clearfell" and st["area_level"] == 2


# ------------------------------------------------------------ HUD


def test_act_splits_and_zone_level(demo):
    st = leveled(demo)
    acts = st["acts"]
    assert acts["current"] == "G1"
    assert acts["splits"] and acts["splits"][0]["label"] == "Act 1"
    assert st["area_level"] == 2 and st["in_town"] is False


def test_multi_character_keying(demo):
    st = leveled(demo)
    chars = st["characters"]
    assert st["character"] == "Demowisp"
    assert [c["name"] for c in chars] == ["Demowisp"]
    assert chars[0]["deaths"] == 2


def test_game_idle_from_stale_log(demo):
    """Decision 0029: the fixture log is old, so game_idle turns on after the
    20 min staleness (mtime-seeded at start)."""
    assert demo.wait_for(lambda: state(demo).get("game_idle"), 30) is True


def test_deaths(demo):
    st = leveled(demo)
    assert st["deaths"] == 2
    assert [r["zone"] for r in st["death_recap"]["recent"]] == ["Clearfell", "The Grelwood"]


def test_pace_empty_after_resume_only(demo):
    """UTIL-PACE counts only level-ups seen live (state.py pace_started_at):
    a resumed log gives no pace yet, never a guessed one."""
    pace = leveled(demo)["pace"]
    assert pace["per_level_s"] is None and pace["text"] == ""


def test_run_history_current_run(demo):
    # the run history view is published by the core tick, not with the level
    # line: wait for the view itself instead of assuming level 6 brings it
    leveled(demo)
    st = demo.wait_for(lambda: (lambda s: s if (s.get("run_history") or {}).get(
        "deaths_by_zone") else None)(state(demo)))
    assert st, "the run history view was never published"
    rh = st["run_history"]
    assert rh["on"] is True
    zones = json.dumps(rh["deaths_by_zone"])
    assert "Clearfell" in zones and "The Grelwood" in zones


# ------------------------------------------------------------ live tail (last:
# it moves the level on and wakes the idle game)


def _append_level(demo, level):
    stamp = time.strftime("%Y/%m/%d %H:%M:%S")
    line = (f"{stamp} 70000 5380b6cc [INFO Client 5150] : Demowisp (Sorceress) "
            f"is now level {level}\n")
    with open(demo.log, "a", encoding="ascii", newline="") as f:
        f.write(line)
    st = demo.wait_for(lambda: (lambda s: s if s.get("level") == level else None)(state(demo)))
    assert st, f"the live line for level {level} was never tailed"
    return st


@pytest.mark.slow  # two live level-ups must sit about 1 s apart to give a pace
def test_live_tail_pace_and_idle_wake(demo):
    """A line appended to the tailed Client.txt reaches the snapshot, wakes
    the idle game (decision 0029 amendment) and, with two live level-ups,
    gives a pace (UTIL-PACE)."""
    assert demo.wait_for(lambda: state(demo).get("game_idle"), 30) is True
    st = _append_level(demo, 7)
    assert demo.wait_for(lambda: state(demo).get("game_idle") is False), "idle never woke"
    time.sleep(1.1)
    st = _append_level(demo, 8)
    pace = st["pace"]
    assert pace["per_level_s"] is not None and pace["per_level_s"] > 0
    assert pace["text"].startswith("Pace: ")
    assert st["characters"][0]["name"] == "Demowisp" and st["characters"][0]["level"] == 8
