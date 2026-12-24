"""KINDLER-ENGINE (decision 0081 points 2 to 5, 12 and 13): Kindler's
candidates, their Path of Building scores and the fixed ranking.

One Generate click (server/al/plug/kindler.py) runs `Engine.generate` for
one tab of the Kindler store (theorycraft.genstore). The engine:

1. Picks a bounded candidate set from the resolved template table
   (theorycraft.archetypes; unknown node ids already dropped): templates of
   the tab's class (any class while it is empty), none carrying a toggle
   the tab says "no" to, none of another defence than the tab's (unless
   "unsure"), with "no uniques" on none that needs a unique (KINDLER-NO-
   UNIQUES, decision 0115 point 6: those are named in the result's
   "needs_unique" rows instead, never silently hidden; AshLight composes
   no unique item, so no item swap is left to filter), ordered by how many
   of the tab's "yes" toggles they cover
   (most first), then template id. Each template gives one variant per
   skill of its scored stage (variant i = skill i is the main skill), in
   authored order. At most MAX_CANDIDATES in all.
2. The scored stage is the one the plan page and Play show
   (kindlerplan.current_stage: the player's place, else the first stage
   that ends at or above the level); with neither known the last stage (the template's endgame stage when it has one, decision 0115).
3. Composes each candidate as PoB XML (compose_xml): the class and the
   ascendancy by the cached GGG tree export's own class index and
   ascendancy id (never guessed; no export means nothing is composed), the
   stage's plan level, the passive prefix and ascendancy nodes of every
   stage up to it on PoB's tree TREE_VERSION, the stage's skills with their
   supports by gem name at quality 0, and a Config set. KINDLER-TRUTH
   (decision 0081 amendment 2026-12-23): each gem has the gem level the
   stage authors (gem_levels), else the highest one a character of the
   stage's level can use (gem_level_at); the Config holds PoB's own
   elemental resistance penalty of the stage's act and ticks only the
   quest rewards of areas up to the stage's level (config_inputs).
   The one item composed is the template's authored weapon base
   (KINDLER-WEAPON-BASE), a plain normal item in WEAPON_SLOT, and only when
   the cached base_items snapshot names it as a weapon base (checked by
   archetypes.resolve; never guessed). Without it an attack skill has no
   weapon and PoB scores 0 DPS. No other item is composed. A skill gem
   whose name PoB holds under several weapon variants (Mace Strike) also
   carries PoB's skillId attribute when archetypes.resolve found the one
   variant of the weapon's class in the pinned PoB Gems.lua
   (KINDLER-GEM-VARIANT, theorycraft.pobtext); otherwise the gem is
   written by name only, never guessed.
4. Scores them one at a time through the calc callable of decision 0024
   (calcwire: the bridge's load_build then outputs; no new bridge command)
   inside BUDGET_S. Past the budget the rest are left out and the result
   is labelled partial; a partial result is never cached as final.
5. Ranks by PoB outputs only: each candidate's DPS and EHP as a percent of
   the best candidate's, blended by delta.combined (the fixed 50/50 blend
   of decision 0024); ties by template id ascending, then variant index
   ascending. No random source; the clock decides only the budget cut.
6. Keys the result by sha256 of (class, toggle values, archetypes.json
   sha256, PoB pin, tree export version, scored stages). A final result is
   kept in memory per key (CACHE_MAX keys), so a repeat Generate on the
   same inputs answers the same bytes without a calc.

With the calc off (or no tree export) one template is shown, picked by
toggle-match count then template id, labelled not scored, with no DPS or
EHP number (point 5). The result document carries no time; the store's
summary takes the wall time apart.

AshLight owns no calc, no tree search and no optimiser here (decision
0004): the route is the authored list, the numbers are PoB's. Nothing is
read from the game, the clipboard or the screen; nothing is fetched.
"""

import hashlib
import json
import threading
import time
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from .. import hotreload, paths
from ..text import kindler as words
from . import archetypes, delta, genstore, pobtext, treedata

