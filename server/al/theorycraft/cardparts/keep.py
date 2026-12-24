"""TC-CAMPAIGN-KEEP (decision 0057): the levelling answer of the item check.

A card part (TC-CARD-PARTS). It computes only on an item-check press with
nothing to compare against (ERRORS), for an item class of the levelling
rule table (theorycraft/levelrules.py); a real comparison keeps its card
and this part adds nothing. The answer comes from AshLight's own rules, the
item text and the player level from the opted-in Client.txt tail.

An item the character cannot use yet (its level, an "(unmet)" attribute, the
game's own line) gets no value here: evaluate() words that one itself.

Value: levelrules.verdict()'s answer with "missed" for its "missed_must",
the best listed line's text in "best" and "dps", the printed weapon DPS or
None, and "wear", whether to name the "I wear this" button; or {"status": "unique" / "unidentified" / "no_level"} alone.

The words and tones per status are text/itemcheck.py's LEVEL_STATUS; the
head and notes come from text/levelling.py. The part answers (the overlay
keeps the item card) unless the level or the item's mods are missing.
Nothing here reads the clipboard or sends anything anywhere.
"""

import dataclasses

from ...text.itemcheck import LEVEL_NOTES, LEVEL_STATUS
from ...text.levelling import head_and_notes
from .. import evaluate, levelrules, weights

NAME = "keep"
ORDER = 20  # after buildload (5): an item part

# the evaluate() errors that mean "nothing to compare against"
ERRORS = ("no build loaded", "plan ahead", "slot unknown")
NO_LEVEL_NOTE = LEVEL_NOTES["no_level"]
UNIDENTIFIED_NOTE = LEVEL_NOTES["unidentified"]
ANSWERS = ("keep", "vendor", "cant_tell", "unique")


def _worn_on(ctx):
    """The worn_gear switch (decision 0052): off, "I wear this" files nothing."""
    config = ctx.get("config")
    config = config() if callable(config) else None
    return not isinstance(config, dict) or config.get("worn_gear") is not False


def _line_text(mods, key):
    """The item's own line for a stat key of the levelling rule."""
    for mod in mods:
        found, _value = weights.stat_key(mod.text)
        if found and found.lower() == key:
            return mod.text
    return key


def _blocked(parsed, level):
    """The item's own text says the character cannot use it yet."""
    need = parsed.required_level
    return bool(parsed.cannot_use or parsed.unmet
                or (need is not None and isinstance(level, int) and need > level))


def printed_dps(parsed):
    """The printed damage ranges' midpoints times the printed attacks per
    second (wave 83 ruling 3: a fact, no build calculation), or None when
    the text does not print all of it."""
    if parsed.damage_unread or not parsed.damage or not parsed.attacks_per_second:
        return None
    return round(sum((d["min"] + d["max"]) / 2 for d in parsed.damage)
                 * parsed.attacks_per_second, 1)


def compute(ctx):
    if not isinstance(ctx, dict):
        return None
    result, parsed = ctx.get("result"), ctx.get("parsed")
    if not isinstance(result, dict) or result.get("error") not in ERRORS or parsed is None:
        return None
    doc = levelrules.table()
    family = levelrules.family_for(doc, parsed.item_class)
    if family is None:
        return None
    if not parsed.identified:
        return {"status": "unidentified"}
    level = ctx.get("level")
    if _blocked(parsed, level):
        return None
    if parsed.rarity == "UNIQUE":
        return {"status": "unique"}
    stats = evaluate.stats_of(parsed)
    if "Grants Skill" in parsed.properties:
        stats["Grants Skill"] = 1  # the game prints it as a property line
    own = dataclasses.replace(parsed, mods=[m for m in parsed.mods if m.section != "implicit"])
    v = levelrules.verdict(doc, level, parsed.item_class,
                           evaluate.slots_for_class(parsed.item_class), parsed.rarity,
                           stats, evaluate.stats_of(own),
                           unread=any(u["kind"] == "line" for u in parsed.unread),
                           bonus=bool(parsed.base_prefix or (parsed.quality or 0) > 0))
    if v["status"] == "no_level":
        return {"status": "no_level"}
    v["missed"] = v.pop("missed_must")
    if v["best"]:
        v["best"] = {"text": _line_text(own.mods, v["best"]["key"]), "min": v["best"]["min"]}
    v["wear"] = v["status"] == "cant_tell" and _worn_on(ctx)
    v["dps"] = printed_dps(parsed) if family["id"] == "attack" else None
    return v


def words(value, card, out):
    if not isinstance(value, dict) or value.get("status") not in LEVEL_STATUS:
        return
    out["word"], out["tone"] = LEVEL_STATUS[value["status"]]
    out["answers"] = value["status"] in ANSWERS
    out["head"], notes = head_and_notes(value)
    out["notes"].extend(notes)
