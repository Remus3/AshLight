"""A worn item saved by an older version (decision 0052, amendment of
2026-12-24): what the card says about it.

LastEval.older_worn() gives ctx["older_worn"] when the headline slot's worn
item was filed before the store kept its corrupted state, granted skill,
rune sockets and unread lines. "tell" (once ever) adds one dashboard note;
"as_filed" corrects the calc sentence, whose quality note would be wrong:
no quality was raised on either item (worngear.Baseline.compared).

Value: {"tell", "as_filed"} or None. The words: server/al/text/wornplan.py.
"""

from ...text.itemcheck import QUALITY_NOTE
from ...text.wornplan import AS_FILED_NOTE, OLDER_NOTE

NAME = "worn_older"
ORDER = 31  # after worn (30)


def compute(ctx):
    older = ctx.get("older_worn") if isinstance(ctx, dict) else None
    if not isinstance(older, dict) or not (older.get("tell") or older.get("as_filed")):
        return None
    return {"tell": bool(older.get("tell")), "as_filed": bool(older.get("as_filed"))}


def words(value, card, out):
    if not isinstance(value, dict):
        return
    if value.get("tell"):
        out["notes"].append(OLDER_NOTE)
    if value.get("as_filed") and isinstance(out.get("calc"), str):
        out["calc"] = out["calc"].replace(QUALITY_NOTE, AS_FILED_NOTE)
