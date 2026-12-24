"""Gem advice words (TC-UNCUT-GEM, decision 0094).

The dashboard notes of the uncut gem card part
(server/al/theorycraft/cardparts/uncut.py over theorycraft/gemadvice.py).
Copy sheet: docs/design/copy/gemadvice.md. Every note is one plain
sentence, subject first, at most WORDS_MAX words (cardparts notes rule),
ASCII, no exclamation mark. No line says the player owns, holds or
socketed a gem: the names are the build's plan, the levels and tiers the
cached skill gem list's. Pure constants and functions; stdlib only.
"""

WORDS_MAX = 20

# the uncut gem press (one note, a second for gems with no tier in the list)
CUT_MAKES = "A level {level} {kind} cut can make your build's {names}."
CUT_MAKES_MORE = "A level {level} {kind} cut can make your build's {names} and {n} more."
CUT_MAKES_COUNT = "A level {level} {kind} cut can make {n} {gems} of your build."
# gems AshLight places by their tier, not by the list's word: always hedged
CUT_SHOULD = "A level {level} {kind} cut should make your build's {names}, so check in game."
CUT_SHOULD_MORE = ("A level {level} {kind} cut should make your build's {names} and {n} more, "
                   "so check in game.")
CUT_SHOULD_COUNT = ("A level {level} {kind} cut should make {n} {gems} of your build, "
                    "so check in game.")
# nothing to name: none at all, all shown in the build already, not sure
CUT_NONE = "A level {level} {kind} cut makes none of your build's gems."
CUT_SHOWN = "Your build already shows every gem a level {level} {kind} cut can make for it."
CUT_NONE_UNSURE = ("A level {level} {kind} cut should make none of your build's gems, "
                   "so check in game.")
CUT_UNCHECKED = "The skill gem list gives no tier for {names}, so check the cut in game."
CUT_UNCHECKED_COUNT = ("The skill gem list gives no tier for {n} {gems}, so check the cut "
                       "in game.")
GEM, GEMS = "gem", "gems"


def plural(n):
    return GEM if n == 1 else GEMS


def _ascii(text):
    """The name with any non-ASCII character dropped (never a '?')."""
    return " ".join("".join(c for c in str(text) if 32 <= ord(c) < 127).split())


def _fits(line):
    return len(line.split()) <= WORDS_MAX


def _names(rows):
    out = []
    for r in rows if isinstance(rows, list) else ():
        name = r.get("name") if isinstance(r, dict) else r
        name = _ascii(name) if isinstance(name, str) else ""
        if name:
            out.append(name)
    return out


def join(names):
    """'A', 'A and B', 'A, B and C'."""
    if len(names) < 2:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def _count(value, field):
    n = value.get(field)
    return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else 0


def _made(value, names, extra, templates):
    """One note for these names and `extra` more, or None for none: every
    name, else as many as fit with a count, else the count alone."""
    if not names:
        return None
    one, more, count = templates
    said = {"level": value.get("level"), "kind": value["kind"]}
    for keep in range(len(names), 0, -1):
        rest = len(names) - keep + extra
        line = (more.format(names=", ".join(names[:keep]), n=rest, **said) if rest
                else one.format(names=join(names), **said))
        if _fits(line):
            return line
    total = len(names) + extra
    return count.format(n=total, gems=plural(total), **said)


def cut_notes(value):
    """The dashboard notes of one uncut gem answer (gemadvice.cut_options),
    [] for a value that is not one. Gems placed by AshLight's reading get
    their own hedged note, never the "can make" one."""
    if not isinstance(value, dict) or value.get("kind") not in ("skill", "support", "spirit"):
        return []
    inferred = _names(value.get("inferred"))
    unsure = [n for n in _names(value.get("unchecked")) if n not in inferred]
    unsure_extra = _count(value, "unchecked_more")
    out = [line for line in (
        _made(value, _names(value.get("gems")), _count(value, "more"),
              (CUT_MAKES, CUT_MAKES_MORE, CUT_MAKES_COUNT)),
        _made(value, inferred, 0, (CUT_SHOULD, CUT_SHOULD_MORE, CUT_SHOULD_COUNT))) if line]
    if unsure or unsure_extra:
        line = None if unsure_extra else CUT_UNCHECKED.format(names=join(unsure))
        total = len(unsure) + unsure_extra
        out.append(line if line and _fits(line)
                   else CUT_UNCHECKED_COUNT.format(n=total, gems=plural(total)))
    if not out:
        out.append({"shown": CUT_SHOWN, "unsure": CUT_NONE_UNSURE}.get(
            value.get("none"), CUT_NONE).format(level=value.get("level"), kind=value["kind"]))
    return out
