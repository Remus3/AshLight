"""TC-BRIDGE: the stdio JSON bridge client (server/al/theorycraft/bridge.py)
and our own Lua bridge script (bridge.lua).

Protocol, lazy start, timeout kill, crash restart with state replay and the
"component absent" path run against a Python fake of the Lua side
(tests/fixtures/tc_bridge/fake_bridge.py), so they need no LuaJIT. The live
tests drive the real pinned PoB checkout via luajit.exe and SKIP cleanly when
that optional component is absent (decision 0018, decision 0022).
"""

import functools
import os
import re
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import tc_pin  # noqa: E402

from server.al import exepin, logs, prio  # noqa: E402
from server.al.core import Core  # noqa: E402
from server.al.theorycraft import bridge, calcwire, codec, model, refused  # noqa: E402
from tc_eval_fixtures import ADVANCED_RING, EVAL_BUILD_XML, RARE_GLOVES  # noqa: E402
import tc_live_util  # noqa: E402
from tc_live_util import LIVE_CALC  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "tc_bridge"
FAKE = FIX / "fake_bridge.py"
LUA = ROOT / "server" / "al" / "theorycraft" / "bridge.lua"


@pytest.fixture(autouse=True)
def _nothing_refused():
    refused.clear()
    yield
    refused.clear()


def _fake(tmp_path, **kw):
    marker = tmp_path / "starts.txt"
    env = dict(os.environ)
    env["ALB_FAKE_MARKER"] = str(marker)
    kw.setdefault("timeout", 10.0)
    b = bridge.Bridge([sys.executable, "-I", str(FAKE)], cwd=str(tmp_path),
                      env=env, env_allow=("ALB_FAKE_MARKER",), **kw)
    return b, marker


def _starts(marker):
    try:
        return marker.read_text(encoding="ascii").count("start")
    except OSError:
        return 0


# --- protocol -------------------------------------------------------------

def test_lazy_start_then_round_trip(tmp_path):
    b, marker = _fake(tmp_path)
    try:
        assert not b.running()
        assert _starts(marker) == 0  # nothing spawned before first need
        assert b.load_build("<PathOfBuilding2/>") == {"loaded": True}
        assert b.running()
        assert b.set_item("Rarity: Rare\nGale Bite\nShort Bow") == {"slot": "Weapon 1"}
        out = b.outputs()
        assert out["Life"] == 1010 and out["TotalDPS"] == 123.5
        assert b.outputs(["Life"]) == {"Life": 1010}
        assert _starts(marker) == 1
    finally:
        b.close()
    assert not b.running()


def test_error_reply_raises_bridge_error(tmp_path):
    b, _ = _fake(tmp_path)
    try:
        with pytest.raises(bridge.BridgeError, match="no build loaded"):
            b.outputs()
        assert b.running()  # a reported error does not kill the bridge
        assert b.request("ping") == {"pong": True}
    finally:
        b.close()


def test_noise_lines_on_stdout_are_ignored(tmp_path):
    # the fake prints a non-frame line before its ready frame
    b, _ = _fake(tmp_path)
    try:
        assert b.request("ping") == {"pong": True}
    finally:
        b.close()


def test_rejects_bad_arguments(tmp_path):
    b, marker = _fake(tmp_path)
    with pytest.raises(ValueError):
        b.load_build("")
    with pytest.raises(ValueError):
        b.set_item("   ")
    with pytest.raises(ValueError):
        b.outputs("Life")  # keys must be a list of names
    assert _starts(marker) == 0


# --- timeout kill and crash restart ----------------------------------------

def test_timeout_kills_the_process_and_next_call_restarts(tmp_path):
    b, marker = _fake(tmp_path, timeout=0.5)
    try:
        b.request("ping")
        proc = b._proc
        t0 = time.monotonic()
        with pytest.raises(bridge.BridgeTimeout):
            b.request("sleep")
        assert time.monotonic() - t0 < 5
        assert proc.poll() is not None  # killed, not left hanging
        assert not b.running()
        assert b.request("ping") == {"pong": True}
        assert _starts(marker) == 2
    finally:
        b.close()


# TC-BRIDGE-SEND-TIMEOUT: a fake child that is ready and then never reads stdin
DEAF_CHILD = r"""
import json, sys, time
sys.stdout.write("ALB1 " + json.dumps({"id": 0, "ok": True, "result": {}}) + "\n")
sys.stdout.flush()
time.sleep(120)
"""


def test_a_child_that_stops_reading_times_out_the_write(tmp_path):
    script = tmp_path / "deaf.py"
    script.write_text(DEAF_CHILD, encoding="ascii")
    b = bridge.Bridge([sys.executable, "-I", str(script)], cwd=str(tmp_path),
                      timeout=1.0)
    raised = []

    def load():
        try:
            b.load_build("<x>" + "a" * (8 << 20) + "</x>")  # fills the pipe
        except Exception as exc:
            raised.append(exc)

    caller = threading.Thread(target=load, daemon=True)
    closer = threading.Thread(target=b.close, daemon=True)
    proc = None
    try:
        t0 = time.monotonic()
        caller.start()
        while proc is None and time.monotonic() - t0 < 10:
            proc = b._proc
            time.sleep(0.01)
        caller.join(10)
        assert not caller.is_alive(), "the write blocked past its timeout"
        assert time.monotonic() - t0 < 8
        assert len(raised) == 1 and isinstance(raised[0], bridge.BridgeTimeout)
        assert proc.poll() is not None  # killed
        assert not b.running()  # and not restarted
        closer.start()
        closer.join(5)
        assert not closer.is_alive()
    finally:
        if caller.is_alive() and proc is not None:
            proc.kill()  # a red run must not leave the child behind
            caller.join(10)


def test_crash_restarts_and_replays_build_and_items(tmp_path):
    b, marker = _fake(tmp_path)
    try:
        b.load_build("<PathOfBuilding2/>")
        b.set_item("item one")
        b.set_item("item two")
        b._proc.kill()  # the bridge dies between calls
        b._proc.wait(5)
        out = b.outputs(["Life"])
        assert out == {"Life": 1020}  # build and both items replayed
        assert _starts(marker) == 2
    finally:
        b.close()


def test_crash_replays_the_raised_gear_and_a_new_build_drops_it(tmp_path):
    """BUILD-NUMBERS-TRUTH: a restart mid comparison never mixes a raised
    item with gear loaded as it is."""
    b, _ = _fake(tmp_path)
    try:
        b.load_build("<PathOfBuilding2/>")
        assert b.raise_gear_quality() == 2
        b._proc.kill()
        b._proc.wait(5)
        assert b.outputs(["Raised"]) == {"Raised": True}
        b.load_build("<PathOfBuilding2/>")
        b._proc.kill()
        b._proc.wait(5)
        assert b.outputs(["Raised"]) == {}
    finally:
        b.close()


# --- a request that did not end cleanly never changes a later answer -------
# (BUILD-NUMBERS-TRUTH). The fake's Life is 1000 for a build, 10 more for each
# swapped-in item and 2000 for a "broken" build; calcwire maps it to "ehp".

class _Xml:
    def __init__(self, raw_xml, gear=None):
        self.raw_xml, self.gear = raw_xml, gear


WORN = _Xml("<PathOfBuilding2/>")


def test_a_failed_build_load_never_answers_for_the_build_before(tmp_path):
    b, _ = _fake(tmp_path)
    try:
        calc = calcwire.make_calc(lambda: b)
        assert calc(WORN, {})["ehp"] == 1000
        with pytest.raises(bridge.BridgeError):
            calc(_Xml("<broken/>"), {})
        assert calc(WORN, {})["ehp"] == 1000
        with pytest.raises(bridge.BridgeError):
            calc(_Xml("<broken/>"), {})
        assert calc.raw(WORN, ["Life"]) == {"Life": 1000}
    finally:
        b.close()


@pytest.mark.parametrize("build,swaps", [
    (_Xml("<refused/>"), {}), (_Xml("<PathOfBuilding2/>"), {"Belt": "crash"})])
