"""CONSTRUCTED item texts and builds for tests/test_item_judge.py (package
JUDGE, wave 83). Invented names and rolls; the line shapes follow research
0003, the mod wordings the audited ones. No real item, nothing fetched.
"""

import dataclasses

from server.al.theorycraft import evaluate as ev
from server.al.theorycraft import model
from server.al.theorycraft import worngear as wg

CHARACTER = "Tester"


def item(cls, base, *sections, rarity="Rare", name="Test Piece"):
    names = "%s\n%s" % (name, base) if rarity in ("Rare", "Unique") else base
    return "\n--------\n".join(("Item Class: %s\nRarity: %s\n%s" % (cls, rarity, names),)
                               + sections) + "\n"


def weapon(cls, base, low, high, aps, *mods, rarity="Rare"):
    return item(cls, base, "Physical Damage: %s-%s\nAttacks per Second: %s" % (low, high, aps),
                "Item Level: 20", *(("\n".join(mods),) if mods else ()), rarity=rarity)


def gloves(life, *mods, printed="Armour: 50", needs="", base="Example Gloves"):
    head = tuple(x for x in (printed, needs) if x)
    return item("Gloves", base, *head, "Item Level: 20",
                "\n".join(("+%d to maximum Life" % life,) + mods))


def ring(life, *mods):
    return item("Rings", "Example Ring", "Item Level: 20",
                "\n".join(("+%d to maximum Life" % life,) + mods))


def wand(*mods):
    return item("Wands", "Volatile Wand", "Item Level: 20", "\n".join(mods))


def build(level=21, **gear):
    """A build of `level`; gear: Slot_Name=item text as a build keeps it."""
    items, slots = "", ""
    for i, (slot, text) in enumerate(gear.items(), 1):
        items += '<Item id="%d">\n%s\n</Item>\n' % (i, text)
        slots += '<Slot name="%s" itemId="%d"/>' % (slot.replace("_", " "), i)
    return model.parse(
        '<PathOfBuilding2><Build level="%d" className="Ranger" ascendClassName="None"/>'
        '<Items activeItemSet="1">%s<ItemSet id="1">%s</ItemSet></Items></PathOfBuilding2>'
        % (level, items, slots))


def planned(base, *lines, req=None, rarity="RARE"):
    """A build's own item text: no class line, no weapon damage."""
    return "\n".join(["Rarity: %s" % rarity, "Plan Piece", base]
                     + (["LevelReq: %d" % req] if req is not None else [])
                     + ["Implicits: 0"] + list(lines))


def worn(tmp_path, the_build=None, complete=True, **gear):
    """A Baseline over a store holding `gear`; `complete`: whether its
    entries kept the granted skill, sockets, flags and unread lines."""
    store = wg.WornGear(tmp_path / wg.FILE_NAME)
    for slot, text in gear.items():
        assert store.wear(CHARACTER, text, slot=slot.replace("_", " "))
    base = wg.Baseline(store, CHARACTER, the_build)
    if not complete:
        base.complete = lambda slot: False
    return base


def as_worn(new, slot, old, the_build=None, **kw):
    """`new` checked against the whole text of `old` worn in `slot`: what a
    store that keeps every fact gives back, whatever this store keeps."""
    held = dataclasses.replace(wg.as_item(wg.entry_of(old)), text=old)
    base = wg.Baseline(None, CHARACTER, the_build)
    base.worn = lambda s: held if s == slot else None
    base.complete = lambda s: s == slot
    return check(new, the_build, base, **kw)


def check(text, the_build=None, base=None, **kw):
    return ev.evaluate(text, the_build, baseline=base, **kw)


class CountingCalc:
    def __init__(self, dps=100.0, unusable=False):
        self.calls, self.dps, self.unusable = 0, dps, unusable

    def __call__(self, the_build, swaps):
        self.calls += 1
        out = {"dps": self.dps if swaps else 100.0, "ehp": 1000.0}
        if self.unusable and any("Checked" in t for t in swaps.values()):
            out["weapon_unusable"] = {"skill": "Example Shot"}
        return out
