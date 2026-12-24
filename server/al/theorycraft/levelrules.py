"""TC-CAMPAIGN-KEEP (decision 0057): keep or vendor with no build loaded.

AshLight's own levelling rule table, `server/al/data/level_rules.json`:
one family per item class with presence checks (any roll of a listed line
keeps the item), and level bands, each with thresholds for life, each
resistance and boots movement speed, plus a count-of-N rule ("need"). The
conditions are plain JSON data read by this module, never evaluated as
code. "vendor" is the rare answer (0057 amendment 2026-12-24): only for
VENDOR_SLOTS and VENDOR_RARITIES, with no check met, no "notable" line and
no line left unread; those two sets are code, so no table edit widens them.
Everything else that is not "keep" is "cant_tell". The table is hot
reloaded (decision 0042): one stat per core tick; a malformed edit keeps
the last good table and shows a Checks note; a removed file reads as no
table (the item check then gives no keep part).

Inputs are the item text of the one item-check press (already parsed by
the caller) and the player level from the opted-in Client.txt tail. Nothing
here reads the clipboard, the screen or the game, or sends anything
anywhere.
"""

import json
import re
from pathlib import Path

from .. import hotreload

PATH = Path(__file__).resolve().parent.parent / "data" / "level_rules.json"
MAX_BYTES = 256 * 1024
SCHEMA = 2
MIN_LEVEL, MAX_LEVEL = 1, 100
MAX_BANDS = 32
MAX_CHECKS = 12
MAX_STATS = 24
MAX_FAMILIES = 16
MAX_CLASSES = 48
LABEL_MAX = 16  # "Keep - <label>" fits 26
NOTABLE_LABEL_MAX = 13  # "Can't tell - <label>" fits 26
VENDOR_SLOTS = frozenset(("Helmet", "Body Armour", "Gloves", "Boots", "Belt"))
VENDOR_RARITIES = frozenset(("NORMAL", "MAGIC", "RARE"))
TEXT_MAX = 200
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ID = re.compile(r"^[a-z][a-z0-9_]{0,23}$")


def _is_level(v):
    return isinstance(v, int) and not isinstance(v, bool) and MIN_LEVEL <= v <= MAX_LEVEL


def _is_num(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and v == v and 0 < v < 1e6)


def _text(v, limit=TEXT_MAX):
    return isinstance(v, str) and v.strip() != "" and v.isascii() and len(v) <= limit


def _named(entry, where, label_max=LABEL_MAX):
    """The parts every check has: id, label, src and checked."""
    if not isinstance(entry, dict):
        raise ValueError(f"{where} is not an object")
    if not (isinstance(entry.get("id"), str) and _ID.match(entry["id"])):
        raise ValueError(f"{where} has no valid id")
    if not _text(entry.get("label"), label_max):
        raise ValueError(f"{where} has no short label")
    if not _text(entry.get("src")):
        raise ValueError(f"{where} has no src")
    if not (isinstance(entry.get("checked"), str) and _DATE.match(entry["checked"])):
        raise ValueError(f"{where} has no checked date")


def _texts(value, limit=MAX_STATS):
    return (isinstance(value, list) and 0 < len(value) <= limit
            and all(_text(v) for v in value))


def _presence(entry, where, label_max=LABEL_MAX):
    """A check met by any roll: a stat key in `stats` or holding a `has`."""
    _named(entry, where, label_max)
    if not any(k in entry for k in ("stats", "has")):
        raise ValueError(f"{where} has no lines")
    for k in ("stats", "has"):
        if k in entry and not _texts(entry[k]):
            raise ValueError(f"{where} {k} is not a list of lines")
    return {"id": entry["id"], "label": entry["label"],
            "stats": [" ".join(s.split()).lower() for s in entry.get("stats", ())],
            "has": [s.lower() for s in entry.get("has", ())],
            "src": entry["src"], "checked": entry["checked"]}


