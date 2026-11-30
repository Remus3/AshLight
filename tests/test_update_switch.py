"""REL-UPDATE-SWITCH (finding F-077, DEP-11): apply-staged, confirm and
rollback (server/al/install/switch.py and its three command modules).

A scratch home under a pytest tmp folder: version OLD active, NEW laid
out beside it with its own MANIFEST.json and runtime folders, and a staged
document for NEW. Every shell effect goes through FakeShell, the one
injected runner, with al_shell.ps1's "is it ours" rule on an in-memory
shell; no PowerShell, registry, shortcut or scheduled task is touched. No
request leaves the process (an autouse fixture fails any socket connect)
and no child process starts (subprocess.Popen and subprocess.run fail the
test). "A core of this home runs" is an injected callable, except where
the default reader is checked on this test process's own pid.
"""

import hashlib
import io
import json
import os
import socket
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server.al import keepalive as ka
from server.al import paths
from server.al.install import cli, switch, update
from server.al.install import home as homemod

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "server" / "al" / "install"
WHEN = datetime(2026, 11, 20, 12, 0, 0, tzinfo=timezone.utc)
OLD, NEW, NEWER = "1.2.3", "1.3.0", "1.4.0"
PY_OLD, PY_NEW, EL = "python-3.14.10", "python-3.14.11", "electron-45.3.3"


def _under(path, root):
    p = os.path.normcase(os.path.abspath(path)).rstrip("\\/")
    r = os.path.normcase(os.path.abspath(root)).rstrip("\\/")
    return p == r or p.startswith(r + os.sep)


class FakeShell:
    """The runner, with al_shell.ps1's rules on an in-memory shell."""

    def __init__(self, links=None, entry=None, task=None, fail=False):
        self.links = links if links is not None else {"Programs": None, "Desktop": None}
        self.entry = entry
        self.task = task
        self.fail = fail
        self.calls = 0

    def __call__(self, request):
        self.calls += 1
        if self.fail:
            from server.al.install import shell
            raise shell.ShellError("al_shell failed: stand-in")
        owner = request["owner_root"]
        want_link = {k: request["shortcut"][k]
                     for k in ("target", "arguments", "workdir", "icon")}
        states = []
        for name in ("Programs", "Desktop"):
            have = self.links.get(name)
            if have is not None and not _under(have["target"], owner):
                states.append("elsewhere")
            elif have == want_link:
                states.append("current")
            else:
                self.links[name] = dict(want_link)
                states.append("written")
        want_entry = dict(request["uninstall"])
        if self.entry == want_entry:
            entry_state = "current"
        else:
            self.entry = want_entry
            entry_state = "written"
        t = request["task"]
        if self.task is None:
            task_state = "absent"
        elif (self.task["execute"], self.task["arguments"], self.task["workdir"]) == \
                (t["execute"], t["arguments"], t["workdir"]):
            task_state = "current"
        else:
            self.task = dict(self.task, execute=t["execute"], arguments=t["arguments"],
                             workdir=t["workdir"])
            task_state = "written"
        return {"shortcuts": states, "uninstall_entry": entry_state,
                "logon_task": task_state}


@pytest.fixture(autouse=True)
def sealed(monkeypatch):
    """No socket connect and no child process in this file."""
    def no_connect(*_a, **_k):
        raise AssertionError("a test of the switch opened a socket")

    def no_child(*_a, **_k):
        raise AssertionError("a test of the switch started a process")
    monkeypatch.setattr(socket.socket, "connect", no_connect)
    monkeypatch.setattr(subprocess, "Popen", no_child)
    monkeypatch.setattr(subprocess, "run", no_child)
    for key in (paths.HOME_ENV, paths.SIDECAR_ENV, paths.RUNTIME_ENV):
        monkeypatch.delenv(key, raising=False)


def _payload(home, version):
    """A laid-out version folder with its own MANIFEST.json."""
    base = Path(home) / "app" / version
    files = {
        "scripts/al_shell.ps1": b"# al_shell\n",
        "scripts/uninstall.ps1": f"# uninstall {version}\n".encode("ascii"),
        "app/assets/icon.ico": b"icon\n",
        "app/main.js": b"'use strict';\n",
        "boot.py": b"# boot\n",
    }
    table = {}
    for rel, body in files.items():
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        table[rel] = {"sha256": hashlib.sha256(body).hexdigest(), "size": len(body)}
    (base / "MANIFEST.json").write_text(json.dumps({"files": table}) + "\n",
                                        encoding="ascii")
    return base


def _runtime(home, *names):
    for name in names:
        (Path(home) / "runtime" / name).mkdir(parents=True, exist_ok=True)


def _stage(home, version, apply_after, python=PY_NEW, electron=EL):
    manifest = Path(home) / "app" / version / "MANIFEST.json"
    doc = {"schema": 1, "name": "AshLight", "version": version, "from": OLD,
           "published_at": homemod.now_text(apply_after - update.HOLD),
           "apply_after": homemod.now_text(apply_after),
           "hashes": {"zip": "0" * 64,
                      "manifest": hashlib.sha256(manifest.read_bytes()).hexdigest()},
           "size": 1, "python": python, "electron": electron,
           "staged_at": homemod.now_text(WHEN - timedelta(hours=1))}
    path = Path(home) / "staged" / f"{version}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc) + "\n", encoding="ascii")
    return path


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "AshLight"
    homemod.make_layout(h, private=lambda p: None)
    _payload(h, OLD)
    _payload(h, NEW)
    _runtime(h, PY_OLD, PY_NEW, EL)
    homemod.write_marker(h, homemod.new_marker(OLD, PY_OLD, EL, now=WHEN))
    (h / "data" / "settings.json").write_text('{"keep": true}\n', encoding="ascii")
    return h


@pytest.fixture
def fake(home):
    """The shell as an install of OLD left it."""
    app = home / "app" / OLD / "app"
    link = {"target": str(home / "runtime" / EL / "electron.exe"),
            "arguments": '"' + str(app) + '" --client', "workdir": str(app),
            "icon": str(app / "assets" / "icon.ico")}
    entry = {"install_location": str(home), "version": OLD,
             "icon": str(app / "assets" / "icon.ico")}
    task = {"execute": str(home / "runtime" / PY_OLD / "pythonw.exe"),
            "arguments": subprocess.list2cmdline(
                [str(home / "app" / OLD / "boot.py"), "server.al.autostart_entry"]),
            "workdir": str(home / "app" / OLD), "user": "player", "delay": "PT30S",
            "description": "AshLight autostart"}
    return FakeShell(links={"Programs": dict(link), "Desktop": dict(link)},
                     entry=dict(entry), task=dict(task))


