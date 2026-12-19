"""SEC-NO-DISCOVERY and SEC-STEAM-SCAN-A03: no core looks for Client.txt.

A-03's strict branch (decision 0003 amendment 2026-12-19, OA-29 default):
Steam's registry key and libraryfolders.vdf are never read and the typed
Client.txt path (Settings, --log or "client_log") is the only route. A
configured path that is missing stays configured (a Checks row says so).
Only a file named Client.txt is ever opened.

Every fake Steam folder here is under tmp_path; the real registry and the
live Client.txt are never read.
"""

import subprocess
import sys
import time
from pathlib import Path

import pytest

from server.al import diag, logfile
from server.al import core as core_mod
from server.al.core import Core

WAIT_S = 5.0


def consented_runtime(tmp_path):
    rt = tmp_path / "rt"
    rt.mkdir(parents=True)
    (rt / "consent.json").write_text('{"consented": true}\n', encoding="ascii")
    return rt


def fake_steam(tmp_path):
    """A fake Steam root (registry-shaped and Program Files-shaped) whose
    libraryfolders.vdf names a library holding a PoE2 log. Returns
    (program_files, library_log)."""
    pf = tmp_path / "pf"
    steam = pf / "Steam"
    lib = tmp_path / "Lib2"
    (steam / "steamapps").mkdir(parents=True)
    vdf = ('"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"%s"\n\t}\n'
           '\t"1"\n\t{\n\t\t"path"\t\t"%s"\n\t}\n}\n') % (
        str(steam).replace("\\", "\\\\"), str(lib).replace("\\", "\\\\"))
    (steam / "steamapps" / "libraryfolders.vdf").write_text(vdf, encoding="utf-8")
    log = lib / "steamapps" / "common" / "Path of Exile 2" / "logs" / "Client.txt"
    log.parent.mkdir(parents=True)
    log.write_bytes(b"")
    return pf, log


class _NoRegistry:
    """Stands in for winreg: any use fails the test."""

    def __getattr__(self, name):
        raise AssertionError("SEC-STEAM-SCAN-A03: winreg.%s used" % name)


@pytest.fixture
def no_steam(tmp_path, monkeypatch):
    """Program Files points at a fake Steam root holding a PoE2 log, winreg
    refuses every use and every libraryfolders.vdf open is recorded."""
    pf, log = fake_steam(tmp_path)
    monkeypatch.setenv("ProgramFiles", str(pf))
    monkeypatch.setenv("ProgramFiles(x86)", str(pf))
    monkeypatch.setitem(sys.modules, "winreg", _NoRegistry())
    opened = []
    real_open = Path.open
    real_read = Path.read_text

    def spy_open(self, *a, **k):
        if self.name.lower() == "libraryfolders.vdf":
            opened.append(str(self))
        return real_open(self, *a, **k)

    def spy_read(self, *a, **k):
        if self.name.lower() == "libraryfolders.vdf":
            opened.append(str(self))
        return real_read(self, *a, **k)

    monkeypatch.setattr(Path, "open", spy_open)
    monkeypatch.setattr(Path, "read_text", spy_read)
    return log, opened


def test_pointed_core_never_calls_discovery(tmp_path, no_steam):
    rt = consented_runtime(tmp_path)
    log = tmp_path / "game" / "logs" / "Client.txt"
    log.parent.mkdir(parents=True)
    log.write_bytes(b"")
    core = Core(runtime=rt, log_path=str(log), poll_s=0.02)
    try:
        assert core.log_path == log
        assert core.start_tailing()
        # The log vanishes: a pointed core keeps its path, never scans.
        log.unlink()
        end = time.monotonic() + WAIT_S
        while not core.tailer._missing and time.monotonic() < end:
            time.sleep(0.02)
        assert core.tailer._missing
        for i in range(4):
            assert core.ensure_tailing(now=1000.0 + 10 * i) is False
        assert core.log_path == log and core.tailer.path == log
        core.record_consent(True, path=str(log))
        assert core.log_path == log
    finally:
        core.close()
    assert no_steam[1] == []


def test_runtime_only_core_never_calls_discovery(tmp_path, no_steam):
    rt = consented_runtime(tmp_path)
    core = Core(runtime=rt, poll_s=0.02)
    try:
        assert core.log_path is None
        assert core.start_tailing() is False
        for i in range(4):
            assert core.ensure_tailing(now=1000.0 + 10 * i) is False
        assert core.locate_log() is None
        assert core.tailer is None
        facts = core.diag_facts()
        assert facts["log_found"] is False and facts["log_configured"] is False
    finally:
        core.close()
    assert no_steam[1] == []


def test_configured_missing_path_stays_beside_a_fake_steam_library(tmp_path, no_steam):
    rt = consented_runtime(tmp_path)
    missing = tmp_path / "moved" / "logs" / "Client.txt"
    core = Core(runtime=rt, log_path=str(missing), poll_s=0.02)
    try:
        assert core.log_path == missing
        assert core.start_tailing()
        assert core.tailer.path == missing
        end = time.monotonic() + WAIT_S
        while not core.tailer._missing and time.monotonic() < end:
            time.sleep(0.02)
        for i in range(3):
            assert core.ensure_tailing(now=2000.0 + 10 * i) is False
        assert core.log_path == missing and core.tailer.path == missing
        facts = core.diag_facts()
        assert facts["log_found"] is False and facts["log_configured"] is True
        rows = {r["id"]: r for r in diag.checks(facts, time.time())}
        assert rows["log"]["status"] == diag.FAIL
        assert rows["log"]["detail"] == "The Client.txt path in your settings is missing."
        assert rows["log"]["fix"] == diag.FIX_LOG_PATH
    finally:
        core.close()
    assert no_steam[1] == []
    # The rule itself: a configured value wins, existing or not.
    assert logfile.configured_log_file(str(missing)) == missing