MAX_CANDIDATES = genstore.MAX_CANDIDATES  # decision 0081 point 3
BUDGET_S = 60.0
CACHE_MAX = 16
# KINDLER-TRUTH (decision 0081 amendment 2026-12-23). Every value here is
# checked against the pinned PoB checkout by tests/test_kindler_truth.py.
# The tree the authored routes (archetypes.json) and the cached export are
# on. PoB loads its oldest tree, 0_1, for a Spec without a treeVersion.
TREE_VERSION = "1_0"
# The character level a skill gem of level 1, 2, ... 20 needs: PoB's
# levelRequirement (src/Data/Skills), one progression for the plan's gems.
GEM_LEVEL_NEEDS = (0, 3, 6, 10, 14, 18, 22, 26, 31, 36,
                   41, 46, 52, 58, 64, 66, 72, 78, 84, 90)
# The first area level of acts 1 to 6 and of the endgame (snapshot:
# world_areas), and PoB's "Elemental Resistance penalty" for each.
ACT_STARTS = (1, 16, 33, 46, 54, 61, 65)
ACT_PENALTIES = (0, -10, -20, -30, -40, -50, -60)
# PoB's quest reward check boxes, on by default: (Config name, area level).
# Its reward lists with a choice default to nothing and are left alone.
QUEST_REWARDS = (
    ("questAct 1ClearfellBeira", 2),
    ("questAct 1FreythornKing In The Mists", 11),
    ("questAct 1Ogham ManorCandlemass", 15),
    ("questAct 2Spires of DesharSisters of Garukhan Shrine", 30),
    ("questAct 3Azak BogIgnagduk", 36),
    ("questAct 3Jiquani's MachinariumBlackjaw", 37),
    ("questAct 4Eye of HinekoraSilent Hall", 51),
    ("questInterlude 2Khari CrossingMolten Shrine", 61),
    ("questInterlude 3Kriar VillageLythara", 61),
)
# KINDLER-RAIN-OVERLAP (decision 0081 amendment 2026-12-24): skills whose
# one PoB hit does not stand for the skill (Rain of Arrows: a hit every
# 0.12 s; Orb of Storms: one hit per cast, a bolt every 4 s in its data).
# Their numbers cannot be ranked against other skills.
OVERLAP_SKILLS = frozenset({"Rain of Arrows", "Orb of Storms"})
BAND_SIZE = 10
BAND_ALL = "all"
DEFENCE = {"life": "life", "energy_shield": "es", "hybrid": "hybrid"}
TABLE_MAX_BYTES = archetypes.MAX_BYTES
WEAPON_SLOT = "Weapon 1"

# result words (the page says them in plain words; no sentence here)
NO_MATCH = "no_match"
CALC_OFF = "calc_off"
NO_TREE = "no_tree"
NO_SCORE = "no_score"
STATES = ("started", "running", "done", "none")


# --- inputs -----------------------------------------------------------------

def _load_table(path):
    """(validated table, sha256 of the file bytes)."""
    p = Path(path)
    if p.stat().st_size > TABLE_MAX_BYTES:
        raise ValueError("template table too large")
    raw = p.read_bytes()
    return archetypes.validate(json.loads(raw.decode("ascii"))), \
        hashlib.sha256(raw).hexdigest()


def _load_tree(path):
    """(TreeData, TreeGraph, sha256 of the export bytes) from one parse."""
    p = Path(path)
    if p.stat().st_size > treedata.MAX_BYTES:
        raise ValueError("tree file too large")
    raw = p.read_bytes()
    doc = json.loads(raw)
    return treedata.parse(doc), archetypes.tree_graph(doc), \
        hashlib.sha256(raw).hexdigest()


def _load_gems(path):
    p = Path(path)
    if p.stat().st_size > archetypes.GEMS_MAX_BYTES:
        raise ValueError("gems file too large")
    return archetypes.gem_index(json.loads(p.read_bytes()))


def _load_bases(path):
    p = Path(path)
    if p.stat().st_size > archetypes.BASES_MAX_BYTES:
        raise ValueError("base_items file too large")
    return archetypes.base_index(json.loads(p.read_bytes()))


