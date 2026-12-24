"""TC-EVAL core: score an item against the build's item in the same slot.

`evaluate(item_text, build, weights)` is a pure function (decision 0004,
phase 1 stat-weight scoring, research 0010 section 4): it parses the item
text the caller hands it (the one per-press clipboard read, decision 0003;
this module never reads the clipboard), maps the item class to the build's
gear slot(s), and scores both items as sum(weight * value) over their
normalised mods. The verdict comes with the per-stat delta; a ring is
compared against every slot of its kind and the headline is the best swap.
No game data snapshot is needed (TC-SNAP data is optional and unused here).

What may be judged at all (wave 83 rulings 2, 3, 4, 12, 13; decision 0024
amendment 2026-12-24), first match wins:

- an unidentified item, a jewel, a flask and a charm get no comparison;
- an item the character cannot use yet reads "later" (error "not yet" with
  nothing to compare);
- a comparator is a worn item, or a planned item of a build at most
  PLAN_LEVELS above the character that the character could wear. Nothing
  else: an empty or unknown slot is no comparator;
- with the calc on Path of Building decides ("unusable" when its main skill
  can't use the weapon);
- with the calc off a verdict stands only when no unscored mod line and no
  printed base number (theorycraft/printed.py) could reverse it, else
  "unsure" with its reason.
"""

import copy
import math
import re
from itertools import zip_longest

from . import augment as augment_mod
from . import delta as delta_mod
from . import item as item_parser
from . import pobweights
from . import potential as potential_mod
from . import printed as printed_mod
from . import profile as profile_mod
from . import weights as weights_mod

UPGRADE, SIDEGRADE, DOWNGRADE = "upgrade", "sidegrade", "downgrade"
UNSURE, LATER, UNUSABLE = "unsure", "later", "unusable"
SOURCE_WORN, SOURCE_PLAN = "worn", "plan"  # worngear's names
PLAN_LEVELS = 5  # a build further above the character than this is a plan ahead
# the headline of several slots: the best swap, and "can't tell" (it may be
# one) before a slot where the item is no better
_RANK = {UPGRADE: 4, UNSURE: 3, SIDEGRADE: 2, DOWNGRADE: 1, UNUSABLE: 0}

_ONE_HAND = ("wand", "sceptre", "one hand mace", "one hand sword", "one hand axe",
             "claw", "dagger", "spear", "flail")
_TWO_HAND = ("bow", "crossbow", "quarterstaff", "quarterstaves", "staff", "staves",
             "two hand mace", "two hand sword", "two hand axe", "talisman", "warstaff", "trap")
_OFF_HAND = ("shield", "tower shield", "targe", "crest shield", "buckler", "focus", "foci",
             "quiver")
_SLOTS_BY_CLASS = (
    (("body armour", "body armours"), ("Body Armour",)),
    (("helmet", "helmets"), ("Helmet",)),
    (("glove", "gloves"), ("Gloves",)),
    (("boot", "boots"), ("Boots",)),
    (("amulet", "amulets"), ("Amulet",)),
    (("ring", "rings"), ("Ring 1", "Ring 2")),
    (("belt", "belts"), ("Belt",)),
    (("life flask", "life flasks"), ("Flask 1",)),
    (("mana flask", "mana flasks"), ("Flask 2",)),
    (("charm", "charms"), ("Charm 1", "Charm 2", "Charm 3")),
)


def slots_for_class(item_class):
    """The PoB gear slot names an item class goes in (() for none: jewels,
    currency, gems, waystones, unknown classes)."""
    c = (item_class or "").strip().lower()
    if not c:
        return ()
    for names, slots in _SLOTS_BY_CLASS:
        if c in names:
            return slots
    singular = c[:-1] if c.endswith("s") else c
    if c in _OFF_HAND or singular in _OFF_HAND:
        return ("Weapon 2",)
    if c in _ONE_HAND or singular in _ONE_HAND or c in _TWO_HAND or singular in _TWO_HAND:
        return ("Weapon 1",)
    return ()


def not_judged(item_class):
    """"jewel" / "flask" / "charm" for a kind that gets facts and never a
    verdict, else None."""
    words = (item_class or "").lower().split()
    last = words[-1] if words else ""
    return next((k for k in ("jewel", "flask", "charm") if last in (k, k + "s")), None)


# MATH-COMPARE (decision 0032): the off-hand base words of PoE2 (shields,
# bucklers, foci, quivers carry one of these in their base name); an
# equipped Weapon 2 whose class or base has none of them is a weapon, so the
# player dual wields and a checked one-hand weapon fits either hand
_OFF_HAND_WORDS = ("shield", "buckler", "focus", "quiver", "targe")
# AREA-AUDIT P4-1: released shield / buckler bases whose names carry none
# of the words above (repoe-fork base_items snapshot, 2026-11-17: the Targe
# family plus these three, each also Runemastered); matched as a phrase of
# the (possibly magic) name line
_OFF_HAND_NAMES = ("glacial fortress", "golden flame", "venerable defender")


def _is_one_hand(item_class):
    c = (item_class or "").strip().lower()
    singular = c[:-1] if c.endswith("s") else c
    return c in _ONE_HAND or singular in _ONE_HAND


def _holds_weapon(item):
    """True when an equipped item (model.Item) is a weapon, not an off-hand."""
    if item is None:
        return False
    parsed = item_parser.parse(item.text or "")
    if parsed.item_class:
        return _is_one_hand(parsed.item_class)
    # a magic item's line is its full name ("... Buckler of the Fox"), so
    # any word of the line counts, not only the last
    words = str(item.base or parsed.base or "").lower().split()
    line = " " + " ".join(w.strip(",'") for w in words) + " "
    if any(f" {n} " in line for n in _OFF_HAND_NAMES):
        return False
    return bool(words) and not any(w.strip(",'") in _OFF_HAND_WORDS for w in words)


def slots_for_build(item, build):
    """The gear slots to compare a checked item against: slots_for_class,
    plus Weapon 2 for a one-hand weapon when the build dual wields (its
    Weapon 2 holds a weapon, not a shield, focus or quiver). `item`: item
    text or a parsed item."""
    parsed = item_parser.parse(item) if isinstance(item, str) else item
    slots = slots_for_class(parsed.item_class)
    if (slots == ("Weapon 1",) and _is_one_hand(parsed.item_class) and build is not None
            and _holds_weapon(build.equipped("Weapon 2"))):
        return ("Weapon 1", "Weapon 2")
    return slots


def _weights_of(weights):
    """(stat weights mapping, sidegrade band) from a document or a mapping."""
    if weights is None:
        doc = weights_mod.defaults()
    elif isinstance(weights, dict) and isinstance(weights.get("weights"), dict):
        doc = weights
    elif isinstance(weights, dict):
        doc = {"weights": weights}
    else:
        raise TypeError("weights must be a mapping or a weights document")
    side = dict(weights_mod.DEFAULT_SIDEGRADE)
    side.update(doc.get("sidegrade") or {})
    return doc["weights"], side


def stats_of(parsed):
    """{stat key: summed value} over an item's mods (a flag mod counts 1)."""
    out = {}
    for mod in parsed.mods:
        key, value = weights_mod.stat_key(mod.text)
        if not key:
            continue
        value = 1 if value is None else value
        for one in potential_mod.split_key(key):
            prev = next((k for k in out if k.lower() == one.lower()), one)
            out[prev] = out.get(prev, 0) + value
    return out


