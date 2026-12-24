"""How useful are the levelling answers? (LEVEL-RULES, decision 0057)

    python tools/level_rules_share.py [--levels 1,10,21,40,60] [--n 60]
        [--seed 83] [--tiers flat|low] [--by group|class] [--heads] [--json]

Makes items from the cached modifier data, asks the levelling card part
(theorycraft/cardparts/keep.py) about each and prints the share of every
word per class and rarity. "Keep" on nearly everything helps nobody, and
neither does "Can't tell", so run it before and after a change to
server/al/data/level_rules.json; tests/test_level_rules_share.py guards the
shares.

Data: the pinned Path of Building checkout in the sidecar Cache (decision
0018), read as text, never run: src/Data/ModItem.lua (affixes, their item
level and spawn weights), Bases/*.lua (base types, tags, implicit lines) and
Uniques/*.lua. Nothing is fetched or written. Without the checkout it says so
and exits 2.

What the shares are NOT: drop rates.
- Affixes are drawn by the cached spawn weights, but every weight in the data
  is 0 or 1 (repoe-fork's export too): it says which affixes an item CAN
  roll, not how often. `flat` therefore treats every tier alike; `low` halves
  the weight with each tier above the lowest, an assumption, not data. A rule
  should read well under both.
- The data has no rates for rarities, base types or the number of affixes:
  magic items get 1 or 2, rare items 4 to 6, bases are drawn evenly.
- An item has the character's level as its item level and no "Requires"
  line, so no answer is "Not yet".
"""

import argparse
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.al import paths  # noqa: E402
from server.al.text.itemcheck import LEVEL_STATUS  # noqa: E402
from server.al.text.levelling import head_and_notes  # noqa: E402
from server.al.theorycraft import item, levelrules, pobtext, weights  # noqa: E402
from server.al.theorycraft.cardparts import keep  # noqa: E402

LEVELS = (1, 10, 21, 40, 60)
RARITIES = ("Normal", "Magic", "Rare")
AFFIXES = {"Normal": (0, 0, 0), "Magic": (1, 2, 1), "Rare": (4, 6, 3)}  # min, max, per kind
# PoB base type: (game item class, group)
CLASSES = {"Wand": ("Wands", "caster"), "Staff": ("Staves", "caster"), "Focus": ("Foci", "caster"),
           "Sceptre": ("Sceptres", "sceptre"), "Quiver": ("Quivers", "attack"),
           "Bow": ("Bows", "attack"), "Crossbow": ("Crossbows", "attack"),
           "Claw": ("Claws", "attack"), "Dagger": ("Daggers", "attack"),
           "Flail": ("Flails", "attack"), "Spear": ("Spears", "attack"),
           "Talisman": ("Talismans", "attack"), "Trap": ("Traps", "attack"),
           "Shield": ("Shields", "shield"), "Amulet": ("Amulets", "amulet"),
           "Ring": ("Rings", "ring"), "Helmet": ("Helmets", "armour"),
           "Body Armour": ("Body Armours", "armour"), "Gloves": ("Gloves", "armour"),
           "Boots": ("Boots", "armour"), "Belt": ("Belts", "belt")}
CLASSES.update({f"{h} Hand {w}": (f"{h} Hand {w}s", "attack")
                for h in ("One", "Two") for w in ("Axe", "Mace", "Sword")})
GROUP = dict(CLASSES.values())
GROUP["Quarterstaves"] = "attack"
GROUP_CLASSES = tuple(GROUP)
UNIQUE_FILES = {"wand": "Wands", "staff": "Staves", "focus": "Foci", "sceptre": "Sceptres",
                "bow": "Bows", "crossbow": "Crossbows", "mace": "One Hand Maces",
                "quiver": "Quivers", "spear": "Spears", "shield": "Shields",
                "body": "Body Armours", "helmet": "Helmets", "gloves": "Gloves",
                "boots": "Boots", "amulet": "Amulets", "ring": "Rings", "belt": "Belts"}
