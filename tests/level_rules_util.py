"""Shared by tests/test_tc_levelrules.py and tests/test_level_rules_share.py."""

# (family, check): the most every class of the family can roll per band, None
# where the line cannot roll (level_rules_share.caps recomputes it)
CAPS = {
    ("wand", "more_spell"): (23, 31, 36, 41), ("wand", "levels"): (1, 1, 2, 3),
    ("wand", "cast_speed"): (12, 15, 18, 21), ("wand", "extra"): (15, 18, 21, 24),
    ("staff", "more_spell"): (37, 50, 57, 66), ("staff", "levels"): (1, 1, 2, 3),
    ("staff", "cast_speed"): (18, 23, 28, 33), ("staff", "extra"): (30, 36, 42, 48),
    ("focus", "more_spell"): (12, 15, 17, 19), ("focus", "levels"): (None, None, 1, 1),
    ("focus", "cast_speed"): (12, 15, 18, 21),
    ("quiver", "added"): (3.5, 11.5, 14, 16.5), ("quiver", "levels"): (1, 1, 1, 1),
    ("quiver", "attack_speed"): (7, 7, 10, 13),
    ("attack", "added"): (3.5, 16, 27, 31.5), ("attack", "physical"): (49, 84, 109, 134),
    ("attack", "levels"): (None, 1, 1, 2), ("attack", "attack_speed"): (7, 10, 16, 19)}
