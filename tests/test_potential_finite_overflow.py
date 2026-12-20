"""POTENTIAL-FINITE-OVERFLOW: an int too large for a float (10**400 from item
text) reads as not finite, so potential answers None instead of raising."""

from types import SimpleNamespace

from server.al.theorycraft import item as item_mod
from server.al.theorycraft import potential as pot

HUGE = 10 ** 400


def test_finite_huge_int_is_false():
    assert pot._finite(HUGE) is False
    assert pot._finite(-HUGE) is False
    assert pot._finite(5) is True
    assert pot._finite(True) is False


def test_roll_pct_huge_value_is_none():
    assert pot.roll_pct(HUGE, (80, 99)) is None


def test_roll_pct_huge_range_is_none():
    assert pot.roll_pct(90, (80, HUGE)) is None
    assert pot.roll_pct(90, (-HUGE, 99)) is None


def _item(text):
    return item_mod.parse(text, names={})


def test_item_potential_huge_ranged_roll_is_none():
    big = str(HUGE)
    text = ("Item Class: Rings\nRarity: Rare\nDoom Loop\nIron Ring\n--------\n"
            "Item Level: 80\n--------\n"
            "+" + big + "(80-" + big + ") to maximum Life\n")
    assert pot.item_potential(_item(text)) is None


def test_item_potential_huge_unranged_value_skipped():
    mods = [SimpleNamespace(text="+" + str(HUGE) + " to maximum Life",
                            values=(HUGE,), ranges=()),
            SimpleNamespace(text="+90 to maximum Life", values=(90,),
                            ranges=((80, 99),))]
    out = pot.item_potential(SimpleNamespace(mods=mods))
    assert out is not None
    assert out["score"] == out["mods"][0]["weight"] * 90


def test_item_potential_only_huge_is_none():
    mods = [SimpleNamespace(text="+" + str(HUGE) + "(80-99) to maximum Life",
                            values=(HUGE,), ranges=((80, 99),))]
    assert pot.item_potential(SimpleNamespace(mods=mods)) is None
