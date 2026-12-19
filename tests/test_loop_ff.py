"""W51-FLEET-4: a one-commit lane branch on an unmoved main whose merge would
close no ROADMAP row lands by fast-forward; every other case keeps its merge
commit (a row to close, main moved, a salvaged commit, a session's ruling)."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import al_loop  # noqa: E402
import loop_review  # noqa: E402

from al_loopkit import deps, git, git_world, isolate_git, real_git  # noqa: E402

pytestmark = pytest.mark.git


@pytest.fixture(autouse=True)
def _isolated_git(monkeypatch):
    isolate_git(monkeypatch)


def _world(tmp_path, kind="order", msg="chore(order-012): work", commits=1, **extra):
    root, wt = git_world(tmp_path, kind=kind)
    for n in range(commits):
        (wt / f"f{n}.txt").write_text("x\n", newline="\n")
        git(wt, "add", "-A")
        git(wt, "commit", "-q", "-m", msg)
    items = al_loop.Items(root)
    rec = dict(items.get("012"), state="committed", verdict="PASS",
               commit=git(wt, "rev-parse", "HEAD"))
    rec.update(extra)
    items.put(rec)
    return root, rec


def _merge(root, rec, git_fn=real_git):
    al_loop.Tick(deps(root, git=git_fn), no_push=True).merge(rec)
    assert al_loop.Items(root).get(rec["id"])["state"] == "merged"
    assert git(root, "status", "--porcelain") == ""
    return git(root, "rev-parse", "main")


def _is_merge(root):
    return len(git(root, "log", "-1", "--format=%P", "main").split()) == 2


def test_one_commit_on_an_unmoved_main_lands_without_a_merge_commit(tmp_path):
    root, rec = _world(tmp_path, keep_ref="refs/al/keep/012")
    git(root, "update-ref", "refs/al/keep/012", rec["commit"])
    assert _merge(root, rec) == rec["commit"]
    assert not _is_merge(root) and (root / "f0.txt").exists()
    assert "keep_ref" not in al_loop.Items(root).get("012")
    assert git(root, "for-each-ref", "refs/al/keep") == ""


def test_a_plan_whose_row_is_already_closed_fast_forwards(tmp_path):
    root, rec = _world(tmp_path, kind="plan", id="001")  # the [x] row of al_loopkit.ROADMAP
    assert _merge(root, rec) == rec["commit"]


def test_a_merge_that_closes_a_row_keeps_its_merge_commit(tmp_path):
    root, rec = _world(tmp_path, kind="plan")
    _merge(root, rec)
    assert _is_merge(root) and "- [x] 012 " in (root / "ROADMAP.md").read_text()


def test_a_moved_main_keeps_its_merge_commit(tmp_path):
    root, rec = _world(tmp_path)
    (root / "other.txt").write_text("y\n", newline="\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "chore: moved")
    _merge(root, rec)
    assert _is_merge(root)


def test_two_commits_keep_their_merge_commit(tmp_path):
    root, rec = _world(tmp_path, commits=2)
    _merge(root, rec)
    assert _is_merge(root)


def test_a_salvaged_commit_still_meets_mains_hook(tmp_path):
    msg = loop_review.salvage_message("chore(order-012): work\n\nbody\n")
    root, rec = _world(tmp_path, msg=msg)
    _merge(root, rec)
    assert _is_merge(root)


def test_a_ruling_keeps_the_merge_body_that_records_it(tmp_path):
    root, rec = _world(tmp_path, ruling=dict(text="the nit is cosmetic"))
    _merge(root, rec)
    assert _is_merge(root)
    assert "ruling: the nit is cosmetic" in git(root, "log", "-1", "--format=%B", "main")


def test_a_refused_fast_forward_falls_back_to_a_merge_commit(tmp_path):
    root, rec = _world(tmp_path)

    def no_ff(args, cwd, input=None):
        if "--ff-only" in args:
            return subprocess.CompletedProcess(args, 1, "", "refused")
        return real_git(args, cwd, input)

    _merge(root, rec, git_fn=no_ff)
    assert _is_merge(root)
