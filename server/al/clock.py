"""The one m:ss / h:mm:ss clock form (CLOCK-TEXT-ONE-FORM).

A leaf module: it imports nothing from AshLight, so runs, mapladder,
mapstats, pace, runhistory and overlayview can all use it without an
import cycle. Callers keep their own None and rounding rules."""


def clock_text(s):
    """Seconds as m:ss, or h:mm:ss from one hour; truncates to whole
    seconds, negatives read 0:00."""
    s = max(0, int(s))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"