def test_a_process_stopped_by_pobs_own_error_is_replaced(tmp_path, build, swaps):
    b, marker = _fake(tmp_path)
    try:
        calc = calcwire.make_calc(lambda: b)
        assert calc(WORN, {})["ehp"] == 1000
        with pytest.raises(bridge.BridgeError, match="PoB stopped|refused the build"):
            calc(build, swaps)
        assert not b.running()
        assert calc(WORN, {})["ehp"] == 1000 and _starts(marker) == 2
        assert calc(WORN, {"Belt": "one"})["ehp"] == 1010
    finally:
        b.close()


def test_a_failed_quality_raise_never_reaches_the_build_view(tmp_path):
    b, _ = _fake(tmp_path)
    try:
        calc = calcwire.make_calc(lambda: b)
        half = _Xml("<halfraise/>", gear={"Belt": object()})
        with pytest.raises(bridge.BridgeError):
            calc(half, {})
        assert calc.raw(half, ["Raised"]) == {}
    finally:
        b.close()


def test_a_timed_out_swap_never_reaches_the_next_read(tmp_path):
    """Guards behaviour that was right before BUILD-NUMBERS-TRUTH too: a
    time-out kills the process and the next calc loads its build again."""
    b, marker = _fake(tmp_path)
    try:
        calc = calcwire.make_calc(lambda: b)
        assert calc(WORN, {})["ehp"] == 1000
        b.timeout = 0.5
        with pytest.raises(bridge.BridgeTimeout):
            calc(WORN, {"Belt": "one", "Helmet": "hang"})
        b.timeout = 10.0
        assert calc(WORN, {})["ehp"] == 1000
        assert _starts(marker) == 2
    finally:
        b.close()


def test_another_calc_on_the_same_process_leaves_no_item_behind(tmp_path):
    b, _ = _fake(tmp_path)
    try:
        one, two = calcwire.make_calc(lambda: b), calcwire.make_calc(lambda: b)
        assert one(WORN, {})["ehp"] == 1000
        assert two(WORN, {"Belt": "new"})["ehp"] == 1010
        assert one(WORN, {})["ehp"] == 1000
    finally:
        b.close()


def test_two_calcs_never_mix_their_steps_on_one_process(tmp_path):
    """The first calc is held between its load and its read while the second
    one wants to swap an item in."""
    b, _ = _fake(tmp_path)
    loaded, swapped = threading.Event(), threading.Event()
    real_outputs, real_set = b.outputs, b.set_item

    def outputs(keys=None):
        if threading.current_thread() is first:
            loaded.set()
            swapped.wait(0.5)  # the second calc's chance to get in between
        return real_outputs(keys)

    def set_item(text, slot=None):
        got = real_set(text, slot=slot)
        swapped.set()
        return got

    b.outputs, b.set_item = outputs, set_item
    one, two = calcwire.make_calc(lambda: b), calcwire.make_calc(lambda: b)
    box = {}
    first = threading.Thread(target=lambda: box.update(one=one(WORN, {})), daemon=True)
    try:
        first.start()
        assert loaded.wait(10)
        assert two(WORN, {"Belt": "new"})["ehp"] == 1010
        first.join(10)
        assert box["one"]["ehp"] == 1000
    finally:
        b.close()


def test_a_replaced_process_is_loaded_before_it_is_read(tmp_path):
    """The shared bridge was shut down and made anew under a held calc."""
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    old, new = _fake(tmp_path / "a")[0], _fake(tmp_path / "b")[0]
    now = [old]
    try:
        calc = calcwire.make_calc(lambda: now[0])
        assert calc(WORN, {})["ehp"] == 1000
        now[0] = new
        assert calc(WORN, {})["ehp"] == 1000
    finally:
        old.close()
        new.close()


def test_a_replay_that_fails_half_way_is_not_answered_from(tmp_path, monkeypatch):
    b, _ = _fake(tmp_path)
    real, failed = b._send, []

    def send(cmd, args, timeout):
        if cmd == "set_item" and not failed:
            failed.append(cmd)
            raise bridge.BridgeError("item refused")
        return real(cmd, args, timeout)

    try:
        b.load_build("<PathOfBuilding2/>")
        b.set_item("one")
        b._proc.kill()
        b._proc.wait(5)
        monkeypatch.setattr(b, "_send", send)
        with pytest.raises(bridge.BridgeError):
            b.outputs(["Life"])
        assert b.outputs(["Life"]) == {"Life": 1010}
    finally:
        b.close()


def _press_core(tmp_path, provider):
    """A core with the fixture build, its item check on `provider`."""
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    core = Core(runtime=tmp_path / "rt", log_path=str(log), poll_s=0.05)
    core.tc_provider = provider
    core.builds.load_code(codec.encode(EVAL_BUILD_XML))
    return core


def _wait_until(done, timeout=20):
    end = time.monotonic() + timeout
    while not done():
        assert time.monotonic() < end, "timed out"
        time.sleep(0.02)


def _ehp(core):
    card = core.state.snapshot()["eval"]
    assert card["calc"] == {"source": "pob", "notice": None}, card["calc"]
    change = [c for c in card["comparisons"] if c["slot"] == card["slot"]][0]["ehp"]
    return change["old"], change["new"]


def test_a_press_after_a_failed_load_shows_its_own_builds_numbers(tmp_path):
    b, _ = _fake(tmp_path)
    p = calcwire.Provider(lambda: True, available=lambda: True, get_bridge=lambda: b,
                          stop=b.close)
    core = _press_core(tmp_path, p)
    try:
        assert p().raw(core.builds.build, ["Life"]) == {"Life": 1000}
        other = model.parse(EVAL_BUILD_XML + "<!--broken-->")
        with pytest.raises(bridge.BridgeError):
            p().raw(other, ["Life"])
        core.eval_press(RARE_GLOVES)
        assert core.last_eval.wait(30)
        assert _ehp(core) == (1000, 1010)
    finally:
        core.close()
        b.close()


def test_the_calc_switched_off_and_on_during_a_press(tmp_path, monkeypatch):
    """The press is held inside its first calc call while the player turns
    the calc off and on again and the build view reads on the new process."""
    made, on = [], [True]
    reached, go = threading.Event(), threading.Event()

    def from_component(environ=None):
        folder = tmp_path / f"bridge{len(made)}"
        folder.mkdir()
        b = _fake(folder)[0]
        made.append(b)
        return b

    monkeypatch.setattr(bridge, "_SHARED", None)
    monkeypatch.setattr(bridge.Bridge, "from_component", staticmethod(from_component))
    p = calcwire.Provider(lambda: on[0], available=lambda: True)
    core = _press_core(tmp_path, p)
    build, seen = core.builds.build, []

    def switch():
        on[0] = False
        assert p() is None
        on[0] = True
        seen.append(p().raw(build, ["Life"]))

    try:
        assert p().raw(build, ["Life"]) == {"Life": 1000}
        real = made[0].outputs

        def held(keys=None):
            if threading.current_thread().name == "al-eval-stages":
                reached.set()
                go.wait(10)
            return real(keys)

        made[0].outputs = held
        core.eval_press(RARE_GLOVES)
        assert reached.wait(30)
        player = threading.Thread(target=switch, daemon=True)
        player.start()
        player.join(1.0)  # the switch may have to wait for the call in flight
        go.set()
        player.join(30)
        assert core.last_eval.wait(30)
        assert seen == [{"Life": 1000}]
        assert _ehp(core) == (1000, 1010)
        # the build view never reads the item the press swapped in
        assert p().raw(build, ["Life"]) == {"Life": 1000}
        assert len(made) == 2
        _wait_until(lambda: not made[0].running())  # the old one is not left behind
    finally:
        go.set()
        core.close()
        bridge.shutdown_shared()
        for b in made:
            b.close()


