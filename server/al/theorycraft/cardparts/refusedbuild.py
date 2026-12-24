"""The item card says why there is no DPS and EHP when Path of Building
refused the build itself: "could not be reached. Try the check again." would
be untrue, a new check changes nothing.

Value: {"why": code} or None. The words: server/al/text/refused.py.
"""

from ...text.refused import CARD
from .. import refused
from ..delta import NOTICE_FAILED

NAME = "refused_build"
ORDER = 32  # after worn_older (31)
UNREACHED = "Path of Building could not be reached. Try the check again."


def compute(ctx):
    result = ctx.get("result") if isinstance(ctx, dict) else None
    calc = result.get("calc") if isinstance(result, dict) else None
    if not isinstance(calc, dict) or calc.get("notice") != NOTICE_FAILED:
        return None
    why = refused.why(ctx.get("build"))
    return {"why": why} if why else None


def words(value, card, out):
    text = CARD.get(value.get("why")) if isinstance(value, dict) else None
    if text and isinstance(out.get("calc"), str):
        out["calc"] = out["calc"].replace(UNREACHED, text)
