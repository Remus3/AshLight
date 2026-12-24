"""AUDIT-61-TEST-GUARD-LIVE (audit 2026-12-03 P2-7): the suite fails when a
test writes the dev host's live config/local.json or a quiet ops/runtime
player store. The kit guard (fleet_test_guard, never edited here) walks only
directories, so tests/live_guard.py watches the named files itself and reports
through the kit's own compare / verdict."""

from pathlib import Path

import pytest

import fleet_test_guard
import live_guard
from server.al import paths

ROOT = Path(__file__).resolve().parents[1]


def _run(gen):
    """Drive a started session guard generator through its teardown."""
    with pytest.raises(StopIteration):
        next(gen)


def test_kit_snapshot_skips_a_file_watch_path(tmp_path):
    """Why the row's watch=WATCH + ("config/local.json",) is not enough: the
    kit's snapshot only walks directories, so a file path watches nothing."""
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "local.json").write_text("{}\n", encoding="ascii")
    assert fleet_test_guard.snapshot(tmp_path, ("config/local.json",), ()) == {}


def test_live_files_list_holds_config_and_quiet_stores():
    files = set(live_guard.LIVE_FILES)
    assert "config/local.json" in files
    assert "ops/runtime/consent.json" in files
    for rel in files:
        assert rel == rel.strip() and not rel.startswith("/") and "\\" not in rel


def test_probe_write_to_local_json_fails_the_guard(tmp_path, monkeypatch):
    monkeypatch.delenv("FLEET_TEST_GUARD", raising=False)
    cfg = tmp_path / "config"
    cfg.mkdir()
    local = cfg / "local.json"
    local.write_text('{"web_data": false}\n', encoding="ascii")
    gen = live_guard.guard(tmp_path)
    next(gen)
    local.write_text('{"web_data": true, "contact": "x"}\n', encoding="ascii")
    with pytest.raises(pytest.fail.Exception) as err:
        next(gen)
    assert "config/local.json" in str(err.value)
    assert str(tmp_path) not in str(err.value)


def test_probe_new_consent_file_fails_the_guard(tmp_path, monkeypatch):
    monkeypatch.delenv("FLEET_TEST_GUARD", raising=False)
    gen = live_guard.guard(tmp_path)
    next(gen)
    rt = tmp_path / "ops" / "runtime"
    rt.mkdir(parents=True)
    (rt / "consent.json").write_text("{}\n", encoding="ascii")
    with pytest.raises(pytest.fail.Exception) as err:
        next(gen)
    assert "created 1" in str(err.value)


def test_untouched_files_pass(tmp_path, monkeypatch):
    monkeypatch.delenv("FLEET_TEST_GUARD", raising=False)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "local.json").write_text("{}\n", encoding="ascii")
    rt = tmp_path / "ops" / "runtime"
    rt.mkdir(parents=True)
    (rt / "run_history.json").write_text("{}\n", encoding="ascii")
    gen = live_guard.guard(tmp_path)
    next(gen)
    # A store the live core rewrites in play is not watched.
    (rt / "run_history.json").write_text('{"runs": []}\n', encoding="ascii")
    _run(gen)


def test_guard_off_switch(tmp_path, monkeypatch):
    monkeypatch.setenv("FLEET_TEST_GUARD", "off")
    (tmp_path / "config").mkdir()
    local = tmp_path / "config" / "local.json"
    gen = live_guard.guard(tmp_path)
    next(gen)
    local.write_text("{}\n", encoding="ascii")
    _run(gen)


def test_conftest_installs_the_live_files_guard():
    text = (ROOT / "tests" / "conftest.py").read_text("ascii")
    assert "live_guard.install(globals(), root=ROOT)" in text
    assert "fleet_test_guard.install(globals()" in text


def test_the_suite_never_finds_the_real_installed_copy(monkeypatch):
    """LIVE-DATA-INSTALLED: with no AL_RUNTIME_DIR and the computer's own
    folders, a live-mode test still gets no installed copy."""
    for key in (paths.HOME_ENV, paths.RUNTIME_ENV):
        monkeypatch.delenv(key, raising=False)
    assert paths.installed_data_dir.hides == (
        paths.sidecar_root() / paths.INSTALL_DIR, paths.default_home())
    assert paths.installed_data_dir() is None


def test_hiding_drops_only_the_named_homes(tmp_path):
    real, scratch = tmp_path / "real", tmp_path / "scratch"
    found = {"real": real / "data", "scratch": scratch / "data", "none": None}
    find = live_guard.hiding(found.get, [real])
    assert find("real") is None and find("none") is None
    assert find("scratch") == scratch / "data"