_MOD = re.compile(r'^\t\["[^"]+"\] = \{ type = "(Prefix|Suffix)", affix = "([^"]*)", (.*?), '
                  r'statOrder = .*?level = (\d+), group = "([^"]+)", '
                  r'weightKey = \{(.*?)\}, weightVal = \{(.*?)\}')
_AFFIX = re.compile(r'^\t\["[^"]+"\] = \{ type = "(?:Prefix|Suffix)"')
_BASE = re.compile(r'itemBases\["[^"]+"\] = \{(.*?)\n\}', re.S)
_STR = re.compile(r'"([^"]*)"')
_RANGE = re.compile(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)")
_UNIQUE_KEY = re.compile(r"(?:Variant|Implicits|Requires|LevelReq|Source|League|Selected|Has Alt"
                         r"|Sockets|Limited|Radius|Spirit|Quality|Upgrade)\b.*:|Requires")


def parse_affixes(text):
    """[{"kind", "affix", "lines", "level", "group", "weights"}] of the text of
    ModItem.lua; ValueError when an affix line does not parse (a pool with
    holes would move every share)."""
    out = []
    for line in text.splitlines():
        if not _AFFIX.match(line):
            continue
        m = _MOD.match(line)
        if m is None:
            raise ValueError("an affix line did not parse: " + line[:60])
        weights = [int(v) for v in re.findall(r"\d+", m.group(7))]
        out.append({"kind": m.group(1), "affix": m.group(2), "lines": _STR.findall(m.group(3)),
                    "level": int(m.group(4)), "group": m.group(5),
                    "weights": list(zip(_STR.findall(m.group(6)), weights))})
    return out


def parse_bases(text):
    """[{"class", "name", "tags", "implicits", "level"}] of one Bases file."""
    out = []
    for m in _BASE.finditer(text):
        body = m.group(1)
        kind = re.search(r'\n\ttype = "([^"]+)"', body)
        name = re.search(r'\n\tname = "([^"]+)"', body)
        tags = re.search(r"\n\ttags = \{(.*?)\}", body)
        if not (kind and name and tags) or kind.group(1) not in CLASSES:
            continue
        implicit = re.search(r'\n\timplicit = "(.*?)",\n', body)
        lines = implicit.group(1).split("\\n") if implicit else []
        if any("{" in ln for ln in lines):
            continue  # a base with rolled variants of its own line
        words = set(re.findall(r"(\w+) = true", tags.group(1)))
        cls = "Quarterstaves" if "warstaff" in words else CLASSES[kind.group(1)][0]
        level = re.search(r"\n\treq = \{[^}]*level = (\d+)", body)
        out.append({"class": cls, "name": name.group(1), "tags": words | {"default"},
                    "implicits": lines, "level": int(level.group(1)) if level else 1})
    return out


def parse_uniques(text, item_class):
    """[(class, [name, base], lines)]: the newest variant of each unique."""
    out = []
    for block in re.findall(r"\[\[\n(.*?)\]\]", text, re.S):
        rows = block.strip().split("\n")
        newest = str(sum(r.startswith("Variant:") for r in rows))
        lines = []
        for row in rows[2:]:
            variant = re.match(r"\{variant:([\d,]+)\}", row)
            if variant and newest != "0" and newest not in variant.group(1).split(","):
                continue
            row = re.sub(r"\{[^}]*\}", "", row)
            if row and not _UNIQUE_KEY.match(row):
                lines.append(_RANGE.sub(r"\1", row))
        if lines:
            out.append((item_class, rows[:2], lines))
    return out


def load(root):
    """{"affixes", "bases" by class, "uniques"} from a PoB checkout."""
    data = Path(root) / "src" / "Data"

    def read(path):
        return path.read_text(encoding="utf-8")

    bases = {}
    for path in sorted((data / "Bases").glob("*.lua")):
        for base in parse_bases(read(path)):
            bases.setdefault(base["class"], []).append(base)
    uniques = []
    for stem, cls in UNIQUE_FILES.items():
        uniques += parse_uniques(read(data / "Uniques" / f"{stem}.lua"), cls)
    return {"affixes": parse_affixes(read(data / "ModItem.lua")), "bases": bases,
            "uniques": uniques}


