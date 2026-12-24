"""TEST-CAPTURE-HELPER (F-147, AUTO-15): app/test/cdp/capture.mjs, the one
capture path of the repo.

The helper renders AshLight's own page on a DEMO core in a headless browser
and saves it as a PNG. These tests pin that it refuses everything else:

- a target that is not http://127.0.0.1:<port>, port 8960 (the live core)
  or 8961 (the dev core), user info, an API path or a missing token is
  refused with no network at all (a preload makes any socket, fetch or
  process start end the run with exit 9, so a connect cannot hide);
- a listener that fails the hello proof, is not AshLight, names another
  port, reads a log in a game folder, a log that is not Client.txt or a log
  folder without the demo marker is refused before any browser starts
  (a preload makes a process start end the run);
- a refusal writes no file and starts no browser (no profile folder);
- the browser command is headless only, with an OS-chosen DevTools port;
- with a browser and node present it writes a PNG of a real demo core page
  (python -m server.al --demo on the tracked synthetic fixture, port 0).
- TEST-SHOTS-TABS: --tab is argument-checked; a file URL other than this
  repo's app/overlay/index.html is refused without connecting and writes no
  file; the overlay file URL needs --core and is accepted only after the
  demo marker of that core is read; a real overlay and Settings tab capture.
- SHOTS-TEST-GUARD: a late first frame is waited for; a page file that did
  not load is named at once, and loaded again once only for the socket error.
- SHOTS-DASH-FIXED-CLOCK: a dashboard page's /api/state answer and "state"
  frames pass through shotFrame (node vm, no network); the real tab capture
  reports at least one replayed frame.

The capture never targets the live core: every target here is a fake
listener on a leased test port or a demo process on an ephemeral port.
"""

import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from browser_util import find_browser  # noqa: E402
from capture_util import (  # noqa: E402,F401 (fixture)
    HELPER,
    NO_WINDOW,
    NODE,
    demo_core,
    run_demo_core,
    run_helper,
)
from ci_timing import ci_scale  # noqa: E402
from tc_live_util import lease_port  # noqa: E402

from server.al import diag, hello, ports  # noqa: E402

TOKEN = "k" * 48
OFFLINE_PORT = 8977  # never dialled: refused or tripped before any socket

needs_node = pytest.mark.skipif(not NODE, reason="node not found")

# Preloads (node --import): a tripwire that ends the run with exit 9 and a
# {"tripped": ...} line the moment the helper would open a socket, fetch or
# start a process. NO_NET trips on all of them, NO_SPAWN on a process start.
_TRIP = """
import http from "node:http";
import net from "node:net";
import cp from "node:child_process";
import { syncBuiltinESMExports } from "node:module";
const trip = (what) => () => {
  process.stdout.write(JSON.stringify({ tripped: what }) + "\\n");
  process.exit(9);
};
cp.spawn = trip("spawn"); cp.exec = trip("spawn"); cp.execFile = trip("spawn");
cp.fork = trip("spawn"); cp.spawnSync = trip("spawn");
"""
_NET = """
http.get = trip("http"); http.request = trip("http");
net.connect = trip("net"); net.createConnection = trip("net");
globalThis.fetch = trip("fetch");
globalThis.WebSocket = function () { trip("websocket")(); };
"""
_END = "syncBuiltinESMExports();\n"


@pytest.fixture(scope="module")
def preloads(tmp_path_factory):
    d = tmp_path_factory.mktemp("capture_preload")
    no_net = d / "no_net.mjs"
    no_spawn = d / "no_spawn.mjs"
    no_net.write_text(_TRIP + _NET + _END, encoding="ascii", newline="\n")
    no_spawn.write_text(_TRIP + _END, encoding="ascii", newline="\n")
    return {"no_net": no_net.as_uri(), "no_spawn": no_spawn.as_uri()}


def assert_refused(r, doc, out, profile):
    assert r.returncode == 2, (r.returncode, r.stdout, r.stderr)
    assert "refused" in doc and "tripped" not in doc, doc
    assert not out.exists(), "a refusal wrote a file"
    assert not profile.exists(), "a refusal started a browser (profile made)"


# ------------------------------------------------------------ offline refusals

