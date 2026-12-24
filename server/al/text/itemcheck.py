"""Item check text (TC-EVAL-UI, design 0001 section 9; TC-DELTA, decision 0024).

Moved byte for byte out of server/al/state.py (TEST-STATE-TEXT-3):
the verdict words, the error texts, the stat deltas, the calc notices and
eval_card_text. state.py re-exports every name, so state.<name> is the
same object. Pure functions and constants; stdlib only.

The one list of verdict words, codes and tones (wave 83 ruling 10; design
0001 section 9 rule 13): VERDICTS, LEVEL_STATUS, ERROR_WORD, WORD_KIT and
the reason tables below. Every other module imports them. A card carries
{"ok", "verdict", "error", "reason", "reason_data"}, and so does each of
its "comparisons" (verdict, reason, reason_data; "source": "worn" for a
worn item). A code this module does not know reads "Not checked" and
claims no comparison.
"""

import math
import re

from ..theorycraft import cardparts
from .buildlive import (build_alert_text, other_word, printed_line, printed_unit, rolls_line,
                        DEFENCES)
from .common import CARD_LINE, _dict, _dicts, _key, _num_text, _points, _signed, _signed_points, _text
from .price import EMPTY_CLIPBOARD, EMPTY_CLIPBOARD_TEXT, NOT_AN_ITEM_TEXT, no_item
from .waystone import waystone_text


# -- TC-EVAL-UI: item check text (design 0001 section 9). The dashboard and
# the overlay print these; neither builds verdict wording itself.
# verdict code: (word, tone)
VERDICTS = {
    "upgrade": ("Upgrade", "upgrade"),
    "sidegrade": ("Sidegrade", "sidegrade"),
    "downgrade": ("Downgrade", "downgrade"),
    "unsure": ("Can't tell", "note"),
    "later": ("Not yet", "note"),
    "unusable": ("Not for this build", "downgrade"),
}
VERDICT_WORD = {code: word for code, (word, _tone) in VERDICTS.items()}
# the word of an "unsure" that only a granted skill holds back (decision
# 0014, amendment 2026-12-24), by reason_data["numbers"]; the code stays
NUMBERS_WORD = {"better": "Better numbers", "worse": "Worse numbers"}
# the verdicts that report a comparison AshLight trusts
COMPARED = ("upgrade", "sidegrade", "downgrade")
# levelling status code (cardparts/keep.py, decision 0057): (word, tone)
LEVEL_STATUS = {
    "keep": ("Keep", "upgrade"),
    "vendor": ("Vendor", "note"),
    "cant_tell": ("Can't tell", "note"),
    "unique": ("Can't tell", "note"),
    "unidentified": ("Can't tell", "note"),
    "no_level": ("Can't tell", "note"),
}
LEVEL_NOTES = {
    "cant_tell": "None of its mods counts toward the levelling rule for this item.",
    "vendor": "Judged on mods only; base defence is not checked.",
    "unique": "Unique: its effect is not judged.",
    "unidentified": "Keep or vendor needs the item identified first.",
    "no_level": "Keep or vendor needs your character level from Client.txt.",
}
# every mark word: the kit state of its glyph on Play (design 0001
# amendment 2026-12-23); the order is rule 13's
WORD_KIT = {
    "Upgrade": "done", "Sidegrade": "idle", "Downgrade": "idle",
    "Not for this build": "idle", "Not yet": "pending", "Can't tell": "pending",
    "Better numbers": "pending", "Worse numbers": "pending",
    "Keep": "done", "Vendor": "idle", "Not checked": "idle",
    "Risky": "needs-operator", "No risky mods": "done",
}
MARK_WORDS = tuple(WORD_KIT)
# The word for a verdict the card does not name: one of the design 0001
# section 9 rule 13 mark words (TC-VERDICT-FALLBACK-WORD).
VERDICT_FALLBACK = "Not checked"
# CARD-LINE-LIMIT-COPY: overlay lines are worded to fit common.CARD_LINE
# (26 since CARD-LINE-LIMIT-FLIP).
LINE_FIT = CARD_LINE
UNIDENTIFIED_LINE = "Mods hidden: identify it"
EVAL_ERROR_TEXT = {
    # error: (overlay head, overlay line, dashboard sentence)
    EMPTY_CLIPBOARD: EMPTY_CLIPBOARD_TEXT,
    # TC-VERDICT-CAVEAT (F-042): the sentence names the item-key build load
    "no build loaded": ("Can't tell - no build", "No build to compare",
                        "No build loaded yet. Paste a Path of Building code under Build, "
                        "or copy the code in Path of Building and press the item key, "
                        "then check the item again."),
    "not an item": NOT_AN_ITEM_TEXT,
    "no gear slot for this item class": ("Can't compare this", "Only gear is compared",
                                         "Only gear is compared, and this item has no "
                                         "gear slot."),
    # TC-PRESS-BUILD (F-042): the item key held a build, not an item; the
    # card part theorycraft/cardparts/buildload.py adds the class and level
    "build loaded": ("Build loaded", "Item checks use it now",
                     "Item checks now score against the build you copied."),
    "share link not loaded": ("Build not loaded", "See the dashboard",
                              "AshLight did not load a build from the copied share link."),
    "unidentified": ("Can't tell - identify it", UNIDENTIFIED_LINE,
                     "Can't tell: its mods are hidden. Identify the item, then check "
                     "it again."),
    # the next three get their head, line and sentence from the reason
    "not yet": ("Not yet", "You can't use it yet",
                "Not yet: you can't use this item yet."),
    "not judged": ("Not checked", "This kind is not judged",
                   "AshLight does not judge this kind of item."),
    "plan ahead": ("Can't tell - plan ahead", "Plan too high, not used",
                   "Can't tell: your plan is far above your level. Its gear is not "
                   "compared."),
    "slot unknown": ("Can't tell - no item", "Nothing to compare with",
                     "Can't tell: AshLight does not know what you wear there."),
}
# the Play card's 2 rows have no room for the paste sentence above
NO_BUILD_PLAY = "No build loaded yet. Paste a PoB code under Build and items."
# the way out of a gear check with nothing to compare against, said only
# while the "I wear this" button can file the item
WEAR_TEXT = "Check what you wear here, pick I wear this, then check this again."
# error code: the same with its reason, in the 2 rows of the Play card
WEAR_PLAY = {
    "no build loaded": "No build. Check what you wear here, pick I wear this, then recheck.",
    "plan ahead": "Plan too high. Check what you wear here, pick I wear this, recheck.",
    "slot unknown": "Your worn item is unknown. Check it, pick I wear this, then recheck.",
}
# error code: the mark word ("build loaded" and "share link not loaded" get
# theirs from cardparts/buildload.py)
ERROR_WORD = {
    EMPTY_CLIPBOARD: "Not checked",
    "not an item": "Not checked",
    "no gear slot for this item class": "Not checked",
    "not judged": "Not checked",
    "unidentified": "Can't tell",
    "no build loaded": "Can't tell",
    "plan ahead": "Can't tell",
    "slot unknown": "Can't tell",
    "not yet": "Not yet",
}
# errors that rank below "unidentified" (ruling 0.7)
_BELOW_UNIDENTIFIED = ("no build loaded", "plan ahead", "slot unknown", "not judged",
                       "not yet")