def score(stats, table):
    """sum(weight * value) using a lookup() table."""
    total = 0.0
    for key, value in stats.items():
        hit = table.get(key.lower())
        if hit:
            term = hit[1] * value
            if math.isfinite(term) and math.isfinite(total + term):
                total += term  # MATH-NUM: a non-finite term never poisons the sum
    return round(total, 4)


def verdict(delta, old_score, side):
    if not (math.isfinite(delta) and math.isfinite(old_score)):
        return SIDEGRADE  # MATH-NUM: no verdict from a non-finite number
    band = max(float(side.get("abs", 0)), abs(old_score) * float(side.get("pct", 0)) / 100.0)
    if delta > band:
        return UPGRADE
    if delta < -band:
        return DOWNGRADE
    return SIDEGRADE


def _clean(n):
    if not math.isfinite(n):
        return 0  # MATH-NUM: the feed stays valid JSON
    n = round(n, 4)
    return int(n) if float(n).is_integer() else n


# the printed weapon DPS as a judged fact, beside the stat keys of _known()
_PRINTED_DPS = "printed dps"


def without_offence(doc):
    """The weights document for a main skill whose damage the default rows
    do not measure (a minion's): the default offence rows leave the points
    and count as unscored, and so does the printed weapon DPS. The player's
    own rows stay."""
    mine = {k.lower() for k in weights_mod.overrides_of(doc)["weights"]}
    rows = doc.get("weights") or {}
    drop = [k for k in rows if profile_mod.is_offence(k) and k.lower() not in mine]
    return dict(doc, weights={k: w for k, w in rows.items() if k not in drop},
                unjudged=[k.lower() for k in drop] + [_PRINTED_DPS])


def _known(weights):
    """The lower-case stat keys that count as judged: the table's rows (a
    row at 0 was judged), and for a document the default rows too (the
    player removed the ones it lacks) unless without_offence() took them."""
    doc = weights_mod.defaults() if weights is None else weights
    rows = doc.get("weights")
    if not isinstance(rows, dict):
        return {k.lower() for k in doc} | {_PRINTED_DPS}
    known = {k.lower() for k in rows} | {k.lower() for k in weights_mod.DEFAULT_WEIGHTS}
    return (known | {_PRINTED_DPS}) - set(doc.get("unjudged") or ())


# ruling 12's lines beside profile.is_offence: life, energy shield, ward,
# resistances and movement speed
_DEFENCE = re.compile(r"\blife\b|energy shield|\bward\b|resistance|movement speed", re.I)
_NOT_DEFENCE = re.compile(r"\bflasks?\b|\bleech|\bcosts?\b|per enemy (killed|hit)|\bminions?\b"
                          r"|\ballies\b", re.I)
# a line whose words do not say if more of it is good: it blocks both ways
_UNCLEAR = re.compile(r"\b(lose|loses|lost|costs?|cannot|can't|no|enem(y|ies)|taken|instead"
                      r"|sacrifice|converted|bypass|requirements?|curses?)\b", re.I)
# a line that harms its wearer or may: it blocks both ways too, whatever
# stat it names, since its words do not say which number is the better one
_HARM = re.compile(
    r"\btakes?\b|\btaken\b|\breflected to you\b|\b(instead|sacrifice|suffer|loses?|lost)\b"
    r"|\bcannot (evade|block|dodge|regenerate|recover|leech|gain|deal|use)\b", re.I)
# stats of which more is worse: the parser reads "reduced" as a minus
_WORSE = re.compile(
    r"\bcosts? \+|^reserves\b|\bchance to be (poisoned|ignited|shocked|frozen|chilled)\b"
    r"|\b(charges used|(charges|mana) (used|cost)|cost of|attribute requirements"
    r"|movement speed penalty)\b|\bdamage taken( while .*| over time)?$|^hits against you have"
    r"|(?<!each )\b(chill|freeze|shock|ignite|bleeding|poison|ailments?|curses|debuffs|stun"
    r"|exposure|hinder)\b.* on you$", re.I)
# words of a gain that would else read as unclear
_PLAINLY_GOOD = re.compile(
    r"per (?:cursed )?enem(?:y|ies) (?:killed|hit)|cost efficiency|damage taken recouped"
    r"|damage taken from deflected hits recouped|^cannot be (?!used|equipped|modified)[a-z ]+$"
    r"|^enemies .*\btake\b.*", re.I)


def _sense(key):
    """1 when more of a line is better, -1 when it is worse, 0 when its
    words do not say."""
    words = _PLAINLY_GOOD.sub("", key)
    if _WORSE.search(words):
        return -1
    return 0 if _UNCLEAR.search(words) or _HARM.search(words) else 1


def _counts(key):
    if profile_mod.is_offence(key):
        return True
    return not _NOT_DEFENCE.search(key) and bool(_DEFENCE.search(key))


def _harms(side, low):
    """True for a line of `side` that is no plain gain: words that harm, a
    number that points the worse way, or no number at all."""
    if low not in side.lines:
        return False
    key, value = side.lines[low]
    words = _PLAINLY_GOOD.sub("", key)
    return bool(words.strip()) and bool(
        low in side.plain or value * _sense(key) < 0
        or (_HARM.search(words) and not _WORSE.search(words)))


# lines no gem of the build can use (profile.idle_kinds): they never block
_IDLE = {"minion": re.compile(r"\+# to level of all minion skills", re.I),
         "trap": re.compile(r"\+# to level of all trap skills", re.I),
         "allies": re.compile(r"allies in your presence .*", re.I)}


def _idle_marks(weights):
    """The `known` marks of a weights document's idle line kinds."""
    kinds = weights.get("idle") if isinstance(weights, dict) else None
    return {"idle:" + k for k in kinds or () if k in _IDLE} \
        if isinstance(kinds, (list, tuple)) else set()


def _idle(key, known):
    return any("idle:" + k in known and p.fullmatch(key) for k, p in _IDLE.items())


def _judged(key, known, gate, *sides):
    """True for a line that can't turn a verdict round: it has a weight, it
    is a gain that does not matter (light radius), or a printed number
    holds it. `sides`: the items, for the lines that are no gain."""
    return (key.lower() in known or gate.held(key)
            or not (_counts(key) or any(_harms(s, key.lower()) for s in sides))
            or _idle(key, known))


_GRANTS = "grants skill:"
_CHARMS = "charm slots"


def _granted(parsed):
    """(name, level) of the skill an item states it grants, or None. A
    build's own text has it among the implicits."""
    text = next((v for k, v in parsed.properties.items() if k.lower() == "grants skill"), None)
    text = text or next((m.text[len(_GRANTS):] for m in parsed.mods
                         if m.text.lower().startswith(_GRANTS)), "")
    m = re.match(r"\s*(?:Level (\d+) )?(.+)", text)
    return (m.group(2).strip(), _int(int(m.group(1))) if m.group(1) else None) if m else None


