"""Progression view words (PROGRESSION-VIEW, decision 0092).

The server-composed words of the one Progression view: the next-up strip
steps, the source line, the point lines and the honest "unknown" words.
server/al/theorycraft/progression.py composes them; web/panels/
progression.js shows them as they are (textContent only) and holds only
its own headings and button labels. Copy sheet:
docs/design/copy/progression.md. tests/test_progression.py pins every
template. Every line says what AshLight knows from the build, the plan or
the guide; none claims the player took a passive, slotted a gem, finished
a trial or picked up a book. Pure constants and functions; stdlib only.
"""

# where the view's data comes from (the source line)
SOURCE_POB = "From your pasted build"
SOURCE_POB_SPEC = "From your pasted build, tree {title}"
SOURCE_KINDLER = "From Kindler tab {label}"
# a generated plan this character has not put in use (decision 0096): shown
# on the Progression page only, with no level and no steps
SOURCE_KINDLER_VIEW = "Kindler tab {label}, not in use for this character"
SOURCE_NONE = "No build yet. Paste one on Build and items."
NO_TREE = ("Passive tree data isn't on this computer yet. Turn on web data in "
           "Settings, Reading and web data.")
NO_IDS = "This build's passives don't match the saved tree data. Paste the build again."

# the next-up strip (at most 3 steps, in this order of kinds)
# a Kindler plan's own order, from the passive this level's point is planned
# for; the aim is the plan's next notable or keystone. When that passive is
# itself one, the aim is a new one ("then toward"). An Attribute passive
# stays "Attribute": no word says which one, no template states it.
TAKE_NEXT = "Take next: {names}."
TAKE_NEXT_TOWARD = "Take next: {names}, toward {toward}."
TAKE_NEXT_THEN = "Take next: {names}, then toward {toward}."
NEXT_BAND = "Next tree: {n} more {passives}"
GEM_NOW = "{kind} ready: {name}"
GEM_LATER = "{kind} at level {level}: {name}"
ASC_TRIAL = "After ascendancy trial {trial}: {names}"
ASC_TRIAL_MORE = "After ascendancy trial {trial} (+{n}): {names}"
GEM_WORD = "Gem"
SUPPORT_WORD = "Support"
NOTHING_NEXT = "Nothing new is due at this level."
NOT_IN_USE = ("To follow this plan with this character, open its Kindler tab and pick "
              "Use this plan for Play.")
# a pasted build with one tree holds no order by level (decision 0097)
ONE_TREE = "Your build has one tree, with no order by level."
# ... so its notables are listed by name, A to Z, never as steps
NOTABLES = "Your build's notables, in no order: {names}."
NOTABLES_MORE = "Your build's notables, in no order: {names} and {n} more."
NOTABLE_ONE = "Your build's one notable: {names}."

# the label over the tree picture: what the plan holds, and the points a
# level gives when a pasted tree holds more than those
TREE_LEVEL = "Passive tree: {have} of {total} planned by level {level}."
TREE_ALL = "Passive tree: {total} planned."
TREE_ALL_POINTS = "Passive tree: {total} planned. Points by level {level}: {budget}, plus books."

# the ascendancy box when there is nothing to draw (PROGRESSION-ASC-EMPTY)
ASC_NONE = "No ascendancy in this build yet."
ASC_NONE_PLAN = "No ascendancy in this plan yet."
ASC_NOT_IN_TREE = "{name} isn't in the saved tree data yet."

# point lines
PASSIVES = "Passives: {have} planned by level {level}"
PASSIVES_NO_LEVEL = "Passives: {have} in this tree"
PASSIVES_BUDGET = "{budget} {points} at level {level}, not counting books"
ASC_POINTS = "Ascendancy: {have} planned, {due} after the next trial"
ASC_POINTS_LATER = "Ascendancy: {have} planned, {later} for later trials"
ASC_POINTS_NONE = "Ascendancy: {have} planned"
SPIRIT = "Spirit: {spirit} ({free} free), from Path of Building"
SPIRIT_ONLY = "Spirit: {spirit}, from Path of Building"
WEAPON_SETS = "Weapon set points: {one} on set 1, {two} on set 2"
WEAPON_SETS_3 = "Weapon set points: {one} on set 1, {two} on set 2, {three} on set 3"
BOOKS_ACT = "The guide lists {n} {books} of 2 points in {act}: {zones}"
BOOKS_NONE = "The guide lists no point books in {act}."
BOOKS_UNKNOWN = "Point books show once AshLight knows your act."
LEVEL_UNKNOWN = "level unknown"

# gem timing
UNCHECKED = "unchecked"
READY = "ready"
GEM_LEVEL = "gem level {level}"
NO_FIT = "doesn't fit"
WITH = "with {names}"
NO_SUPPORTS = "no supports linked"
NEED_LEVEL = "from Lv {level}"


def plural(n, one, many):
    """`one` for 1, else `many` (ASCII words, design 0001 P7)."""
    return one if n == 1 else many


def passive_line(names, toward, limit, chars, then=False):
    """The Kindler passive step: `names` in plan order (repeats next to each
    other counted), at most `limit` of them and fewer while the line would
    pass `chars`, then the aim `toward` (None: no aim)."""
    template = (TAKE_NEXT if not toward else TAKE_NEXT_THEN if then else TAKE_NEXT_TOWARD)
    for count in range(limit, 0, -1):
        text = names_line(names, count, template, template, toward=toward)
        if len(text) <= chars:
            break
    return text


def notables_line(names, limit, chars=116):
    """A one-tree build's notables, A to Z, the first `limit` named (fewer
    while the line would pass `chars`) and the rest counted; "" with none."""
    names = sorted(set(names), key=lambda n: (n.lower(), n))
    if not names:
        return ""
    if len(names) == 1:
        return NOTABLE_ONE.format(names=names[0])
    for count in range(min(limit, len(names)), 0, -1):
        shown, rest = ", ".join(names[:count]), len(names) - count
        text = (NOTABLES_MORE.format(names=shown, n=rest) if rest else
                NOTABLES.format(names=shown))
        if len(text) <= chars:
            break
    return text


def tree_label(source, planned, total, level, budget):
    """The words over the tree picture; "" with nothing planned. `planned`
    counts a Kindler plan's passives up to `level`, `total` all of them."""
    if not total:
        return ""
    if source == "kindler" and level is not None:
        return TREE_LEVEL.format(have=planned, total=total, level=level)
    if budget is not None and total > budget:
        return TREE_ALL_POINTS.format(total=total, level=level, budget=budget)
    return TREE_ALL.format(total=total)


def names_line(names, limit, more_template, template, **extra):
    """`template` with the first `limit` names joined by ", ", or
    `more_template` naming how many were left out. A name repeated next to
    itself is said once with its count ("Attribute (2)")."""
    counted = []
    for n in names:
        if not n:
            continue
        if counted and counted[-1][0] == n:
            counted[-1][1] += 1
        else:
            counted.append([n, 1])
    shown = [n if k == 1 else f"{n} ({k})" for n, k in counted[:limit]]
    rest = sum(k for _n, k in counted[limit:])
    joined = ", ".join(shown)
    if rest > 0:
        return more_template.format(names=joined, n=rest, **extra)
    return template.format(names=joined, **extra)
