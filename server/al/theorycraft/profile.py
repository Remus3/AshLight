"""Weight profile: the default stat weights fitted to the build's main skill
(decision 0024 amendment 2026-12-23, ruling 5 of wave 83).

With the calc off an item is scored by hand weights. Those knew nothing of
the build, so attack speed scored for a caster and spell damage for a bow.
The profile comes ONLY from the gem tags of the first enabled active gem in
the build's main skill group (PoB's mainSocketGroup) that is not a utility
gem (a buff, a curse, a move that does not hit), read from the cached
repoe-fork gems snapshot (decision 0009). Never from the class, the
ascendancy, the weapon or a guess: anything unclear keeps the defaults.

- index(path): the snapshot's gems by id, granted skill id and name;
  hot-reloaded, one shared parse, None without a snapshot.
- choose(build, index): the basis, JSON-ready:
  {"basis": "spell" | "attack" | None, "skill": the gem's name,
   "elements": [...], "tags": [...], "why": None or a WHYS code}, and with
  a basis "idle": idle_kinds(), for evaluate's unscored lines.
- apply(doc, choice): a copy of a full weights document with the profile's
  rows. A row the player changed, added or removed always wins. With basis
  None the copy equals the document.
- is_offence(key) / unread_offence(stats, weights): the damage-side lines,
  and those with no row at all (ruling 12's guard). A row at 0 was judged
  ("does nothing for this skill"), so it is not unread.

NEW_ROWS holds the 1.0 wordings the default table lacks. Each size is an
existing default times the ratio Path of Building v0.26.0 measured between
the two lines, rounded; a few are by analogy or judgement, named in the
amendment, and the default sizes themselves are AshLight's judgement
(decision 0004 phase 1). Nothing here computes damage.
"""

import copy
import re
import threading
from pathlib import Path

from .. import hotreload
from . import archetypes
from . import weights as weights_mod

SPELL, ATTACK = "spell", "attack"
ELEMENTS = ("fire", "cold", "lightning", "chaos", "physical")
_ELEMENTAL = ("fire", "cold", "lightning")
_SHOWN_TAGS = ("melee", "projectile", SPELL, ATTACK, "minion")
WHYS = ("no_build", "no_group", "no_gem", "no_data", "unknown_gem", "ambiguous", "no_kind")
NAME_MAX = 80
WATCH_MAX = 4

_SPELL_DAMAGE = "#% increased Spell Damage"
_ALL_SPELLS = "+# to Level of all Spell Skills"
_CRIT, _CRIT_BONUS = "#% increased Critical Hit Chance", "#% increased Critical Damage Bonus"
# where a wording was seen: the repoe-fork export and PoB, or PoB alone
BOTH, POB_ONLY = "repoe-fork stat_translations and PoB ModItem.lua", "PoB ModItem.lua only"


# PoB's medians: chaos as extra is worth twice fire, physical half. Lightning
# measured 1.85 times fire; one size for the three elements is a judgement
_EXTRA = {"chaos": 2.0, "physical": 0.5}


def _new_rows():
    rows = {"#% more Spell Damage": (2.0, _SPELL_DAMAGE, POB_ONLY),
            "#% increased Critical Hit Chance for Spells": (0.5, _CRIT, BOTH),
            "#% increased Critical Spell Damage Bonus": (0.5, _CRIT_BONUS, BOTH)}
    for el in ELEMENTS:
        name = el.capitalize()
        rows[f"+# to Level of all {name} Spell Skills"] = (15.0, _ALL_SPELLS, BOTH)
        rows[f"Gain #% of Damage as Extra {name} Damage"] = (
            _EXTRA.get(el, 1.0), _SPELL_DAMAGE, BOTH)
        if el == "physical":
            rows["Adds # to # Physical Damage to Attacks"] = (
                1.5, "Adds # to # Physical Damage", BOTH)
            continue
        rows[f"#% increased {name} Damage"] = (1.0, _SPELL_DAMAGE, BOTH)
        if el != "chaos":
            rows[f"Adds # to # {name} damage to Attacks"] = (
                1.0, f"Adds # to # {name} Damage", BOTH)
    return rows


# {stat key: (size, the default row it is sized from, where the wording is)}
NEW_ROWS = _new_rows()

