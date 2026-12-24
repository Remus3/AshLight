"""TC-WORN-STORE (decision 0052, ruling Q-26 (a)): the worn-gear baseline.

The player can file the last checked item as the item they wear in its
slot (the wiring is TC-WORN-WIRE; this module is storage only). The item
text comes from the one per-press read of decision 0003; this module never
reads the clipboard, the screen or the game log, and nothing leaves the
machine.

What is kept, per character and slot: the item class, the rarity, the
base type, the parsed mod lines (stat text with roll ranges removed, plus
its section) and the printed numbers of PRINTED (numbers only: damage
ranges, attacks per second, defences, Spirit, flask recovery, quality; an
older entry has none and still loads), and from the 2026-12-24 amendment
the fields of RECORDED: the status flags, the rune sockets, the other
property lines (a granted skill) and the lines the parser could not read.
A RECORDED field an entry lacks is unknown, never "none"
(Baseline.complete, Baseline.compared). Never the item name and never the
raw item text; a magic item whose base the parser could not tell apart from
its full name line keeps no base at all.

Bounded like the run history (decision 0036): at most MAX_SLOTS slots per
character (only model.SLOTS names), MAX_CHARACTERS characters (the one
filed to least recently is dropped first), MAX_MODS mod lines of at most
MAX_TEXT characters each; a file over MAX_BYTES reads as empty. One file,
FILE_NAME under the core's runtime dir (ops/runtime, gitignored), written
atomically with one `.bak` of its last good copy (jsonfile, F-014); clear()
empties it and removes the .bak (Clear run history).

A damaged file (and no good .bak) reads as an empty set and is left as it
is on disk: only the next wear() writes the file again.

Slot choice for items with more than one slot (rings, charms, one-hand
weapons of a dual wielder): an explicit slot wins; else the slot the last
item check of this character compared against, when that check's mod
lines match the item being filed; else a slot that already holds the same
mod lines; else an empty slot; else the one filed to longest ago.

`Baseline` answers equipped(slot) from the worn item first and the PoB
plan second, so the item check can compare without a build.
"""

import copy
import hashlib
import threading
from decimal import Decimal
from pathlib import Path

from .. import jsonfile, paths
from . import basetypes, model
from . import item as item_parser

FILE_NAME = "worn_gear.json"
SCHEMA = 1
MAX_SLOTS = 16  # per character; model.SLOTS names 15 today
MAX_CHARACTERS = 12
MAX_MODS = 40
MAX_TEXT = 200  # one mod line
MAX_NAME = 64  # one character name, as run history (decision 0036)
MAX_FIELD = 64  # item class, rarity, base
MAX_BYTES = 1024 * 1024
NO_CHARACTER = ""  # wears made before the log names anyone

# the ParsedItem number fields an entry keeps under "printed", with the line
# item_text() prints each as; then "damage" and "flask_recovery"
PRINTED = (("quality", "Quality: +%s%%"), ("attacks_per_second", "Attacks per Second: %s"),
           ("armour", "Armour: %s"), ("evasion", "Evasion Rating: %s"),
           ("energy_shield", "Energy Shield: %s"), ("spirit", "Spirit: %s"))
HANDS = ("Weapon 1", "Weapon 2")
RECOVERY = ("life", "mana", "seconds")
MAX_RANGES = 12  # damage ranges of one weapon

# what every entry records since the 2026-12-24 amendment, "none" included:
# "state": the FLAGS that are on; "runes": the number of rune sockets;
# "props": {name: value} of the properties "printed" does not hold;
# "lines": the lines the parser could not read
RECORDED = ("state", "runes", "props", "lines")
FLAGS = (("corrupted", "Corrupted"), ("twice_corrupted", "Twice Corrupted"),
         ("mirrored", "Mirrored"), ("sanctified", "Sanctified"),
         ("unmodifiable", "Unmodifiable"))
GRANTS = "Grants Skill"
MAX_RUNES = 12
MAX_PROPS = 20
# properties "printed" holds, and the flask lines
_PRINTED_KEYS = frozenset(("armour", "evasion rating", "evasion", "energy shield", "spirit",
                           "attacks per second", "recovers", "consumes", "currently has",
                           "lasts"))
