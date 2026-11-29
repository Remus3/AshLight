"""LOOP-LANE-WT-CLEAN (decision 0098): tools/al_lane.py clean over a scratch
repo and a scratch linked worktree under tmp_path. The Recycle Bin is a fake
that moves the file into tmp_path, so no test touches the real bin, a live
lane worktree or a live control file (fleet_test_guard)."""

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import al_lane  # noqa: E402
import al_loop  # noqa: E402

import al_loopkit  # noqa: E402
from al_loopkit import ROADMAP, deps, git, isolate_git, make_root  # noqa: E402

SAME = b"line one\nline two\n"
MAIN_OTHER = b"main text\n"
LANE_OTHER = b"lane text, never merged\n"


@pytest.fixture(autouse=True)
def _isolated_git(monkeypatch):
    isolate_git(monkeypatch)
    al_loopkit.stub_git(monkeypatch)


class FakeBin:
    """Stands in for lane_samples.recycle: moves the file into tmp_path."""

    def __init__(self, where):
        self.where, self.calls = Path(where), []
        self.where.mkdir(parents=True, exist_ok=True)

    def __call__(self, path):
        self.calls.append(Path(path))
        shutil.move(str(path), str(self.where / f"{len(self.calls)}-{Path(path).name}"))
        return True


def _world(tmp_path):
    """main repo: commit A (README, .gitignore), then on main commit B adding
    docs/same.md and docs/other.md. lane-0 is a linked worktree detached at A
    holding untracked copies: same.md identical, other.md different, new.txt
    not on main, plus an ignored seed file."""
    main = tmp_path / "main"
    main.mkdir()
    git(main, "init", "-q", "-b", "main")
    (main / "README.md").write_bytes(b"readme\n")
    (main / ".gitignore").write_bytes(b"seed.json\n")
    git(main, "add", "-A")
    git(main, "commit", "-q", "-m", "a")
    base = git(main, "rev-parse", "HEAD")
    (main / "docs").mkdir()
    (main / "docs" / "same.md").write_bytes(SAME)
    (main / "docs" / "other.md").write_bytes(MAIN_OTHER)
    git(main, "add", "-A")
    git(main, "commit", "-q", "-m", "b")
    wt = tmp_path / "wt" / "lane-0"
    git(main, "worktree", "add", "-q", "--detach", str(wt), base)
    (wt / "docs").mkdir()
    (wt / "docs" / "same.md").write_bytes(SAME)
    (wt / "docs" / "other.md").write_bytes(LANE_OTHER)
    (wt / "new.txt").write_bytes(b"findings\n")
    (wt / "seed.json").write_bytes(b"{}\n")
    return main, wt


@pytest.mark.git
def test_identical_removed_different_kept_and_named(tmp_path):
    main, wt = _world(tmp_path)
    bin_ = FakeBin(tmp_path / "bin")
    res = al_lane.clean_worktree(wt, recycle_fn=bin_)
    assert res["removed"] == ["docs/same.md"]
    assert not (wt / "docs" / "same.md").exists()
    assert (bin_.where / "1-same.md").read_bytes() == SAME  # recycled, not unlinked
    kept = {k["path"]: k["why"] for k in res["kept"]}
    assert kept == {"docs/other.md": "differs from main", "new.txt": "not on main"}
    assert (wt / "docs" / "other.md").read_bytes() == LANE_OTHER
    assert (wt / "new.txt").exists() and (wt / "seed.json").exists()  # ignored: untouched
    assert res["clean"] is False and len(res["status"]) == 2  # read back after
    line = al_lane.clean_line(res)
    assert line.startswith("lane-0: removed 1, kept 2, dirty")
    assert "docs/other.md (differs from main)" in line and "new.txt (not on main)" in line


@pytest.mark.git
def test_all_identical_reads_back_clean(tmp_path):
    main, wt = _world(tmp_path)
    (wt / "docs" / "other.md").write_bytes(MAIN_OTHER)
    (wt / "new.txt").unlink()
    res = al_lane.clean_worktree(wt, recycle_fn=FakeBin(tmp_path / "bin"))
    assert sorted(res["removed"]) == ["docs/other.md", "docs/same.md"]
    assert res["kept"] == [] and res["clean"] is True and res["status"] == []


