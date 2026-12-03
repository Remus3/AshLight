"""TC-SWAP-REQS (research 0071 section 5, gap 2): an unmet requirement
after the swap.

A card part (TC-CARD-PARTS). With the calc on, the "pob" and "mods"
stages measure the build with the checked item swapped in; delta.item_delta
also reads Path of Building's own Str / Dex / Int and ReqStr / ReqDex /
ReqInt for that swap (calcwire.ATTR_KEYS, the names
theorycraft/health.py reads; PoB's ReqX holds the gem requirements too)
and lists in the comparison's "reqs" each attribute the swap leaves short,
or shorter than before. This part turns the headline slot's list into one
dashboard note: "Path of Building says this item in Gloves leaves you 15
Strength short." It never changes the word, tone, head or overlay line;
the calc off, a failed calc or no shortfall adds nothing. Rides the press
and its staged calc: no extra calc call, no extra key.

Value: {"slot", "short": [{"name", "short"}]} or None. AshLight's own
words (server/al/text/swapreqs.py); nothing here reads the clipboard or
sends anything anywhere.
"""

from ...text import swapreqs as words_mod

NAME = "swapreqs"
ORDER = 22  # after keep (20), before uncut (25): an item part
MAX_ROWS = 3  # Strength, Dexterity, Intelligence


def _short(row):
    if not isinstance(row, dict) or row.get("name") not in words_mod.NAMES:
        return None
    have, need = row.get("have"), row.get("need")
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in (have, need)):
        return None
    gap = round(need - have, 1)
    if not gap > 0:
        return None
    return {"name": row["name"], "short": int(gap) if float(gap).is_integer() else gap}


def compute(ctx):
    result = ctx.get("result") if isinstance(ctx, dict) else None
    if not isinstance(result, dict) or not result.get("ok"):
        return None
    comps = result.get("comparisons")
    best = next((c for c in comps if isinstance(c, dict)
                 and c.get("slot") == result.get("slot")),
                None) if isinstance(comps, list) else None
    if best is None or not isinstance(best.get("reqs"), list):
        return None
    short = [s for s in (_short(r) for r in best["reqs"][:MAX_ROWS]) if s is not None]
    slot = best.get("slot")
    if not short or not isinstance(slot, str):
        return None
    value = {"slot": slot, "short": short}
    return value if words_mod.note(value) else None


def words(value, card, out):
    line = words_mod.note(value)
    if line:
        out["notes"].append(line)
