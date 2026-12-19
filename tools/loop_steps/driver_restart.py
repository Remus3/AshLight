"""LOOP-DRIVER-REBOOT: the loop tick relaunches a stale lane driver.

The lane driver writes ops/loop/control/progress/lane-driver.json. A reboot
kills it and the scheduled tick had no restart path, so the file sat STALE
until a session relaunched the driver by hand. This step is that restart.

pre_halt(tick): never on a dry run; nothing while ops/loop/control/HALT or
  ops/loop/control/STOP_DRIVER exists (both still pause the driver); the old
  ops/runtime/STOP_DRIVER is honoured for one cycle (STOP-DRIVER-PATH). With
  progress/lane-driver.json present and its "updated" older than
  max(2 x its own eta_s, FLOOR_S) (FLEET item 12 stale rule; the floor keeps
  one long driver pass from starting a second driver), the step starts the
  driver through tools/lane_driver_launch.py (detached, console-free) and
  returns ONE tick line. The relaunch is recorded in STATE_REL
  {"updated": <the stale stamp>, "at": <epoch>, "pid"}; the same stale stamp
  is relaunched again only after RETRY_S (a launch that did not come back),
  and a new stale stamp (the driver came back and died again) re-arms it.
  A missing launcher or a launch error is one line, recorded the same way.

Seam: tick.d.lane_driver_launch(root) -> pid | None. When tick.d lacks it,
the default (lane_driver_launch.launch) is used only when tick.root is this
checkout (hermetic rule, tools/loop_steps). Every path is under tick.root or
resolved by server/al/paths.py. This module never imports al_loop. Python
stdlib only.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
for _p in (str(ROOT), str(TOOLS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import loop_base  # noqa: E402

CONTROL = Path("ops/loop/control")
PROGRESS_REL = CONTROL / "progress" / "lane-driver.json"
HALT_REL = CONTROL / "HALT"
STOP_REL = CONTROL / "STOP_DRIVER"
OLD_STOP_REL = Path("ops/runtime/STOP_DRIVER")  # STOP-DRIVER-PATH: one cycle, then drop
STATE_REL = Path("ops/runtime/watch/lane_driver_restart.json")
DEFAULT_ETA_S = 900  # one scheduled tick (PT15M) when the file names no eta_s
FLOOR_S = 1800
RETRY_S = 3600
LINE_MAX = 160


def _same(a, b):
    try:
        return Path(a).resolve() == Path(b).resolve()
    except (OSError, TypeError, ValueError):
        return False


def _default_launch(root):
    import lane_driver_launch
    return lane_driver_launch.launch()


def _launcher(tick):
    fn = getattr(tick.d, "lane_driver_launch", None)
    if callable(fn):
        return fn
    return _default_launch if _same(tick.root, ROOT) else None


def stale_for(doc, now):
    """Seconds past the stale limit (> 0 = stale), or None (unreadable)."""
    if not isinstance(doc, dict):
        return None
    updated = loop_base.epoch_of(doc.get("updated"))
    if updated is None:
        return None
    try:
        eta = float(doc.get("eta_s") or 0)
    except (TypeError, ValueError):
        eta = 0.0
    if eta <= 0:
        eta = DEFAULT_ETA_S
    return (now - updated) - max(2 * eta, FLOOR_S)


def pre_halt(tick):
    if getattr(tick, "dry", False):
        return None
    root = Path(tick.root)
    if getattr(tick, "halted", False) or any(
            (root / rel).exists() for rel in (HALT_REL, STOP_REL, OLD_STOP_REL)):
        return None
    doc = loop_base.read_json(root / PROGRESS_REL, None)
    now = tick.d.clock()
    over = stale_for(doc, now)
    if over is None or over <= 0:
        return None
    launch = _launcher(tick)
    if launch is None:
        return None
    stamp = str(doc.get("updated"))
    state = loop_base.read_json(root / STATE_REL, None)
    state = state if isinstance(state, dict) else {}
    try:
        last = float(state.get("at") or 0)
    except (TypeError, ValueError):
        last = 0.0
    if state.get("updated") == stamp and now - last < RETRY_S:
        return None
    age_min = int((now - loop_base.epoch_of(stamp)) // 60)
    try:
        pid = launch(root)
    except Exception as exc:  # noqa: BLE001 - one tick line, never a stopped tick
        pid, line = None, f"lane driver: stale {age_min} min, relaunch failed: {type(exc).__name__}: {exc}"
    else:
        if pid is None:
            line = f"lane driver: stale {age_min} min, launcher not found in the sidecar Scratch"
        else:
            line = f"lane driver: stale {age_min} min, relaunched (pid {pid})"
    loop_base.atomic_write(root / STATE_REL, json.dumps(
        {"updated": stamp, "at": now, "pid": pid}, indent=1, sort_keys=True) + "\n")
    return loop_base.ascii_text(line, LINE_MAX)
