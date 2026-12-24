"""Gem advice through the plug seam (decision 0056; TC-UNCUT-GEM, decision
0094; TC-GEM-UNLOCK, decision 0095).

attach(core):
- hands the item check's card parts two more ctx keys: "plan_gems", a
  callable answering the gems of the Kindler stage the Progression view
  shows (theorycraft/gemadvice.stage_gems over the model's skill rows)
  while the character has that plan in use, else []; and "gem_table", a callable
  answering the cached gems snapshot table beside this core's base list
  (gemadvice.index). The uncut gem card part reads them only on an uncut
  gem press;
- adds the TC-GEM-UNLOCK next-up source to the Progression view
  (progression.add_next_source, gemunlock.next_steps, order
  gemunlock.ORDER_STEP): the plan gems the player's level opens, over the
  leveled table of plug/gemunlock.py (none without the calc component).
It reads the model the progression tick last built and the local cache,
and starts nothing (no Kindler run, no calc). Nothing is sent anywhere.
"""

from .. import gemunlock
from ..theorycraft import gemadvice, progression

ORDER = 125  # after plug/progression.py (ORDER 120) made core.progression
SOURCE = "gem-unlock"


def in_use(core):
    """True while the character being played has a Kindler plan in use
    (decision 0096); a plan that is only generated is nobody's yet."""
    picker = getattr(core, "build_source", None)
    return picker is not None and picker.kindler_tab() is not None


def plan_gems(core):
    """The gems of the Kindler stage shown for the character being played,
    [] unless that character has the plan in use."""
    holder = getattr(core, "progression", None)
    if holder is None:
        return []
    model, owner, _stage, used = holder.shown()
    who = getattr(getattr(core, "builds", None), "character", gemunlock.ANY)
    if (not used or owner != who or not isinstance(model, dict)
            or model.get("source") != "kindler"):
        return []
    return gemadvice.stage_gems(model.get("skills"))


def attach(core):
    path = gemadvice.gems_file(core)
    last_eval = getattr(core, "last_eval", None)
    extra = getattr(last_eval, "ctx_extra", None)
    if isinstance(extra, dict):
        extra["plan_gems"] = lambda: plan_gems(core)
        extra["gem_table"] = lambda: gemadvice.index(path)
    feeder = getattr(core, "gem_unlock", None)  # plug/gemunlock.py, ORDER 122

    def steps(ctx):
        if feeder is None or (ctx.get("source") == "kindler" and not in_use(core)):
            return []
        return gemunlock.next_steps(ctx, feeder.table())
    progression.add_next_source(SOURCE, steps, order=gemunlock.ORDER_STEP)