def pob_pin(pins_path=None):
    """The pinned PoB commit of config/tc_pins.json, "" when unreadable."""
    try:
        doc = json.loads(Path(pins_path or paths.tc_pins_file()).read_text(encoding="ascii"))
        commit = doc["pob2"]["commit"]
        return commit if isinstance(commit, str) else ""
    except (OSError, ValueError, KeyError, TypeError):
        return ""


class Sources:
    """The template table, the tree export, the gems snapshot and the
    base_items snapshot's weapon bases, each re-read on change (decision
    0042), the last good copy kept."""

    def __init__(self, table_path=None, tree_path=None, gems_file=None, pins_path=None,
                 bases_file=None, variants=None):
        self._table = hotreload.Watched(table_path or archetypes.PATH, _load_table,
                                        name=words.ENGINE_TABLE_NAME,
                                        default=None, registry=False)
        self._tree = hotreload.Watched(tree_path or treedata.default_path(), _load_tree,
                                       name=words.ENGINE_TREE_NAME,
                                       default=None, registry=False)
        self._gems = hotreload.Watched(gems_file or archetypes.gems_path(), _load_gems,
                                       name=words.ENGINE_GEMS_NAME,
                                       default=None, registry=False)
        self._bases = hotreload.Watched(bases_file or archetypes.default_bases(gems_file),
                                        _load_bases,
                                        name=words.ENGINE_BASES_NAME,
                                        default=None, registry=False)
        self._pins = pins_path
        # KINDLER-GEM-LEVELS: the derived gem_details beside the gems file
        self._details = archetypes.GemLevelCheck(archetypes.details_dir(gems_file))
        # KINDLER-GEM-VARIANT: the pinned PoB Gems.lua, read as text
        self._variants = variants if variants is not None else \
            pobtext.GemVariants(pins_path)

    def inputs(self):
        """{"view", "table_sha", "tree", "tree_version", "pin"}; view is the
        resolved table (archetypes.resolve), tree the TreeData or None."""
        table = self._table.get()
        tree = self._tree.get()
        gems = self._gems.get()
        doc, table_sha = table if table else ({}, "")
        data, graph, tree_sha = tree if tree else (None, None, "")
        return {"view": archetypes.resolve(doc, tree=graph, gems=gems,
                                           bases=self._bases.get(),
                                           variants=self._variants.get(),
                                           details=self._details),
                "table_sha": table_sha, "tree": data, "tree_version": tree_sha,
                "pin": pob_pin(self._pins)}

    def gems(self):
        """PROGRESSION-VIEW (decision 0092): the cached gems snapshot's
        index (archetypes.gem_index) or None, the same watch inputs() reads."""
        return self._gems.get()


# --- key, band, candidates ----------------------------------------------------

def level_band(level):
    """"1-10", "11-20", ... for a character level 1 to 100; BAND_ALL when
    it is unknown."""
    if isinstance(level, bool) or not isinstance(level, int) or not 1 <= level <= 100:
        return BAND_ALL
    lo = (level - 1) // BAND_SIZE * BAND_SIZE + 1
    return f"{lo}-{lo + BAND_SIZE - 1}"


def result_key(cls, toggles, table_sha, pin, tree_version, place):
    """sha256 of the six inputs (decision 0081 point 12; `place` is spot(),
    the scored stages), canonical JSON."""
    doc = [cls or "", {k: toggles.get(k, genstore.UNSURE) for k in genstore.TOGGLE_KEYS},
           table_sha or "", pin or "", tree_version or "", place]
    raw = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


def match_count(template, toggles):
    """How many of the tab's "yes" toggles the template covers; None when
    it carries a "no" toggle or another defence than a chosen one."""
    own = set(template["toggles"])
    for key in genstore.TOGGLES:
        if toggles.get(key) == "no" and key in own:
            return None
    want = DEFENCE.get(toggles.get("defence"))
    if want is not None and template.get("defence") not in (None, want):
        return None
    return sum(1 for k in genstore.TOGGLES if toggles.get(k) == "yes" and k in own)


def _fits(templates, cls, toggles):
    out = []
    for t in templates:
        if cls and t["class"].lower() != cls.lower():
            continue
        n = match_count(t, toggles)
        if n is not None:
            out.append((n, t))
    out.sort(key=lambda nt: (-nt[0], nt[1]["id"]))
    return out


