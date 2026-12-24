#!/usr/bin/env python3
"""AshLight screenshots from a demo core (AUTO-15, F-147).

    shots.py check  [--fixture DIR] [--out DIR]
    shots.py render [--fixture DIR] [--out DIR]
    shots.py hash   [--fixture DIR]

check compares the input hash recorded in <out>/manifest.json with the hash
of today's UI sources and demo fixture. It reads files only: no browser, no
process, no socket. Exit 0 = fresh, 1 = stale or no manifest.

render starts its OWN demo core (`python -m server.al --demo <fixture>`,
decision 0049) on the first free port of ports.DEMO_BLOCK
(server.al.demo.pick_port; never the core port or the dev port), waits until
the core has read the fixture's Client.txt, and saves the shots of SHOTS, one
browser and one page load per batch (batches), all within RENDER_S, through
the one capture helper app/test/cdp/capture.mjs (headless browser, software
rendering, below-normal priority, no window). It then writes
<out>/manifest.json. Exit 0 = rendered, 2 = refused (nothing captured),
3 = a start, wait or capture failed.

render refuses any core it did not start: it takes no port or URL from
outside; the URL line must come from its own child process and name the port
it chose; the listener must pass the hello proof (decision 0054) for the
child's token; /api/health must name that port; the tailed log must be the
fixture's Client.txt. capture.mjs repeats its own checks before the browser
starts. Nothing here touches the live core, the live runtime folder,
config/local.json or the live Client.txt, and no web request is made (a demo
core has web data off).

The manifest holds no time and no image bytes, so two renders of the same
inputs give the same manifest. Defaults: --fixture tests/fixtures/demo,
--out docs/shots. Scratch files (browser profiles) go under the sidecar Temp
folder. Standard library only.
"""

import argparse
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = 1
MANIFEST = "manifest.json"
DEFAULT_FIXTURE = Path("tests") / "fixtures" / "demo"
DEFAULT_OUT = Path("docs") / "shots"
HELPER = Path("app") / "test" / "cdp" / "capture.mjs"

# The UI sources whose change makes the images stale (folders are walked).
UI_SOURCES = ("web", "app/overlay", "app/shared", "ops/fleet_kit/tokens.css",
              "app/test/cdp/capture.mjs", "tools/shots.py")

# The shot plan (TEST-SHOTS-TABS): every dashboard tab, through
# capture.mjs --tab, in both schemes at both widths, and the overlay page,
# which the helper loads as the app file page app/overlay/index.html (the
# demo core passes the helper's checks through --core) on a plain dark or
# light ground. The overlay gets no port or token; the helper replays the
# demo core's state to it as one feed frame on a fixed shot clock
# (capture.mjs shotFrame), so it shows the live demo HUD.
# SHOTS-DASH-FIXED-CLOCK: a dashboard shot keeps its own feed to the demo
# core, and the helper passes each state answer through the same shotFrame
# (the fixture's lines are days old, so without it the shot shows the
# quiet-log banner); render needs the helper's "frames" count above 0.
# PENDING names shots the helper cannot render yet: none.
SIZES = ((1440, 900), (360, 800))
SCHEMES = ("dark", "light")
TABS = ("play", "build", "run", "settings")
OVERLAY_PAGE = "app/overlay/index.html"
OVERLAY_SIZE = (1440, 900)
SHOTS = tuple({"file": f"{tab}-{scheme}-{w}.png", "page": "/", "tab": tab,
               "scheme": scheme, "width": w, "height": h}
              for tab in TABS for scheme in SCHEMES for (w, h) in SIZES) + tuple(
    {"file": f"overlay-{scheme}-{OVERLAY_SIZE[0]}.png", "page": OVERLAY_PAGE,
     "ground": "plain", "scheme": scheme, "width": OVERLAY_SIZE[0],
     "height": OVERLAY_SIZE[1]}
    for scheme in SCHEMES)
PENDING = ()
# SHOTS-LIGHT-THEME: a dashboard shot sets the demo core's Theme choice to
# its scheme first (set_theme), since the emulated scheme alone keeps the
# dark default (decision 0075).
THEME_PATH = "/api/theme"
THEMES = ("dark", "light")

URL_RE = re.compile(r"http://127\.0\.0\.1:(\d+)/#token=([0-9A-Za-z_\-]+)")
SCRATCH_RE = re.compile(r"^demo mode: fixture .+; scratch (.+)$")
BROWSERS = (r"Google\Chrome\Application\chrome.exe",
            r"Microsoft\Edge\Application\msedge.exe")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BELOW_NORMAL = 0x00004000 if os.name == "nt" else 0  # BELOW_NORMAL_PRIORITY_CLASS
