"""AL-W49-2: tools/park_causes.py counts WIP gate-failure parks per failing
test id from commit messages (pure count; the git read is covered by
tests/test_loop_failed_park.py on a real git world)."""

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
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


def test_main_prints_most_parks_first(monkeypatch):
    monkeypatch.setattr(park_causes, "read_messages", lambda root: [NEW_A, NEW_B, OLD])
    buf = io.StringIO()
    assert park_causes.main([], out=buf) == 0
    assert buf.getvalue().splitlines() == [
        "2 tests/test_a.py::test_1", "1 (no test id)", "1 tests/test_b.py::test_2"]
    buf = io.StringIO()
    park_causes.main(["--json"], out=buf)
    assert '"tests/test_a.py::test_1": 2' in buf.getvalue()
