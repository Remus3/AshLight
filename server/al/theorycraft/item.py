"""PoE2 item text parser (TC-EVAL, research 0003).

A pure function: text in, a ParsedItem out. It reads the game's Ctrl+C /
Ctrl+Alt+C item text (sections split by an exact `--------` line) and the
Path of Building item text kept in a build (no separators, `Implicits: N`,
`{tag}` prefixes). It never reads the clipboard itself: the caller hands it
text taken from the one per-press read (decision 0003).

The facts an item prints (requirements and their "(unmet)" marks, damage
ranges, attacks per second, defences, Spirit, flask recovery) are fields of
ParsedItem. This module does no arithmetic on them and gives no verdict
(ruling 3 of wave 83: theorycraft/evaluate.py does).

English client strings only. Unknown lines are never fatal: a fact line or
a plain gear line that does not parse goes to `unread`; reminder, help and
flavour text is ignored; anything else odd goes to `warnings`. A first line
that is neither `Item Class:` nor `Rarity:` sets `wrong_language` / not an
item.
"""

import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from .. import langguard
from . import basetypes

SEPARATOR = "--------"
BOM = chr(0xFEFF)
EM_DASH = chr(0x2014)  # advanced header segment separator
MAX_TEXT = 64 * 1024  # research 0003: size cap on a clipboard item

# Trailing lower-case tags on a mod line (research 0003 "Mod line markers").
MOD_TAGS = ("implicit", "enchant", "rune", "added rune", "desecrated", "fractured",
            "crafted", "scourge", "mutated", "crucible")
STATUS_LINES = {
    "corrupted": "corrupted",
    "twice corrupted": "twice_corrupted",
    "mirrored": "mirrored",
    "unidentified": "unidentified",
    "sanctified": "sanctified",
    "fractured item": "fractured",
    "unmodifiable": "unmodifiable",
    "desecrated prefix": "desecrated_open_prefix",
    "desecrated suffix": "desecrated_open_suffix",
    "split": "split",
}
TWO_NAME_RARITIES = ("RARE", "UNIQUE")
MAGIC = "MAGIC"
CANNOT_USE = "you cannot use this item"
# under a stored item's one name line (worngear.item_text): that line is the
# base alone. Path of Building skips it as a reminder text
BASE_LINE = "(stored base type)"

_NUM = r"[+-]?\d+(?:\.\d+)?"
# MATH-ITEM: a roll range follows its rolled number ("+90(80-99)",
# "-15(-20--10)%"); a bare range stands for the number itself (PoB unique
# text "+(40-60)", read at {range:r}, default the midpoint).
_ROLL_RE = re.compile(r"(?<=\d)\((" + _NUM + r")-(" + _NUM + r")\)")
_BARE_RANGE_RE = re.compile(r"(?<![\d)])\((" + _NUM + r")-(" + _NUM + r")\)")
# bounded and with one way to match: "[0-9]*\.?[0-9]+" is quadratic on digits
_POB_RANGE_RE = re.compile(
    r"\{range:\s{0,8}([0-9]{1,9}(?:\.[0-9]{1,30})?|\.[0-9]{1,30})\s{0,8}\}", re.I)
