"""Gem advice: the one gem lookup for the loaded build's gems against the
cached gems snapshot (TC-UNCUT-GEM, decision 0094; TC-GEM-UNLOCK).

Inputs only: the press's own item text (the one clipboard read of
decision 0003), the loaded build's gems (the pasted Path of Building
build, or the shown Kindler stage while no build is pasted) and the cached
repoe-fork gems snapshot (DATA-GEMS-SNAP, decision 0009), read through
hotreload with the last good copy kept. Nothing here reads the clipboard,
the screen or the game, and nothing is fetched or sent. No snapshot or no
build answers nothing; a field the snapshot lacks is never guessed.

- table(doc): {match key: {"name", "kind", "tier", "max_level", "need",
  "cut", "inferred"}}
  from a parsed gems document. tier: the export's crafting_level, the
  lowest uncut gem level that makes the gem; None for 0 or no value (the
  export names no cut for it). kind: _kind(). max_level: the highest
  per_level level, 1 for a support without one (a support cut makes a gem
  with no level to raise), else None. need: the character level the gem's
  lowest cut asks for; the export states none, so table() gives None and
  with_levels() fills it. cut: True with a tier, False for a gem the
  export says no uncut gem makes (_cut()), None when it does not say.
  inferred: True when the kind is AshLight's reading of the tier, not the
  export's word. Unreleased and legacy entries are skipped.
- with_levels(tab, curve): the table with need = curve[tier] (GEM-LEVEL-POB,
  decision 0095 amendment 2026-12-23; the curve is pobtext.GemLevels, only
  with the calc component). A support, a tier 1 gem and a gem with no tier
  keep None: unknown, never guessed.
- index(path): table() of the cached snapshot, re-read on change.
- pob_gems(build, player) / stage_gems(rows): the build's gems as
  [{"name", "level", "on", "skill_id"}] (on: enabled group and gem;
  level: PoB's gem level, None for a Kindler stage and for a build made
  for a higher character level than the player's: a plan, not a socket).
  A skill an item, a passive or the default attack grants is left out.
- parse_uncut(text): {"kind", "level"} of an uncut gem item text.
- cut_options(text, gems, tab): which build gems a level N cut can make
  and the build does not show as socketed at that level yet.
- unlocked(prev, level, gems, tab): build gems whose need the move from prev
  to level meets (TC-GEM-UNLOCK).
"""

import json
import re
import threading
from pathlib import Path

from .. import hotreload
from . import archetypes

KINDS = ("skill", "support", "spirit")
LEVEL_MAX = 40   # gem levels and tiers
CHAR_MAX = 100   # character levels
NAME_MAX = 80
SHOW_MAX = 24    # gem names kept in one answer
MAX_GEMS = 64    # build gems read (a build has far fewer)
TEXT_MAX = 8000

_CLASS_RE = re.compile(r"^item class:\s*uncut\s+(skill|support|spirit)\s+gems?\s*$", re.I)
_NAME_RE = re.compile(r"^uncut\s+(skill|support|spirit)\s+gem"
                      r"(?:\s*\(\s*level\s+(\d{1,2})\s*\))?\s*$", re.I)
_LEVEL_RE = re.compile(r"^level:\s*(\d{1,2})\b", re.I)
_SPIRIT_TAGS = ("persistent", "meta", "spirit")
# Tiers only uncut skill gems have in the export: all 232 tiered gems with no
# spirit tag sit here, the persistent buffs at 4, 8 and 14. A persistent
# minion or a meta totem at one of these reads as a skill gem cut, marked
# "inferred" (decision 0094 amendment 2026-12-23).
_SKILL_TIERS = (1, 3, 5, 7, 9, 11, 13)
_SKIP_STATES = ("unreleased", "legacy")


def _num(value, top=LEVEL_MAX):
    if isinstance(value, bool):
        return None
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    return n if 1 <= n <= top else None


# --- the uncut gem text ----------------------------------------------------------