def _families(rows):
    if not (isinstance(rows, list) and 0 < len(rows) <= MAX_FAMILIES):
        raise ValueError("families is not a list")
    out, seen = [], set()
    for i, fam in enumerate(rows, 1):
        where = f"family {i}"
        if not isinstance(fam, dict):
            raise ValueError(f"{where} is not an object")
        if not (isinstance(fam.get("id"), str) and _ID.match(fam["id"])):
            raise ValueError(f"{where} has no valid id")
        if not _texts(fam.get("classes"), MAX_CLASSES):
            raise ValueError(f"{where} has no classes")
        if not isinstance(fam.get("bands"), bool):
            raise ValueError(f"{where} bands is not true or false")
        checks = fam.get("checks")
        if not (isinstance(checks, list) and len(checks) <= MAX_CHECKS
                and (checks or fam["bands"])):
            raise ValueError(f"{where} has no checks")
        classes = [_class_key(c) for c in fam["classes"]]
        if len(set(classes)) != len(classes) or seen & set(classes):
            raise ValueError(f"{where} repeats an item class")
        seen.update(classes)
        out.append({"id": fam["id"], "classes": classes, "bands": fam["bands"],
                    "checks": [_presence(c, f"{where} check {j}")
                               for j, c in enumerate(checks, 1)]})
    return out


def _class_key(item_class):
    return " ".join(item_class.split()).lower() if isinstance(item_class, str) else ""


def _check(entry, where):
    _named(entry, where)
    if not _is_num(entry.get("min")):
        raise ValueError(f"{where} has no positive min")
    stats = entry.get("stats")
    if not _texts(stats):
        raise ValueError(f"{where} has no stats list")
    if "must" in entry and not isinstance(entry["must"], bool):
        raise ValueError(f"{where} must is not true or false")
    slots = entry.get("slots")
    if slots is not None and not (isinstance(slots, list) and slots
                                  and all(_text(s, 32) for s in slots)):
        raise ValueError(f"{where} slots is not a list of slot names")
    return {"id": entry["id"], "label": entry["label"], "min": entry["min"],
            "stats": [" ".join(s.split()).lower() for s in stats],
            "must": entry.get("must") is True,
            "slots": list(slots) if slots is not None else None,
            "src": entry["src"], "checked": entry["checked"]}


def validate(doc):
    """The cleaned table, or ValueError naming the first problem. Bands
    must cover levels 1 to 100 in order, with no gap or overlap."""
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        raise ValueError(f"schema is not {SCHEMA}")
    families = _families(doc.get("families"))
    notable = doc.get("notable")
    if not (isinstance(notable, list) and 0 < len(notable) <= MAX_CHECKS):
        raise ValueError("notable is not a list of checks")
    notable = [_presence(c, f"notable {j}", NOTABLE_LABEL_MAX)
               for j, c in enumerate(notable, 1)]
    bands = doc.get("bands")
    if not (isinstance(bands, list) and 0 < len(bands) <= MAX_BANDS):
        raise ValueError("bands is not a list")
    out, expect = [], MIN_LEVEL
    for i, band in enumerate(bands, 1):
        where = f"band {i}"
        if not isinstance(band, dict):
            raise ValueError(f"{where} is not an object")
        lo, hi = band.get("min_level"), band.get("max_level")
        if not (_is_level(lo) and _is_level(hi) and lo <= hi):
            raise ValueError(f"{where} has no valid level range")
        if lo != expect:
            raise ValueError(f"{where} does not start at level {expect}")
        expect = hi + 1
        checks = band.get("checks")
        if not (isinstance(checks, list) and 0 < len(checks) <= MAX_CHECKS):
            raise ValueError(f"{where} has no checks")
        cleaned = [_check(c, f"{where} check {j}") for j, c in enumerate(checks, 1)]
        if len({c["id"] for c in cleaned}) != len(cleaned):
            raise ValueError(f"{where} repeats a check id")
        need = band.get("need")
        if not (isinstance(need, int) and not isinstance(need, bool)
                and 1 <= need <= len(cleaned)):
            raise ValueError(f"{where} need is not 1 to {len(cleaned)}")
        out.append({"min_level": lo, "max_level": hi, "need": need, "checks": cleaned})
    if expect != MAX_LEVEL + 1:
        raise ValueError(f"bands do not reach level {MAX_LEVEL}")
    return {"schema": SCHEMA, "families": families, "notable": notable, "bands": out}


