"""LEVELUP-OVERLAY-LINE (decision 0014 amendment 2026-12-24): the lines of the
one overlay card a level-up makes.

Copy sheet: docs/design/copy/levelcard.md. overlayview.py decides which parts
are known and when the card shows. With the plan's passive the head is
`Level <n>`; with gems alone the lines are the gem card's own
(text/gemunlock.py). Every line is at most CARD_LINE characters: a name too
long for its prefix drops the prefix, then is clipped. No line says the
player took a passive or owns a gem. Pure functions and constants; stdlib
only.
"""

from . import gemunlock
from .common import CARD_LINE
from .overlaycard import clip

HEAD = "Level {level}"
PASSIVE = "Passive: {name}"
TOWARD = "toward {name}"
GEM = "Gem: {name}"
GEMS = "{n} plan gems"


def _named(template, name):
    """The template with the name; the bare name when that passes CARD_LINE."""
    line = template.format(name=name)
    return line if len(line) <= CARD_LINE else clip(name)


def _gem_line(rows):
    """The gem part as one line. A gem whose cut AshLight only infers keeps
    its "Check:" and is clipped with it (decision 0094)."""
    if len(rows) > 1:
        return clip(GEMS.format(n=len(rows)))
    name, inferred = rows[0]
    return (clip(gemunlock.CHECK_LINE.format(name=name)) if inferred
            else _named(GEM, name))


def card_lines(level, passive=None, toward=None, gems=()):
    """(head, line2, line3) for one level-up, or None with no part to say.
    `passive` is the plan's passive for this point and `toward` the notable
    it leads to; `gems` are gemunlock.unlocked() rows or plain names."""
    passive = gemunlock._ascii(passive or "")
    toward = gemunlock._ascii(toward or "")
    rows = gemunlock._rows(gems)
    if not passive:
        return gemunlock.card_lines(level, gems) if rows else None
    third = _gem_line(rows) if rows else _named(TOWARD, toward) if toward else ""
    return clip(HEAD.format(level=level)), _named(PASSIVE, passive), third
