"""TC-GEM-UNLOCK (research 0064 G3, decision 0095) and GEM-LEVEL-POB: feeds
the gem card through the plug seam (decision 0056).

A core tick keeps the state's gem names and gem table current. The names are
the active build source's: the current stage of the Kindler plan the
character has in use, else the loaded build's enabled gems. The table
is the cached repoe-fork gems.json beside the core's base item list
(DATA-GEMS-SNAP, decision 0009; re-read only on a stat change, last good copy
kept) with each gem's character level from the pinned PoB skill files
(pobtext.GemLevels), read only while the calc component is on (decision 0091
conditions) and only while there is a plan, so a player without one never
pays for the parse. Without the calc, or with a missing, changed or
unreadable file, there is no table: no card and no step (`needs_calc`).

Reads only local files and the player's own build; no fetch, nothing sent
anywhere.
"""

from .. import gemunlock
from ..theorycraft import gemadvice, pobtext

ORDER = 122  # after plug/progression.py (120): its tick reads the pass's own model
TICK = "gem_unlock"


class Feeder:
    """Feed the state the plan's gems and the leveled table."""

    def __init__(self, core, levels=None):
        self.core = core
        self.path = gemadvice.gems_file(core)
        self.levels = levels if levels is not None else pobtext.GemLevels()
        self._made = (None, None, None)  # (table, curve, the two joined)
        self._index = (None, None)       # (the joined table, its level_index)

    def curve(self):
        """{gem level: character level}, {} without the calc component."""
        on = getattr(self.core, "tc_calc_enabled", None)
        return self.levels.get() if callable(on) and on() else {}

    def needs_calc(self):
        """True while no gem has a known character level."""
        return not self.curve()

    def table(self):
        """gemadvice.with_levels() of the snapshot, or None."""
        curve = self.curve()
        tab = gemadvice.index(self.path) if curve else None
        if tab is not self._made[0] or curve is not self._made[1]:
            self._made = (tab, curve, gemadvice.with_levels(tab, curve))
        return self._made[2]

    def level_index(self):
        """{lower gem name: {"name", "level"}} of the gems with a known
        level, the shape progression.build_model reads, or None. That view
        has no hedged words, so an inferred gem stays "unchecked" there."""
        tab = self.table()
        if tab is not self._index[0]:
            self._index = (tab, {r["name"].lower(): {"name": r["name"], "level": r["need"]}
                                 for r in tab.values()
                                 if r["need"] is not None and not r["inferred"]}
                           if tab else None)
        return self._index[1]

    def plan(self):
        """(gem names, the character the plan belongs to, (plan key, stage
        index) of a Kindler plan or None), or None while the Progression
        model is still another character's. A Kindler plan counts only while
        that character has it in use (ruling 11, decision 0096)."""
        builds = self.core.builds
        who = getattr(builds, "character", gemunlock.ANY)
        holder = getattr(self.core, "progression", None)
        model, owner, stage, in_use = (holder.shown() if holder is not None
                                       else (None, who, None, False))
        if owner != who:
            return None
        if isinstance(model, dict) and model.get("source") == "kindler":
            return (gemunlock.plan_gems(model.get("skills")) if in_use else []), who, stage
        return gemunlock.build_gems(getattr(builds, "build", None)), who, None

    def tick(self):
        got = self.plan()
        if got is not None:
            names, owner, stage = got
            self.core.state.set_gem_unlock(gems=names, index=self.table() if names else None,
                                           owner=owner, stage=stage)


def attach(core):
    core.gem_unlock = Feeder(core)
    core.add_tick(TICK, core.gem_unlock.tick)
