"""TEST-OVL: the overlay smoke test named by CLAUDE.md and decision 0002.

Static part (always runs): app/main.js and the overlay page keep the window
flags and the render rules the FPS / RAM budgets rest on.

Live part (opt-in: AL_OVERLAY_SMOKE=1, Windows, Electron installed in app/ or
in the main checkout's app/), in two shapes (RUN-BUDGET-TESTS-LIVE, research
0048 B10 / B11). Each starts the real Electron app with an isolated profile
(AL_SIDECAR_ROOT in tmp, so a running client's single-instance lock is not
hit) and AL_OVERLAY_SMOKE_S, samples every Electron process in the started
app's own process tree and checks a clean exit.
- Overlay alone (B10): at most 2 processes, summed working set under 215 MB
  (UX-OVL-RAM: the decision's 250 MB, tightened to about 15 percent over the
  186 MB peak measured with the core's SSE feed bursting), summed private
  bytes under B10's 120 MB, idle CPU under 1 percent of one core.
- Client with the companion (B11): --client against a test core this test
  starts on a leased port (AL_HOME in tmp holds its token, so the live
  token, config and core are never read); the companion shows that core's
  dashboard; at most 3 processes and a summed working set under B11's
  384 MB. The client log must show the dashboard and no run.ps1 start.
- Client after the companion closed (B10, B10-CLIENT-GROWTH): the same
  client start; app/parts/50-smoke-close.js closes the companion to the
  tray, and the samples after a settle must hold B10's process count,
  working set and private bytes.
Opt-in because it puts AshLight's own (transparent, click-through) overlay
and its companion window on the screen for a few seconds; the armed loop's
suites never set it.
"""

import json
import os
import re
import subprocess
import time
from pathlib import Path

import pytest

import fleet_test_guard
from server.al import budgetlog

ROOT = Path(__file__).resolve().parents[1]
MAIN_JS = (ROOT / "app" / "main.js").read_text(encoding="utf-8")
OVL_JS = (ROOT / "app" / "overlay" / "overlay.js").read_text(encoding="utf-8")
OVL_CSS = (ROOT / "app" / "overlay" / "overlay.css").read_text(encoding="utf-8")
RAM_BUDGET = 215 * 1024 * 1024  # decision 0002: 250 MB; measured peak 186 MB
MAX_PROCS = 2  # browser + renderer (no GPU or network utility process)
CPU_BUDGET = 0.01  # share of one core, idle
SMOKE_S = 14
IDLE_FROM_S, IDLE_TO_S = 5, 12
B10 = budgetlog.BUDGETS["B10"]  # client, companion closed (research 0048)
B11 = budgetlog.BUDGETS["B11"]  # client, companion open
MB = 1024 * 1024
LIVE_SMOKE = pytest.mark.skipif(os.environ.get("AL_OVERLAY_SMOKE") != "1" or os.name != "nt",
                                reason="live overlay smoke is opt-in (AL_OVERLAY_SMOKE=1, Windows)")


def _code(js):
    """JS with // and /* */ comments removed (rules apply to code only)."""
    js = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
    return re.sub(r"(^|[^:])//[^\n]*", r"\1", js)


def test_window_flags_behind_the_budgets():
    code = _code(MAIN_JS)
    for needle in ("app.disableHardwareAcceleration()", 'appendSwitch("in-process-gpu")',
                   "transparent: true", "alwaysOnTop: true", "focusable: false",
                   "skipTaskbar: true", "frame: false", "setIgnoreMouseEvents(true)",
                   "requestSingleInstanceLock()",
                   'appendSwitch("enable-features", "NetworkServiceInProcess2")'):
        assert needle in code, needle


def _overlay_sources():
    """Every overlay source the Electron app loads (app/ minus tests and
    node_modules): .js, .html."""
    app = ROOT / "app"
    out = {}
    for p in sorted(app.rglob("*")):
        rel = p.relative_to(app).as_posix()
        if (p.suffix in (".js", ".html") and p.is_file()
                and not rel.startswith(("node_modules/", "test/"))):
            out[rel] = p.read_text(encoding="utf-8")
    return out


# OVL-SHELL-GUARDS (decision 0061): debugging switches and process starts
# by bare name, banned in app/ next to the P4-6 list.
DEBUG_NAMES = (r"remote-debugging-(port|pipe|address)", r"--inspect", r"\binspect-brk\b",
               r"\bNODE_OPTIONS\b", r"enableNodeCliInspectArguments")
