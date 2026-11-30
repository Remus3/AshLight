"""FV-UPDATE-INSTALL (decision 0102, operator order 2026-11-29): the
demo-instance probe of the install / update feature verify.

A scratch installed home is laid out under tmp_path with the installer's
own writers (marker, last-update report): <home>/install.json names 0.4.0
with 0.3.9 kept, and <home>/app/0.4.0/ is a payload copy of this checkout's
server/ package, config/ (never config/local*.json) and boot.py. Then, run
from that payload through boot.py (no AL_HOME: the marker two levels above
the payload root makes it an installed copy):

- `installer status` must read the version, the previous version and the
  last update result;
- the isolated demo core (decision 0049, `--demo tests/fixtures/demo
  --port 0`) is proven with the hello handshake (decision 0054), and its
  Checks (the report built from diag.view, GET /api/report) must show the
  Installed copy row with version, previous and the last update. Stopped
  through its scratch stop.request.

Never the live install, the live core, config/local.json or a real
Client.txt; no network (web data is off in a demo).
"""

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from capture_util import NO_WINDOW, _child_env  # noqa: E402
from ci_timing import ci_scale  # noqa: E402
from demo_kit import Demo  # noqa: E402

from server.al import hello, paths  # noqa: E402
from server.al.install import home as homemod  # noqa: E402
from server.al.install import switch  # noqa: E402

pytestmark = [pytest.mark.server, pytest.mark.xdist_group("fv_update_install")]

VERSION = "0.4.0"
PREVIOUS = "0.3.9"
_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "local*.json", "*.bak")


def _payload(home, version):
    root = home / "app" / version
    root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "server", root / "server", ignore=_IGNORE)
    shutil.copytree(ROOT / "config", root / "config", ignore=_IGNORE)
    shutil.copy2(ROOT / "boot.py", root / "boot.py")
    return root


@pytest.fixture(scope="module")
def installed(tmp_path_factory):
    home = tmp_path_factory.mktemp("fv_update_install") / "Home"
    home.mkdir()
    now = datetime.now(timezone.utc)
    payload = _payload(home, VERSION)
    (home / "app" / PREVIOUS).mkdir(parents=True, exist_ok=True)
    doc = homemod.new_marker(VERSION, "3.12.7", "39.2.7", now=now - timedelta(days=3))
    doc.update(previous=PREVIOUS, pending_confirm=False)
    homemod.write_marker(home, doc)
    switch.add_line(home, f"switched from {PREVIOUS} to {VERSION}; waiting", "apply",
                    switch.SWITCHED, VERSION, PREVIOUS, now=now - timedelta(hours=2))
    return home, payload


def _env(sidecar):
    env = _child_env(sidecar)
    env.pop(paths.HOME_ENV, None)
    return env


def _status(installed, tmp_path):
    home, payload = installed
    r = subprocess.run([sys.executable, str(payload / "boot.py"), "server.al.install",
                        "status"], cwd=str(payload), env=_env(tmp_path / "sidecar"),
                       capture_output=True, text=True, timeout=ci_scale(60),
                       creationflags=NO_WINDOW)
    assert r.returncode == 0, r.stdout + r.stderr
    assert str(home) not in r.stdout
    return dict(ln.split(": ", 1) for ln in r.stdout.splitlines() if ": " in ln)


def test_status_from_payload_reads_version_and_previous(installed, tmp_path):
    fields = _status(installed, tmp_path)
    assert fields["mode"] == "installed"
    assert fields["version"] == VERSION
    assert fields["previous"] == PREVIOUS


def test_status_from_payload_reads_the_last_update_result(installed, tmp_path):
    fields = _status(installed, tmp_path)
    last = fields.get("last_update", "")
    assert "switched" in last and VERSION in last and PREVIOUS in last
    # FIX-FV-UPDATE-INSTALL-1: the Checks row's words plus the stamp only
    assert last.startswith(f"switched from {PREVIOUS} to {VERSION}, at "), last
    assert "waiting" not in last


def _start_payload_demo(sidecar, payload):
    """Demo.__init__ starts `-m server.al` from ROOT; swap in the payload
    command for the one Popen call it makes."""
    real = subprocess.Popen

    def popen(argv, **kw):
        if argv[1:3] == ["-m", "server.al"]:
            argv = [argv[0], str(payload / "boot.py"), "server.al"] + list(argv[3:])
            kw["cwd"] = str(payload)
            kw["env"] = _env(sidecar)
        return real(argv, **kw)

    subprocess.Popen = popen
    try:
        return Demo(sidecar)
    finally:
        subprocess.Popen = real


@pytest.mark.slow  # starts and stops one real demo core process (about 1.5 s)
def test_demo_from_payload_proves_hello_and_shows_installed_copy_row(installed,
                                                                       tmp_path):
    home, payload = installed
    d = _start_payload_demo(tmp_path / "sidecar", payload)
    try:
        assert d.port and d.scratch, "no URL / scratch line: " + " | ".join(d.seen[-20:])
        assert hello.verify(d.port, d.token, timeout=ci_scale(10))
        assert not hello.verify(d.port, d.token + "x")
        # the demo runs from the payload, not the checkout
        status, body, _ = d.call("GET", "/api/report")
        assert status == 200, body
        text = body["report"]
        line = next((ln for ln in text.splitlines() if "Installed copy:" in ln), None)
        assert line is not None, text
        assert line.startswith("[ok] Installed copy: ")
        assert f"Version {VERSION}, previous {PREVIOUS} kept." in line
        assert f"Last update: switched from {PREVIOUS} to {VERSION}" in line
        assert str(home) not in text and str(tmp_path) not in text
        # the demo wrote nothing into the home's data folder
        assert not (home / paths.DATA_DIR / "local.json").exists()
    finally:
        d.stop()
    assert d.proc.poll() is not None


def test_every_fail_names_a_filed_fix_row():
    """Each FAIL carries a FIX-FV-UPDATE-INSTALL-<n> id in its xfail reason;
    that id is a row of ROADMAP.md or docs/roadmap/new|archive, and a row
    file still in new/ lints clean."""
    sys.path.insert(0, str(ROOT / "tools"))
    import roadmap
    src = Path(__file__).read_text(encoding="ascii")
    ids = set(re.findall(r'reason="(FIX-FV-UPDATE-INSTALL-\d+):', src))
    # an empty set is fine once every filed fix has landed (its xfail gone)
    rows = {r["id"] for r in roadmap.load_rows(ROOT)} | roadmap.used_ids(ROOT)
    assert ids <= rows, sorted(ids - rows)
    for iid in ids:
        f = ROOT / "docs" / "roadmap" / "new" / f"{iid}.md"
        if f.is_file():
            rel = f"docs/roadmap/new/{iid}.md"
            assert roadmap.new_file_problems(rel, f.read_text(encoding="ascii")) == []


def test_payload_copy_holds_no_local_config(installed):
    _, payload = installed
    assert not list((payload / "config").glob("local*.json"))
    assert json.loads((installed[0] / "install.json").read_text(encoding="ascii"))[
        "version"] == VERSION
    assert os.path.isfile(payload / "boot.py")
