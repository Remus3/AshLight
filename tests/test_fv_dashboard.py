"""FV-DASHBOARD (decision 0102, operator order 2026-11-29): feature verify of
the dashboard tabs end to end on the demo instance (decision 0049).

One real `python -m server.al --demo tests/fixtures/demo --port 0` core for
the module, under a tmp sidecar (never the live core, config/local.json or
the live Client.txt). Each test is one feature row of
docs/ops/feature-verify/FV-DASHBOARD.md: the page and its assets, the four
tabs and their cards, every GET route the dashboard reads, the Play and Run
data the synthetic log produces, the item-check press, the SSE feed, the
token gate and the writes a tab makes (all inside the demo scratch).
"""

import json
import queue
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from capture_util import FIXTURE, NO_WINDOW, SCRATCH_RE, URL_RE, _child_env  # noqa: E402
from ci_timing import ci_scale  # noqa: E402
from tc_eval_fixtures import RARE_GLOVES  # noqa: E402

from server.al import hello, ports  # noqa: E402

# one demo core for the module: its tests share one xdist worker
pytestmark = [pytest.mark.server, pytest.mark.xdist_group("fv_dashboard")]


class Demo:
    def __init__(self, sidecar):
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "server.al", "--demo", str(FIXTURE), "--port", "0"],
            cwd=str(ROOT), env=_child_env(sidecar), stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        self.seen = []
        q = queue.Queue()

        def read():
            for line in self.proc.stdout:
                self.seen.append(line.rstrip("\n"))
                q.put(line)

        threading.Thread(target=read, daemon=True).start()
        self.port = self.token = self.scratch = None
        deadline = time.monotonic() + ci_scale(60)
        while (self.port is None or self.scratch is None) and time.monotonic() < deadline:
            try:
                line = q.get(timeout=0.5)
            except queue.Empty:
                if self.proc.poll() is not None:
                    break
                continue
            m = URL_RE.search(line)
            if m:
                self.port, self.token = int(m.group(1)), m.group(2)
            m = SCRATCH_RE.match(line.strip())
            if m:
                self.scratch = Path(m.group(1))

    def call(self, method, path, body=None, token=True, headers=None, raw=False):
        h = {"X-AL-Token": self.token} if token else {}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            h["Content-Type"] = "application/json"
        h.update(headers or {})
        req = urllib.request.Request(f"http://{ports.LOOPBACK}:{self.port}{path}",
                                     data=data, headers=h, method=method)
        try:
            with hello.NO_PROXY_OPENER.open(req, timeout=20) as resp:
                status, b, hdr = resp.status, resp.read(), dict(resp.headers)
        except urllib.error.HTTPError as e:
            status, b, hdr = e.code, e.read(), dict(e.headers)
        if raw:
            return status, b, hdr
        try:
            return status, json.loads(b.decode("utf-8")), hdr
        except ValueError:
            return status, b, hdr

    def wait_for(self, check, timeout=20):
        deadline = time.monotonic() + ci_scale(timeout)
        last = None
        while time.monotonic() < deadline:
            try:
                last = check()
            except OSError:
                last = None
            if last:
                return last
            time.sleep(0.2)
        return last

    def stop(self):
        if self.scratch is not None and self.proc.poll() is None:
            (self.scratch / "runtime" / "stop.request").write_text("stop\n", encoding="ascii")
            try:
                self.proc.wait(ci_scale(30))
            except subprocess.TimeoutExpired:
                pass
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(30)


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    d = Demo(tmp_path_factory.mktemp("fv_dashboard") / "sidecar")
    try:
        assert d.port and d.scratch, "no URL / scratch line: " + " | ".join(d.seen[-20:])
        tailing = d.wait_for(lambda: d.call("GET", "/api/health")[1].get("tailing"), 60)
        assert tailing, "the demo core never tailed: " + " | ".join(d.seen[-20:])
        yield d
    finally:
        d.stop()


