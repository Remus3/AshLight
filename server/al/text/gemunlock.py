"""TC-GEM-UNLOCK (research 0064 G3, decision 0095) and GEM-LEVEL-POB: the gem
card, its event row and its Progression next-up steps.

Copy sheet: docs/design/copy/gemunlock.md. The card (overlayview
CARD_HOLDERS "gem") answers first: line 1 says how many gems of the plan the
new level opens, line 2 and line 3 name them, each inside the 26-character
card line (CARD_LINE, design 0001 section 9 rule 6). When the plan's passive
for this level is known, text/levelcard.py words the card instead (decision
0014 amendment 2026-12-24). The recent events row,
its dashboard twin, names up to ROW_NAMES gems. The next-up steps
(theorycraft/progression.add_next_source) name one gem each, at most
STEPS_MAX, inside STEP_CHARS. No line says the player owns a gem or meets its
attributes: the names are the plan's, the level Path of Building's. A gem
whose cut AshLight only infers ("inferred", decision 0094) is hedged. Pure
functions and constants; stdlib only.
"""

from .common import CARD_LINE
from .overlaycard import clip

HEAD_ONE = "Plan gem at level {level}"
HEAD_MANY = "{n} plan gems at level {level}"
MORE_LINE = "and {n} more"
MORE_CHECK = "and {n} more (check in game)"  # the row, an inferred gem among them
CHECK_LINE = "Check: {name}"  # an inferred gem on the card
ROW_TEXT = "Level {level} opens your plan's {names}; attributes are not checked."
ROW_CHECK = "{name} (check in game)"  # an inferred gem in the row
# a Kindler stage that brings gems whose level has passed
HEAD_STAGE_ONE = "New plan stage: 1 gem"
HEAD_STAGE_MANY = "New plan stage: {n} gems"
ROW_STAGE = ("Your plan's new stage adds {names}, already open at level {level}; "
             "attributes are not checked.")
ROW_NAMES = 2  # names a row lists before "and N more"
# the Progression view's note: without the calc, and with a pasted build's levels
NEED_CALC = "Gem levels need the calc."
LEVELS_FROM = "Gem levels: Path of Building. Attributes are not checked."


def _ascii(name):
    """A gem name as one ASCII line: non-ASCII characters dropped."""
    return " ".join("".join(c for c in str(name) if 32 <= ord(c) < 127).split())


def _rows(names):
    """[(name, inferred)] of gem rows ({"name", "inferred"}) or plain names."""
    out = []
    for x in names:
        name = x.get("name") if isinstance(x, dict) else x
        name = _ascii(name) if isinstance(name, str) else ""
        if name:
            out.append((name, isinstance(x, dict) and x.get("inferred") is True))
    return out


def _card_name(row):
    name, inferred = row
    return clip(CHECK_LINE.format(name=name) if inferred else name)


def card_lines(level, names):
    """(head, line2, line3) for one level-up's gems (at least one), each at
    most CARD_LINE characters; the head keeps the level."""
    rows = _rows(names)
    n = len(rows)
    return _lines(HEAD_ONE.format(level=level) if n == 1
                  else HEAD_MANY.format(n=n, level=level), rows)


def stage_card_lines(names):
    """card_lines() for the gems a new Kindler stage brings."""
    rows = _rows(names)
    n = len(rows)
    return _lines(HEAD_STAGE_ONE if n == 1 else HEAD_STAGE_MANY.format(n=n), rows)


def _lines(head, rows):
    n = len(rows)
    third = "" if n == 1 else _card_name(rows[1]) if n == 2 else MORE_LINE.format(n=n - 1)
    return (clip(head), _card_name(rows[0]), third)


def unlock_card(last):
    """The card lines of a gemunlock.GemUnlock.last record."""
    return (stage_card_lines(last["names"]) if last.get("stage")
            else card_lines(last["level"], last["names"]))


def unlock_row(last):
    """The recent events row of a gemunlock.GemUnlock.last record."""
    return row_text(last["level"], last["names"], ROW_STAGE if last.get("stage") else ROW_TEXT)


def row_text(level, names, template=ROW_TEXT):
    """The recent events row: "Level 14 opens your plan's Frost Bomb and Flame
    Wall; attributes are not checked."; at most ROW_NAMES names, each clipped
    at CARD_LINE."""
    rows = _rows(names)
    said = [ROW_CHECK.format(name=clip(n)) if inferred else clip(n) for n, inferred in rows]
    if len(said) > ROW_NAMES:
        more = MORE_CHECK if any(i for _n, i in rows[ROW_NAMES:]) else MORE_LINE
        joined = ", ".join(said[:ROW_NAMES]) + " " + more.format(n=len(said) - ROW_NAMES)
    else:
        joined = " and ".join(said)
    return template.format(level=level, names=joined)


# the Progression next-up steps (one gem each, the last one counting the rest)
STEP_ONE = "Level {level} opens {name}, if attributes allow"
STEP_MORE = "Level {level} opens {name} (+{n}), if attributes allow"
STEP_CHECK = "Level {level} may open {name}: check in game"
STEP_CHECK_MORE = "Level {level} may open {name} (+{n}): check in game"
STEPS_MAX = 2
STEP_CHARS = 52  # theorycraft/progression.STEP_CHARS (the region I row budget)


def _fit(template, name, **values):
    """The template with the name clipped with "..." so the step keeps
    STEP_CHARS."""
    room = STEP_CHARS - len(template.format(name="", **values))
    if len(name) > room:
        name = name[:max(0, room - 3)].rstrip() + "..."
    return template.format(name=name, **values)


def step_lines(level, names):
    """The next-up step texts for one level's gems ({"name", "inferred"} rows
    in plan order): one step per gem up to STEPS_MAX; the last step counts
    the gems left out."""
    rows = _rows(names)
    out = []
    for i, (name, inferred) in enumerate(rows[:STEPS_MAX]):
        rest = len(rows) - STEPS_MAX if i == STEPS_MAX - 1 else 0
        if rest > 0:  # the count is hedged with the gems it holds
            inferred = inferred or any(x for _n, x in rows[STEPS_MAX:])
        one, more = (STEP_CHECK, STEP_CHECK_MORE) if inferred else (STEP_ONE, STEP_MORE)
        out.append(_fit(more, name, level=level, n=rest) if rest > 0
                   else _fit(one, name, level=level))
    return out