SPAWN_NAMES = (r"(?<![\w.$])(spawn|spawnSync|execFile|execFileSync|execSync|exec|fork)\s*\(",)


def test_p4_6_ram_budget_static_guard():
    """AREA-AUDIT P4-6: the UX-OVL-RAM budget (at most 2 processes: browser +
    one renderer) is measured only by the opt-in live smoke below; this
    always-on guard fails on the code changes that would add a process: a
    second window or view, a worker, a child / utility process, a webview or
    iframe, a second enable-features switch (it would replace
    NetworkServiceInProcess2), or the in-process switches set after ready.
    OVL-SHELL-GUARDS (decision 0061): the same one ban list also holds the
    debugging switch names (only app/guards.js, the one detector, may name
    them) and the bare spawn names (only client/launcher.js runs a
    process)."""
    src = _overlay_sources()
    assert "main.js" in src and "overlay/index.html" in src
    code = {k: (_code(v) if k.endswith(".js") else re.sub(r"<!--.*?-->", "", v, flags=re.S))
            for k, v in src.items()}
    windows = {k: len(re.findall(r"\bnew\s+BrowserWindow\s*\(", c)) for k, c in code.items()}
    windows = {k: n for k, n in windows.items() if n}
    # one overlay window (one renderer process). DESKTOP-CLIENT (decision
    # 0041): the companion window lives in client/window.js and is built
    # only in client mode (--client), never at the overlay-only start the
    # live smoke below measures.
    assert windows == {"main.js": 1, "client/window.js": 1}, windows
    banned = (r"child_process", r"\butilityProcess\b", r"\bnew\s+(Shared)?Worker\s*\(",
              r"\bBrowserView\b", r"\bWebContentsView\b", r"webviewTag\s*:\s*true",
              r"<\s*webview\b", r"<\s*iframe\b", r"\bwindow\.open\s*\(",
              r"serviceWorker\.register", r"nodeIntegrationInWorker\s*:\s*true",
              r"\bprocess\.fork\b") + DEBUG_NAMES + SPAWN_NAMES
    for name, c in code.items():
        for pat in banned:
            if pat in ((r"child_process",) + SPAWN_NAMES) and name == "client/launcher.js":
                continue  # DESKTOP-CLIENT: runs the repo's run.ps1 / stop.ps1 only
            if pat in DEBUG_NAMES and name == "guards.js":
                continue  # OVL-SHELL-GUARDS: the one place that detects them
            assert not re.search(pat, c), (name, pat)
    # the guards part loads before every window-creating part: first, or second
    # after the crash-guard part (05, which creates no window or webContents)
    parts = sorted(k for k in code if k.startswith("parts/"))
    assert parts and parts[0] in ("parts/10-guards.js", "parts/05-crashguard.js"), parts
    if parts[0] == "parts/05-crashguard.js":
        assert parts[1] == "parts/10-guards.js", parts
        assert not re.search(r"new\s+(BrowserWindow|BrowserView|WebContentsView)|webContents\.create",
                             code["parts/05-crashguard.js"])
    main = code["main.js"]
    # the companion window module loads lazily, inside openClient() only
    assert 'require("./client/window.js")' not in main.split("function openClient")[0]
    # popups stay denied (a popup is a new window and renderer)
    assert 'setWindowOpenHandler(() => ({ action: "deny" }))' in main
    assert len(re.findall(r'appendSwitch\(\s*"enable-features"', main)) == 1
    assert "disable-features" not in main
    ready = main.index("app.whenReady()")
    for switch in ('appendSwitch("in-process-gpu")',
                   'appendSwitch("enable-features", "NetworkServiceInProcess2")',
                   "app.disableHardwareAcceleration()"):
        assert main.index(switch) < ready, switch
    assert MAX_PROCS == 2 and RAM_BUDGET == 215 * 1024 * 1024


def test_overlay_sends_no_input_and_reads_no_clipboard_on_its_own():
    """ToS floor: nothing is ever sent to the game; no clipboard watcher."""
    code = _code(MAIN_JS) + _code(OVL_JS)
    for banned in ("sendInputEvent", "robotjs", "nut-js", "keyTap", "SendInput",
                   "clipboard.readText", "setInterval("):
        if banned == "clipboard.readText":
            # the one read lives in the hotkey handler module, not here
            assert banned not in _code(OVL_JS), banned
            continue
        assert banned not in code, banned


