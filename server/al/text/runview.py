"""Act split, map run and death recap text (TEXT-GATE-RUN-EMPTY).

The words of the Run tab's Act times card (empty state, zone level notes,
the partial-split note), the Maps card (empty state, average, rate and
deaths lines) and the Deaths card (empty state, worst zone, deaths from
before AshLight read the log, one line per death). The numbers come from
server/al/acts.py and server/al/runs.py; this module only words them, and
those modules re-export the constants under their old names.
Templates: docs/design/copy/runview.md, edited in both places together;
tests/test_util_runs.py pins every sentence exactly. Pure functions and
constants; stdlib only.
"""

# RUN-NO-DEAD-ENDS (research 0042 R4): no script for a player task; the
# supervisor fetches the game data by itself while web data is on
# (DATA-SNAP-AT-START), so the words name the switch and its place.
ACT_EMPTY_TEXT = ("No act times yet. They start by themselves when you enter a "
                  "campaign zone.")
NO_LEVELS_TEXT = ("Zone levels aren't downloaded yet. AshLight fetches them by "
                  "itself while \"Use web data\" is ticked under Settings, Reading "
                  "and web data.")
NO_ZONES_TEXT = "Zone levels show here while you are in a campaign act."
# UTIL-1.0-FIXTURES: the player is in an act the downloaded table has no
# rows for (Acts 5-6 before the repoe-fork snapshot is refreshed, research
# 0021); NO_ZONES_TEXT would wrongly say they are not in an act.
ACT_NO_LEVELS_TEXT = ("Zone levels for {act} aren't downloaded yet. They "
                      "show here once the game data has them. AshLight "
                      "fetches newer game data by itself, at most once a "
                      "day, while web data is on.")
PARTIAL_TEXT = "partial: counted from the first zone AshLight saw"

# RUN-SPLIT-PB: the Run tab's line for an act this character has finished
# only in this run, compared with the fastest saved run of that act with
# any other of the player's characters (labelled as such; local only).
ANY_FASTER = "{gap} faster than other chars"
ANY_SLOWER = "{gap} slower than other chars"
ANY_SAME = "same as other chars' best"

MAPS_EMPTY_TEXT = ("No maps yet. Map times start by themselves when you "
                   "open a map.")
DEATHS_EMPTY_TEXT = ("No deaths this session. Each one shows here with its "
                     "zone and level.")


def _plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def act_no_levels_text(act):
    """The zone level note for an act label ('Act 5') the table lacks."""
    return ACT_NO_LEVELS_TEXT.format(act=act)


def any_best_text(gap, delta_s):
    """'1:40 slower than other chars' (this run against the fastest saved
    run of the act by another character); delta_s under one second either
    way reads ANY_SAME."""
    if abs(delta_s) < 1:
        return ANY_SAME
    return (ANY_SLOWER if delta_s > 0 else ANY_FASTER).format(gap=gap)


def avg_text(avg_clock, done):
    """'Average map: 2:30 over 2 finished maps.'"""
    return f"Average map: {avg_clock} over {_plural(done, 'finished map')}."


def rate_text(per_hour):
    """'3.2 maps per hour since the first map.'"""
    return f"{per_hour:.1f} maps per hour since the first map."


def map_deaths_text(deaths):
    """'2 deaths in maps.' or 'No deaths in maps.'"""
    if deaths:
        return _plural(deaths, "death") + " in maps."
    return "No deaths in maps."


def worst_text(zone, n):
    """'Most deaths: Crypt (2).'"""
    return f"Most deaths: {zone} ({n})."


def _before(earlier):
    return f"{_plural(earlier, 'death')} came before AshLight started reading"


def earlier_empty_text(earlier):
    """The Deaths card's empty state when the restored count has deaths
    with no details (LIVE-RESUME restores the count only)."""
    return (f"{_before(earlier)}, so their zones aren't known. New deaths show "
            "here with their zone and level.")


def earlier_text(earlier):
    """'2 deaths came before AshLight started reading.' under the rows."""
    return f"{_before(earlier)}."


def death_text(zone, area_level, level, zone_clock):
    """One death row: 'Died in Crypt (area level 65) at level 72, 3:12
    into the zone.'; each unknown part is left out."""
    text = "Died"
    if zone:
        text += f" in {zone}"
        if isinstance(area_level, int):
            text += f" (area level {area_level})"
    if isinstance(level, int):
        text += f" at level {level}"
    if zone and zone_clock is not None:
        text += f", {zone_clock} into the zone"
    return text + "."
