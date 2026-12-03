"""Config-honest words (TC-CONFIG-HONEST, decision 0105).

The Build card's rows, built from a theorycraft/confighonest read. Copy
sheet: docs/design/copy/confighonest.md. At most 2 rows of at most ROW_MAX
characters, ASCII, no exclamation mark. Every number is a raw Path of
Building output or decision 0024's percent change of two of them. A
condition is named from PoB's own option name (conditionEnemyShocked ->
"enemy shocked"), never from an own table. Nothing shows while the calc is
off, while the read runs, after a failed read or when the build ticks no
condition. Pure constants and functions; stdlib only.
"""

import re

ROW_MAX = 52
CLIP = "..."

BASE = "DPS with PoB conditions off: {dps}"
BASE_PARTIAL = "DPS with PoB conditions off: {dps} (partial)"
ADDS = "Biggest DPS gains: {items}"
ADDS_NONE = "No ticked condition adds DPS in PoB."
ADDS_UNREAD = "PoB stopped before every condition was read."
ITEM = "{name} {pct}"

_CAMEL = re.compile(r"[A-Z][a-z0-9]*")


def condition_words(name):
    """PoB's option name as plain words: conditionFullLife -> "full life"."""
    if not isinstance(name, str) or not name.startswith("condition"):
        return ""
    parts = _CAMEL.findall(name[len("condition"):])
    return " ".join(p.lower() for p in parts)


def dps_text(value):
    try:
        return "{:,}".format(int(round(float(value))))
    except (TypeError, ValueError, OverflowError):
        return ""


def pct_text(value):
    try:
        v = round(float(value))
    except (TypeError, ValueError, OverflowError):
        return ""
    return "+%d%%" % v if v >= 1 else "under +1%"


def _clip(text):
    return text if len(text) <= ROW_MAX else text[:ROW_MAX - len(CLIP)].rstrip() + CLIP


def rows(state, doc, top_rows):
    """The card rows for a read answer state, the read doc and its
    confighonest.top() rows; [] when nothing shows."""
    if state not in ("final", "partial") or not isinstance(doc, dict):
        return []
    base = dps_text(doc.get("base"))
    if doc.get("base") is None or not base:
        return []
    first = (BASE_PARTIAL if state == "partial" else BASE).format(dps=base)
    items = []
    for r in top_rows or ():
        words, pct = condition_words(r.get("name")), pct_text(r.get("pct"))
        if words and pct:
            items.append(ITEM.format(name=words, pct=pct))
    if items:
        # whole items only: an item that does not fit is dropped, never cut;
        # only a lone first item too long for the row is clipped
        kept = items[:1]
        for item in items[1:]:
            if len(ADDS.format(items=", ".join(kept + [item]))) > ROW_MAX:
                break
            kept.append(item)
        second = ADDS.format(items=", ".join(kept))
    else:
        second = ADDS_UNREAD if state == "partial" else ADDS_NONE
    return [_clip(first), _clip(second)]