def test_overlay_page_renders_only_on_change():
    code = _code(OVL_JS)
    assert "requestAnimationFrame" not in code and "setInterval" not in code
    assert code.count("setTimeout(") <= 1  # the one card-expiry timer
    assert "animation: none !important" in OVL_CSS
    assert "transition: none !important" in OVL_CSS


def _electron():
    for base in (ROOT, Path(os.environ.get("AL_MAIN_CHECKOUT", "")) if
                 os.environ.get("AL_MAIN_CHECKOUT") else None):
        if base is None:
            continue
        exe = base / "app" / "node_modules" / "electron" / "dist" / "electron.exe"
        if exe.is_file():
            return exe
    common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    if common:
        exe = (ROOT / common).resolve().parent / "app" / "node_modules" / "electron" \
            / "dist" / "electron.exe"
        if exe.is_file():
            return exe
    return None


def _sample(root):
    """[(pid, working_set, cpu_100ns, private)] of the Electron processes in
    the tree under the started app's pid (the browser process's command
    line does not name the profile, so a profile match would miss it)."""
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='electron.exe'\" | "
          "Select-Object ProcessId,ParentProcessId,WorkingSetSize,KernelModeTime,UserModeTime,"
          "PrivatePageCount | ConvertTo-Json -Compress")
    out = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
                         capture_output=True, text=True, timeout=60).stdout.strip()
    rows = json.loads(out) if out else []
    rows = rows if isinstance(rows, list) else [rows]
    want, grew = {root}, True
    while grew:
        grew = False
        for r in rows:
            if r["ParentProcessId"] in want and r["ProcessId"] not in want:
                want.add(r["ProcessId"])
                grew = True
    return [(r["ProcessId"], int(r["WorkingSetSize"]),
             int(r["KernelModeTime"]) + int(r["UserModeTime"]),
             int(r.get("PrivatePageCount") or 0))
            for r in rows if r["ProcessId"] in want]


def _smoke_env(side, **extra):
    """The env of every live shape. OVL-SMOKE-RUNTIME-ISOLATION (research
    0077 S6): AL_HOME is always a tmp home (side/home unless a shape passes
    its test core's), so the client resolves its runtime folder (token,
    local.json, displays.json, hotkeys.json, overlay-state.json,
    client-exit.json) to <home>/data and never to the checkout's live
    ops/runtime, whose overlay-state.json feeds the real budget log.
    AL_RUNTIME_DIR follows it for any Python child."""
    extra.setdefault("AL_HOME", str(Path(side) / "home"))
    extra.setdefault("AL_RUNTIME_DIR", str(Path(extra["AL_HOME"]) / "data"))
    env = dict(os.environ, AL_SIDECAR_ROOT=str(side), AL_OVERLAY_SMOKE_S=str(SMOKE_S),
               AL_OVERLAY_TOGGLE="Alt+Shift+F9", AL_EVAL_HOTKEY="Alt+Shift+F10", **extra)
    env.pop("ELECTRON_RUN_AS_NODE", None)
    env.pop("NODE_OPTIONS", None)  # decision 0061: the shell quits on it
    env.pop("AL_DEV", None)
    return env


RESOLVE_JS = """
const Home = require(process.argv[1]);
const h = Home.resolve(process.argv[2], process.env);
const out = Object.assign({}, h, {profile: Home.profileDir(h, process.env),
                                  logs: Home.logDir(h, process.env)});
process.stdout.write(JSON.stringify(out));
"""
LIVE_RUNTIME = ROOT / "ops" / "runtime"
LIVE_CONFIG = ROOT / "config"


def _client_paths(env):
    """Every runtime path the Electron client resolves under env, through
    app/client/home.js itself (main.js's runtimeDir is the token file's
    folder; overlay-state.json, hotkeys.json, client-exit.json, zoom and
    client.alive go there)."""
    import shutil
    node = shutil.which("node")
    if node is None:
        pytest.skip("node not installed")
    env = {k: v for k, v in env.items() if k.upper() not in ("NODE_OPTIONS", "ELECTRON_RUN_AS_NODE")}
    out = subprocess.run([node, "-e", RESOLVE_JS, str(ROOT / "app" / "client" / "home.js"),
                          str(ROOT / "app")], env=env, capture_output=True, text=True,
                         timeout=60)
    assert out.returncode == 0, out.stderr
    doc = json.loads(out.stdout)
    keys = ("dataDir", "tokenFile", "localConfig", "displaysFile", "cacheDir", "profile", "logs")
    got = {k: Path(doc[k]) for k in keys if doc.get(k)}
    got["runtimeDir"] = Path(doc["tokenFile"]).parent
    return got