OFFLINE_URLS = [
    f"http://127.0.0.1:{ports.AL_PORT}/#token={TOKEN}",
    f"http://127.0.0.1:{ports.AL_PORT}/overlay/#token={TOKEN}",
    f"http://127.0.0.1:{ports.AL_DEV_PORT}/#token={TOKEN}",
    f"http://localhost:{OFFLINE_PORT}/#token={TOKEN}",
    f"http://127.0.0.2:{OFFLINE_PORT}/#token={TOKEN}",
    f"http://[::1]:{OFFLINE_PORT}/#token={TOKEN}",
    f"http://0.0.0.0:{OFFLINE_PORT}/#token={TOKEN}",
    f"http://192.0.2.10:{OFFLINE_PORT}/#token={TOKEN}",
    f"http://example.com:{OFFLINE_PORT}/#token={TOKEN}",
    f"http://127.0.0.1.example.com:{OFFLINE_PORT}/#token={TOKEN}",
    f"http://127.0.0.1:{OFFLINE_PORT}@example.com/#token={TOKEN}",
    f"http://user:pw@127.0.0.1:{OFFLINE_PORT}/#token={TOKEN}",
    f"https://127.0.0.1:{OFFLINE_PORT}/#token={TOKEN}",
    f"file:///demo/page.html#token={TOKEN}",
    f"http://127.0.0.1/#token={TOKEN}",
    f"http://127.0.0.1:{OFFLINE_PORT}/api/state#token={TOKEN}",
    f"http://127.0.0.1:{OFFLINE_PORT}/events#token={TOKEN}",
    f"http://127.0.0.1:{OFFLINE_PORT}/",
    f"http://127.0.0.1:{OFFLINE_PORT}/#token=",
]


@needs_node
@pytest.mark.parametrize("url", OFFLINE_URLS)
def test_a_target_that_is_not_a_loopback_page_is_refused_with_no_network(
        url, preloads, tmp_path):
    out, profile = tmp_path / "shot.png", tmp_path / "profile"
    r, doc = run_helper([sys.executable, str(profile), url, str(out)], preloads["no_net"])
    assert_refused(r, doc, out, profile)


@needs_node
def test_the_live_ports_are_refused_by_name(preloads, tmp_path):
    out, profile = tmp_path / "shot.png", tmp_path / "profile"
    for port in (ports.AL_PORT, ports.AL_DEV_PORT):
        r, doc = run_helper([sys.executable, str(profile),
                             f"http://127.0.0.1:{port}/#token={TOKEN}", str(out)],
                            preloads["no_net"])
        assert_refused(r, doc, out, profile)
        assert f"port {port} is a live AshLight core" in doc["refused"], doc


@needs_node
@pytest.mark.parametrize("case", ["not_png", "no_folder", "used_profile", "no_browser",
                                  "extra_arg", "bad_option", "bad_width"])
def test_bad_arguments_are_refused_with_no_network(case, preloads, tmp_path):
    out, profile = tmp_path / "shot.png", tmp_path / "profile"
    browser = sys.executable
    url = f"http://127.0.0.1:{OFFLINE_PORT}/#token={TOKEN}"
    extra = []
    if case == "not_png":
        out = tmp_path / "shot.jpg"
    elif case == "no_folder":
        out = tmp_path / "missing" / "shot.png"
    elif case == "used_profile":
        profile = tmp_path / "used"
        profile.mkdir()
        (profile / "Local State").write_text("{}", encoding="ascii")
    elif case == "no_browser":
        browser = str(tmp_path / "no-such-browser.exe")
    elif case == "extra_arg":
        extra = ["more"]
    elif case == "bad_option":
        extra = ["--headless=false"]
    elif case == "bad_width":
        extra = ["--width=99999"]
    r, doc = run_helper([browser, str(profile), url, str(out), *extra], preloads["no_net"])
    assert r.returncode == 2, (r.returncode, r.stdout, r.stderr)
    assert "refused" in doc and "tripped" not in doc, doc
    assert not out.exists()
    if case != "used_profile":
        assert not profile.exists()
    else:
        assert sorted(p.name for p in profile.iterdir()) == ["Local State"]


@needs_node
def test_live_ports_come_from_ports_py(tmp_path):
    code = ("const m = await import(process.argv[1]);"
            "const out = {ports: m.readPorts()};"
            "try { m.readPorts(process.argv[2]); out.empty = 'read'; }"
            "catch (e) { out.empty = e instanceof m.Refused ? 'refused' : String(e); }"
            "console.log(JSON.stringify(out));")
    r = subprocess.run([NODE, "--input-type=module", "-e", code, HELPER.as_uri(),
                        str(tmp_path)], capture_output=True, text=True, timeout=ci_scale(30),
                       creationflags=NO_WINDOW)
    assert r.returncode == 0, r.stderr
    doc = json.loads(r.stdout.strip().splitlines()[-1])
    assert doc["ports"] == {"al": ports.AL_PORT, "dev": ports.AL_DEV_PORT}
    assert doc["empty"] == "refused"  # no ports.py: fail closed