# reason code: the overlay line; a reason with numbers fills its own line
# below and falls back to this one
REASON_LINE = {
    "unread_new": "New mod not scored",
    "unread_old": "Old mod not scored",
    "unread_both": "Some mods not scored",
    "unique": "Unique effect not scored",
    "base_missing": "No base numbers",
    "dps_mixed": "DPS does not settle it",
    "defence_conflict": "Base numbers disagree",
    "two_handed": "Off-hand counts too",
    "hands_clash": "Both hands would change",
    "skill": "Granted skill differs",
    "sockets": "Rune sockets differ",
    "charms": "Charm slots differ",
}
REASON_UNKNOWN_LINE = "See the dashboard"
# the first sentence fits the 2 rows of the Play card
REASON_TEXT = {
    "unread_new": "this item has a mod that is not scored. It could change the answer.",
    "unread_old": "your {slot} has a mod that is not scored. It could change the answer.",
    "unread_both": "both items have mods that are not scored. They could change the answer.",
    "unique": "a unique's effect is not scored, so the numbers can't settle it.",
    "base_missing": "one of the items shows no base numbers to compare.",
    "dps_mixed": "the printed DPS does not settle it.",
    "defence_conflict": "the base numbers and the mods point different ways.",
    "two_handed": "only one of the two weapons needs both hands. The off-hand counts too.",
    "hands_clash": "it can't be held with what your other hand holds now.",
    "skill": "the granted skills differ and are not scored.",
    "sockets": "the rune sockets differ, and empty ones are not scored.",
    "charms": "the charm slots differ and are not scored.",
}
REASON_UNKNOWN_TEXT = "AshLight can't compare these two items."
SKILL_TEXT = "it grants {new}, {other} {old}."
SKILL_UNSCORED = " Skills are not scored."
SKILL_USED = " Your build uses {names}."
SOCKETS_TEXT = "the rune socket count is {new}, {other} {old}. Empty ones are not scored."
CHARMS_TEXT = "the charm slot count is {new}, {other} {old}. Charm slots are not scored."
DPS_TEXT = "DPS alone does not decide it: {new}, {other} {old}."
TRADE_TEXT = "one defence is higher and another lower.{pair}"
DEFENCE_TEXT = "the mods alone do not decide it.{pair}"
# a comparison Path of Building scored, dashboard only: the bridge raises both
# items to the quality they can still reach
QUALITY_NOTE = "Both items are compared at the quality they can still reach, usually 20%."
QUALITY_TEXT = " Quality differs: {new}%, {other} {old}%."
UNREAD_TEXT = " Not scored: {stat}."
COMPARED_TEXT = " Compared with {yours} ({name})."
# defence code: (short for the overlay, name in a sentence)
# attribute reason: (attribute, head, overlay line)
NEED_ATTR = {
    "need_str": ("str", "Not yet - needs more Str", "Strength too low"),
    "need_dex": ("dex", "Not yet - needs more Dex", "Dexterity too low"),
    "need_int": ("int", "Not yet - needs more Int", "Intelligence too low"),
}
ATTRS = {"str": "Strength", "dex": "Dexterity", "int": "Intelligence"}
CANNOT_USE = ("Not yet - can't use it", "The game says so",
              "Not yet: the item text says you can't use it.")
KINDS = {
    # reason of "not judged": (head, overlay line, dashboard sentence)
    "jewel": ("Not checked - jewel", "Jewels are not judged",
              "AshLight does not judge jewels."),
    "flask": ("Not checked - flask", "Flasks are not judged",
              "AshLight does not judge flasks."),
    "charm": ("Not checked - charm", "Charms are not judged",
              "AshLight does not judge charms."),
}
UNKNOWN_VERDICT_TEXT = "Not checked: AshLight has no verdict for this item."