def _idle(_home):
    return False


def _apply(home, fake, **kw):
    kw.setdefault("now", WHEN)
    kw.setdefault("running", _idle)
    return switch.apply(home, runner=fake, **kw)


def test_the_cores_idle_apply_due_rule_matches_apply_staged(home, fake):
    """REL-UPDATE-IDLE-APPLY: the core asks for an idle apply only when the
    installer's own --if-due rule would apply (updates.staged_due mirrors
    switch's STAGED_MIN / STAGED_FUTURE_MAX; the core never imports the
    installer). A core of this home 'runs' here, so a due version answers
    BUSY and nothing switches."""
    from server.al import updates
    assert updates.STAGED_MIN_S == switch.STAGED_MIN.total_seconds()
    assert updates.STAGED_FUTURE_MAX_S == switch.STAGED_FUTURE_MAX.total_seconds()
    path = _stage(home, NEW, WHEN)
    hour = timedelta(hours=1)
    cases = [(-hour, -2 * hour), (hour, -2 * hour), (-hour, -0.5 * hour),
             (-hour, -hour), (-3 * hour, timedelta(days=9)), (-hour, timedelta(days=7))]
    for after, staged in cases:
        doc = json.loads(path.read_text(encoding="ascii"))
        doc.update(apply_after=homemod.now_text(WHEN + after),
                   staged_at=homemod.now_text(WHEN + staged))
        path.write_text(json.dumps(doc) + "\n", encoding="ascii")
        code, result = _apply(home, fake, running=lambda _h: True)
        installer_due = result["status"] == switch.BUSY
        assert installer_due or result["status"] == switch.NOT_DUE, result
        core_due = updates.staged_due((WHEN + after).timestamp(),
                                      (WHEN + staged).timestamp(), WHEN.timestamp())
        assert core_due == installer_due, (after, staged)
    assert homemod.read_marker(home)["version"] == OLD


def _report(home):
    path = home / "logs" / "reports" / "last-update.json"
    return json.loads(path.read_text(encoding="ascii")) if path.exists() else {}


def _lines(home):
    return _report(home).get("lines", [])


def _points_at(fake, home, version):
    """Every shell entry of the fake names `version`'s folders, and a
    second pass of the runner has nothing left to change."""
    app = str(home / "app" / version / "app")
    for link in fake.links.values():
        assert link["workdir"] == app
    assert fake.entry["version"] == version
    assert fake.task["workdir"] == str(home / "app" / version)
    assert (home / "uninstall.ps1").read_bytes() == \
        f"# uninstall {version}\n".encode("ascii")


# --- apply-staged ----------------------------------------------------------------

def test_apply_staged_with_nothing_staged_returns_in_under_300_ms(home, fake):
    before = (home / "install.json").read_bytes()

    def never(_h):
        raise AssertionError("the no-op path asked whether a core runs")
    best = None
    for _ in range(3):
        t0 = time.perf_counter()
        code, res = switch.apply(home, runner=fake, running=never, now=WHEN)
        took = time.perf_counter() - t0
        best = took if best is None else min(best, took)
        assert (code, res["status"]) == (switch.EXIT_OK, switch.NOTHING)
    assert best < 0.3, best
    assert (home / "install.json").read_bytes() == before
    assert fake.calls == 0
    t0 = time.perf_counter()
    assert cli.main(["apply-staged", "--if-due", "--home", str(home)]) == 0
    assert time.perf_counter() - t0 < 0.3 * 3


def test_a_staged_version_younger_than_apply_after_is_not_applied(home, fake):
    _stage(home, NEW, WHEN + timedelta(hours=3))
    before = (home / "install.json").read_bytes()
    code, res = _apply(home, fake, if_due=True)
    assert (code, res["status"]) == (switch.EXIT_OK, switch.NOT_DUE)
    assert res["apply_after"] == homemod.now_text(WHEN + timedelta(hours=3))
    assert (home / "install.json").read_bytes() == before
    assert (home / "staged" / f"{NEW}.json").exists()
    assert fake.calls == 0


def test_when_due_and_no_core_runs_the_marker_and_shell_entries_switch(home, fake):
    _stage(home, NEW, WHEN - timedelta(minutes=1))
    data_before = {p.name: p.read_bytes() for p in (home / "data").iterdir()}
    # the running (old) client's heartbeat: dropped by the switch
    switch.client_alive_path(home).write_text('{"version": "%s"}' % OLD, encoding="ascii")
    asked = []
    code, res = _apply(home, fake, if_due=True,
                       running=lambda h: asked.append(h) or False)
    assert (code, res["status"]) == (switch.EXIT_SWITCHED, switch.SWITCHED), res
    assert asked, "the switch did not ask whether a core of this home runs"
    marker = homemod.read_marker(home)
    assert marker["version"] == NEW and marker["previous"] == OLD
    # REL-CONFIRM-CLIENT: the switch's relaunch is the first start
    assert marker["pending_confirm"] is True and marker["start_attempts"] == 1
    assert marker["python"] == PY_NEW and marker["electron"] == EL
    assert marker["previous_runtimes"] == {"python": PY_OLD, "electron": EL}
    # read back: the shortcuts, uninstall entry, uninstall.ps1 and task stay
    # on the proven version until NEW confirms
    _points_at(fake, home, OLD)
    assert fake.task["execute"] == str(home / "runtime" / PY_OLD / "pythonw.exe")
    assert res["shell"]["shortcuts"] == ["current", "current"]
    assert fake.calls == 2  # the write and its read-back pass
    assert not switch.client_alive_path(home).exists()
    assert not (home / "staged" / f"{NEW}.json").exists()
    assert {p.name: p.read_bytes() for p in (home / "data").iterdir()} == data_before
    assert len(_lines(home)) == 1 and f"to {NEW}" in _lines(home)[0]


def test_apply_without_if_due_is_update_now(home, fake):
    _stage(home, NEW, WHEN + timedelta(hours=20))
    code, res = _apply(home, fake, if_due=False)
    assert code == switch.EXIT_SWITCHED, res
    assert homemod.read_marker(home)["version"] == NEW
    assert cli.main(["apply-staged", "--no-such-flag"]) == 2