# unread kinds that are no part of what the item does (a requirement), or
# that "printed" handles (a flask's recovery)
_NOT_KEPT = ("requirement", "recovery")

# the name line of a rebuilt rare or unique: Path of Building takes the base
# from the line after it, and refuses the item when there is only one line
NAME_LINE = "Worn item"

SOURCE_WORN = "worn"
SOURCE_PLAN = "plan"

_EXPLICIT = "explicit"
# the parser's sections that come back from a "(<tag>)" suffix
_TAGGED = {t.replace(" ", "_"): t for t in item_parser.MOD_TAGS}
# an advanced-mode header that marks the next line as an explicit mod, so a
# mod with no number or a trailing full stop re-parses as a mod
_EXPLICIT_HEADER = "{ Modifier }"
_SLOT_NAMES = {s.lower(): s for s in model.SLOTS}


def default_path(runtime=None):
    """The store file under `runtime` (default: paths.runtime_dir())."""
    root = Path(runtime) if runtime is not None else paths.runtime_dir()
    return root / FILE_NAME


def _text(value, cap=MAX_FIELD):
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())
    return value[:cap] if value else None


def _character(name):
    return _text(name, MAX_NAME) or NO_CHARACTER


def slot_name(slot):
    """The model.SLOTS spelling of `slot` (any case), or None."""
    if not isinstance(slot, str):
        return None
    return _SLOT_NAMES.get(" ".join(slot.split()).lower())