class _Side:
    """One item of a comparison: parsed text and its stats. `complete`:
    its text holds the granted skill, the sockets, the flags and the lines
    that did not parse (a worn item filed by an older version lacks them).
    `planned`: a build's own text, which may leave out the skill and the
    sockets: absent is then unknown."""

    def __init__(self, parsed, complete=True, planned=False):
        self.parsed = parsed
        self.complete = complete
        self.planned = planned
        self.skill = _granted(parsed)
        self.stats = stats_of(parsed)
        self.unique = parsed.rarity == "UNIQUE"
        # every line that can matter, a dropped one (no number, so the
        # parser could not tell it from flavour text) included
        self.lines = {}
        # the ones with no number, help text left out
        self.plain = {(weights_mod.stat_key(m.text)[0] or "").lower() for m in parsed.mods
                      if not m.values and not item_parser.HELP_RE.match(m.text)}
        for key, value in self.stats.items():
            if not key.lower().startswith(_GRANTS):  # self.skill holds it
                self.lines[key.lower()] = (key, value)
        for u in parsed.unread:
            if u.get("kind") != "line":
                continue
            key, value = weights_mod.stat_key(u.get("text"))
            if key:
                self.lines.setdefault(key.lower(), (key, 1 if value is None else value))
                if value is None and not item_parser.HELP_RE.match(u["text"]):
                    self.plain.add(key.lower())


def _unscored(new, old, known, gate):
    """(up, down): the unscored lines that could make the checked item
    better / worse than its points say, as [(key, on the new item, on the
    old one)]. A line both items hold with one value changes nothing."""
    up, down = [], []
    for low in sorted(set(new.lines) | set(old.lines)):
        key = (new.lines.get(low) or old.lines.get(low))[0]
        if _judged(key, known, gate, new, old):
            continue
        d = new.lines.get(low, (key, 0))[1] - old.lines.get(low, (key, 0))[1]
        if not d:
            continue
        row = (key, low in new.lines, low in old.lines)
        plain = low in new.plain or low in old.plain
        sense = _sense(key) if _counts(key) or not plain else 0
        if d * sense >= 0:
            up.append(row)
        if d * sense <= 0:
            down.append(row)
    return up, down


# a line that reads better with a higher number but is not, beside _UNCLEAR
_BACKWARDS = re.compile(r"\b(reduced|less|penalty|used|on you|duration|reflect\w*|evade)\b"
                        r"|-\s?\d", re.I)


# a number with its sign; the hyphen of "2-4" is no sign
_SIGNED = re.compile(r"(?<![\w.)%])[+-]?\d+(?:\.\d+)?|\d+(?:\.\d+)?")


def _all_lines(side):
    """{the line with its numbers blanked: (its stat key, [every signed
    number, summed by position])} of all lines of an item, scored or not.
    "increased" and "reduced" stay two lines."""
    out = {}
    texts = [m.text for m in side.parsed.mods] + [
        u.get("text") for u in side.parsed.unread if u.get("kind") == "line"]
    for text in texts:
        stat = weights_mod.stat_key(text)[0]
        if not stat:
            continue
        text = item_parser.strip_rolls(text)
        blank = " ".join(_SIGNED.sub("#", text).lower().split())
        had = out.get(blank, (stat, []))[1]
        nums = [float(n) for n in _SIGNED.findall(text)]
        out[blank] = (stat, [x + y for x, y in zip_longest(nums, had, fillvalue=0)])
    return out


def _line_diffs(new, old, skip=None):
    """The differences of every line, checked item minus the other; None
    when a differing line does not say which side is better. `skip(stat
    key)`: lines left out."""
    la, lb = _all_lines(new), _all_lines(old)
    diffs = []
    for blank in set(la) | set(lb):
        stat = (la.get(blank) or lb.get(blank))[0]
        va, vb = la.get(blank, (stat, []))[1], lb.get(blank, (stat, []))[1]
        if (blank in la and blank in lb and va == vb) or (skip is not None and skip(stat)):
            continue
        words = _PLAINLY_GOOD.sub("", blank)
        if not (va or vb) or min(va + vb) < 0 or _UNCLEAR.search(words) \
                or _BACKWARDS.search(words) or _HARM.search(words) or _WORSE.search(words):
            return None
        diffs += [x - y for x, y in zip_longest(va, vb, fillvalue=0)]
    return diffs


def _unread_facts(parsed):
    """The property lines that did not parse, as a set of (kind, text)."""
    return {(u.get("kind"), u.get("text")) for u in parsed.unread
            if u.get("kind") not in ("line", "requirement", "recovery")}


def _skill_diff(new, old):
    """The levels between the one skill both items grant (0 for none on
    both), None when it is another skill or a level is not known."""
    a, b = new.skill, old.skill
    if a == b:
        return 0
    if not a or not b or a[0].lower() != b[0].lower() or None in (a[1], b[1]):
        return None
    return a[1] - b[1]


def _whole(side):
    """True when a fact the item does not state is one it does not have."""
    return side.complete and not side.planned


def _fact_diffs(new, old, used):
    """The same for what an item states beside its lines: rune sockets, charm
    slots, a shield's block chance, a granted skill, and that it can still
    be changed. None when a fact is unknown, or one side has a property line
    the other does not."""
    if not (new.complete and old.complete):
        return None
    a, b = new.parsed, old.parsed
    if _unread_facts(a) != _unread_facts(b):
        return None
    level = _skill_diff(new, old)
    # another, a lost or a gained skill: only against what it could turn round
    skill = [-w for w in _skill_ways(new, old, used)] if level is None else [level]
    pairs = [printed_mod.block(a, b, _whole(old)),
             printed_mod.pair(a, b, _CHARMS, _whole(old))]
    return skill + [a.rune_sockets - b.rune_sockets,
                    printed_mod.fixed(b) - printed_mod.fixed(a)] + [
                        p[0] - p[1] for p in pairs if p]


def _skill_names(side):
    """{"skill_new"} or {"skill_old"} text of a granted skill, None for none."""
    if side.skill is None:
        return None
    name, level = side.skill
    return name if level is None else "level %d %s" % (level, name)


def _skill_ways(new, old, used):
    """The verdicts (1 upgrade, -1 downgrade, 0 about the same) a granted
    skill could turn round (adjudicator ruling 2026-12-24). `used`: lower
    names of the skills the loaded build uses, None when not known."""
    a, b = new.skill, old.skill
    if a == b or (b is None and old.planned):
        return ()
    if a is None or b is None:
        return (1, 0) if a is None else (-1, 0)
    if a[0].lower() == b[0].lower():
        level = _skill_diff(new, old)
        if level is None:
            return (1, 0, -1)
        return (1, 0) if level < 0 else (-1, 0) if level else ()
    if used is None:
        return (1, 0, -1)
    lost, gained = b[0].lower() in used, a[0].lower() in used
    return (1,) * lost + (-1,) * gained + (0,) * (lost or gained)


