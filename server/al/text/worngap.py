"""Worn gear gap words (TC-WORN-GAP, decision 0105).

The rows of the Build card's gap line, built from theorycraft/worngap.rank().
Copy sheet: docs/design/copy/worngap.md. At most 3 rows of at most
ROW_MAX characters, ASCII, no exclamation mark. Every figure is a Path of
Building percent change, rounded to a whole number; a figure that rounds to
0 is left out. Pure constants and functions; stdlib only.
"""

ROW_MAX = 84  # the longest slot name with two 3-digit figures fits

FIRST = "Biggest gap: {slot}, about {figures} behind the plan"
NEXT = "Then: {slot}, about {figures} behind"
BOTH = "{dps} percent DPS / {ehp} percent EHP"
DPS = "{dps} percent DPS"
EHP = "{ehp} percent EHP"
PARTIAL = "Partial: Path of Building stopped early, so more gaps may exist."
CLIP = "..."


def _ascii(text):
    return " ".join("".join(c for c in str(text) if 32 <= ord(c) < 127).split())


def figures(gap):
    """'12 percent DPS / 4 percent EHP', one of the two, or None."""
    dps = int(round(gap.get("dps") or 0))
    ehp = int(round(gap.get("ehp") or 0))
    if dps and ehp:
        return BOTH.format(dps=dps, ehp=ehp)
    if dps:
        return DPS.format(dps=dps)
    if ehp:
        return EHP.format(ehp=ehp)
    return None


def rows(gaps, partial=False):
    """At most 3 rows: the biggest gap, then the next ones; a partial read
    keeps its last row for the PARTIAL sentence."""
    room = 3 - (1 if partial else 0)
    out = []
    for gap in gaps or ():
        if len(out) >= room:
            break
        fig = figures(gap)
        slot = _ascii(gap.get("slot") or "")
        if fig is None or not slot:
            continue
        tpl = FIRST if not out else NEXT
        room_slot = ROW_MAX - len(tpl.format(slot="", figures=fig))
        if len(slot) > room_slot:  # only the name takes the ellipsis
            slot = slot[:max(room_slot - len(CLIP), 0)] + CLIP
        out.append(tpl.format(slot=slot, figures=fig))
    if partial and out:
        out.append(PARTIAL)
    return out