def checkout():
    """The pinned PoB checkout, or None when it is not installed."""
    pins = json.loads(paths.tc_pins_file().read_text(encoding="utf-8"))
    root = pobtext.checkout_root(pins)
    return root if root and (Path(root) / "src" / "Data" / "ModItem.lua").is_file() else None


def pool(affixes, tags, level):
    """[(affix, weight)] a base with `tags` can roll at item level `level`; the
    first weight key the base has decides, as in the game's own tables."""
    out = []
    for a in affixes:
        if a["level"] > level:
            continue
        weight = next((w for tag, w in a["weights"] if tag in tags), 0)
        if weight > 0:
            out.append((a, weight))
    return out


def skew(rows):
    """The `low` assumption: half the weight per tier above the lowest."""
    levels = {}
    for a, _w in rows:
        levels.setdefault(a["group"], set()).add(a["level"])
    rank = {g: {lv: i for i, lv in enumerate(sorted(v))} for g, v in levels.items()}
    return [(a, w * 0.5 ** rank[a["group"]][a["level"]]) for a, w in rows]


def caps(data, doc):
    """{(family, check): [cap per level band, None where it cannot roll]}:
    the lowest best roll of any class of the family, at the first level of
    the band (or inside it) where the line rolls. Best rolls only rise with
    the level, so a `min` at or under the cap can be met at every one."""
    out = {}
    for cls in GROUP_CLASSES:
        family = levelrules.family_for(doc, cls)
        if family is None or family["need"] is None:
            continue
        rows = {}
        for tags in {frozenset(b["tags"]) for b in data["bases"][cls]}:
            for a, _w in pool(data["affixes"], tags, 100):
                for line in a["lines"]:
                    key, value = weights.stat_key(_RANGE.sub(r"\2", line))
                    check = next((c for c in family["checks"] if value and value > 0
                                  and levelrules._match(c, key.lower())), None)
                    if check:
                        rows.setdefault(check["id"], []).append((a["level"], value))
        for check, found in rows.items():
            cap = out.setdefault((family["id"], check), [None] * len(doc["bands"]))
            for i, band in enumerate(doc["bands"]):
                first = max(band["min_level"], min(lv for lv, _v in found))
                if first <= band["max_level"]:
                    best = max(v for lv, v in found if lv <= first)
                    cap[i] = best if cap[i] is None else min(cap[i], best)
    return out


def roll(line, rnd):
    def one(m):
        lo, hi = sorted((float(m.group(1)), float(m.group(2))))
        if "." in m.group(1) + m.group(2):
            return f"{rnd.uniform(lo, hi):.1f}"
        return str(rnd.randint(int(lo), int(hi)))
    return _RANGE.sub(one, line)


def item_text(item_class, rarity, names, level, implicits=(), lines=()):
    blocks = ["\n".join([f"Item Class: {item_class}", f"Rarity: {rarity}", *names]),
              f"Item Level: {level}", "\n".join(f"{ln} (implicit)" for ln in implicits),
              "\n".join(lines)]
    return "\n--------\n".join(b for b in blocks if b) + "\n"


class Maker:
    """Random items of one data set (seeded: the same call, the same item)."""

    def __init__(self, data, seed=83, tiers="flat"):
        self.data, self.rnd, self.tiers, self._pools = data, random.Random(seed), tiers, {}

    def _pool(self, base, level):
        key = (frozenset(base["tags"]), level)
        if key not in self._pools:
            rows = pool(self.data["affixes"], base["tags"], level)
            self._pools[key] = skew(rows) if self.tiers == "low" else rows
        return self._pools[key]

    def make(self, item_class, rarity, level):
        bases = self.data["bases"][item_class]
        lowest = min(b["level"] for b in bases)
        base = self.rnd.choice([b for b in bases if b["level"] <= max(level, lowest)])
        low, high, cap = AFFIXES[rarity]
        want, got = self.rnd.randint(low, high), []
        while len(got) < want:
            kinds, groups = Counter(a["kind"] for a in got), {a["group"] for a in got}
            rows = [(a, w) for a, w in self._pool(base, level)
                    if a["group"] not in groups and kinds[a["kind"]] < cap]
            if not rows:
                break
            got.append(self.rnd.choices([a for a, _w in rows], [w for _a, w in rows])[0])
        names = [base["name"]]
        if rarity == "Rare":
            names = ["Test Piece", base["name"]]
        elif got:
            first = next((a["affix"] for a in got if a["kind"] == "Prefix"), "")
            last = next((a["affix"] for a in got if a["kind"] == "Suffix"), "")
            names = [" ".join(x for x in (first, base["name"], last) if x)]
        return item_text(item_class, rarity, names, level,
                         [roll(ln, self.rnd) for ln in base["implicits"]],
                         [roll(ln, self.rnd) for a in got for ln in a["lines"]])


