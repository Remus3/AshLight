"""AUDIT-61-TEST-GUARD-LIVE (audit 2026-12-03 P2-7): a session guard over the
dev host's live config/local.json and the ops/runtime player stores that stay
quiet beside a live core (each written only on the player's click or key).

The kit guard (ops/fleet_kit/fleet_test_guard.py, never edited here) walks
only directories, so a file in its `watch` watches nothing, and watching all
of ops/runtime would false-fail on the files a live core rewrites every tick.
This guard stats the named files itself and reports through the kit's own
compare / verdict, so the message keeps the kit's shape (counts and
tree-relative paths only). FLEET_TEST_GUARD=off turns it off as it does the
kit guard (never in a gate run).

Not watched: stores a live core rewrites by itself in play (run history, map
ladder, price watch, zone visits, session summaries, hints, Kindler tabs),
the token and every pid / alive / request file.

LIVE-DATA-INSTALLED: install() also hides this computer's own installed copy
from the test process. paths.installed_data_dir() is None only under
AL_RUNTIME_DIR, so a test that runs a live tool or watch source without it
would otherwise read the player's real data. A copy a test makes under
tmp_path is still found. A child process a test starts is not covered: pass
it --file or AL_RUNTIME_DIR."""

import os
from pathlib import Path

import pytest

import fleet_test_guard
from server.al import paths

LIVE_FILES = (
    "config/local.json",                    # web_data, contact, character
    "ops/runtime/consent.json",             # the Client.txt opt-in (0003)
    "ops/runtime/worn_gear.json",           # button or wear key (0052)
    "ops/runtime/ui_layout.json",           # collapse click (0082)
    "ops/runtime/saved_searches.json",      # Save click (0036 amendment)
    "ops/runtime/verdicts.json",            # Worked / Refused click (0040)
    "ops/runtime/theorycraft/weights.json",  # weight edit (TC-EVAL)
)


def _off():
    return (os.environ.get("FLEET_TEST_GUARD") or "").strip().lower() == "off"


def snapshot(root, files=LIVE_FILES):
    """{relpath: (size, mtime_ns)} for each named file that exists."""
    root = Path(root)
    out = {}
    for rel in files:
        try:
            st = (root / rel).stat()
        except OSError:
            continue
        out[rel] = (st.st_size, st.st_mtime_ns)
    return out


def guard(root, files=LIVE_FILES):
    """The session guard body: snapshot, yield, fail on any change."""
    if _off():
        yield
        return
    before = snapshot(root, files)
    yield
    msg = fleet_test_guard.verdict(
        *fleet_test_guard.compare(before, snapshot(root, files), inflow=()))
    if msg:
        pytest.fail(msg, pytrace=False)


def hiding(find, homes):
    """`find` (paths.installed_data_dir) that never returns the data folder
    of one of `homes`, the real install homes."""
    homes = tuple(homes)

    def installed_data_dir(environ=None):
        data = find(environ)
        return None if data is not None and data.parent in homes else data
    installed_data_dir.hides = homes
    return installed_data_dir


def hide_installed_copy():
    """Put hiding() in place of paths.installed_data_dir, once per process."""
    if not hasattr(paths.installed_data_dir, "hides"):
        paths.installed_data_dir = hiding(
            paths.installed_data_dir,
            (paths.sidecar_root() / paths.INSTALL_DIR, paths.default_home()))


def install(ns, root, files=LIVE_FILES):
    """Add the autouse session fixture to a conftest's globals() and hide the
    computer's own installed copy."""
    hide_installed_copy()
    root = Path(root)

    @pytest.fixture(scope="session", autouse=True)
    def _al_live_files_guard():
        yield from guard(root, files)

    ns["_al_live_files_guard"] = _al_live_files_guard
    return ns