def rare_only(toggles):
    """KINDLER-NO-UNIQUES (decision 0115 point 4): the tab's "no uniques"
    toggle is "yes"."""
    return toggles.get(genstore.NO_UNIQUES) == "yes"


def ordered_templates(templates, cls, toggles):
    """[(match count, template)] that pass the filters, most matches first,
    then template id. With "no uniques" on, a template that needs a unique
    (archetypes.needs_unique) is left out here and named by
    needs_unique_rows instead (decision 0115 point 6)."""
    fits = _fits(templates, cls, toggles)
    if rare_only(toggles):
        fits = [nt for nt in fits if not archetypes.needs_unique(nt[1])]
    return fits


def needs_unique_rows(templates, cls, toggles):
    """[{"template", "label"}] of the templates that would fit but need a
    unique, in candidate order; [] unless "no uniques" is on. They stay
    listed with the label "needs a unique", never silently hidden
    (decision 0115 point 6)."""
    if not rare_only(toggles):
        return []
    return [{"template": t["id"], "label": t["label"]}
            for _n, t in _fits(templates, cls, toggles) if archetypes.needs_unique(t)]


def _with_held(doc, templates, cls, toggles):
    held = needs_unique_rows(templates, cls, toggles)
    if held:
        doc["needs_unique"] = held
    return doc


def stage_index(template, here):
    """The scored stage: the one the plan page and Play show for `here`
    (kindlerplan.current_stage: the place first, unless the character has
    outgrown that stage, else the first stage that ends at or above the
    level); the last stage when nothing is known."""
    from . import kindlerplan  # it imports this module
    cur = kindlerplan.current_stage(template, here)
    return cur["stage"] if cur is not None else len(template["stages"]) - 1


def spot(templates, here):
    """The scored stage of every template, the place part of result_key."""
    return ",".join(f"{t['id']}:{stage_index(t, here)}" for t in templates)


def candidates(templates, cls, toggles, here, limit=MAX_CANDIDATES):
    """[{"template", "variant", "stage", "skill"}] in candidate order, at
    most `limit`. Variant i scores skill i of the stage as the main skill;
    a skill on OVERLAP_SKILLS is never the main skill."""
    out = []
    for _n, t in ordered_templates(templates, cls, toggles):
        si = stage_index(t, here)
        skills = t["stages"][si]["skills"]
        for vi, sk in enumerate(skills or [None]):
            if len(out) >= limit:
                return out
            if sk and sk["gem"]["name"] in OVERLAP_SKILLS:
                continue
            out.append({"template": t, "variant": vi, "stage": si,
                        "skill": sk["gem"]["name"] if sk else None})
    return out


# --- PoB XML -------------------------------------------------------------------

class TreeIdsMissing(ValueError):
    """The tree export does not name the template's class or ascendancy."""


def tree_ids(tree, template):
    """(classInternalId, ascendancyInternalId) from the cached GGG export:
    the class's index in its classes list and the ascendancy's export id
    ("" for none). Raises TreeIdsMissing; never guessed."""
    want = template["class"].lower()
    idx = next((i for i, name in enumerate(tree.classes)
                if isinstance(name, str) and name.lower() == want), None)
    if idx is None:
        raise TreeIdsMissing(template["class"])
    asc = template.get("ascendancy")
    asc_id = ""
    if asc:
        asc_id = tree.ascendancy_id(asc)
        if not asc_id:
            raise TreeIdsMissing(asc)
    return idx, asc_id


def gem_level_at(level):
    """The highest skill gem level a character of `level` can use
    (GEM_LEVEL_NEEDS), at least 1."""
    return max(1, sum(1 for need in GEM_LEVEL_NEEDS if need <= level))


def stage_act(stage):
    """1 to 6 for the campaign acts, 7 for the endgame: the act of an act
    stage's trigger, else the act whose areas hold the stage's level."""
    trig = stage["trigger"]
    if trig["kind"] == "act":
        return min(trig["act"], len(ACT_STARTS))
    return max(1, sum(1 for start in ACT_STARTS if start <= stage["level"]))


