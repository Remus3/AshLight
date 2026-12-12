"""ROADMAP-ROW-INTEGRITY: a row's indented continuation lines attach to the
nearest row header above them (ROW_CONT_RX), so a one-line row filed between
an open row's header and its continuation steals that continuation. The
static check tools/roadmap.py split_rows flags an open row whose header line
is cut (no continuation right below it, no sentence end) and is followed by
another row header; lint fails naming both rows, and the tick lists the rows
as skipped instead of dispatching them."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import al_loop  # noqa: E402
import roadmap  # noqa: E402

from al_loopkit import deps, isolate_git, make_root  # noqa: E402


@pytest.fixture(autouse=True)
def _isolated_git(monkeypatch):
    isolate_git(monkeypatch)


# The 2026-12-12 shape: SPLITME's header is cut mid-sentence, two one-line
# rows were filed under it, and its continuation now hangs under THIEF.
SPLIT = """# AshLight roadmap

- [x] SKELETON (build) The skeleton. -- done 2026-10-04 (session)
- [ ] SPLITME (review) Close the thing from the log. ACCEPT: python -m
- [ ] INTRUDER (build) A one-line row filed in the gap. ACCEPT: it works.
- [ ] THIEF (build) Another one-line row. ACCEPT: it works too.
  server.al.thing check exits 0. BLOCKED: normal play.
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] WRAPPED (build) A wrapped row whose header line stops at a
  word boundary and continues here. ACCEPT: wrapped works.
"""

WHOLE = """# AshLight roadmap

- [x] SKELETON (build) The skeleton. -- done 2026-10-04 (session)
- [ ] SPLITME (review) Close the thing from the log. ACCEPT: python -m
  server.al.thing check exits 0. BLOCKED: normal play.
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] INTRUDER (build) A one-line row filed in the gap. ACCEPT: it works.
- [ ] THIEF (build) Another one-line row. ACCEPT: it works too.
- [ ] WRAPPED (build) A wrapped row whose header line stops at a
  word boundary and continues here. ACCEPT: wrapped works.
"""


def _write(root, text):
    p = Path(root) / roadmap.ROADMAP_REL
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="ascii", newline="\n")


def _split_probs(probs):
    return [p for p in probs if "split row" in p]


def test_split_rows_names_the_cut_row_the_intruder_and_the_holder():
    found = roadmap.split_rows(SPLIT)
    assert found == [{"id": "SPLITME", "line": 4, "intruder": "INTRUDER",
                      "holder": "THIEF"}]


def test_lint_fails_on_a_split_row_naming_both_rows(tmp_path):
    _write(tmp_path, SPLIT)
    probs = _split_probs(roadmap.lint(tmp_path))
    assert len(probs) == 1
    assert "SPLITME" in probs[0] and "INTRUDER" in probs[0] and "THIEF" in probs[0]
    assert probs[0].startswith("ROADMAP.md:4:")
    # --open-only lints open rows, and the cut row is open: still refused
    assert _split_probs(roadmap.lint(tmp_path, open_only=True)) == probs
    assert roadmap.main(["lint", "--root", str(tmp_path)]) == 1


def test_whole_rows_and_wrapped_rows_pass(tmp_path):
    assert roadmap.split_rows(WHOLE) == []
    _write(tmp_path, WHOLE)
    assert roadmap.lint(tmp_path) == []


def test_a_cut_header_at_the_end_or_before_prose_is_not_a_split():
    # no row header right below the cut line: nothing was filed in the gap
    assert roadmap.split_rows("- [ ] LAST (build) Ends without a stop") == []
    assert roadmap.split_rows("- [ ] CUT (build) Ends without a stop\n\n## Next\n") == []


def test_terse_titles_without_an_orphaned_continuation_are_not_splits():
    # the loop tests' fixture style: period-less one-line titles
    terse = ("- [x] 001 Skeleton -- done 2026-10-04\n- [ ] 012 Grind spot\n"
             "- [ ] 013 Season pass tracker\n- [ ] 014 Coupon check\n")
    assert roadmap.split_rows(terse) == []
    # a terse row above a wrapped row (its header ends mid-sentence): the
    # continuation is the wrapped row's own
    wrapped = ("- [ ] 012 Grind spot\n- [ ] 013 Season pass tracker\n"
               "  DEPENDS: 001.\n- [ ] 014 A wrapped row that stops at\n"
               "  a word boundary.\n")
    assert roadmap.split_rows(wrapped) == []


def test_a_done_row_is_not_checked():
    text = "- [x] OLD (build) Cut done row\n- [ ] NEXT (build) A row.\n"
    assert roadmap.split_rows(text) == []


def test_the_current_roadmap_has_no_split_row():
    text = (ROOT / roadmap.ROADMAP_REL).read_text(encoding="utf-8")
    assert roadmap.split_rows(text) == []
    assert _split_probs(roadmap.lint(ROOT)) == []


@pytest.mark.git
def test_the_tick_refuses_to_dispatch_a_split_row(tmp_path):
    root = make_root(tmp_path, roadmap=SPLIT, handoff="")
    d = deps(root)
    tick = al_loop.Tick(d)
    _rows, work, skipped = tick.work_list()
    plans = [w["id"] for w in work if w["kind"] == "plan"]
    assert "SPLITME" not in plans and "THIEF" not in plans
    assert "INTRUDER" in plans and "WRAPPED" in plans
    split = {s["id"]: s for s in skipped if s.get("skip") == "split"}
    assert set(split) == {"SPLITME", "THIEF"}
    assert "INTRUDER" in split["SPLITME"]["reason"]
    assert "SPLITME" in split["THIEF"]["reason"]
    al_loop.tick(deps=d, no_push=True)
    assert "SPLITME" not in d.seen["launch"] and "THIEF" not in d.seen["launch"]
