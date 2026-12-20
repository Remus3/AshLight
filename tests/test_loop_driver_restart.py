"""LOOP-DRIVER-REBOOT: the loop tick relaunches a stale lane driver.

The writer of ops/loop/control/progress/lane-driver.json died with a reboot
and nothing brought it back. The tick step tools/loop_steps/driver_restart.py
relaunches it when that file is stale past 2x its own eta_s (FLEET item 12)
and neither HALT nor STOP_DRIVER exists. Every root lives under tmp_path and
the launcher is a stub, so no test starts a process.
"""

import datetime as dt
import importlib
import json
import sys
import time
import types
from pathlib import Path

ROOT =Path(__file__).resolve().parent.parent
for _p in (str(ROOT), str(ROOT / "tools")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

step = importlib.import_module("loop_steps.driver_restart")
import lane_driver_launch  # noqa: E402

NOW = time.mktime(dt.datetime(2026, 12, 12, 9, 0, 0).timetuple())
PROGRESS = Path("ops/loop/control/progress/lane-driver.json")


class Launcher:
    def __init__(self, pid=4242):
        self.pid, self.calls = pid, []

    def __call__(self, root):
        self.calls.append(Path(root))
        return self.pid


def write_progress(root, age_s, eta_s=60, status="running"):
    stamp = dt.datetime.fromtimestamp(NOW - age_s).astimezone().isoformat(timespec="seconds")
    p = Path(root) / PROGRESS
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"task": "lane-driver", "pct": 0, "step": "tick",
                             "eta_s": eta_s, "status": status, "updated": stamp}) + "\n",
                 encoding="ascii")


def make_tick(root, launcher, now=NOW, dry=False):
    clock = {"t": now}
    d = types.SimpleNamespace(clock=lambda: clock["t"], lane_driver_launch=launcher)
    log = []
    tick = types.SimpleNamespace(root=Path(root), d=d, dry=dry, halted=False,
                                 step=log.append, log=log)
    tick.clock = clock
    return tick


STALE = 11 * 3600  # the 2026-12-11 reboot: about 11 h without an update


def test_stale_file_relaunches_exactly_once(tmp_path):
    write_progress(tmp_path, STALE)
    la = Launcher()
    tick = make_tick(tmp_path, la)
    line = step.pre_halt(tick)
    assert la.calls == [tmp_path]
    assert "relaunched" in line and "4242" in line
    # the same stale file on the next ticks: no second launch, no second line
    for k in range(1, 4):
        tick.clock["t"] = NOW + k * 900
        assert step.pre_halt(tick) is None
    assert len(la.calls) == 1


def test_no_relaunch_while_halt(tmp_path):
    write_progress(tmp_path, STALE)
    (tmp_path / "ops/loop/control/HALT").write_text("", encoding="ascii")
    la = Launcher()
    assert step.pre_halt(make_tick(tmp_path, la)) is None
    assert la.calls == []


def test_no_relaunch_while_stop_driver(tmp_path):
    write_progress(tmp_path, STALE)
    stop = tmp_path / "ops/loop/control/STOP_DRIVER"
    stop.parent.mkdir(parents=True, exist_ok=True)
    stop.write_text("", encoding="ascii")
    la = Launcher()
    tick = make_tick(tmp_path, la)
    for k in range(4):  # however long the freeze lasts
        tick.clock["t"] = NOW + k * step.RETRY_S
        assert step.pre_halt(tick) is None
    assert la.calls == []
    # without the file the same stale driver is relaunched
    stop.unlink()
    assert "relaunched" in step.pre_halt(tick)
    assert la.calls == [tmp_path]


def test_old_stop_path_no_longer_counts(tmp_path):
    # STOP-DRIVER-SIDECAR: one path, the one the driver itself stops on
    write_progress(tmp_path, STALE)
    old = tmp_path / "ops/runtime/STOP_DRIVER"
    old.parent.mkdir(parents=True, exist_ok=True)
    old.write_text("", encoding="ascii")
    la = Launcher()
    assert "relaunched" in step.pre_halt(make_tick(tmp_path, la))
    assert la.calls == [tmp_path]


def test_no_relaunch_while_fresh(tmp_path):
    write_progress(tmp_path, 30, eta_s=60)
    la = Launcher()
    assert step.pre_halt(make_tick(tmp_path, la)) is None
    assert la.calls == []


def test_no_relaunch_within_floor(tmp_path):
    # past 2x a short eta_s but inside the floor: a long driver pass is not death
    write_progress(tmp_path, 10 * 60, eta_s=60)
    la = Launcher()
    assert step.pre_halt(make_tick(tmp_path, la)) is None
    assert la.calls == []