def parse_uncut(text):
    """{"kind", "level"} for an uncut gem item text, else None. The name
    line 'Uncut <Kind> Gem (Level N)' (the snapshot's own base names) or
    the 'Item Class: Uncut <Kind> Gems' header gives the kind; N comes from
    a 'Level: N' property, else the name's '(Level N)'. No level, no
    answer (the item level is not the cut level)."""
    if not isinstance(text, str) or len(text) > TEXT_MAX:
        return None
    kind = level = name_level = None
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")[:60]:
        line = raw.strip()
        m = _CLASS_RE.match(line)
        if m:
            kind = kind or m.group(1).lower()
            continue
        m = _NAME_RE.match(line)
        if m:
            kind = kind or m.group(1).lower()
            name_level = name_level or _num(m.group(2))
            continue
        m = _LEVEL_RE.match(line)
        if m and level is None:
            level = _num(m.group(1))
    level = level or name_level
    if kind is None or level is None:
        return None
    return {"kind": kind, "level": level}


# --- the snapshot table ----------------------------------------------------------

def norm(name):
    """The match key of a gem name: lower case, no 'Support:' prefix or
    ' Support' suffix, single spaces."""
    if not isinstance(name, str):
        return ""
    key = " ".join(name.lower().split())
    if key.startswith("support:"):
        key = key[len("support:"):].strip()
    if key.endswith(" support"):
        key = key[:-len(" support")].strip()
    return key


def _tags(entry):
    out = set()
    for field in ("tags", "gem_tags"):
        raw = entry.get(field)
        if isinstance(raw, dict):
            raw = list(raw)
        for tag in raw if isinstance(raw, list) else ():
            if isinstance(tag, str):
                out.add(tag.strip().lower())
    return out


def _tier(entry):
    return _num(entry.get("crafting_level"))


def _cut(entry):
    """Whether an uncut gem makes this gem: False for a lineage support and
    for crafting_level 0 with no crafting_types (a granted skill, a default
    attack), True with a tier, None when the export does not say."""
    if entry.get("is_lineage") is True:
        return False
    if _tier(entry) is not None:
        return True
    level = entry.get("crafting_level")
    if level == 0 and not isinstance(level, bool) and not entry.get("crafting_types"):
        return False
    return None


def _kind_read(entry):
    """(kind, inferred): skill / support / spirit, which uncut gem makes this
    gem. A support by gem_type, is_support or its base item id; spirit by
    gem_type or a spirit tag; else skill (the export's own word there is
    "active"). A spirit gem at a tier only skill cuts have reads as skill
    with inferred True: AshLight's reading, the export does not say it."""
    explicit = entry.get("gem_type")
    explicit = explicit.strip().lower() if isinstance(explicit, str) else None
    base = entry.get("base_item")
    bid = base.get("id") if isinstance(base, dict) else None
    if (explicit == "support" or entry.get("is_support") is True
            or (isinstance(bid, str) and "supportgem" in bid.lower())):
        return "support", False
    if explicit != "skill" and (explicit == "spirit" or _tags(entry) & set(_SPIRIT_TAGS)):
        return ("skill", True) if _tier(entry) in _SKILL_TIERS else ("spirit", False)
    return "skill", False


def _max_level(entry):
    per = entry.get("per_level")
    levels = [n for n in (_num(k) for k in (per if isinstance(per, dict) else ()))
              if n is not None]
    if levels:
        return max(levels)
    return 1 if _kind_read(entry)[0] == "support" else None


def _released(entry):
    base = entry.get("base_item")
    state = base.get("release_state") if isinstance(base, dict) else None
    return not (isinstance(state, str) and state.strip().lower() in _SKIP_STATES)


def table(doc):
    """{match key: row} (fields: see the module docstring) from a parsed
    repoe-fork style gems document; unreadable or unreleased entries are
    skipped. A name seen twice (a gem and a skill an item or passive
    grants) reads as the entry with a tier, then as the lowest tier."""
    out = {}
    for entry in doc.values() if isinstance(doc, dict) else ():
        if not isinstance(entry, dict) or not _released(entry):
            continue
        name = archetypes._gem_name(entry)
        if not isinstance(name, str) or not name.strip() or len(name) > NAME_MAX:
            continue
        key = norm(name)
        kind, inferred = _kind_read(entry)
        row = {"name": name, "kind": kind, "tier": _tier(entry),
               "max_level": _max_level(entry), "need": None,
               "cut": _cut(entry), "inferred": inferred}
        old = out.get(key)
        if old is None or (old["tier"] is None and row["tier"] is not None):
            out[key] = row
            continue
        if row["tier"] is not None and row["tier"] < old["tier"]:
            out[key] = row
    return out