def test_the_helper_source_starts_one_headless_browser_only():
    text = HELPER.read_text(encoding="utf-8")
    assert text.isascii() and "\r" not in text
    # one process start, one browser command, headless, OS-chosen port
    assert len(re.findall(r"\bspawn\(", text)) == 1
    flags = re.search(r"BROWSER_FLAGS = Object\.freeze\(\[(.*?)\]\)", text, re.S)
    assert flags, "BROWSER_FLAGS not found"
    listed = re.findall(r'"([^"]+)"', flags.group(1))
    assert "--headless=new" in listed and "--remote-debugging-port=0" in listed
    assert "--disable-gpu" in listed
    assert not re.search(r"remote-debugging-port=[1-9]", text)
    assert "--headless=false" not in text and "--no-headless" not in text
    assert "windowsHide: true" in text and "PRIORITY_BELOW_NORMAL" in text
    # no live port literal: the ports are read from server/al/ports.py
    for port in (ports.AL_PORT, ports.AL_DEV_PORT):
        assert str(port) not in text
    # the demo check runs before the browser starts and again before the capture
    main = text[text.index("export async function main("):]
    assert main.index("await checkDemoCore(target);") < main.index("if (opts.plan)")
    assert main.index("if (opts.plan)") < main.index("await capture(opts, target)")
    cap = text.index("the one capture call of the repo")
    start = text.index("async function capture(")
    assert text.rindex("await checkDemoCore(target);", 0, cap) > start
    assert text.rindex("location.origin", 0, cap) > start


# ------------------------------------------------------------ tabs and overlay

OVERLAY_URL = (ROOT / "app" / "overlay" / "index.html").resolve().as_uri()
CORE_URL = f"http://127.0.0.1:{OFFLINE_PORT}/#token={TOKEN}"


@needs_node
@pytest.mark.parametrize("extra", [["--also=play,360x800,x.png"], ["--deadline-ms=0"],
                                   ["--tab=play", "--also=items,360x800,x.png"],
                                   ["--tab=play", "--also=play,100x800,x.png"],
                                   ["--tab=play", "--also=play,360x800,x.txt"],
                                   ["--tab=items"], ["--tab="], ["--tab=Play"],
                                   ["--tab=play;x"], ["--tab"], ["--core="]])
def test_tab_and_core_options_are_argument_checked(extra, preloads, tmp_path):
    out, profile = tmp_path / "shot.png", tmp_path / "profile"
    r, doc = run_helper([sys.executable, str(profile), CORE_URL, str(out), *extra],
                        preloads["no_net"])
    assert_refused(r, doc, out, profile)


def _file_urls(tmp_path):
    stray = tmp_path / "index.html"
    stray.write_text("<p>x</p>\n", encoding="ascii")
    other = tmp_path / "app" / "overlay"
    other.mkdir(parents=True)
    (other / "index.html").write_text("<p>x</p>\n", encoding="ascii")
    return [
        (ROOT / "app" / "overlay" / "overlay.js").resolve().as_uri(),
        (ROOT / "web" / "index.html").resolve().as_uri(),
        (ROOT / "app" / "index.html").resolve().as_uri(),
        stray.as_uri(),
        (other / "index.html").as_uri(),
        OVERLAY_URL + "#token=" + TOKEN,
        OVERLAY_URL + "?x=1",
        OVERLAY_URL.replace("file:///", "file://host/"),
        OVERLAY_URL.replace("index.html", "sub/../../index.html"),
        "file:///demo/page.html",
    ]


@needs_node
def test_a_file_url_other_than_the_overlay_page_is_refused_with_no_network(
        preloads, tmp_path):
    for i, url in enumerate(_file_urls(tmp_path)):
        out, profile = tmp_path / f"shot{i}.png", tmp_path / f"profile{i}"
        r, doc = run_helper([sys.executable, str(profile), url, str(out),
                             f"--core={CORE_URL}"], preloads["no_net"])
        assert_refused(r, doc, out, profile)


@needs_node
@pytest.mark.parametrize("case", ["no_core", "with_tab", "core_live_port", "core_on_page",
                                  "core_file"])
def test_overlay_page_options_are_checked_with_no_network(case, preloads, tmp_path):
    out, profile = tmp_path / "shot.png", tmp_path / "profile"
    page, extra = OVERLAY_URL, [f"--core={CORE_URL}"]
    if case == "no_core":
        extra = []
    elif case == "with_tab":
        extra.append("--tab=play")
    elif case == "core_live_port":
        extra = [f"--core=http://127.0.0.1:{ports.AL_PORT}/#token={TOKEN}"]
    elif case == "core_on_page":
        page = CORE_URL
    elif case == "core_file":
        extra = [f"--core={OVERLAY_URL}"]
    r, doc = run_helper([sys.executable, str(profile), page, str(out), *extra],
                        preloads["no_net"])
    assert_refused(r, doc, out, profile)