def test_the_calc_switched_off_during_a_press_stays_off(tmp_path, monkeypatch):
    made, on = [], [True]
    reached, go = threading.Event(), threading.Event()

    def from_component(environ=None):
        folder = tmp_path / f"bridge{len(made)}"
        folder.mkdir()
        b = _fake(folder)[0]
        made.append(b)
        real = b.outputs

        def held(keys=None):
            if threading.current_thread().name == "al-eval-stages" and not reached.is_set():
                reached.set()
                go.wait(10)
            return real(keys)
        b.outputs = held
        return b

    monkeypatch.setattr(bridge, "_SHARED", None)
    monkeypatch.setattr(bridge.Bridge, "from_component", staticmethod(from_component))
    p = calcwire.Provider(lambda: on[0], available=lambda: True)
    core = _press_core(tmp_path, p)
    try:
        core.eval_press(RARE_GLOVES)
        assert reached.wait(30)
        on[0] = False
        t0 = time.monotonic()
        assert p.reap() is True  # the core's tick: it never waits for the call
        assert time.monotonic() - t0 < 1.0
        go.set()
        assert core.last_eval.wait(30)
        assert core.state.snapshot()["eval"]["calc"] == {"source": "weights", "notice": "off"}
        _wait_until(lambda: not made[0].running())
        assert len(made) == 1 and not p.running()
    finally:
        go.set()
        core.close()
        bridge.shutdown_shared()
        for b in made:
            b.close()


def test_a_stop_does_not_wait_for_a_long_call(tmp_path, monkeypatch):
    b, marker = _fake(tmp_path, timeout=60.0)
    monkeypatch.setattr(bridge, "RETIRE_WAIT_S", 0.2)
    errors = []

    def swap():
        try:
            calcwire.make_calc(lambda: b)(WORN, {"Helmet": "hang"})
        except bridge.BridgeError as exc:
            errors.append(exc)

    caller = threading.Thread(target=swap, daemon=True)
    try:
        caller.start()
        _wait_until(lambda: b.changes == 2 and b.running())
        time.sleep(0.2)
        t0 = time.monotonic()
        b.retire()
        caller.join(10)
        assert not caller.is_alive() and time.monotonic() - t0 < 10
        assert len(errors) == 1 and not b.running() and _starts(marker) == 1
    finally:
        b.close()


@pytest.mark.parametrize("second,stops", [(ADVANCED_RING, True), (RARE_GLOVES, False)])
def test_a_new_item_does_not_wait_for_the_old_items_probes(tmp_path, second, stops):
    """On a slow machine the rest of the first item's probes can take tens
    of seconds. Another item stops them before their next call; the same
    item pressed again lets them finish, because it reuses them."""
    calls, reached, go = [], threading.Event(), threading.Event()

    def calc(build, swaps):
        calls.append(dict(swaps))
        if len(calls) == 4:  # base, swap, probe base, then the first probe
            reached.set()
            go.wait(10)
        return {"dps": 100.0 + len(calls), "ehp": 1000.0}

    core = _press_core(tmp_path, calcwire.Provider(lambda: False))
    core.tc_calc = calc
    try:
        core.eval_press(RARE_GLOVES)
        assert reached.wait(30)
        core.eval_press(second)
        go.set()
        assert core.last_eval.wait(30)
        later = [s for s in calls[4:] if "Gloves" in s]
        if stops:
            assert later == []
        else:
            assert len(later) > 1
        card = core.state.snapshot()["eval"]
        assert card["calc"]["source"] == "pob" and "stage" not in card["parts"]
    finally:
        go.set()
        core.close()


def test_new_build_drops_old_items_from_replay(tmp_path):
    b, _ = _fake(tmp_path)
    try:
        b.load_build("<PathOfBuilding2/>")
        b.set_item("old item")
        b.load_build("<PathOfBuilding2/>")
        b._proc.kill()
        b._proc.wait(5)
        assert b.outputs(["Life"]) == {"Life": 1000}
    finally:
        b.close()


def test_crash_during_request_gives_up_after_one_restart(tmp_path):
    b, marker = _fake(tmp_path)
    try:
        with pytest.raises(bridge.BridgeError, match="exited"):
            b.request("die")
        assert _starts(marker) == 2  # one restart, then it stops trying
        assert b.request("ping") == {"pong": True}
    finally:
        b.close()


def test_missing_executable_is_bridge_unavailable(tmp_path):
    b = bridge.Bridge([str(tmp_path / "no-such-luajit.exe")], cwd=str(tmp_path))
    with pytest.raises(bridge.BridgeUnavailable):
        b.request("ping")


# --- confinement (TC-CALC-CONFINE-PROC, decision 0022 amendment) -----------

# A fake child: the bridge protocol plus "env" (its environment names) and
# "spawn" (tries to start a second process that would write a marker file).
CHILD = r"""
import json, os, subprocess, sys
def send(o):
    sys.stdout.write("ALB1 " + json.dumps(o) + "\n")
    sys.stdout.flush()
send({"id": 0, "ok": True, "result": {"ready": True}})
for line in sys.stdin:
    req = json.loads(line)
    rid, cmd = req["id"], req["cmd"]
    if cmd == "env":
        send({"id": rid, "ok": True, "result": {"names": sorted(os.environ)}})
    elif cmd == "spawn":
        mark = os.path.join(os.getcwd(), "grandchild.txt")
        code = "open(%r, 'w').write('ran')" % mark
        try:
            rc = subprocess.run([sys.executable, "-I", "-c", code], timeout=20).returncode
            err = None
        except Exception as exc:
            rc, err = None, str(exc)
        send({"id": rid, "ok": True, "result": {"rc": rc, "error": err}})
    elif cmd == "quit":
        send({"id": rid, "ok": True, "result": {}})
        break
"""
WINDOWS = pytest.mark.skipif(os.name != "nt", reason="job objects are Windows only")


def _child(tmp_path, env=None, **kw):
    script = tmp_path / "child.py"
    script.write_text(CHILD, encoding="ascii")
    return bridge.Bridge([sys.executable, "-I", str(script)], cwd=str(tmp_path),
                         env=env, timeout=30.0, **kw)


def test_child_environment_holds_only_allowed_names(tmp_path):
    env = dict(os.environ)
    env.update({"LUA_INIT": "os.exit(1)", "AL_PROBE_SECRET": "x",
                "TEMP": str(tmp_path), "TMP": str(tmp_path)})
    b = _child(tmp_path, env=env)
    try:
        names = {n.upper() for n in b.request("env")["names"] if not n.startswith("=")}
    finally:
        b.close()
    assert names <= set(bridge.ENV_ALLOW)
    assert {"TEMP", "TMP"} <= names
    assert "LUA_INIT" not in names and "AL_PROBE_SECRET" not in names
    assert "PATH" not in names
    # the component's own environment is built from the same allow-list
    assert set(bridge.child_env(env)) <= set(env)
    assert {n.upper() for n in bridge.child_env(env)} <= set(bridge.ENV_ALLOW)
    assert "X_EXTRA" in bridge.child_env({"X_EXTRA": "1"}, extra=("x_extra",))


@WINDOWS
def test_child_cannot_start_a_second_process(tmp_path):
    b = _child(tmp_path)
    try:
        b.request("env")  # starts the child inside its job
        limits = b._job.limits()
        assert limits["active_processes"] == 1
        assert limits["process_memory"] == bridge.JOB_MEMORY_LIMIT > 384 << 20
        assert limits["flags"] & 0x2000  # kill on job close
        # AUDIT-CALC-UILIMITS: every basic UI restriction class is set
        assert limits["ui"] == bridge.JOB_UI_RESTRICTIONS == 0xFF
        got = b.request("spawn")
        assert got["rc"] != 0 or got["error"]  # refused or killed at birth
        assert not (tmp_path / "grandchild.txt").exists()
        assert b.request("env")["names"]  # the child itself lives on
    finally:
        b.close()


def test_confinement_failure_refuses_the_start(tmp_path, monkeypatch):
    class BadJob:
        closed = False

        def adopt(self, pid):
            raise OSError("assign refused")

        def close(self):
            BadJob.closed = True

    monkeypatch.setattr(bridge, "open_job", BadJob)
    b = _child(tmp_path)
    with pytest.raises(bridge.BridgeUnavailable, match="confine"):
        b.request("env")
    assert BadJob.closed and not b.running() and b._job is None


