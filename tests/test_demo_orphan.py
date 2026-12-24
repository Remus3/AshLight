"""DEMO-CORE-ORPHAN (decision 0049 amendment 2026-12-24): a demo core ends by
itself once the process that started it is gone, so a killed test or tool
leaves no core holding a port of the demo block. A normal core has no such
check (tests/test_core_crash_log.py runs its main loop to prove that)."""

import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "tests"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from ci_timing import ci_scale  # noqa: E402
from demo_kit import (  # noqa: E402
    FIXTURE, NO_WINDOW, SCRATCH_RE, START_S, STOP_S, URL_RE, child_env)
from server.al import demo, exitrecord  # noqa: E402
from server.al import keepalive as ka  # noqa: E402

pytestmark = pytest.mark.server

# The starter: like a test or tool, it holds the read end of the core's output
# pipe, so its death also breaks the core's stdout and stderr.
STARTER = """
import subprocess, sys
p = subprocess.Popen(sys.argv[1:], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                     errors="replace")
print("core pid", p.pid, flush=True)
for line in p.stdout:
    print(line, end="", flush=True)
"""


def _wait(check, seconds):
    deadline = time.monotonic() + ci_scale(seconds)
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(0.1)
    return bool(check())


def test_demo_core_ends_when_its_parent_is_killed(tmp_path):
    starter = subprocess.Popen(
        [sys.executable, "-c", STARTER, sys.executable, "-m", "server.al",
         "--demo", str(FIXTURE), "--port", "0"],
        cwd=str(ROOT), env=child_env(tmp_path / "sidecar"), stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    seen, lines = [], queue.Queue()

    def read():
        for line in starter.stdout:
            seen.append(line.rstrip("\n"))
            lines.put(line)

    threading.Thread(target=read, daemon=True).start()
    pid = port = scratch = None
    created = 0
    try:
        deadline = time.monotonic() + ci_scale(START_S)
        while None in (pid, port, scratch) and time.monotonic() < deadline:
            try:
                line = lines.get(timeout=0.5)
            except queue.Empty:
                if starter.poll() is not None:
                    break
                continue
            if line.startswith("core pid "):
                pid = int(line.split()[-1])
                created = ka.process_created(pid)
            m = URL_RE.search(line)
            if m:
                port = int(m.group(1))
            m = SCRATCH_RE.match(line.strip())
            if m:
                scratch = Path(m.group(1))
        assert None not in (pid, port, scratch), " | ".join(seen[-20:])
        runtime = scratch / "runtime"
        assert _wait((runtime / "core.alive").is_file, START_S), "no heartbeat"
        # several loop passes with the parent alive: the core stays up
        time.sleep(1.5)
        assert ka.pid_alive(pid) and not demo._port_free(port)

        starter.kill()
        starter.wait(STOP_S)
        assert _wait(lambda: not ka.pid_alive(pid), STOP_S), "the demo core kept running"
        assert _wait(lambda: demo._port_free(port), STOP_S), "the port is still held"
        # a clean exit: its record names the reason, token and heartbeat are gone
        rec = exitrecord.read(runtime)
        assert rec["pid"] == pid and rec["reason"] == exitrecord.STOP
        assert rec["detail"] == demo.PARENT_GONE
        assert not (runtime / "token").exists()
        assert not (runtime / "core.alive").exists()
    finally:
        if starter.poll() is None:
            starter.kill()
            starter.wait(STOP_S)
        if pid and ka.pid_alive(pid) and ka.process_created(pid) == created:
            ka.terminate_core(pid)


def test_parent_watch_follows_one_process():
    child = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE,
                             creationflags=NO_WINDOW)
    try:
        watch = demo.ParentWatch(ppid=child.pid, created=0)
        assert watch.watching and watch.gone() is False
    finally:
        child.kill()
        child.wait(STOP_S)
    if os.name == "nt":  # elsewhere a parent's death shows as a new getppid
        assert watch.gone() is True
        assert watch.gone() is True  # and stays so


@pytest.mark.skipif(os.name != "nt", reason="Windows process handles")
def test_parent_watch_when_the_parent_died_first():
    # this process stands in for one that took a dead parent's pid: it was
    # created after a core made at FILETIME 1, so it is not that core's parent
    assert demo.ParentWatch(ppid=os.getpid(), created=1).gone() is True
    assert demo.ParentWatch(ppid=os.getpid(), created=0).gone() is False
    # no process has this pid (Windows pids are multiples of four)
    assert demo.ParentWatch(ppid=0xFFFFFFFC).gone() is True


def test_parent_watch_default_is_the_real_parent():
    watch = demo.ParentWatch()
    assert watch.ppid == os.getppid() and watch.gone() is False