@needs_node
def test_the_overlay_page_is_refused_when_the_core_has_no_demo_marker(preloads,
                                                                      tmp_path):
    fake = FakeCore(tmp_path, "no_marker")
    out, profile = tmp_path / "shot.png", tmp_path / "profile"
    try:
        r, doc = run_helper(["--plan", sys.executable, str(profile), OVERLAY_URL, str(out),
                             f"--core={fake.url}"], preloads["no_spawn"])
    finally:
        fake.close()
    assert_refused(r, doc, out, profile)
    assert "demo marker" in doc["refused"], doc
    assert [p for p, _ in fake.seen][0] == "/api/hello"


@needs_node
def test_the_overlay_page_passes_only_after_the_demo_marker_is_read(preloads, tmp_path):
    fake = FakeCore(tmp_path, "ok")
    out, profile = tmp_path / "shot.png", tmp_path / "profile"
    try:
        r, doc = run_helper(["--plan", sys.executable, str(profile), OVERLAY_URL, str(out),
                             f"--core={fake.url}", "--scheme=light"], preloads["no_spawn"])
    finally:
        fake.close()
    assert r.returncode == 0, (r.stdout, r.stderr)
    plan = doc["plan"]
    assert Path(plan["url"].replace("file:///", "")).resolve() == (
        ROOT / "app" / "overlay" / "index.html").resolve()
    assert plan["core"] == f"http://127.0.0.1:{fake.port}" and plan["tab"] is None
    assert plan["args"][0] == "--headless=new" and plan["args"][-1] == "about:blank"
    assert [p for p, _ in fake.seen] == ["/api/hello", "/api/health", "/api/state"]
    assert not out.exists() and not profile.exists()


@needs_node
def test_a_tab_plan_names_the_tab(preloads, tmp_path):
    fake = FakeCore(tmp_path, "ok")
    out, profile = tmp_path / "shot.png", tmp_path / "profile"
    try:
        r, doc = run_helper(["--plan", sys.executable, str(profile), fake.url, str(out),
                             "--tab=settings"], preloads["no_spawn"])
    finally:
        fake.close()
    assert r.returncode == 0, (r.stdout, r.stderr)
    assert doc["plan"]["tab"] == "settings"
    assert doc["plan"]["url"] == f"http://127.0.0.1:{fake.port}"


def test_the_helper_source_shows_a_tab_only_from_its_frozen_list():
    text = HELPER.read_text(encoding="utf-8")
    tabs = re.search(r"export const TABS = Object\.freeze\(\[(.*?)\]\)", text, re.S)
    assert tabs and re.findall(r'"([^"]+)"', tabs.group(1)) == [
        "play", "build", "run", "settings"]
    assert "if (!TABS.includes(m[2]))" in text
    # the overlay page is the one file target, matched to this repo's app folder
    assert '"app", "overlay", "index.html"' in text
    assert text.count("Page.navigate") == 1


# ------------------------------------------------------------ dashboard replay

# SHOTS-DASH-FIXED-CLOCK: the dashboard page's state answers (GET /api/state
# and each "state" frame of its EventSource) pass through shotFrame, so the
# shot is on the overlay shot's fixed clock. Run in a node vm with a stand-in
# EventSource, fetch and Response: no network, no browser.
_DASH_VM = r"""
import vm from "node:vm";
import { dashReplayScript, SHOT_ZONE_S } from "%s";
const state = { now: 9000000, zone_entered_at: 1000, game_idle: true, version: 3,
  tailer: { idle: true, consented: true, last_line_at: 5, path: "x" },
  diag: %s };
const body = JSON.stringify(state);
const added = [];
class FakeES {
  constructor(url) { this.url = url; this.readyState = 1; }
  addEventListener(type, fn) { added.push([type, fn]); }
}
class FakeResponse {
  constructor(text, init) { this._t = text; this.status = init.status; this.ok = true; }
  text() { return Promise.resolve(this._t); }
  json() { return Promise.resolve(JSON.parse(this._t)); }
}
const fetched = [];
const fetch = (u) => { fetched.push(u); return Promise.resolve(new FakeResponse(
  u.includes("/api/state") ? body : "{\"rates\": 1}", { status: 200 })); };
const win = { EventSource: FakeES, fetch, Response: FakeResponse, JSON };
win.window = win;
vm.createContext(win);
vm.runInContext(dashReplayScript(), win);
const out = {};
const es = new win.EventSource("/events?token=t");
out.native = es instanceof FakeES && es.url === "/events?token=t";
let got = null;
let other = null;
es.addEventListener("state", (m) => { got = JSON.parse(m.data); });
es.addEventListener("reload", (m) => { other = m.data; });
for (const [type, fn] of added) { fn({ type, data: type === "state" ? body : "R" }); }
out.frame = got;
out.reload = other;
out.fetched = await (await win.fetch("/api/state", {})).json();
out.rates = await (await win.fetch("/api/rates", {})).json();
out.bad = null;
es.addEventListener("state", (m) => { out.bad = m.data; });
added[added.length - 1][1]({ type: "state", data: "not json" });
out.frames = win.__alShotFrames;
out.zone_s = SHOT_ZONE_S;
out.calls = fetched;
process.stdout.write(JSON.stringify(out) + "\n");
"""