def test_ui_restriction_mask_covers_each_class():
    # JOB_OBJECT_UILIMIT_* of winnt.h: handles, read / write clipboard,
    # system parameters, display settings, global atoms, desktop, exit windows
    want = {0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80}
    assert all(bridge.JOB_UI_RESTRICTIONS & bit for bit in want)
    assert bridge.JOB_UI_RESTRICTIONS == sum(want)
    assert bridge._JOB_BASIC_UI_RESTRICTIONS == 4


@WINDOWS
def test_failed_ui_restriction_refuses_the_start(tmp_path, monkeypatch):
    # an information class the kernel refuses stands in for a failed set
    monkeypatch.setattr(bridge, "_JOB_BASIC_UI_RESTRICTIONS", 0x7FFF)
    with pytest.raises(OSError):
        bridge.Job()
    b = _child(tmp_path)
    with pytest.raises(bridge.BridgeUnavailable, match="confine"):
        b.request("env")
    assert b._proc is None and b._job is None and not b.running()
    assert not list(tmp_path.glob("grandchild*"))


@WINDOWS
def test_job_closes_with_the_bridge(tmp_path):
    b = _child(tmp_path)
    try:
        b.request("env")
        job, proc = b._job, b._proc
        assert job is not None and not job.closed
        job.close()  # what the kernel does when the core dies
        assert proc.wait(10) is not None  # kill on job close
    finally:
        b.close()
    b.request("env")  # a fresh start gets a fresh job
    job, proc = b._job, b._proc
    assert job is not None and not job.closed
    b.close()
    assert job.closed and b._job is None
    assert proc.poll() is not None and not b.running()


# --- TC-CALC-LOW-IL: the child runs at Low integrity -------------------------

class _Labels:
    """A label seam: records each call (force flag)."""

    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def __call__(self, force=False):
        self.calls.append(force)
        if force and self.fail:
            raise OSError("icacls could not label luajit.exe Low (exit 5)")
        return "labelled"


@pytest.fixture
def low_il_state(monkeypatch):
    monkeypatch.setattr(bridge, "_LOW_IL_STATE", {})
    return bridge._LOW_IL_STATE


@WINDOWS
def test_a_child_above_low_is_refused_and_the_exe_relabelled(tmp_path, low_il_state):
    seen, label = [], _Labels()

    def read(pid):
        seen.append(pid)
        return bridge.MEDIUM_RID

    b = _child(tmp_path, low_il_read=read, low_il_label=label)
    with pytest.raises(bridge.BridgeUnavailable, match="did not start at low integrity"):
        b.request("env")
    assert len(seen) == 1  # read once, while the child was suspended in its job
    assert label.calls == [False, True]  # pre-spawn heal, then the forced re-label
    assert b._proc is None and b._job is None and not b.running()
    reason = bridge.low_il_refusal(sys.executable)
    assert "0x2000" in reason and "next start retries" in reason
    # the next start reads Low: it runs and the refusal is cleared
    b.low_il_read = lambda pid: bridge.LOW_RID
    try:
        assert b.request("env")["names"]
    finally:
        b.close()
    assert bridge.low_il_refusal(sys.executable) is None


@WINDOWS
def test_an_unreadable_or_unlabelable_child_is_refused(tmp_path, low_il_state):
    def unreadable(pid):
        raise OSError("access denied")

    b = _child(tmp_path, low_il_read=unreadable, low_il_label=_Labels(fail=True))
    with pytest.raises(bridge.BridgeUnavailable) as err:
        b.request("env")
    assert "could not be read" in str(err.value)
    assert "re-run setup.ps1 -TcCalc" in str(err.value)
    assert not b.running() and b._job is None


@WINDOWS
def test_no_low_il_seams_checks_nothing(tmp_path):
    b = _child(tmp_path)  # tests and fakes: no reader, no label
    try:
        assert b.request("env")["names"]
    finally:
        b.close()


def test_status_names_a_refused_start_and_from_component_still_builds(
        tmp_path, monkeypatch, low_il_state):
    env, comp = _lua_component(tmp_path)
    _pin_fake_lua(monkeypatch, comp)
    assert bridge.status(environ=env)["missing"] == []
    low_il_state[str(comp["luajit"])] = "refused"
    st = bridge.status(environ=env)
    assert st["missing"] == [bridge.LOW_IL_MISSING] and not st["available"]
    b = bridge.Bridge.from_component(environ=env)  # the next start retries
    if os.name == "nt":
        assert b.low_il_read is bridge.process_integrity_rid
        assert b.low_il_label.func is bridge.label_low
        assert b.low_il_label.args == (comp["luajit"],)
    else:
        assert b.low_il_read is None and b.low_il_label is None


def test_label_low_seams_and_argv():
    labels = {}

    def run(argv):
        labels[argv[1]] = bridge.LOW_RID

        class R:
            returncode = 0
        return R()

    def read(path):
        return labels.get(str(path))

    argv = bridge.label_argv("x.exe")
    assert Path(argv[0]).is_absolute() and Path(argv[0]).name.lower() == "icacls.exe"
    assert argv[1:] == ["x.exe", "/setintegritylevel", "Low"]
    assert bridge.label_low("x.exe", run=run, read=read) == "labelled"
    assert bridge.label_low("x.exe", run=run, read=read) == "already"
    assert bridge.label_low("x.exe", force=True, run=run, read=read) == "labelled"
    assert bridge.is_low(0) and bridge.is_low(bridge.LOW_RID)
    assert not bridge.is_low(bridge.MEDIUM_RID) and not bridge.is_low(None)


@WINDOWS
def test_real_label_is_set_once_and_leaves_the_exepin_record(tmp_path):
    exe = tmp_path / "luajit.exe"
    exe.write_bytes(b"not really luajit")
    exepin.record(exe)
    before = exe.stat()
    assert bridge.file_label_rid(exe) is None  # no label: Windows reads Medium
    assert bridge.label_low(exe) == "labelled"
    assert bridge.file_label_rid(exe) == bridge.LOW_RID
    assert bridge.label_low(exe) == "already"  # idempotent: no icacls run
    after = exe.stat()
    assert (after.st_size, after.st_mtime_ns) == (before.st_size, before.st_mtime_ns)
    assert exepin.verified(exe)
    assert bridge.process_integrity_rid(os.getpid()) > bridge.LOW_RID


# A Lua probe for the real luajit.exe: the bridge protocol and one "write"
# command that opens a file for writing (no lockdown: this is not
# bridge.lua, so only the OS can refuse it).
PROBE_LUA = r"""
io.stdout:setvbuf("no")  -- the Windows CRT treats "line" as full buffering
local function clean(s) return (tostring(s):gsub("[^%w%s%.:_%-]", " ")) end
print('ALB1 {"id":0,"ok":true,"result":{"ready":true}}')
for line in io.stdin:lines() do
  local id = line:match('"id":(%d+)')
  local path = line:match('"path":"(.-)"')
  if line:find('"cmd":"quit"', 1, true) then
    print('ALB1 {"id":' .. id .. ',"ok":true,"result":{}}')
    break
  end
  local f, err = io.open(path, "w")
  if f then
    f:write("written at low integrity?")
    f:close()
    print('ALB1 {"id":' .. id .. ',"ok":true,"result":{"ok":true}}')
  else
    print('ALB1 {"id":' .. id .. ',"ok":true,"result":{"ok":false,"error":"'
          .. clean(err) .. '"}}')
  end
end
"""


# --- RUN-CALC-PRIORITY (F-107) and RUN-OBS-LOGS-PY (F-090) -------------------

def test_started_luajit_has_below_normal_priority(tmp_path, monkeypatch):
    """The calc child (luajit; here the fake child through the same start
    path) starts with the below-normal priority class, read back from the
    running process."""
    flags = []
    real = bridge.subprocess.Popen

    def spy(*a, **kw):
        flags.append(kw.get("creationflags", 0))
        return real(*a, **kw)
    monkeypatch.setattr(bridge.subprocess, "Popen", spy)
    b = _child(tmp_path)
    try:
        b.request("env")
        assert flags and flags[0] == prio.below_normal(flags[0])
        if os.name == "nt":
            assert flags[0] & prio.BELOW_NORMAL
            assert prio._priority_class(b._proc.pid) == prio.BELOW_NORMAL
    finally:
        b.close()