def test_never_while_a_core_of_this_home_runs(home, fake):
    _stage(home, NEW, WHEN - timedelta(hours=1))
    before = (home / "install.json").read_bytes()
    code, res = _apply(home, fake, running=lambda h: True)
    assert (code, res["status"]) == (switch.EXIT_BUSY, switch.BUSY)
    assert (home / "install.json").read_bytes() == before
    assert (home / "staged" / f"{NEW}.json").exists() and fake.calls == 0


def test_core_running_reads_only_this_homes_own_files(home):
    assert switch.core_running(home) is False  # no core.alive, no supervisor files
    beat = home / "data" / ka.HEARTBEAT_FILE
    me = os.getpid()
    beat.write_text(json.dumps({"pid": me, "port": 8961, "updated": time.time(),
                                "created": 0}) + "\n", encoding="ascii")
    assert switch.core_running(home) is True  # this python process, proven ours
    beat.write_text(json.dumps({"pid": me, "port": 8961, "updated": time.time(),
                                "created": 1}) + "\n", encoding="ascii")
    assert switch.core_running(home) is False  # a reused pid is not ours
    src = (PKG / "switch.py").read_text(encoding="ascii")
    for word in ("list_processes", "CreateToolhelp32Snapshot", "tasklist",
                 "subprocess", "PathOfExile"):
        assert word not in src, word


def test_a_skipped_or_tampered_version_is_not_applied(home, fake):
    _stage(home, NEW, WHEN - timedelta(hours=1))
    switch.record_skip(home, NEW, "test", now=WHEN)
    before = (home / "install.json").read_bytes()
    code, res = _apply(home, fake)
    assert (code, res["status"]) == (switch.EXIT_OK, switch.NOTHING)
    assert not (home / "staged" / f"{NEW}.json").exists()
    assert (home / "install.json").read_bytes() == before
    (home / "data" / switch.SKIP_NAME).unlink()
    (home / "data" / (switch.SKIP_NAME + ".bak")).unlink()
    _stage(home, NEW, WHEN - timedelta(hours=1))
    (home / "app" / NEW / "boot.py").write_bytes(b"# changed\n")
    code, res = _apply(home, fake)
    assert code == switch.EXIT_FAIL and "MANIFEST" in res["reason"]
    assert (home / "install.json").read_bytes() == before and fake.calls == 0


def test_a_shell_failure_puts_the_old_marker_back(home):
    _stage(home, NEW, WHEN - timedelta(hours=1))
    before = homemod.read_marker(home)
    code, res = _apply(home, FakeShell(fail=True))
    assert code == switch.EXIT_FAIL and "al_shell" in res["reason"]
    assert homemod.read_marker(home) == before


# --- rollback ------------------------------------------------------------------------

def test_the_confirm_waits_180_s_and_three_starts_decide(home):
    # REL-CONFIRM-PATIENCE (research 0066 F12): a slow first start keeps
    # its release
    from server.al.install import confirm as confirm_cmd
    assert switch.CONFIRM_WAIT_S == 180.0
    assert switch.MAX_ATTEMPTS == 3
    seen = {}
    real = switch.confirm

    def spy(h, **kw):
        seen.update(kw)
        return real(h, **kw)
    try:
        switch.confirm = spy
        confirm_cmd.main(["--home", str(home), "--wait"], health=lambda h: OLD,
                         out=io.StringIO())
    finally:
        switch.confirm = real
    assert seen.get("wait_s") == 180.0


def test_a_version_that_never_confirms_is_rolled_back_at_the_third_start(home, fake):
    _stage(home, NEW, WHEN - timedelta(hours=1))
    assert _apply(home, fake)[0] == switch.EXIT_SWITCHED
    # the switch's relaunch is the first start of NEW; the second counts
    assert homemod.read_marker(home)["start_attempts"] == 1
    code, res = _apply(home, fake)
    assert (code, res["status"]) == (switch.EXIT_OK, switch.STARTED)
    assert homemod.read_marker(home)["start_attempts"] == 2
    lines = len(_lines(home))
    # no health answer came: the third start rolls back by itself
    code, res = _apply(home, fake)
    assert (code, res["status"]) == (switch.EXIT_SWITCHED, switch.ROLLED_BACK), res
    marker = homemod.read_marker(home)
    assert marker["version"] == OLD and marker["previous"] is None
    assert marker["pending_confirm"] is False and marker["start_attempts"] == 0
    assert marker["python"] == PY_OLD and "previous_runtimes" not in marker
    _points_at(fake, home, OLD)
    skip = json.loads((home / "data" / switch.SKIP_NAME).read_text(encoding="ascii"))
    assert [r["version"] for r in skip["versions"]] == [NEW]
    assert skip["versions"][0]["class"] == switch.SKIP_NO_ANSWER
    assert skip["versions"][0]["offers"] == 1
    assert switch.skipped(home, now=WHEN) == {NEW}
    assert len(_lines(home)) == lines + 1
    assert f"from {NEW} to {OLD}" in _lines(home)[-1]
    # NEW is not applied again within the 7 days; a newer release is
    _stage(home, NEW, WHEN - timedelta(hours=1))
    assert _apply(home, fake)[1]["status"] == switch.NOTHING
    _payload(home, NEWER)
    _stage(home, NEWER, WHEN - timedelta(hours=1))
    assert _apply(home, fake)[0] == switch.EXIT_SWITCHED
    assert homemod.read_marker(home)["version"] == NEWER


def _never_confirms(home, fake, now):
    # the switch's relaunch was the first start (FIRST_START)
    for _ in range(switch.MAX_ATTEMPTS - switch.FIRST_START):
        code, res = _apply(home, fake, now=now)
    assert (code, res["status"]) == (switch.EXIT_SWITCHED, switch.ROLLED_BACK), res


def test_a_no_answer_skip_is_offered_once_more_after_7_days(home, fake):
    _stage(home, NEW, WHEN - timedelta(hours=1))
    assert _apply(home, fake)[0] == switch.EXIT_SWITCHED
    _never_confirms(home, fake, WHEN)
    held = WHEN + timedelta(days=7) - timedelta(seconds=1)
    assert switch.skipped(home, now=held) == {NEW}
    _stage(home, NEW, WHEN - timedelta(hours=1))
    assert _apply(home, fake, now=held)[1]["status"] == switch.NOTHING
    # 7 days on: offered once more and switched to
    later = WHEN + timedelta(days=7)
    assert switch.skipped(home, now=later) == set()
    _stage(home, NEW, later - timedelta(hours=1))
    code, res = _apply(home, fake, now=later)
    assert (code, res["status"]) == (switch.EXIT_SWITCHED, switch.SWITCHED), res
    # no answer again: this time the skip holds for good
    _never_confirms(home, fake, later)
    skip = json.loads((home / "data" / switch.SKIP_NAME).read_text(encoding="ascii"))
    assert [(r["version"], r["class"], r["offers"]) for r in skip["versions"]] == [
        (NEW, switch.SKIP_NO_ANSWER, 2)]
    assert switch.skipped(home, now=later + timedelta(days=400)) == {NEW}


