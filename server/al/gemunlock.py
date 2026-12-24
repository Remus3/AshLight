"""TC-GEM-UNLOCK (research 0064 G3) and GEM-LEVEL-POB: which gems of the
player's plan the new character level opens.

Inputs are only what the floor allows: the player's own level-up line from
the opted-in Client.txt tail, the gem names of the active build source (the
loaded Path of Building build, enabled groups and gems only, or the current
stage of the Kindler plan in use), each gem's tier from the cached repoe-fork
gems snapshot (DATA-GEMS-SNAP, decision 0009) and the character level that
tier's gem level needs, read as text from the pinned PoB skill files while
the calc component is on (pobtext.GemLevels). All looked up through the one
gem helper theorycraft/gemadvice.py (decision 0095). Nothing is sent to the
game, and nothing says the player owns a gem or meets its attributes.

A gem opens at a level-up from `prev` to `level` when its need L has
prev < L <= level (only L == level when prev is unknown). The state shows at
most one card per level-up and one row in the recent events (the dashboard
twin). No plan, no snapshot, no calc, or a gem with no known level (every
support, every tier 1 gem): nothing. Stdlib only; the caller holds the state
lock.
"""

from .text import gemunlock as words
from .theorycraft import gemadvice, progression

MAX_GEMS = gemadvice.MAX_GEMS
ORDER_STEP = 15  # the next-up strip: after the passive step (10), before the gem one (20)


def build_gems(build):
    """The enabled gem names of a loaded build, each once (case-insensitive),
    in build order; [] without a build."""
    out, seen = [], set()
    for g in gemadvice.pob_gems(build):
        if g["on"] and g["name"].lower() not in seen:
            seen.add(g["name"].lower())
            out.append(g["name"])
    return out


def plan_gems(rows):
    """The gem names of Kindler skill rows, each once, in plan order."""
    out = []
    for g in gemadvice.stage_gems(rows):
        if g["name"] not in out:
            out.append(g["name"])
    return out


def unlocked(prev, level, gems, index):
    """[{"name", "inferred"}] of the gem names whose need the move from
    `prev` to `level` now meets, in plan order; [] when nothing does.
    `index` is gemadvice.with_levels()."""
    rows = [{"name": g, "on": True} for g in gems or () if isinstance(g, str) and g]
    return [{"name": r["name"], "inferred": r["inferred"]}
            for r in gemadvice.unlocked(prev, level, rows, index)]


def next_steps(ctx, index):
    """TC-GEM-UNLOCK next-up source (progression.add_next_source): at a known
    level, one step per plan gem that needs exactly that level, words from
    text/gemunlock.step_lines. For a Kindler plan the gems are the current
    stage's, less the one the plan's own gem step already names."""
    if not isinstance(ctx, dict):
        return []
    level = ctx.get("level")
    if ctx.get("source") == "kindler":
        gems = gemadvice.plan_stage_gems(ctx.get("plan"), ctx.get("stage"))
    elif ctx.get("source") == "pob":
        gems = gemadvice.pob_gems(ctx.get("build"))
    else:
        return []
    rows = gemadvice.unlocked(None, level, gems, index)
    if rows and ctx["source"] == "kindler":
        own = progression._gem_step_kindler(ctx["plan"], ctx.get("stage"), level) or ""
        rows = [r for r in rows if not own.endswith(": " + r["name"])]
    return [{"kind": "gem-unlock", "text": t} for t in words.step_lines(level, rows)]


class GemUnlock:
    """The build gems, the snapshot index and the last unlock shown
    ({"at", "level", "names"}, None before one; "names" holds the rows of
    unlocked(), which text/gemunlock.py words)."""

    def __init__(self):
        self.gems = []
        self.index = None
        self.last = None

    def set(self, gems=False, index=False):
        """Any of the build gem names and the snapshot index; an argument
        left out keeps its value. True on a change."""
        new_gems = self.gems if gems is False else [
            g for g in (gems or ())[:MAX_GEMS] if isinstance(g, str) and g]
        new_index = self.index if index is False else (
            index if isinstance(index, dict) and index else None)
        if new_gems == self.gems and new_index is self.index:
            return False
        self.gems, self.index = new_gems, new_index
        return True

    def on_level(self, prev, level, now):
        """The player's own level-up: the unlocked() rows (recorded as the
        last unlock), or [] (the last unlock stays)."""
        names = unlocked(prev, level, self.gems, self.index)
        if names:
            self.last = {"at": now, "level": level, "names": list(names)}
        return names
