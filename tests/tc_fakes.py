"""Shared TC-DELTA test fakes (decision 0024): the deterministic fake PoB
calc, the LastEval state / build / weights stand-ins, and the dual-wield
weapon fixtures of MATH-COMPARE (decision 0032). A non-test helper module,
so test files import it instead of each other (tests/test_test_layout.py
rule 2)."""

from server.al.theorycraft import evaluate as tc_evaluate
from server.al.theorycraft import item as item_parser

# fake PoB: per-point effect of a stat on the two outputs
DPS_PER = {"adds # to # lightning damage to attacks": 2.0, "#% increased attack speed": 3.0}
EHP_PER = {"+# to maximum life": 10.0, "+#% to cold resistance": 20.0,
           "+#% to lightning resistance": 20.0, "+#% to fire resistance": 20.0}
BASE_DPS, BASE_EHP = 100.0, 1000.0


class FakeCalc:
    """dps / ehp as a linear function of the summed stats of the gear after
    the swaps; counts calls."""

    def __init__(self):
        self.calls = []

    def __call__(self, build, swaps):
        self.calls.append(dict(swaps))
        gear = {slot: it.text for slot, it in build.gear.items()}
        gear.update(swaps)
        dps, ehp = BASE_DPS, BASE_EHP
        for text in gear.values():
            for key, value in tc_evaluate.stats_of(item_parser.parse(text)).items():
                dps += DPS_PER.get(key.lower(), 0) * value
                ehp += EHP_PER.get(key.lower(), 0) * value
        return {"dps": dps, "ehp": ehp}


class _State:
    def __init__(self):
        self.eval = None

    def set_eval(self, card, keep_time=False, at=None):
        self.eval = card


class _Builds:
    def __init__(self, build):
        self.build = build


class _Weights:
    def get(self):
        return None


ONE_HAND = """Item Class: Wands
Rarity: Rare
Spark Twig
Example Wand
--------
Item Level: 70
--------
Adds 1 to 30 Lightning Damage to Attacks
10% increased Attack Speed
"""


def _weapons_xml(off_hand_base, off_hand_mod="+10 to maximum Life"):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<PathOfBuilding2>
\t<Build level="80" className="Ranger" ascendClassName="None"/>
\t<Items activeItemSet="1">
\t\t<Item id="1">
Rarity: RARE
Main Twig
Example Wand
Item Level: 70
Implicits: 0
Adds 1 to 10 Lightning Damage to Attacks
</Item>
\t\t<Item id="2">
Rarity: RARE
Off Thing
{off_hand_base}
Item Level: 70
Implicits: 0
{off_hand_mod}
</Item>
\t\t<ItemSet id="1">
\t\t\t<Slot name="Weapon 1" itemId="1"/>
\t\t\t<Slot name="Weapon 2" itemId="2"/>
\t\t</ItemSet>
\t</Items>
</PathOfBuilding2>
"""