FLAGS = NO_WINDOW | BELOW_NORMAL
START_S = 60.0
LOAD_S = 30.0
STOP_S = 20.0
CAPTURE_S = 90.0
# SHOTS-TEST-GUARD: one deadline for a whole render, below pytest's 120 s
# hang guard, so a stalled capture fails by name and stops its core and
# browser. The core's start (at most START_S) and its log read (at most
# LOAD_S) count too: each wait ends at its own limit or at this deadline.
RENDER_S = 80.0
KILL_GRACE_S = 5.0  # the helper ends itself first; then render kills its tree
CI_FACTOR = 3  # decision 0080: a wait on a shared runner, under AL_CI=1 only
REFUSED, FAILED = 2, 3


def capture_s():
    """The bound on one helper run: CAPTURE_S, 3x under AL_CI=1, so the
    helper's own watchdog (capture.mjs: 60 s, 180 s in CI) always ends
    first and names the reason (TEST-SHOTS-CI-FLAKE)."""
    return CAPTURE_S * (CI_FACTOR if os.environ.get("AL_CI", "").strip() == "1" else 1)


class Refused(Exception):
    """render will not capture: the target is not its own demo core."""


class Failed(Exception):
    """a start, wait or capture failed."""


# ------------------------------------------------------------------ hashing

def _rel(path, root):
    return path.relative_to(root).as_posix()


def source_files(root):
    """Sorted (relpath, Path) of every UI source file that exists."""
    root = Path(root)
    out = {}
    for item in UI_SOURCES:
        p = root / item
        if p.is_file():
            out[_rel(p, root)] = p
        elif p.is_dir():
            for f in p.rglob("*"):
                if f.is_file() and "__pycache__" not in f.parts:
                    out[_rel(f, root)] = f
    return sorted(out.items())


def fixture_files(fixture):
    fixture = Path(fixture)
    if not fixture.is_dir():
        return []
    return sorted(("fixture/" + _rel(f, fixture), f)
                  for f in fixture.rglob("*") if f.is_file())


def inputs_hash(root, fixture):
    """(sha256 hex, number of files) over the UI sources and the fixture:
    each file's relative path and content hash, in sorted order."""
    h = hashlib.sha256()
    files = source_files(root) + fixture_files(fixture)
    for rel, path in files:
        h.update(rel.encode("utf-8") + b"\0"
                 + hashlib.sha256(path.read_bytes()).hexdigest().encode("ascii") + b"\n")
    return h.hexdigest(), len(files)


def fixture_label(root, fixture):
    """The fixture as a repo-relative path, else its folder name only (a
    tracked manifest never holds a machine path)."""
    try:
        return Path(fixture).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return Path(fixture).name


def manifest(root, fixture):
    digest, count = inputs_hash(root, fixture)
    return {"schema": SCHEMA, "tool": "tools/shots.py", "inputs": digest,
            "files": count, "fixture": fixture_label(root, fixture),
            "shots": [dict(s) for s in SHOTS], "pending": [dict(p) for p in PENDING]}


def manifest_text(doc):
    return json.dumps(doc, indent=1, sort_keys=True) + "\n"


def check(root, fixture, out):
    """(exit code, message): 0 when the manifest's input hash is today's."""
    path = Path(out) / MANIFEST
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return 1, "shots: stale (no manifest yet; run tools/shots.py render)"
    except (OSError, ValueError) as exc:
        return 1, f"shots: stale (manifest unreadable: {type(exc).__name__})"
    digest, _ = inputs_hash(root, fixture)
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        return 1, "shots: stale (manifest schema changed; run tools/shots.py render)"
    if doc.get("inputs") != digest:
        return 1, "shots: stale (UI sources or fixture changed; run tools/shots.py render)"
    return 0, f"shots: fresh ({digest[:12]})"


# ------------------------------------------------------------------ tools

def find_node():
    env = os.environ.get("AL_NODE", "").strip().strip('"')
    if env and Path(env).is_file():
        return env
    return shutil.which("node")


def find_browser():
    env = os.environ.get("AL_CHROME", "").strip().strip('"')
    if env and Path(env).is_file():
        return env
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(var)
        for rel in BROWSERS if base else ():
            p = Path(base) / rel
            if p.is_file():
                return str(p)
    for name in ("chrome", "google-chrome", "chromium", "msedge"):
        hit = shutil.which(name)
        if hit:
            return hit
    return None