def _inside(p, base):
    try:
        Path(p).resolve().relative_to(Path(base).resolve())
        return True
    except ValueError:
        return False


@pytest.mark.parametrize("shape", ["overlay", "client"])
def test_smoke_env_resolves_no_file_to_the_live_runtime(tmp_path, shape, monkeypatch):
    """OVL-SMOKE-RUNTIME-ISOLATION (research 0077 S6, BUDGET-LOG-B10-B12):
    the daily smoke's client wrote overlay-state.json, hotkeys.json,
    displays.json and client-exit.json into the checkout's live ops/runtime,
    so its short-window samples reached the real budget log. Every shape's
    env now resolves every client and core runtime path into tmp."""
    side = tmp_path / "sidecar"
    extra = {}
    if shape == "client":
        extra = {"AL_HOME": str(tmp_path / "home"), "AL_PORT": "8970"}
    env = _smoke_env(side, **extra)
    got = _client_paths(env)
    assert got["runtimeDir"] == got["dataDir"]
    for name, p in got.items():
        assert _inside(p, tmp_path), (name, str(p))
        assert not _inside(p, LIVE_RUNTIME), (name, str(p))
        assert not _inside(p, LIVE_CONFIG), (name, str(p))
    # the Python side (any core or tool child of the client) agrees
    from server.al import paths
    for k in ("AL_HOME", "AL_RUNTIME_DIR", "AL_SIDECAR_ROOT"):
        monkeypatch.setenv(k, env[k])
    py = paths.all_runtime_paths(env)
    for name, p in py.items():
        if name == "repo" or not isinstance(p, Path):
            continue
        assert not _inside(p, LIVE_RUNTIME), (name, str(p))
    assert _inside(paths.runtime_dir(), tmp_path)
    assert _inside(paths.token_file(), tmp_path)


