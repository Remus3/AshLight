"""AL-W49-2: tools/park_causes.py counts WIP gate-failure parks per failing
test id from commit messages (pure count; the git read is covered by
tests/test_loop_failed_park.py on a real git world)."""

import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import commit_subject  # noqa: E402
import loop_review  # noqa: E402
import park_causes  # noqa: E402

NEW_A = ("chore(plan-x): WIP (gate-fail test_a.py::test_1 +1, adjudicate) x\n\nlabel\n\n"
         "gate-fail: tests/test_a.py::test_1\ngate-fail: tests/test_b.py::test_2\n"
         "refute-rounds: 0/3\n")
NEW_B = ("chore(plan-y): WIP (gate-fail test_a.py::test_1, adjudicate) y\n\n"
         "gate-fail: tests/test_a.py::test_1\n")
OLD = "chore(plan-z): WIP (gate failure outside the lane diff, adjudicate) z\n\nlabel\n"
OTHER = "chore(plan-w): WIP (gates failed, not merged) w\n\ngate-fail: tests/test_c.py::t\n"
PLAIN = "feat(plan-v): v\n\ngate-fail: tests/test_d.py::t\n"


def test_count_per_test_id():
    got = park_causes.count([NEW_A, NEW_B, OLD, OTHER, PLAIN, "", None])
    assert got == {"tests/test_a.py::test_1": 2, "tests/test_b.py::test_2": 1,
                   park_causes.NO_ID: 1}


def test_park_line_matches_the_loop():
    assert park_causes.PARK_LINE == loop_review.PARK_LINE


def test_subject_reason_names_the_first_test():
    why = loop_review.gate_park_why
    assert why({"gate_foreign": ["tests/test_a.py::test_1"]}) == "gate-fail test_a.py::test_1"
    assert why({"gate_foreign": ["tests/a.py::t", "tests/b.py::u", "c"]}) == \
        "gate-fail a.py::t +2"
    long = "tests/test_" + "x" * 80 + ".py::t"
    assert len(loop_review.park_short(long)) == loop_review.PARK_SHORT_MAX
    assert why({"gate_unknown": True}) == "gate-unknown red, no failing test ids"
    assert why({}) is None


def test_long_row_id_still_shows_the_test_name():
    """W51-AL-1: the row id is shortened first, the test name kept whole."""
    rid = "ENGINE-PARSER-SYSTEM-DISPATCH-ORDER-ABCD"
    assert len(rid) == 40
    for ids, want in (
            (["tests/test_al_loop_gate_cache.py::test_moved_main_is_gated_again"],
             "::test_moved_main_is_gated_again"),
            (["tests/test_budgets.py::test_real_loop_body"] * 12,
             "test_budgets.py::test_real_loop_body +11"),
            (["tests/test_release_assets.py::test_cli_builds_twice_with_the_same_bytes"],
             "gate-fail test_cli_builds_twice_with_the_same_bytes")):
        why = loop_review.gate_park_why({"gate_foreign": ids})
        s = loop_review.commit_subject({"id": rid, "kind": "plan", "title": "Parser dispatch"},
                                       wip=f"{why}, adjudicate")
        assert want in s and s.startswith("chore(plan-engi") and len(s) <= 100, s
        assert ", adjudicate)" in s and park_causes.is_park(s)
        assert commit_subject.check(s) is None
    short = loop_review.commit_subject({"id": "X", "kind": "plan", "title": "Parser dispatch"},
                                       wip="gate-fail a.py::t, adjudicate")
    assert short == "chore(plan-x): WIP (gate-fail a.py::t, adjudicate) Parser dispatch"


def _park(row, *tests, scope=None):
    body = "".join(f"gate-fail: {t}\n" for t in tests)
    item = f"loop item: {row}\n" if row else ""
    return (f"chore(plan-{scope or row}): WIP (gate-fail x, adjudicate) t\n\nlabel\n\n"
            f"{body}refute-rounds: 0/3\nverifier: none\n{item}")


def test_by_row_groups_parks_and_test_ids():
    msgs = [_park("ROW-A", "tests/test_a.py::t1"), _park("ROW-A", "tests/test_b.py::t2"),
            _park("ROW-A", "tests/test_c.py::t3", "tests/test_a.py::t1"),
            _park("ROW-B", "tests/test_a.py::t1"),
            _park(None, scope="row-c"), OTHER, PLAIN, None]
    got = park_causes.by_row(msgs)
    assert got == {
        "ROW-A": {"parks": 3, "tests": {"tests/test_a.py::t1": 2, "tests/test_b.py::t2": 1,
                                        "tests/test_c.py::t3": 1}},
        "ROW-B": {"parks": 1, "tests": {"tests/test_a.py::t1": 1}},
        "row-c": {"parks": 1, "tests": {park_causes.NO_ID: 1}},
    }


def test_row_order_most_parked_first_then_id():
    msgs = ([_park("ROW-Z", "t::1")] + [_park("ROW-M", "t::2")] * 3
            + [_park("ROW-B", "t::3")])
    rows = park_causes.row_order(park_causes.by_row(msgs))
    assert [r[0] for r in rows] == ["ROW-M", "ROW-B", "ROW-Z"]


def test_main_rows_prints_one_line_per_row(monkeypatch):
    msgs = [_park("ROW-A", "tests/test_b.py::t2"), _park("ROW-A", "tests/test_a.py::t1"),
            _park("ROW-A", "tests/test_a.py::t1"), _park("ROW-B", "tests/test_c.py::t3")]
    monkeypatch.setattr(park_causes, "read_messages", lambda root: msgs)
    buf = io.StringIO()
    assert park_causes.main(["rows"], out=buf) == 0
    assert buf.getvalue().splitlines() == [
        "3 ROW-A: tests/test_a.py::t1 x2, tests/test_b.py::t2",
        "1 ROW-B: tests/test_c.py::t3"]
    buf = io.StringIO()
    park_causes.main(["rows", "--json"], out=buf)
    doc = json.loads(buf.getvalue())
    assert list(doc) == ["ROW-A", "ROW-B"]
    assert doc["ROW-A"] == {"parks": 3, "tests": {"tests/test_a.py::t1": 2,
                                                  "tests/test_b.py::t2": 1}}


def test_main_prints_most_parks_first(monkeypatch):
    monkeypatch.setattr(park_causes, "read_messages", lambda root: [NEW_A, NEW_B, OLD])
    buf = io.StringIO()
    assert park_causes.main([], out=buf) == 0
    assert buf.getvalue().splitlines() == [
        "2 tests/test_a.py::test_1", "1 (no test id)", "1 tests/test_b.py::test_2"]
    buf = io.StringIO()
    park_causes.main(["--json"], out=buf)
    assert '"tests/test_a.py::test_1": 2' in buf.getvalue()
