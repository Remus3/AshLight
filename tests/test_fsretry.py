"""REL-REPLACE-RETRY (research 0066 F3 rest): one retried rename in
server/al/fsretry.py, used by the payload extract, the pinned runtime
unpack (pinfetch.ensure_runtime) and the self-test's failed-folder move.
Each site survives two injected PermissionErrors; the helper raises after
its last wait; no other error is retried."""

import ast
import io
import os
import zipfile
from pathlib import Path

import pytest

from server.al import fsretry, pinfetch
from server.al.install import home as homemod
from server.al.install import payload, selftest

ROOT = Path(__file__).resolve().parents[1]


def _flaky(monkeypatch, n=2, only=None):
    """os.replace raising PermissionError n times, then the real one; the
    waits are recorded and cost no time. `only` limits it to renames of
    that source (other writers, such as jsonfile, use os.replace too)."""
    real = os.replace
    state = {"fails": n, "calls": 0, "waits": []}

    def flaky(a, b):
        if only is not None and Path(a) != Path(only):
            return real(a, b)
        state["calls"] += 1
        if state["fails"]:
            state["fails"] -= 1
            raise PermissionError(32, "in use by another process")
        return real(a, b)

    monkeypatch.setattr(fsretry.os, "replace", flaky)
    monkeypatch.setattr(fsretry.time, "sleep", state["waits"].append)
    return state


def test_helper_retries_permission_errors_then_raises_after_its_last_wait(
        tmp_path, monkeypatch):
    src, dst = tmp_path / "a", tmp_path / "b"
    src.mkdir()
    st = _flaky(monkeypatch)
    fsretry.replace_retry(src, dst)
    assert dst.is_dir() and not src.exists()
    assert st["waits"] == list(fsretry.REPLACE_DELAYS[:2])
    assert 5.0 <= sum(fsretry.REPLACE_DELAYS) <= 15.0
    st["fails"] = 99
    st["calls"] = 0
    del st["waits"][:]
    with pytest.raises(PermissionError):
        fsretry.replace_retry(dst, tmp_path / "c")
    assert st["waits"] == list(fsretry.REPLACE_DELAYS)
    assert st["calls"] == len(fsretry.REPLACE_DELAYS) + 1


@pytest.mark.parametrize("exc", [FileNotFoundError, FileExistsError, OSError,
                                 IsADirectoryError])
def test_no_other_error_is_retried(tmp_path, monkeypatch, exc):
    calls, waits = [], []

    def bad(a, b):
        calls.append(a)
        raise exc("x")

    monkeypatch.setattr(fsretry.os, "replace", bad)
    with pytest.raises(exc):
        fsretry.replace_retry(tmp_path / "a", tmp_path / "b", sleep=waits.append)
    assert len(calls) == 1 and waits == []


def test_payload_uses_the_shared_helper():
    assert payload.replace_retry is fsretry.replace_retry
    assert payload.REPLACE_DELAYS is fsretry.REPLACE_DELAYS
    tree = ast.parse((ROOT / "server/al/install/payload.py").read_text("ascii"))
    defs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    assert "replace_retry" not in defs


def test_fsretry_imports_nothing_of_ashlight():
    tree = ast.parse((ROOT / "server/al/fsretry.py").read_text("ascii"))
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods.update(a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom):
            assert n.level == 0, "no relative import"
            mods.add(n.module)
    assert mods <= {"os", "shutil", "time"}


def test_rmtree_retry_survives_transient_locks_then_raises(tmp_path, monkeypatch):
    # TEST-TC-PIN-DIGEST-FLAKE-20261204: a sharing violation (32) or a
    # delete-pending file keeping its folder non-empty (145) is retried
    tree = tmp_path / "t"
    (tree / "sub").mkdir(parents=True)
    (tree / "sub" / "f").write_text("x", encoding="ascii")
    real = fsretry.shutil.rmtree
    errs = [PermissionError(13, "in use"), OSError(41, "not empty")]
    errs[1].winerror = 145
    calls, waits = [], []

    def flaky(p):
        calls.append(p)
        if errs:
            raise errs.pop(0)
        return real(p)
    monkeypatch.setattr(fsretry.shutil, "rmtree", flaky)
    fsretry.rmtree_retry(tree, sleep=waits.append)
    assert not tree.exists() and len(calls) == 3
    assert waits == list(fsretry.REPLACE_DELAYS[:2])
    # gone already: done, no wait
    del waits[:]
    fsretry.rmtree_retry(tree, sleep=waits.append)
    assert waits == []

    def locked(p):
        raise PermissionError(13, "in use")
    monkeypatch.setattr(fsretry.shutil, "rmtree", locked)
    with pytest.raises(PermissionError):
        fsretry.rmtree_retry(tmp_path, sleep=waits.append)
    assert waits == list(fsretry.REPLACE_DELAYS)