_MELEE_LEVELS = "+# to Level of all Melee Skills"
_PROJECTILE_LEVELS = "+# to Level of all Projectile Skills"
# rows that do nothing for a spell: attack-only lines and weapon-local ones
_NOT_SPELL = ("#% increased Attack Speed", "+# to Accuracy Rating",
              "#% increased Physical Damage", "Adds # to # Physical Damage",
              "Adds # to # Fire Damage", "Adds # to # Cold Damage",
              "Adds # to # Lightning Damage", "Adds # to # Chaos Damage",
              "Adds # to # Physical Damage to Attacks", "Adds # to # Fire damage to Attacks",
              "Adds # to # Cold damage to Attacks", "Adds # to # Lightning damage to Attacks",
              "Adds # to # Chaos Damage to Attacks", "#% increased Attack Damage",
              "#% increased Elemental Damage with Attacks", "#% increased Damage with Bow Skills",
              "#% increased Critical Hit Chance for Attacks",
              "#% increased Critical Damage Bonus for Attack Damage",
              "+# to Level of all Attack Skills")
_NOT_ATTACK = ("#% increased Cast Speed", _SPELL_DAMAGE, "#% more Spell Damage",
               "#% increased Spell Physical Damage", _ALL_SPELLS,
               "#% increased Critical Hit Chance for Spells",
               "#% increased Critical Spell Damage Bonus",
               "Adds # to # Fire Damage to Spells", "Adds # to # Cold Damage to Spells",
               "Adds # to # Lightning Damage to Spells")


# --- the snapshot -------------------------------------------------------------------

def _norm(name):
    return " ".join(name.lower().split()) if isinstance(name, str) else ""


def index_from_doc(doc):
    """{"ids", "skills": {lower id: row}, "names": {name: [rows]}} of a gems
    document, or None when it holds no gem. row: {"name", "support",
    "tags" (frozenset), "cut" (an uncut gem can make it)}."""
    ids, skills, names = {}, {}, {}
    for gid, entry in doc.items() if isinstance(doc, dict) else ():
        tags = entry.get("tags") if isinstance(entry, dict) else None
        if not isinstance(tags, list):
            continue
        name = archetypes._gem_name(entry)
        if name is None:
            continue
        tags = frozenset(t.strip().lower() for t in tags if isinstance(t, str))
        row = {"name": name, "tags": tags, "cut": bool(entry.get("crafting_types")),
               "support": "support" in tags or entry.get("gem_type") == "support"}
        ids[str(gid).lower()] = row
        granted = entry.get("grants_skills")
        for sid in granted if isinstance(granted, list) else ():
            if isinstance(sid, str):
                skills.setdefault(sid.lower(), row)
        names.setdefault(_norm(name), []).append(row)
    return {"ids": ids, "skills": skills, "names": names} if ids else None


_watch_lock = threading.Lock()
_watches = {}


def index(path=None):
    """index_from_doc() of the cached gems snapshot (`path`:
    gemadvice.gems_file(core); default the sidecar cache), re-read on
    change with the last good copy kept; None when it is missing."""
    target = Path(path) if path is not None else archetypes.gems_path()
    with _watch_lock:
        watch = _watches.get(target)
        if watch is None:
            if len(_watches) >= WATCH_MAX:
                _watches.pop(next(iter(_watches)))
            watch = _watches[target] = hotreload.Watched(
                target, None, name="skill gem tags", default=None, registry=False,
                check=hotreload.check_json(archetypes.GEMS_MAX_BYTES),
                from_doc=index_from_doc, share=True)
    return watch.get()


# --- the choice ---------------------------------------------------------------------

def _rows_of(gem, idx):
    """The snapshot rows a build gem may be: one by gem id or granted skill
    id, else every gem of that name (the craftable ones when any is)."""
    for table, key in ((idx["ids"], gem.gem_id), (idx["skills"], gem.skill_id)):
        row = table.get(key.lower()) if isinstance(key, str) else None
        if row is not None:
            return [row]
    rows = idx["names"].get(_norm(gem.name)) or []
    return [r for r in rows if r["cut"]] or rows


def _is_support_id(gem):
    return ((gem.skill_id or "").startswith("Support")
            or "/supportgem" in (gem.gem_id or "").lower())


