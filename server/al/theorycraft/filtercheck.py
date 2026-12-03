"""UTIL-FILTER-CHECK (research 0071 section 5, gap 5; decision 0033
amendment 2026-12-02): the
loot filter merge (decision 0033) also reads the player's bytes and reports,
by line number:

- BaseType names the cached base_items snapshot does not list (released
  bases only; `==` needs a whole name, any other form a part of one, as the
  game matches them),
- Class names that no class of the snapshot's bases can match (the
  snapshot names classes in the singular, "Body Armour"; the game's filter
  words are plural, "Body Armours", so both forms count),
- lines AshLight's filter grammar does not recognise: a word that is not a
  block, condition or action keyword of GGG's filter reference (research
  0025), a condition or action before any block, and the action shapes
  AshLight itself writes (SetFontSize 1-45, Set*Color 0-255 with an
  optional alpha, PlayEffect and MinimapIcon colour and shape words) when
  they are out of range.

Report only: the merged bytes never depend on the check, no player line is
changed. Bytes in, a small dict out, in memory: no path, no file, no log.
A name is echoed only when it is short plain words (letters, digits,
space ' , -), else only its line number shows. With no snapshot cached the
name checks are skipped and say so; the grammar check still runs.
"""

import json
import re

from ..text import filtercheck as words

HEADER = "X-AL-Filter-Check"
MAX_LIST = 12     # entries kept per kind; the counts keep the totals
MAX_NAME = 60
MAX_HEADER = 4096
_BOM = b"\xef\xbb\xbf"
_SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ',-]*")
_VALUES = re.compile(r'"([^"]*)"|(\S+)')
_OPS = ("==", "!=", "<=", ">=", "=", "<", ">", "!")

BLOCKS = frozenset(("Show", "Hide", "Minimal"))
# GGG's filter reference (pathofexile.com/item-filter/about, research 0025),
# PoE1 and PoE2 words: a keyword here is recognised; only AshLight's own
# action shapes below are checked past the keyword
CONDITIONS = frozenset((
    "AlternateQuality", "AnyEnchantment", "ArchnemesisMod", "AreaLevel", "BaseArmour",
    "BaseDefencePercentile", "BaseEnergyShield", "BaseEvasion", "BaseType", "BaseWard",
    "BlightedMap", "Class", "Corrupted", "CorruptedMods", "DropLevel", "ElderItem",
    "ElderMap", "EnchantmentPassiveNode", "EnchantmentPassiveNum", "FracturedItem",
    "GemLevel", "GemQualityType", "HasCruciblePassiveTree", "HasEaterOfWorldsImplicit",
    "HasEnchantment", "HasExplicitMod", "HasImplicitMod", "HasInfluence",
    "HasSearingExarchImplicit", "Height", "Identified", "ItemLevel", "LinkedSockets",
    "MapTier", "MemoryStrands", "Mirrored", "Quality", "Rarity", "Replica",
    "Scourged", "ShapedMap", "ShaperItem", "SocketGroup", "Sockets", "StackSize",
    "SynthesisedItem", "TransfiguredGem", "TwiceCorrupted", "UberBlightedMap",
    "UnidentifiedItemTier", "WaystoneTier", "Width", "ZanaMemory"))
ACTIONS = frozenset((
    "CustomAlertSound", "CustomAlertSoundOptional", "DisableDropSound",
    "DisableDropSoundIfAlertSound", "EnableDropSound", "EnableDropSoundIfAlertSound",
    "MinimapIcon", "PlayAlertSound", "PlayAlertSoundPositional", "PlayEffect",
    "SetBackgroundColor", "SetBorderColor", "SetFontSize", "SetTextColor", "Continue"))
COLOURS = frozenset(("Red", "Green", "Blue", "Brown", "White", "Yellow", "Cyan", "Grey",
                     "Orange", "Pink", "Purple"))
SHAPES = frozenset(("Circle", "Diamond", "Hexagon", "Square", "Star", "Triangle", "Cross",
                    "Moon", "Raindrop", "Kite", "Pentagon", "UpsideDownHouse"))

# the words live in server/al/text/filtercheck.py (copy sheet
# docs/design/copy/filtercheck.md); re-exported as the same objects
CLEAN, NOT_CACHED, LEAD, TAIL = words.CLEAN, words.NOT_CACHED, words.LEAD, words.TAIL


def _int_in(word, low, high):
    return word.isdigit() and low <= int(word) <= high


def _action_ok(key, args):
    """AshLight's own action shapes (lootfilter.py writes these); other
    actions are recognised by their keyword alone."""
    if key == "SetFontSize":
        return len(args) == 1 and _int_in(args[0], 1, 45)
    if key in ("SetBorderColor", "SetTextColor", "SetBackgroundColor"):
        return len(args) in (3, 4) and all(_int_in(a, 0, 255) for a in args)
    if key == "PlayEffect":
        return (len(args) in (1, 2) and (args[0] in COLOURS or args[0] == "None")
                and (len(args) == 1 or args[1] == "Temp"))
    if key == "MinimapIcon":
        if args == ["-1"]:
            return True
        return (len(args) == 3 and _int_in(args[0], 0, 2) and args[1] in COLOURS
                and args[2] in SHAPES)
    return True