DEFAULT_RANGE = 0.5
# flask / charm property lines that carry numbers but are not mods
# AUDIT pass 2 (P2-I2): no ".*\d.*" (quadratic backtracking on a long line);
# the digit is checked in code.
_FLASK_PROP_RE = re.compile(r"^(Recovers|Consumes|Currently has|Lasts) +(\S.*)$")
_NUM_RE = re.compile(_NUM)
# AUDIT pass 2 (P2-I2): no leading \s* (quadratic under search() on a long
# blank run); callers rstrip the text before the tag.
_TAG_RE = re.compile(r"\((" + "|".join(re.escape(t) for t in MOD_TAGS) + r")\)\s*$", re.I)
_POB_PREFIX_RE = re.compile(r"^(?:\{[^{}]*\})+")
_ADV_HEADER_RE = re.compile(r"^\{\s(.*)\s\}$")
_PROP_RE = re.compile(r"^([A-Z][A-Za-z0-9 '()/-]{0,40}):\s*(.*)$")
_TIER_RE = re.compile(r"\((?:Tier|Rank):\s*(\d+)\)")
# PARSE: a printed number ("1,012") and the marks after it ("(augmented)")
_PNUM = r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)"
_MARKS = r"((?:\s*\((?:augmented|unmet)\))*)"
UNMET = "(unmet)"
_REQ_ATTR_RE = re.compile(
    _PNUM + _MARKS + r"\s+(Str(?:ength)?|Dex(?:terity)?|Int(?:elligence)?)" + _MARKS, re.I)
_REQ_NAMED_RE = re.compile(  # "Str 62"
    r"(Str(?:ength)?|Dex(?:terity)?|Int(?:elligence)?):?\s+" + _PNUM + _MARKS, re.I)
# "Level 40" at the start of a list, also with only a comma or a space after
_REQ_FIRST_RE = re.compile(r"Level:?\s+(\d{1,3})(?!\d)" + _MARKS + r"(?:\s*,\s*|\s+|$)", re.I)
_FACT_RE = re.compile(r"\+?" + _PNUM + r"%?" + _MARKS)
_DAMAGE_RE = re.compile(_PNUM + r"-" + _PNUM + _MARKS + r"(?:\s*\(([a-z]+)\))?" + _MARKS, re.I)
_RECOVER_RE = re.compile(_PNUM + _MARKS + r"\s+(Life|Mana)", re.I)
_RECOVERS_RE = re.compile(
    r"((?:" + _PNUM + _MARKS + r"\s+(?:Life|Mana)(?:\s+and\s+)?){1,2})"
    r"(?:\s+over\s+" + _PNUM + _MARKS + r"\s+Seconds?)?", re.I)
DAMAGE_TYPES = ("physical", "fire", "cold", "lightning", "chaos", "elemental")
# property name -> ParsedItem field ("Evasion": Path of Building's name)
_FACT_KEYS = {"armour": "armour", "evasion rating": "evasion", "evasion": "evasion",
              "energy shield": "energy_shield", "spirit": "spirit",
              "attacks per second": "attacks_per_second"}
# Printed properties that are known and are no unread part of the item; any
# other property of plain gear is reported (a new defence, say). A granted
# skill is known but never scored: a caller reads properties["Grants Skill"].
_KNOWN_KEYS = frozenset((
    "critical hit chance", "critical strike chance", "reload time", "block chance",
    "chance to block", "weapon range", "grants skill", "radius", "limited to", "stack size",
    "charm slots", "requires class", "area level", "item quantity", "item rarity",
    "monster effectiveness", "monster level", "monster rarity", "monster pack size",
    "magic monsters", "rare monsters",
    "pack size", "revives available", "waystone tier", "waystone drop chance"))
# help sentences the game prints under an item, and flavour text (quoted, or
# trailing off): the only sentences of a plain item that are not reported
HELP_RE = re.compile(
    r"(?:Right click to |Can be used in |Can only be equipped if |Can only hold charges "
    r"|Used automatically when |Place (?:into|in) |Take this item to |Refill at )")
MAX_FACT = 10 ** 6  # a printed number over this is no item's number
MAX_UNREAD, MAX_UNREAD_TEXT = 20, 200
PLAIN_RARITIES = ("NORMAL", "MAGIC", "RARE")  # their lines hold no flavour text
# the advanced text ends a line that never scales with " EM-DASH Unscalable
# Value"; any one to three signs pass as the dash (no public paste kept it)
_UNSCALABLE_RE = re.compile(r"(?<=\S) [^\w\s]{1,3} Unscalable Value$", re.I)
# a named option and its range: "Legacy of Topaz(Amethyst-Topaz)"
_WORD_RANGE_RE = re.compile(r"(?<=[A-Za-z])\([A-Z][A-Za-z' ]{0,40}-[A-Z][A-Za-z' ]{0,40}\)")


