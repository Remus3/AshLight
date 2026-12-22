"""Checked items words (CHECKED-ITEMS-ONE-NAME; UTIL-PRICE-WATCH, decision
0036).

The sentences of the Prices card's "Your checked items" page, published in
the snapshot by server/al/pricewatch.py view(), and the list's name in the
saved data status lines of server/al/plug/stores.py. The list has one name
everywhere: checked items. Copy sheet: docs/design/copy/checkeditems.md,
edited in both places together; tests/test_checked_items_name.py pins it.
Constants and pure functions; stdlib only.
"""

from .plural import plural

STORE_WORDS = "checked items"  # after "your" in the saved data status lines

OFF_TEXT = ("Prices for your checked items don't update while web data is off. "
            "Turn on web data to see which prices moved.")
# UX-B9-CARDS: off with nothing checked still says how the list fills
OFF_EMPTY_TEXT = ("No checked items yet, and web data is off. With web data on, "
                  "AshLight adds each item you price with the item check hotkey.")
EMPTY_TEXT = ("No checked items yet. AshLight adds each item you price with the "
              "item check hotkey.")
QUIET_TEXT = ("Your checked items: no price moved by {pct}% or more since you "
              "checked ({items}).")
MOVE_TEXT = "{name}: {word} {pct}%, from {was} to {now} {unit}"


def quiet_text(count, pct):
    return QUIET_TEXT.format(items=plural(count, "item"), pct=pct)


def _num(n):
    if n >= 100:
        return str(int(round(n)))
    text = f"{n:.2f}".rstrip("0").rstrip(".")
    return text or "0"


def move_text(row, change):
    """One moved item's line; change is the signed fraction since the press."""
    return MOVE_TEXT.format(name=row["name"], word="up" if change > 0 else "down",
                            pct=abs(round(change * 100)), was=_num(row["value"]),
                            now=_num(row["now_value"]), unit=row["unit"])
