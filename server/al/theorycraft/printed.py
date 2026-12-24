"""The numbers an item prints, as facts and gates for a check with the calc
off (wave 83 rulings 3 and 12; decision 0024 amendment 2026-12-24).

The game prints final values: damage ranges, attacks per second, armour,
evasion, energy shield, Spirit. This module multiplies and compares those
printed values, taken to one quality where that differs: no crit, no
conversion, no skill, no build number (decision 0004). A printed number is never turned into
points; it can only allow a verdict or turn one into "can't tell".

- dps(parsed): the midpoints of the printed damage ranges times the printed
  attacks per second, or None when a part is missing or did not parse.
- compare(new, old, slot): a Gate, what the printed numbers of two items
  allow. theorycraft/evaluate.py applies it.
"""

import re
from dataclasses import dataclass, field

BAND = 0.2  # ruling 3: 20 percent, a judgement (tooltip DPS is not build DPS)
ATTACK, SCEPTRE, CASTER, ARMOUR, FOCUS, OTHER = (
    "attack", "sceptre", "caster", "armour", "focus", "other")
TWO_HANDED, BASE_MISSING = "two_handed", "base_missing"

_CASTER = ("wand", "staff", "staves")
_ONE_HAND = ("wand", "sceptre", "one hand mace", "one hand sword", "one hand axe",
             "claw", "dagger", "spear", "flail")
_TWO_HAND = ("staff", "staves", "crossbow", "quarterstaff", "quarterstaves", "warstaff",
             "two hand mace", "two hand sword", "two hand axe", "talisman")
_ARMOUR_CLASSES = ("body armour", "helmet", "glove", "boot", "shield", "tower shield",
                   "targe", "crest shield", "buckler")
_ARMOUR_SLOTS = ("Helmet", "Body Armour", "Gloves", "Boots")
_WEAPON_SLOTS = ("Weapon 1", "Weapon 2")
# item text with no class line (a build's item): the class its base names.
# A base that names none stays unknown and is judged as the strictest kind
_BASE_WORDS = ("quarterstaff", "wand", "staff", "sceptre", "focus", "quiver", "crossbow",
               "bow", "shield", "buckler", "targe")

# mod lines whose effect a weapon's printed DPS already holds
_LOCAL_DAMAGE = re.compile(
    r"adds # to # (physical|fire|cold|lightning|chaos) damage"
    r"|#% increased (physical damage|attack speed)", re.I)
# weapon-local too, but no part of the printed DPS: never points, still unread
_LOCAL_CRIT = re.compile(
    r"(\+#%|#%) (to|increased) critical (hit chance|damage bonus)", re.I)
_LOCAL_DEFENCE = re.compile(
    r"(\+# to (maximum )?|#% increased )"
    r"(armour|evasion( rating)?|energy shield)"
    r"((,| and|, and) (armour|evasion( rating)?|energy shield))*", re.I)
_LOCAL_SPIRIT = re.compile(r"\+# to spirit|#% increased spirit", re.I)


def _class(parsed):
    c = (parsed.item_class or "").strip().lower()
    if c in ("staves", "quarterstaves", "foci"):
        return {"staves": "staff", "quarterstaves": "quarterstaff", "foci": "focus"}[c]
    if c:
        return c[:-1] if c.endswith("s") else c
    words = [w.strip(",'").lower() for w in (parsed.base or "").split()]
    return next((w for w in _BASE_WORDS if w in words), "")


def kind(parsed, slot):
    """Which printed numbers decide for this item in `slot`. Unknown weapons
    read as attack weapons and unknown off-hands as armour: both then need
    printed numbers, so nothing is guessed."""
    c = _class(parsed)
    if c == "sceptre":
        return SCEPTRE
    if c in _CASTER:
        return CASTER
    if c == "focus":
        return FOCUS
    if c == "quiver" or slot not in _WEAPON_SLOTS + _ARMOUR_SLOTS:
        return OTHER
    if c in _ARMOUR_CLASSES or slot in _ARMOUR_SLOTS:
        return ARMOUR
    return ATTACK


def hands(parsed):
    """1 or 2 for a weapon class, None for a bow (its quiver shares the
    slot rules of both sides), an off-hand or an unknown class."""
    c = _class(parsed)
    return 1 if c in _ONE_HAND else 2 if c in _TWO_HAND else None


def dps(parsed):
    """Printed damage per second, or None (a part missing or unread)."""
    if parsed is None or parsed.damage_unread or not parsed.damage \
            or not parsed.attacks_per_second:
        return None
    hit = sum((d["min"] + d["max"]) / 2 for d in parsed.damage)
    return hit * parsed.attacks_per_second or None


def defences(parsed):
    """{"armour", "evasion", "es"} as printed (a defence the item does not
    print is 0), or None when it prints none or one did not parse."""
    got = {"armour": parsed.armour, "evasion": parsed.evasion, "es": parsed.energy_shield}
    if all(v is None for v in got.values()):
        return None
    if any(u.get("kind") in ("armour", "evasion", "energy_shield") for u in parsed.unread):
        return None
    return {k: v or 0 for k, v in got.items()}