def _places(text):
    return len(text.split(".", 1)[1]) if "." in text else 0


def resolve_range(lo, hi, at=DEFAULT_RANGE):
    """The roll at fraction `at` (clamped to 0..1) of the range lo..hi (number
    strings), rounded half away from zero to the endpoints' decimal places,
    as a plain number string ("50", "1.5", "-15")."""
    try:
        a, b = Decimal(lo), Decimal(hi)
        f = min(Decimal(1), max(Decimal(0), Decimal(str(at))))
    except (InvalidOperation, ValueError):
        return lo
    if not (a.is_finite() and b.is_finite() and f.is_finite()):
        return lo
    places = max(_places(lo), _places(hi))
    try:  # AUDIT pass 2 (P2-I1): past the 28-digit context quantize raises
        v = (a + (b - a) * f).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ArithmeticError):
        return lo
    if v == 0:
        v = abs(v)
    return format(v, "f")


def strip_rolls(text, at=DEFAULT_RANGE):
    """Mod text without roll ranges; bare ranges become their roll at `at`."""
    if "(" not in text:
        return text
    text = _ROLL_RE.sub("", text)
    return _BARE_RANGE_RE.sub(lambda m: resolve_range(m.group(1), m.group(2), at), text)


def _range_of(prefix):
    m = _POB_RANGE_RE.search(prefix or "")
    if not m:
        return DEFAULT_RANGE
    try:
        return float(m.group(1))
    except ValueError:
        return DEFAULT_RANGE


def _number(text):
    try:
        v = float(text)
    except (TypeError, ValueError):
        return None
    if v != v or v in (float("inf"), float("-inf")):
        return None  # MATH-NUM: a 400-digit roll is no number (JSON-safe)
    return int(v) if v.is_integer() else v


@dataclass
class Mod:
    text: str  # the stat line with tags and roll ranges removed
    section: str = "explicit"  # implicit | explicit | rune | enchant | crafted | ...
    kind: str = None  # prefix | suffix | None (advanced header only)
    name: str = None  # affix name from the advanced header
    tier: int = None
    values: tuple = ()  # rolled numbers, in order
    # MATH-POTENTIAL: per value, its roll range (lo, hi) from the item text
    # ("+90(80-99)", PoB "+(40-60)"), or None for a fixed number; () when
    # the line could not be aligned with `values`
    ranges: tuple = ()

    def to_dict(self):
        return {"text": self.text, "section": self.section, "kind": self.kind,
                "name": self.name, "tier": self.tier, "values": list(self.values),
                "ranges": [list(r) if r else None for r in self.ranges]}