def config_inputs(stage):
    """[(PoB Config name, value)] of a stage: the resistance penalty of its
    act, and each check-box quest reward on or off. A reward counts from
    the stage whose level reaches its area's; a one-zone stage has none."""
    top = 0 if stage["trigger"]["kind"] == "zone" else stage["level"]
    return [("resistancePenalty", ACT_PENALTIES[stage_act(stage) - 1])] + [
        (name, area_level <= top) for name, area_level in QUEST_REWARDS]


def _config(stage):
    lines = ['\t<Config activeConfigSet="1">', '\t\t<ConfigSet id="1" title="Default">']
    for name, value in config_inputs(stage):
        kind, text = ("boolean", str(value).lower()) if isinstance(value, bool) \
            else ("number", str(value))
        lines.append(f'\t\t\t<Input name={quoteattr(name)} {kind}="{text}"/>')
    return lines + ["\t\t</ConfigSet>", "\t</Config>"]


def _gem(gem, level, skill_id=None):
    """One Gem line by name at `gem`'s authored gem level, else `level`;
    with a checked skill id (KINDLER-GEM-VARIANT) PoB loads that exact
    variant (its own skillId attribute)."""
    sid = f" skillId={quoteattr(skill_id)}" if skill_id else ""
    return (f'\t\t\t\t<Gem nameSpec={quoteattr(gem["name"])}{sid} '
            f'level="{gem.get("gem_level") or level}" '
            f'quality="0" enabled="true" count="1"/>')


def weapon_text(base):
    """A plain normal item of `base` with no mods (PoB reads a normal
    item's name line as its base)."""
    return f"Rarity: NORMAL\n{base}"


def _items(template):
    """The Items block lines: the checked weapon base in WEAPON_SLOT, else
    an empty item set."""
    weapon = template.get("weapon")
    if not (isinstance(weapon, dict) and weapon.get("checked")):
        return ['\t<Items activeItemSet="1">', '\t\t<ItemSet id="1"/>', "\t</Items>"]
    return ['\t<Items activeItemSet="1">', '\t\t<Item id="1">',
            escape(weapon_text(weapon["name"])), "\t\t</Item>",
            '\t\t<ItemSet id="1">',
            f'\t\t\t<Slot name={quoteattr(WEAPON_SLOT)} itemId="1"/>',
            "\t\t</ItemSet>", "\t</Items>"]


def compose_xml(template, stage, variant, ids):
    """PoB XML of one candidate: `stage` is the stage index, `variant` the
    main skill index, `ids` tree_ids(). Passives and ascendancy nodes of
    every stage up to `stage`, in authored order; the template's checked
    weapon base in WEAPON_SLOT; the stage's Config (config_inputs). An endgame stage (KINDLER-ENDGAME-STAGE,
    decision 0115 point 1) is a whole own tree: only its own passives and
    ascendancy nodes."""
    class_idx, asc_id = ids
    stages = template["stages"][:stage + 1]
    if stages[-1].get("kind") == archetypes.ENDGAME:
        stages = stages[-1:]
    nodes = [n for st in stages for n in st["passives"]]
    nodes += [n for st in stages for n in ((st["ascendancy"] or {}).get("nodes") or ())]
    st = stages[-1]
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', "<PathOfBuilding2>",
             f'\t<Build level="{st["level"]}" className={quoteattr(template["class"])} '
             f'ascendClassName={quoteattr(template.get("ascendancy") or "None")} '
             f'mainSocketGroup="{variant + 1}" targetVersion="0_1"/>',
             '\t<Skills activeSkillSet="1" defaultGemLevel="normalMaximum" '
             'defaultGemQuality="0">', '\t\t<SkillSet id="1">']
    for i, sk in enumerate(st["skills"]):
        full = "true" if i == variant else "false"
        lines.append(f'\t\t\t<Skill enabled="true" includeInFullDPS="{full}" '
                     'mainActiveSkill="1" mainActiveSkillCalcs="1" label="">')
        lines.append(_gem(sk["gem"], gem_level_at(st["level"]), sk["gem"].get("skill_id")))
        lines.extend(_gem(s, 1) for s in sk["supports"])  # a support has one level
        lines.append("\t\t\t</Skill>")
    lines += ["\t\t</SkillSet>", "\t</Skills>", '\t<Tree activeSpec="1">',
              f'\t\t<Spec treeVersion="{TREE_VERSION}" classInternalId="{class_idx}" '
              f'ascendancyInternalId={quoteattr(asc_id)} secondaryAscendClassId="0" '
              f'masteryEffects="" nodes="{",".join(str(n) for n in nodes)}"/>',
              "\t</Tree>"] + _items(template) + _config(st) + ["</PathOfBuilding2>", ""]
    return "\n".join(lines)


