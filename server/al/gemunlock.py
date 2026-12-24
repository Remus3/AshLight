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
twin). The gems belong to one character: a level-up of another one (the first
line after a relog comes before the plans are swapped) waits until that
character's own plan is fed. A Kindler stage that brings in a gem whose level
has already passed names it once too, when the plan first reaches it. A
level-up can itself move the plan to its next stage, before or without a zone
line: the gems it opens there are named once as well (GEM-STAGE-RELOG). No
plan, no snapshot, no calc, or a gem with no known level (every support,
every tier 1 gem): nothing. Stdlib only; the caller holds the state lock.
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


ANY = object()      # the gems of a caller that names no character
MAX_CHARS = 32      # characters whose shown gems are remembered


class GemUnlock:
    """The plan gems, whose they are, the leveled table and the last unlock
    shown ({"at", "level", "names", "stage"}, None before one; "names" holds
    the rows of unlocked(), which text/gemunlock.py words; "stage" True when a
    plan stage, not a level-up, brought them)."""

    def __init__(self):
        self.gems = []
        self.index = None
        self.owner = ANY
        self.stage = None    # (plan key, stage index or None: no zone placed it yet)
        self.last = None
        self._up = None      # the last level-up on a Kindler plan, see _level_up
        self._wait = None    # (character, prev, level): its plan is not fed yet
        self._chars = {}     # character -> {"said": gem keys, "mark": see _entered}

    def set(self, gems=False, index=False, owner=ANY, stage=None):
        """Any of the plan gem names and the leveled table; an argument left
        out keeps its value. With gems, `owner` is the character the plan
        belongs to and `stage` its place in a Kindler plan. True on a change."""
        if gems is not False:
            self.owner, self.stage = owner, stage
        new_gems = self.gems if gems is False else [
            g for g in (gems or ())[:MAX_GEMS] if isinstance(g, str) and g]
        new_index = self.index if index is False else (
            index if isinstance(index, dict) and index else None)
        if new_gems == self.gems and new_index is self.index:
            return False
        self.gems, self.index = new_gems, new_index
        return True

    def _mine(self, name):
        return self.owner is ANY or (name is not None and self.owner == name)

    def _char(self, name):
        got = self._chars.pop(name, None) or {"said": set(), "mark": None}
        self._chars[name] = got  # newest use last
        while len(self._chars) > MAX_CHARS:
            del self._chars[next(iter(self._chars))]
        return got

    def _say(self, name, level, rows, now, stage=False):
        """Record the rows not shown to this character yet; those rows."""
        said = self._char(name)["said"]
        rows = [r for r in rows if gemadvice.norm(r["name"]) not in said]
        if rows:
            said.update(gemadvice.norm(r["name"]) for r in rows)
            self.last = {"at": now, "level": level, "names": list(rows), "stage": stage}
        return rows

    def on_level(self, prev, level, now, name=None):
        """The player's own level-up: the unlocked() rows (recorded as the
        last unlock), or [] (the last unlock stays). A line that repeats the
        level opens nothing; a lower level is a new character of that name."""
        if prev is not None and level is not None:
            if level == prev:
                return []
            if level < prev:
                self._chars.pop(name, None)
                prev = None
        if not self._mine(name):
            if self._wait is not None and self._wait[0] == name:
                prev = self._wait[1]
            self._wait = (name, prev, level)
            return []
        self._wait = None
        up = self._up
        if up is not None and not up["fed"] and self._is_up(name, prev):
            prev = up["prev"]  # two level-ups before one feed
        self._level_up(name, prev, level, fed=False)
        return self._say(name, level, unlocked(prev, level, self.gems, self.index), now)

    def _level_up(self, name, prev, level, fed):
        """Keep the level-up: it can move a Kindler plan to its next stage,
        whose gems come only with a later feed. A build has no stages."""
        self._up = None if self.stage is None else {
            "name": name, "prev": prev, "level": level, "plan": self.stage[0], "fed": fed}

    def _is_up(self, name, level):
        """True while the kept level-up is `name`'s to `level`, on this plan."""
        up = self._up
        return (up is not None and self.stage is not None
                and (up["name"], up["level"], up["plan"]) == (name, level, self.stage[0]))

    def settle(self, name, level, now):
        """After set(): the rows of `name`'s level-up that waited for this
        plan, or that moved the plan to this stage, else of a stage the plan
        just reached; [] mostly."""
        if self._wait is not None and self._wait[0] != name:
            self._wait = None
        if not self._mine(name):
            return []
        rows = []
        if self._wait is not None:
            _name, prev, at_level = self._wait
            self._wait = None
            self._level_up(name, prev, at_level, fed=True)
            rows = self._say(name, at_level, unlocked(prev, at_level, self.gems, self.index), now)
        elif self._is_up(name, level) and not self._up["fed"]:
            self._up["fed"] = True
            rows = self._say(name, level, self._opened(), now)
        if rows:
            return rows
        fresh = self._entered(name, level)
        if not fresh:
            return []
        return self._say(name, level, unlocked(1, level, fresh, self.index), now, stage=True)

    def _opened(self):
        """The unlocked() rows of the kept level-up in the gems fed now."""
        return unlocked(self._up["prev"], self._up["level"], self.gems, self.index)

    def _entered(self, name, level):
        """The gems a Kindler plan's stage adds the first time the plan goes
        past every stage shown so far. The first stage seen of a plan is where
        the player already is, so it adds only what the level-up before it
        opened (a level line that came before any zone line); a stage no zone
        placed yet adds none."""
        if self.stage is None or self.stage[1] is None:
            return []
        plan, i = self.stage
        char = self._char(name)
        mark = char["mark"]
        if mark is None or mark[0] != plan:
            char["mark"] = (plan, i, frozenset(self.gems))
            return [r["name"] for r in self._opened()] if self._is_up(name, level) else []
        if i <= mark[1]:
            return []
        char["mark"] = (plan, i, mark[2] | frozenset(self.gems))
        return [g for g in self.gems if g not in mark[2]]