def test_each_calc_start_rotates_its_log_and_writes_a_banner(tmp_path):
    log = tmp_path / "logs" / "tc-bridge.log"
    log.parent.mkdir()
    old = b"missing node\n" * (1_200_000 // 13)
    log.write_bytes(old)
    b = _child(tmp_path, log_path=log)
    try:
        b.request("env")
        assert logs.backup_path(log).read_bytes() == old  # one old file kept
        first = log.read_text(encoding="ascii").splitlines()[0]
        assert re.match(r"^\d{4}-\d\d-\d\dT[\d:.]+Z INFO tc-bridge\[\d+\] AshLight \S+ "
                        r"calc bridge start \(pid \d+", first), first
        b.close()
        b.request("env")  # a second start: no rotation, a second banner
        lines = log.read_text(encoding="ascii").splitlines()
        assert sum(" calc bridge start (pid " in ln for ln in lines) == 2
        assert logs.backup_path(log).read_bytes() == old
    finally:
        b.close()


# --- component discovery (core runs without it) -----------------------------

def test_component_paths_match_tc_pin_layout(tmp_path):
    env = {"AL_SIDECAR_ROOT": str(tmp_path)}
    lay = tc_pin.layout(tc_pin.load_pins(), environ=env)
    comp = bridge.component_paths(environ=env)
    assert comp["luajit"] == lay["luajit_exe"]
    assert comp["pob_src"] == lay["pob2_checkout"] / "src"
    assert comp["script"] == LUA
    assert comp["log"].parent == tmp_path / "Logs"


def test_absent_component_is_reported_and_never_spawns(tmp_path):
    env = {"AL_SIDECAR_ROOT": str(tmp_path)}
    assert bridge.available(environ=env) is False
    assert "luajit" in bridge.status(environ=env)["missing"]
    with pytest.raises(bridge.BridgeUnavailable):
        bridge.Bridge.from_component(environ=env)


def _pin_fake_lua(monkeypatch, comp):
    """Pin the fake checkout's own Lua digest (the real pin names the real
    PoB tree, which a fake never matches)."""
    want = bridge.lua_digest(comp["pob_src"].parent)
    monkeypatch.setattr(bridge, "pinned_lua_digest", lambda: want)
    return want


def test_present_component_builds_luajit_command(tmp_path, monkeypatch):
    env = {"AL_SIDECAR_ROOT": str(tmp_path)}
    comp = bridge.component_paths(environ=env)
    comp["luajit"].parent.mkdir(parents=True)
    comp["luajit"].write_bytes(b"")
    exepin.record(comp["luajit"])  # AUDIT-EXE-PATH: setup records the hash
    comp["pob_src"].mkdir(parents=True)
    (comp["pob_src"] / "HeadlessWrapper.lua").write_text("", encoding="ascii")
    assert bridge.status(environ=env)["missing"] == [bridge.LUA_MISSING]
    _pin_fake_lua(monkeypatch, comp)
    assert bridge.available(environ=env) is True
    b = bridge.Bridge.from_component(environ=env)
    assert b.argv == [str(comp["luajit"]), str(LUA)]
    assert b.cwd == str(comp["pob_src"])
    assert b.env["TEMP"] == str(tmp_path / "Temp")
    assert not b.running()  # starts only on first need


def test_shared_bridge_is_lazy_and_reused(tmp_path, monkeypatch):
    env = {"AL_SIDECAR_ROOT": str(tmp_path)}
    monkeypatch.setattr(bridge, "_SHARED", None)
    with pytest.raises(bridge.BridgeUnavailable):
        bridge.shared(environ=env)
    comp = bridge.component_paths(environ=env)
    comp["luajit"].parent.mkdir(parents=True)
    comp["luajit"].write_bytes(b"")
    exepin.record(comp["luajit"])  # AUDIT-EXE-PATH: setup records the hash
    comp["pob_src"].mkdir(parents=True)
    (comp["pob_src"] / "HeadlessWrapper.lua").write_text("", encoding="ascii")
    first = bridge.shared(environ=env)
    assert bridge.shared(environ=env) is first
    assert not first.running()
    bridge.shutdown_shared()


# --- TC-CALC-VERIFY-USE: PoB's Lua files against their pinned digest -------

def _lua_component(tmp_path):
    """A fake component whose checkout holds a few Lua files and one data
    file, luajit.exe recorded as setup does."""
    env = {"AL_SIDECAR_ROOT": str(tmp_path)}
    comp = bridge.component_paths(environ=env)
    comp["luajit"].parent.mkdir(parents=True)
    comp["luajit"].write_bytes(b"lj")
    exepin.record(comp["luajit"])
    top = comp["pob_src"].parent
    (top / "runtime" / "lua").mkdir(parents=True)
    comp["pob_src"].mkdir(parents=True)
    (comp["pob_src"] / "HeadlessWrapper.lua").write_text("-- wrapper\n", encoding="ascii")
    (comp["pob_src"] / "Launch.lua").write_text("-- launch\n", encoding="ascii")
    (top / "runtime" / "lua" / "xml.lua").write_text("-- xml\n", encoding="ascii")
    (comp["pob_src"] / "notes.txt").write_text("data\n", encoding="ascii")
    return env, comp


def test_edited_lua_file_makes_from_component_unavailable(tmp_path, monkeypatch):
    env, comp = _lua_component(tmp_path)
    top = comp["pob_src"].parent
    # the bridge's digest is tools/tc_pin.py's lua_sha256 form, byte for byte
    assert bridge.lua_digest(top) == tc_pin.tree_digest(top, select=tc_pin.is_lua)
    want = _pin_fake_lua(monkeypatch, comp)
    assert bridge.status(environ=env) == {"available": True, "missing": []}
    b = bridge.Bridge.from_component(environ=env)
    assert b.lua_check == (top, want)
    # a data file is not runnable Lua: no change
    (comp["pob_src"] / "notes.txt").write_text("other\n", encoding="ascii")
    assert bridge.available(environ=env) is True
    spawned = []
    monkeypatch.setattr(bridge.subprocess, "Popen",
                        lambda *a, **k: spawned.append(a) or pytest.fail("spawned"))
    for change in (lambda: (comp["pob_src"] / "Launch.lua").write_text(
                       "os.execute('x')\n", encoding="ascii"),
                   lambda: (top / "runtime" / "lua" / "extra.lua").write_text(
                       "-- added\n", encoding="ascii")):
        change()
        st = bridge.status(environ=env)
        assert st == {"available": False, "missing": [bridge.LUA_MISSING]}
        with pytest.raises(bridge.BridgeUnavailable) as err:
            b.request("ping")
        assert str(err.value) == bridge.LUA_CHANGED == "calc component changed, re-run setup"
        assert not b.running()
        (comp["pob_src"] / "Launch.lua").write_text("-- launch\n", encoding="ascii")
        extra = top / "runtime" / "lua" / "extra.lua"
        if extra.exists():
            extra.unlink()
    assert spawned == []
    assert bridge.available(environ=env) is True  # restored files verify again
    # a pin file without a well-formed digest verifies nothing (fail closed)
    monkeypatch.setattr(bridge, "pinned_lua_digest", lambda: None)
    assert bridge.status(environ=env)["missing"] == ["pins"]
    assert bridge.lua_verified(top, None) is False


def test_changed_runtime_dll_refuses_start_and_cpath_is_absolute(tmp_path, monkeypatch):
    # AUDIT-61-CALC-DLL-PIN (decision 0109): the runtime/*.dll native
    # modules are in the pinned digest, and LUA_CPATH has no cwd entry
    env, comp = _lua_component(tmp_path)
    top = comp["pob_src"].parent
    dll = top / "runtime" / "lua-utf8.dll"
    dll.write_bytes(b"MZ pinned")
    entries = [e[0] for e in bridge._lua_files(top)]
    assert "runtime/lua-utf8.dll" in entries
    assert bridge.lua_digest(top) == tc_pin.tree_digest(top, select=tc_pin.is_lua)
    assert tc_pin.is_lua("runtime/lua-utf8.dll") and bridge.is_runnable("runtime/x.DLL")
    # a DLL outside runtime/ is not reachable by LUA_CPATH: not in the digest
    assert not tc_pin.is_lua("src/lua-utf8.dll") and not bridge.is_runnable("src/x.dll")
    _pin_fake_lua(monkeypatch, comp)
    assert bridge.available(environ=env) is True
    b = bridge.Bridge.from_component(environ=env)
    cpath = b.env["LUA_CPATH"].split(";")
    assert cpath == [str(top / "runtime" / "?.dll")]
    assert all(Path(entry).is_absolute() for entry in cpath)
    assert all(Path(entry).is_absolute() for entry in b.env["LUA_PATH"].split(";")[1:])
    spawned = []
    monkeypatch.setattr(bridge.subprocess, "Popen",
                        lambda *a, **k: spawned.append(a) or pytest.fail("spawned"))
    for change in (lambda: dll.write_bytes(b"MZ planted"),
                   lambda: (top / "runtime" / "socket.dll").write_bytes(b"MZ new")):
        change()
        assert bridge.status(environ=env) == {
            "available": False, "missing": [bridge.LUA_MISSING]}
        with pytest.raises(bridge.BridgeUnavailable) as err:
            b.request("ping")
        assert str(err.value) == bridge.LUA_CHANGED
        assert not b.running()
        dll.write_bytes(b"MZ pinned")
        extra = top / "runtime" / "socket.dll"
        if extra.exists():
            extra.unlink()
    assert spawned == []
    assert bridge.available(environ=env) is True  # restored files verify again


def test_digest_check_is_cached_by_mtime_and_size(tmp_path, monkeypatch):
    _, comp = _lua_component(tmp_path)
    top = comp["pob_src"].parent
    want = bridge.lua_digest(top)
    hashed = []
    real = bridge._hash_file
    monkeypatch.setattr(bridge, "_hash_file", lambda p: hashed.append(p) or real(p))
    monkeypatch.setattr(bridge, "_LUA_CACHE", {})
    assert bridge.lua_verified(top, want) is True
    assert len(hashed) == 3  # every Lua file read once
    hashed.clear()
    assert bridge.lua_verified(top, want) is True
    assert hashed == []  # unchanged sizes and mtimes: stat only
    launch = comp["pob_src"] / "Launch.lua"
    st = launch.stat()
    os.utime(launch, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))
    assert bridge.lua_verified(top, want) is True  # same bytes, new mtime
    assert len(hashed) == 3
    hashed.clear()
    assert bridge.lua_verified(top, want) is True
    assert hashed == []
    launch.write_text("-- launch, longer\n", encoding="ascii")  # size changes
    assert bridge.lua_verified(top, want) is False
    assert len(hashed) == 3
    hashed.clear()
    assert bridge.lua_verified(top, want) is False  # a mismatch is never cached
    assert len(hashed) == 3
    hashed.clear()
    assert bridge.lua_verified(top, "0" * 64) is False  # another pin: no cache hit


