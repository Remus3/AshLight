"""LOOP-LIMIT-NOCOUNT (decision 0055 amendment 2026-12-01): a lane run that
fails on the proxy or usage limit gives its attempt back (paused, backoff
set); any other failing run still counts its attempt."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import al_loop  # noqa: E402
import loop_base  # noqa: E402

from al_loopkit import deps, isolate_git, make_root, stub_git  # noqa: E402

PROXY = "API Error: 429 Server is temporarily limiting requests"


@pytest.fixture(autouse=True)
def _isolated_git(monkeypatch):
    isolate_git(monkeypatch)
    stub_git(monkeypatch)


def _dispatched(root, attempts=2):
    items = al_loop.Items(root)
    items.put({"id": "012", "kind": "plan", "state": "dispatched", "lane": "data",
               "prompt": "p", "title": "t", "label": "l", "attempts": attempts})
    return items


def _lane(rc, error):
    def run_lane(lane, prompt, **kw):
        return {"rc": rc, "error": error, "worktree": "wt", "result": None}
    return run_lane


@pytest.mark.parametrize("text", [
    "Server is temporarily limiting requests",
    "SERVER IS TEMPORARILY LIMITING REQUESTS (not usage)",
    "usage limit reached", "rate-limit", "HTTP 429", "overloaded"])
def test_limit_rx_matches_proxy_and_known_limits(text):
    assert loop_base.is_limit(text)


@pytest.mark.parametrize("text", [
    "", None, "tests failed", "limiting factor", "requests module missing",
    "temporarily unavailable"])
def test_limit_rx_stays_narrow(text):
    assert not loop_base.is_limit(text)


@pytest.mark.parametrize("error", [
    "Server is temporarily limiting requests", "usage limit reached"])
def test_limit_failure_pauses_with_attempts_unchanged_and_backoff(tmp_path, error):
    root = make_root(tmp_path)
    items = _dispatched(root, attempts=2)
    d = deps(root)
    assert al_loop.lane_worker("012", deps=d, run_lane=_lane(1, error)) == 0
    rec = items.get("012")
    # attempts was 2 at dispatch (the dispatch's +1 included): one is given back
    assert rec["state"] == "paused" and rec["attempts"] == 1
    assert rec["error"].startswith("paused: ") and error in rec["error"]
    assert al_loop.dispatchable(rec)
    assert al_loop.backoff_until(root) > d.clock()
    assert al_loop.spawn_block(root, d.budget, d.clock()) == "backoff"


def test_two_limit_failures_never_give_the_row_up(tmp_path):
    root = make_root(tmp_path)
    items = _dispatched(root, attempts=0)
    for _ in range(al_loop.MAX_ATTEMPTS + 1):
        al_loop.backoff_clear(root)  # each run reaches the lane, not the pre-check
        rec = items.get("012")
        items.put(dict(rec, state="dispatched", attempts=rec.get("attempts", 0) + 1))
        al_loop.lane_worker("012", deps=deps(root), run_lane=_lane(1, PROXY))
        assert items.get("012")["state"] == "paused"
    assert items.get("012")["attempts"] == 0
    assert al_loop.dispatchable(items.get("012"))


def test_limit_in_result_text_also_pauses(tmp_path):
    root = make_root(tmp_path)
    items = _dispatched(root, attempts=1)

    def run_lane(lane, prompt, **kw):
        return {"rc": 1, "error": None, "worktree": "wt", "result": PROXY}

    al_loop.lane_worker("012", deps=deps(root), run_lane=run_lane)
    rec = items.get("012")
    assert rec["state"] == "paused" and rec["attempts"] == 0
    assert rec["error"] == "paused: usage limit"


def test_non_limit_failure_still_counts_its_attempt(tmp_path):
    root = make_root(tmp_path)
    items = _dispatched(root, attempts=2)
    d = deps(root)
    assert al_loop.lane_worker("012", deps=d, run_lane=_lane(1, "tests failed")) == 0
    rec = items.get("012")
    assert rec["state"] == "ran" and rec["attempts"] == 2 and rec["rc"] == 1
    assert rec["error"] == "tests failed"
    assert al_loop.backoff_until(root) == 0


def test_rc_zero_with_limit_words_is_a_normal_run(tmp_path):
    root = make_root(tmp_path)
    items = _dispatched(root, attempts=1)
    al_loop.lane_worker("012", deps=deps(root),
                        run_lane=_lane(0, None))
    rec = items.get("012")
    assert rec["state"] == "ran" and rec["attempts"] == 1