@needs_node
def test_dashboard_state_frames_pass_through_the_shot_clock(tmp_path):
    script = tmp_path / "dash_vm.mjs"
    # SHOTS-REFRESH-CHECKS-CLOCK: the core judged the demo log's old lines
    quiet = diag.check_last_line({"last_line_at": 5, "idle": True}, 9000000)
    assert quiet["status"] == diag.NOTE
    other = {"id": "web_data", "label": "Web data", "status": "off", "detail": "Off.",
             "fix": None}
    view = json.dumps({"checks": [other, quiet], "failed": 0, "summary": "s"})
    script.write_text(_DASH_VM % (HELPER.resolve().as_uri(), view),
                      encoding="ascii", newline="\n")
    r = subprocess.run([NODE, str(script)], cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=ci_scale(60),
                       creationflags=NO_WINDOW)
    assert r.returncode == 0, (r.stdout, r.stderr)
    out = json.loads(r.stdout.strip().splitlines()[-1])
    zone = out["zone_s"]
    assert zone == 754
    for got in (out["frame"], out["fetched"]):
        # a fixed clock SHOT_ZONE_S into the zone, the log just read
        assert got["now"] == 1000 + zone
        assert got["tailer"]["idle"] is False
        assert got["tailer"]["last_line_at"] == 1000 + zone
        assert got["game_idle"] is False
        assert got["version"] == 3 and got["tailer"]["path"] == "x"
        # the Checks row is the core's own row for a line read just now
        fresh = diag.check_last_line({"last_line_at": got["now"]}, got["now"])
        assert fresh["status"] == diag.PASS
        assert got["diag"] == {"checks": [other, fresh], "failed": 0, "summary": "s"}
    assert out["native"] is True
    assert out["reload"] == "R"            # other frames are left alone
    assert out["rates"] == {"rates": 1}    # other reads are left alone
    assert out["bad"] == "not json"        # a bad frame passes unchanged
    assert out["frames"] == 2
    assert out["calls"] == ["/api/state", "/api/rates"]  # no request added


@needs_node
def test_the_load_wait_the_watchdog_and_the_missing_file_rule(tmp_path):
    # SHOTS-TEST-GUARD: the first frame is waited for inside the page load's
    # own bound (3x under AL_CI, decision 0080); a deadline only shortens
    # the watchdog; only a script or a stylesheet counts as a page file
    script = tmp_path / "waits.mjs"
    script.write_text(
        'import { LOAD_POLL_MS, loadWaitMs, missingFile, watchdogMs } from "%s";\n'
        'const at = (url, source = "network", level = "error") =>\n'
        '  missingFile({ source, level, url, text: "net::ERR_X" });\n'
        'const u = "http://127.0.0.1:8970";\n'
        'process.stdout.write(JSON.stringify({\n'
        '  poll: LOAD_POLL_MS, load: [loadWaitMs(), loadWaitMs(false), loadWaitMs(true)],\n'
        '  dog: [watchdogMs(0, false), watchdogMs(0, true), watchdogMs(5000, true),\n'
        '    watchdogMs(999999, false)],\n'
        '  files: [at(u + "/web/app.js"), at(u + "/web/app.css?v=1"), at(u + "/api/rates"),\n'
        '    at(u + "/web/app.js", "other"), at(u + "/web/app.js", "network", "info"),\n'
        '    missingFile(null)] }) + "\\n");\n'
        % HELPER.resolve().as_uri(), encoding="ascii", newline="\n")
    for ci in ("", "1"):
        r = subprocess.run([NODE, str(script)], cwd=str(ROOT), capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           env=dict(os.environ, AL_CI=ci), timeout=ci_scale(60),
                           creationflags=NO_WINDOW)
        assert r.returncode == 0, (r.stdout, r.stderr)
        out = json.loads(r.stdout.strip().splitlines()[-1])
        assert out["load"] == [45000 if ci else 15000, 15000, 45000]
        assert out["dog"] == [60000, 180000, 5000, 60000]
        assert out["poll"] == 50
        assert out["files"] == ["/web/app.js: net::ERR_X", "/web/app.css: net::ERR_X",
                                None, None, None, None]