_SHIELDS = ("shield", "buckler", "targe")


def printed_property(parsed, name):
    """The number of a "<name>: 25% (augmented)" property line, or None."""
    text = next((v for k, v in parsed.properties.items() if k.lower() == name), "")
    m = re.match(r"\d+(?:\.\d+)?", text)
    return float(m.group()) if m else None


def pair(new, old, name, whole):
    """The printed number `name` of both items, 0 for one that prints none.
    None when neither does, or when the other item prints none and is not
    known `whole` (an older worn entry, a build's own text)."""
    a, b = printed_property(new, name), printed_property(old, name)
    if (a is None and b is None) or (b is None and not whole):
        return None
    return a or 0, b or 0


def block(new, old, whole):
    """pair() of the block chance when a shield is one of the two."""
    if not any(_class(p).split(" ")[-1] in _SHIELDS for p in (new, old)):
        return None
    return pair(new, old, "block chance", whole)


def same_base(new, old):
    a, b = (" ".join((p.base or "").lower().split()) for p in (new, old))
    return bool(a) and a == b


def _shown(n):
    n = round(n, 1)
    return int(n) if float(n).is_integer() else n


@dataclass
class Gate:
    """What the printed numbers of two items allow."""
    refuse: str = None  # a reason code: no verdict, whatever the mods say
    dps: tuple = None  # (new, old) of two weapons of one class
    same_weapon: bool = False  # both print the very same weapon numbers
    mixed: bool = False  # two weapons whose DPS can't settle it
    moved: list = field(default_factory=list)  # (defence, new, old), over the band
    block: tuple = None  # (new, old) printed block chance of a shield
    quality: tuple = None  # (new, old) when a printed number counted and they differ
    _held: tuple = ()  # patterns of the lines the printed numbers hold
    _out: tuple = ()  # patterns of the lines left out of the points

    def held(self, key):
        """True for a stat line the printed numbers of both items hold."""
        return any(p.fullmatch(key) for p in self._held)

    def out_of_points(self, key):
        return any(p.fullmatch(key) for p in self._out)

    def dps_way(self):
        """1 / -1 when the printed DPS is 20 percent higher / lower, else 0."""
        new, old = self.dps
        return 1 if new >= old * (1 + BAND) else -1 if new <= old * (1 - BAND) else 0

    def data(self):
        """The numbers for reason_data."""
        out = {}
        if self.dps:
            out.update(dps_new=_shown(self.dps[0]), dps_old=_shown(self.dps[1]))
        return dict(out, **self.quality_data())

    def against(self, way):
        """reason_data of the defence that moved furthest against a verdict
        (way 1: an upgrade, -1: a downgrade, 0: about the same), or None."""
        rows = [m for m in self.moved if way == 0 or (m[1] < m[2]) == (way > 0)]
        if not rows:
            return None

        def far(m):
            return abs(m[1] - m[2]) / max(m[1], m[2])
        name, new, old = max(rows, key=far)
        out = {"defence": name, "def_new": _shown(new), "def_old": _shown(old)}
        other = [m for m in self.moved if (m[1] < m[2]) != (new < old)]
        if other:  # a trade: one defence for another
            name, new, old = max(other, key=far)
            out["trade"] = {"defence": name, "def_new": _shown(new), "def_old": _shown(old)}
        return dict(out, **self.quality_data())

    def quality_data(self):
        """{"quality_new", "quality_old"} when they differ, else {}."""
        return dict(zip(("quality_new", "quality_old"), self.quality or ()))


def numbers(parsed, slot, quality=None):
    """{name: value} of every printed number that can make the item better,
    or None when one is missing. `quality`: as they would print at that
    quality (it multiplies defences and physical damage after the item's
    own mods: Path of Building's Item.lua, read 2026-12-24)."""
    k = kind(parsed, slot)
    f = 1 if quality is None else (100 + quality) / (100 + (parsed.quality or 0))
    out = {}
    if k == ATTACK:
        if dps(parsed) is None:
            return None
        for d in parsed.damage:
            mid = (d["min"] + d["max"]) / 2 * (f if d["type"] == "physical" else 1)
            out[d["type"]] = out.get(d["type"], 0) + mid
        out["dps"] = sum(out.values()) * parsed.attacks_per_second
        out["attacks"] = parsed.attacks_per_second
    elif k in (ARMOUR, FOCUS):
        out = defences(parsed)
        if out is None:
            return None
        out = {name: v * f for name, v in out.items()}
    if parsed.spirit is not None:
        out["spirit"] = parsed.spirit
    elif k == SCEPTRE:
        return None
    return out


QUALITY_TOP = 20  # what currency can raise an item to
_FIXED = ("corrupted", "twice_corrupted", "mirrored", "unmodifiable")


def fixed(parsed):
    """True when the item can't be changed any more."""
    return any(parsed.flags.get(f) for f in _FIXED)


def _reach(parsed):
    q = parsed.quality or 0
    return q if fixed(parsed) else max(q, QUALITY_TOP)