def test_only_a_file_named_client_txt_is_ever_opened(tmp_path, monkeypatch):
    opened = []
    real_open = logfile._open_shared

    def spy(path):
        opened.append(Path(path))
        return real_open(path)

    monkeypatch.setattr(logfile, "_open_shared", spy)
    secret = tmp_path / "notes" / "secrets"
    secret.parent.mkdir()
    secret.write_bytes(b"not a log\n")
    dotted = tmp_path / "keys.json"
    dotted.write_text("{}\n", encoding="ascii")
    game = tmp_path / "Path of Exile 2"
    (game / "logs").mkdir(parents=True)
    upper = tmp_path / "other" / "CLIENT.TXT"
    upper.parent.mkdir()
    upper.write_bytes(b"")
    cases = {
        str(secret): secret / "Client.txt",
        str(dotted): dotted / "Client.txt",
        str(game): game / "logs" / "Client.txt",
        str(tmp_path / "bare"): tmp_path / "bare" / "Client.txt",
        str(upper): upper,
    }
    for configured, want in cases.items():
        got = logfile.configured_log_file(configured)
        assert got == want, configured
        assert got.name.lower() == "client.txt"
    # A core pointed at a file of another name tails <file>/Client.txt,
    # which cannot exist, so nothing is opened.
    rt = consented_runtime(tmp_path)
    core = Core(runtime=rt, log_path=str(secret), poll_s=0.02)
    try:
        assert core.log_path == secret / "Client.txt"
        assert core.start_tailing()
        time.sleep(0.2)
    finally:
        core.close()
    # The consent API path: an existing file not named Client.txt is refused
    # and the tailer path does not move.
    core = Core(runtime=consented_runtime(tmp_path / "b"), log_path=str(upper), poll_s=0.02)
    try:
        before = core.log_path
        for bad in (secret, dotted):
            with pytest.raises(ValueError):
                core.record_consent(True, path=str(bad))
            assert core.log_path == before
        core.record_consent(True, path=str(upper))
        assert core.tailer is not None and core.tailer.path == upper
        with open(upper, "ab") as fh:
            fh.write(b"2026/11/18 10:00:00 1 2 [INFO Client 1] hello\n")
        end = time.monotonic() + WAIT_S
        while not opened and time.monotonic() < end:
            time.sleep(0.02)
    finally:
        core.close()
    assert opened, "the CLIENT.TXT core opened its file"
    assert all(p.name.lower() == "client.txt" for p in opened), opened
    assert secret not in opened and dotted not in opened


def test_strict_branch_never_reads_steam_registry_or_library_file(tmp_path, no_steam):
    """A-03 strict branch: no server module names winreg or
    libraryfolders, and a consented core beside a findable Steam log (the
    Program Files root points at it) neither opens libraryfolders.vdf, nor
    touches winreg, nor finds the log."""
    log, opened = no_steam
    root = Path(__file__).resolve().parents[1]
    out = subprocess.run(["git", "grep", "-n", "-i", r"libraryfolders\|winreg", "--", "server"],
                         cwd=root, capture_output=True, text=True, check=False)
    assert out.stdout == "", out.stdout
    for name in ("steam_libraries", "parse_libraryfolders", "discover_client_log",
                 "_steam_roots_from_registry", "_steam_roots_from_env"):
        assert not hasattr(logfile, name), name
    assert not hasattr(core_mod, "discover_default")
    rt = consented_runtime(tmp_path)
    core = Core(runtime=rt, poll_s=0.02)
    try:
        assert core.locate_log() is None and core.start_tailing() is False
        for i in range(3):
            assert core.ensure_tailing(now=500.0 + 10 * i) is False
        assert core.tailer is None and core.log_path is None
    finally:
        core.close()
    assert opened == []
    assert log.is_file()  # it was there to be found; nothing looked


def test_unconfigured_core_shows_the_typed_path_row(tmp_path, no_steam):
    """With no typed path the Checks row "log" fails with the table's
    missing words and its fix names the typed path field in Settings."""
    rt = consented_runtime(tmp_path)
    core = Core(runtime=rt, poll_s=0.02)
    try:
        facts = core.diag_facts()
    finally:
        core.close()
    assert facts["log_found"] is False and facts["log_configured"] is False
    rows = {r["id"]: r for r in diag.checks(facts, time.time())}
    assert rows["log"]["status"] == diag.FAIL
    assert rows["log"]["detail"] == "No path set yet."
    assert rows["log"]["fix"] == diag.FIX_TYPE_PATH
    assert "Settings, Reading and web data" in rows["log"]["fix"]
    assert "by itself" not in rows["log"]["fix"]
