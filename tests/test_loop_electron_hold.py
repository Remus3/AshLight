"""ELECTRON-BUMP-SMOKE (decision 0070 note 2026-12-24): a loop merge that
moves the Electron pin parks as electron-hold until the pinned zip is fetched
and the isolated overlay smoke passed on that binary."""

import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import al_loop  # noqa: E402
import electron_pin  # noqa: E402

from al_loopkit import (FakeSpawn, deps, git, isolate_git, make_root,  # noqa: E402
                        memo_tree_key, real_git)

A = "ELECTRON-45-9-0"
RM = f"""# AshLight roadmap

- [ ] {A} Bump Electron
"""
OLD, NEW = "45.8.2", "45.9.0"
EXE = b"new electron"
SRC = "src/feature.txt"


@pytest.fixture(autouse=True)
def _isolated_git(monkeypatch):
    isolate_git(monkeypatch)
    monkeypatch.setattr(electron_pin, "machine_arch", lambda machine=None: "x64")


def _zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("electron.exe", EXE)
    return buf.getvalue()


def _pin(version):
    name = f"electron-v{version}-win32-x64.zip"
    data = _zip()
    return json.dumps({
        "schema": 1, "version": version, "eol": "2027-04-27", "verified": "2026-12-24",
        "arch": {"x64": {
            "zip_name": name,
            "zip_url": "https://github.com/electron/electron/releases/download/"
                       f"v{version}/{name}",
            "zip_sha256": hashlib.sha256(data).hexdigest(), "zip_size": len(data),
            "exe_sha256": hashlib.sha256(EXE).hexdigest(), "exe_size": len(EXE)}}}) + "\n"


def _pkg(version, app="0.11.0"):
    return json.dumps({"version": app, "dependencies": {"electron": version}}) + "\n"


def _put(base, rel, text):
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, newline="\n")


def _world(tmp_path, files):
    """One finished lane for row A whose work is `files`."""
    root = make_root(tmp_path, roadmap=RM, handoff="")
    git(root, "init", "-q", "-b", "main")
    _put(root, ".gitignore", "ops/\nnode_modules/\n")
    _put(root, "config/electron_pin.json", _pin(OLD))
    _put(root, "app/package.json", _pkg(OLD))
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init")
    wt = tmp_path / "al-worktrees" / "lane-1"
    git(root, "worktree", "add", "-q", "--detach", str(wt))
    for rel, text in files.items():
        _put(wt, rel, text)
    al_loop.Items(root).put({"id": A, "kind": "plan", "title": "Bump Electron",
                             "label": f"plan {A}: Bump Electron", "state": "ran",
                             "worktree": str(wt), "rc": 0, "lane": "data", "rounds": 0})
    return root


BUMP = {"config/electron_pin.json": _pin(NEW), "app/package.json": _pkg(NEW)}


class Smoke:
    """The seams: fetch, idle read and smoke run, all recorded."""

    def __init__(self, tmp_path, idle=True, rc=0, text="9 passed in 1s", cached=True):
        self.idle, self.rc, self.text, self.cached = idle, rc, text, cached
        self.fetched, self.runs, self.now = [], [], 1_790_000_000.0
        self.zip = tmp_path / "electron.zip"
        self.zip.write_bytes(_zip())
        self.work = tmp_path / "smoke"

    def fetch(self, spec):
        self.fetched.append(spec["zip_name"])
        if not self.cached:
            raise OSError("no network")
        return self.zip

    def run(self, root, cmd, env, limit_s):
        exe = Path(root) / "app" / "node_modules" / "electron" / "dist" / "electron.exe"
        self.runs.append((exe.read_bytes(), cmd[-1], env.get("AL_OVERLAY_SMOKE")))
        return self.rc, self.text

    def deps(self, root):
        return deps(root, spawn=FakeSpawn([{"rc": 0, "error": None,
                                            "result": "VERDICT: PASS"}] * 2),
                    git=real_git, tree_key=memo_tree_key(), clock=lambda: self.now,
                    lane_state=lambda: [{"index": i, "state": "RUNNING", "lane": n}
                                        for i, n in enumerate(("build", "data", "review"))],
                    electron_fetch=self.fetch, electron_dir=self.work,
                    overlay_smoke_idle=lambda r: self.idle, overlay_smoke_run=self.run)


def _tick(d):
    al_loop.tick(deps=d, no_push=True)


def _rec(root):
    return al_loop.Items(root).get(A)


@pytest.mark.git
def test_bump_merges_after_the_fetched_binary_passes_the_smoke(tmp_path):
    root = _world(tmp_path, BUMP)
    s = Smoke(tmp_path)
    _tick(s.deps(root))
    assert _rec(root)["state"] == "merged"
    assert s.fetched == [f"electron-v{NEW}-win32-x64.zip"]
    assert s.runs == [(EXE, "tests/test_overlay_smoke.py", "1")]  # the NEW binary
    assert not list(s.work.glob("*"))  # the smoke worktree is gone


@pytest.mark.git
@pytest.mark.parametrize("kw, why", [
    ({"cached": False}, "zip not cached"),
    ({"rc": 1, "text": "1 failed in 3s"}, "smoke red"),
    ({"text": "8 passed, 1 skipped in 3s"}, "smoke skipped"),
    ({"idle": False}, "game not idle"),
    ({"idle": None}, "game not idle"),
])
def test_bump_without_a_proof_does_not_merge(tmp_path, kw, why):
    root = _world(tmp_path, BUMP)
    head = git(root, "rev-parse", "main")
    s = Smoke(tmp_path, **kw)
    d = s.deps(root)
    _tick(d)
    rec = _rec(root)
    assert rec["state"] == "electron-hold" and rec["commit"]
    assert why in rec["electron_hold"]["why"]
    assert git(root, "rev-parse", "main") == head


@pytest.mark.git
def test_held_bump_is_retried_by_itself(tmp_path):
    root = _world(tmp_path, BUMP)
    s = Smoke(tmp_path, idle=False)
    d = s.deps(root)
    _tick(d)
    assert s.runs == []
    s.idle, s.rc, s.text = True, 1, "1 failed in 3s"
    _tick(d)
    _tick(d)  # a red smoke runs once a local day, not every tick
    assert len(s.runs) == 1 and _rec(root)["state"] == "electron-hold"
    s.now += 86400
    s.rc, s.text = 0, "9 passed in 1s"
    _tick(d)
    assert len(s.runs) == 2 and _rec(root)["state"] == "merged"
    assert "electron_hold" not in _rec(root)


@pytest.mark.git
@pytest.mark.parametrize("files", [
    {SRC: "work\n"},
    {"app/package.json": _pkg(OLD, app="0.12.0")},  # a release bump, same pin
])
def test_a_merge_that_keeps_the_pin_runs_no_smoke(tmp_path, files):
    root = _world(tmp_path, files)
    s = Smoke(tmp_path, idle=False, cached=False)
    _tick(s.deps(root))
    assert _rec(root)["state"] == "merged"
    assert s.fetched == [] and s.runs == []


@pytest.mark.git
def test_package_json_bump_without_the_pin_file_is_held(tmp_path):
    root = _world(tmp_path, {"app/package.json": _pkg(NEW)})
    s = Smoke(tmp_path)
    _tick(s.deps(root))
    assert _rec(root)["state"] == "electron-hold" and s.runs == []
    assert "differs from app/package.json" in _rec(root)["electron_hold"]["why"]
