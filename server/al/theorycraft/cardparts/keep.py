"""TC-CAMPAIGN-KEEP (decision 0057): the levelling answer of the item check.

A card part (TC-CARD-PARTS). It computes only on an item-check press with
nothing to compare against (ERRORS), for an item class of the levelling
rule table (theorycraft/levelrules.py); a real comparison keeps its card
and this part adds nothing. The answer comes from AshLight's own rules, the
item text and the player level from the opted-in Client.txt tail.

An item the character cannot use yet (its level, an "(unmet)" attribute, the
game's own line) gets no value here: evaluate() words that one itself.

Value: {"status": "keep" | "vendor" | "cant_tell", "level", "need", "of",
"count", "met": [{"label", "min", "have"}], "missed": [the same],
"found": [labels of listed lines], "notable": label or None, "unread":
bool, "dps": the printed weapon DPS or None}, or {"status": "unique" /
"unidentified" / "no_level"}.

The words and tones per status are text/itemcheck.py's LEVEL_STATUS and
LEVEL_NOTES. Heads (at most HEAD_FIT, 26 characters): "Keep - <line>",
"<word> - <k> of <n> met, Lv <lv>" (over 26 the level drops), "Can't tell -
no <label>" for a missed must check, "Can't tell - <line>" for a line the
rule does not judge. It answers (the overlay keeps the item card) unless
the level or the item's mods are missing. Nothing here reads the clipboard
or sends anything anywhere.
"""

import dataclasses

from ...text.itemcheck import LEVEL_NOTES, LEVEL_STATUS
from .. import evaluate, levelrules

NAME = "keep"
ORDER = 20  # after buildload (5): an item part

# the evaluate() errors that mean "nothing to compare against"
ERRORS = ("no build loaded", "plan ahead", "slot unknown")
NO_LEVEL_NOTE = LEVEL_NOTES["no_level"]
UNIDENTIFIED_NOTE = LEVEL_NOTES["unidentified"]
ANSWERS = ("keep", "vendor", "cant_tell", "unique")
FOUND_MAX = 3  # listed lines named in the dashboard note


def _row(r):
    return {"label": r["label"], "min": r["min"], "have": r["have"]}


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
                           unread=any(u["kind"] == "line" for u in parsed.unread))
    if v["status"] == "no_level":
        return {"status": "no_level"}
    return {"status": v["status"], "level": v["level"], "need": v["need"],
            "of": v["of"], "count": v["count"], "met": [_row(r) for r in v["met"]],
            "missed": [_row(r) for r in v["missed_must"]], "found": v["found"],
            "notable": v["notable"], "unread": v["unread"],
            "dps": printed_dps(parsed) if family["id"] == "attack" else None}


def _n(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value)


HEAD_FIT = 26  # CARD-LINE-LIMIT-COPY: the head is worded to fit 26
HEAD_MAX = HEAD_FIT  # design 0001 section 9 rule 6; 26 since CARD-LINE-LIMIT-FLIP
SHORT = {"unique": "unique", "no_level": "level unknown", "unidentified": "identify it"}


def _and(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _why(value):
    """What the head and first note of a levelling answer rest on."""
    if value.get("found"):
        return "found"
    if value["status"] == "cant_tell":
        if value.get("missed"):
            return "missed"
        if value["of"] and not value["count"] and value.get("notable"):
            return "notable"
        if value["of"] and not value["count"] and value.get("unread"):
            return "unread"
    return "count" if value["of"] else "none"


def head(value):
    """The overlay head. A count drops ", Lv <lv>" over HEAD_FIT, so the
    head never clips."""
    word, why = LEVEL_STATUS[value["status"]][0], _why(value)
    if why == "count":
        text = f"{word} - {value['count']} of {value['of']} met"
        full = f"{text}, Lv {value['level']}"
        return full if len(full) <= HEAD_FIT else text
    return f"{word} - " + {
        "found": lambda: value["found"][0],
        "missed": lambda: f"no {value['missed'][0]['label']}",
        "notable": lambda: value["notable"],
        "unread": lambda: "unread line",
        "none": lambda: "no rule fits"}[why]()


def verdict_note(value):
    k, n, lv, why = value["count"], value["of"], value["level"], _why(value)
    word = LEVEL_STATUS[value["status"]][0]
    if why == "found":
        return f"Worth keeping: it has {_and(value['found'][:FOUND_MAX])}."
    if why == "none":
        return LEVEL_NOTES["cant_tell"]
    if why == "notable":
        return f"{word}: it has {value['notable']}, which the levelling rule does not judge."
    if why == "unread":
        return f"{word}: AshLight could not read one of its lines."
    if why == "missed":
        m = value["missed"][0]
        return (f"{word}: it lacks {m['label']} {_n(m['min'])}+, which this levelling "
                f"rule needs at level {lv}.")
    if value["status"] == "keep":
        return f"Worth keeping: it meets {k} of {n} levelling thresholds for level {lv}."
    need = value["need"]
    verb = "is" if need == 1 else "are"
    return (f"{word}: it meets {k} of {n} levelling thresholds for level {lv}, "
            f"and {need} {verb} needed.")


def met_note(value):
    met = value.get("met") or []
    if not met:
        return None
    return "Thresholds met: " + ", ".join(f"{r['label']} {_n(r['min'])}+" for r in met) + "."


def words(value, card, out):
    if not isinstance(value, dict) or value.get("status") not in LEVEL_STATUS:
        return
    status = value["status"]
    out["word"], out["tone"] = LEVEL_STATUS[status]
    out["answers"] = status in ANSWERS
    if status in SHORT:
        out["head"] = f"{out['word']} - {SHORT[status]}"
        out["notes"].append(LEVEL_NOTES[status])
        return
    out["head"] = head(value)
    out["notes"].append(verdict_note(value))
    met = met_note(value)
    if met:
        out["notes"].append(met)
    if status == "vendor":
        out["notes"].append(LEVEL_NOTES["vendor"])
    if value.get("dps") is not None:
        out["notes"].append(f"Printed DPS: {_n(value['dps'])}. The levelling rule does not use it.")
