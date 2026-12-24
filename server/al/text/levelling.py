"""Levelling answer text (decision 0057): the head and notes of the item
check with nothing to compare against, from a levelrules.verdict() answer.
The words, tones and fixed notes per status are text/itemcheck.py's
LEVEL_STATUS and LEVEL_NOTES; the rule is theorycraft/levelrules.py and the
part that shows it theorycraft/cardparts/keep.py. The first note is also the
Play sentence, so it is worded to fit 2 rows of 36."""

from .itemcheck import LEVEL_NOTES, LEVEL_STATUS, WEAR_TEXT


def _n(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value)


HEAD_FIT = 26  # CARD-LINE-LIMIT-COPY: the head is worded to fit 26
HEAD_MAX = HEAD_FIT  # design 0001 section 9 rule 6; 26 since CARD-LINE-LIMIT-FLIP
SHORT = {"unique": "unique", "no_level": "level unknown", "unidentified": "identify it"}
# the head after "<word> - " per verdict "why"; "count" has its own form
HEADS = {"one": "1 good line", "low": "low rolls", "unread": "unread line",
         "bonus": "base bonus", "none": "no mod counts"}
EMPTY_SLOT = "If that slot is empty, wear it."
WEAR = WEAR_TEXT
NOTES_MAX = 4
PLAIN_VENDOR = "Base defence is not checked."
FOUND_MAX = 2  # lines named in the note: Play shows 2 rows of 36


def _and(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def head(value):
    """The overlay head. A count drops ", Lv <lv>" over HEAD_FIT, so the
    head never clips."""
    word, why = LEVEL_STATUS[value["status"]][0], value["why"]
    if why == "count":
        text = f"{word} - {value['count']} of {value['of']} met"
        full = f"{text}, Lv {value['level']}"
        return full if len(full) <= HEAD_FIT else text
    if why == "found":
        return f"{word} - {value['found'][0]}"
    if why == "resist":
        return f"{word} - {_n(value['res'])}% resistances"
    if why == "missed":
        return f"{word} - no {value['missed'][0]['label']}"
    if why == "notable":
        return f"{word} - {value['notable']}"
    if why == "plain":
        return f"{word} - " + ("no added mods" if value["status"] == "vendor" else "plain base")
    return f"{word} - {HEADS[why]}"


def verdict_note(value):
    k, n, lv, why = value["count"], value["of"], value["level"], value["why"]
    word = LEVEL_STATUS[value["status"]][0]
    if why == "found":
        return f"Worth keeping: it has {_and(value['found'][:FOUND_MAX])}."
    if why == "resist":
        return (f"Its resistances total {_n(value['res'])}%; level {lv} needs "
                f"{_n(value['res_min'])}%.")
    if why == "none":
        return LEVEL_NOTES["cant_tell"]
    if why == "one":
        return f"It has one strong line, {value['found'][0]}; a rare needs 2."
    if why == "low":
        best = value.get("best")
        if best:
            what = " average" if best["text"].lower().startswith("adds ") else ""
            return f"Under {_n(best['min'])}{what} for level {lv}: {best['text']}."
        return f"{word}: no line reaches a levelling threshold for level {lv}."
    if why == "bonus":
        return "Quality or base bonus: the rule does not judge it."
    if why == "plain":
        return f"{word}: a white item has no added mods to judge."
    if why == "notable":
        if value.get("can_vendor") is False:  # a ring, shield, amulet or focus
            return f"{word}: it has {value['notable']}; compare it yourself."
        return f"{word}: it has {value['notable']}, so it may be worth keeping."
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


def band_notes(value):
    """The thresholds met, and while too few are met the nearest line."""
    met, near, notes = value.get("met"), value.get("nearest"), []
    if met:
        notes.append("Thresholds met: "
                     + ", ".join(f"{r['label']} {_n(r['min'])}+" for r in met) + ".")
    if (near and not value.get("best") and value["status"] != "keep"
            and value["why"] != "missed"):
        notes.append(f"{'Next closest' if met else 'Nearest'}: {near['label']} {_n(near['have'])}, under {_n(near['min'])} "
                     f"for level {value['level']}.")
    return notes


def _whole(value):
    """The answer with its reason; one without (an older record) gets it from
    what it holds."""
    why = value.get("why") or ("found" if value.get("found")
                               else "missed" if value.get("missed")
                               else "count" if value.get("of") else "none")
    return dict(value, why=why)


def head_and_notes(value):
    """(overlay head, dashboard notes) of one answer."""
    status = value["status"]
    if status in SHORT:
        return f"{LEVEL_STATUS[status][0]} - {SHORT[status]}", [LEVEL_NOTES[status]]
    value = _whole(value)
    plain = value["why"] == "plain"
    notes = [verdict_note(value), *band_notes(value)]
    if plain:
        notes.append(EMPTY_SLOT)
    if status == "vendor":
        notes.append(PLAIN_VENDOR if plain else LEVEL_NOTES["vendor"])
    if value.get("dps") is not None:
        notes.append(f"Printed DPS: {_n(value['dps'])}. The levelling rule does not use it.")
    if value.get("wear"):
        notes.append(WEAR)
    return head(value), notes[:NOTES_MAX]