def _fact_reason(way, new, old, used):
    """(reason, reason_data) when a fact the points never hold could turn a
    verdict round: `way` 1 an upgrade (the checked item lacks it), -1 a
    downgrade, 0 about the same. None when none does, or when one item's
    facts are not known: a loss that was not read is never claimed."""
    if not (new.complete and old.complete):
        return None
    # a filled socket's rune line is scored, an empty one is not: sockets
    # count when both the total and the empty ones differ the same way
    a, b = new.parsed.rune_sockets, old.parsed.rune_sockets
    empty = augment_mod.free_sockets(new.parsed) - augment_mod.free_sockets(old.parsed)
    if (a - b) * empty > 0 and (a - b) * way <= 0 \
            and not (old.planned and old.parsed.sockets is None):
        return "sockets", {"sockets_new": a, "sockets_old": b}
    charms = printed_mod.pair(new.parsed, old.parsed, _CHARMS, _whole(old))
    if charms and charms[0] != charms[1] and (charms[0] - charms[1]) * way <= 0:
        return "charms", {"charms_new": int(charms[0]), "charms_old": int(charms[1])}
    a, b = _unread_facts(new.parsed), _unread_facts(old.parsed)
    for reason, lines, need in (("unread_old", b - a, way >= 0), ("unread_new", a - b, way <= 0)):
        if lines and need:
            return reason, {"stat": min(lines)[1]}
    # last, so a skill is named only when nothing else blocks
    if way in _skill_ways(new, old, used):
        return "skill", _skill_data(way, new, old, used)
    return None


def _skill_data(way, new, old, used):
    """reason_data of a blocking granted skill. "numbers" says what the
    scored numbers are (a card word, never a verdict: decision 0014,
    2026-12-24); the text module words the rest."""
    data = {"skill_new": _skill_names(new), "skill_old": _skill_names(old)}
    for side, granted in (("new", new.skill), ("old", old.skill)):
        if granted:
            data["name_" + side], data["level_" + side] = granted
    if way:
        data["numbers"] = "better" if way > 0 else "worse"
    names = [s.skill[0] for s in (old, new) if s.skill]
    if len({n.lower() for n in names}) == len(names):  # one skill is not lost or gained
        data["uses"] = [n for n in names if n.lower() in (used or ())]
    return data


def _swap_note(verdict, new, old):
    """reason_data of a passed swap to another skill: the build uses neither
    side that is at stake, and the card says which."""
    if not (new.complete and old.complete and new.skill and old.skill) \
            or new.skill[0].lower() == old.skill[0].lower():
        return {}
    unused = new.skill[0] if verdict == DOWNGRADE else old.skill[0]
    return {"skill_new": _skill_names(new), "skill_old": _skill_names(old),
            "skill_unused": unused}


def _toward(*parts):
    """The ways (1, -1) no difference speaks against; () for a None part."""
    if any(p is None for p in parts):
        return ()
    return tuple(w for w in (1, -1) if all(d * w >= 0 for p in parts for d in p))


def _number_diffs(pair):
    a, b = pair
    return [a.get(k, 0) - b.get(k, 0) for k in set(a) | set(b)]


def _ways(new, old, slot, used=None):
    """The directions nothing on the two items speaks against, as a subset
    of (1, -1): 1 when the checked item is equal or better in every printed
    number (as printed, and at the quality it can reach) and on every line,
    -1 when it is equal or worse; () when they can't be compared. `used`:
    see _skill_ways."""
    if new.unique or old.unique or not printed_mod.comparable(new.parsed, old.parsed):
        return ()
    pair = [printed_mod.numbers(s.parsed, slot) for s in (new, old)]
    if None in pair:
        return ()
    at = printed_mod.at_reach(new.parsed, old.parsed, slot)
    # quality whose effect is not known: only the side with less of it wins
    quality = _number_diffs(at) if at else [(old.parsed.quality or 0) - (new.parsed.quality or 0)]
    return _toward(_number_diffs(pair), quality, _line_diffs(new, old),
                   _fact_diffs(new, old, used))


def _over(new, old):
    """True when two values differ by more than the sidegrade percent."""
    return abs(new - old) > abs(old) * weights_mod.DEFAULT_SIDEGRADE["pct"] / 100.0


def _in_everything(raw, new, old, known, gate, slot, used):
    """The answer when one of two comparable items is equal or better in
    everything, else None. Nothing visible speaks for the other copy, so
    neither the DPS band nor an unscored line can turn it round."""
    ways = _ways(new, old, slot, used)
    if not ways or raw == {(1,): DOWNGRADE, (-1,): UPGRADE}.get(ways):
        return None
    if len(ways) == 2:
        return SIDEGRADE, None, gate.quality_data()
    v = UPGRADE if ways == (1,) else DOWNGRADE
    shown = gate.dps and not gate.same_weapon and _PRINTED_DPS in known
    if raw == v:
        # the points say it; the DPS only when it says so by itself
        return v, None, gate.data() if shown and gate.dps_way() == ways[0] \
            else gate.quality_data()
    a, b = printed_mod.at_reach(new.parsed, old.parsed, slot) or [
        printed_mod.numbers(s.parsed, slot) for s in (new, old)]
    if shown and _over(a["dps"], b["dps"]) and _over(*gate.dps):
        return v, None, gate.data()
    damage = gate.dps is not None and not gate.same_weapon
    judged = (_PRINTED_DPS in known or not gate.dps) and any(
        _over(a.get(k, 0), b.get(k, 0)) for k in set(a) | set(b))
    judged = judged or bool(_skill_diff(new, old)) or bool(gate.block and _over(*gate.block))
    for low in set(new.lines) | set(old.lines):
        key = (new.lines.get(low) or old.lines.get(low))[0]
        if _judged(key, known, gate, new, old) or not _over(
                *(s.lines.get(low, (key, 0))[1] for s in (new, old))):
            continue
        if _PRINTED_DPS not in known and profile_mod.is_offence(key):
            damage = True  # a minion build: damage lines settle nothing
        else:
            judged = True
    if judged:
        moved = gate.against(ways[0] * -1)
        if moved and moved["defence"] in a and not _over(
                a[moved["defence"]], b[moved["defence"]]):
            moved = None  # its quality alone moved it
        return v, None, moved or dict(every="better" if v == UPGRADE else "worse",
                                      **gate.quality_data())
    return None if damage and _PRINTED_DPS not in known else (
        SIDEGRADE, None, gate.quality_data())


def _settle(raw, new, old, known, gate, slot, delta, used=None):
    """Rulings 3 and 12: (verdict, reason, reason_data) with the calc off,
    from the points verdict `raw` and the points difference `delta`."""
    if new.unique or old.unique:
        return UNSURE, "unique", {}
    if gate.refuse:
        return UNSURE, gate.refuse, {}
    sure = _in_everything(raw, new, old, known, gate, slot, used)
    # "about the same" beside a skill that could matter is no answer
    if sure and (sure[0] != SIDEGRADE or 0 not in _skill_ways(new, old, used)):
        return sure[0], sure[1], dict(sure[2], **_swap_note(sure[0], new, old))
    data = gate.data()
    if gate.mixed:
        return UNSURE, "dps_mixed", data
    v = raw
    if gate.dps and not gate.same_weapon:
        way = gate.dps_way()
        if not way or _PRINTED_DPS not in known or raw == (DOWNGRADE if way > 0 else UPGRADE):
            return UNSURE, "dps_mixed", data
        v = UPGRADE if way > 0 else DOWNGRADE
    moved = gate.against({UPGRADE: 1, DOWNGRADE: -1}.get(v, 0))
    up, down = _unscored(new, old, known, gate)
    if moved:
        way = printed_mod.tie_way(new.parsed, old.parsed, slot, gate) if v == SIDEGRADE else 0
        # no other line may be lower: the defence is all that differs against
        if way and delta * way >= 0 and way in _toward(
                _line_diffs(new, old, gate.held), _fact_diffs(new, old, used)):
            v = UPGRADE if way > 0 else DOWNGRADE
            return v, None, dict(moved, **_swap_note(v, new, old))
        return UNSURE, "defence_conflict", dict(data, **moved)
    rows = {UPGRADE: down, DOWNGRADE: up}.get(v, up + down)
    if rows:
        on_new, on_old = any(r[1] for r in rows), any(r[2] for r in rows)
        reason = ("unread_both" if on_new and on_old
                  else "unread_new" if on_new else "unread_old")
        return UNSURE, reason, {"stat": rows[0][0]}
    fact = _fact_reason({UPGRADE: 1, DOWNGRADE: -1}.get(v, 0), new, old, used)
    if fact:
        return (UNSURE,) + fact
    return v, None, dict(data if gate.dps and not gate.same_weapon else gate.quality_data(),
                         **_swap_note(v, new, old))


