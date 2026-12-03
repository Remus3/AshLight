"""Loot filter check words (UTIL-FILTER-CHECK, decision 0033 amendment
2026-12-02).

The dashboard sentences of the report that rides the loot filter merge
(server/al/theorycraft/filtercheck.py finds the lines; this module only
words them). Templates: docs/design/copy/filtercheck.md, edited in both
places together; tests/test_lootfilter_check.py pins every sentence
exactly. Pure functions and constants; stdlib only.
"""

MAX_SAID = 5  # entries named per kind in a sentence

CLEAN = "AshLight checked your filter and found nothing to report."
NOT_CACHED = ("AshLight did not check base or class names: the game's item list is not "
              "on this computer yet. Turn on web data in Settings, Reading and web data.")
LEAD = "AshLight checked your filter."
TAIL = "Check them in your filter."
NAMED = "AshLight does not know {n} {noun} ({entries})."
UNREAD = "AshLight can't read {count} ({lines})."


def _and(parts):
    parts = list(parts)
    if len(parts) < 2:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def lines_text(nums, total):
    """'line 6', 'lines 6, 7 and 9' or 'lines 1, 2, 3, 4, 5 and 9 more'."""
    nums = list(nums)[:MAX_SAID]
    word = "line " if total == 1 else "lines "
    if total > len(nums):
        return word + ", ".join(str(x) for x in nums) + " and %d more" % (total - len(nums))
    return word + _and(str(x) for x in nums)


def named_text(entries, total, what):
    """'AshLight does not know 2 base names (line 2 "Old Ring", line 3).'
    `entries` are [line, name or None]; a None name shows the line alone."""
    shown = []
    for line, name in list(entries)[:MAX_SAID]:
        shown.append("line %d" % line + (' "%s"' % name if name else ""))
    out = ", ".join(shown)
    if total > len(shown):
        out += " and %d more" % (total - len(shown))
    noun = what if total == 1 else what + "s"
    return NAMED.format(n=total, noun=noun, entries=out)


def said(found, counts, checked):
    """The dashboard sentences, ASCII, one line: the lead, one short
    sentence per kind found, then what to do; NOT_CACHED when a name check
    was skipped."""
    parts = []
    if counts["bases"]:
        parts.append(named_text(found["bases"], counts["bases"], "base name"))
    if counts["classes"]:
        parts.append(named_text(found["classes"], counts["classes"], "class name"))
    if counts["grammar"]:
        count = "1 line" if counts["grammar"] == 1 else "%d lines" % counts["grammar"]
        parts.append(UNREAD.format(count=count,
                                   lines=lines_text(found["grammar"], counts["grammar"])))
    skipped = not (checked["bases"] and checked["classes"])
    if not parts:
        return NOT_CACHED if skipped else CLEAN
    out = " ".join([LEAD] + parts + [TAIL])
    if skipped:
        out += " " + NOT_CACHED
    return out