@needs_node
def test_the_theme_wait_is_3x_under_al_ci_and_an_unshown_theme_fails(tmp_path):
    # CI-RED-V39: a dashboard shot waits until the page shows the demo
    # core's Theme choice; shownTheme maps it as web/theme.js attrFor does
    script = tmp_path / "theme_wait.mjs"
    script.write_text(
        'import { createRequire } from "node:module";\n'
        'import { shownTheme, themeWaitMs } from "%s";\n'
        'const T = createRequire(import.meta.url)(process.argv[2]);\n'
        'const bad = [null, {}, { theme: "neon" }].map((a) => {\n'
        '  try { shownTheme(a); return false; } catch { return true; } });\n'
        'const out = { waits: [themeWaitMs(false), themeWaitMs(true)], bad,\n'
        '  same: T.CHOICES.map((c) => shownTheme({ theme: c }) === T.attrFor(c)) };\n'
        'process.stdout.write(JSON.stringify(out) + "\\n");\n'
        % HELPER.resolve().as_uri(), encoding="ascii", newline="\n")
    r = subprocess.run([NODE, str(script), str(ROOT / "web" / "theme.js")], cwd=str(ROOT),
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=ci_scale(60), creationflags=NO_WINDOW)
    assert r.returncode == 0, (r.stdout, r.stderr)
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out == {"waits": [15000, 45000], "bad": [True] * 3, "same": [True] * 3}
    text = HELPER.read_text(encoding="utf-8")
    cap = text.index("the one capture call of the repo")
    assert text.index("if (now !== theme) {") < cap
    assert "the page never showed the core's theme" in text


def test_the_dashboard_page_gets_the_replay_script_before_it_loads():
    text = HELPER.read_text(encoding="utf-8")
    assert "source: dashReplayScript()" in text
    assert text.index("source: dashReplayScript()") < text.index("Page.navigate")
    assert 'throw new Error("the dashboard got no state frame on the shot clock")' in text


# ------------------------------------------------------------ a fake listener

class FakeCore:
    """A loopback listener on a leased test port that answers the three
    routes the helper asks, shaped by `mode`. It records every request's
    headers so a test can show the token was never sent."""

    def __init__(self, tmp, mode):
        self.mode = mode
        self.seen = []
        self.port, self._release = lease_port()
        logdir = tmp / "logs"
        self.log = logdir / "Client.txt"
        if mode == "game_folder":
            logdir = tmp / "steamapps" / "common" / "Path of Exile 2" / "logs"
            self.log = logdir / "Client.txt"
        elif mode == "not_client_txt":
            self.log = logdir / "Other.txt"
        logdir.mkdir(parents=True)
        self.log.write_text("", encoding="ascii")
        marker = {"ashlight_demo": 1, "note": "fake"}
        if mode == "marker_zero":
            marker = {"ashlight_demo": 0}
        if mode != "no_marker":
            (logdir / "ashlight-demo.json").write_text(json.dumps(marker), encoding="ascii")
        core = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                core.seen.append((self.path, dict(self.headers)))
                code, doc = core.answer(self.path, self.headers)
                body = json.dumps(doc).encode("ascii")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer((ports.LOOPBACK, self.port), H)
        threading.Thread(target=self.server.serve_forever,
                         kwargs={"poll_interval": 0.05}, daemon=True).start()

    def answer(self, path, headers):
        token_ok = headers.get("X-AL-Token") == TOKEN
        if path == "/api/hello":
            nonce = headers.get(hello.NONCE_HEADER)
            if not hello.check_client(TOKEN, nonce, headers.get(hello.PROOF_HEADER)):
                return 401, {"error": "token required"}
            doc = hello.answer(TOKEN, nonce, self.port)
            if self.mode == "bad_hello":
                doc["proof"] = hmac.new(b"x", b"y", hashlib.sha256).hexdigest()
            return 200, doc
        if not token_ok:
            return 401, {"error": "token required"}
        if path == "/api/health":
            name = "Other" if self.mode == "not_ashlight" else "AshLight"
            port = self.port + 1 if self.mode == "wrong_port" else self.port
            return 200, {"ok": True, "name": name, "port": port, "tailing": True}
        if path == "/api/state":
            tailer = {} if self.mode == "no_log" else {"path": str(self.log)}
            return 200, {"tailer": tailer}
        return 404, {"error": "not found"}

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}/#token={TOKEN}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self._release()