def _strip_comment(line):
    """The line before a # that is outside quotes."""
    quoted = False
    for i, ch in enumerate(line):
        if ch == '"':
            quoted = not quoted
        elif ch == "#" and not quoted:
            return line[:i]
    return line


def _values(rest):
    """(operator or "", [values]) of a condition's text after its keyword;
    None when a quote is left open."""
    rest = rest.strip()
    op = ""
    for o in _OPS:
        if rest.startswith(o):
            op, rest = o, rest[len(o):].strip()
            break
    if rest.count('"') % 2:
        return None
    return op, [m.group(1) if m.group(1) is not None else m.group(2)
                for m in _VALUES.finditer(rest)]


def _class_forms(classes):
    """Every lower-case form a class can be matched by: the snapshot's
    singular words plus the plural the game's filter words use."""
    out = set()
    for c in classes or ():
        if not isinstance(c, str) or not c:
            continue
        out.add(c)
        out.add(c + "s")
        out.add(c + "es")
        if c.endswith("staff"):
            out.add(c[:-len("staff")] + "staves")
    return out


def _known(value, op, exact, blob):
    v = " ".join(value.split()).lower()
    if not v:
        return False
    if op == "==":
        return v in exact
    return v in blob


def _shown(name):
    name = " ".join(str(name).split())
    if len(name) <= MAX_NAME and _SAFE_NAME.fullmatch(name):
        return name
    return None


def check(data, base_names, classes):
    """The report for the player's filter bytes (BOM, CRLF and tabs
    allowed). base_names is basetypes' {lower name: name}, classes
    basetypes.classes_from_doc's set; either empty or None skips its
    check. Never raises on text; never changes anything."""
    if isinstance(data, (bytes, bytearray)):
        raw = bytes(data[len(_BOM):] if data.startswith(_BOM) else data)
        text = raw.decode("utf-8", "replace")
    else:
        text = str(data or "")
    names = {k for k in (base_names or {}) if isinstance(k, str)}
    forms = _class_forms(classes)
    name_blob = "\n" + "\n".join(sorted(names)) + "\n"
    class_blob = "\n" + "\n".join(sorted(forms)) + "\n"
    found = {"bases": [], "classes": [], "grammar": []}
    counts = {"bases": 0, "classes": 0, "grammar": 0}

    def add(kind, entry):
        counts[kind] += 1
        if len(found[kind]) < MAX_LIST:
            found[kind].append(entry)

    in_block = False
    for n, line in enumerate(text.split("\n"), 1):
        body = _strip_comment(line.rstrip("\r")).strip()
        if not body:
            continue
        key, _, rest = body.partition(" ")
        if "\t" in key:
            key, _, more = key.partition("\t")
            rest = more + " " + rest
        if key in BLOCKS:
            in_block = True
            continue
        if key == "Import":
            if not re.fullmatch(r'"[^"]+"( Optional)?', rest.strip()):
                add("grammar", n)
            continue
        if key not in CONDITIONS and key not in ACTIONS:
            add("grammar", n)
            continue
        if not in_block:
            add("grammar", n)
            continue
        if key in ACTIONS:
            if not _action_ok(key, rest.split()):
                add("grammar", n)
            continue
        if key not in ("BaseType", "Class"):
            if not rest.strip():
                add("grammar", n)
            continue
        parsed = _values(rest)
        if parsed is None or not parsed[1]:
            add("grammar", n)
            continue
        op, vals = parsed
        if key == "BaseType" and names:
            for v in vals:
                if not _known(v, op, names, name_blob):
                    add("bases", [n, _shown(v)])
        elif key == "Class" and forms:
            for v in vals:
                if not _known(v, op, forms, class_blob):
                    add("classes", [n, _shown(v)])
    checked = {"bases": bool(names), "classes": bool(forms)}
    report = {"bases": found["bases"], "classes": found["classes"],
              "grammar": found["grammar"], "counts": counts, "checked": checked}
    report["said"] = said(report)
    return report


def said(report):
    """The dashboard sentences for a report (server/al/text/filtercheck.py)."""
    return words.said(report, report["counts"], report["checked"])


def header(report):
    """The report as one compact ASCII JSON header value, under MAX_HEADER;
    the lists are shortened, never the counts, when it would not fit."""
    doc = dict(report)
    for _ in range(MAX_LIST + 1):
        value = json.dumps(doc, separators=(",", ":"), ensure_ascii=True)
        if len(value) <= MAX_HEADER:
            return value
        for kind in ("bases", "classes", "grammar"):
            doc[kind] = doc[kind][:max(0, len(doc[kind]) - 2)]
    doc["said"] = CLEAN if not any(report["counts"].values()) else LEAD + " " + TAIL
    return json.dumps(doc, separators=(",", ":"), ensure_ascii=True)[:MAX_HEADER]