def test_a_confirmed_reoffer_needs_no_skip_and_old_rows_hold(home, fake):
    # a re-offered version that answers is just the active version
    _stage(home, NEW, WHEN - timedelta(hours=1))
    _apply(home, fake)
    _never_confirms(home, fake, WHEN)
    later = WHEN + timedelta(days=8)
    _stage(home, NEW, later - timedelta(hours=1))
    assert _apply(home, fake, now=later)[0] == switch.EXIT_SWITCHED
    code, res = switch.confirm(home, health=lambda h: NEW, client=lambda h: NEW,
                               runner=fake, now=later)
    assert res["status"] == switch.CONFIRMED
    assert homemod.read_marker(home)["version"] == NEW
    # a row written before the classes (no class) and an unknown class hold
    path = home / "data" / switch.SKIP_NAME
    path.write_text(json.dumps({"schema": 1, "name": "AshLight", "versions": [
        {"version": "2.0.0", "at": homemod.now_text(WHEN),
         "reason": "no health answer after 2 starts"},
        {"version": "2.1.0", "at": homemod.now_text(WHEN), "reason": "x",
         "class": "crash"},
        {"version": "2.2.0", "at": "not a time", "reason": "x",
         "class": switch.SKIP_NO_ANSWER}]}), encoding="ascii")
    assert switch.skipped(home, now=WHEN + timedelta(days=400)) == {
        "2.0.0", "2.1.0", "2.2.0"}
    # a class the caller makes up is stored as manual (holds for good)
    switch.record_skip(home, "2.3.0", "x", now=WHEN, kind="bogus")
    rows = json.loads(path.read_text(encoding="ascii"))["versions"]
    assert rows[-1]["class"] == switch.SKIP_MANUAL


def test_the_core_staged_note_follows_the_reoffer(home, fake):
    from server.al import paths as pathsmod
    _stage(home, NEW, WHEN - timedelta(hours=1))
    _apply(home, fake)
    _never_confirms(home, fake, WHEN)
    doc = json.loads((home / "data" / switch.SKIP_NAME).read_text(encoding="ascii"))
    assert pathsmod.held_skips(doc, WHEN) == {NEW}
    assert pathsmod.held_skips(doc, WHEN + timedelta(days=7)) == set()


def test_rollback_by_hand_restores_n_and_reads_back(home, fake, monkeypatch):
    _stage(home, NEW, WHEN - timedelta(hours=1))
    assert _apply(home, fake)[0] == switch.EXIT_SWITCHED
    real = switch.rollback

    def fake_rollback(h, **kw):
        kw.update(runner=fake, running=_idle, now=WHEN)
        return real(h, **kw)
    monkeypatch.setattr(switch, "rollback", fake_rollback)
    out = io.StringIO()
    assert cli.main(["rollback", "--home", str(home)]) == switch.EXIT_SWITCHED
    marker = homemod.read_marker(home)
    assert marker["version"] == OLD and marker["pending_confirm"] is False
    assert marker["python"] == PY_OLD
    _points_at(fake, home, OLD)
    assert fake.entry["install_location"] == str(home)
    assert switch.skipped(home) == {NEW}
    skip = json.loads((home / "data" / switch.SKIP_NAME).read_text(encoding="ascii"))
    assert skip["versions"][-1]["class"] == switch.SKIP_MANUAL
    # a skip by hand holds for good
    assert switch.skipped(home, now=WHEN + timedelta(days=400)) == {NEW}
    # nothing left to go back to
    code, res = real(home, runner=fake, running=_idle, now=WHEN, out=out)
    assert code == switch.EXIT_FAIL and "no previous version" in res["reason"]


def test_rollback_without_a_runtime_record_reads_the_cached_release(home, fake):
    _stage(home, NEW, WHEN - timedelta(hours=1))
    assert _apply(home, fake)[0] == switch.EXIT_SWITCHED
    marker = homemod.read_marker(home)
    del marker["previous_runtimes"]
    homemod.write_marker(home, marker)
    rel = home / "cache" / "downloads" / OLD / "release.json"
    rel.parent.mkdir(parents=True, exist_ok=True)
    pin = {"sha256": "0" * 64, "size": 1, "licence": "MIT"}
    rel.write_text(json.dumps({"name": "AshLight", "version": OLD, "runtimes": {
        "python": dict(pin, version="3.14.10", url="https://www.python.org/ftp/python/"
                       "3.14.10/python-3.14.10-embed-amd64.zip"),
        "electron": dict(pin, version="45.3.3", url="https://github.com/electron/"
                         "electron/releases/download/v45.3.3/"
                         "electron-v45.3.3-win32-x64.zip")}}), encoding="ascii")
    code, res = switch.rollback(home, runner=fake, running=_idle, now=WHEN)
    assert code == switch.EXIT_SWITCHED, res
    assert homemod.read_marker(home)["python"] == PY_OLD


def test_rollback_never_while_a_core_runs(home, fake):
    _stage(home, NEW, WHEN - timedelta(hours=1))
    assert _apply(home, fake)[0] == switch.EXIT_SWITCHED
    before = (home / "install.json").read_bytes()
    code, res = switch.rollback(home, runner=fake, running=lambda h: True, now=WHEN)
    assert (code, res["status"]) == (switch.EXIT_BUSY, switch.BUSY)
    assert (home / "install.json").read_bytes() == before
    assert not (home / "data" / switch.SKIP_NAME).exists()


# --- confirm ---------------------------------------------------------------------------

