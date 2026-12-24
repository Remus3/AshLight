"""LEVELUP-OVERLAY-LINE (decision 0014 amendment 2026-12-24): the lines of the
one overlay card a level-up makes.

Copy sheet: docs/design/copy/levelcard.md. overlayview.py decides which parts
are known and when the card shows. With the plan's passive the head is
`Level <n>`; with gems alone the lines are the gem card's own
(text/gemunlock.py). Every line is at most CARD_LINE characters: a
passive too long for its prefix drops the prefix, line 3 always keeps its
own and cuts the name at a word. A passive too long for one line wraps
over lines 2 and 3 when no gem needs line 3; beside a gem it is cut at a
word, or not named when the cut could mean another passive. No line says the
player took a passive or owns a gem. Pure functions and constants; stdlib
only.
"""

from . import gemunlock
from .common import CARD_LINE
from .overlaycard import clip, clip_words

HEAD = "Level {level}"
PASSIVE = "Passive: {name}"
TOWARD = "toward {name}"
GEM = "Gem: {name}"
GEMS = "Opens {n} plan gems"
GEMS_CHECK = "Check: {n} plan gems"  # an inferred gem among them (decision 0094)
SEE = "Passive: see Next up"  # beside a gem, a cut name that could be another's


def _named(template, name):
    """The template with the name; the bare name when that passes CARD_LINE."""
    line = template.format(name=name)
    return line if len(line) <= CARD_LINE else clip_words(name)


def _kept(template, name):
    """The template with the name cut at a word so that the prefix stays."""
    return template.format(name=clip_words(name, CARD_LINE - len(template.format(name=""))))


def doubtful(name, names):
    """True when `name`, cut to one card line, reads like another of the
    tree's passive `names`: one that is cut to the same line, or a shorter
    one whose whole name is the cut text without its "..."."""
    name = gemunlock._ascii(name)
    if len(name) <= CARD_LINE:
        return False
    cut = clip_words(name)
    alike = (cut, cut.removesuffix("..."))
    return any(n != name and clip_words(n) in alike
               for n in map(gemunlock._ascii, names))


def _wrapped(name):
    """A long name over two lines, broken at a word; the second is cut at a
    word when even two are too short."""
    at = name.rfind(" ", 0, CARD_LINE + 1)
    if at <= 0:
        return clip(name), ""
    return name[:at], clip_words(name[at + 1:])


def _gem_line(rows):
    """The gem part as one line; a gem whose cut AshLight only infers, alone
    or counted, makes it a "Check:" (decision 0094)."""
    if len(rows) > 1:
        return (GEMS_CHECK if any(i for _n, i in rows) else GEMS).format(n=len(rows))
    name, inferred = rows[0]
    return _kept(gemunlock.CHECK_LINE if inferred else GEM, name)


def card_lines(level, passive=None, toward=None, gems=(), doubtful=False):
    """(head, line2, line3) for one level-up, or None with no part to say.
    `passive` is the plan's passive for this point and `toward` the notable
    it leads to; `gems` are gemunlock.unlocked() rows or plain names;
    `doubtful` says the passive's cut form could be another passive's."""
    passive = gemunlock._ascii(passive or "")
    toward = gemunlock._ascii(toward or "")
    rows = gemunlock._rows(gems)
    if not passive:
        return gemunlock.card_lines(level, gems) if rows else None
    head = clip(HEAD.format(level=level))
    long = len(passive) > CARD_LINE
    if rows:
        return head, SEE if long and doubtful else _named(PASSIVE, passive), _gem_line(rows)
    if long:
        return (head,) + _wrapped(passive)
    return head, _named(PASSIVE, passive), _kept(TOWARD, toward) if toward else ""
