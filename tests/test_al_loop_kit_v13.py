"""Kit v11-v13 wiring in tools/al_loop.py: triage kwargs against the REAL
vendored fleet_inbox signature (adjudication D2: keep ref 930fe43 called it
with no argument), whole-suite gate routing, and the git lock on commit/push."""

import contextlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import al_lane  # noqa: E402
import al_loop  # noqa: E402


def test_triage_kwargs_use_real_kit_signature_bare():
    fi = al_lane._load("fleet_inbox", "ops/fleet_kit/fleet_inbox.py")
    kw = al_loop.triage_spawn_kwargs(fi)
    assert kw["bare"] is True and kw["floors_in_hooks"] is False
    assert kw["model"] == "sonnet" and kw["effort"] == "low"


def test_whole_suite_detection():
    assert al_loop._whole_suite(["py", "-m", "pytest", "-q"])
    assert not al_loop._whole_suite(["py", "-m", "pytest", "-q", "tests/test_x.py"])
    assert not al_loop._whole_suite(["py", "-m", "pytest", "tests/test_x.py::t"])
    assert not al_loop._whole_suite(["npm", "test", "--prefix", "app"])
    assert not al_loop._whole_suite(["py", "-m", "ruff", "check", "tools"])
    assert al_loop._whole_suite(["py", "tools/suite_run.py"])
    assert al_loop._whole_suite(["py", "tools\\suite_run.py"])
    assert not al_loop._whole_suite(["py", "tools/suite_run.py", "plan"])
    assert not al_loop._whole_suite(["py", "tools/other.py"])


def test_gate_argv_routes_whole_pytest_through_suite_gate():
    # TEST-GATE-CALLERS: the one runner and a bare pytest both go through the
    # gate, unchanged: no worker flags are added (suite_run.py picks the mode)
    for cmd, rest in (("python -m pytest -q", ["-m", "pytest", "-q"]),
                      ("python tools/suite_run.py", ["tools/suite_run.py"])):
        argv = al_loop._gate_argv(cmd)
        i = argv.index("--")
        assert argv[1].replace("\\", "/").endswith("ops/fleet_kit/fleet_suite_gate.py")
        assert argv[2:5] == ["run", "--owner", al_loop._owner()]
        assert argv[i + 1] == al_loop._python() and argv[i + 2:] == rest, cmd
        assert "-n" not in argv and "--dist" not in argv
    assert al_loop._gate_argv("python -m ruff check server tools tests")[1:] == \
        ["-m", "ruff", "check", "server", "tools", "tests"]


def test_git_commit_and_push_take_the_lock_other_verbs_do_not(monkeypatch):
    calls, taken, cleared = [], [], []

    @contextlib.contextmanager
    def lock(cwd, owner, verb):
        taken.append((owner, verb))
        yield cwd

    monkeypatch.setattr(al_loop, "_git_run",
                        lambda a, c, i=None: calls.append(a) or
                        subprocess.CompletedProcess(a, 0, "", ""))
    clear = cleared.append
    al_loop._git(["status"], ".", lock=lock, clear=clear)
    al_loop._git(["commit", "-q", "-F", "-"], ".", input="m", lock=lock, clear=clear)
    al_loop._git(["push", "origin", "main"], ".", lock=lock, clear=clear)
    assert [v for _, v in taken] == ["commit", "push"]
    assert len(calls) == 3
    assert cleared == ["."]  # push writes no index


def test_index_writers_take_the_lock_and_clear_a_leftover_index_lock(monkeypatch):
    # RELDUE-ADD-N: the watch filer's `add -N` ran outside the lock with no
    # clear, so a dead git's index.lock failed it on every tick.
    events = []

    @contextlib.contextmanager
    def lock(cwd, owner, verb):
        events.append(("lock", verb))
        yield cwd

    monkeypatch.setattr(al_loop, "_git_run",
                        lambda a, c, i=None: events.append(("run", a[0])) or
                        subprocess.CompletedProcess(a, 0, "", ""))
    for verb in ("add", "rm", "merge", "reset", "revert"):
        events.clear()
        al_loop._git([verb, "x"], ".", lock=lock,
                     clear=lambda cwd: events.append(("clear", str(cwd))))
        assert events == [("lock", verb), ("clear", "."), ("run", verb)], verb
    events.clear()
    al_loop._git(["worktree", "add", "x"], ".", lock=lock, clear=lambda c: 1 / 0)
    assert events == [("run", "worktree")]


def test_add_clears_a_real_dead_index_lock(tmp_path):
    # The kit's own rule on a real repo: an index.lock older than 10 min is
    # removed under the git lock, then `git add -N` works.
    import os
    import time
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "f.md").write_bytes(b"x\n")
    il = tmp_path / ".git" / "index.lock"
    il.write_bytes(b"")
    old = time.time() - 3600
    os.utime(il, (old, old))
    r = al_loop._git(["add", "-N", "--", "f.md"], tmp_path)
    assert r.returncode == 0, r.stderr
    assert not il.exists()
    st = subprocess.run(["git", "status", "--short", "--", "f.md"], cwd=tmp_path,
                        capture_output=True, text=True, check=False).stdout
    assert st.strip() == "A f.md"


def test_add_refuses_a_young_index_lock_as_a_failed_call(monkeypatch, tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)

    def clear(cwd):
        raise RuntimeError("index.lock present and a git process is alive")

    monkeypatch.setattr(al_loop, "_git_run", lambda *a, **k: 1 / 0)
    r = al_loop._git(["add", "-N", "--", "f.md"], tmp_path, clear=clear)
    assert r.returncode == 3 and "index.lock" in r.stderr


def test_git_lock_failure_is_a_failed_call_not_a_crash(monkeypatch):
    @contextlib.contextmanager
    def lock(cwd, owner, verb):
        raise RuntimeError("held")
        yield  # pragma: no cover

    monkeypatch.setattr(al_loop, "_git_run", lambda *a, **k: 1 / 0)
    r = al_loop._git(["commit", "-m", "x"], ".", lock=lock)
    assert r.returncode == 3 and "git lock" in r.stderr