def with_levels(tab, curve):
    """`tab` with each skill and spirit gem's need from `curve` ({gem level:
    character level}) at its tier: the gem's lowest cut is its tier, and the
    curve is what a gem of that gem level needs. None without both."""
    if not tab or not curve:
        return None
    return {k: dict(row, need=(curve.get(row["tier"]) if row["kind"] != "support" else None))
            for k, row in tab.items()}


def _load(path):
    p = Path(path)
    if p.stat().st_size > archetypes.GEMS_MAX_BYTES:
        raise ValueError("gems file too large")
    return table(json.loads(p.read_bytes())) or None


WATCH_MAX = 4  # cached snapshot paths watched at once (the core's, a test's)
_watch_lock = threading.Lock()
_watches = {}  # {path: hotreload.Watched}


def gems_file(core=None):
    """The gems snapshot path beside the base list a core reads (its own
    runtime cache in a test core), else the sidecar cache."""
    names = getattr(core, "base_names", None)
    base = getattr(names, "path", None)
    if base is not None:
        return Path(base).parent / archetypes.GEMS_FILE
    return archetypes.gems_path()


def index(path=None):
    """table() of the cached gems snapshot (re-read on change, the last
    good copy kept), or None when it is missing or unreadable. One watch
    per path, at most WATCH_MAX paths."""
    target = Path(path) if path is not None else archetypes.gems_path()
    with _watch_lock:
        watch = _watches.get(target)
        if watch is None:
            if len(_watches) >= WATCH_MAX:
                _watches.pop(next(iter(_watches)))
            watch = _watches[target] = hotreload.Watched(
                target, _load, name="skill gem list", default=None, registry=False)
    return watch.get()


def lookup(tab, gem):
    """The table row of one build gem (by name, then PoB skill id), or None:
    a gem the snapshot does not name is never guessed."""
    if not tab or not isinstance(gem, dict):
        return None
    return tab.get(norm(gem.get("name"))) or tab.get(norm(gem.get("skill_id")))


# --- the build's gems ------------------------------------------------------------

def _clean(name):
    if not isinstance(name, str):
        return None
    name = " ".join(name.split())
    return name if 0 < len(name) <= NAME_MAX else None


def pob_gems(build, player=None):
    """[{"name", "level", "on", "skill_id"}] of a PoB build's active skill
    set, in build order; [] without a build. With the `player` character
    level known and the build's own level above it, the build is a plan
    ahead of the player: its gem levels say nothing about what is socketed
    now, so every level reads None."""
    out = []
    made_for = _num(getattr(build, "level", None), CHAR_MAX)
    player = _num(player, CHAR_MAX)
    ahead = made_for is not None and player is not None and made_for > player
    for group in getattr(build, "skills", None) or ():
        group_on = getattr(group, "enabled", True) is not False
        granted = 1 if getattr(group, "source", None) else 0  # its first gem is not cut
        for gem in (getattr(group, "gems", None) or ())[granted:]:
            name = _clean(getattr(gem, "name", None))
            if name is None:
                continue
            level = getattr(gem, "level", None)
            out.append({"name": name,
                        "level": level if _num(level) is not None and not ahead else None,
                        "on": group_on and getattr(gem, "enabled", True) is not False,
                        "skill_id": getattr(gem, "skill_id", None)})
            if len(out) >= MAX_GEMS:
                return out
    return out


def stage_gems(rows):
    """The gems of Kindler skill rows (a plan stage's "skills", or the
    Progression model's skill rows): each skill and its linked supports,
    level None (a plan holds no socketed level)."""
    out = []
    for sk in rows if isinstance(rows, (list, tuple)) else ():
        if not isinstance(sk, dict):
            continue
        for g in [sk] + list(sk.get("supports") or ()):
            name = _clean(g.get("name")) if isinstance(g, dict) else None
            if name is not None:
                out.append({"name": name, "level": None, "on": True, "skill_id": None})
            if len(out) >= MAX_GEMS:
                return out
    return out