@dataclass
class ParsedItem:
    is_item: bool = False
    item_class: str = None
    rarity: str = None
    name: str = None
    base: str = None
    item_level: int = None
    quality: int = None
    requirements: dict = field(default_factory=dict)
    sockets: str = None
    rune_sockets: int = 0
    properties: dict = field(default_factory=dict)
    mods: list = field(default_factory=list)
    flags: dict = field(default_factory=dict)
    note: str = None
    advanced: bool = False
    warnings: list = field(default_factory=list)
    # MATH-MAGIC-BASE: how `base` was found (theorycraft.basetypes); None
    # when the item text names the base itself (normal / rare / unique)
    base_source: str = None
    # PARSE: "Superior" / "Exceptional" when the name line carried it
    base_prefix: str = None
    # PARSE: the printed facts; None / () when the text prints none or the
    # line did not parse (then it is in `unread`)
    unmet: tuple = ()  # of "level" / "str" / "dex" / "int": marked "(unmet)"
    damage: tuple = ()  # {"type": DAMAGE_TYPES, "min", "max"}; all or nothing
    damage_unread: bool = False  # a damage line did not parse
    attacks_per_second: float = None
    armour: float = None
    evasion: float = None
    energy_shield: float = None
    spirit: float = None
    flask_recovery: dict = None  # {"life" and / or "mana", "seconds" if printed}
    unread: list = field(default_factory=list)  # {"kind", "text"}

    @property
    def identified(self):
        return not self.flags.get("unidentified")

    @property
    def cannot_use(self):
        """The game's own "You cannot use this item" line was there."""
        return bool(self.flags.get("cannot_use"))

    @property
    def required_level(self):
        return self.requirements.get("level")

    def note_unread(self, kind, text):
        if len(self.unread) < MAX_UNREAD:
            self.unread.append({"kind": kind, "text": text[:MAX_UNREAD_TEXT]})

    @property
    def display_name(self):
        if self.rarity == MAGIC and self.name:
            return self.name  # the magic name line already holds the base
        return " ".join(x for x in (self.name, self.base_prefix, self.base) if x) or None

    def to_dict(self):
        return {"is_item": self.is_item, "item_class": self.item_class,
                "rarity": self.rarity, "name": self.name, "base": self.base,
                "item_level": self.item_level, "quality": self.quality,
                "requirements": dict(self.requirements), "sockets": self.sockets,
                "rune_sockets": self.rune_sockets, "properties": dict(self.properties),
                "mods": [m.to_dict() for m in self.mods], "flags": dict(self.flags),
                "note": self.note, "advanced": self.advanced,
                "base_source": self.base_source, "warnings": list(self.warnings),
                "base_prefix": self.base_prefix, "identified": self.identified,
                "cannot_use": self.cannot_use, "required_level": self.required_level,
                "unmet": list(self.unmet), "damage": [dict(d) for d in self.damage],
                "damage_unread": self.damage_unread,
                "attacks_per_second": self.attacks_per_second, "armour": self.armour,
                "evasion": self.evasion, "energy_shield": self.energy_shield,
                "spirit": self.spirit,
                "flask_recovery": dict(self.flask_recovery) if self.flask_recovery else None,
                "unread": [dict(u) for u in self.unread]}


def looks_like_item(text):
    """Cheap shape check for a clipboard string (no parse)."""
    if not isinstance(text, str):
        return False
    head = text.lstrip(BOM + " \t\r\n")[:64].lower()
    return head.startswith("item class:") or head.startswith("rarity:")


def _lines(text):
    text = text.replace(BOM, "").replace("\r\n", "\n").replace("\r", "\n")
    return [ln.strip() for ln in text.split("\n")]


def _sections(lines):
    out, cur = [], []
    for ln in lines:
        if ln == SEPARATOR:
            if cur:
                out.append(cur)
            cur = []
        elif ln:
            cur.append(ln)
    if cur:
        out.append(cur)
    return out


def _header(item, section):
    """Item Class / Rarity / name lines. Returns the leftover lines."""
    rest = list(section)
    while rest:
        low = rest[0].lower()
        if low.startswith("item class:"):
            item.item_class = rest.pop(0).split(":", 1)[1].strip() or None
        elif low.startswith("rarity:"):
            item.rarity = rest.pop(0).split(":", 1)[1].strip().upper() or None
        elif low.startswith(CANNOT_USE):
            rest.pop(0)
            item.flags["cannot_use"] = True
        else:
            break
    want = 2 if item.rarity in TWO_NAME_RARITIES else 1
    names = []
    while rest and len(names) < want and not _is_marker(rest[0]):
        names.append(rest.pop(0))
    if len(names) == 2:
        item.name, item.base = names
    elif names:
        item.base = names[0]
        if rest and rest[0] == BASE_LINE:
            rest.pop(0)
            item.base_source = basetypes.STORED
    return rest