# wave 83 ruling 7: the uncut gem card (its notes: text/gemadvice.py)
GEM_MAKES = "Can make: "
GEM_CHECK = "Check: "
GEM_NO_BUILD_LINE = "No build to match it"
GEM_UNMATCHED_LINE = "Not matched to your build"
GEM_MAKES_TEXT = "Your build plans {gems} this can make."
GEM_CHECK_TEXT = "Your build plans {gems} this might make. Check the cut in game."
# nothing to name, by the answer's "none" word; a value without that word
# (or with one this version does not know) reads as "unsure", never a no
GEM_NONE = {
    "none": ("No plan gem at this level",
             "The gem list finds no {kind} gem of your build that needs this cut."),
    "shown": ("Build already lists it",
              "Your build already lists its {kind} gems at this level."),
    "unsure": ("Check the cut in game",
               "AshLight can't tell if your build needs this cut. Check it in game."),
}
GEM_NO_BUILD_TEXT = "Load a build to see which of its gems this can make."
GEM_UNMATCHED_TEXT = "AshLight has no gem list yet, or your build names no gems."
GEM_ROWS_LABEL = "Gems your build plans"
GEM_ROWS = 5  # playcards.COMPARE_ROWS
GEM_CAN, GEM_ASK = "can make", "check in game"
_UNCUT = re.compile(r"uncut\s+(skill|support|spirit)\s+gems?"
                    r"(?:\s*\(\s*level\s+(\d{1,2})\s*\))?\s*$", re.I)


def _number(value):
    """A finite number >= 0 of a card field, else None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        return value if 0 <= value < 1e12 and math.isfinite(value) else None
    except OverflowError:
        return None


def _level(value):
    n = _number(value)
    return n if isinstance(n, int) and n > 0 else None


def _pair_line(text, new, old, fallback):
    """`text` with both numbers, rounded when that makes it fit LINE_FIT."""
    if new is not None and old is not None:
        for show in (_num_text, lambda n: str(int(n + 0.5))):
            line = text.format(new=show(new), old=show(old))
            if len(line) <= LINE_FIT:
                return line
    return fallback


def _your(comp, slot):
    """The other side by where it comes from (worngear.Baseline.source):
    a planned item is the build's, never one the player has."""
    whose = {"worn": "your worn", "plan": "your build's"}
    return f"{whose.get(_key(comp.get('source')), 'your')} {slot}"


def verdict_word(code, reason=None, data=None):
    """The mark word of a verdict code."""
    code = _key(code)
    if code == "unsure" and _key(reason) == "skill":
        word = NUMBERS_WORD.get(_key(_dict(data).get("numbers")))
        if word:
            return word
    return VERDICT_WORD.get(code, VERDICT_FALLBACK)


def _skill_change(data, source):
    """(overlay line, dashboard words) of a granted skill that alone blocks
    an answer; None when no name was sent."""
    new, old = (_text(data.get(k), "") for k in ("name_new", "name_old"))
    plan = _key(source) == "plan"
    if not new and not old:
        return None
    if new.lower() == old.lower():
        a, b = _level(data.get("level_new")), _level(data.get("level_old"))
        if a is None or b is None or a == b:
            return REASON_LINE["skill"], f"{new}: one level was not read."
        way = "drops" if a < b else "rises"
        line = (f"Plan's skill level is {b}" if plan
                else _fits(f"{new} level {way}", f"Skill level {way}"))
        return line, (f"it grants level {a} {new}, "
                      f"{'the plan has' if plan else 'yours'} level {b}.")
    if plan:
        line = _fits(f"Plan's skill: {old}", "Plan grants another skill") if old \
            else _fits(f"Adds {new}", "Adds a granted skill")
        halves = [f"it grants {new}"] * bool(new) + [f"the planned one grants {old}"] * bool(old)
        return line, ", ".join(halves) + "."
    line = _fits(f"You lose {old}", "You lose its granted skill") if old \
        else _fits(f"Adds {new}", "Adds a granted skill")
    halves = [f"lose {old}"] * bool(old) + [f"get {new}"] * bool(new)
    return line, "you " + " and ".join(halves) + "."


def _fits(line, short):
    return line if len(line) <= LINE_FIT else short