def test_confirm_clears_pending_and_removes_what_neither_version_needs(home, fake):
    _stage(home, NEW, WHEN - timedelta(hours=1))
    assert _apply(home, fake)[0] == switch.EXIT_SWITCHED
    _payload(home, "1.0.0")                     # an old version: neither
    _payload(home, NEWER)                       # staged next: kept
    _stage(home, NEWER, WHEN + timedelta(hours=10), python="python-3.14.12")
    _runtime(home, "python-3.13.0", "electron-44.0.0", "python-3.14.12")
    (home / "app" / f"{NEWER}.partial").mkdir()  # not a version folder: left
    asked = []

    def health(h):
        asked.append(h)
        return {"ok": True, "version": NEW, "mode": "installed"}
    _beat(home, NEW)
    _points_at(fake, home, OLD)
    code, res = switch.confirm(home, health=health, runner=fake, now=WHEN)
    assert (code, res["status"]) == (switch.EXIT_OK, switch.CONFIRMED), res
    assert asked == [home]
    # the shortcuts, entry, uninstall.ps1 and task move to NEW on the confirm
    _points_at(fake, home, NEW)
    assert res["shell"]["shortcuts"] == ["written", "written"]
    marker = homemod.read_marker(home)
    assert marker["pending_confirm"] is False and marker["start_attempts"] == 0
    assert marker["version"] == NEW and marker["previous"] == OLD
    assert homemod.version_dirs(home) == [OLD, NEW, NEWER]
    assert (home / "app" / f"{NEWER}.partial").is_dir()
    assert sorted(os.listdir(home / "runtime")) == sorted(
        [PY_OLD, PY_NEW, EL, "python-3.14.12"])
    assert res["removed"] == {"versions": ["1.0.0"],
                              "runtimes": ["electron-44.0.0", "python-3.13.0"]}
    assert "confirmed" in _lines(home)[-1]
    # a confirmed version needs no second confirm, and no rollback follows
    assert switch.confirm(home, health=health)[1]["status"] == switch.CURRENT
    assert _apply(home, fake)[1]["status"] == switch.NOT_DUE


def test_confirm_needs_the_active_versions_own_answer(home, fake, monkeypatch):
    _stage(home, NEW, WHEN - timedelta(hours=1))
    assert _apply(home, fake)[0] == switch.EXIT_SWITCHED
    _payload(home, "1.0.0")
    clock = [0.0]

    def tick(s):
        clock[0] += s
    answers = iter([None, {"version": OLD}, RuntimeError("refused")] + [None] * 20)

    def health(_h):
        got = next(answers)
        if isinstance(got, Exception):
            raise got
        return got
    code, res = switch.confirm(home, health=health, wait_s=5, poll_s=1, sleep=tick,
                               clock=lambda: clock[0], now=WHEN)
    assert (code, res["status"]) == (switch.EXIT_FAIL, switch.UNCONFIRMED)
    assert clock[0] >= 5
    assert homemod.read_marker(home)["pending_confirm"] is True
    assert "1.0.0" in homemod.version_dirs(home)
    # the confirm command: --wait polls the injected answer
    from server.al.install import confirm as confirm_cmd
    from server.al.install import shell as shellmod
    monkeypatch.setattr(shellmod, "PowerShellRunner", lambda: fake)
    assert confirm_cmd.main(["--home", str(home)], health=lambda h: NEW,
                            out=io.StringIO()) == 1     # no client heartbeat yet
    _beat(home, NEW)
    assert confirm_cmd.main(["--home", str(home)], health=lambda h: NEW,
                            out=io.StringIO()) == 0
    assert homemod.read_marker(home)["pending_confirm"] is False
    assert confirm_cmd.main(["--timeout", "-1"]) == 2


def _beat(home, version, pid=4242):
    """The client heartbeat app/parts/45-client-alive.js writes."""
    switch.client_alive_path(home).write_text(json.dumps(
        {"schema": 1, "version": version, "pid": pid, "at": "2026-11-20T12:00:00Z"}) + "\n",
        encoding="ascii")


# --- REL-CONFIRM-CLIENT (research 0066 F11b / G5) -------------------------------------

def _start(home, fake, client_crashes, now=WHEN):
    """One player start from the shortcut while NEW is pending: the shortcut
    still names OLD, so OLD's launcher runs apply-staged --if-due (this
    call); a client that crashes early writes no heartbeat and starts no
    core, so no confirm can follow."""
    marker = homemod.read_marker(home)
    assert fake.links["Programs"]["workdir"] == str(home / "app" / marker.get("previous", OLD)
                                                    / "app") or not marker["pending_confirm"]
    code, res = _apply(home, fake, now=now)
    if not client_crashes:
        _beat(home, NEW)
    return code, res


def test_an_early_crash_client_is_rolled_back_on_the_next_start(home, fake):
    _stage(home, NEW, WHEN - timedelta(hours=1))
    # start 1: OLD's launcher switches and relaunches NEW, which dies
    # before its startCore: no heartbeat, no core, no confirm
    code, res = _apply(home, fake)
    assert (code, res["status"]) == (switch.EXIT_SWITCHED, switch.SWITCHED)
    _points_at(fake, home, OLD)              # the shortcuts stay on OLD
    code, res = switch.confirm(home, health=lambda h: None, runner=fake, now=WHEN)
    assert res["status"] == switch.UNCONFIRMED
    # start 2: through OLD's client, counted, handed over, crashes again
    code, res = _start(home, fake, client_crashes=True)
    assert (code, res["status"]) == (switch.EXIT_OK, switch.STARTED)
    assert homemod.read_marker(home)["start_attempts"] == 2
    # start 3: rolled back by itself; OLD's client goes on
    code, res = _start(home, fake, client_crashes=True)
    assert (code, res["status"]) == (switch.EXIT_SWITCHED, switch.ROLLED_BACK), res
    marker = homemod.read_marker(home)
    assert marker["version"] == OLD and marker["pending_confirm"] is False
    _points_at(fake, home, OLD)
    assert switch.skipped(home, now=WHEN) == {NEW}


def test_a_core_answer_without_a_client_heartbeat_does_not_confirm(home, fake):
    _stage(home, NEW, WHEN - timedelta(hours=1))
    assert _apply(home, fake)[0] == switch.EXIT_SWITCHED
    clock = [0.0]

    def tick(s):
        clock[0] += s
    # the core answers but the client never got past its parts
    code, res = switch.confirm(home, health=lambda h: NEW, runner=fake, wait_s=3,
                               poll_s=1, sleep=tick, clock=lambda: clock[0], now=WHEN)
    assert (code, res["status"]) == (switch.EXIT_FAIL, switch.UNCONFIRMED)
    assert res["reason"] == "no client start from the new version"
    assert homemod.read_marker(home)["pending_confirm"] is True
    _points_at(fake, home, OLD)
    # a heartbeat of another version, a broken one or a huge one is no beat
    for body in ('{"version": "%s"}' % OLD, "not json", '{"version": "x/y"}',
                 '{"version": "%s", "pad": "%s"}' % (NEW, "x" * 5000)):
        switch.client_alive_path(home).write_text(body, encoding="ascii")
        assert switch.default_client(home) in (OLD, None)
        assert switch.confirm(home, health=lambda h: NEW, runner=fake,
                              now=WHEN)[1]["status"] == switch.UNCONFIRMED
    # both answers: confirmed, and the shell entries move to NEW
    _beat(home, NEW)
    assert switch.default_client(home) == NEW
    code, res = switch.confirm(home, health=lambda h: NEW, runner=fake, now=WHEN)
    assert res["status"] == switch.CONFIRMED, res
    _points_at(fake, home, NEW)


