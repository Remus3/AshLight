"""Calc breakdown words (TC-CALC-WHY, decision 0104 item 5).

The body of the shared item info popover when the player clicks the DPS or
EHP figure on the Build card: a title, Path of Building's own breakdown
lines in three groups (base, increased and reduced, more and less) and one
note for every state that has no lines. The lines themselves are PoB's
(theorycraft/calcwire.why_reply); this module only names the groups and the
part of the calc each line belongs to. Templates:
docs/design/copy/calcwhy.md, edited in both places together;
tests/test_tc_calc_why.py pins every sentence exactly. Pure functions and
constants; stdlib only.
"""

TITLES = {"dps": "Damage per second (DPS)", "ehp": "Effective health (EHP)"}
GROUP_TITLES = (("base", "Base"), ("increased", "Increased and reduced"),
                ("more", "More and less"))

# the PoB breakdown entries (calcwire.WHY_PARTS_BY_STAT) in plain words
PART_WORDS = {
    "TotalDPS": "Total DPS", "AverageDamage": "Average damage",
    "AverageHit": "Average hit", "Speed": "Attack or cast speed",
    "Accuracy": "Accuracy", "CritChance": "Critical hit chance",
    "CritMultiplier": "Critical damage bonus", "Physical": "Physical damage",
    "Lightning": "Lightning damage", "Cold": "Cold damage", "Fire": "Fire damage",
    "Chaos": "Chaos damage", "TotalDot": "Damage over time",
    "TotalEHP": "Effective health", "Life": "Life", "EnergyShield": "Energy shield",
    "Ward": "Ward", "Armour": "Armour", "Evasion": "Evasion",
    "FireResist": "Fire resistance", "ColdResist": "Cold resistance",
    "LightningResist": "Lightning resistance", "ChaosResist": "Chaos resistance",
}
HAND_WORDS = {"MainHand": "main hand", "OffHand": "off hand"}

CREDIT = "Path of Building's own numbers for your build."
OFF = "Turn on the Path of Building calc in Settings, Checks to see this breakdown."
NO_BUILD = "Paste a build first to see this breakdown."
PENDING = "Path of Building is still working. Click the figure again in a moment."
NONE = ("Path of Building gives no Base, Increased and reduced, or More and less "
        "lines for this figure.")
FAILED = "Path of Building can't answer right now. Try again in a moment."
PARTIAL = "Only part of the breakdown fits here."
BAD_STAT = "Ask for stat=dps or stat=ehp."


def part_label(row):
    """The row's label: the part's words, plus the hand for an attack pass."""
    words = PART_WORDS.get(row.get("part"), "")
    hand = HAND_WORDS.get(row.get("hand"))
    return f"{words}, {hand}" if words and hand else words


def groups(reply):
    """[{"title", "rows": [{"label", "value"}]}] of a calcwire.why_reply
    document; a group with no rows is left out, a row with an unknown part
    too. The value is PoB's own line as written."""
    out = []
    got = reply.get("groups") if isinstance(reply, dict) else None
    got = got if isinstance(got, dict) else {}
    for key, title in GROUP_TITLES:
        rows = []
        for row in got.get(key) or ():
            label = part_label(row) if isinstance(row, dict) else ""
            if label and isinstance(row.get("text"), str):
                rows.append({"label": label, "value": row["text"]})
        if rows:
            out.append({"title": title, "rows": rows})
    return out