def test_lua_loader_guard_refuses_native_modules():
    """TC-CALC-VERIFY-USE: the C loaders of require answer only for the
    allow-listed lua-utf8 and only until the lockdown; the guard is set up
    before PoB loads."""
    text = LUA.read_text(encoding="ascii")
    lock, _, _ = _lua_parts(text)
    guard = text.index("local NATIVE_ALLOW = ")
    assert guard < text.index('pcall(dofile, "HeadlessWrapper.lua")')
    assert 'local NATIVE_ALLOW = { ["lua-utf8"] = true }' in text
    assert "for i = 3, #loaders do" in text
    assert "if native_open and NATIVE_ALLOW[name] then return real(name) end" in text
    assert "native_open = false" in lock


def test_core_does_not_import_the_bridge():
    for path in (ROOT / "server" / "al").glob("*.py"):
        text = path.read_text(encoding="ascii")
        assert "theorycraft.bridge" not in text and "import bridge" not in text, path


# --- the Lua script (static checks; runs only under the live tests) ---------

def test_lua_script_is_our_own_and_stays_inside_the_floor():
    text = LUA.read_text(encoding="ascii")
    assert "ALB1 " in text  # frame prefix shared with the client
    assert bridge.FRAME_PREFIX == "ALB1 "
    for cmd in ("ping", "load_build", "set_item", "outputs", "quit"):
        assert f'"{cmd}"' in text, cmd
    # no shell-out, no network, no file writes from the bridge; the names
    # appear only where the lockdown takes them away and the test-only probe
    # tries them (TC-CALC-CONFINE-LUA)
    lock, probe, rest = _lua_parts(text)
    for bad in ("os.execute", "io.popen", "socket", "lcurl", 'io.open(', "os.remove"):
        assert bad not in rest, bad
    assert "HeadlessWrapper.lua" in text  # drives the unmodified checkout
    assert not re.search(r"pob-?mcp|pob2-?mcp", text, re.I)
    assert lock and probe


LOCK_START = "-- " + "-" * 60 + " lockdown --"
LOCK_END = "-- " + "-" * 60 + " commands --"


def _lua_parts(text):
    """(lockdown block, probe handler, the rest) of bridge.lua."""
    a, b = text.index(LOCK_START), text.index(LOCK_END)
    p = text.index("-- TC-CALC-CONFINE-LUA: test-only")
    q = text.index("-- " + "-" * 64 + " loop --")
    assert a < b < p < text.index('handlers["probe_confinement"]') < q
    return text[a:b], text[p:q], text[:a] + text[b:p] + text[q:]


def test_lockdown_runs_after_pob_loads_and_drops_each_entry_point():
    """TC-CALC-CONFINE-LUA: one lockdown block after the HeadlessWrapper
    load and the start-up checks, before any command; it removes the shell,
    process, native library and FFI entry points, refuses file deletes and
    renames, keeps io.open read-only and hides the originals from debug."""
    text = LUA.read_text(encoding="ascii")
    lock, _, _ = _lua_parts(text)
    load = text.index('pcall(dofile, "HeadlessWrapper.lua")')
    prompt = text.index("PoB start-up message")
    assert load < prompt < text.index(LOCK_START) < text.index("handlers = {}")
    for line in ("os.execute = nil", "io.popen = nil", "os.tmpname = nil",
                 "package.loadlib = nil", 'package.cpath = ""',
                 'package.loaded["ffi"] = nil', 'package.preload["ffi"] = nil',
                 'rawset(_G, "ffi", nil)', "os.remove = function() return nil",
                 "os.rename = function() return nil", "io.open = function(name, mode)",
                 "io.output = function(file)"):
        assert line in lock, line
    assert re.search(r'mode == nil or mode == "r" or mode == "rb" then return real_open',
                     lock)
    for name in ("getlocal", "setlocal", "getupvalue", "setupvalue", "upvalueid",
                 "upvaluejoin", "getregistry"):
        assert f'"{name}"' in lock, name
    # pob_main() keeps its own copy of getupvalue from before the lockdown
    assert text.index("local getupvalue = ") < text.index("local function pob_main()")


# --- KINDLER-SUPPORT-FIT: PoB's support applicability ------------------------

def test_support_fit_command_reads_pobs_own_effect_list():
    """The command reads PoB's verdict, never an own rule: a support applies
    when calcs.createActiveSkill put it in the active skill's effectList;
    the linked supports come from its supportList. Read only."""
    text = LUA.read_text(encoding="ascii")
    _, _, rest = _lua_parts(text)
    start = text.index('handlers["support_fit"]')
    body = text[start:text.index("\nend\n", start)]
    assert "build.calcsTab.mainEnv" in body and "env.player.activeSkillList" in body
    assert "active.supportList" in body and "active.effectList" in body
    assert "for i = 2, #active.effectList do" in body  # index 1 is the active effect
    assert "applies = used[sup] == true" in body
    for bad in ("set_item", "load_build", "SetSelItemId", "AddItem", "buildFlag",
                "canGrantedEffectSupportActiveSkill(", "skillTypes"):
        assert bad not in body, bad
    assert 'handlers["support_fit"]' in rest  # outside the lockdown and the probe
    assert text.index(LOCK_END) < start