class _Xml:
    """The build object the calc callable reads (raw_xml only)."""

    def __init__(self, xml):
        self.raw_xml = xml


def score_xml(calc, xml):
    """{"dps", "ehp"} of one PoB XML through the calc callable (decision
    0024: calcwire loads it, then reads PoB's outputs). Raises CalcError."""
    out = delta.outputs(calc, _Xml(xml))
    return {"dps": out["dps"], "ehp": out["ehp"]}


# --- ranking ---------------------------------------------------------------------

def _num(v):
    v = round(float(v), 4)
    return int(v) if v.is_integer() else v


def rank(scored):
    """Scored candidates ({"template", "variant", "dps", "ehp", ...}) with
    "score" set, best first: each output as a percent of the best one's,
    blended by delta.combined (0024's 50/50); ties by template id, then
    variant."""
    if not scored:
        return []
    best = {k: max(c[k] for c in scored) for k in delta.OUTPUTS}
    out = []
    for c in scored:
        pcts = {k: (delta.pct(best[k], c[k]) or 0.0) if best[k] else 0.0
                for k in delta.OUTPUTS}
        out.append(dict(c, score=round(delta.combined(pcts), 4)))
    out.sort(key=lambda c: (-c["score"], c["template"], c["variant"]))
    return out


def scored_label(template, stage_id, variant):
    """words.scored_label of a scored row: the skill `variant` of the stage,
    the checked weapon base alone or no gear. The template's plain label
    when the stage or skill left the table."""
    st = next((x for x in template["stages"] if x["id"] == stage_id), None)
    if st is None or not 0 <= variant < len(st["skills"]):
        return template["label"]
    weapon = template.get("weapon")
    checked = isinstance(weapon, dict) and weapon.get("checked")
    return words.scored_label(template["class"], st["skills"][variant]["gem"]["name"],
                              st["label"], st["level"],
                              weapon["name"] if checked else None)


def _entry(cand, numbers=None):
    t = cand["template"]
    row = {"template": t["id"], "label": t["label"], "variant": cand["variant"],
           "skill": cand["skill"], "stage": t["stages"][cand["stage"]]["id"]}
    if numbers is not None:
        row["label"] = scored_label(t, row["stage"], row["variant"])
        row.update(dps=_num(numbers["dps"]), ehp=_num(numbers["ehp"]))
    return row


def unscored(templates, cls, toggles, key, here, word):
    """The calc-off result: the top template by toggle match, then id; no
    number (decision 0081 points 5 and 12)."""
    band = level_band(here.get("level"))
    order = ordered_templates(templates, cls, toggles)
    if not order:
        return {"key": key, "band": band, "scored": False, "partial": False,
                "candidates": [], "best": None, "note": NO_MATCH}
    t = order[0][1]
    si = stage_index(t, here)
    skills = t["stages"][si]["skills"]
    row = _entry({"template": t, "variant": 0, "stage": si,
                  "skill": skills[0]["gem"]["name"] if skills else None})
    return {"key": key, "band": band, "scored": False, "partial": False,
            "candidates": [row], "best": row, "note": word}