def _count(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return 0
    return min(value, 2 ** 53)


def clean_mods(mods):
    """Bounded [{"text", "section"}] from parsed Mods or stored dicts."""
    out = []
    for m in mods if isinstance(mods, (list, tuple)) else ():
        if isinstance(m, dict):
            text, section = m.get("text"), m.get("section")
        elif isinstance(m, item_parser.Mod):
            text, section = m.text, m.section
        else:
            continue
        text = _text(text, MAX_TEXT)
        if not text:
            continue
        section = section if isinstance(section, str) and section in _TAGGED else _EXPLICIT
        out.append({"text": text, "section": section})
        if len(out) >= MAX_MODS:
            break
    return out


def _printed_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    # the range alone also refuses nan and the infinities; isfinite() raises
    # on an integer too large for a float
    if not 0 <= value <= item_parser.MAX_FACT:
        return None
    value = round(value, 4)
    return int(value) if float(value).is_integer() else value


def _clean_damage(parts):
    """The damage ranges, or [] when any is bad: never half a weapon."""
    if not isinstance(parts, (list, tuple)) or len(parts) > MAX_RANGES:
        return []
    out = []
    for d in parts:
        d = d if isinstance(d, dict) else {}
        lo, hi = _printed_number(d.get("min")), _printed_number(d.get("max"))
        if d.get("type") not in item_parser.DAMAGE_TYPES or lo is None or hi is None or lo > hi:
            return []
        out.append({"type": d["type"], "min": lo, "max": hi})
    return out


def clean_printed(raw):
    """The printed numbers of a ParsedItem or a stored dict: known keys and
    bounded numbers only; {} when there are none."""
    if isinstance(raw, item_parser.ParsedItem):
        raw = {k: getattr(raw, k) for k in [k for k, _line in PRINTED]
               + ["damage", "flask_recovery"]}
    if not isinstance(raw, dict):
        return {}
    out = {k: _printed_number(raw.get(k)) for k, _line in PRINTED}
    out["damage"] = _clean_damage(raw.get("damage"))
    rec = raw.get("flask_recovery")
    rec = {k: _printed_number(rec.get(k)) for k in RECOVERY} if isinstance(rec, dict) else {}
    rec = {k: v for k, v in rec.items() if v is not None}
    out["flask_recovery"] = rec if "life" in rec or "mana" in rec else {}
    return {k: v for k, v in out.items() if v is not None and v != [] and v != {}}


def _plain(n):
    return format(Decimal(str(n)), "f")


def _printed_lines(printed):
    """The property lines item.parse reads the same numbers back from."""
    lines = [line % _plain(printed[k]) for k, line in PRINTED if k in printed]
    lines += ["%s Damage: %s-%s" % (d["type"].title(), _plain(d["min"]), _plain(d["max"]))
              for d in printed.get("damage", ())]
    rec = printed.get("flask_recovery")
    if rec:
        text = " and ".join("%s %s" % (_plain(rec[k]), k.title())
                            for k in ("life", "mana") if k in rec)
        if "seconds" in rec:
            text += " over %s Seconds" % _plain(rec["seconds"])
        lines.append("Recovers " + text)
    return lines


def _with_printed(entry, raw):
    """`entry` plus its "printed" numbers, when there are any."""
    printed = clean_printed(raw)
    if printed:
        entry["printed"] = printed
    return entry


def _line(value, cap=MAX_TEXT):
    """One printed line exactly as it is, or None (not a line, too long)."""
    if not isinstance(value, str) or not value or len(value) > cap:
        return None
    return value if value == value.strip() and value.isprintable() else None


def _clean_state(raw):
    names = [f for f, _word in FLAGS]
    if not isinstance(raw, list) or any(not isinstance(f, str) or f not in names for f in raw):
        return None
    return [f for f in names if f in raw]


def _clean_runes(raw):
    if isinstance(raw, bool) or not isinstance(raw, int) or not 0 <= raw <= MAX_RUNES:
        return None
    return raw


def _clean_props(raw):
    if not isinstance(raw, dict) or len(raw) > MAX_PROPS:
        return None
    out = {}
    for name, value in raw.items():
        if value != "":
            value = _line(value)
        # the pair must read back as this one property
        if value is None or _line(name, MAX_FIELD) is None or ":" in name \
                or not item_parser.is_property("%s: %s" % (name, value)):
            return None
        out[name] = value
    return out


def _clean_lines(raw):
    if not isinstance(raw, list) or len(raw) >= item_parser.MAX_UNREAD:
        return None  # the parser stops at MAX_UNREAD: there may be more
    out = [_line(t) for t in raw]
    return None if None in out else out


_CLEAN = {"state": _clean_state, "runes": _clean_runes, "props": _clean_props,
          "lines": _clean_lines}


def _with_recorded(entry, raw):
    """`entry` plus each RECORDED field of `raw` that is whole; a field
    that is missing or bad stays out, so it reads as unknown."""
    for name in RECORDED:
        value = _CLEAN[name](raw.get(name))
        if value is not None:
            entry[name] = value
    return entry


def _recorded(parsed, mods):
    """The RECORDED fields of a ParsedItem. No "lines" when a modifier did
    not fit the store: the entry then does not hold the whole item."""
    lines = [u["text"] for u in parsed.unread
             if u["kind"] not in _NOT_KEPT and u["text"] != parsed.name]
    props = {k: v for k, v in parsed.properties.items()
             if k.lower() not in _PRINTED_KEYS and not k.lower().endswith(" damage")
             and "%s: %s" % (k, v) not in lines}
    whole = [m["text"] for m in mods] == [" ".join(m.text.split()) for m in parsed.mods]
    return {"state": [f for f, _word in FLAGS if parsed.flags.get(f)],
            "runes": parsed.rune_sockets, "props": props, "lines": lines if whole else None}


def mods_key(mods):
    """A stable key of mod lines (order kept), for the same-item checks."""
    blob = "\n".join("%s\t%s" % (m["section"], m["text"]) for m in clean_mods(mods))
    return hashlib.sha1(blob.encode("utf-8", "replace")).hexdigest()


def _parsed(item):
    """A ParsedItem from item text or a ParsedItem; None otherwise."""
    if isinstance(item, str):
        return item_parser.parse(item)
    if isinstance(item, item_parser.ParsedItem):
        return item
    return None


def _base_of(parsed):
    base = _text(parsed.base)
    if parsed.rarity == item_parser.MAGIC and not parsed.name \
            and parsed.base_source != basetypes.STORED:
        # the parser kept the whole magic name line as the base: that line
        # is the item's name, so no base is stored (never the name)
        return None
    return base


def entry_of(item):
    """The stored form of one item ({class, rarity, base, mods}, the
    RECORDED fields and, when the text prints any, "printed"), or None when
    it is not an item. No name, no raw text."""
    parsed = _parsed(item)
    if parsed is None or not parsed.is_item:
        return None
    mods = clean_mods(parsed.mods)
    entry = _with_printed({"class": _text(parsed.item_class), "rarity": _text(parsed.rarity),
                           "base": _base_of(parsed), "mods": mods}, parsed)
    return _with_recorded(entry, _recorded(parsed, mods))


def _clean_entry(raw):
    if not isinstance(raw, dict):
        return None
    entry = {"class": _text(raw.get("class")), "rarity": _text(raw.get("rarity")),
             "base": _text(raw.get("base")), "mods": clean_mods(raw.get("mods")),
             "n": _count(raw.get("n"))}
    if not entry["class"]:
        return None
    return _with_recorded(_with_printed(entry, raw.get("printed")), raw)


def item_text(entry):
    """Item text rebuilt from a stored entry; item.parse of it gives the
    same item class, rarity, base, printed numbers, RECORDED fields and mod
    lines (so the same stats)."""
    lines = []
    if entry.get("class"):
        lines.append("Item Class: %s" % entry["class"])
    if entry.get("rarity"):
        lines.append("Rarity: %s" % entry["rarity"].title())
    if entry.get("base"):
        if entry.get("rarity") in item_parser.TWO_NAME_RARITIES:
            lines.append(NAME_LINE)
        lines.append(entry["base"])
        if entry.get("rarity") not in item_parser.TWO_NAME_RARITIES:
            lines.append(item_parser.BASE_LINE)
    props = entry.get("props") or {}
    numbers = dict(entry.get("printed") or {})
    if any(k.lower().startswith("quality (") for k in props):
        numbers.pop("quality", None)  # that property line says it, and of what
    grants = [k for k in props if k.lower() == GRANTS.lower()]
    unread = entry.get("lines") or []
    printed = _printed_lines(numbers)
    printed += ["%s: %s" % (k, v) for k, v in props.items() if k not in grants]
    printed += [t for t in unread if item_parser.is_property(t)]
    if printed:
        lines += [item_parser.SEPARATOR] + printed
    if entry.get("runes"):
        lines += [item_parser.SEPARATOR, "Sockets: " + " ".join("S" * entry["runes"])]
    for k in grants:  # a section of its own, as the game prints it
        lines += [item_parser.SEPARATOR, "%s: %s" % (k, props[k])]
    mods = entry.get("mods") or []
    if mods:
        lines.append(item_parser.SEPARATOR)
        for m in mods:
            if m["section"] == _EXPLICIT:
                lines.append(_EXPLICIT_HEADER)
                lines.append(m["text"])
            else:
                lines.append("%s (%s)" % (m["text"], _TAGGED[m["section"]]))
    for t in unread:  # each alone, so none reads as part of a modifier
        if not item_parser.is_property(t):
            lines += [item_parser.SEPARATOR, t]
    for flag, word in FLAGS:
        if flag in (entry.get("state") or ()):
            lines += [item_parser.SEPARATOR, word]
    return "\n".join(lines) + "\n"


def as_item(entry):
    """A model.Item (no name, id 0) for an evaluate()-style caller."""
    if not entry:
        return None
    rarity = entry.get("rarity")
    return model.Item(id=0, text=item_text(entry).strip("\n"),
                      rarity=rarity.upper() if rarity else None, name=None,
                      base=entry.get("base"))


def _same_item(entry, other):
    """True when nothing the older `entry` holds differs from `other`."""
    return (all(entry.get(k) == other.get(k) for k in ("class", "rarity", "base"))
            and mods_key(entry["mods"]) == mods_key(other["mods"])
            and all(entry[k] == other.get(k)
                    for k in ("printed",) + RECORDED if k in entry))


def _assumed(entry, other):
    """The older `entry` with what it never recorded taken from the item it
    is compared with, so an unknown is no difference: the quality, and on
    the same base the granted skill."""
    out = dict(entry)
    quality = (other.get("printed") or {}).get("quality")
    if "printed" not in entry and quality is not None and entry["class"] == other["class"]:
        out["printed"] = {"quality": quality}
    grants = {k: v for k, v in (other.get("props") or {}).items() if k.lower() == GRANTS.lower()}
    if "props" not in entry and entry["base"] and entry["base"] == other["base"] and grants:
        out["props"] = grants
    return out


def _one_hand(item_class):
    from . import evaluate  # lazy: evaluate may take a Baseline later
    return evaluate._is_one_hand(item_class)


def _class_slots(item_class):
    from . import evaluate
    return evaluate.slots_for_class(item_class)


# The pairs of a two-handed weapon and an off-hand that one passive allows:
# passive node id -> (Weapon 1 classes, Weapon 2 classes; None: any but a
# quiver, spear or wand). Read from the pinned Path of Building (IsItemValidForSlot); each
# id names the same passive in every cached tree version that has it.
PASSIVE_PAIRS = {
    32349: (("two hand axe", "two hand mace", "two hand sword"), None),  # Giant's Blood
    20701: (("staff", "stave"), ("focus", "foci")),  # Instruments of Power
    55208: (("bow",), ("wand",)),  # Arcane Archery
    61942: (("talisman",), ("sceptre",)),  # Lord of the Wilds: no unique sceptre
}


def _hand_class(entry):
    c = (entry.get("class") or "").strip().lower()
    return c if c == "focus" else c.rstrip("s")


def _passive_pair(main_entry, off_entry, build):
    """True when `build` allocates the passive that allows the two worn
    entries together."""
    main, off = _hand_class(main_entry), _hand_class(off_entry)
    spec = build.active_spec if build is not None else None
    for node in set(spec.nodes if spec is not None else ()) & set(PASSIVE_PAIRS):
        mains, offs = PASSIVE_PAIRS[node]
        if main in mains and (off in offs if offs else off not in ("quiver", "spear", "wand")):
            return off != "sceptre" or main != "talisman" \
                or off_entry.get("rarity") not in ("UNIQUE", "RELIC")
    return False


def _hands_clash(main_entry, off_entry, build=None):
    """True when the two worn entries can't be held together: a two-handed
    weapon leaves no other hand unless `build` allocates the passive that
    allows the pair, and a quiver goes with a bow only."""
    if _hand_class(off_entry) == "quiver":
        return _hand_class(main_entry) != "bow"
    return not (_one_hand(main_entry.get("class"))
                or _passive_pair(main_entry, off_entry, build))


def _clean_doc(doc):
    """{character: {"n": int, "slots": {slot: entry}}} in file order,
    bounded; anything bad is dropped."""
    out = {}
    chars = doc.get("characters") if isinstance(doc, dict) else None
    if not isinstance(chars, dict):
        return out
    for name, raw in chars.items():
        if not isinstance(raw, dict) or not isinstance(raw.get("slots"), dict):
            continue
        slots = {}
        for slot, e in raw["slots"].items():
            s = slot_name(slot)
            entry = _clean_entry(e)
            if s and entry and s not in slots:
                slots[s] = entry
            if len(slots) >= MAX_SLOTS:
                break
        if not slots:
            continue
        top = max(e["n"] for e in slots.values())
        out[_character(name)] = {"n": max(_count(raw.get("n")), top), "slots": slots}
    while len(out) > MAX_CHARACTERS:
        out.pop(next(iter(out)))
    return out


class WornGear:
    """The worn set of every character and its file. Thread-safe."""

    def __init__(self, path):
        self.path = Path(path)
        self._lock = threading.Lock()
        doc = jsonfile.read_json(self.path, max_bytes=MAX_BYTES, kind=dict, backup=True)
        self._by = _clean_doc(doc)
        # the player was told, once, to check older worn items again
        self._told = isinstance(doc, dict) and doc.get("told") is True
        self._compared = {}  # memory only: character -> (slot, mods key)

    # -- reads

    def characters(self):
        """The character keys with a worn item, filed-to least recently first."""
        with self._lock:
            return list(self._by)

    def worn(self, character):
        """{slot: {"class", "rarity", "base", "mods"[, "printed"][, the
        RECORDED fields]}} of one character."""
        with self._lock:
            rows = self._by.get(_character(character))
            if not rows:
                return {}
            return {s: {k: copy.deepcopy(v) for k, v in e.items() if k != "n"}
                    for s, e in rows["slots"].items()}

    def entry(self, character, slot):
        s = slot_name(slot)
        if s is None:
            return None
        return self.worn(character).get(s)

    def item(self, character, slot):
        """The worn item of a slot as a model.Item, or None."""
        return as_item(self.entry(character, slot))

    # -- writes

    def tell_older(self):
        """True the first time ever; the file remembers it was asked."""
        with self._lock:
            if self._told:
                return False
            self._told = True
            try:
                self._save()
            except OSError:
                pass  # told again after a restart at worst
        return True

    def note_compared(self, character, slot, item):
        """Remember (memory only) the slot the last item check of this
        character compared `item` against; wear() reuses it."""
        s = slot_name(slot)
        entry = entry_of(item)
        with self._lock:
            if s is None or entry is None:
                self._compared.pop(_character(character), None)
                return
            self._compared[_character(character)] = (s, mods_key(entry["mods"]))

    def candidate_slots(self, character, item_class, build=None, rarity=None):
        """The slots an item of `item_class` can be filed in: its class
        slots, plus Weapon 2 for a one-hand weapon when the worn Weapon 2
        (else the build's) holds a one-hand weapon. A wand beside a worn
        bow, or a sceptre beside a worn talisman, goes in Weapon 2 alone
        when the build allocates the passive that allows it."""
        slots = tuple(_class_slots(item_class))
        if slots == ("Weapon 1",) and _one_hand(item_class):
            w1 = self.entry(character, "Weapon 1")
            if w1 and _hand_class(w1) in ("bow", "talisman") and _passive_pair(
                    w1, {"class": item_class, "rarity": rarity}, build):
                return ("Weapon 2",)
            w2 = self.entry(character, "Weapon 2")
            if w2 is not None:
                dual = _one_hand(w2.get("class"))
            else:
                held = build.equipped("Weapon 2") if build is not None else None
                dual = bool(held) and _one_hand(item_parser.parse(held.text or "").item_class)
            if dual:
                slots = ("Weapon 1", "Weapon 2")
        return slots

    def choose_slot(self, character, item, slot=None, build=None):
        """The slot wear() would file `item` in, or None when it has none."""
        entry = entry_of(item)
        if entry is None:
            return None
        cands = self.candidate_slots(character, entry["class"], build, entry["rarity"])
        if not cands:
            return None
        want = slot_name(slot)
        if want is not None:
            ok = want in cands or (want in HANDS and _one_hand(entry["class"]))
            return want if ok else None
        if len(cands) == 1:
            return cands[0]
        key = mods_key(entry["mods"])
        name = _character(character)
        with self._lock:
            last = self._compared.get(name)
            if last and last[1] == key and last[0] in cands:
                return last[0]
            have = (self._by.get(name) or {}).get("slots", {})
            for s in cands:
                if s in have and mods_key(have[s]["mods"]) == key:
                    return s
            for s in cands:
                if s not in have:
                    return s
            return min(cands, key=lambda s: have[s]["n"])

    def wear(self, character, item, slot=None, build=None):
        """File `item` (item text or a ParsedItem) as the worn item of its
        slot for `character` and save. Returns the slot, or None when the
        item is not gear or is not identified (nothing changes then). A
        weapon also clears the worn item its other hand can't hold with it
        (`build`: its passives may allow the pair)."""
        item = _parsed(item)
        if item is None or not item.identified:
            return None
        entry = entry_of(item)
        s = self.choose_slot(character, item, slot=slot, build=build)
        if entry is None or s is None:
            return None
        name = _character(character)
        with self._lock:
            rows = self._by.pop(name, None) or {"n": 0, "slots": {}}
            rows["n"] = _count(rows.get("n")) + 1
            entry["n"] = rows["n"]
            rows["slots"][s] = entry
            hands = [rows["slots"].get(h) for h in HANDS]
            if s in HANDS and all(hands) and _hands_clash(*hands, build=build):
                del rows["slots"][HANDS[1 - HANDS.index(s)]]
            self._by[name] = rows
            while len(self._by) > MAX_CHARACTERS:
                self._by.pop(next(iter(self._by)))
            self._save()
        return s

    def remove(self, character, slot):
        """Forget one worn slot (the player took it off). True when it was
        there."""
        s = slot_name(slot)
        name = _character(character)
        with self._lock:
            rows = self._by.get(name)
            if s is None or not rows or s not in rows["slots"]:
                return False
            del rows["slots"][s]
            if not rows["slots"]:
                del self._by[name]
            self._save()
        return True

    def clear(self):
        """Forget every worn item: the file holds an empty set and its .bak
        is removed (Clear run history)."""
        with self._lock:
            self._by = {}
            self._compared = {}
            self._save()
            try:
                jsonfile.bak_path(self.path).unlink(missing_ok=True)
            except OSError:
                pass  # held open: it holds the empty set written just before

    def _save(self):
        doc = {"schema": SCHEMA,
               "characters": {k: {"n": v["n"], "slots": v["slots"]}
                              for k, v in self._by.items()}}
        if self._told:
            doc["told"] = True
        jsonfile.write_json(self.path, doc, backup=True)


class Baseline:
    """equipped(slot) from the worn item first and the PoB plan second.

    `store`: a WornGear (or None), `character`: the current character,
    `build`: a model.Build (or None)."""

    def __init__(self, store=None, character=None, build=None):
        self.store = store
        self.character = character
        self.build = build

    def worn(self, slot):
        if self.store is None:
            return None
        return self.store.item(self.character, slot)

    def plan(self, slot):
        return self.build.equipped(slot) if self.build is not None else None

    def equipped(self, slot):
        hit = self.worn(slot)
        return hit if hit is not None else self.plan(slot)

    def source(self, slot):
        """"worn", "plan" or None: where equipped(slot) comes from."""
        if self.worn(slot) is not None:
            return SOURCE_WORN
        if self.plan(slot) is not None:
            return SOURCE_PLAN
        return None

    def _entry(self, slot):
        return self.store.entry(self.character, slot) if self.store is not None else None

    def complete(self, slot):
        """True when the worn item of `slot` was filed with every RECORDED
        field, "none" included. False: an older entry, whose missing fields
        are unknown, an empty slot or no store."""
        entry = self._entry(slot)
        return entry is not None and all(k in entry for k in RECORDED)

    def compared(self, slot, text, pressed):
        """(text, as_is) for one Path of Building swap into `slot` while
        the item text `pressed` is compared with the worn item there.

        as_is True: Path of Building must raise no quality, on either side.
        That is so for a worn item filed before its corrupted / mirrored
        state was recorded: it may not be able to take any. A worn item's
        text (alone, or with a probe line after it) comes back with what the
        entry never recorded filled in from the pressed item (_assumed). An
        older entry that differs from the pressed item in nothing it holds
        is taken for that same item, whose state is known."""
        entry = self._entry(slot)
        if entry is None or "state" in entry:
            return text, False
        other = entry_of(pressed)
        if other is None:
            return text, True
        same = _same_item(entry, other)
        old = as_item(entry).text
        if text.startswith(old):
            text = as_item(other if same else _assumed(entry, other)).text + text[len(old):]
        return text, not same

    def hands_clash(self, slot, item):
        """True when `item` in one hand can't go with the item worn in the
        other (a focus beside a worn two-handed staff)."""
        if self.store is None or slot not in HANDS:
            return False
        mine = entry_of(item)
        other = self.store.entry(self.character, HANDS[1 - HANDS.index(slot)])
        if mine is None or other is None:
            return False
        pair = (mine, other) if slot == HANDS[0] else (other, mine)
        return _hands_clash(*pair, self.build)

    def has_any(self, slots):
        """True when any of `slots` has a worn or planned item."""
        return any(self.source(s) is not None for s in slots or ())