@pytest.mark.git
def test_dry_run_and_failed_recycle_keep_every_file(tmp_path):
    main, wt = _world(tmp_path)
    res = al_lane.clean_worktree(wt, dry_run=True)
    assert res["removed"] == ["docs/same.md"] and (wt / "docs" / "same.md").exists()
    assert al_lane.clean_line(res, dry_run=True).startswith("lane-0: would remove 1")

    def refuse(path):
        raise OSError("bin refused")
    res = al_lane.clean_worktree(wt, recycle_fn=refuse)
    assert res["removed"] == []
    assert {"path": "docs/same.md", "why": "recycle failed"} in res["kept"]
    assert (wt / "docs" / "same.md").read_bytes() == SAME


@pytest.mark.git
def test_default_recycle_is_lane_samples(tmp_path, monkeypatch):
    import lane_samples
    main, wt = _world(tmp_path)
    bin_ = FakeBin(tmp_path / "bin")
    monkeypatch.setattr(lane_samples, "recycle", bin_)
    res = al_lane.clean_worktree(wt)
    assert res["removed"] == ["docs/same.md"] and len(bin_.calls) == 1


@pytest.mark.git
def test_clean_lanes_skips_running_held_and_foreign_trees(tmp_path):
    main, wt = _world(tmp_path)
    bin_ = FakeBin(tmp_path / "bin")
    wt_of = {0: wt, 1: tmp_path / "wt" / "lane-1"}.get  # lane-1 missing: skipped

    def run(rows=(), skip=(), owner=main):
        return al_lane.clean_lanes(owner, 2, list(rows), wt_of, skip=skip, recycle_fn=bin_)

    assert run(rows=[{"index": 0, "state": "RUNNING", "lane": "build"}]) == []
    assert run(skip=[str(wt)]) == []
    assert run(owner=tmp_path / "elsewhere") == []  # not this repo's worktree
    assert bin_.calls == [] and (wt / "docs" / "same.md").exists()
    res = run()
    assert [r["removed"] for r in res] == [["docs/same.md"]]


def _tick_deps(tmp_path, lane_clean):
    root = make_root(tmp_path, roadmap=ROADMAP.replace("- [ ] 013 Season pass tracker\n", ""),
                     handoff="")
    return deps(root, lane_clean=lane_clean)


def test_tick_runs_clean_before_dispatch_and_logs_kept(tmp_path):
    calls = []

    def fake(skip, dry=False):
        calls.append((set(skip), dry))
        return [{"worktree": "x/lane-0", "removed": ["a.md"], "status": ["?? b.md"],
                 "kept": [{"path": "b.md", "why": "differs from main"}], "clean": False}]
    d = _tick_deps(tmp_path, fake)
    doc = al_loop.tick(deps=d, no_push=True)
    assert len(calls) == 1 and calls[0][1] is False  # once a tick, live
    assert "012" in d.seen["launch"]
    log = " | ".join(doc["log"])
    assert "lane clean: lane-0: removed 1, kept 1" in log
    assert "lane-0 kept b.md (differs from main)" in log


def test_tick_clean_error_never_blocks_dispatch(tmp_path):
    def broken(skip, dry=False):
        raise RuntimeError("git ls-files: boom")
    d = _tick_deps(tmp_path, broken)
    doc = al_loop.tick(deps=d, no_push=True)
    assert "012" in d.seen["launch"]
    assert any(x.startswith("lane clean failed: RuntimeError") for x in doc["log"])


def test_default_deps_never_touch_a_foreign_lane_tree(tmp_path):
    """deps() leaves lane_worktree at the kit path (the live sidecar lanes on a
    dev host); their .git files name another repo, so nothing is cleaned."""
    root = make_root(tmp_path, roadmap="", handoff="")
    d = deps(root)
    seen = []
    res = al_lane.clean_lanes(d.main_tree, 3, [], d.lane_worktree, recycle_fn=seen.append)
    assert res == [] and seen == []
