"""KINDLER-ATTRIBUTE-PICK (decision 0081 amendment 2026-12-24): which
attribute each Attribute passive of a Kindler plan should take.

What a stage needs, per attribute, is the most any one of these asks for:
- a skill gem in use: the cached gems export states its attribute split
  (requirement_weights); the number at the gem's level is Path of Building's
  own requirement formula (calcLib.getGemStatRequirement, checked against
  the pinned checkout by tests/test_kindler_truth.py);
- the support gems in use together: SUPPORT_NEED each, in their attribute;
- the template's weapon base: the base_items export's own numbers.
What it has is the class's own start values and the fixed attribute lines of
the route, both from the cached tree export, plus the picks named so far.
Gear is not counted.

`stage_picks` walks the plan in order. Each Attribute node goes to the
largest shortfall of its own stage, then to the first later levelling stage
that lacks something. A node an endgame tree shares with levelling keeps its
pick. A stage with a requirement the exports do not state names none, and no
earlier node is picked for it. No search and no scoring.

Pure functions; nothing is read or fetched here.
"""

import math
import re

ATTRS = ("Str", "Dex", "Int")   # also the order an equal shortfall takes
FIELDS = ("strength", "dexterity", "intelligence")
WORDS = {"Strength": 0, "Dexterity": 1, "Intelligence": 2}
NODE_POINTS = 5
SUPPORT_NEED = 5
MIN_NEED = 8                    # PoB's formula drops a smaller number to 0
UNKNOWN, SHORT, MET = "", "short", "met"

_NAME = "(Strength|Dexterity|Intelligence)"
_FLAT = re.compile(rf"\+(\d+) to {_NAME}(?: and {_NAME})?")
_ALL = re.compile(r"\+(\d+) to all Attributes")
_MORE = re.compile(rf"(\d+)% increased {_NAME}")


def triple(obj):
    """(strength, dexterity, intelligence) of an export object, or None
    unless it states all three as whole numbers of 0 or more."""
    out = tuple(obj.get(f) if isinstance(obj, dict) else None for f in FIELDS)
    ok = all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in out)
    return out if ok else None


def gem_need(level, weight):
    """The attribute number a skill gem that needs character level `level`
    asks for at `weight` percent (Path of Building's formula)."""
    if not weight:
        return 0
    need = math.floor((5 + (level - 3) * 1.7) * (weight / 100) ** 0.9 + 0.5) + 4
    return need if need >= MIN_NEED else 0


def stage_need(stage, weapon, gem_level):
    """[Str, Dex, Int] a resolved stage asks for, or None when an export does
    not state one of its requirements. `gem_level(gem)` is the character
    level the skill gem needs."""
    if weapon is None:
        need = [0, 0, 0]
    elif weapon.get("needs") is None:
        return None
    else:
        need = list(weapon["needs"])
    supports = [0, 0, 0]
    for sk in stage["skills"]:
        weights = sk["gem"].get("weights")
        if weights is None:
            return None
        level = gem_level(sk["gem"])
        need = [max(n, gem_need(level, w)) for n, w in zip(need, weights)]
        for sup in sk["supports"]:
            if sup.get("weights") is None:
                return None
            supports = [n + (SUPPORT_NEED if w else 0)
                        for n, w in zip(supports, sup["weights"])]
    return [max(a, b) for a, b in zip(need, supports)]


def _fixed(nodes):
    """([flat], [percent increased]) of the fixed attribute lines of nodes."""
    flat, more = [0, 0, 0], [0, 0, 0]
    for node in nodes:
        for line in () if node.attribute else node.display_stats:
            hit = _ALL.fullmatch(line)
            if hit:
                flat = [n + int(hit[1]) for n in flat]
                continue
            hit = _FLAT.fullmatch(line)
            if hit:
                for word in hit.groups()[1:]:
                    if word:
                        flat[WORDS[word]] += int(hit[1])
                continue
            hit = _MORE.fullmatch(line)
            if hit:
                more[WORDS[hit[2]]] += int(hit[1])
    return flat, more


def stage_picks(template, tree, gem_level, endgame):
    """[{"picks": {node id: "Str" / "Dex" / "Int"}, "need"}] per stage of a
    resolved template. need: MET, SHORT (the stage still lacks some after
    its picks) or UNKNOWN. `gem_level(gem, stage)` is the character level a
    skill gem needs, `endgame` the stage kind that is a whole own tree."""
    stages = template["stages"]
    out = [{"picks": {}, "need": UNKNOWN} for _ in stages]
    base = tree.class_attrs.get(template["class"].lower()) if tree is not None else None
    if base is None:
        return out
    needs, routes, fixed, path = [], [], [], []
    for st in stages:
        new = st["passives"] + (st["ascendancy"]["nodes"] if st["ascendancy"] else [])
        path = list(new) if st.get("kind") == endgame else path + new
        nodes = [tree.node(n) for n in path]
        needs.append(None if None in nodes else stage_need(
            st, template.get("weapon"), lambda gem, st=st: gem_level(gem, st)))
        routes.append(set(path))
        fixed.append(_fixed(n for n in nodes if n is not None))
    chosen = {}

    def lack(i):
        flat, more = fixed[i]
        got = list(flat)
        for nid, attr in chosen.items():
            if nid in routes[i]:
                got[attr] += NODE_POINTS
        return [need - (b + g) * (100 + m) // 100
                for need, b, g, m in zip(needs[i], base, got, more)]

    def pick(i):
        """The attribute index the next free node of stage i takes, or None."""
        for j in range(i, len(stages)):
            if needs[j] is None or (j > i and stages[j].get("kind") == endgame):
                return None
            short = lack(j)
            if max(short) > 0:
                return short.index(max(short))
        return None

    for i, st in enumerate(stages):
        if needs[i] is None:
            continue
        for nid in st["passives"]:
            if nid not in chosen and tree.node(nid).attribute:
                attr = pick(i)
                if attr is None:
                    break
                chosen[nid] = attr
        out[i] = {"picks": {n: ATTRS[chosen[n]] for n in st["passives"] if n in chosen},
                  "need": SHORT if max(lack(i)) > 0 else MET}
    return out
