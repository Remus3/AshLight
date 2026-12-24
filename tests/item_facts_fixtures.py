"""CONSTRUCTED item texts for tests/test_item_facts.py (package PARSE).

Every text here was written for the tests: invented names and rolls. The
line shapes copy what players' public pastes of PoE2 1.0 item text show
(read 2026-12-23, never stored in this repository). A name ending in
_UNSEEN has no real text behind its shape, only research 0003.
"""

EM = chr(0x2014)  # the game's segment dash


def item(cls, rarity, names, *sections):
    head = "Item Class: %s\nRarity: %s\n%s" % (cls, rarity, "\n".join(names))
    return "\n--------\n".join((head,) + sections) + "\n"


SPEAR = item(
    "Spears", "Rare", ["Test Thorn", "Example Spear"],
    "Quality: +20% (augmented)\nPhysical Damage: 41-76 (augmented)\n"
    "Lightning Damage: 3-190 (lightning)\nCritical Hit Chance: 5.00%\n"
    "Attacks per Second: 1.68 (augmented)",
    "Requires: Level 72, 149 (unmet) Str, 31 (augmented) Dex",
    "Sockets: S S ", "Item Level: 80",
    "{ Prefix Modifier \"Testing\" (Tier: 4) " + EM + " Damage, Physical, Attack }\n"
    "47(45-54)% increased Physical Damage\n+115(98-123) to Accuracy Rating\n"
    "{ Suffix Modifier \"of Trials\" (Tier: 2) " + EM + " Attack, Speed }\n"
    "16(14-16)% increased Attack Speed")

BOW_MULTI = item(
    "Bows", "Rare", ["Test Barrage", "Example Bow"],
    "Physical Damage: 97-1,012 (augmented)\n"
    "Elemental Damage: 66-125 (fire), 4-135 (lightning)\n"
    "Critical Hit Chance: 8.27% (augmented)\nAttacks per Second: 1.20",
    "Requires: Level 77 (unmet), 163 Dex", "Item Level: 80",
    "Adds 66 to 125 Fire Damage\nAdds 4 to 135 Lightning Damage")

ROBE = item(
    "Body Armours", "Rare", ["Test Shelter", "Example Mail"],
    "Armour: 1,647 (augmented)\nEvasion Rating: 583 (augmented)\nEnergy Shield: 85",
    "Requires: Level 75, 62 (augmented) Str, 62 Dex, 40 (unmet) Int", "Item Level: 81",
    "{ Desecrated Prefix Modifier \"Example's\" (Tier: 1) " + EM + " Life, Energy Shield }\n"
    "39(39-42)% increased Energy Shield\n+47(42-49) to maximum Life")

SCEPTRE = item(
    "Sceptres", "Rare", ["Test Song", "Example Sceptre"], "Spirit: 152 (augmented)",
    "Requires: Level 72, 39 Str, 98 Int", "Item Level: 79",
    "Grants Skill: Level 17 Example Aura", "52% increased Spirit")

IMPLICIT_PAIR = item(
    "Rings", "Rare", ["Test Band", "Example Ring"], "Requires: Level 40", "Item Level: 70",
    "{ Implicit Modifier }\n-1 Prefix Modifier allowed\n-1 Suffix Modifier allowed",
    "{ Prefix Modifier \"Hale\" (Tier: 3) " + EM + " Life }\n+60(50-69) to maximum Life")

UNSCALABLE = item(
    "Amulets", "Unique", ["Test Charm", "Example Amulet"], "Requires: Level 20",
    "Item Level: 70",
    "{ Unique Modifier " + EM + " Attack }\nStrikes deal Splash Damage " + EM
    + " Unscalable Value\n{ Unique Modifier }\nLegacy of Topaz(Amethyst-Topaz) " + EM
    + " Unscalable Value\n{ Unique Modifier }\n200% increased effect of Socketed Runes "
    + EM + " Unscalable Value")

SUPERIOR = item(
    "Body Armours", "Normal", ["Superior Golden Mail"],
    "Quality: +20% (augmented)\nArmour: 534 (augmented)", "Requires: Level 62, 54 (unmet) Str",
    "Item Level: 80")
EXCEPTIONAL = item(
    "Spears", "Normal", ["Exceptional Spiked Spear"],
    "Physical Damage: 41-76\nAttacks per Second: 1.60", "Requires: Level 77", "Sockets: S S ",
    "Item Level: 82", "Grants Skill: Spear Throw")

UNID_BOOTS = item(
    "Boots", "Rare", ["Example Sandals"], "Energy Shield: 58",
    "Requires: 78 (unmet) Intelligence", "Item Level: 68", "Unidentified")

MANA_FLASK = item(
    "Mana Flasks", "Magic", ["Testing Ultimate Mana Flask of Tests"],
    "Recovers 1,155 (augmented) Mana over 3.40 (augmented) Seconds\n"
    "Consumes 10 of 125 (augmented) Charges on use\nCurrently has 0 Charges",
    "Requires: Level 64", "Item Level: 82", "50% reduced Amount Recovered\nInstant Recovery")

# the line stands in the name section, or alone in front of it
CANNOT_USE_UNSEEN = (
    "Item Class: Boots\nRarity: Rare\n"
    "You cannot use this item. Its stats will be ignored\nTest Track\nExample Shoes\n--------\n"
    "Requires: Level 60\n--------\nItem Level: 68\n--------\n+30 to maximum Life\n")
CANNOT_USE_SPLIT_UNSEEN = CANNOT_USE_UNSEEN.replace(
    "ignored\n", "ignored\n--------\n")