def plan_stage_gems(plan, stage):
    """stage_gems() of a Kindler plan's stage (the first when stage is None)."""
    stages = plan.get("stages") if isinstance(plan, dict) else None
    if not isinstance(stages, list) or not stages:
        return []
    i = stage if isinstance(stage, int) and 0 <= stage < len(stages) else 0
    st = stages[i]
    return stage_gems(st.get("skills") if isinstance(st, dict) else None)


# --- TC-UNCUT-GEM ------------------------------------------------------------------

def cut_options(text, gems, tab):
    """The answer for one press, or None (not an uncut gem, no build gems,
    no snapshot):

    {"kind", "level",
     "gems": [{"name", "level", "have"}], "more",
     "unchecked": [names], "unchecked_more", "inferred": [names],
     "none": None | "none" | "shown" | "unsure"}

    A build gem of the uncut's kind counts when the snapshot names it, says
    an uncut gem makes it (row "cut" not False) and its tier is at most N.
    "gems" are the ones the export's own words place here. "unchecked" are
    never claimed makeable: the ones with no tier, and the ones AshLight
    places here by their tier (row "inferred"); "inferred" names those
    again, so the words can say which is which. The level made is N clamped to the gem's highest
    snapshot level. have is the build's shown socketed level (0 when
    disabled or unknown); a gem already shown at that level is left out.
    "none" says why both lists are empty, else None: "shown" when the
    build already shows every such gem, "unsure" when an inferred skill gem
    could be this spirit cut's after all, "none" when there is none."""
    uncut = parse_uncut(text)
    if uncut is None or not gems or not tab:
        return None
    kind, n = uncut["kind"], uncut["level"]
    best, unsure_kind = {}, False
    for gem in gems:
        row = lookup(tab, gem)
        if row is None or row["cut"] is False or (row["tier"] or 0) > n:
            continue
        if row["kind"] != kind:
            unsure_kind = unsure_kind or (kind == "spirit" and row["inferred"])
            continue
        makes = min(n, row["max_level"]) if row["max_level"] else n
        have = (gem.get("level") or 0) if gem.get("on") else 0
        key = norm(row["name"])
        if key not in best:
            best[key] = {"name": row["name"], "level": makes, "have": have,
                         "sure": row["tier"] is not None and not row["inferred"],
                         "inferred": row["inferred"]}
        else:
            best[key]["have"] = max(best[key]["have"], have)
    found = [r for r in best.values() if r["have"] < r["level"]]
    sure = [{k: r[k] for k in ("name", "level", "have")} for r in found if r["sure"]]
    unsure = [r for r in found if not r["sure"]]
    none = None
    if not found:
        none = "shown" if best else "unsure" if unsure_kind else "none"
    return {"kind": kind, "level": n, "none": none,
            "gems": sure[:SHOW_MAX],
            "more": max(0, len(sure) - SHOW_MAX),
            "unchecked": [r["name"] for r in unsure[:SHOW_MAX]],
            "unchecked_more": max(0, len(unsure) - SHOW_MAX),
            "inferred": [r["name"] for r in unsure[:SHOW_MAX] if r["inferred"]]}


# --- TC-GEM-UNLOCK -----------------------------------------------------------------

def unlocked(prev, level, gems, tab):
    """[{"name", "kind", "need", "inferred"}] of the build gems (enabled, each
    once, in build order) whose need (with_levels) the move from `prev` to
    `level` meets: prev < need <= level (only need == level when prev is
    unknown or not lower). [] without a snapshot, a gem it does not name or
    a need it does not give."""
    if _num(level, CHAR_MAX) is None or not tab or not gems:
        return []
    low = prev if _num(prev, CHAR_MAX) is not None and prev < level else level - 1
    out, seen = [], set()
    for gem in gems:
        if not gem.get("on"):
            continue
        row = lookup(tab, gem)
        need = row.get("need") if row else None
        key = norm(row["name"]) if row else None
        if need is None or key in seen or not low < need <= level:
            continue
        seen.add(key)
        out.append({"name": gem["name"], "kind": row["kind"], "need": need,
                    "inferred": row["inferred"]})
    return out