def test_no_file_no_relaunch(tmp_path):
    la = Launcher()
    assert step.pre_halt(make_tick(tmp_path, la)) is None
    assert la.calls == []


def test_dry_run_launches_nothing(tmp_path):
    write_progress(tmp_path, STALE)
    la = Launcher()
    assert step.pre_halt(make_tick(tmp_path, la, dry=True)) is None
    assert la.calls == []


def test_fresh_update_after_relaunch_rearms(tmp_path):
    write_progress(tmp_path, STALE)
    la = Launcher()
    tick = make_tick(tmp_path, la)
    step.pre_halt(tick)
    # the driver came back, wrote, then died again: a new stale stamp relaunches
    tick.clock["t"] = NOW + 2 * 86400
    write_progress(tmp_path, STALE - 86400)
    assert step.pre_halt(tick) is not None
    assert len(la.calls) == 2


def test_retry_after_failed_relaunch(tmp_path):
    write_progress(tmp_path, STALE)
    la = Launcher()
    tick = make_tick(tmp_path, la)
    step.pre_halt(tick)
    tick.clock["t"] = NOW + step.RETRY_S + 1
    assert step.pre_halt(tick) is not None
    assert len(la.calls) == 2


def test_missing_launcher_logged_once(tmp_path):
    write_progress(tmp_path, STALE)
    tick = make_tick(tmp_path, lambda root: None)
    line = step.pre_halt(tick)
    assert line and "not found" in line
    tick.clock["t"] = NOW + 900
    assert step.pre_halt(tick) is None


def test_launcher_error_is_one_line(tmp_path):
    write_progress(tmp_path, STALE)

    def boom(root):
        raise OSError("denied")

    line = step.pre_halt(make_tick(tmp_path, boom))
    assert line and "failed" in line and "denied" in line


def test_foreign_root_without_seam_starts_nothing(tmp_path):
    write_progress(tmp_path, STALE)
    d = types.SimpleNamespace(clock=lambda: NOW)
    tick = types.SimpleNamespace(root=tmp_path, d=d, dry=False, halted=False,
                                 step=lambda s: None)
    assert step.pre_halt(tick) is None


# ---------------------------------------------------------------- launcher

def test_find_launcher_in_sidecar_scratch(tmp_path):
    env = {"AL_SIDECAR_ROOT": str(tmp_path)}
    assert lane_driver_launch.find(env) is None
    folder = tmp_path / "Scratch" / "lane_driver"
    folder.mkdir(parents=True)
    (folder / "lane_driver.py").write_text("", encoding="ascii")
    (folder / "launch.py").write_text("", encoding="ascii")
    assert lane_driver_launch.find(env) == folder / "launch.py"


def test_find_launcher_beside_driver_anywhere_in_scratch(tmp_path):
    env = {"AL_SIDECAR_ROOT": str(tmp_path)}
    folder = tmp_path / "Scratch" / "loop"
    folder.mkdir(parents=True)
    (folder / "launch.py").write_text("", encoding="ascii")
    assert lane_driver_launch.find(env) is None  # a launch.py with no driver beside it
    (folder / "lane_driver.py").write_text("", encoding="ascii")
    assert lane_driver_launch.find(env) == folder / "launch.py"


def test_launch_is_detached_and_console_free(tmp_path):
    env = {"AL_SIDECAR_ROOT": str(tmp_path)}
    folder = tmp_path / "Scratch" / "lane_driver"
    folder.mkdir(parents=True)
    (folder / "lane_driver.py").write_text("", encoding="ascii")
    (folder / "launch.py").write_text("", encoding="ascii")
    seen = {}

    def popen(argv, **kw):
        seen.update(argv=argv, **kw)
        return types.SimpleNamespace(pid=77)

    assert lane_driver_launch.launch(environ=env, popen=popen) == 77
    assert Path(seen["argv"][-1]) == folder / "launch.py"
    assert seen["cwd"] == str(folder)
    assert seen["stdin"] is lane_driver_launch.subprocess.DEVNULL
    assert seen["creationflags"] & lane_driver_launch.NO_WINDOW == lane_driver_launch.NO_WINDOW
    assert seen["creationflags"] & lane_driver_launch.DETACHED == lane_driver_launch.DETACHED


def test_launch_without_launcher_is_none(tmp_path):
    env = {"AL_SIDECAR_ROOT": str(tmp_path)}
    assert lane_driver_launch.launch(environ=env, popen=None) is None


def test_no_absolute_path_in_new_sources():
    for rel in ("tools/lane_driver_launch.py", "tools/loop_steps/driver_restart.py"):
        text = (ROOT / rel).read_text(encoding="ascii")
        assert ":\\" not in text and ":/" not in text.replace("http://", "")