def generate(inputs, tab, level, calc, clock=time.monotonic, budget_s=BUDGET_S,
             limit=MAX_CANDIDATES, here=None):
    """The result document of one Generate for `tab` (a genstore tab) at
    character `level`; `here` (kindlerplan.here_of) adds the place. `calc` is the calc callable or None (calc off)."""
    cls = tab.get("class") or ""
    toggles = dict(genstore.default_toggles(), **(tab.get("toggles") or {}))
    here = here if here is not None else {"level": level}
    templates = inputs["view"]["templates"]
    key = result_key(cls, toggles, inputs["table_sha"], inputs["pin"],
                     inputs["tree_version"], spot(templates, here))
    return _with_held(_generate(templates, cls, toggles, key, here, inputs, calc,
                                clock, budget_s, limit), templates, cls, toggles)


def _generate(templates, cls, toggles, key, here, inputs, calc, clock, budget_s, limit):
    if calc is None:
        return unscored(templates, cls, toggles, key, here, CALC_OFF)
    tree = inputs["tree"]
    if tree is None:
        return unscored(templates, cls, toggles, key, here, NO_TREE)
    cands = candidates(templates, cls, toggles, here, limit)
    if not cands:
        fits = ordered_templates(templates, cls, toggles)
        return unscored(templates, cls, toggles, key, here, NO_SCORE if fits else NO_MATCH)
    deadline = clock() + budget_s
    scored, partial, failed = [], False, 0
    for cand in cands:
        if clock() >= deadline:
            partial = True
            break
        try:
            xml = compose_xml(cand["template"], cand["stage"], cand["variant"],
                              tree_ids(tree, cand["template"]))
            numbers = score_xml(calc, xml)
        except (TreeIdsMissing, delta.CalcError):
            failed += 1
            continue
        scored.append(dict(_entry(cand, numbers)))
    if not scored:
        doc = unscored(templates, cls, toggles, key, here, NO_SCORE)
        doc["partial"] = partial
        return doc
    ranked = rank(scored)
    return {"key": key, "band": level_band(here.get("level")), "scored": True, "partial": partial,
            "candidates": ranked, "best": ranked[0], "failed": failed,
            "note": "partial" if partial else ""}