POB_SUPPORT_SHAPE = [
    ("Modules/CalcActiveSkill.lua", r"activeSkill\.effectList\s*=\s*\{\s*activeEffect\s*\}"),
    ("Modules/CalcActiveSkill.lua",
     r"if calcLib\.canGrantedEffectSupportActiveSkill\(supportEffect\.grantedEffect, "
     r"activeSkill\) then\s*\n\s*t_insert\(activeSkill\.effectList, supportEffect\)"),
    ("Modules/CalcActiveSkill.lua", r"supportList\s*=\s*supportList"),
    ("Modules/CalcSetup.lua", r"t_insert\(env\.player\.activeSkillList, activeSkill\)"),
    ("Classes/CalcsTab.lua", r"self\.mainEnv\s*=\s*self\.calcs\.buildOutput\("),
]


@pytest.mark.parametrize("rel,pattern", POB_SUPPORT_SHAPE,
                         ids=[r[1][:40] for r in POB_SUPPORT_SHAPE])
def test_pinned_pob_still_has_the_support_fit_shape(rel, pattern):
    """The PoB fields the support_fit command reads, in the pinned checkout
    (skips when the optional component is absent)."""
    try:
        src = bridge.component_paths()["pob_src"]
    except (OSError, ValueError, KeyError):
        pytest.skip("calc component pins unreadable")
    path = src / rel
    if not path.is_file():
        pytest.skip("pinned PoB checkout absent (setup.ps1 -TcCalc)")
    text = path.read_text(encoding="utf-8", errors="replace")
    assert re.search(pattern, text), (
        f"PoB drift: {rel} no longer matches {pattern!r}; bridge.lua support_fit "
        "relies on it (update it before moving the pin)")


class _FitBridge:
    def __init__(self, reply=None, fail=False):
        self.reply = reply
        self.fail = fail
        self.sent = []

    def request(self, cmd, **args):
        self.sent.append((cmd, args))
        if self.fail:
            raise bridge.BridgeError("unknown command: support_fit")
        return self.reply

    def load_build(self, xml):
        self.sent.append(("load_build", {}))
        return {"loaded": True}


def test_support_fit_reader_normalises_the_reply():
    reply = {"skills": [
        {"skill": "Spark", "supports": [{"name": "Pierce I", "applies": True},
                                         {"name": "Close Combat I", "applies": False},
                                         {"name": "Odd", "applies": "yes"}, "junk"]},
        {"skill": "Elemental Storm", "supports": {}},  # an empty Lua list
        {"skill": "Raise", "supports": [{"name": "Minion Mastery", "applies": False}]},
        {"skill": "Raise", "supports": [{"name": "Minion Mastery", "applies": True}]},
        {"skill": "", "supports": [{"name": "X", "applies": True}]},
        {"skill": "N" * (calcwire.FIT_NAME_MAX + 1), "supports": []},
        "junk"]}
    b = _FitBridge(reply)
    assert calcwire.support_fit(b) == {
        "Spark": {"Pierce I": True, "Close Combat I": False},
        "Raise": {"Minion Mastery": True}}  # either active skill of the gem
    assert b.sent == [("support_fit", {})]
    for bad in (None, {}, {"skills": {}}, {"skills": "x"}, []):
        assert calcwire.support_fit(_FitBridge(bad)) == {}
    many = {"skills": [{"skill": f"S{i}", "supports": [
        {"name": f"P{j}", "applies": True} for j in range(40)]} for i in range(100)]}
    got = calcwire.support_fit(_FitBridge(many))
    assert len(got) == calcwire.FIT_MAX_SKILLS
    assert all(len(v) == calcwire.FIT_MAX_SUPPORTS for v in got.values())
    with pytest.raises(bridge.BridgeError):
        calcwire.support_fit(_FitBridge(fail=True))


def test_calc_fit_loads_the_build_once_and_is_tracked():
    reply = {"skills": [{"skill": "Spark", "supports": [{"name": "Pierce I",
                                                         "applies": True}]}]}
    b = _FitBridge(reply)
    calc = calcwire.make_calc(lambda: b)
    build = type("B", (), {"raw_xml": "<PathOfBuilding2/>"})()
    assert calcwire.build_fit(calc, build) == {"Spark": {"Pierce I": True}}
    assert calcwire.build_fit(calc, build) == {"Spark": {"Pierce I": True}}
    assert [c for c, _ in b.sent] == ["load_build", "support_fit", "support_fit"]
    with pytest.raises(calcwire.OutputError):
        calc.fit(type("B", (), {"raw_xml": " "})())
    assert calcwire.build_fit(lambda build, swaps: {}, build) == {}  # no fit: no answer
    clock = [100.0]
    prov = calcwire.Provider(lambda: True, available=lambda: True, get_bridge=lambda: b,
                             clock=lambda: clock[0], stop=lambda: None)
    tracked = prov()
    clock[0] = 5000.0
    assert tracked.fit(build) == {"Spark": {"Pierce I": True}}
    assert prov.last_used == 5000.0 and prov.held()


# --- live: real luajit.exe + pinned PoB (skip when absent) -------------------

LIVE = pytest.mark.skipif(not bridge.available(),
                          reason="optional calc component absent (setup.ps1 -TcCalc)")
# TC-LIVE: the reference may also live beside the component in the AL
# sidecar Cache (a public build whose owner was not asked stays untracked).
# LOOP-DRIFT-REF: references are keyed by tag (tc_live_util.pick_reference).
EXPECTED = tc_live_util.gui_references()


@pytest.fixture(scope="module")
def live_bridge():
    """Its own process: the reload / leak test must not inherit another
    test's loaded builds (TEST-FULLSTACK-CALC-WARM keeps it apart)."""
    b = bridge.Bridge.from_component(start_timeout=180.0, timeout=120.0)
    yield b
    b.close()


@LIVE_CALC
@LIVE
@pytest.mark.slow
def test_live_minimal_build_returns_numeric_outputs(warm_bridge):
    live_bridge = warm_bridge  # TEST-FULLSTACK-CALC-WARM
    xml = (FIX / "minimal_build.xml").read_text(encoding="ascii")
    assert live_bridge.load_build(xml)["loaded"] is True
    out = live_bridge.outputs()
    assert out and all(isinstance(v, (int, float, bool)) for v in out.values())
    assert out.get("Life", 0) > 0
    # KINDLER-SUPPORT-FIT: the command answers and the reader takes its
    # shape. Not compared with {}: after a load whose skill set is empty,
    # PoB's mainEnv still lists the previous build's skills (main_skill
    # shows the same); Kindler never asks fit for a build without links
    # (kindlerplan.stage_fits), and each build with skills replaces the list.
    got = live_bridge.request("support_fit")
    assert isinstance(got.get("skills"), (list, dict))
    fits = calcwire.support_fit(live_bridge)
    assert all(isinstance(v, bool) for sups in fits.values() for v in sups.values())


@LIVE_CALC
@LIVE
@pytest.mark.slow
def test_live_a_refused_build_never_changes_the_next_answer(warm_bridge):
    """PoB answers a build it refuses with an error message and loads no
    other build in that process, so the bridge replaces the process."""
    calc = calcwire.make_calc(lambda: warm_bridge)
    build = _Xml((FIX / "minimal_build.xml").read_text(encoding="utf-8"))
    ref = tc_live_util.reference()
    if ref is not None:  # whatever this process loaded before
        calc(_Xml(ref[1]), {})
    before = calc(build, {})
    with pytest.raises(bridge.BuildRefused):
        calc(_Xml("<broken/>"), {})
    assert not warm_bridge.running()
    assert calc(build, {}) == before  # now on a fresh process