@needs_node
@pytest.mark.parametrize("mode", ["bad_hello", "not_ashlight", "wrong_port", "no_log",
                                  "game_folder", "not_client_txt", "no_marker",
                                  "marker_zero"])
def test_a_listener_that_is_not_a_demo_core_is_refused_before_any_browser(
        mode, preloads, tmp_path):
    fake = FakeCore(tmp_path, mode)
    out, profile = tmp_path / "shot.png", tmp_path / "profile"
    try:
        r, doc = run_helper([sys.executable, str(profile), fake.url, str(out)],
                            preloads["no_spawn"])
    finally:
        fake.close()
    assert_refused(r, doc, out, profile)
    paths_seen = [p for p, _ in fake.seen]
    assert paths_seen and paths_seen[0] == "/api/hello", paths_seen
    if mode == "bad_hello":  # the token is sent only after the proof holds
        assert paths_seen == ["/api/hello"], paths_seen
        assert not any("X-AL-Token" in h for _, h in fake.seen)
    assert TOKEN not in json.dumps(fake.seen[0][1])  # the hello carries no token


@needs_node
def test_a_demo_marker_beside_the_log_passes_and_the_plan_is_headless(preloads, tmp_path):
    fake = FakeCore(tmp_path, "ok")
    out, profile = tmp_path / "shot.png", tmp_path / "profile"
    try:
        r, doc = run_helper(["--plan", sys.executable, str(profile), fake.url, str(out)],
                            preloads["no_spawn"])
    finally:
        fake.close()
    assert r.returncode == 0, (r.stdout, r.stderr)
    plan = doc["plan"]
    assert plan["browser"] == sys.executable
    assert plan["args"][0] == "--headless=new"
    assert "--remote-debugging-port=0" in plan["args"]
    assert plan["args"][-1] == "about:blank"
    assert sum(a.startswith("--headless") for a in plan["args"]) == 1
    assert plan["url"] == f"http://127.0.0.1:{fake.port}"
    assert not out.exists() and not profile.exists()  # a plan starts nothing


# ------------------------------------------------------------ a real demo core

@pytest.mark.server
@needs_node
def test_writes_a_png_of_a_demo_core_page(demo_core, tmp_path):
    browser = find_browser()
    if not browser:
        pytest.skip("headless Chrome / Edge not found")
    port, token = demo_core
    out, profile = tmp_path / "shot.png", tmp_path / "profile"
    r, doc = run_helper([browser, str(profile), f"http://127.0.0.1:{port}/#token={token}",
                         str(out), "--width=800", "--height=600", "--scheme=light"],
                        timeout=120)
    assert r.returncode == 0, (r.returncode, r.stdout[-2000:], r.stderr[-2000:])
    assert doc["ok"] is True and Path(doc["out"]) == out.resolve()
    data = out.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(data) == doc["bytes"] > 1000
    assert (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")) == (800, 600)
    assert (doc["width"], doc["height"]) == (800, 600)


@pytest.mark.server
@needs_node
def test_writes_png_of_a_tab_and_of_the_overlay_page(demo_core, tmp_path):
    browser = find_browser()
    if not browser:
        pytest.skip("headless Chrome / Edge not found")
    port, token = demo_core
    core = f"http://127.0.0.1:{port}/#token={token}"
    runs = [("tab", [core, "--tab=settings"]),
            ("overlay", [OVERLAY_URL, f"--core={core}", "--scheme=light"])]
    for name, (page, *extra) in runs:
        out, profile = tmp_path / f"{name}.png", tmp_path / f"profile-{name}"
        r, doc = run_helper([browser, str(profile), page, str(out), "--width=640",
                             "--height=480", *extra], timeout=120)
        assert r.returncode == 0, (name, r.returncode, r.stdout[-2000:], r.stderr[-2000:])
        data = out.read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) == doc["bytes"] > 1000
        assert (doc["width"], doc["height"]) == (640, 480)
        if name == "tab":
            # the dashboard's own feed was replayed on the shot clock
            assert doc["frames"] >= 1, doc


@pytest.fixture
def faulty_core(tmp_path, request):
    """A demo core with the param's faults (capture_util.FAULTY). A fixture,
    so its start does not count towards the test's own time ceiling."""
    with run_demo_core(tmp_path, request.param) as core:
        yield core


