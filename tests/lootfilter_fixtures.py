"""Shared loot filter test build (UTIL-FILTER, decision 0031), used by
tests/test_lootfilter.py and tests/test_lootfilter_tiers.py
(TEST-IMPORT-ALLOW-2: no test module imports another)."""

from server.al.theorycraft.model import Build, Item

BUILD = Build(raw_xml="", class_name="Ranger", ascendancy="Deadeye", gear={
    "Weapon 1": Item(1, "", "RARE", "Grim Bite", "Expert Hunting Bow"),
    "Helmet": Item(2, "", "UNIQUE", "Example Hood", 'Odd "Hood"|x'),
    "Belt": Item(3, "", "MAGIC", None, "Stout Belt of the Bear"),
    "Flask 1": Item(4, "", "NORMAL", None, "Ultimate Life Flask"),
    "Gloves": Item(5, "", "RARE", "Again", "Expert Hunting Bow")})