def answer(text, level):
    """(word, head) of the levelling part with nothing to compare against."""
    value = keep.compute({"parsed": item.parse(text), "level": level,
                          "result": {"error": keep.ERRORS[0]}})
    if value is None:
        return "no answer", "no answer"
    word, head = LEVEL_STATUS[value["status"]][0], head_and_notes(value)[0]
    return word, re.sub(r", Lv \d+$", "", head)


def shares(data, levels=LEVELS, n=60, seed=83, tiers="flat", by="group"):
    """({(group or class, rarity, level): Counter of words}, Counter of heads);
    the uniques are counted once per level under ("unique", "Unique", level)."""
    maker, table, heads = Maker(data, seed, tiers), {}, Counter()

    def count(key, text, level):
        word, head = answer(text, level)
        table.setdefault(key, Counter())[word] += 1
        heads[head] += 1

    for cls in sorted(data["bases"]):
        for rarity in RARITIES:
            for level in levels:
                for _ in range(n):
                    count((GROUP[cls] if by == "group" else cls, rarity, level),
                          maker.make(cls, rarity, level), level)
    for level in levels:
        for cls, names, lines in data["uniques"]:
            count(("unique", "Unique", level),
                  item_text(cls, "Unique", names, level, lines=lines), level)
    return table, heads


def share(table, group, rarity, word, levels=LEVELS):
    """The share (0 to 1) of `word` over `levels` for one group and rarity."""
    total = sum((table.get((group, rarity, lv), Counter()) for lv in levels), Counter())
    return total[word] / sum(total.values()) if total else 0.0


def lines_of(table):
    """One line per group and rarity, then one per level."""
    out = []
    for group, rarity in dict.fromkeys((g, r) for g, r, _lv in table):
        levels = [lv for g, r, lv in table if (g, r) == (group, rarity)]
        for label, some in [("all", levels)] + [(f"Lv {lv}", [lv]) for lv in levels]:
            words = sorted({w for lv in some for w in table[(group, rarity, lv)]})
            out.append(f"{group} {rarity} {label}: " + ", ".join(
                f"{w} {100 * share(table, group, rarity, w, some):.0f}%" for w in words))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Share of each levelling word on made-up items.")
    ap.add_argument("--levels", default=",".join(map(str, LEVELS)))
    ap.add_argument("--n", type=int, default=60, help="items per class, rarity and level")
    ap.add_argument("--seed", type=int, default=83)
    ap.add_argument("--tiers", choices=("flat", "low"), default="flat")
    ap.add_argument("--by", choices=("group", "class"), default="group")
    ap.add_argument("--heads", action="store_true", help="also count the card heads")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = checkout()
    if root is None:
        print("no cached modifier data (scripts/setup.ps1 -TcCalc)", file=sys.stderr)
        return 2
    levels = tuple(int(v) for v in args.levels.split(","))
    table, heads = shares(load(root), levels, args.n, args.seed, args.tiers, args.by)
    if args.json:
        print(json.dumps({"|".join(map(str, k)): dict(v) for k, v in table.items()}, indent=1))
        return 0
    print("made-up items, not drop rates; tiers " + args.tiers)
    print("\n".join(lines_of(table)))
    if args.heads:
        print("\n".join(f"{n}  {head}" for head, n in heads.most_common()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