def _is_utility(row):
    """A buff, a curse or a move that does not hit. Its spell or attack tag
    says how it is used, not what the build deals damage with (Barrage is a
    buff and a spell). An attack that also buffs is one only when it is
    persistent or a warcry (the heralds). A move with the attack tag or an
    element hits. A minion gem never is one: passing over it could weigh a
    minion build for a later spell, and no basis is only "unsure"."""
    tags = row["tags"]
    if "minion" in tags:
        return False
    if "curse" in tags or ("buff" in tags and (
            ATTACK not in tags or tags & {"persistent", "warcry"})):
        return True
    return (
        "travel" in tags and ATTACK not in tags and not tags & set(ELEMENTS))


def idle_kinds(build, idx):
    """The kinds of lines no enabled gem of the build can use, of "minion",
    "allies" and "trap"; [] as soon as one gem is not known."""
    tags = set()
    for group in build.skills:
        for gem in group.gems if group.enabled else ():
            if not gem.enabled:
                continue
            found = _rows_of(gem, idx)
            if not found:
                return []
            tags.update(*(r["tags"] for r in found))
    out = [] if tags & {"minion", "companion"} else ["minion", "allies"]
    return out if "trap" in tags else out + ["trap"]


def _choice(why=None, basis=None, row=None):
    tags = row["tags"] if row else frozenset()
    return {"basis": basis, "skill": row["name"][:NAME_MAX] if row else None,
            "elements": [e for e in ELEMENTS if e in tags],
            "tags": sorted(t for t in _SHOWN_TAGS if t in tags), "why": why}


def choose(build, idx):
    """The weight basis of a build (see the module text). Never raises."""
    if build is None:
        return _choice("no_build")
    if not idx:
        return _choice("no_data")
    n, groups = build.main_skill_index, build.skills
    if not isinstance(n, int) or not 1 <= n <= len(groups) or not groups[n - 1].enabled:
        return _choice("no_group")
    passed = None  # the first utility gem: named when nothing else decides
    for gem in groups[n - 1].gems:
        if not gem.enabled or _is_support_id(gem):
            continue
        rows = _rows_of(gem, idx)
        if not rows:
            return _choice("unknown_gem")  # it may be the main skill: never skipped
        if all(r["support"] for r in rows):
            continue
        if all(_is_utility(r) for r in rows):
            passed = passed or rows[0]
            continue
        if len({(r["tags"], r["support"]) for r in rows}) > 1:
            return _choice("ambiguous")
        row = rows[0]
        kinds = row["tags"] & {SPELL, ATTACK}
        if len(kinds) == 1 and "minion" not in row["tags"]:
            return dict(_choice(None, next(iter(kinds)), row), idle=idle_kinds(build, idx))
        return _choice("ambiguous" if kinds else "no_kind", None, row)
    return _choice("no_kind", None, passed) if passed else _choice("no_gem")


# --- the rows -----------------------------------------------------------------------

def rows(choice):
    """{stat key: weight} the profile sets over the defaults ({} for no
    basis)."""
    basis, elements = choice["basis"], choice["elements"]
    if basis not in (SPELL, ATTACK):
        return {}
    out = {k: size for k, (size, _twin, _source) in NEW_ROWS.items()}
    out.update(dict.fromkeys(_NOT_SPELL if basis == SPELL else _NOT_ATTACK, 0))
    for el in ELEMENTS:
        levels = f"+# to Level of all {el.capitalize()} Spell Skills"
        damage = f"#% increased {el.capitalize()} Damage"
        if basis == ATTACK:
            out[levels] = 0
        if el in elements:
            continue
        if basis == SPELL and elements:
            out[levels] = 0
            if el != "physical":
                out[damage] = 0
            continue
        # added damage may carry it, or the tags name no element: the line
        # stays unread, never worthless
        if basis == SPELL:
            del out[levels]
        out.pop(damage, None)
    if basis == SPELL and elements and not set(elements) & set(_ELEMENTAL):
        out["#% increased Elemental Damage"] = 0
    for tag, key in (("melee", _MELEE_LEVELS), ("projectile", _PROJECTILE_LEVELS)):
        if tag not in choice["tags"]:
            out[key] = 0
    return out


