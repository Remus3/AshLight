"""The browser driver and the size rules of the Play fit harness
(tests/test_play_fit.py), shared with the layout clip test."""

import json
import os
import queue
import shutil
import subprocess
import threading
from pathlib import Path

from ci_timing import ci_scale

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "app" / "test" / "cdp" / "play_fit.mjs"
COCKPIT = ((1280, 760), (1920, 950), (1264, 821), (1024, 700), (1920, 875))
SLACK_MIN = {1: 2, 1.25: 3}           # G4
I_SLACK_MIN = {"full": 16, "compact": 6}


def size_class(w, h):
    """(class, s) by the scale rule of plan 03 3.1 at a 16 px default."""
    steps = [s for s in (1, 1.25, 1.5, 2) if w >= 1024 * s and h >= 700 * s]
    if not steps:
        return "flow", 1
    s = max(steps)
    return ("full" if w >= 1200 * s and h >= 760 * s else "compact"), s


def size_key(w, h):
    return f"{w}x{h}"


def parse_key(key):
    w, h = key.split("x")
    return int(w), int(h)


_BROWSERS = (r"Google\Chrome\Application\chrome.exe",
             r"Microsoft\Edge\Application\msedge.exe")


def find_browser():
    """A private copy of the dashboard console test's browser finder."""
    env = os.environ.get("AL_CHROME", "").strip().strip('"')
    if env and Path(env).is_file():
        return env
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(var)
        for rel in _BROWSERS if base else ():
            p = Path(base) / rel
            if p.is_file():
                return str(p)
    for name in ("chrome", "google-chrome", "chromium", "msedge"):
        hit = shutil.which(name)
        if hit:
            return hit
    return None


class Driver:
    """The play_fit.mjs process: one JSON command in, one JSON line out."""

    def __init__(self, node, browser, profile):
        self.proc = subprocess.Popen(
            [node, str(SCRIPT), browser, str(profile)], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
        self.lines = queue.Queue()
        self.err = []
        threading.Thread(target=self._pump, args=(self.proc.stdout, self.lines.put),
                         daemon=True).start()
        threading.Thread(target=self._pump, args=(self.proc.stderr, self.err.append),
                         daemon=True).start()
        self._read(ci_scale(60))

    @staticmethod
    def _pump(stream, put):
        for line in stream:
            put(line)

    def _read(self, timeout):
        try:
            line = self.lines.get(timeout=timeout)
        except queue.Empty:
            raise RuntimeError(f"play_fit.mjs gave no answer in {timeout} s; "
                               f"stderr: {''.join(self.err)[-1500:]}") from None
        doc = json.loads(line)
        if "error" in doc:
            raise RuntimeError(f"play_fit.mjs: {doc['error']}")
        return doc

    def call(self, cmd, timeout=90):
        self.proc.stdin.write(json.dumps(cmd) + "\n")
        self.proc.stdin.flush()
        return self._read(ci_scale(timeout))  # decision 0080: 3x under AL_CI=1

    def close(self):
        try:
            if self.proc.poll() is None:
                self.proc.stdin.write(json.dumps({"cmd": "quit"}) + "\n")
                self.proc.stdin.flush()
                self.proc.wait(timeout=15)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            self.proc.kill()
            self.proc.wait(timeout=15)