def load(path=PATH):
    """The validated table of `path`; raises on any problem (Watched then
    keeps the last good copy)."""
    p = Path(path)
    if p.stat().st_size > MAX_BYTES:
        raise ValueError(f"larger than {MAX_BYTES} bytes")
    return validate(json.loads(p.read_text(encoding="ascii")))


def watch(path=PATH, registry=None):
    """A hot-reloaded table for `path` (registry None: the core's)."""
    return hotreload.Watched(path, load, name="Levelling rules", default=dict,
                             registry=registry)


_watch = watch(PATH)


def table():
    """The current tracked table ({} when the file is missing)."""
    return _watch.get()


def band_for(doc, level):
    """The band holding `level`, or None."""
    if not _is_level(level) or not isinstance(doc, dict):
        return None
    for band in doc.get("bands") or ():
        if band["min_level"] <= level <= band["max_level"]:
            return band
    return None


def stat_totals(stats):
    """{lowercased stat key: summed value} from evaluate.stats_of()."""
    out = {}
    for key, value in (stats or {}).items():
        if not (isinstance(key, str) and isinstance(value, (int, float))
                and not isinstance(value, bool) and value == value and abs(value) < 1e6):
            continue
        k = " ".join(key.split()).lower()
        out[k] = out.get(k, 0) + value
    return out


def family_for(doc, item_class):
    """The family of an item class, or None when the table has none."""
    key = _class_key(item_class)
    families = doc.get("families") if isinstance(doc, dict) else None
    return next((f for f in families or () if key in f["classes"]), None)


def _present(checks, totals):
    """The labels of the checks a line meets; a penalty (a value of 0 or
    less) meets none."""
    keys = [k for k, value in totals.items() if value > 0]
    return [c["label"] for c in checks
            if any(k in c["stats"] or any(h in k for h in c["has"]) for k in keys)]


def _count(band, slots, totals):
    """(checks counted for `slots`, rows met, rows of missed must checks)."""
    counted, met, missed = 0, [], []
    for check in band["checks"]:
        if check["slots"] is not None and not any(s in check["slots"] for s in slots):
            continue
        counted += 1
        have = sum(totals.get(k, 0) for k in check["stats"])
        if isinstance(have, float) and have.is_integer():
            have = int(have)
        row = {"id": check["id"], "label": check["label"], "min": check["min"],
               "have": round(have, 1) if isinstance(have, float) else have}
        if have >= check["min"]:
            met.append(row)
        elif check["must"]:
            missed.append(row)
    return counted, met, missed


def verdict(doc, level, item_class, slots, rarity, stats, own=None, unread=False):
    """The levelling answer for one identified, non-unique item, or None
    when the table has no family for its class. `stats`: {stat key: value};
    `own`: the same without the base type's implicit lines (default: `stats`),
    which alone meet a presence check, since every drop of a base has them;
    `unread`: a line of the item was not read. {"status": "keep" | "vendor"
    | "cant_tell" | "no_level", "level", "need", "of", "count" (0 of 0 with
    no band rule), "met", "missed_must" (missed only where the count is
    met), "found": presence labels, "notable": label or None, "unread"}."""
    family = family_for(doc, item_class)
    if family is None:
        return None
    totals = stat_totals(stats)
    found = _present(family["checks"], totals if own is None else stat_totals(own))
    band = band_for(doc, level) if family["bands"] else None
    counted, met, missed = _count(band, slots or (), totals) if band else (0, [], [])
    need = min(band["need"], counted) if counted else 0
    enough = counted > 0 and len(met) >= need
    notable = next(iter(_present(doc["notable"], totals)), None)
    if found or (enough and not missed):
        status = "keep"
    elif family["bands"] and band is None:
        status = "no_level"
    elif (counted and not met and notable is None and not unread
          and rarity in VENDOR_RARITIES and slots and set(slots) <= VENDOR_SLOTS):
        status = "vendor"
    else:
        status = "cant_tell"
    return {"status": status, "level": level, "need": need, "of": counted,
            "count": len(met), "met": met, "missed_must": missed if enough else [],
            "found": found, "notable": notable, "unread": bool(unread)}
