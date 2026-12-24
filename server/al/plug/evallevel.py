"""The item check follows the character's level (wave 83 rulings 2 and 4,
decision 0024 amendment 2026-12-24), through the plug seam (decision 0056).

A level-up changes what the character can use and which plan
counts, so the "eval_level" tick hands every new (character, level) to
LastEval.level_changed(), which re-scores the checked items by itself: an
item checked too early turns into an upgrade notice at its level, with no
click. A pass with no change compares two values.

attach() also points LastEval at the gems snapshot for the weight profile
(theorycraft/profile.py) and the tick reads it ahead of the first press, so
no press waits for that parse. Nothing is fetched, written or sent.
"""

import time

from ..theorycraft import gemadvice, profile

ORDER = 140  # after plug/worngap.py (130)
TICK = "eval_level"
WARM_S = 30.0


def attach(core):
    last_eval = getattr(core, "last_eval", None)
    if last_eval is None:
        return
    path = gemadvice.gems_file(core)
    last_eval.gems_file = lambda: path
    due = [0.0]

    def tick():
        now = time.monotonic()
        if now >= due[0]:
            due[0] = now + WARM_S
            profile.index(path)
        return last_eval.level_changed()

    core.add_tick(TICK, tick)
