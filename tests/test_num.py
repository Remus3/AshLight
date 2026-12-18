"""NUM-PLAIN-ONE-FORM: the one plain-number check (server/al/num.py plain)
and its four callers (num.finite is pinned in test_jsonfile.py)."""

import re
from pathlib import Path

import pytest

from server.al import num

AL = Path(__file__).resolve().parents[1] / "server" / "al"
CALLERS = ("plug/explain.py", "theorycraft/gemdetail.py",
           "theorycraft/health.py", "theorycraft/searchstr.py")


@pytest.mark.parametrize("v, want", [
    (True, None), (False, None), (3, 3), (0, 0), (2.5, 2.5), ("3", None),
    (None, None), ([3], None), (float("inf"), float("inf"))])
def test_plain_keeps_numbers_only(v, want):
    got = num.plain(v)
    assert got == want
    assert type(got) is type(want)  # an int stays an int


def test_plain_passes_nan_through():
    nan = float("nan")
    assert num.plain(nan) is nan


@pytest.mark.parametrize("rel", CALLERS)
def test_callers_share_the_one_form(rel):
    text = (AL / rel).read_text(encoding="utf-8")
    assert not re.search(r"^\s*def _num\b", text, re.M), f"{rel} has its own _num again"
    assert "num.plain(" in text