def _live_refused(live, old, new, why):
    """A build PoB turns down with an ordinary popup answers no number, is
    known at once afterwards, and the next build reads right."""
    calc = calcwire.make_calc(lambda: live)
    good = (FIX / "minimal_build.xml").read_text(encoding="utf-8")
    high = good.replace('level="1"', 'level="90" characterLevelAutoMode="false"', 1)
    bad = good.replace(old, new, 1)
    assert bad != good
    want = calc(_Xml(good), {})
    ref = tc_live_util.reference()  # another build in the same process first
    other = calc(_Xml(high if ref is None else ref[1]), {})
    assert live.running() and other["ehp"] != want["ehp"]
    for _ in range(2):
        with pytest.raises(bridge.BuildRefused):
            calc(_Xml(bad), {})
        assert not live.running() and refused.why(_Xml(bad)) == why
    assert calc(_Xml(good), {}) == want and refused.why(_Xml(good)) is None


@LIVE_CALC
@LIVE
@pytest.mark.slow
def test_live_a_build_with_a_newer_tree_gives_no_numbers(warm_bridge):
    _live_refused(warm_bridge, '<Tree activeSpec="1">',
                  '<Tree activeSpec="1"><Spec title="New" treeVersion="9_9" nodes=""/>',
                  refused.NEWER)


@LIVE_CALC
@LIVE
@pytest.mark.slow
@pytest.mark.parametrize("target,why", [
    ("", refused.OTHER), (' targetVersion="0_0"', refused.OTHER),
    (' targetVersion="0_9"', refused.NEWER)])
def test_live_a_build_for_another_game_version_gives_no_numbers(warm_bridge, target, why):
    _live_refused(warm_bridge, ' targetVersion="0_1"', target, why)


@LIVE_CALC
@LIVE
@pytest.mark.slow
def test_live_confined_calls_fail(warm_bridge):
    """TC-CALC-CONFINE-LUA: inside the running bridge (PoB loaded) a shell
    call, a write-mode open, a delete, a rename, an io.output redirect, FFI
    and the native loader all fail; reading PoB's own files still works."""
    temp = Path(warm_bridge.env["TEMP"])
    probe_file = temp / "alb-confine-probe.txt"
    before = probe_file.exists()
    got = warm_bridge.request("probe_confinement")
    assert got["execute"]["ok"] is False and "nil value" in got["execute"]["error"]
    assert got["popen"] == "nil" and got["tmpname"] == "nil"
    assert got["loadlib"] == "nil" and got["cpath"] == "" and got["ffi"] is False
    for op in ("remove", "rename"):
        assert got[op]["ok"] is False and "refused" in got[op]["error"], op
    assert got["output"]["ok"] is False and "refused" in got["output"]["error"]
    assert set(got["writes"]) == {"w", "wb", "a", "a+", "r+", "w+b"}
    for mode, res in got["writes"].items():
        assert res["ok"] is False and "refused" in res["error"], mode
    assert got["read"]["ok"] is True
    assert got["getupvalue"] == "nil" and got["getlocal"] == "nil"
    # TC-CALC-VERIFY-USE (the package's test_live_native_require_fails, kept
    # in this test: tests/test_marks.py CALC_TESTS pins this file's live
    # calc tests): a native require fails, even one whose DLL sits in PoB's
    # runtime
    assert set(got["native"]) == {"socket", "lzip"}
    for name, res in got["native"].items():
        assert res["ok"] is False, name
        assert "refused by the AshLight calc bridge" in res["error"], name
    assert probe_file.exists() == before  # nothing created
    assert warm_bridge.request("ping") == {"pong": True}  # the bridge lives on
    if os.name == "nt":
        # TC-CALC-LOW-IL: the OS write barrier under this lockdown
        assert bridge.process_integrity_rid(warm_bridge._proc.pid) == bridge.LOW_RID


@LIVE
@WINDOWS
def test_live_low_integrity_child_cannot_write_a_medium_folder(tmp_path, low_il_state):
    """TC-CALC-LOW-IL: the real luajit.exe, started by the bridge with the
    component's own seams, reads Low while suspended and runs; a Lua write
    into a normal (medium-integrity) folder is refused by the OS. Not a
    calc test: no PoB load (tests/test_marks.py CALC_TESTS)."""
    comp = bridge.component_paths()
    medium = tmp_path / "medium"
    medium.mkdir()
    (medium / "control.txt").write_text("the test process can write here", encoding="ascii")
    assert bridge.file_label_rid(medium) is None  # no label: Medium
    probe = tmp_path / "probe.lua"
    probe.write_text(PROBE_LUA, encoding="ascii")
    rids = []

    def read(pid):
        rids.append(bridge.process_integrity_rid(pid))
        return rids[-1]

    b = bridge.Bridge([str(comp["luajit"]), str(probe)], cwd=str(tmp_path),
                      env=bridge.child_env(), timeout=30.0, exe_check=comp["luajit"],
                      low_il_read=read,
                      low_il_label=functools.partial(bridge.label_low, comp["luajit"]))
    target = medium / "low-write.txt"
    try:
        got = b.request("write", path=target.as_posix())
        assert rids == [bridge.LOW_RID]  # the gate read the suspended child
        assert bridge.process_integrity_rid(b._proc.pid) == bridge.LOW_RID
    finally:
        b.close()
    assert got["ok"] is False and "denied" in got["error"].lower(), got
    assert not target.exists()
    assert bridge.file_label_rid(comp["luajit"]) == bridge.LOW_RID
    assert bridge.low_il_refusal(comp["luajit"]) is None


@LIVE_CALC
@LIVE
@pytest.mark.slow
def test_live_reload_does_not_leak_state(live_bridge):
    """TC-DRIFT / research 0017: PoB dev touched the headless global cache
    cleanup; loading build A, then B, then A again must give A's outputs."""
    a = (FIX / "minimal_build.xml").read_text(encoding="ascii")
    # TC-LIVE: PoB-PoE2 v0.23.1 derives the level from spent points unless
    # characterLevelAutoMode is off, so level="90" alone changes nothing.
    b = a.replace('level="1"', 'level="90" characterLevelAutoMode="false"', 1)
    assert a != b
    live_bridge.load_build(a)
    first = live_bridge.outputs()
    live_bridge.load_build(b)
    other = live_bridge.outputs()
    assert other.get("Life") != first.get("Life")  # B really differs
    live_bridge.load_build(a)
    assert live_bridge.outputs() == first


@LIVE_CALC
@LIVE
@pytest.mark.slow
@pytest.mark.skipif(not EXPECTED, reason="no PoB GUI reference values recorded "
                    "(tests/fixtures/tc_bridge/README.md)")
def test_live_outputs_match_pob_gui_within_0_1_percent(warm_bridge):
    """LOOP-DRIFT-REF: the reference is chosen by the tag under test. The
    same tag compares the recorded numbers within 0.1 percent; another tag
    reports per-key deltas and passes only with a session's written
    acceptance recorded in that reference for the tag under test."""
    live_bridge = warm_bridge  # TEST-FULLSTACK-CALC-WARM
    tag = tc_live_util.tested_tag()
    mode, ref_path, ref = tc_live_util.pick_reference(tag, EXPECTED)
    xml = (ref_path.parent / ref["build_xml"]).read_text(encoding="utf-8")
    live_bridge.load_build(xml)
    for text in ref.get("items", []):
        live_bridge.set_item(text)
    got = live_bridge.outputs(sorted(ref["outputs"]))
    if mode == "same":
        for key, want in ref["outputs"].items():
            assert key in got, key
            assert got[key] == pytest.approx(want, rel=1e-3), key
        return
    lines = tc_live_util.delta_lines(tc_live_util.reference_deltas(ref["outputs"], got))
    print(f"GUI reference is for PoB {ref['pob']}, tested {tag}; per-key deltas:")
    for line in lines:
        print("  " + line)
    if tc_live_util.accepted_for(ref, tag) is None:
        pytest.fail(f"no GUI reference recorded for {tag} (newest is {ref['pob']}); "
                    "record one or a session's written acceptance "
                    f'("accepted": {{"{tag}": "<YYYY-MM-DD> <why>"}}); deltas: '
                    + "; ".join(lines))