def test_a_failed_shell_move_at_confirm_keeps_the_previous_version(home, fake):
    _stage(home, NEW, WHEN - timedelta(hours=1))
    assert _apply(home, fake)[0] == switch.EXIT_SWITCHED
    _beat(home, NEW)
    code, res = switch.confirm(home, health=lambda h: NEW, runner=FakeShell(fail=True),
                               now=WHEN)
    assert (code, res["status"]) == (switch.EXIT_OK, switch.CONFIRMED)
    assert res["shell"] == switch.FAILED
    assert OLD in homemod.version_dirs(home)     # the shortcuts' target is kept
    assert "shortcuts stay on" in _lines(home)[-1]
    # the next switch first points the entries at the running version
    _payload(home, NEWER)
    _stage(home, NEWER, WHEN - timedelta(hours=1))
    assert _apply(home, fake)[0] == switch.EXIT_SWITCHED
    _points_at(fake, home, NEW)


def test_default_health_needs_this_homes_own_core(home):
    assert switch.default_health(home) is None  # no core.alive: no request


# --- shared ----------------------------------------------------------------------------

def test_the_report_and_skip_file_name_no_path(home, fake, tmp_path):
    _stage(home, NEW, WHEN - timedelta(hours=1))
    _apply(home, fake)
    _never_confirms(home, fake, WHEN)  # rolled back
    for path in (home / "logs" / "reports" / "last-update.json",
                 home / "data" / switch.SKIP_NAME):
        text = path.read_text(encoding="ascii")
        for form in (str(tmp_path), str(tmp_path).replace("\\", "/"),
                     json.dumps(str(tmp_path))[1:-1]):
            assert form not in text, path.name


def test_the_three_commands_are_in_the_table_and_refuse_a_game_home(tmp_path):
    for command in ("apply-staged", "rollback", "confirm"):
        assert cli.load(command) is not None, command
    bad = tmp_path / "steamapps" / "common" / "AshLight"
    out = io.StringIO()
    assert switch.apply(bad, out=out)[0] == switch.EXIT_USAGE
    assert switch.rollback(bad, out=out)[0] == switch.EXIT_USAGE
    assert switch.confirm(bad, out=out)[0] == switch.EXIT_USAGE
    assert not bad.exists()


def test_default_idle_reads_only_a_boolean_game_idle(monkeypatch, tmp_path):
    # REL-UPDATE-AUTO-IDLE (research 0066 F4): the automatic update's gate
    # reads this home's own core snapshot; anything but a boolean is unknown
    asked = []
    real = switch._core_doc

    def doc(answer):
        def fake(home, route, max_bytes, timeout):
            asked.append((home, route, max_bytes))
            return answer
        return fake
    for answer, want in (({"game_idle": True}, True), ({"game_idle": False}, False),
                         ({"game_idle": "yes"}, None), ({}, None), (None, None)):
        monkeypatch.setattr(switch, "_core_doc", doc(answer))
        assert switch.default_idle(tmp_path) is want, answer
    assert {a[1] for a in asked} == {"/api/state"}
    assert {a[2] for a in asked} == {switch.MAX_STATE_BYTES}
    # with no heartbeat in the home there is no core to ask: unknown
    monkeypatch.setattr(switch, "_core_doc", real)
    assert switch.default_idle(tmp_path) is None


# --- REL-UPDATE-WITHDRAW (research 0066 F7 / G4, decision 0065 amendment) ------------

def _cache(home, tag, prerelease=False, repo=None, mtime=None):
    """The answer the core's daily check keeps in an installed copy,
    written in server/al/updates.py's state file shape."""
    from server.al import updates
    path = home / "cache" / "updates" / "update_check.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = {"checked_at": time.time(), "next_at": time.time() + 86400, "etag": None,
           "latest": {"tag": tag, "prerelease": prerelease,
                      "published_at": "2026-11-19T12:00:00Z", "html_url": None,
                      "assets": []},
           "error": None, "repo": updates.load_repo() if repo is None else repo}
    path.write_text(json.dumps(doc) + "\n", encoding="ascii")
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return path


@pytest.fixture
def home02(tmp_path):
    """Version 0.2.0 active, 0.2.1 laid out and staged (the ACCEPT case)."""
    h = tmp_path / "AshLight"
    homemod.make_layout(h, private=lambda p: None)
    _payload(h, "0.2.0")
    _payload(h, "0.2.1")
    _runtime(h, PY_OLD, PY_NEW, EL)
    homemod.write_marker(h, homemod.new_marker("0.2.0", PY_OLD, EL, now=WHEN))
    return h


def test_a_staged_release_the_newer_cached_answer_no_longer_names_is_dropped(home02):
    _stage(home02, "0.2.1", WHEN + timedelta(hours=3))
    _cache(home02, "v0.2.0")
    shell = FakeShell()
    before = (home02 / "install.json").read_bytes()
    code, res = switch.apply(home02, runner=shell, running=_idle, now=WHEN, if_due=True)
    assert (code, res["status"]) == (switch.EXIT_OK, switch.NOT_DUE), res
    assert res["reason"] == "the release was withdrawn" == switch.WITHDRAWN
    assert res["version"] == "0.2.1"
    assert not (home02 / "staged" / "0.2.1.json").exists()
    assert (home02 / "install.json").read_bytes() == before and shell.calls == 0
    assert _lines(home02)[-1].endswith("0.2.1 was not applied: the release was withdrawn")
    assert _report(home02)["switch"]["status"] == switch.NOT_DUE
    # no skip row: a restored release stages again
    assert not switch.skip_path(home02).exists()
    # the next start has nothing staged
    code, res = switch.apply(home02, runner=shell, running=_idle, now=WHEN)
    assert res["status"] == switch.NOTHING


