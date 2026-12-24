"""TEST-FLAKE: the live loop tick's own control files are ignored by the
fleet test guard (extra_ignore), the stop sentinels and every other control
file are still watched."""

import fnmatch
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import fleet_test_guard  # noqa: E402
import loop_base  # noqa: E402
import conftest  # noqa: E402
import ledger_rotate  # noqa: E402

IGNORE = fleet_test_guard.IGNORE + conftest.LOOP_TICK_STATE


def ignored(rel):
    return any(fnmatch.fnmatchcase(rel.lower(), g.lower()) for g in IGNORE)


def test_every_tick_state_path_is_ignored():
    rels = [loop_base.ITEMS_REL / "X-1.json", loop_base.WATCH_REL, loop_base.ORDERS_REL,
            loop_base.BACKOFF_REL, loop_base.GATE_CACHE_REL, loop_base.PUSH_WORKER_REL,
            loop_base.PUSH_LAST_REL, loop_base.CONTROL_REL / ledger_rotate.MARKER,
            loop_base.LOCK_REL, loop_base.MERGE_LOCK_REL,
            loop_base.ADJ_LOCKS_REL, loop_base.ADJ_LOCKS_REL / "X-1.lock" / "pid"]
    for rel in rels:
        assert ignored(rel.as_posix()), rel


def test_sentinels_and_other_control_files_stay_watched():
    for rel in ("ops/loop/control/HALT", "ops/loop/control/SESSION_HALT",
                "ops/loop/control/headless_route_override.json",
                "moon_sync_outbox/AL-note.txt"):
        assert not ignored(rel), rel


def test_snapshot_skips_a_mid_suite_loop_item(tmp_path):
    ctl = tmp_path / "ops" / "loop" / "control"
    (ctl / "loop_items").mkdir(parents=True)
    before = fleet_test_guard.snapshot(tmp_path, ignore=IGNORE)
    (ctl / "loop_items" / "TC-DELTA.json").write_text("{}\n", encoding="ascii")
    (ctl / "gate_verdicts.json").write_text("{}\n", encoding="ascii")
    after = fleet_test_guard.snapshot(tmp_path, ignore=IGNORE)
    assert fleet_test_guard.verdict(*fleet_test_guard.compare(before, after)) == ""
    (ctl / "HALT").write_text("", encoding="ascii")
    after = fleet_test_guard.snapshot(tmp_path, ignore=IGNORE)
    assert "created 1" in fleet_test_guard.verdict(*fleet_test_guard.compare(before, after))


def test_loop_lock_dir_pid_is_ignored():
    # TEST-GUARD-LOOP-LOCK: the tick's lock is a directory holding a pid
    # file; the kit's "*.lock" glob matches only a file named *.lock.
    for rel in ("ops/loop/control/loop.lock", "ops/loop/control/loop.lock/pid",
                (loop_base.LOCK_REL / "pid").as_posix(),
                (loop_base.MERGE_LOCK_REL / "pid").as_posix()):
        assert ignored(rel), rel


def test_tick_lock_deleted_mid_suite_passes_halt_change_fails(tmp_path):
    ctl = tmp_path / "ops" / "loop" / "control"
    (ctl / "loop.lock").mkdir(parents=True)
    (ctl / "loop.lock" / "pid").write_text("1234\n", encoding="ascii")
    (ctl / "HALT").write_text("", encoding="ascii")
    before = fleet_test_guard.snapshot(tmp_path, ignore=IGNORE)
    (ctl / "loop.lock" / "pid").unlink()
    (ctl / "loop.lock").rmdir()
    after = fleet_test_guard.snapshot(tmp_path, ignore=IGNORE)
    assert fleet_test_guard.verdict(*fleet_test_guard.compare(before, after)) == ""
    (ctl / "HALT").write_text("stop\n", encoding="ascii")
    after = fleet_test_guard.snapshot(tmp_path, ignore=IGNORE)
    assert fleet_test_guard.verdict(*fleet_test_guard.compare(before, after)) != ""


def test_a_claim_mid_suite_passes_the_guard(tmp_path):
    hold = tmp_path / loop_base.WAVE_OWNED_REL
    lock = hold.with_suffix(".lock")
    side = lock.with_name(f".{lock.name}.new.0123abcd")
    hold.parent.mkdir(parents=True)
    hold.write_text("{}\n", encoding="ascii")
    before = fleet_test_guard.snapshot(tmp_path, ignore=IGNORE)
    hold.write_text('{"prefixes": ["a.py"]}\n', encoding="ascii")
    for folder in (lock, side):
        folder.mkdir()
        (folder / "pid").write_text("1234\n", encoding="ascii")
    hold.with_name(f"{hold.name}.1234.tmp").write_text("{}\n", encoding="ascii")
    after = fleet_test_guard.snapshot(tmp_path, ignore=IGNORE)
    assert fleet_test_guard.verdict(*fleet_test_guard.compare(before, after)) == ""
    hold.unlink()  # the last release removes the file
    after = fleet_test_guard.snapshot(tmp_path, ignore=IGNORE)
    assert fleet_test_guard.verdict(*fleet_test_guard.compare(before, after)) == ""