def _run_smoke(exe, args, env):
    """Start Electron with args, sample its tree until IDLE_TO_S, wait for its
    own SMOKE_S quit. {"rc", "procs", "peak", "peak_private", "share",
    "seen"}: the peak process count, summed working set and summed private
    bytes, and the CPU share of one core between IDLE_FROM_S and the last
    sample."""
    proc = subprocess.Popen([str(exe), *args], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        t0 = time.monotonic()
        peak, peak_priv, procs, first, last = 0, 0, 0, None, None
        while time.monotonic() - t0 < IDLE_TO_S:
            rows = _sample(proc.pid)
            el = time.monotonic() - t0
            if rows:
                peak = max(peak, sum(r[1] for r in rows))
                peak_priv = max(peak_priv, sum(r[3] for r in rows))
                procs = max(procs, len(rows))
                cpu = sum(r[2] for r in rows)
                if el >= IDLE_FROM_S and first is None:
                    first = (el, cpu, {r[0] for r in rows})
                if first is not None:
                    last = (el, cpu, {r[0] for r in rows})
            assert proc.poll() is None, f"Electron exited early rc={proc.returncode}"
            time.sleep(0.5)
        rc = proc.wait(timeout=SMOKE_S + 20)
    finally:
        if proc.poll() is None:
            proc.kill()
    assert first and last and last[0] > first[0], "no Electron process seen"
    share = (last[1] - first[1]) / 1e7 / (last[0] - first[0])
    return {"rc": rc, "procs": procs, "peak": peak, "peak_private": peak_priv,
            "share": share, "seen": len(last[2])}


def test_live_shapes_use_the_budget_log_limits():
    """The two live shapes read B10 / B11 from server/al/budgetlog.py, the
    one table the budget log checker uses (no second copy to drift)."""
    assert MAX_PROCS == B10["processes"] == 2 and B11["processes"] == 3
    assert B10["private_mb"] == 120.0 and B11["ws_mb"] == 384.0
    assert RAM_BUDGET < 250 * MB  # decision 0002's overlay ceiling


@pytest.mark.slow
@LIVE_SMOKE
def test_live_overlay_smoke_within_budget(tmp_path):
    """Shape 1, overlay alone (B10 process count and private bytes; the
    decision 0002 working set; idle CPU)."""
    exe = _electron()
    if exe is None:
        pytest.skip("Electron not installed (npm ci --prefix app)")
    got = _run_smoke(exe, [str(ROOT / "app")], _smoke_env(tmp_path / "sidecar"))
    print(f"overlay smoke: {got['seen']} processes, peak summed working set "
          f"{got['peak'] / MB:.1f} MB, private {got['peak_private'] / MB:.1f} MB, "
          f"idle CPU {got['share'] * 100:.3f} percent of one core")
    assert got["rc"] == 0
    assert got["procs"] <= MAX_PROCS, f"{got['procs']} Electron processes"
    assert got["peak"] < RAM_BUDGET, f"summed working set {got['peak'] / MB:.1f} MB"
    assert got["peak_private"] < B10["private_mb"] * MB, (
        f"summed private {got['peak_private'] / MB:.1f} MB")
    assert got["share"] < CPU_BUDGET * fleet_test_guard.load_factor(), (
        f"{got['share'] * 100:.2f} percent")


@pytest.fixture
def test_core(tmp_path):
    """A real core and HTTP server on a leased test port with a tmp runtime,
    an empty log and a tmp AL_HOME whose data/token is this core's token."""
    import secrets
    import threading

    from server.al import hello
    from server.al.core import Core
    from server.al.http import serve
    from tc_live_util import lease_port

    rt = tmp_path / "rt"
    rt.mkdir()
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    home = tmp_path / "home"
    (home / "data").mkdir(parents=True)
    token = secrets.token_hex(24)
    (home / "data" / "token").write_text(token, encoding="ascii")
    (home / "data" / "local.json").write_text("{}", encoding="ascii")
    core = Core(runtime=rt, log_path=str(log), tail=False, config_path=rt / "local.json")
    port, release = lease_port()
    server = serve(core, token, port=port, web_root=ROOT / "web",
                   tokens_css=ROOT / "ops" / "fleet_kit" / "tokens.css")
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05},
                     daemon=True).start()
    try:
        # the client starts run.ps1 only when the core does not answer the
        # hello check: prove it does before the client starts
        assert hello.verify(port, token), "the test core did not answer the hello check"
        yield {"port": port, "home": home}
    finally:
        server.stop()
        release()
        core.close()


@pytest.mark.slow
@LIVE_SMOKE
def test_live_client_smoke_within_budget(tmp_path, test_core):
    """Shape 2, the client with the companion window open (B11): overlay
    window, companion window on the test core's dashboard, tray."""
    exe = _electron()
    if exe is None:
        pytest.skip("Electron not installed (npm ci --prefix app)")
    side = tmp_path / "sidecar"
    env = _smoke_env(side, AL_HOME=str(test_core["home"]), AL_PORT=str(test_core["port"]))
    got = _run_smoke(exe, [str(ROOT / "app"), "--client"], env)
    print(f"client smoke: {got['seen']} processes, peak summed working set "
          f"{got['peak'] / MB:.1f} MB, private {got['peak_private'] / MB:.1f} MB")
    logs = "".join(p.read_text(encoding="utf-8", errors="replace")
                   for p in sorted((side / "Logs").glob("overlay*.log")))
    assert "run.ps1 started" not in logs, "the client tried to start a core"
    assert "client: dashboard shown" in logs, "the companion never showed the dashboard"
    assert got["rc"] == 0
    assert got["procs"] <= B11["processes"], f"{got['procs']} Electron processes"
    assert got["peak"] < B11["ws_mb"] * MB, f"summed working set {got['peak'] / MB:.1f} MB"


# B10-CLIENT-GROWTH (research 0077, decision 0002 amendment 2026-12-20): the
# client after its companion was opened and closed (app/parts/50-smoke-close.js
# closes it as its X does, to the tray) must hold B10 again. The renderer of
# the closed window has to go and the browser process has to give back what
# the companion's session held.
CLOSE_SMOKE_S = 24  # under the 30 s slow-test ceiling (TEST-SLOW-BUDGET)
CLOSE_AT_S = 10  # the dashboard shows within the 14 s of shape 2
SETTLE_S = 6  # the closed renderer's exit and the browser's trim
CLOSED_FROM_S, CLOSED_TO_S = CLOSE_AT_S + SETTLE_S, CLOSE_SMOKE_S - 2