def _unsure_text(reason, data, comp, slot):
    """(overlay line, dashboard sentence) of a "Can't tell" comparison."""
    reason = _key(reason)
    line = REASON_LINE.get(reason, REASON_UNKNOWN_LINE)
    text = REASON_TEXT.get(reason, REASON_UNKNOWN_TEXT)
    other = other_word(comp.get("source"))
    if reason == "unread_old":
        text = text.replace("your {slot}", _your(comp, slot))
    if reason in ("unread_new", "unread_old") and isinstance(data.get("stat"), str) \
            and data["stat"].strip():
        text += UNREAD_TEXT.format(stat=data["stat"].strip().replace("#", "N"))
    if reason == "dps_mixed":
        new, old = _number(data.get("dps_new")), _number(data.get("dps_old"))
        line = _pair_line("DPS {new}, %s {old}" % other, new, old, line)
        if new is not None and old is not None:
            text = DPS_TEXT.format(new=_num_text(new), old=_num_text(old), other=other)
    if reason == "skill" and (data.get("skill_new") or data.get("skill_old")):
        text = _skills_text(data, other)
        change = _skill_change(data, comp.get("source"))
        if change and _key(data.get("numbers")) in NUMBERS_WORD:
            line, text = change
            text += SKILL_UNSCORED
            uses = data.get("uses")
            names = [n for n in uses if isinstance(n, str) and n.strip()] \
                if isinstance(uses, (list, tuple)) else []
            if names:
                text += SKILL_USED.format(names=_and(names))
    if reason in ("sockets", "charms"):
        label, count = (("Sockets", SOCKETS_TEXT) if reason == "sockets"
                        else ("Charm slots", CHARMS_TEXT))
        new, old = _number(data.get(reason + "_new")), _number(data.get(reason + "_old"))
        line = _pair_line("%s {new}, %s {old}" % (label, other), new, old, line)
        if new is not None and old is not None:
            text = count.format(new=_num_text(new), old=_num_text(old), other=other)
    if reason == "defence_conflict" and _key(data.get("defence")) in DEFENCES:
        short, name = DEFENCES[data["defence"]]
        new, old = _number(data.get("def_new")), _number(data.get("def_old"))
        unit = printed_unit(short)
        line = _pair_line(f"{short} {{new}}{unit}, {other} {{old}}{unit}", new, old, line)
        if new is not None and old is not None:
            pair = _defence_pair(name, new, old, other)
            text = DEFENCE_TEXT.format(pair=pair)
            line, more = _trade_text(_dict(data.get("trade")), short, new < old, line, other)
            if more:
                text = TRADE_TEXT.format(pair=pair) + more
    if reason in ("dps_mixed", "defence_conflict"):
        text += _quality_text(data, other)
    if reason != "unread_old" and _dict(comp.get("equipped")):
        text += COMPARED_TEXT.format(yours=_your(comp, slot), name=_equipped_name(comp))
    return line, f"{verdict_word('unsure', reason, data)}: {text}"


def _defence_pair(name, new, old, other):
    """" Armour: 85, yours 40." of a printed defence, with a leading space."""
    unit = printed_unit(name)
    return f" {name}: {_num_text(new)}{unit}, {other} {_num_text(old)}{unit}."


def _trade_text(trade, short, fell, line, other):
    """(overlay line, more dashboard words) when one defence rose and
    another fell: both are named."""
    new, old = _number(trade.get("def_new")), _number(trade.get("def_old"))
    if _key(trade.get("defence")) not in DEFENCES or new is None or old is None:
        return line, ""
    short2, name2 = DEFENCES[trade["defence"]]
    up, down = (short2, short) if fell else (short, short2)
    both = f"{up} up, {down} down"
    return (both if len(both) <= LINE_FIT else line,
            _defence_pair(name2, new, old, other))


def _quality_text(data, other):
    new, old = _number(data.get("quality_new")), _number(data.get("quality_old"))
    if new is None or old is None or new == old:
        return ""
    return QUALITY_TEXT.format(new=_num_text(new), old=_num_text(old), other=other)


def _later_text(reason, data):
    """(head, overlay line, dashboard sentence) of a "Not yet" card."""
    reason = _key(reason)
    if reason == "need_level":
        need, level = _level(data.get("need")), _level(data.get("level"))
        head = f"Not yet - needs level {need}"
        if need is None or level is None or len(head) > LINE_FIT:
            return ("Not yet - level too low", "It needs a higher level",
                    "Not yet: it needs a higher level.")
        text = f"Not yet: needs level {need}, you are level {level}."
        if data.get("would") == "upgrade":
            text += f" At level {need} it would be an upgrade."
        return head, f"You are level {level}", text
    if reason in NEED_ATTR:
        attr, head, line = NEED_ATTR[reason]
        listed = data.get("attrs") if isinstance(data.get("attrs"), (list, tuple)) else ()
        names = [ATTRS[a] for a in ATTRS if a == attr or a in listed]
        verb = "is" if len(names) == 1 else "are"
        return head, line, f"Not yet: the item says your {_and(names)} {verb} too low."
    if reason == "cannot_use":
        return CANNOT_USE
    return EVAL_ERROR_TEXT["not yet"]


