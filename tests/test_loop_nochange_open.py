"""LOOP-NOCHANGE-OPEN (decision 0055 amendment 2026-11-24): an empty plan run
(rc 0, clean worktree, no blocked marker) on a ROADMAP row that is still open
is refused, retried up to MAX_ATTEMPTS and then a listed gave-up, never the
silent done state no-change; an old no-change record on an open row is listed
in the checklist; the lane allow-list grants tools/docs_fresh.py only."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import al_lane  # noqa: E402
import al_loop  # noqa: E402

from al_loopkit import (  # noqa: E402
    FakeSpawn, deps, git, git_world, isolate_git, make_root, real_git, stub_git)

BUSY = [{"index": i, "state": "RUNNING", "lane": n}
        for i, n in enumerate(("build", "data", "review"))]


@pytest.fixture(autouse=True)
def _isolated_git(monkeypatch):
    isolate_git(monkeypatch)
    stub_git(monkeypatch)


def _empty_run(tmp_path, attempts=None, kind="plan"):
    root, wt = git_world(tmp_path, kind=kind)
    (wt / "feature.txt").unlink()
    if attempts is not None:
        items = al_loop.Items(root)
        items.put(dict(items.get("012"), attempts=attempts))
    return root


def _close_row(root):
    rm = root / "ROADMAP.md"
    rm.write_text(al_loop.flip_roadmap(rm.read_text(), "012", "done"), newline="\n")


def _row(doc, iid):
    return next((r for r in doc["checklist"] if r["id"] == iid), None)


@pytest.mark.git
def test_empty_run_on_an_open_row_is_refused_not_no_change(tmp_path):
    root = _empty_run(tmp_path, attempts=1)
    d = deps(root, git=real_git, lane_state=lambda: BUSY)
    al_loop.tick(deps=d, no_push=True)
    rec = al_loop.Items(root).get("012")
    assert rec["state"] == "refused" and rec["error"] == "no change, row still open"
    assert al_loop.dispatchable(rec, {"012"})


@pytest.mark.git
def test_empty_run_on_an_open_row_is_redispatched(tmp_path):
    root = _empty_run(tmp_path, attempts=1)
    d = deps(root, git=real_git)
    al_loop.tick(deps=d, no_push=True)
    rec = al_loop.Items(root).get("012")
    assert "012" in d.seen["launch"] and rec["state"] == "dispatched"
    assert rec["attempts"] == 2


@pytest.mark.git
def test_empty_runs_out_of_attempts_give_up_and_are_listed(tmp_path):
    root = _empty_run(tmp_path, attempts=al_loop.MAX_ATTEMPTS)
    d = deps(root, git=real_git)
    al_loop.tick(deps=d, no_push=True)
    doc = al_loop.tick(deps=d, no_push=True)
    rec = al_loop.Items(root).get("012")
    assert rec["state"] == "gave-up" and "012" not in d.seen["launch"]
    assert _row(doc, "012")["state"] == "gave-up"


@pytest.mark.git
def test_empty_run_on_a_closed_row_stays_no_change(tmp_path):
    root = _empty_run(tmp_path, attempts=1)
    _close_row(root)
    d = deps(root, git=real_git)
    doc = al_loop.tick(deps=d, no_push=True)
    assert al_loop.Items(root).get("012")["state"] == "no-change"
    assert _row(doc, "012") is None


@pytest.mark.git
def test_empty_non_plan_run_stays_no_change(tmp_path):
    root = _empty_run(tmp_path, kind="order")
    d = deps(root, git=real_git, lane_state=lambda: BUSY)
    al_loop.tick(deps=d, no_push=True)
    assert al_loop.Items(root).get("012")["state"] == "no-change"


def _old_record(tmp_path):
    root = make_root(tmp_path, handoff="")
    al_loop.Items(root).put({"id": "012", "kind": "plan", "state": "no-change",
                             "attempts": 1, "title": "Grind spot recommender",
                             "label": "l", "rearmed": False})
    return root


def test_old_no_change_record_on_an_open_row_is_listed(tmp_path):
    root = _old_record(tmp_path)
    d = deps(root)
    doc = al_loop.tick(deps=d, no_push=True)
    row = _row(doc, "012")
    assert row is not None and row["state"] == al_loop.NO_CHANGE_OPEN
    assert row["state"] == "no-change, row still open"
    assert "012" not in d.seen["launch"]  # listed for a session, not retried


def test_old_no_change_record_on_a_closed_row_is_not_listed(tmp_path):
    root = _old_record(tmp_path)
    _close_row(root)
    doc = al_loop.tick(deps=deps(root), no_push=True)
    assert _row(doc, "012") is None


# ------------------------------------------- W51-AL-3: a clean tree at the commit step

def _emptied_by_review(tmp_path, kind):
    """The lane tree is dirty when the review starts and clean at the commit."""
    root, wt = git_world(tmp_path, kind=kind)

    def verify(kw):
        (wt / "feature.txt").unlink()
        return {"rc": 0, "error": None, "result": "VERDICT: PASS"}

    head = git(root, "rev-parse", "main")
    d = deps(root, git=real_git, spawn=FakeSpawn([verify]), lane_state=lambda: BUSY)
    al_loop.tick(deps=d, no_push=True)
    assert git(root, "rev-parse", "main") == head
    assert git(root, "for-each-ref", "refs/al/keep") == ""
    return al_loop.Items(root).get("012")


@pytest.mark.git
def test_clean_tree_at_the_commit_step_is_no_change(tmp_path):
    rec = _emptied_by_review(tmp_path, "order")
    assert rec["state"] == "no-change" and "commit" not in rec


@pytest.mark.git
def test_clean_tree_at_the_commit_step_on_an_open_row_is_refused(tmp_path):
    rec = _emptied_by_review(tmp_path, "plan")
    assert rec["state"] == "refused" and rec["error"] == "no change, row still open"


def _old_failed(root, iid, commit, error="lane commit refused: nothing to commit, "
                                         "working tree clean"):
    ref = f"refs/al/keep/{iid}"
    git(root, "update-ref", ref, commit)
    al_loop.Items(root).put({"id": iid, "kind": "order", "state": "failed", "lane": "review",
                             "title": "t", "label": "l", "commit": commit, "keep_ref": ref,
                             "error": error})


@pytest.mark.git
def test_old_failed_records_with_nothing_to_commit_are_cleared(tmp_path):
    root, wt = git_world(tmp_path, kind="order")
    al_loop.Items(root).drop("012")
    git(wt, "commit", "-q", "--allow-empty", "-m", "chore: empty")
    empty = git(wt, "rev-parse", "HEAD")
    git(wt, "add", "-A")
    git(wt, "commit", "-q", "-m", "chore: real work")
    real = git(wt, "rev-parse", "HEAD")
    _old_failed(root, "N0000001", empty)
    _old_failed(root, "N0000002", real)  # a kept diff is never cleared
    _old_failed(root, "N0000003", empty, error="lane commit refused: leak sweep HALT")
    doc = al_loop.tick(deps=deps(root, git=real_git), no_push=True)
    recs = al_loop.Items(root).all()
    assert recs["N0000001"]["state"] == "no-change" and "keep_ref" not in recs["N0000001"]
    assert recs["N0000002"]["state"] == recs["N0000003"]["state"] == "failed"
    assert git(root, "for-each-ref", "--format=%(refname)", "refs/al/keep").split() == [
        "refs/al/keep/N0000002", "refs/al/keep/N0000003"]
    assert "N0000001: no-change" in doc["log"]


def test_lane_tools_grant_docs_fresh_but_not_electron_pin():
    assert "Bash(python tools/docs_fresh.py:*)" in al_lane.GATE_TOOLS.split(",")
    assert not any("electron_pin" in t for t in al_lane.CODE_EXTRA)