def _is_marker(line):
    """A line that cannot be a name line (property, tag, status, PoB key)."""
    return bool(_PROP_RE.match(line)) or line.lower() in STATUS_LINES or line.startswith("{")


def _parse_header(text):
    """(type words, name, tier, tags) from an advanced `{ ... }` body."""
    text = " ".join(text.split())  # the split below is quadratic on a blank run
    parts = [p.strip() for p in re.split(r"\s+" + EM_DASH + r"\s+|\s+-\s+", text)]
    first = parts[0] if parts else ""
    tier_m = _TIER_RE.search(first)
    name_m = re.search(r'"([^"]*)"', first)
    words = re.sub(r'"[^"]*"|\((?:Tier|Rank):\s*\d+\)', "", first).strip().lower()
    kind = "prefix" if "prefix" in words else "suffix" if "suffix" in words else None
    section = "explicit"
    for word, sec in (("implicit", "implicit"), ("enhancement", "enchant"),
                      ("crafted", "crafted"), ("fractured", "fractured"),
                      ("desecrated", "desecrated"), ("rune", "rune")):
        if word in words:
            section = sec
            break
    return {"kind": kind, "name": name_m.group(1) if name_m else None,
            "tier": _first_int(tier_m.group(1)) if tier_m else None, "section": section}


def _mod(line, header, implicit_left, at=DEFAULT_RANGE):
    """A Mod from a stat line, or None when it is not one."""
    # the suffix can stand before or after a "(tag)"
    line = _UNSCALABLE_RE.sub("", line)
    tag_m = _TAG_RE.search(line)
    section = None
    if tag_m:
        section = tag_m.group(1).lower().replace(" ", "_")
        line = _UNSCALABLE_RE.sub("", line[:tag_m.start()].rstrip())
    rolled = strip_rolls(line, at)
    if "(" in rolled:
        rolled = _WORD_RANGE_RE.sub("", rolled)
    values = tuple(n for n in (_number(v) for v in _NUM_RE.findall(rolled)) if n is not None)
    text = re.sub(r"\s{2,}", " ", rolled).strip()
    if not text:
        return None
    if section is None:
        if header is not None:
            section = header["section"]
        elif implicit_left:
            section = "implicit"
        else:
            section = "explicit"
    ranges = roll_ranges(line)
    if len(ranges) != len(values):
        ranges = ()
    return Mod(text=text, section=section,
               kind=header["kind"] if header else None,
               name=header["name"] if header else None,
               tier=header["tier"] if header else None, values=values, ranges=ranges)


# MATH-POTENTIAL: one token per number of strip_rolls(line), in order: a
# rolled number with its range, a bare range, or a fixed number
_TOKEN_RE = re.compile(r"(?<=\d)\((" + _NUM + r")-(" + _NUM + r")\)"
                       r"|(?<![\d)])\((" + _NUM + r")-(" + _NUM + r")\)"
                       r"|(" + _NUM + r")")


def roll_ranges(line):
    """Per number of the rolled line, (lo, hi) as numbers or None; a range
    right after a number belongs to that number."""
    out = []
    last_kept = False  # the previous number made it into `values`
    for m in _TOKEN_RE.finditer(line or ""):
        if m.group(1) is not None:
            lo, hi = _number(m.group(1)), _number(m.group(2))
            if out and last_kept:
                out[-1] = (lo, hi) if lo is not None and hi is not None else None
        elif m.group(3) is not None:
            lo, hi = _number(m.group(3)), _number(m.group(4))
            out.append((lo, hi) if lo is not None and hi is not None else None)
            last_kept = True
        else:
            last_kept = _number(m.group(5)) is not None
            if last_kept:
                out.append(None)
    return tuple(out)


# tags of lines that stand on their own, never a second line of a modifier
_OWN_TAGS = ("rune", "added rune", "enchant")