def _shoot(browser, tmp_path, core, *extra, helper=HELPER):
    port, token = core
    out = tmp_path / "shot.png"
    r, doc = run_helper([browser, str(tmp_path / "profile"),
                         f"http://127.0.0.1:{port}/#token={token}", str(out),
                         "--width=640", "--height=480", *extra], timeout=120, helper=helper)
    return r, doc, out


_READY = """
import { pageReady } from "%s";
// a page complete at look `done`, its first frame at look `frame`, a file
// lost at look `lose` (0 = never); each look takes no time here
async function run(done, frame, lose, needFrame, ci) {
  let looks = 0;
  const complete = await pageReady({ needFrame, ci,
    nap: async () => { looks += 1; },
    lost: () => lose > 0 && looks >= lose,
    evaluate: async (what) => (what === "document.readyState"
      ? (looks >= done ? "complete" : "loading")
      : (frame && looks >= frame ? 1 : 0)) });
  return [complete, looks];
}
process.stdout.write(JSON.stringify([
  await run(3, 60, 0, true, false), await run(3, 0, 0, true, false),
  await run(3, 0, 0, true, true), await run(3, 0, 0, false, false),
  await run(999, 0, 0, true, false), await run(9, 0, 5, true, false)]) + "\\n");
"""


@needs_node
def test_a_late_first_frame_is_waited_for_by_counted_polls(tmp_path):
    """No clock, core or browser, so a busy machine cannot fail it. The old
    helper looked once, 0.8 s after the page was complete. A wall-clock end
    would cut the wait short when each look is slow."""
    script = tmp_path / "ready.mjs"
    script.write_text(_READY % HELPER.resolve().as_uri(), encoding="ascii", newline="\n")
    r = subprocess.run([NODE, str(script)], cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=ci_scale(60),
                       creationflags=NO_WINDOW)
    assert r.returncode == 0, (r.stdout, r.stderr)
    assert json.loads(r.stdout.strip().splitlines()[-1]) == [
        [True, 60],    # the frame 57 looks after the page: waited for
        [True, 300],   # no frame: all the polls, then the named failure
        [True, 900],   # ... 3x under AL_CI
        [True, 3],     # the overlay page needs no frame
        [False, 300],  # never complete
        [False, 5]]    # a lost file ends the wait at once


@pytest.mark.server
@needs_node
@pytest.mark.parametrize("name, faulty_core", [
    ("app.js", {"drop": {"app.js": 99}}), ("app.css", {"drop": {"app.css": 99}}),
    ("app.js", {"drop": {"app.js": 1}})], indirect=["faulty_core"])
def test_a_page_file_that_did_not_load_is_named_at_once(tmp_path, name, faulty_core):
    """ci run 51546181322: a page that lost one script never gets a frame,
    and the helper waited its whole limit without saying why. A page that
    lost its stylesheet was saved unstyled as a good shot. One drop: a
    second load would work, but only the socket error earns one."""
    browser = find_browser()
    if not browser:
        pytest.skip("headless Chrome / Edge not found")
    r, doc, out = _shoot(browser, tmp_path, faulty_core)
    assert r.returncode == 3, doc
    assert doc["error"].startswith(f"the page did not load /web/{name}: "), doc
    assert not out.exists()


@pytest.mark.server
@needs_node
@pytest.mark.parametrize("drops, faulty_core", [
    (1, {"drop": {"app.js": 1}}), (2, {"drop": {"app.js": 2}})], indirect=["faulty_core"])
def test_the_page_is_loaded_once_more_only_for_the_socket_error(tmp_path, drops, faulty_core):
    """Windows cannot be made to run out of sockets here, so a copy of the
    helper takes a 503 for that error."""
    browser = find_browser()
    if not browser:
        pytest.skip("headless Chrome / Edge not found")
    text = HELPER.read_text(encoding="ascii")
    rule = 'NO_SOCKETS = "net::ERR_NO_BUFFER_SPACE"'
    assert text.count(rule) == 1
    copy = tmp_path / "root" / HELPER.relative_to(ROOT)
    copy.parent.mkdir(parents=True)
    copy.write_text(text.replace(rule, 'NO_SOCKETS = "status of 503"'), encoding="ascii",
                    newline="\n")
    al = tmp_path / "root" / "server" / "al"
    al.mkdir(parents=True)
    (al / "ports.py").write_bytes((ROOT / "server" / "al" / "ports.py").read_bytes())
    r, doc, out = _shoot(browser, tmp_path, faulty_core, helper=copy)
    if drops == 1:
        assert r.returncode == 0 and doc["frames"] >= 1 and out.is_file(), doc
    else:
        assert r.returncode == 3 and "/web/app.js" in doc["error"], doc
        assert not out.exists()