TABS = ("play", "build", "run", "settings")
CARDS = {
    "play": ("play-g", "play-c", "play-t", "play-n", "play-b", "play-i", "play-u"),
    "build": ("buildbox", "healthbox", "searchbox", "evalbox", "pricesbox", "weightsbox"),
    "run": ("summarybox", "actsbox", "mapsbox", "deathsbox", "charsbox"),
    "settings": ("checks", "set-reading", "set-overlay", "set-keys", "toolsbox",
                 "set-about", "verdicts"),
}
ASSET_RE = re.compile(r'(?:src|href)="(/?[A-Za-z0-9_./-]+\.(?:js|css|svg|ico))"')


def state(demo):
    return demo.call("GET", "/api/state")[1]


def leveled(demo):
    return demo.wait_for(lambda: (lambda s: s if s.get("level") else None)(state(demo)))


def ok(demo, method, path, body=None):
    status, doc, _ = demo.call(method, path, body)
    assert status == 200, f"{method} {path} -> {status}: {str(doc)[:300]}"
    return doc


# ------------------------------------------------------------ the page


@pytest.fixture(scope="module")
def page(demo):
    status, body, hdr = demo.call("GET", "/", token=False, raw=True)
    assert status == 200
    return body.decode("utf-8"), hdr


def test_page_served_with_csp(page):
    html, hdr = page
    assert "<html" in html.lower()
    csp = hdr.get("Content-Security-Policy", "")
    assert "default-src" in csp and "frame-ancestors 'none'" in csp


def test_page_assets_all_load(demo, page):
    assets = sorted(set(ASSET_RE.findall(page[0])))
    assert len(assets) > 20
    bad = []
    for a in assets:
        p = a if a.startswith("/") else "/" + a
        status = demo.call("GET", p, token=False, raw=True)[0]
        if status != 200:
            bad.append((p, status))
    assert not bad


def test_four_tabs_and_panels(page):
    html = page[0]
    for t in TABS:
        assert f'id="tab-{t}"' in html and f'id="panel-{t}"' in html
    assert html.count('role="tab"') == 4


@pytest.mark.parametrize("tab", TABS)
def test_tab_cards_present(page, tab):
    missing = [c for c in CARDS[tab] if f'id="{c}"' not in page[0]]
    assert not missing


def test_disclaimer_in_footer(page):
    assert ("This product isn't affiliated with or endorsed by Grinding Gear Games "
            "in any way.") in page[0]


# ------------------------------------------------------------ guard and feed


def test_token_gate(demo):
    assert demo.call("GET", "/api/state", token=False)[0] in (401, 403)
    assert demo.call("GET", "/api/state",
                     headers={"Origin": "http://example.invalid"})[0] in (401, 403)


def test_sse_feed_first_frame(demo):
    req = urllib.request.Request(f"http://{ports.LOOPBACK}:{demo.port}/events",
                                 headers={"X-AL-Token": demo.token,
                                          "Accept": "text/event-stream"})
    with hello.NO_PROXY_OPENER.open(req, timeout=20) as resp:
        assert resp.status == 200
        assert "text/event-stream" in resp.headers.get("Content-Type", "")
        first = resp.read1(8192).decode("utf-8", "replace")
    assert "data:" in first or "retry:" in first


# ------------------------------------------------------------ Play


def test_play_strip_from_log(demo):
    st = leveled(demo)
    assert st["character"] == "Demowisp" and st["level"] == 6 and st["deaths"] == 2
    strip = st["play"]["strip"]
    assert strip["zone"] == "Clearfell" and strip["level_sub"] == "Sorceress"


def test_play_zone_guide(demo):
    st = leveled(demo)
    assert st["zone_guide"]["zone"] == "Clearfell" and st["zone_guide"]["objective"]
    assert st["play"]["context"] is not None


def test_play_feed_events(demo):
    feed = leveled(demo)["play"]["feed"]
    assert feed["events"]["death"]["text"] == "Demowisp died in Clearfell"
    assert feed["events"]["zone"]["text"] == "Entered Clearfell"