def dumps(doc):
    """The canonical bytes of a result (repeat runs compare equal)."""
    return json.dumps(doc, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("ascii")


def summary(doc, at):
    """The store's result summary of a result document (genstore
    clean_result fields); None when there is nothing to show."""
    best = doc.get("best")
    if not best:
        return None
    scored = bool(doc.get("scored"))
    out = {"template": best["template"], "at": int(at),
           "dps": best.get("dps") if scored else None,
           "ehp": best.get("ehp") if scored else None,
           "partial": bool(doc.get("partial")), "scored": scored, "key": doc["key"],
           "rules": genstore.SCORE_RULES}
    # decision 0096: the best row's stage and variant, so a restart can
    # restore the plan from the summary (from_summary) with no Generate
    if isinstance(best.get("stage"), str):
        out["stage"] = best["stage"]
    variant = best.get("variant")
    if isinstance(variant, int) and not isinstance(variant, bool)             and 0 <= variant <= genstore.MAX_VARIANT:
        out["variant"] = variant
    return out


def from_summary(summ, templates):
    """ACTIVE-BUILD-PICK (decision 0096): the result document a restart
    restores from a tab's stored summary (genstore clean_result), with no
    calc and no Generate: the best row only, no number, marked "restored";
    None when the summary is gone or its template left the table."""
    if not isinstance(summ, dict) or not summ.get("template"):
        return None
    t = next((x for x in templates if x["id"] == summ["template"]), None)
    if t is None:
        return None
    stage = summ.get("stage")
    if not any(st["id"] == stage for st in t["stages"]):
        stage = t["stages"][-1]["id"] if t["stages"] else None
    summ = genstore.shown_result(summ)  # older scoring rules: no scored name
    variant = summ.get("variant") or 0
    label = (scored_label(t, summ.get("stage"), variant) if summ.get("scored")
             else t["label"])
    row = {"template": t["id"], "label": label, "variant": variant,
           "skill": None, "stage": stage}
    return {"key": summ.get("key") or "", "band": None, "scored": bool(summ.get("scored")),
            "partial": bool(summ.get("partial")), "candidates": [row], "best": row,
            "note": "", "restored": True}


# --- the engine: one run at a time, results kept per key -------------------------

class Engine:
    """One Generate at a time on its own daemon worker. `calc()` returns
    the calc callable or None; `level()` the character level or None,
    `here()` the player's place and level (kindlerplan.here_of);
    `store` is the GenStore whose tab gets the summary."""

    def __init__(self, sources, calc, level, store, clock=time.monotonic,
                 wall=time.time, budget_s=BUDGET_S, here=None):
        self.sources = sources
        self._calc = calc
        self._level = level
        self._here = here or (lambda: {"level": self._level()})
        self.store = store
        self._clock = clock
        self._wall = wall
        self.budget_s = budget_s
        self._lock = threading.Lock()
        self._cache = {}    # key -> final result document (insertion order)
        self._last = {}     # tab id -> last result document (partial too)
        self._running = None  # tab id of the run in flight
        self._thread = None
        self.on_save_error = None

    def _key_of(self, tab):
        inputs = self.sources.inputs()
        toggles = dict(genstore.default_toggles(), **(tab.get("toggles") or {}))
        key = result_key(tab.get("class") or "", toggles, inputs["table_sha"],
                         inputs["pin"], inputs["tree_version"],
                         spot(inputs["view"]["templates"], self._here()))
        return inputs, key

    def last(self, tab_id):
        """The tab's last result document, or None."""
        with self._lock:
            return self._last.get(tab_id)

    def running(self):
        with self._lock:
            return self._running

    def restore(self, tab_id, doc):
        """ACTIVE-BUILD-PICK (decision 0096): set the tab's last result to
        `doc` (from_summary) when this core holds none yet; never a calc,
        never a Generate. True when it was set."""
        if doc is None:
            return False
        with self._lock:
            if tab_id in self._last or self._running == tab_id:
                return False
            self._last[tab_id] = doc
            return True

    def generate(self, tab_id, wait=False):
        """Start one Generate for the tab. ("running", None) while one is in
        flight (this tab's or another's), ("done", doc) for a cached final
        result of the same key, else ("started", None). Raises GenError
        when the tab is gone. wait=True runs it on the caller's thread."""
        tab = self.store.tab(tab_id)
        inputs, key = self._key_of(tab)
        try:
            calc_on = self._calc() is not None
        except Exception:  # noqa: BLE001 - a broken provider reads as off
            calc_on = False
        with self._lock:
            if self._running is not None:
                return "running", None
            # with the calc off a cached PoB result is not shown (point 5)
            hit = self._cache.get(key) if calc_on else None
            if hit is not None:
                self._last[tab_id] = hit
            else:
                self._running = tab_id
        if hit is not None:
            self._publish(tab_id, hit)
            return "done", hit
        if wait:
            self._run(tab_id, tab, inputs)
            return "done", self.last(tab_id)
        self._thread = threading.Thread(target=self._run, args=(tab_id, tab, inputs),
                                        name="al-kindler", daemon=True)
        self._thread.start()
        return "started", None

    def join(self, timeout=None):
        t = self._thread
        if t is not None:
            t.join(timeout)

    def _run(self, tab_id, tab, inputs):
        try:
            try:
                calc = self._calc()
            except Exception:  # noqa: BLE001 - a broken provider reads as off
                calc = None
            doc = generate(inputs, tab, self._level(), calc, clock=self._clock,
                           budget_s=self.budget_s, here=self._here())
            with self._lock:
                self._last[tab_id] = doc
                if doc["scored"] and not doc["partial"]:
                    self._cache[doc["key"]] = doc
                    while len(self._cache) > CACHE_MAX:
                        self._cache.pop(next(iter(self._cache)))
            self._publish(tab_id, doc)
        finally:
            with self._lock:
                self._running = None

    def _publish(self, tab_id, doc):
        summ = summary(doc, self._wall())
        if summ is None:
            return
        count = len(doc["candidates"]) if doc["scored"] else 0
        try:
            self.store.set_result(tab_id, summ, candidates=count)
        except genstore.GenError:
            pass  # the tab was closed meanwhile
        except OSError:
            if self.on_save_error is not None:
                self.on_save_error()