def _al():
    """server.al modules, imported only by render (check stays file-only)."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from server.al import demo, hello, paths, ports
    return demo, hello, paths, ports


# ------------------------------------------------------------------ demo core

def child_env():
    """The environment of the demo child: no live runtime or port override
    (demo.prepare sets its own runtime, sidecar and config), no bytecode."""
    _, _, paths, ports = _al()
    env = {k: v for k, v in os.environ.items()
           if k not in (paths.RUNTIME_ENV, ports.PORT_ENV)}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUNBUFFERED"] = "1"
    return env


class DemoChild:
    """This tool's own `python -m server.al --demo <fixture> --port <port>`."""

    def __init__(self, root, fixture, port):
        self.port_asked = port
        self.port = self.token = self.scratch = None
        self.lines = []
        self._q = queue.Queue()
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "server.al", "--demo", str(fixture), "--port", str(port)],
            cwd=str(root), env=child_env(), stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace", creationflags=FLAGS)
        threading.Thread(target=self._read, daemon=True).start()
        deadline = time.monotonic() + START_S
        while (self.port is None or self.scratch is None) and time.monotonic() < deadline:
            try:
                line = self._q.get(timeout=0.5)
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
        if self.port is None or self.scratch is None:
            self.stop()
            tail = " | ".join(self.lines[-5:])
            raise Failed(f"the demo core did not start (exit {self.proc.poll()}): {tail}")

    def _read(self):
        for line in self.proc.stdout:
            self.lines.append(line.rstrip("\n"))
            self._q.put(line)

    def alive(self):
        return self.proc.poll() is None

    def get(self, path, body=None):
        """GET path, or POST body (a dict, as JSON) when body is given."""
        _, _, _, ports = _al()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        headers = {"X-AL-Token": self.token}
        data = None
        if body is not None:
            data = json.dumps(body).encode("ascii")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(f"http://{ports.LOOPBACK}:{self.port}{path}",
                                     data=data, headers=headers)
        with opener.open(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def post(self, path, body):
        return self.get(path, body)

    def stop(self):
        """A clean stop through the scratch stop.request, else a kill."""
        if self.proc.poll() is not None:
            return self.proc.returncode
        if self.scratch is not None:
            try:
                (self.scratch / "runtime" / "stop.request").write_text("stop\n",
                                                                         encoding="ascii")
            except OSError:
                pass
        try:
            return self.proc.wait(STOP_S if self.scratch is not None else 0.1)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            return self.proc.wait(STOP_S)


def _inside(path, folder):
    try:
        Path(os.path.abspath(path)).resolve().relative_to(Path(folder).resolve())
        return True
    except (ValueError, OSError):
        return False


def verify_own(child, port, fixture):
    """Refused unless the core on port is this tool's child: same port as
    asked, still running, the hello proof for its token, health on that
    port, and the fixture's Client.txt as its log."""
    _, hello, _, ports = _al()
    if child.port != port or child.port_asked != port:
        raise Refused(f"the core answered on port {child.port}, not the port {port} "
                      "this run chose; not its own core")
    if port in (ports.AL_PORT, ports.AL_DEV_PORT) or port not in ports.block_range(
            ports.DEMO_BLOCK):
        raise Refused(f"port {port} is not a demo block port")
    if not child.alive():
        raise Refused("the demo core this run started has exited")
    if not hello.verify(port, child.token):
        raise Refused("the listener failed the hello proof for this run's token")
    health = child.get("/api/health")
    if not isinstance(health, dict) or health.get("port") != port:
        raise Refused("the listener is not an AshLight core on the chosen port")
    log = ((child.get("/api/state") or {}).get("tailer") or {}).get("path")
    if not log or not _inside(log, fixture) or Path(log).name != "Client.txt":
        raise Refused("the core does not read the fixture's Client.txt")


def wait_loaded(child, timeout=LOAD_S):
    """Wait until the core tails the fixture log and its resume scan (the
    fixture session) has been read."""
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        if not child.alive():
            break
        try:
            tl = (child.get("/api/state") or {}).get("tailer") or {}
            last = tl
            # reading the fixture log and its start-up resume scan is done
            if tl.get("reading") and tl.get("path") and isinstance(tl.get("resume"), dict):
                return tl
        except (OSError, ValueError) as exc:
            last = type(exc).__name__
        time.sleep(0.25)
    raise Failed(f"the demo core never read the fixture session (last {last!r})")


# ------------------------------------------------------------------ capture

def overlay_url(root):
    """The file URL of the overlay page under root's app folder."""
    return (Path(root) / OVERLAY_PAGE).resolve().as_uri()


def batches(shots=SHOTS):
    """The shots by what one browser and one page load can take: a dashboard
    scheme's tabs and sizes together, each overlay shot alone. A page load
    opens about 75 one-request connections, and a runner short of loopback
    sockets can lose one of them (decision 0080)."""
    out = {}
    for shot in shots:
        key = (shot["scheme"], shot["file"] if shot["page"] == OVERLAY_PAGE else "")
        out.setdefault(key, []).append(shot)
    return list(out.values())


def capture_cmd(node, root, browser, profile, url, out_png, shot, also=()):
    """The helper command for one shot, and with also ((out_png, shot), ...)
    for more shots of the same loaded dashboard page. url is the demo core
    page; an overlay shot opens the overlay file page and hands url to
    --core. The browser flags are capture.mjs's own frozen headless set; nothing here
    adds or changes one."""
    page = overlay_url(root) if shot["page"] == OVERLAY_PAGE else url
    cmd = [node, str(Path(root) / HELPER), browser, str(profile), page, str(out_png),
           f"--width={shot['width']}", f"--height={shot['height']}",
           f"--scheme={shot['scheme']}"]
    if shot["page"] == OVERLAY_PAGE:
        cmd.append(f"--core={url}")
    else:
        cmd.append(f"--tab={shot['tab']}")
        cmd += [f"--also={s['tab']},{s['width']}x{s['height']},{png}" for png, s in also]
    return cmd


def kill_tree(proc):
    """End a helper and the browser it started."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                       capture_output=True, timeout=10, creationflags=FLAGS)
    proc.kill()


def run_capture(cmd, root, left_s=None):
    """Run one helper command hidden, at below-normal priority: (rc, last
    JSON line as a dict). left_s shortens the helper's own watchdog, which
    stops its browser; a helper that outlives it is killed with its tree."""
    limit = capture_s()
    if left_s is not None and left_s < limit:
        cmd = [*cmd, f"--deadline-ms={max(1, int(left_s * 1000))}"]
        limit = left_s + KILL_GRACE_S
    p = subprocess.Popen(cmd, cwd=str(root), stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                         errors="replace", stdin=subprocess.DEVNULL, creationflags=FLAGS)
    try:
        text, _ = p.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        kill_tree(p)
        p.communicate()
        raise Failed(f"the capture helper was still running after {limit:.0f} s") from None
    lines = [ln for ln in (text or "").splitlines() if ln.strip()]
    try:
        doc = json.loads(lines[-1]) if lines else {}
    except ValueError:
        doc = {"error": lines[-1][:200]}
    return p.returncode, doc


def set_theme(child, scheme):
    """SHOTS-LIGHT-THEME: the dashboard is dark by default (decision 0075),
    so the emulated scheme alone leaves a light shot dark. Store the shot's
    scheme as the demo core's own Theme choice (POST /api/theme; a demo
    core keeps its config in its scratch folder, decision 0049) and read it
    back; the page reads that choice when it wires (web/theme.js)."""
    want = scheme if scheme in THEMES else "dark"
    doc = child.post(THEME_PATH, {"theme": want})
    if not isinstance(doc, dict) or doc.get("theme") != want:
        raise Failed(f"the demo core did not take the {want} theme: {doc!r}")
    back = child.get(THEME_PATH)
    if not isinstance(back, dict) or back.get("theme") != want:
        raise Failed(f"the demo core's theme reads {back!r}, not {want}")
    return want


def _replayed(doc):
    """True when a dashboard capture says its state frames went through the
    shot clock (capture.mjs dashReplayScript: "frames" a positive int). The
    count is the loaded page's, not the shot's: for a later shot of one page
    it proves that the page still shows state from the shot clock, not that
    a new frame came. The core sends a state frame only when the state
    changed (its 15 s heartbeat is otherwise a keep-alive event with no
    state), so a wait for a new one might never end."""
    n = doc.get("frames")
    return isinstance(n, int) and not isinstance(n, bool) and n > 0


def render(root=ROOT, fixture=None, out=None, *, start=DemoChild, capture=run_capture,
           pick_port=None, node=None, browser=None, say=print):
    """Render every shot of SHOTS from this run's own demo core into out and
    write the manifest. Returns the exit code."""
    root = Path(root)
    fixture = Path(fixture) if fixture else root / DEFAULT_FIXTURE
    out = Path(out) if out else root / DEFAULT_OUT
    demo, _, paths, _ = _al()
    try:
        fixture, _ = demo.check_fixture(fixture)  # no process before this holds
    except demo.DemoError as exc:
        say(f"shots: refused: {exc}")
        return REFUSED
    node = node or find_node()
    browser = browser or find_browser()
    if not node or not browser:
        say("shots: failed: " + ("node" if not node else "a Chrome or Edge browser")
            + " was not found")
        return FAILED
    try:
        port = (pick_port or demo.pick_port)()
    except demo.DemoError as exc:
        say(f"shots: failed: {exc}")
        return FAILED
    child = None
    deadline = time.monotonic() + RENDER_S
    try:
        child = start(root, fixture, port)
        verify_own(child, port, fixture)
        wait_loaded(child, min(LOAD_S, deadline - time.monotonic()))
        verify_own(child, port, fixture)
        temp = paths.sidecar_dir("Temp")
        temp.mkdir(parents=True, exist_ok=True)
        scratch = Path(tempfile.mkdtemp(prefix="shots-", dir=str(temp)))
        out.mkdir(parents=True, exist_ok=True)
        url = f"http://127.0.0.1:{port}/#token={child.token}"
        theme = None
        for i, batch in enumerate(batches()):
            if not child.alive():
                raise Refused("the demo core this run started has exited")
            shot, also = batch[0], batch[1:]
            names = shot["file"] + (f" and {len(also)} more" if also else "")
            if shot["page"] != OVERLAY_PAGE and shot["scheme"] != theme:
                theme = set_theme(child, shot["scheme"])
            left = deadline - time.monotonic()
            if left <= 0:
                raise Failed(f"no time left for {names}: over {RENDER_S:.0f} s")
            cmd = capture_cmd(node, root, browser, scratch / f"profile-{i}", url,
                              out / shot["file"], shot, [(out / s["file"], s) for s in also])
            try:
                rc, doc = capture(cmd, root, left)
            except Failed as exc:
                raise Failed(f"capture of {names}: {exc}") from None
            if rc == REFUSED or "refused" in doc:
                raise Refused(f"capture.mjs refused {names}: {doc.get('refused')}")
            if rc != 0 or not doc.get("ok"):
                raise Failed(f"capture of {names} failed (exit {rc}): {doc}")
            done = doc.get("shots") if also else [doc]
            if not isinstance(done, list) or len(done) != len(batch):
                raise Failed(f"capture of {names} did not report every shot: {doc}")
            for shot, one in zip(batch, done):
                if shot["page"] != OVERLAY_PAGE and not _replayed(one):
                    raise Failed(f"capture of {shot['file']} replayed no state frame on "
                                 "the shot clock")
        text = manifest_text(manifest(root, fixture))
        tmp = out / (MANIFEST + ".tmp")
        tmp.write_bytes(text.encode("ascii"))
        os.replace(tmp, out / MANIFEST)
        say(f"shots: rendered {len(SHOTS)} shot(s); {len(PENDING)} pending")
        return 0
    except Refused as exc:
        say(f"shots: refused: {exc}")
        return REFUSED
    except (Failed, OSError, ValueError, subprocess.SubprocessError) as exc:
        say(f"shots: failed: {exc}")
        return FAILED
    finally:
        if child is not None:
            child.stop()


# ------------------------------------------------------------------ cli

def build_parser():
    p = argparse.ArgumentParser(prog="shots.py", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("check", "render", "hash"):
        s = sub.add_parser(name)
        s.add_argument("--fixture", default=None, help="demo fixture folder")
        if name != "hash":
            s.add_argument("--out", default=None, help="shots folder")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    fixture = Path(args.fixture) if args.fixture else ROOT / DEFAULT_FIXTURE
    if args.cmd == "hash":
        digest, count = inputs_hash(ROOT, fixture)
        print(f"{digest} {count}")
        return 0
    out = Path(args.out) if args.out else ROOT / DEFAULT_OUT
    if args.cmd == "check":
        rc, msg = check(ROOT, fixture, out)
        print(msg)
        return rc
    return render(ROOT, fixture, out)


if __name__ == "__main__":
    sys.exit(main())