def _and(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _error_text(card):
    """(head, overlay line, dashboard sentence) of a card with no verdict."""
    code, reason = _key(card.get("error")), _key(card.get("reason"))
    data = _dict(card.get("reason_data"))
    if code == "not yet":
        return _later_text(reason, data)
    if code == "not judged" and reason in KINDS:
        head, line, text = KINDS[reason]
        new, old = _number(data.get("recovers_new")), _number(data.get("recovers_old"))
        if reason == "flask" and new is not None and old is not None:
            line = _pair_line("Recovers {new}, yours {old}", new, old, line)
            text += f" This one recovers {_num_text(new)}, yours {_num_text(old)}."
        return head, line, text
    got = EVAL_ERROR_TEXT.get(code, ("Can't check this item", "See the dashboard",
                                     "AshLight could not check this item."))
    if code == "plan ahead":
        plan, level = _level(data.get("plan_level")), _level(data.get("level"))
        line = f"Plan is level {plan}, not used"
        if plan is not None and level is not None:
            got = (got[0], line if len(line) <= LINE_FIT else got[1],
                   f"Can't tell: your plan is level {plan} and you are level {level}. "
                   "Its gear is not compared.")
    if code in WEAR_PLAY and card.get("can_file") is True:
        got = got[:2] + (got[2] + " " + WEAR_TEXT,)
    return got


def normal(card):
    """The card with ruling 0.7's first step and the "unusable" verdict
    applied, so a check made before the core sent these codes reads the
    same: an unidentified item has no comparison, and a downgrade Path of
    Building gives because the main skill can't use the weapon is
    "unusable". Idempotent."""
    card = _dict(card)
    if _dict(card.get("waystone")):
        return card
    if card.get("unidentified") and (card.get("ok")
                                     or _key(card.get("error")) in _BELOW_UNIDENTIFIED):
        return dict(card, ok=False, error="unidentified", verdict=None, reason=None,
                    reason_data={}, comparisons=[])
    if card.get("ok") and card.get("verdict") == "downgrade" \
            and _weapon_skill(_headline(card))[0]:
        return dict(card, verdict="unusable", reason="weapon_type")
    return card


def _headline(card):
    comps = _dicts(card.get("comparisons"))
    return next((c for c in comps if c.get("slot") == card.get("slot")),
                comps[0] if comps else {})


def _uncut(card):
    """(kind, level or None, the card part's answer or None) of an uncut
    gem's card, else None. The answer is cardparts/uncut.py's value."""
    if card.get("ok") or _dict(card.get("waystone")):
        return None
    value = _dict(_dict(card.get("parts")).get("uncut"))
    kind, level = _key(value.get("kind")), _level(value.get("level"))
    if kind in ("skill", "support", "spirit") and level is not None and level < 100:
        return kind, level, value
    item = _dict(card.get("item"))
    for field in ("name", "base", "item_class"):
        m = _UNCUT.match(" ".join(_text(item.get(field), "").split()))
        if m:
            return m.group(1).lower(), int(m.group(2)) if m.group(2) else None, None
    return None


def _gem_names(value, field):
    """(names, how many more) of one list of the uncut gem answer."""
    rows = value.get(field)
    names = []
    for r in rows if isinstance(rows, list) else ():
        name = r.get("name") if isinstance(r, dict) else r
        if isinstance(name, str):
            name = " ".join("".join(c for c in name if 32 <= ord(c) < 127).split())
            if name:
                names.append(name)
    more = _level(value.get("more" if field == "gems" else "unchecked_more"))
    return names, more or 0


def _gem_line(lead, names, more):
    """"Can make: Arc +2" within LINE_FIT. A first name too long for the
    count keeps the name whole and drops the count (the dashboard has it);
    only a name takes the "..."."""
    for k in range(len(names), 0, -1):
        rest = len(names) - k + more
        line = lead + ", ".join(names[:k]) + (f" +{rest}" if rest else "")
        if len(line) <= LINE_FIT:
            return line
    line = lead + names[0]
    return line if len(line) <= LINE_FIT else line[:LINE_FIT - 3].rstrip() + "..."


def gem_rows(card):
    """[(gem name, "can make" | "check in game")] of an uncut gem's card,
    or None for any other card (the Play card's rows)."""
    uncut = _uncut(_dict(card))
    if uncut is None:
        return None
    value = uncut[2] or {}
    sure, more = _gem_names(value, "gems")
    ask, ask_more = _gem_names(value, "unchecked")
    rows = [(n, GEM_CAN) for n in sure] + [(n, GEM_ASK) for n in ask]
    left = len(rows) + more + ask_more
    if left > GEM_ROWS:
        rows = rows[:GEM_ROWS - 1]
        rows.append((f"+{left - len(rows)} more", ""))
    return rows


def _uncut_text(card, uncut):
    """(head, overlay line, dashboard sentence) of an uncut gem. Nothing
    here says the player owns a gem: the names are the build's plan."""
    kind, level, value = uncut
    head = f"Level {level} {kind} gem" if level else f"Uncut {kind} gem"
    if value is None:
        if card.get("build_loaded"):
            return head, GEM_UNMATCHED_LINE, GEM_UNMATCHED_TEXT
        return head, GEM_NO_BUILD_LINE, GEM_NO_BUILD_TEXT
    for field, lead, text in (("gems", GEM_MAKES, GEM_MAKES_TEXT),
                              ("unchecked", GEM_CHECK, GEM_CHECK_TEXT)):
        names, more = _gem_names(value, field)
        if names:
            n = len(names) + more
            return head, _gem_line(lead, names, more), text.format(
                gems="a gem" if n == 1 else f"{n} gems")
    line, text = GEM_NONE.get(_key(value.get("none")), GEM_NONE["unsure"])
    return head, line, text.format(kind=kind)


def stat_delta_text(key, delta):
    """One stat change in the item's own words: "+30 to maximum Life",
    "-10% to Lightning Resistance", "+12% increased Attack Speed". A flag
    mod (no number) reads "Gains: <mod>" / "Loses: <mod>"."""
    key = _text(key, "an unknown stat")
    try:
        d = float(delta or 0)
    except (TypeError, ValueError, OverflowError):
        d = 0.0
    if "#" not in key:
        return ("Gains: " if d >= 0 else "Loses: ") + key
    if key.startswith("Adds # to # "):
        return f"{_signed(d)} average {key[len('Adds # to # '):]}"
    if key.startswith("+#"):
        return _signed(d) + key[2:].replace("#", _num_text(abs(d)))
    return ("-" if d < 0 else "+") + key.replace("#", _num_text(abs(d)), 1)


def _equipped_name(comp):
    eq = _dict(comp.get("equipped"))
    return _text(eq.get("name") or eq.get("base"), "an unnamed item")


# MATH-WEAPON-TYPE (decision 0032 amendment): Path of Building says the
# build's main skill cannot use the checked weapon type in that slot
# (CARD-LINE-LIMIT-COPY2: both fit LINE_FIT)
WEAPON_TYPE_HEAD = VERDICT_WORD["unusable"]
WEAPON_TYPE_LINE = "Main skill can't use it"


def _weapon_skill(comp):
    """(unusable?, PoB's main skill name or None) for one compared slot."""
    w = comp.get("weapon_unusable")
    if not isinstance(w, dict):
        return False, None
    return True, _text(w.get("skill"), "") or None


def _weapon_type_calc(best):
    skill = _weapon_skill(best)[1] or "that skill"
    slot = _text(best.get("slot"), "that slot")
    return ("Your main skill can't use this weapon type, so this item is not for "
            f"this build. Path of Building counts no damage from {skill} with it "
            f"in {slot}.")


ROLLS_TEXT = {"better": "no number or mod on it is worse, and some are better.",
              "worse": "no number or mod on it is better, and some are worse."}


def _compare_sentence(comp):
    code = _key(comp.get("verdict"))
    verdict = VERDICT_WORD.get(code, VERDICT_FALLBACK)
    slot = _text(comp.get("slot"), "that slot")
    if _weapon_skill(comp)[0] and code != "later":
        where = slot if comp.get("empty") else f"{slot} ({_equipped_name(comp)})"
        return f"{WEAPON_TYPE_HEAD}: your main skill can't use this weapon type in {where}."
    data = _dict(comp.get("reason_data"))
    if code == "unsure":
        return _unsure_text(comp.get("reason"), data, comp, slot)[1]
    if code == "later":
        return _later_text(comp.get("reason"), data)[2]
    if code == "unusable":
        return f"{verdict}: your main skill can't use this item."
    if code not in COMPARED:
        return UNKNOWN_VERDICT_TEXT
    delta = comp.get("score_delta") or 0
    if comp.get("empty"):
        return f"{verdict}: your build has nothing in {slot} ({_signed_points(delta)})."
    name, yours = _equipped_name(comp), _your(comp, slot)
    fact = printed_line(data, comp.get("source"))
    if fact:
        return (f"{verdict}: printed {fact}. Its other mods do not change that."
                + _quality_text(data, other_word(comp.get("source")))
                + _swap_text(data, other_word(comp.get("source")))
                + COMPARED_TEXT.format(yours=yours, name=name))
    if rolls_line(data):
        return (f"{verdict}: {ROLLS_TEXT[data['every']]}"
                + _quality_text(data, other_word(comp.get("source")))
                + _swap_text(data, other_word(comp.get("source")))
                + COMPARED_TEXT.format(yours=yours, name=name))
    quality = (_quality_text(data, other_word(comp.get("source")))
               + _swap_text(data, other_word(comp.get("source"))))
    if comp.get("verdict") == "upgrade":
        return f"{verdict}: {_points(delta)} more than {yours} ({name}).{quality}"
    if comp.get("verdict") == "downgrade":
        return f"{verdict}: {_points(delta)} less than {yours} ({name}).{quality}"
    return f"{verdict}: about the same as {yours} ({name}), {_signed_points(delta)}.{quality}"


IDLE_ROW_TEXT = "not counted for your skills"  # no gem of the build can use it


def _skills_text(data, other):
    """What the two items grant, as a sentence with a small first letter."""
    return SKILL_TEXT.format(
        new=_text(data.get("skill_new"), "no skill"), old=_text(data.get("skill_old"), "none"),
        other="the planned one grants" if other == "plan" else other)


def _swap_text(data, other):
    """The sentence of a verdict that a swap of granted skills did not
    stop: the build does not use the one at stake."""
    if not all(data.get(k) for k in ("skill_new", "skill_old", "skill_unused")):
        return ""
    text = _skills_text(data, other)
    return f" {text[0].upper()}{text[1:]} Your build does not use {data['skill_unused']}."


def _stat_rows(comp):
    rows = []
    for s in _dicts(comp.get("stats")):
        rows.append({"text": stat_delta_text(s.get("key"), s.get("delta")),
                     "points": _signed_points(s.get("score_delta"))
                     if s.get("weighted") else IDLE_ROW_TEXT if s.get("idle")
                     else "not counted"})
    return rows


CALC_NOTICE_TEXT = {
    # TC-DELTA (decision 0024): why the card shows stat-weight points, not
    # Path of Building DPS / EHP. RUN-NO-DEAD-ENDS (research 0042 R4): the
    # words name the Checks row's button (diag.CALC_BUTTON), never a file
    "off": ("Scored with your stat weights. To see DPS and EHP, press \"Set up "
            "the calc\" under Settings, Checks in the AshLight window."),
    "plan_ahead": ("Scored with your stat weights. DPS and EHP are not shown because "
                   "your build is planned for a much higher level."),
    "stage_later": ("Scored with your stat weights. DPS and EHP show once you are "
                    "within 5 levels of this stage's end."),
    "failed": ("Scored with your stat weights. DPS and EHP are not shown because "
               "Path of Building could not be reached. Try the check again."),
    # MATH-DPS-SANITY (decision 0032): PoB answered numbers that make no
    # sense (negative, NaN, an attack build at 0 DPS after the swap)
    "implausible": ("Scored with your stat weights. DPS and EHP are not shown because "
                    "Path of Building's numbers for this item don't add up. Try the "
                    "check again."),
}


# MATH-WEIGHTS: the calc is off or failed, but Path of Building measured
# stat weights for this same build earlier, so those scored the item
CALC_CACHED_TEXT = {
    "off": ("Scored with the stat weights Path of Building measured for this "
            "build earlier. To see DPS and EHP, press \"Set up the calc\" under "
            "Settings, Checks in the AshLight window."),
    "failed": ("Scored with the stat weights Path of Building measured for this "
               "build earlier. DPS and EHP are not shown because Path of Building "
               "could not be reached. Try the check again."),
    "implausible": ("Scored with the stat weights Path of Building measured for this "
                    "build earlier. DPS and EHP are not shown because its numbers for "
                    "this item don't add up. Try the check again."),
}


def _pct_text(change):
    p = _dict(change).get("pct")
    return "unknown" if p is None else _signed(p) + "%"


def _has_pob(comp):
    return isinstance(comp.get("dps"), dict) and isinstance(comp.get("ehp"), dict)


def _swap_where(best, n_slots):
    """MATH-COMPARE (decision 0032): where the swap goes and what it
    replaces, e.g. "this item in Gloves replaces Old Grip"."""
    slot = _text(best.get("slot"), "")
    if best.get("empty"):
        where = (f"this item goes in the empty {slot} slot" if slot
                 else "this item goes in the empty slot")
    else:
        where = f"this item in {slot or 'that slot'} replaces {_equipped_name(best)}"
    if n_slots > 1:
        where += f" (the better of the {n_slots} slots it fits)"
    return where


def _comp_calc(comp, pob):
    """MATH-COMPARE: one compared slot's own PoB line; "" without PoB."""
    if not pob or not _has_pob(comp):
        return ""
    return f"Path of Building: DPS {_pct_text(comp['dps'])}, EHP {_pct_text(comp['ehp'])}."


def _calc_text(card, best, n_slots=1):
    """(dashboard sentence, overlay line or None) for the calc source."""
    calc = _dict(card.get("calc"))
    if calc.get("notice") == "weapon_type" and _weapon_skill(best)[0]:
        return _weapon_type_calc(best), WEAPON_TYPE_LINE
    if calc.get("source") == "pob" and _has_pob(best):
        dps, ehp = best["dps"], best["ehp"]
        line = f"DPS {_pct_text(dps)}, EHP {_pct_text(ehp)}"
        return (f"Path of Building: {_swap_where(best, n_slots)}. "
                f"DPS {_pct_text(dps)} (from {_num_text(dps.get('old'))} "
                f"to {_num_text(dps.get('new'))}). EHP {_pct_text(ehp)} (from "
                f"{_num_text(ehp.get('old'))} to {_num_text(ehp.get('new'))}). {QUALITY_NOTE}", line)
    if calc.get("source") == "pob_cached":
        return CALC_CACHED_TEXT.get(_key(calc.get("notice")), CALC_CACHED_TEXT["off"]), None
    return _weighted_for(card) + CALC_NOTICE_TEXT.get(_key(calc.get("notice")), ""), None


def _weighted_for(card):
    """"Weighted for Spark (spell). ": what the default weights were fitted
    to (theorycraft/profile.py); "" when they were not."""
    basis = _dict(card.get("weighted_for"))
    skill = _text(basis.get("skill"), "")
    if _key(basis.get("basis")) not in ("spell", "attack") or not skill or not skill.isascii():
        return ""
    return f"Weighted for {skill} ({basis['basis']}). "


def eval_card_text(card, alert=None):
    """The words for one item check (TC-EVAL-UI): `head`, `item` and `line`
    for the 3-line overlay card, `sentence` for the dashboard, and per
    compared slot a sentence and its stat rows. Missing values read
    honestly; every template has an exact-output test
    (tests/test_eval_text.py).
    TC-CARD-PARTS: `word` is the word that pairs the verdict mark (one of
    MARK_WORDS, or a status word a part gives), `tone` the
    mark's tone (the overlay card's verdict), `notes` the card parts'
    extra lines (at most 4) and `answers` True when a part answers without
    a build; the parts in theorycraft/cardparts add their words last.
    TC-VERDICT-CAVEAT (F-043): `alert` is the snapshot's build alert (a
    buildlive.alert() finding, or None). While one is set, a compared
    item's `line` (overlay line 3) is the alert's short head, so the
    caveat travels with the verdict, and its sentence is the first note
    on the dashboard. A card whose line is its reason (any word but
    Upgrade, Sidegrade, Downgrade) keeps that line and takes the note;
    error and waystone cards are left as they are (their lines already
    name what is missing, or do not compare gear)."""
    card = normal(card)
    out = _eval_lines(card)
    ws = _dict(card.get("waystone"))
    risky = bool(ws and _dicts(ws.get("risky")) and not ws.get("unidentified"))
    if risky:
        # UX-OVERLAY-WAYSTONE: a risky waystone takes the warn edge, as its
        # dashboard pill does (never alone: the head says "Risky")
        tone = "risky"
    else:
        tone = (VERDICTS.get(_key(card.get("verdict")), ("", "note"))[1] if card.get("ok")
                else "note")
    if ws:
        word = ("Not checked" if ws.get("unidentified")
                else "Risky" if risky else "No risky mods")
    elif not card.get("ok"):
        word = ERROR_WORD.get(_key(card.get("error")), VERDICT_FALLBACK)
    else:
        word = verdict_word(card.get("verdict"), card.get("reason"), card.get("reason_data"))
    out.update(notes=[], word=word, tone=tone, answers=False)
    cardparts.words(card, out)
    out["notes"] = [n for n in out["notes"] if n not in out["sentence"]]  # said once
    caveat = build_alert_text(alert) if card.get("ok") and not ws else None
    if caveat:
        if card.get("verdict") in COMPARED:
            out["line"] = caveat["short"]
        out["notes"] = [caveat["text"]] + out["notes"][:cardparts.NOTES_MAX - 1]
    return out


def dashboard_card_text(card, alert=None):
    """eval_card_text for the snapshot: the dashboard shows no head, so an
    uncut gem's item name stays (the overlay and Play leave it out)."""
    out = eval_card_text(card, alert)
    if _uncut(normal(card)):
        item = _dict(card.get("item"))
        out["item"] = _text(item.get("name") or item.get("base"), "Uncut gem")
    return out


def _whole(score):
    """The score delta rounded half away from zero to a whole signed number,
    or None when that says nothing new (under 1, or already whole)."""
    try:
        n = float(score or 0)
    except (TypeError, ValueError, OverflowError):
        return None
    if not 1 <= abs(n) < 1e15 or n == int(n):  # also drops nan and inf
        return None
    return _signed(int(abs(n) + 0.5) * (1 if n > 0 else -1))


def _delta_head(verdict, score, slot, empty):
    """The compared item's head: "<Verdict> <delta> vs <slot>" (empty slot:
    "<Verdict> <delta> - <slot> empty"). CL-2: over LINE_FIT the verdict
    word and the slot name stay and the number gives way: it rounds to a
    whole one, then leaves the head ("<Verdict> vs <slot>", "<Verdict>:
    <slot> empty") for the dashboard sentence; only a slot that cannot fit
    beside the verdict drops ("<Verdict> <delta> - slot empty", "<Verdict>:
    slot empty", then "<Verdict> <delta>")."""
    delta = _signed(score or 0)
    deltas = [delta] + [d for d in (_whole(score),) if d]
    if empty:
        heads = [f"{verdict} {d} - {slot} empty" for d in deltas]
        heads += [f"{verdict}: {slot} empty", f"{verdict} {delta} - slot empty",
                  f"{verdict}: slot empty"]
    else:
        heads = [f"{verdict} {d} vs {slot}" for d in deltas] + [f"{verdict} vs {slot}"]
    return next((h for h in heads if len(h) <= LINE_FIT), f"{verdict} {delta}")


def _eval_lines(card):
    """eval_card_text's head, item, line, sentence, comparisons and calc."""
    item = _dict(card.get("item"))
    # RUN-NO-DEAD-ENDS (research 0042 F20 d): a press that held no item names
    # no item (the overlay's empty line 2 takes no space)
    empty = not card.get("ok") and no_item(card)
    name = _text(item.get("name") or item.get("base"), "" if empty else "Unnamed item")
    if card.get("unidentified"):
        name += " (unidentified)"
    out = {"head": "", "item": name, "line": "", "sentence": "", "comparisons": [],
           "calc": ""}
    ws = _dict(card.get("waystone"))
    if ws:
        out.update(waystone_text(ws))
        return out
    if not card.get("ok"):
        uncut = _uncut(card)
        head, line, sentence = _uncut_text(card, uncut) if uncut else _error_text(card)
        out.update(head=head, line=line, sentence=sentence)
        if uncut:
            out["item"] = ""  # the head already names the gem (O4)
        return out
    comps = _dicts(card.get("comparisons"))
    best = _headline(card)
    code = _key(card.get("verdict"))
    verdict = VERDICT_WORD.get(code, VERDICT_FALLBACK)
    slot = _text(card.get("slot"), "its slot")
    if code in VERDICTS:
        out["comparisons"] = _comparisons(card, comps)
    if code not in COMPARED:
        # no points and no numbers in the head: the reason is the answer
        out["calc"] = _calc_text(card, best, len(comps))[0]
        out["head"], out["line"], out["sentence"] = _reason_text(card, code, best, slot)
        return out
    data = card.get("reason_data")
    fact = printed_line(data, best.get("source")) or rolls_line(data)
    out["head"] = (f"{verdict} vs {slot}" if fact else
                   _delta_head(verdict, card.get("score_delta"), slot, best.get("empty")))
    counted = [stat_delta_text(s.get("key"), s.get("delta"))
               for s in _dicts(best.get("stats")) if s.get("weighted")]
    out["line"] = counted[0] if counted else "No counted stat changes"
    out["calc"], calc_line = _calc_text(card, best, len(comps))
    if calc_line or fact:
        out["line"] = calc_line or fact
    out["sentence"] = _compare_sentence(best) if best else f"{verdict}."
    return out


def _comparisons(card, comps):
    pob = _dict(card.get("calc")).get("source") == "pob"
    return [{"slot": c.get("slot"), "sentence": _compare_sentence(c),
             "calc": _comp_calc(c, pob), "stats": _stat_rows(c)} for c in comps]


def _reason_text(card, code, best, slot):
    """(head, overlay line, dashboard sentence) of a card whose verdict is
    not a trusted comparison."""
    reason, data = card.get("reason"), _dict(card.get("reason_data"))
    if code == "later":
        return _later_text(reason, data)
    if code == "unusable":
        return WEAPON_TYPE_HEAD, WEAPON_TYPE_LINE, _compare_sentence(
            dict(best, verdict=code))
    word = verdict_word(code, reason, data)
    head = f"{word} vs {slot}"
    head = head if len(head) <= LINE_FIT else word
    if code == "unsure":
        return (head,) + _unsure_text(reason, data, best, slot)
    return head, REASON_UNKNOWN_LINE, UNKNOWN_VERDICT_TEXT