def test_a_withdrawn_release_is_dropped_even_when_due_or_on_update_now(home02):
    for if_due in (True, False):
        _stage(home02, "0.2.1", WHEN - timedelta(minutes=1))
        _cache(home02, "v0.2.0")
        code, res = switch.apply(home02, runner=FakeShell(), running=_idle, now=WHEN,
                                 if_due=if_due)
        assert (code, res["reason"]) == (switch.EXIT_OK, switch.WITHDRAWN), res
        assert homemod.read_marker(home02)["version"] == "0.2.0"
        assert not (home02 / "staged" / "0.2.1.json").exists()


def test_a_cached_answer_not_younger_than_the_staged_file_decides_nothing(home02):
    _stage(home02, "0.2.1", WHEN + timedelta(hours=3))
    staged_at = (WHEN - timedelta(hours=1)).timestamp()
    _cache(home02, "v0.2.0", mtime=staged_at - 60)
    code, res = switch.apply(home02, runner=FakeShell(), running=_idle, now=WHEN)
    assert res["status"] == switch.NOT_DUE and res["reason"] == ""
    assert (home02 / "staged" / "0.2.1.json").exists()


@pytest.mark.parametrize("tag,kw", [
    ("v0.2.1", {}),                      # still the latest
    ("v0.2.2", {}),                      # a newer release: 0.2.1 is not pulled
    ("v0.2.0", {"prerelease": True}),    # a pre-release answer decides nothing
    ("v0.2.0-rc.1", {}),
    ("v0.2.0", {"repo": "someone/else"}),
    ("not-a-tag", {}),
])
def test_only_an_older_stable_answer_of_this_repository_withdraws(home02, tag, kw):
    _stage(home02, "0.2.1", WHEN + timedelta(hours=3))
    _cache(home02, tag, **kw)
    code, res = switch.apply(home02, runner=FakeShell(), running=_idle, now=WHEN)
    assert res["status"] == switch.NOT_DUE and res["reason"] == "", (tag, kw, res)
    assert (home02 / "staged" / "0.2.1.json").exists()


def test_no_cached_answer_or_a_staged_pre_release_is_never_withdrawn(home02):
    _stage(home02, "0.2.1", WHEN + timedelta(hours=3))
    assert switch.withdrawn(home02, switch.read_staged(home02, "0.2.1")) is False
    _payload(home02, "0.2.1-rc.1")
    _stage(home02, "0.2.1-rc.1", WHEN + timedelta(hours=3))
    _cache(home02, "v0.2.0")
    assert switch.withdrawn(home02, switch.read_staged(home02, "0.2.1-rc.1")) is False
    assert switch.withdrawn(home02, switch.read_staged(home02, "0.2.1")) is True


def test_the_withdraw_check_reads_the_cache_and_sends_nothing(home02):
    # the autouse fixture fails any socket connect or child process; the
    # check goes through install/update.py's reader and names no request
    text = (PKG / "switch.py").read_text(encoding="ascii")
    body = text.split("def withdrawn(", 1)[1].split("\ndef ", 1)[0]
    assert "read_cached_release" in body and "cache_path" in body
    for word in ("urlopen", "webfetch", "tick(", "http"):
        assert word not in body, word


# --- REL-WITHDRAW-RECHECK (research 0070 F1): the core's confirming read ---------------

def _confirm_into(home, tag, status=200, enabled=True):
    """The core's UpdateClient on this home's cache, making its one
    confirming read against a fake GitHub answer (no socket)."""
    from server.al import updates
    calls = []

    def fetch(method, url, headers, body=None):
        calls.append((method, url, dict(headers)))
        doc = {"tag_name": tag, "prerelease": False, "draft": False,
               "published_at": "2026-11-20T09:00:00Z", "html_url": None, "assets": []}
        return status, {"ETag": '"c"'}, json.dumps(doc).encode()
    client = updates.UpdateClient(lambda: enabled, lambda: updates.WORDING_VERSION,
                                  repo=updates.load_repo(), fetch=fetch,
                                  cache_dir=update.cache_path(home).parent)
    due = (WHEN - timedelta(minutes=1)).timestamp()
    now = time.time()
    first = client.confirmation(NEW, due, now)
    sent = client.confirm(NEW, due, now)
    return client, first, sent, calls, due, now


def test_a_release_pulled_after_staging_is_not_applied_and_its_file_drops(home, fake):
    from server.al import updates
    _stage(home, NEW, WHEN - timedelta(minutes=1))  # due: the 2 h hold is over
    client, first, sent, calls, due, now = _confirm_into(home, "v" + OLD)
    assert first == updates.NEED_READ and sent is True and len(calls) == 1
    assert calls[0][1].endswith("/releases/latest")
    assert calls[0][2]["User-Agent"].startswith("AshLight/")
    assert client.confirmation(NEW, due, now) == updates.PULLED
    assert client.confirm(NEW, due, now) is False and len(calls) == 1  # one per version
    before = (home / "install.json").read_bytes()
    code, res = _apply(home, fake, if_due=True)
    assert (code, res["reason"]) == (switch.EXIT_OK, switch.WITHDRAWN), res
    assert not (home / "staged" / f"{NEW}.json").exists()
    assert (home / "install.json").read_bytes() == before


def test_a_release_still_latest_at_the_confirming_read_applies(home, fake):
    from server.al import updates
    _stage(home, NEW, WHEN - timedelta(minutes=1))
    client, first, sent, calls, due, now = _confirm_into(home, "v" + NEW)
    assert first == updates.NEED_READ and sent is True and len(calls) == 1
    assert client.confirmation(NEW, due, now) == updates.CONFIRMED
    code, res = _apply(home, fake, if_due=True)
    assert (code, res["status"]) == (switch.EXIT_SWITCHED, switch.SWITCHED), res


def test_web_data_off_makes_no_confirming_read(home, fake):
    from server.al import updates
    _stage(home, NEW, WHEN - timedelta(minutes=1))
    client, first, sent, calls, due, now = _confirm_into(home, "v" + OLD, enabled=False)
    assert (first, sent, calls) == (updates.NO_READ, False, [])
    assert not update.cache_path(home).exists()


# --- REL-46-P2 (research 0066 F8): clock skew ------------------------------------------

def _restage(home, version, apply_after, staged_at):
    path = _stage(home, version, apply_after)
    doc = json.loads(path.read_text(encoding="ascii"))
    doc["staged_at"] = homemod.now_text(staged_at)
    path.write_text(json.dumps(doc) + "\n", encoding="ascii")
    return path