def _body(item, lines, state):
    """Classify the lines of one non-header section."""
    header = None
    in_reqs = False
    reminder_ends = None  # _reminder_ends(lines), once a line needs it
    reminder_end = 0  # the lines before this one belong to a reminder text
    section_has_mods = False
    for at_line, raw in enumerate(lines):
        line = raw
        if at_line < reminder_end:
            continue
        adv = _ADV_HEADER_RE.match(line)
        if adv:
            item.advanced = True
            header = _parse_header(adv.group(1))
            continue
        pob = _POB_PREFIX_RE.match(line)
        at = _range_of(pob.group(0)) if pob else DEFAULT_RANGE
        line = _POB_PREFIX_RE.sub("", line).strip()
        if not line:
            continue
        low = line.lower()
        if line.startswith("(") and line.count("(") > line.count(")"):
            if reminder_ends is None:
                reminder_ends = _reminder_ends(lines)
            reminder_end = reminder_ends.get(at_line, 0)
            if not reminder_end:  # never closed: the next lines still count
                _unread_line(item, line)
            continue
        if line.startswith("(") and line.endswith(")"):
            continue  # reminder text
        if low.startswith(CANNOT_USE):
            item.flags["cannot_use"] = True
            continue
        if line.endswith(".") and header is None and not _has_tag(line):
            # flavour, help or description text: mods carry no full stop
            _unread_line(item, line)
            continue
        flask = _FLASK_PROP_RE.match(line)
        if flask and not any(c.isdigit() for c in flask.group(2)):
            flask = None
        if flask and any(k in (item.item_class or "").lower() for k in ("flask", "charm")):
            item.properties[flask.group(1)] = flask.group(2).strip()
            if flask.group(1) == "Recovers":
                _recovers(item, line, flask.group(2).strip())
            continue
        if low in STATUS_LINES:
            item.flags[STATUS_LINES[low]] = True
            continue
        if low.startswith("unidentified"):
            item.flags["unidentified"] = True
            continue
        if low == "requirements:":
            in_reqs = True
            continue
        prop = _PROP_RE.match(line)
        if prop and not _has_tag(line):
            key, value = prop.group(1).strip(), prop.group(2).strip()
            klow = key.lower()
            if in_reqs and klow in ("level", "str", "dex", "int"):
                item.requirements[klow] = _first_int(value)
                if UNMET in value.lower():
                    item.unmet += (klow,)
            elif klow == "requires" and item.rarity == "GEM" and not _NUM_RE.search(value):
                item.properties[key] = value  # "Requires: Bow", no character fact
            elif klow == "requires":
                _requires(item, value)
            elif klow == "item level":
                item.item_level = _first_int(value)
            elif klow == "quality" or klow.startswith("quality ("):
                item.quality = _first_int(value)
                if klow != "quality":  # which modifiers a catalyst scales
                    item.properties[key] = value
                if item.quality is None:
                    item.note_unread("quality", line)
            elif klow == "sockets":
                item.sockets = value
                item.rune_sockets = sum(1 for c in value.upper() if c == "S")
            elif klow == "note":
                item.note = value
            elif klow == "implicits":
                state["implicits"] = _first_int(value) or 0
            elif klow == "levelreq":
                item.requirements["level"] = _first_int(value)
            else:
                item.properties[key] = value
                _fact(item, klow, value, line)
            continue
        mod = None
        if header is not None or _NUM_RE.search(line) or section_has_mods \
                or _TAG_RE.search(line) or state.get("implicits"):
            tag_m = _TAG_RE.search(line)
            if header is not None and tag_m and section_has_mods \
                    and tag_m.group(1).lower() in _OWN_TAGS:
                header = None  # a rune or enchant line is never a second line
            # a modifier can print several lines: its header holds until the
            # next header or the end of the section
            mod = _mod(line, header, state.get("implicits", 0) > 0, at)
        if mod is None:
            _unread_line(item, line)
            continue  # flavour or help text
        if state.get("implicits", 0) > 0 and not _TAG_RE.search(raw):
            state["implicits"] -= 1
        section_has_mods = True
        item.mods.append(mod)


