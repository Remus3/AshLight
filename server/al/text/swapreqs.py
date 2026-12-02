"""Swap requirement words (TC-SWAP-REQS, research 0071 section 5 gap 2).

The dashboard note of the item check card's "swapreqs" part
(server/al/theorycraft/cardparts/swapreqs.py): the attributes that Path of
Building says the swap leaves short of what the build's gear and skills
need, and by how much. The numbers are PoB's own (theorycraft/delta.py
swap_reqs); this module only words them. Templates:
docs/design/copy/swapreqs.md, edited in both places together;
tests/test_tc_swap_reqs.py pins every sentence exactly. Pure functions and
constants; stdlib only.
"""

from .common import _num_text

NAME_MAX = 40  # characters of a slot name kept in the note
# the attribute names the note may print (theorycraft/health.ATTRS words)
NAMES = ("Strength", "Dexterity", "Intelligence")

SHORT_TEXT = "Path of Building says this item in {slot} leaves you {short} short."


def _slot(value):
    slot = value.get("slot")
    if not isinstance(slot, str):
        return None
    slot = " ".join(slot.split())[:NAME_MAX]
    return slot if slot and slot.isascii() else None


def _parts(value):
    out = []
    rows = value.get("short")
    for row in rows if isinstance(rows, list) else ():
        if not isinstance(row, dict) or row.get("name") not in NAMES:
            continue
        n = row.get("short")
        if isinstance(n, bool) or not isinstance(n, (int, float)) or not n > 0:
            continue
        out.append(f"{_num_text(n)} {row['name']}")
    return out


def _join(parts):
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def note(value):
    """The one note for a part value, or None."""
    if not isinstance(value, dict):
        return None
    slot, parts = _slot(value), _parts(value)
    if slot is None or not parts:
        return None
    return SHORT_TEXT.format(slot=slot, short=_join(parts))