def test_a_due_apply_waits_one_hour_after_staged_at(home, fake):
    # published a day "ago" by a clock that ran ahead: apply_after passed,
    # but the version was staged 10 minutes ago on this clock
    _restage(home, NEW, WHEN - timedelta(hours=2), WHEN - timedelta(minutes=10))
    before = (home / "install.json").read_bytes()
    code, res = _apply(home, fake, if_due=True)
    assert (code, res["status"]) == (switch.EXIT_OK, switch.NOT_DUE)
    assert res["apply_after"] == homemod.now_text(WHEN + timedelta(minutes=50))
    assert (home / "install.json").read_bytes() == before
    # Update now (no if_due) skips the floor as it skips the hold
    code, res = _apply(home, fake, if_due=False)
    assert (code, res["status"]) == (switch.EXIT_SWITCHED, switch.SWITCHED)


def test_a_staged_at_written_far_ahead_does_not_freeze_the_apply(home, fake):
    # staged while the clock ran 30 days ahead, then the clock was put right
    _restage(home, NEW, WHEN - timedelta(hours=2), WHEN + timedelta(days=30))
    code, res = _apply(home, fake, if_due=True)
    assert (code, res["status"]) == (switch.EXIT_SWITCHED, switch.SWITCHED)


def test_a_staged_at_a_few_days_ahead_still_holds(home, fake):
    _restage(home, NEW, WHEN - timedelta(hours=2), WHEN + timedelta(days=2))
    code, res = _apply(home, fake, if_due=True)
    assert (code, res["status"]) == (switch.EXIT_OK, switch.NOT_DUE)


def test_the_daily_check_is_due_when_next_at_was_written_far_ahead(tmp_path):
    from server.al import updates
    now = 1_800_000_000.0
    client = updates.UpdateClient.__new__(updates.UpdateClient)
    client.state = {"checked_at": now + 30 * 86400, "next_at": now + 31 * 86400}
    assert client.due(now) is True      # clock moved back by 30 days
    client.state = {"checked_at": now - 3600, "next_at": now + 86400 - 3600}
    assert client.due(now) is False     # a normal day's wait holds
    # a Retry-After wait of up to WAIT_MAX_S past the day still holds
    client.state = {"checked_at": now, "next_at": now + updates.FUTURE_MAX_S}
    assert client.due(now) is False
    client.state = {"checked_at": None, "next_at": now + updates.FUTURE_MAX_S + 1}
    assert client.due(now) is True
    client.state = {"checked_at": now + 40 * 86400, "next_at": None}
    assert client.due(now) is True      # checked_at + DAY_S is far ahead too


# --- REL-46-P2 (research 0066 F3): a scanner's handle on a fresh file -------------------

def test_the_extract_rename_is_retried_through_two_permission_errors(tmp_path, monkeypatch):
    from server.al.install import payload
    src, dst = tmp_path / "v.partial", tmp_path / "v"
    src.mkdir()
    (src / "f.txt").write_text("x", encoding="ascii")
    real = os.replace
    fails = {"n": 2}

    def flaky(a, b):
        if fails["n"]:
            fails["n"] -= 1
            raise PermissionError(32, "in use by another process")
        return real(a, b)

    monkeypatch.setattr(payload.os, "replace", flaky)
    waits = []
    payload.replace_retry(src, dst, sleep=waits.append)
    assert dst.is_dir() and not src.exists()
    assert waits == list(payload.REPLACE_DELAYS[:2])
    # about 10 s in all, then the last error is raised
    assert 5.0 <= sum(payload.REPLACE_DELAYS) <= 15.0
    fails["n"] = 99
    src.mkdir()
    with pytest.raises(PermissionError):
        payload.replace_retry(src, tmp_path / "w", sleep=lambda s: None)
    # any other error is not retried
    calls = []

    def missing(a, b):
        calls.append(a)
        raise FileNotFoundError(a)

    monkeypatch.setattr(payload.os, "replace", missing)
    with pytest.raises(FileNotFoundError):
        payload.replace_retry(src, tmp_path / "w", sleep=lambda s: None)
    assert len(calls) == 1


def test_extract_finishes_through_the_retried_rename():
    import inspect
    from server.al.install import payload
    body = inspect.getsource(payload.extract)
    assert "replace_retry(partial, target)" in body
    assert "os.replace(" not in body


# --- REL-APPLY-OWN-PAYLOAD ----------------------------------------------------------

def test_apply_staged_from_a_foreign_payload_is_refused_while_something_would_move(home):
    """Cut-over 2026-11-29: a checkout's apply-staged switched a home whose
    launcher counted starts under older rules and rolled the switch back.
    The command now runs only from the home's own active or previous
    payload whenever the marker would move."""
    from server.al.install import apply_staged
    _stage(home, NEW, WHEN - timedelta(hours=1))
    before = (home / "install.json").read_bytes()
    out = io.StringIO()
    code = apply_staged.main(["--home", str(home)], out=out,
                             own_root=home.parent / "checkout")
    assert code == switch.EXIT_USAGE
    line = out.getvalue()
    assert "refused" in line and ("app\\" + OLD + "\\boot.py") in line
    assert str(home) not in line
    assert (home / "install.json").read_bytes() == before
    assert (home / "staged" / f"{NEW}.json").exists()
    # the checkout this test runs from is foreign too (the default own root)
    assert apply_staged.main(["--home", str(home)], out=io.StringIO()) == switch.EXIT_USAGE
    assert (home / "install.json").read_bytes() == before


def test_apply_staged_from_the_homes_own_payload_passes_the_guard(home):
    from server.al.install import apply_staged
    _stage(home, NEW, WHEN - timedelta(hours=1))
    assert apply_staged.foreign_payload(home, home / "app" / OLD) is None
    # a pending confirm: the previous version's launcher counts the start
    marker = homemod.read_marker(home)
    marker.update(version=NEW, previous=OLD, pending_confirm=True, start_attempts=1)
    homemod.write_marker(home, marker)
    assert apply_staged.foreign_payload(home, home / "app" / OLD) is None
    assert apply_staged.foreign_payload(home, home / "app" / NEW) is None
    assert apply_staged.foreign_payload(home, home.parent / "checkout") is not None


def test_apply_staged_with_nothing_to_move_answers_from_any_payload(home):
    from server.al.install import apply_staged
    assert apply_staged.foreign_payload(home, home.parent / "checkout") is None
    out = io.StringIO()
    assert apply_staged.main(["--if-due", "--home", str(home)], out=out,
                             own_root=home.parent / "checkout") == switch.EXIT_OK
