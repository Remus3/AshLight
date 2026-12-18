"""TEST-GAP-STRUCTURE-ONLY: behaviour of server/al/clock.py on bad input and
at its boundaries. The one-form check is tests/test_clock_one_form.py."""

import pytest

from server.al.clock import clock_text


def test_minute_and_hour_boundaries():
    assert clock_text(59.999) == "0:59"
    assert clock_text(60) == "1:00"
    assert clock_text(3599.999) == "59:59"
    assert clock_text(3600) == "1:00:00"


def test_hours_are_not_wrapped_at_a_day():
    assert clock_text(25 * 3600 + 61) == "25:01:01"


def test_values_just_below_zero_read_zero():
    assert clock_text(-0.5) == "0:00"
    assert clock_text(-1e12) == "0:00"


@pytest.mark.parametrize("bad, error", [
    (None, TypeError),  # callers keep their own None rule
    ("abc", ValueError),
    (float("nan"), ValueError),
    (float("inf"), OverflowError),
])
def test_bad_input_raises_and_never_prints_a_clock(bad, error):
    with pytest.raises(error):
        clock_text(bad)