def _unread_line(item, line):
    """Report a dropped line, but no known help or flavour text and nothing
    of a unique: its flavour has no mark that tells it from an effect."""
    if item.rarity in PLAIN_RARITIES and not (
            HELP_RE.match(line) or line.startswith('"') or line.endswith("...")):
        item.note_unread("line", line)


def _reminder_ends(lines):
    """{index of a line: the index after the line that closes its bracket};
    a line whose bracket stays open up to the next header or the section's
    end is not in it. One pass: a clipboard text can be 64 KB of "("."""
    ends, still_open, depth = {}, [], 0
    for i, line in enumerate(lines):
        if _ADV_HEADER_RE.match(line):
            still_open = []
            continue
        still_open.append((i, depth))
        depth += line.count("(") - line.count(")")
        while still_open and depth <= still_open[-1][1]:
            ends[still_open.pop()[0]] = i + 1
    return ends


def is_property(line):
    """True when a body line reads as "Name: value"."""
    return bool(_PROP_RE.match(line)) and not _has_tag(line)


def _has_tag(line):
    """A tagged stat line is a mod even when it has a `Key: value` shape."""
    return bool(_TAG_RE.search(line))


def _first_int(text):
    m = re.search(r"\d+", text or "")
    # int() refuses a text of thousands of digits
    return int(m.group(0)) if m and len(m.group(0)) <= 9 else None


def _printed(text):
    """A printed number ("1,012", "1.68"), or None when it is none."""
    n = _number(text.replace(",", ""))
    return n if n is not None and n <= MAX_FACT else None


def _attributes(part):
    """[(key, number, unmet)] of "62 Str" / "Str 62", one or several with
    only spaces between them; [] when any of it does not parse."""
    out, pos = [], 0
    while pos < len(part):
        m = _REQ_ATTR_RE.match(part, pos)
        name, num = (m.group(3), m.group(1)) if m else (None, None)
        if m is None:
            m = _REQ_NAMED_RE.match(part, pos)
            name, num = (m.group(1), m.group(2)) if m else (None, None)
        n = _printed(num) if m else None
        if n is None or (m.end() < len(part) and not part[m.end()].isspace()):
            return []
        out.append((name[:3].lower(), n, UNMET in m.group(0).lower()))
        pos = m.end()
        while pos < len(part) and part[pos].isspace():
            pos += 1
    return out


def _requires(item, value):
    """"Level 72, 149 (unmet) Str", also "Level 40,62 Str" and "Level 40
    Str 62": every part is a fact or is unread."""
    got = []
    first = _REQ_FIRST_RE.match(value)
    if first:
        got.append(("level", int(first.group(1)), UNMET in first.group(2).lower()))
        value = value[first.end():]
    # a comma before three digits groups thousands ("1,012 Str")
    for part in re.split(r",\s+|,(?!\d{3}(?!\d))", value) if value else ():
        attrs = _attributes(part)
        if not attrs:
            item.note_unread("requirement", part)
        got += attrs
    for key, n, unmet in got:
        item.requirements[key] = n
        if unmet and key not in item.unmet:
            item.unmet += (key,)


def _fact(item, key, value, line):
    """Read a printed number property into its field (else `unread`)."""
    name = _FACT_KEYS.get(key)
    if name is not None:
        m = _FACT_RE.fullmatch(value)
        n = _printed(m.group(1)) if m else None
        setattr(item, name, n)
        if n is None:
            item.note_unread(name, line)
    elif key.endswith(" damage") and item.rarity != "GEM":
        _damage(item, key[:-len(" damage")], value, line)
    elif item.item_class and key not in _KNOWN_KEYS:
        # Path of Building's texts name no item class; their keys are its own
        _unread_line(item, line)