def _equipped(item):
    return {"name": item.name, "base": item.base, "rarity": item.rarity}


def _side_of(item, complete=True, planned=False):
    return _Side(item_parser.parse(item.text or ""), complete, planned)


def _rows(new_stats, old_stats, table, gate=None):
    """The per-stat rows of two items, biggest score change first."""
    keys = {}
    for k in list(new_stats) + list(old_stats):
        keys.setdefault(k.lower(), k)
    new_low = {k.lower(): v for k, v in new_stats.items()}
    old_low = {k.lower(): v for k, v in old_stats.items()}
    rows = []
    for low, k in keys.items():
        new_v, old_v = new_low.get(low, 0), old_low.get(low, 0)
        hit = None if gate is not None and gate.out_of_points(k) else table.get(low)
        w = hit[1] if hit else 0.0
        d = new_v - old_v
        rows.append({"key": hit[0] if hit else k, "weight": _clean(w),
                     "new": _clean(new_v), "old": _clean(old_v), "delta": _clean(d),
                     "score_delta": _clean(w * d), "weighted": bool(hit)})
    rows.sort(key=lambda r: (-abs(r["score_delta"]), r["key"].lower()))
    return rows


def _comp(slot, old_item, old_score, delta, rows):
    return {"slot": slot, "empty": False, "equipped": _equipped(old_item),
            "equipped_score": _clean(old_score), "score_delta": _clean(delta),
            "verdict": None, "reason": None, "reason_data": {}, "stats": rows}


def _compare(slot, new, old_item, table, known, band, facts):
    """One slot compared with the calc off. `band(delta, old_score)` gives
    the points verdict; `known`: _known() of the weights in `table`;
    `facts`: _facts() of the other item."""
    old = _side_of(old_item, facts["complete"], facts["planned"])
    gate = printed_mod.compare(new.parsed, old.parsed, slot, _whole(old))

    def points(stats):
        return score({k: v for k, v in stats.items() if not gate.out_of_points(k)}, table)

    old_score = points(old.stats)
    delta = round(points(new.stats) - old_score, 4)
    c = _comp(slot, old_item, old_score, delta, _rows(new.stats, old.stats, table, gate))
    for row in c["stats"]:
        if not row["weighted"] and _idle(row["key"], known):
            row["idle"] = True  # shown as "not counted for your skills"
    c["verdict"], c["reason"], c["reason_data"] = _settle(
        band(delta, old_score), new, old, known, gate, slot, delta, facts["used"])
    return c


def _best(comps):
    return max(comps, key=lambda c: (_RANK[c["verdict"]], c["score_delta"]))


def _keys(new_stats, old_stats):
    keys = {}
    for k in list(new_stats) + list(old_stats):
        keys.setdefault(k.lower(), k)
    return list(keys.values())


