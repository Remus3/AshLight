"""CLOCK-TEXT-ONE-FORM: server/ holds the m:ss / h:mm:ss form once
(server/al/clock.py), and every caller keeps its own None / rounding rule."""

import pathlib

from server.al import clock, mapladder, mapstats, overlayview, pace
from server.al import runhistory, runs

ROOT = pathlib.Path(__file__).resolve().parent.parent
FORM = "{h}:{m:02d}:{sec:02d}"


def test_server_holds_one_clock_format_string():
    hits = []
    for p in sorted((ROOT / "server").rglob("*.py")):
        n = p.read_text(encoding="utf-8").count(FORM)
        if n:
            hits.append((p.relative_to(ROOT).as_posix(), n))
    assert hits == [("server/al/clock.py", 1)]


def test_clock_text_form():
    assert clock.clock_text(0) == "0:00"
    assert clock.clock_text(59.9) == "0:59"
    assert clock.clock_text(61) == "1:01"
    assert clock.clock_text(3600) == "1:00:00"
    assert clock.clock_text(3725) == "1:02:05"
    assert clock.clock_text(-5) == "0:00"


def test_callers_keep_their_differences():
    assert runs.clock_text(None) == "--:--"
    assert overlayview._clock_text(59.6) == "1:00"
    for f in (runs.clock_text, mapstats.clock_text, mapladder._clock,
              pace._clock, runhistory._fmt):
        assert f(59.6) == "0:59"
        assert f(3725.9) == "1:02:05"
        assert f(-3) == "0:00"