def _damage(item, kind, value, line):
    """The ranges of one damage line. One bad line leaves no damage at all,
    so nobody sums half a weapon."""
    parts = []
    for part in re.split(r",\s+", value):
        m = _DAMAGE_RE.fullmatch(part)
        dtype = ((m.group(4) or kind) if m else kind).lower()
        lo, hi = (_printed(m.group(1)), _printed(m.group(2))) if m else (None, None)
        if lo is None or hi is None or lo > hi or dtype not in DAMAGE_TYPES:
            item.note_unread("damage", line)
            item.damage, item.damage_unread = (), True
            return
        parts.append({"type": dtype, "min": lo, "max": hi})
    if not item.damage_unread:
        item.damage += tuple(parts)


def _recovers(item, line, value):
    """A flask's "Recovers 155 (augmented) Mana over 3 Seconds"."""
    m = _RECOVERS_RE.fullmatch(value)
    got = {k.lower(): _printed(n) for n, _marks, k in _RECOVER_RE.findall(m.group(1))} if m else {}
    if m and m.group(4) is not None:
        got["seconds"] = _printed(m.group(4))
    if not got or None in got.values():
        item.note_unread("recovery", line)
        return
    item.flask_recovery = dict(item.flask_recovery or {}, **got)


# MATH-MAGIC-BASE: the snapshot base list provider ({lower: name} or None),
# set by the core when the build-time snapshot cache exists
_base_names = None


def set_base_names(provider):
    """Register a callable returning the snapshot base list (or None)."""
    global _base_names
    _base_names = provider


def _names():
    if not callable(_base_names):
        return None
    try:
        return _base_names() or None
    except Exception:  # noqa: BLE001 - a bad cache file never breaks a parse
        return None


def _magic_base(item, names):
    """A magic item's name line becomes `name`; `base` is its true base."""
    if item.rarity != MAGIC or not item.base or item.name or item.flags.get("unidentified"):
        return
    line = item.base
    names = _names() if names is None else names
    if item.base_source == basetypes.STORED:  # nothing to strip; the list may know better
        base, source = basetypes.from_names(line, names), basetypes.SNAPSHOT
    else:
        base, source = basetypes.magic_base(line, item.mods, names)
    if base and base != line:
        item.name, item.base, item.base_source = line, base, source


def _quality_word(item, names):
    """A white or unidentified item's one name line can start with
    "Superior" (quality) or "Exceptional": no part of the base type."""
    if item.base_source or item.name or not item.base or not (item.rarity == "NORMAL" or not item.identified):
        return
    item.base, item.base_prefix = basetypes.strip_quality_word(
        item.base, _names() if names is None else names)


def parse(text, names=None):
    """A ParsedItem from item text. Never raises on content. `names`: the
    snapshot base list for MATH-MAGIC-BASE (default: the registered one)."""
    item = ParsedItem()
    if not isinstance(text, str) or not text.strip():
        item.warnings.append("empty")
        return item
    if len(text) > MAX_TEXT:
        item.warnings.append("too large")
        return item
    sections = _sections(_lines(text))
    if not sections or not looks_like_item(sections[0][0]):
        # LANG-GUARD: the same wording as the non-English client notice
        item.warnings.append("not an English PoE item text (no Item Class / Rarity line). "
                             + langguard.ITEM_HINT)
        return item
    item.is_item = True
    leftover = _header(item, sections[0])
    if item.cannot_use and item.base is None and not leftover and len(sections) > 1:
        # the "You cannot use this item" line can close its own section; the
        # names then open the next one
        leftover = _header(item, sections.pop(1))
    state = {}
    if leftover:
        _body(item, leftover, state)
    for sec in sections[1:]:
        _body(item, sec, state)
    if item.base is None:
        item.warnings.append("no base type line")
    _magic_base(item, names)
    _quality_word(item, names)
    return item