def _int(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def too_high(build, level):
    """True when `build` is planned more than PLAN_LEVELS above the
    character: its gear is no comparator and no calc runs against it.
    False when either level is unknown."""
    plan, mine = _int(getattr(build, "level", None)), _int(level)
    return plan is not None and mine is not None and plan - mine > PLAN_LEVELS


def plan_ahead(build, level):
    """too_high() for the player's words: a Kindler stage (its level is
    where it ends) is not ahead from its `current_from` level on
    (decision 0096, STARTER-PLAN item 7)."""
    since = _int(getattr(build, "current_from", None))
    return too_high(build, level) and (since is None or level < since)


def plan_item(build, slot, level):
    """The build's planned item of a slot when it is a comparator for a
    character of `level`, else None."""
    if build is None or too_high(build, level):
        return None
    item = build.equipped(slot)
    if item is None:
        return None
    need, mine = _int(item_parser.parse(item.text or "").required_level), _int(level)
    return None if need is not None and mine is not None and need > mine else item


class _Ref:
    """The comparators of a check: equipped(slot) from the worn item first
    (`baseline`, a worngear.Baseline or None), then the build's plan."""

    def __init__(self, build, baseline, level):
        self.build, self.baseline, self.level = build, baseline, level
        self.ahead = plan_ahead(build, level)
        self.high = too_high(build, level)
        # a plan far ahead is no evidence of what the player casts now
        self.used = None if self.high or build is None else _used_skills(build)
        self.idle = set()  # _idle_marks() of the weights in use

    def worn(self, slot):
        return self.baseline.worn(slot) if self.baseline is not None else None

    def plan(self, slot):
        return plan_item(self.build, slot, self.level)

    def equipped(self, slot):
        hit = self.worn(slot)
        return hit if hit is not None else self.plan(slot)

    def source(self, slot):
        if self.worn(slot) is not None:
            return SOURCE_WORN
        return SOURCE_PLAN if self.plan(slot) is not None else None


def _complete(ref, slot):
    """False for a worn item whose stored entry may lack facts."""
    if ref.source(slot) != SOURCE_WORN:
        return True
    ask = getattr(ref.baseline, "complete", None)
    return bool(ask(slot)) if callable(ask) else False


def _facts(ref, slot):
    """What _compare() knows about the item in `slot` beside its text."""
    return {"complete": _complete(ref, slot), "planned": ref.source(slot) == SOURCE_PLAN,
            "used": ref.used}


def _used_skills(build):
    """Lower names of the enabled gems of a build's enabled groups, granted
    ones included; None when there is no list or one gem has no name."""
    names = set()
    for group in getattr(build, "skills", None) or ():
        for gem in group.gems if group.enabled else ():
            if gem.enabled and (not gem.name or gem.name == gem.skill_id):
                return None
            if gem.enabled:
                names.add(gem.name.lower())
    return names or None


def _block(parsed, level):
    """Ruling 4: (reason, reason_data) when the character cannot use the
    item yet, from the item's own text and the log level, else None."""
    need, mine = _int(parsed.required_level), _int(level)
    low = need is not None and mine is not None and need > mine
    attrs = [a for a in ("str", "dex", "int") if a in parsed.unmet]
    if low or "level" in parsed.unmet:
        # the item marks a level the log says is reached: no level to show
        return "need_level", {"need": need, "level": mine if low else None, "attrs": attrs}
    if attrs:
        return "need_" + attrs[0], {"attrs": attrs}
    return ("cannot_use", {}) if parsed.cannot_use else None


def _apply_block(c, block):
    if block is not None:
        c.update(reason=block[0], reason_data=dict(block[1], would=c["verdict"]),
                 verdict=LATER)


def _rebase(base, d, blend):
    """TC-WORN-BASELINE: a swap delta measured against the worn item,
    measured again against the build's own outputs (the plan); no calc
    call."""
    out = {k: delta_mod.change(base[k], d[k]["new"]) for k in delta_mod.OUTPUTS}
    out["score_delta"] = round(delta_mod.combined(
        {k: out[k]["pct"] for k in delta_mod.OUTPUTS}, blend), 4)
    return out


def _pob_deltas(calc, build, slots, item_text, blend, ref):
    """TC-PRESS-STAGED-EVAL stage "pob" calls: the build's outputs once,
    then PoB's DPS / EHP delta per slot. Returns [(slot, old_item, delta or
    None, unusable skill, plan delta or None)]; a slot whose weapon the
    main skill cannot use (MATH-WEAPON-TYPE, decision 0032 amendment) has
    no delta. TC-WORN-BASELINE: `ref` (a _Ref) answers
    equipped(slot); a slot holding a worn item is measured from the
    build with that item swapped in (one more calc call), and its plan
    delta is the same swap against the build itself. Raises
    delta.CalcError."""
    base = delta_mod.outputs(calc, build)
    rows = []
    for s in slots:
        old_item = ref.equipped(s)
        worn = ref.source(s) == SOURCE_WORN
        s_base = delta_mod.outputs(calc, build, {s: old_item.text}) if worn else base
        try:
            d = delta_mod.item_delta(calc, build, s, item_text, blend=blend, base=s_base)
        except delta_mod.CalcWeaponUnusable as e:
            rows.append((s, old_item, None, e.skill, None))
            continue
        plan = _rebase(base, d, blend) if worn and ref.plan(s) is not None else None
        rows.append((s, old_item, d, None, plan))
    return rows


def _pob_comp(row, new, table):
    """One compared slot scored with `table`, its verdict from PoB."""
    s, old_item, d, skill = row[:4]
    old_stats = stats_of(item_parser.parse(old_item.text or ""))
    old_score = score(old_stats, table)
    c = _comp(s, old_item, old_score, score(new.stats, table) - old_score,
              _rows(new.stats, old_stats, table))
    if d is None:
        # PoB says the main skill cannot use this weapon here: shown in
        # words, no PoB numbers and no probes
        c.update(verdict=UNUSABLE, reason="weapon_type", reason_data={"skill": skill},
                 weapon_unusable={"skill": skill})
    else:
        c.update(score_delta=_clean(d["score_delta"]),
                 verdict=delta_mod.verdict(d["score_delta"]), dps=d["dps"], ehp=d["ehp"])
        if d.get("reqs"):
            # TC-SWAP-REQS: PoB's requirement shortfall after this swap
            c["reqs"] = [dict(r) for r in d["reqs"]]
    return c


def _best_pob(comps):
    # a hand the main skill can use always beats one it cannot
    return max(comps, key=lambda c: (not c.get("weapon_unusable"), c["score_delta"]))


# reason_data keys of a trusted verdict the points did not settle
SETTLED = ("dps_new", "dps_old", "defence", "def_new", "def_old", "every")


def by_points(result):
    """True when the points settled a result's answer, so its score_delta
    can stand beside the word."""
    data = result.get("reason_data") or {}
    return not result.get("reason") and not any(k in data for k in SETTLED)


def _headline(out, best):
    out.update(slot=best["slot"], verdict=best["verdict"], reason=best["reason"],
               reason_data=dict(best["reason_data"]), score_delta=best["score_delta"])


def _pob_out(out, comps, best, new_stats, table, mod_weights):
    """Fill `out` from PoB-verdict comparisons; `table` scores the item."""
    unusable = bool(best.get("weapon_unusable"))
    _headline(out, best)
    out.update(ok=True, comparisons=comps, score=_clean(score(new_stats, table)),
               unweighted=sorted(k for k in new_stats if k.lower() not in table),
               calc={"source": delta_mod.SOURCE_POB,
                     "notice": delta_mod.NOTICE_WEAPON_TYPE if unusable else None},
               mod_weights=mod_weights)
    return out


def _pob_stage(out, rows, new):
    """Stage "pob" (TC-DELTA, decision 0024): PoB's DPS / EHP deltas and
    verdicts; the per-mod rows still carry the hand weights. No calc call."""
    hand_weights = dict(out["mod_weights"]["weights"])
    hand = weights_mod.lookup(hand_weights)
    comps = [_pob_comp(r, new, hand) for r in rows]
    return _pob_out(out, comps, _best_pob(comps), new.stats, hand,
                    {"source": "hand", "weights": hand_weights})


def _mods_stage(out, rows, new, calc, build, blend, cache=None):
    """Stage "mods": PoB-derived per-mod weights for every usable slot.
    `out` is the hand-weight result. Raises delta.CalcError. MATH-WEIGHTS:
    with a pobweights cache only unmeasured keys are probed."""
    probe = cache.mod_weights if cache is not None else delta_mod.mod_weights
    hand_weights = dict(out["mod_weights"]["weights"])
    hand = weights_mod.lookup(hand_weights)
    comps, per_slot = [], {}
    for row in rows:
        s, old_item, d = row[:3]
        if d is None:
            comps.append(_pob_comp(row, new, hand))
            per_slot[s] = ({"weights": hand_weights, "detail": {}}, hand)
            continue
        old_stats = stats_of(item_parser.parse(old_item.text or ""))
        mw = probe(calc, build, s, old_item.text, _keys(new.stats, old_stats), blend=blend)
        table = weights_mod.lookup(mw["weights"])
        comps.append(_pob_comp(row, new, table))
        per_slot[s] = (mw, table)
    best = _best_pob(comps)
    mw, table = per_slot[best["slot"]]
    if best.get("weapon_unusable"):
        mod_weights = {"source": "hand", "weights": hand_weights}
    else:
        mod_weights = {"source": "pob", "slot": best["slot"],
                       "weights": dict(mw["weights"]), "detail": dict(mw["detail"])}
    return _pob_out(out, comps, best, new.stats, table, mod_weights)


# damage lines PoB can read as 0 and still be wrong about in play: Spirit, a
# condition its build does not tick, and what an ally or minion deals
_ZERO_UNSURE = re.compile(r"\b(spirit|while|if|when|recently|against|during|enem(y|ies)"
                          r"|minions?|allies|companions?)\b", re.I)


def _cached_known(weights):
    """_known() of weights PoB measured. A 0 is a judgement for a plain
    damage line only: life regeneration, Spirit or movement speed may matter
    and still never move PoB's DPS and EHP."""
    return {k.lower() for k, w in weights.items()
            if w or (profile_mod.is_offence(k) and not _ZERO_UNSURE.search(k))} | {_PRINTED_DPS}


def _pob_band(delta, _old_score):
    return delta_mod.verdict(delta)


def _cached(out, build, slots, new, cache, blend, notice, ref):
    """MATH-WEIGHTS: with the calc off or failing, score with the weights PoB
    measured earlier for this same build, when every slot has some. The
    score is then PoB's blended percent per point, so the verdict uses
    delta.verdict's band. Returns True when it scored."""
    tables = {}
    for s in slots:
        w = cache.fallback(build, s, blend)
        if not w:
            return False
        tables[s] = (w, weights_mod.lookup(w))
    comps = [_compare(s, new, ref.equipped(s), tables[s][1],
                      _cached_known(tables[s][0]) | ref.idle, _pob_band, _facts(ref, s))
             for s in slots]
    best = _best(comps)
    w, table = tables[best["slot"]]
    _headline(out, best)
    out.update(comparisons=comps, score=_clean(score(new.stats, table)),
               unweighted=sorted(k for k in new.stats if k.lower() not in table),
               calc={"source": pobweights.SOURCE_CACHED, "notice": notice},
               mod_weights={"source": pobweights.SOURCE_CACHED, "slot": best["slot"],
                            "weights": dict(w)})
    return True


def _marks(out, ref, new, known, side, block, rows=None):
    """The last step of every stage: each comparison gains "source" ("worn"
    / "plan"), the result gains "plan": the headline slot's item checked
    against the build's planned item, when that slot's answer is the worn
    item and the plan has a comparator there; else None. Its verdict
    follows the stage. An item the character cannot use yet then reads
    "later" everywhere."""
    for c in out["comparisons"]:
        c["source"] = ref.source(c["slot"])
        if c["source"] == SOURCE_PLAN and not c.get("weapon_unusable") \
                and ref.baseline is not None and ref.baseline.hands_clash(c["slot"], new.parsed):
            # the plan's other hand is not the player's: using this item
            # means changing the weapon too
            c.update(verdict=UNSURE, reason="hands_clash", reason_data={})
    out["plan"] = None
    best = next(c for c in out["comparisons"] if c["slot"] == out["slot"])
    plan = ref.plan(out["slot"])
    source = out["calc"]["source"]
    p = None
    if plan is not None and best["source"] == SOURCE_WORN and not best.get("weapon_unusable"):
        if source == delta_mod.SOURCE_POB:
            d = next((r[4] for r in rows or () if r[0] == best["slot"]), None)
            if d is not None:
                p = {"slot": best["slot"], "equipped": _equipped(plan), "reason": None,
                     "verdict": delta_mod.verdict(d["score_delta"]),
                     "score_delta": _clean(d["score_delta"]), "dps": d["dps"],
                     "ehp": d["ehp"]}
        else:
            weights = out["mod_weights"].get("weights") or {}
            cached = source == pobweights.SOURCE_CACHED
            p = _compare(best["slot"], new, plan, weights_mod.lookup(weights),
                         _cached_known(weights) | ref.idle if cached else known,
                         _pob_band if cached else side,
                         {"complete": True, "planned": True, "used": ref.used})
    for c in out["comparisons"] + ([p] if p else []):
        _apply_block(c, block)
    _headline(out, best)
    if p:
        out["plan"] = {"source": source, **{k: p[k] for k in (
            "slot", "equipped", "verdict", "reason", "score_delta", "dps", "ehp") if k in p}}
    return out


STAGE_WEIGHTS, STAGE_POB, STAGE_MODS = "weights", "pob", "mods"
NOTICE_PLAN_AHEAD = "plan_ahead"  # the build is too far above to measure
NOTICE_STAGE_LATER = "stage_later"  # a current plan stage ends too high
STAGE_AUGMENT = "augment"  # TC-AUGMENT-WHATIF (decision 0093)
STAGES = (STAGE_WEIGHTS, STAGE_POB, STAGE_MODS)  # the stages of every calc press


def pending_after(name, result):
    """TC-PRESS-STAGED-LIVE: True when another stage follows the stage
    `name` whose result is `result` ("pob" always has "mods" after it; a
    "mods" result marked augment pending has the "augment" stage after it)."""
    if name == STAGE_POB:
        return True
    aug = result.get("augment") if isinstance(result, dict) else None
    return (name == STAGE_MODS and isinstance(aug, dict)
            and aug.get("state") == augment_mod.STATE_PENDING)


def evaluate(item_text, build, weights=None, slot=None, calc=None, blend=None,
             cache=None, baseline=None, level=None):
    """Evaluate item text against a Build (or None). Never raises on input
    content; problems come back as `error` / `warnings`.

    `calc` (TC-DELTA): the optional PoB calc callable (theorycraft.delta);
    None means the component is off. With it the verdict comes from PoB's
    DPS / EHP deltas; without it, or when it fails, the stat weights score
    the item and `calc.notice` says why ("off" / "failed").

    `cache` (MATH-WEIGHTS): an optional pobweights.PobWeightCache; it
    saves calc probes, and with the calc off or failing it scores with the
    PoB weights measured earlier for this build (calc.source
    "pob_cached").

    `baseline` (TC-WORN-BASELINE, decision 0052): an optional
    worngear.Baseline; the worn item then answers a slot first and the
    build's plan second, so an item checks with no build once a worn item
    exists for its slot (the stat weights score it; the calc needs a
    build). Only slots with a comparator are compared; with none the error
    is "no build loaded", "plan ahead" or "slot unknown". Each comparison
    carries "source" and the result "plan" (see _marks).

    `level`: the character's level from the log, or None (unknown: no
    level gate). A build more than PLAN_LEVELS above it lends its weights
    and nothing else.

    The result is the last stage of stages()."""
    result = None
    for _name, result in stages(item_text, build, weights, slot, calc, blend, cache,
                                baseline, level=level):
        pass
    return result


def stages(item_text, build, weights=None, slot=None, calc=None, blend=None,
           cache=None, baseline=None, augments=None, cancelled=None, level=None):
    """TC-PRESS-STAGED-EVAL: evaluate() in all-or-nothing stages. A
    generator of (stage name, result) pairs; each result is a complete,
    independent evaluate()-shaped result (same keys):

    - "weights": no calc call; the hand weights (or, with a cache, the PoB
      weights measured earlier for this build) score the item. With the
      calc off, or without an item, a slot or a build, it is the only
      stage.
    - "pob": PoB's DPS / EHP deltas and verdicts per slot; the per-mod rows
      still carry the hand weights.
    - "mods": PoB-derived per-mod weights (the probes).
    - "augment" (TC-AUGMENT-WHATIF, decision 0093): only with `augments`
      (a callable returning the pobtext.load_augments map, or the map) and
      an item that may have a free augment socket (theorycraft/augment.py): the
      "mods" result then carries "augment": {"state": "pending"} and this
      last stage adds the "augment" field (state "ready" or, after a calc
      error, "failed"; the rest of the result is the "mods" one). With
      `cancelled()` True between two of its calc calls the generator ends
      with no further stage.

    A calc error in stage "pob" or "mods" ends the generator with one more
    "weights" result carrying its notice ("failed" / "implausible"). The
    last stage always equals evaluate(). Closing the generator early makes
    no further calc call. Same arguments as evaluate()."""
    ref = _Ref(build, baseline, level)
    notice = delta_mod.NOTICE_OFF if calc is None else None
    if ref.high:
        # nothing is measured against a plan that high, calc set up or not,
        # and the card says so
        notice = NOTICE_PLAN_AHEAD if ref.ahead else NOTICE_STAGE_LATER
        calc = cache = None
    final, (base, parsed, new, slots, known, side, block) = _evaluate(
        item_text, build, weights, slot, notice, ref)
    if final is not None:
        yield STAGE_WEIGHTS, _finish(final, parsed)
        return

    def done(out, rows=None):
        return _finish(_marks(out, ref, new, known, side, block, rows), parsed)

    yield STAGE_WEIGHTS, done(_weights_result(_copy(base), build, slots, new, cache, blend, ref))
    if calc is None or build is None:
        return
    try:
        rows = _pob_deltas(calc, build, slots, item_text, blend, ref)
    except delta_mod.CalcError as e:
        yield STAGE_WEIGHTS, done(_failed(base, e, build, slots, new, cache, blend, ref))
        return
    yield STAGE_POB, done(_pob_stage(_copy(base), rows, new), rows)
    try:
        # all or nothing: the stage is built only after every probe succeeded
        out = _mods_stage(_copy(base), rows, new, calc, build, blend, cache)
    except delta_mod.CalcError as e:
        yield STAGE_WEIGHTS, done(_failed(base, e, build, slots, new, cache, blend, ref))
        return
    mods = done(out, rows)
    aug = _augment_plan(parsed, augments, base, mods, rows)
    if aug is None:
        yield STAGE_MODS, mods
        return
    the_plan, item_base = aug
    yield STAGE_MODS, dict(_copy(mods), augment={"state": augment_mod.STATE_PENDING})
    try:
        field = augment_mod.run(calc, build, mods["slot"], item_text, item_base, the_plan,
                                blend=blend, cancelled=cancelled)
    except augment_mod.Cancelled:
        return
    except delta_mod.CalcError:
        field = {"state": augment_mod.STATE_FAILED, "slot": mods["slot"]}
    yield STAGE_AUGMENT, dict(_copy(mods), augment=field)


def _augment_plan(parsed, augments, base, mods, rows):
    """TC-AUGMENT-WHATIF: (augment.plan(), the build's outputs with the
    pressed item in the headline slot) or None (no augments source, no
    room, a slot the main skill cannot use, nothing to measure). The hand
    stat weights only order the candidates; PoB ranks them."""
    if augments is None or not mods.get("ok"):
        return None
    row = next((r for r in rows if r[0] == mods.get("slot")), None)
    if row is None or row[2] is None:
        return None
    try:
        index = augments() if callable(augments) else augments
    except Exception:  # noqa: BLE001 - no augment rows: no stage
        return None
    if not isinstance(index, dict) or not index:
        return None  # no pinned augment rows (decision 0091): no stage at all
    table = weights_mod.lookup(base["mod_weights"]["weights"])
    the_plan = augment_mod.plan(parsed, index, table)
    if the_plan is None:
        return None
    d = row[2]
    return the_plan, {k: d[k]["new"] for k in delta_mod.OUTPUTS}


def _copy(out):
    return copy.deepcopy(out)


def _finish(out, parsed):
    """A stage result: an independent copy plus the MATH-POTENTIAL field,
    the roll-range potential under the weights that scored the item (hand,
    PoB or cached PoB); None without ranges."""
    out = _copy(out)
    out["potential"] = (potential_mod.item_potential(
        parsed, out["mod_weights"].get("weights")) if parsed.is_item else None)
    return out


def _weights_result(out, build, slots, new, cache, blend, ref):
    """The weights result: with a cache, the PoB weights measured earlier
    score it when every slot has some (MATH-WEIGHTS)."""
    if cache is not None and build is not None:
        _cached(out, build, slots, new, cache, blend, out["calc"]["notice"], ref)
    return out


def _failed(base, err, build, slots, new, cache, blend, ref):
    """The weights result after a calc error, with its notice."""
    out = _copy(base)
    if isinstance(err, delta_mod.CalcImplausible):
        # MATH-DPS-SANITY (decision 0032): numbers that make no sense for
        # the card are not shown; the weights score it
        notice = delta_mod.NOTICE_IMPLAUSIBLE
    else:
        notice = delta_mod.NOTICE_FAILED
    out["calc"] = {"source": delta_mod.SOURCE_WEIGHTS, "notice": notice}
    return _weights_result(out, build, slots, new, cache, blend, ref)


def _evaluate(item_text, build, weights, slot, notice, ref):
    """(final, (base, parsed, new, slots, known, side, block)). `final` is
    the whole result when nothing is compared; else None and `base` is the
    hand-weight result the stages start from, before _marks(). `ref`: the
    _Ref that answers equipped(slot)."""
    stat_weights, bands = _weights_of(weights)
    table = weights_mod.lookup(stat_weights)
    ref.idle = _idle_marks(weights)
    known = _known(weights) | ref.idle
    parsed = item_parser.parse(item_text)

    def side(delta, old_score):
        return verdict(delta, old_score, bands)

    out = {"ok": False, "error": None, "verdict": None, "reason": None, "reason_data": {},
           "slot": None, "slots": [], "score": None, "score_delta": None,
           "comparisons": [], "unweighted": [], "plan": None,
           "build_loaded": build is not None, "plan_ahead": ref.ahead,
           "calc_waits": ref.high,
           "item": {"item_class": parsed.item_class, "rarity": parsed.rarity,
                    "name": parsed.name, "base": parsed.base,
                    "item_level": parsed.item_level, "flags": dict(parsed.flags),
                    "mods": [m.to_dict() for m in parsed.mods]},
           "warnings": list(parsed.warnings),
           "calc": {"source": delta_mod.SOURCE_WEIGHTS,
                    "notice": notice},
           "mod_weights": {"source": "hand", "weights": dict(stat_weights)}}

    def stop(error, reason=None, data=None):
        out.update(error=error, reason=reason, reason_data=data or {})
        return out, (out, parsed, None, (), known, side, None)

    if not parsed.is_item:
        return stop("not an item")
    judged = not_judged(parsed.item_class)
    slots = (slot,) if slot and not judged else slots_for_build(parsed, ref)
    out["slots"] = list(slots)
    if not slots and not judged:
        return stop("no gear slot for this item class")
    if not parsed.identified:
        return stop("unidentified")
    if judged:
        return stop("not judged", judged, _recovery(parsed, slots, ref))
    new = _Side(parsed)
    out["score"] = _clean(score(new.stats, table))
    out["unweighted"] = sorted(k for k in new.stats if k.lower() not in table)
    block = _block(parsed, ref.level)
    # an unknown slot is not an empty one: only comparators are compared
    slots = tuple(s for s in slots if ref.equipped(s) is not None)
    if not slots:
        if block is not None:
            return stop("not yet", *block)
        if build is None:
            return stop("no build loaded")
        if ref.ahead:
            return stop("plan ahead", None, {"plan_level": build.level, "level": ref.level})
        return stop("slot unknown")
    comps = [_compare(s, new, ref.equipped(s), table, known, side, _facts(ref, s))
             for s in slots]
    out.update(ok=True, comparisons=comps)
    _headline(out, _best(comps))
    return None, (out, parsed, new, slots, known, side, block)


def _recovery(parsed, slots, ref):
    """What a flask and the worn one in its slot recover, when both print
    it: {"recovers_new", "recovers_old"}, else {}."""
    kind = next((k for k in ("life", "mana") if k in (parsed.item_class or "").lower()), None)
    worn = ref.worn(slots[0]) if slots else None
    if kind is None or worn is None:
        return {}
    new = (parsed.flask_recovery or {}).get(kind)
    old = (item_parser.parse(worn.text or "").flask_recovery or {}).get(kind)
    return {} if new is None or old is None else {"recovers_new": new, "recovers_old": old}