def apply(doc, choice):
    """A copy of a full weights document (WeightsStore.get()) with the
    profile's rows; the player's own rows stay as they are."""
    out = copy.deepcopy(doc)
    table = out["weights"]
    mine = {k.lower() for k in weights_mod.overrides_of(doc)["weights"]}
    for key, weight in rows(choice).items():
        if key.lower() not in mine:
            table[key] = weight
    if choice.get("idle"):
        out["idle"] = list(choice["idle"])
    return out


# --- unread offence lines (ruling 12) -----------------------------------------------

# checked against every wording of the cached modifier data (decision 0024
# amendment, "Offence lines"; tests/tc_profile_evidence.py lines)
_OFFENCE = re.compile(
    r"damage|critical|penetrate|accuracy|\bspirit\b|to level of\b|culling strike"
    r"|always hits|explode|\b(attack|cast|skill|reload|throwing) speed"
    r"|attack(, cast)? and movement speed|additional (arrow|bolt|projectile)|aftershock"
    r"|\bbreaks? .*\barmour|armour break|broken armour|empower|poisons you inflict"
    r"|activate a second time|\breload a\b|load a bolt"
    r"|cooldown (recovery|uses?\b)|to cooldown\b"
    r"|\b(chain|fork|pierce)\b"
    r"|(chance to|magnitudes? of|effect of|inflict|always|causes) .*"
    r"\b(ailments|bleeding|ignite|poison|shock)\b"
    r"|ignite magnitude|(ignite|poison|bleeding) duration|duration of .*\b(ailments|ignite)\b"
    r"|aggravate|^poison |poisons? .*at the same time|exposure|withered|impale"
    r"|\bintimidate|\bcrush|curse enemies|curse magnitudes|quality of all skills"
    r"|decimating strike|flammability magnitude|\b(enemies|hits)\b.*\bresistances?\b", re.I)
# defensive words inside a line, cut out before the look above: "increased
# Spell Damage per #% Chance to Block Attack Damage" is still offence
_DEFENCE_WORDS = re.compile(
    r"chance to block (projectile )?(attack )?damage|while leeching|damage reduction"
    r"|applies to elemental damage", re.I)
# lines that are defence, recovery or about the character as the target
_NOT_OFFENCE = re.compile(
    r"damage (is |from hits (is )?)?taken|damage from (blocked|deflected) hits"
    r"|(?<!by )\byou take\b|damage blocked|blocking damage|leech|against you|hits on you"
    r"|\b(duration|inflicted|(duration|effect|magnitude) of .*) on you\b|\bavoid\b"
    r"|when hit\b|pierce you|^reflects|reflected to you|shock attackers|to flee"
    r"|socketed gems are supported", re.I)
_ENEMY_TAKES = re.compile(r"damage taken (to enemies|by chill)|withered you inflict", re.I)


def is_offence(key):
    """True for a stat key on the damage side: damage, skill levels, attack,
    cast, reload or throwing speed, critical hits, Spirit, "Gain as Extra",
    penetration, accuracy, extra projectiles, chains and pierces, damaging
    ailments, cooldowns, empowered attacks and what makes enemies take more
    (exposure, broken armour); minion and ally lines too.
    Damage taken, leech and block chance are not, nor are indirect lines
    (area, stun and freeze buildup, charges, Rage, costs)."""
    if not isinstance(key, str) or not _OFFENCE.search(_DEFENCE_WORDS.sub(" ", key)):
        return False
    return not _NOT_OFFENCE.search(_DEFENCE_WORDS.sub(" ", key)) or bool(_ENEMY_TAKES.search(key))


def unread_offence(stats, weights):
    """The offence keys of evaluate.stats_of() that no row covers, sorted.
    `weights`: the document or bare table that scored the item. A default
    row missing from a document was removed by the player, so it is not
    unread; a bare table has no such rows."""
    table = weights["weights"] if isinstance(weights.get("weights"), dict) else weights
    known = {k.lower() for k in table}
    if table is not weights:
        known |= {k.lower() for k in weights_mod.DEFAULT_WEIGHTS}
    return sorted((k for k in stats if k.lower() not in known and is_offence(k)),
                  key=lambda k: (k.lower(), k))