def at_reach(new, old, slot):
    """numbers() of both items at the quality each can still reach, or None
    when quality differs and its effect is not known (a caster weapon,
    jewellery, a line about quality). Differences no larger than the game's
    rounding are taken out. Both flags must be known to the caller."""
    a, b = numbers(new, slot), numbers(old, slot)
    if a is None or b is None or (new.quality or 0) == (old.quality or 0):
        return None if a is None or b is None else (a, b)
    if kind(new, slot) not in (ATTACK, ARMOUR, FOCUS) or any(
            "quality" in m.text.lower() for p in (new, old) for m in p.mods):
        return None
    a, b = numbers(new, slot, _reach(new)), numbers(old, slot, _reach(old))
    for name in set(a) & set(b):
        # two roundings of half a unit, one of them scaled by up to 1.2
        slack = 1.1 * (a["attacks"] if name == "dps" else 1)
        if name not in ("attacks", "spirit") and abs(a[name] - b[name]) <= slack:
            b[name] = a[name]
    return a, b


# classes whose base sets nothing the text leaves out, so two bases compare
# by their lines and numbers. An amulet base can grant a skill; a body
# armour, shield or weapon base sets a movement penalty, block or crit
_ANY_BASE = ("helmet", "glove", "boot", "belt", "ring", "quiver")


def comparable(new, old):
    """True when two items differ in nothing but what they print: one base,
    or one class of _ANY_BASE; and for two bases, charm slots on both or on
    neither. The caller compares a granted skill."""
    a, b = ({k.lower(): v for k, v in p.properties.items()} for p in (new, old))
    if same_base(new, old):
        return True
    return (_class(new) == _class(old) and _class(new) in _ANY_BASE
            and a.get("charm slots") == b.get("charm slots"))


def tie_way(new, old, slot, gate):
    """1 / -1 for two armour pieces when a defence moved over the band and
    no defence, nor Spirit, points the other way; else 0. The base of a
    body armour or shield also sets what no line prints (its movement
    penalty, its block), so those need one base."""
    if not gate.moved or not {kind(new, slot), kind(old, slot)} <= {ARMOUR, FOCUS}:
        return 0
    if not (_class(new) == _class(old) and _class(new) in ("helmet", "glove", "boot")
            or same_base(new, old)):
        return 0
    pairs = [(numbers(new, slot), numbers(old, slot))]
    at = at_reach(new, old, slot)
    if at is None or not (gate.block and _moved(*({"block": v} for v in gate.block)) or _moved(
            *({k: v for k, v in x.items() if k != "spirit"} for x in at))):
        return 0  # the quality made the difference, or may have
    if gate.block:
        pairs.append(tuple({"block": v} for v in gate.block))
    ways = {(v > 0) - (v < 0) for a, b in pairs + [at]
            for v in (a.get(k, 0) - b.get(k, 0) for k in set(a) | set(b))}
    return 0 if {1, -1} <= ways else 1 if 1 in ways else -1


def _moved(new, old):
    rows = []
    for name in new:
        a, b = new[name], old[name]
        if a < b * (1 - BAND) or a > b * (1 + BAND):
            rows.append((name, a, b))
    return rows


def _quality(new, old):
    a, b = new.quality or 0, old.quality or 0
    return (a, b) if a != b else None


def compare(new, old, slot, whole=True):
    """The Gate of two parsed items in `slot`. `whole`: see pair()."""
    a, b = kind(new, slot), kind(old, slot)
    ha, hb = hands(new), hands(old)
    if ha and hb and ha != hb:
        return Gate(refuse=TWO_HANDED)
    if ATTACK in (a, b):
        x, y = dps(new), dps(old)
        if a != b or x is None or y is None:
            return Gate(refuse=BASE_MISSING)
        same = (_class(new) == _class(old) and new.damage == old.damage
                and new.attacks_per_second == old.attacks_per_second)
        return Gate(dps=(x, y), same_weapon=same, mixed=_class(new) != _class(old),
                    quality=_quality(new, old), _held=(_LOCAL_DAMAGE,),
                    _out=(_LOCAL_DAMAGE, _LOCAL_CRIT))
    if SCEPTRE in (a, b):
        if a != b or new.spirit is None or old.spirit is None:
            return Gate(refuse=BASE_MISSING)
        return Gate(moved=_moved({"spirit": new.spirit}, {"spirit": old.spirit}),
                    quality=_quality(new, old), _held=(_LOCAL_SPIRIT,))
    if a != b and not {a, b} <= {ARMOUR, FOCUS}:
        # a quiver, focus and wand are no copies of one thing: what each
        # base gives (block, energy shield, a skill) is on one side only
        return Gate(refuse=BASE_MISSING)
    if ARMOUR in (a, b) or a == b == FOCUS:
        x, y = defences(new), defences(old)
        if x is None or y is None:
            if ARMOUR in (a, b) and not same_base(new, old):
                return Gate(refuse=BASE_MISSING)
            return Gate()
        shield = block(new, old, whole)
        if shield:
            x, y = dict(x, block=shield[0]), dict(y, block=shield[1])
        return Gate(moved=_moved(x, y), quality=_quality(new, old), block=shield,
                    _held=(_LOCAL_DEFENCE,))
    return Gate()
