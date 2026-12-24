"""UTIL-SEARCHSTR-TABLET (decision 0030 amendment): hand the tablet and
relic mod wording to the build view, and have the view read again when a
snapshot refresh rewrote it (no click). Reads one small cached file; no
fetch (theorycraft/endgamemods.py, decision 0009)."""

from pathlib import Path

from ..theorycraft import endgamemods


def attach(core):
    # beside the base list (as plug/iteminfo): the sidecar cache, or a test
    # core's runtime gamedata folder
    path = Path(core.base_names.path).with_name(endgamemods.FILE_NAME)
    pool = endgamemods.Pool(path).watch()
    core.builds.endgame = pool.get

    def tick():
        if pool.changed():
            core.state.bump_calc_rev()

    core.add_tick("tick_endgame_mods", tick)
