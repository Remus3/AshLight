"""CLIENT-QUIT-STOP-SCRIPT: a tray Quit really runs scripts/stop.ps1.

The client spawned stop.ps1 with detached true. Windows PowerShell started
that way has no console and exits 0 without running a line, so the stop left
no line in run.log and no error anywhere. Here a node process calls the real
app/client/launcher.js stopAll() on an isolated demo core (decision 0049) and
exits at once, as the client does; stop.ps1 has to outlive it and write its
run.log lines. Everything is under the test's tmp folder: the demo's scratch
runtime, a tmp sidecar, no Electron folder. The live core is never reached.
"""

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "tests"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from ci_timing import ci_scale  # noqa: E402
from demo_kit import DemoProcess  # noqa: E402
from server.al import paths  # noqa: E402

NODE = shutil.which("node")
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
QUIT_JS = """
const Launcher = require(process.argv[1]);
const home = JSON.parse(process.argv[2]);
const lines = [];
const pid = Launcher.stopAll(home, undefined, undefined, { log: (m) => lines.push(m) });
require("fs").writeSync(1, JSON.stringify({ pid: pid, lines: lines }));
process.exit(0);
"""


@pytest.mark.server
@pytest.mark.slow
@pytest.mark.skipif(sys.platform != "win32" or NODE is None,
                    reason="Windows PowerShell 5.1 and node")
def test_demo_quit_leaves_the_stop_script_lines(tmp_path):
    proc = DemoProcess(tmp_path / "sidecar")
    try:
        runtime = proc.scratch / "runtime"
        proc.wait_for(lambda: (runtime / "core.alive").is_file(), "heartbeat file")
        env = dict(os.environ)
        env[paths.RUNTIME_ENV] = str(runtime)
        env[paths.SIDECAR_ENV] = str(tmp_path / "AL")
        env["AL_ELECTRON_DIR"] = str(tmp_path / "no-electron")
        home = {"mode": "checkout", "root": str(ROOT), "home": None, "dataDir": str(runtime)}
        r = subprocess.run([NODE, "-e", QUIT_JS, str(ROOT / "app" / "client" / "launcher.js"),
                            json.dumps(home)], cwd=str(ROOT), env=env, capture_output=True,
                           text=True, timeout=ci_scale(60), creationflags=FLAGS)
        assert r.returncode == 0, r.stderr
        said = json.loads(r.stdout)
        assert said["lines"] == [] and said["pid"] > 0, said
        # the quitting process is gone; stop.ps1 goes on without it
        log = tmp_path / "AL" / "Logs" / "run.log"
        deadline = time.monotonic() + ci_scale(60)
        text = ""
        while time.monotonic() < deadline and "stop: supervisor" not in text:
            time.sleep(0.2)
            text = log.read_text(encoding="ascii") if log.is_file() else ""
        assert " stop start (pid " in text, text or "no run.log line from stop.ps1"
        assert "stop: core stopped cleanly" in text, text
        assert "stop: supervisor not running" in text, text
        assert proc.proc.wait(ci_scale(30)) == 0
    finally:
        proc.kill()