def test_play_notices_and_build_region(demo):
    play = leveled(demo)["play"]
    assert play["build"]["state"] == "none" and play["build"]["can_paste"]
    assert isinstance(play["notices"], list)


def test_play_item_check_press(demo):
    ok(demo, "POST", "/api/eval", {"item": RARE_GLOVES})
    st = demo.wait_for(lambda: (lambda s: s if s.get("eval") else None)(state(demo)))
    assert st and st["eval"], "the press never reached the snapshot"
    assert demo.wait_for(lambda: state(demo)["play"].get("item")), "Play region I stayed empty"


def test_play_game_idle_from_stale_log(demo):
    """The fixture log is days old: decision 0029 turns game_idle on after
    the 20 min staleness (mtime-seeded at start)."""
    assert demo.wait_for(lambda: state(demo).get("game_idle"), 30) is True


# ------------------------------------------------------------ Build and items


def test_build_card_paste_code(demo):
    from server.al.theorycraft import codec
    from tc_eval_fixtures import EVAL_BUILD_XML
    assert leveled(demo)["build_alert"]["kind"] == "missing"
    doc = ok(demo, "POST", "/api/build-code", {"code": codec.encode(EVAL_BUILD_XML)})
    assert doc
    assert demo.wait_for(lambda: state(demo)["build"].get("loaded")), "build never loaded"
    ok(demo, "GET", "/api/build")


def test_build_file_download(demo):
    status = demo.call("GET", "/api/buildfile", raw=True)[0]
    assert status in (200, 404, 409)


def test_search_and_filter_download(demo):
    status, body, hdr = demo.call("GET", "/api/filter", raw=True)
    assert status == 200 and body


def test_prices_and_web_data_off_in_demo(demo):
    assert ok(demo, "GET", "/api/web-data").get("web_data") in (False, None)
    ok(demo, "GET", "/api/rates")


def test_item_scoring_weights(demo):
    assert ok(demo, "GET", "/api/weights")


def test_item_info_popover(demo):
    ok(demo, "GET", "/api/iteminfo?name=Leather%20Belt")


def test_kindler_tab_add_and_read(demo):
    ok(demo, "GET", "/api/gen-builds")
    doc = ok(demo, "POST", "/api/gen-builds", {"op": "add"})
    tabs = doc.get("tabs") or []
    assert tabs, str(doc)[:300]
    tid = tabs[-1]["id"]
    ok(demo, "POST", "/api/kindler-generate", {"id": tid, "op": "read"})


def test_progression_rotation_build_source(demo):
    ok(demo, "GET", "/api/progression")
    ok(demo, "GET", "/api/rotation")
    ok(demo, "GET", "/api/build-source")


# ------------------------------------------------------------ Run


def test_run_acts(demo):
    acts = leveled(demo)["acts"]
    assert acts["current"] == "G1" and acts["splits"][0]["label"] == "Act 1"


def _two_reads(demo, pick):
    """pick(state) read twice 1.2 s apart while the game is idle."""
    assert demo.wait_for(lambda: state(demo).get("game_idle"), 30)
    first = pick(state(demo))
    time.sleep(1.2)
    return first, pick(state(demo))


def test_play_zone_clock_frozen_after_idle(demo):
    """Decision 0029: idle freezes the zone clock at the last log line (the
    demo's 'last line' is the fixture file's mtime, so only the stop is
    checked, not the value)."""
    first, second = _two_reads(demo, lambda s: s["zone_s"])
    assert first == second


@pytest.mark.xfail(strict=True, reason="FIX-FV-DASHBOARD-1: the open act split keeps "
                   "counting to now while the game is idle")
def test_run_act_clock_frozen_after_idle(demo):
    """Like the zone and map clocks (decision 0029), the open act split must
    stop while the game is idle instead of counting the hours the game was
    closed (server/al/acts.py view uses now; web/acts.js splitRows too)."""
    first, second = _two_reads(demo, lambda s: s["acts"]["splits"][0]["time_s"])
    assert first == second