def _closed_window(rows_by_t):
    """From [(t, rows)] the samples at or after CLOSED_FROM_S: (peak process
    count, peak summed working set, peak summed private, peak single-process
    working set, peak single-process private) or None when there are none."""
    after = [rows for t, rows in rows_by_t if CLOSED_FROM_S <= t and rows]
    if not after:
        return None
    return (max(len(r) for r in after),
            max(sum(x[1] for x in r) for r in after),
            max(sum(x[3] for x in r) for r in after),
            max(max(x[1] for x in r) for r in after),
            max(max(x[3] for x in r) for r in after))


def test_closed_window_reads_only_the_samples_after_the_close():
    rows_open = [(1, 400 * MB, 0, 150 * MB), (2, 150 * MB, 0, 60 * MB), (3, 90 * MB, 0, 50 * MB)]
    rows_closed = [(1, 120 * MB, 0, 70 * MB), (2, 60 * MB, 0, 35 * MB)]
    got = _closed_window([(5, rows_open), (CLOSED_FROM_S, rows_closed),
                          (CLOSED_FROM_S + 1, rows_closed), (CLOSED_FROM_S + 2, [])])
    assert got == (2, 180 * MB, 105 * MB, 120 * MB, 70 * MB)
    assert _closed_window([(5, rows_open)]) is None
    assert CLOSE_AT_S < CLOSED_FROM_S < CLOSED_TO_S < CLOSE_SMOKE_S


@pytest.mark.slow
@LIVE_SMOKE
def test_live_client_companion_closed_holds_b10(tmp_path, test_core):
    """Shape 3, B10-CLIENT-GROWTH: the client opens the companion on the test
    core's dashboard, closes it to the tray at CLOSE_AT_S, and from
    CLOSED_FROM_S holds B10 (processes, working set, private bytes)."""
    exe = _electron()
    if exe is None:
        pytest.skip("Electron not installed (npm ci --prefix app)")
    side = tmp_path / "sidecar"
    env = _smoke_env(side, AL_HOME=str(test_core["home"]), AL_PORT=str(test_core["port"]),
                     AL_OVERLAY_SMOKE_CLOSE_S=str(CLOSE_AT_S))
    env["AL_OVERLAY_SMOKE_S"] = str(CLOSE_SMOKE_S)
    proc = subprocess.Popen([str(exe), str(ROOT / "app"), "--client"], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    samples, open_peak = [], 0
    try:
        t0 = time.monotonic()
        while time.monotonic() - t0 < CLOSED_TO_S:
            rows = _sample(proc.pid)
            t = time.monotonic() - t0
            samples.append((t, rows))
            if t < CLOSE_AT_S and rows:
                open_peak = max(open_peak, sum(r[1] for r in rows))
            assert proc.poll() is None, f"Electron exited early rc={proc.returncode}"
            time.sleep(0.5)
        rc = proc.wait(timeout=CLOSE_SMOKE_S + 20)
    finally:
        if proc.poll() is None:
            proc.kill()
    got = _closed_window(samples)
    assert got is not None, "no Electron process seen after the close"
    procs, ws, priv, ws_one, priv_one = got
    print(f"companion-closed smoke: open peak {open_peak / MB:.1f} MB; after the close "
          f"{procs} processes, working set {ws / MB:.1f} MB, private {priv / MB:.1f} MB, "
          f"largest process {ws_one / MB:.1f} MB / {priv_one / MB:.1f} MB private")
    logs = "".join(p.read_text(encoding="utf-8", errors="replace")
                   for p in sorted((side / "Logs").glob("overlay*.log")))
    assert "run.ps1 started" not in logs, "the client tried to start a core"
    assert "client: dashboard shown" in logs, "the companion never showed the dashboard"
    assert "smoke: companion closed" in logs, "the companion was never closed"
    assert rc == 0
    assert procs <= B10["processes"], f"{procs} Electron processes after the close"
    assert ws < B10["ws_mb"] * MB, f"summed working set {ws / MB:.1f} MB after the close"
    assert priv < B10["private_mb"] * MB, f"summed private {priv / MB:.1f} MB after the close"