def test_rmtree_retry_does_not_retry_other_errors(tmp_path, monkeypatch):
    waits = []

    def bad(p):
        raise NotADirectoryError(20, "x")
    monkeypatch.setattr(fsretry.shutil, "rmtree", bad)
    with pytest.raises(NotADirectoryError):
        fsretry.rmtree_retry(tmp_path, sleep=waits.append)
    assert waits == []


def test_payload_site_survives_two_permission_errors(tmp_path, monkeypatch):
    # payload.extract calls replace_retry(partial, target) (pinned by
    # test_update_switch); the name it calls is the shared helper
    src, dst = tmp_path / "v.partial", tmp_path / "v"
    src.mkdir()
    st = _flaky(monkeypatch)
    payload.replace_retry(src, dst)
    assert dst.is_dir() and st["calls"] == 3


def _zip(members):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_ensure_runtime_rename_survives_two_permission_errors(tmp_path, monkeypatch):
    from tests.test_runtime_pins import _fetch_of, _pin
    body = _zip({"python.exe": b"MZ", "Lib/x.py": b"pass\n"})
    pin = _pin(body)
    dest = tmp_path / "runtime" / "python-9.9.9"
    st = _flaky(monkeypatch)
    assert pinfetch.ensure_runtime("python", pin, dest, _fetch_of(body)[1]) == dest
    assert (dest / "python.exe").read_bytes() == b"MZ"
    assert pinfetch.runtime_ready("python", pin, dest)
    assert st["calls"] == 3 and st["waits"] == list(fsretry.REPLACE_DELAYS[:2])
    assert sorted(p.name for p in dest.parent.iterdir()) == ["python-9.9.9"]


def test_ensure_runtime_lock_that_never_clears_leaves_nothing(tmp_path, monkeypatch):
    from tests.test_runtime_pins import _fetch_of, _pin
    body = _zip({"python.exe": b"MZ"})
    dest = tmp_path / "runtime" / "python-9.9.9"
    _flaky(monkeypatch, n=99)
    with pytest.raises(PermissionError):
        pinfetch.ensure_runtime("python", _pin(body), dest, _fetch_of(body)[1])
    assert not dest.exists()
    assert list(dest.parent.iterdir()) == []


def test_selftest_failed_folder_move_survives_two_permission_errors(tmp_path, monkeypatch):
    home = tmp_path / "home"
    lay = homemod.layout(home)
    src = lay["app"] / "0.9.1"
    src.mkdir(parents=True)
    (src / "boot.py").write_text("pass\n", encoding="ascii")
    st = _flaky(monkeypatch, only=src)
    res = selftest.Result(status="", version="0.9.1", stage="health", reason="x")
    selftest._fail(home, lay, res, None, None)
    assert res.status == selftest.FAILED and res.moved
    assert "move_error" not in res.detail
    assert not src.exists()
    assert (lay["temp"] / (selftest.FAILED_PREFIX + "0.9.1") / "boot.py").is_file()
    assert st["waits"] == list(fsretry.REPLACE_DELAYS[:2])


def test_selftest_move_that_never_clears_is_recorded_not_raised(tmp_path, monkeypatch):
    home = tmp_path / "home"
    lay = homemod.layout(home)
    src = lay["app"] / "0.9.1"
    src.mkdir(parents=True)
    _flaky(monkeypatch, n=99, only=src)
    res = selftest.Result(status="", version="0.9.1", stage="health", reason="x")
    selftest._fail(home, lay, res, None, None)
    assert res.status == selftest.FAILED and not res.moved
    assert res.detail["move_error"] == "PermissionError"
    assert src.is_dir()


@pytest.mark.parametrize("path, func", [
    ("server/al/pinfetch.py", "ensure_runtime"),
    ("server/al/install/selftest.py", "_fail"),
])
def test_site_renames_only_through_the_helper(path, func):
    tree = ast.parse((ROOT / path).read_text("ascii"))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == func)
    src = ast.unparse(fn)
    assert "replace_retry(" in src
    assert "os.replace(" not in src