def test_run_maps_empty_text(demo):
    assert leveled(demo)["maps"]["empty_text"]


def test_run_deaths(demo):
    recent = leveled(demo)["death_recap"]["recent"]
    assert [r["zone"] for r in recent] == ["Clearfell", "The Grelwood"]


def test_run_history_switch(demo):
    ok(demo, "POST", "/api/run-history", {"enabled": True})


def test_run_characters_pin(demo):
    chars = leveled(demo)["characters"]
    assert chars[0]["name"] == "Demowisp" and chars[0]["deaths"] == 2
    ok(demo, "POST", "/api/character", {"name": "Demowisp"})
    assert demo.wait_for(lambda: state(demo).get("character_pinned"))
    ok(demo, "POST", "/api/character", {"name": None})
    assert demo.wait_for(lambda: not state(demo).get("character_pinned"))


# ------------------------------------------------------------ Settings


def test_settings_checks_report(demo):
    doc = ok(demo, "GET", "/api/report")
    assert isinstance(doc.get("report"), str) and doc["report"]


def test_settings_verdicts(demo):
    doc = ok(demo, "GET", "/api/verdicts")
    checks = doc.get("checks") or []
    assert checks, str(doc)[:300]
    ok(demo, "POST", "/api/verdicts", {"check": checks[0]["id"], "result": "worked"})


def test_settings_overlay_layout_roundtrip(demo):
    doc = ok(demo, "GET", "/api/overlay-layout")
    lay = dict(doc["layout"], opacity=0.8)
    back = ok(demo, "POST", "/api/overlay-layout", lay)
    assert back["layout"]["opacity"] == 0.8


def test_settings_hotkey_rebind(demo):
    ok(demo, "POST", "/api/hotkeys", {"name": "eval", "key": "Ctrl+Alt+D"})


def test_settings_theme(demo):
    ok(demo, "GET", "/api/theme")
    ok(demo, "POST", "/api/theme", {"theme": "light"})
    ok(demo, "POST", "/api/theme", {"theme": "dark"})


def test_settings_export_import(demo):
    doc = ok(demo, "GET", "/api/settings-export")
    ok(demo, "POST", "/api/settings-import", doc)


def test_settings_ui_layout(demo):
    assert "collapsed" in ok(demo, "GET", "/api/ui/layout")
    doc = ok(demo, "PUT", "/api/ui/layout", {"collapsed": {"buildbox": True}})
    assert doc["collapsed"].get("buildbox") is True
    doc = ok(demo, "PUT", "/api/ui/layout", {"collapsed": {"buildbox": False}})
    assert not doc["collapsed"].get("buildbox")


def test_every_xfail_names_a_filed_fix_row():
    """Each FAIL here carries a FIX-FV-DASHBOARD-<n> id in its xfail reason;
    that id is a row of ROADMAP.md or docs/roadmap/new|archive (so it
    survives the fold), and a row file still in new/ lints clean."""
    sys.path.insert(0, str(ROOT / "tools"))
    import roadmap
    src = Path(__file__).read_text(encoding="ascii")
    ids = set(re.findall(r'reason="(FIX-FV-DASHBOARD-\d+):', src))
    assert ids
    rows = {r["id"] for r in roadmap.load_rows(ROOT)} | roadmap.used_ids(ROOT)
    assert ids <= rows, sorted(ids - rows)
    for iid in ids:
        f = ROOT / "docs" / "roadmap" / "new" / f"{iid}.md"
        if f.is_file():
            rel = f"docs/roadmap/new/{iid}.md"
            assert roadmap.new_file_problems(rel, f.read_text(encoding="ascii")) == []


def test_settings_about_version(demo):
    doc = ok(demo, "GET", "/api/version")
    assert doc
    ok(demo, "GET", "/api/gfx")
