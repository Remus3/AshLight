# Copy sheet: filtercheck

Templates for the loot filter check report (UTIL-FILTER-CHECK, decision
0033 amendment 2026-12-02): `server/al/text/filtercheck.py` (CLEAN, NOT_CACHED, LEAD, TAIL,
NAMED, UNREAD and `said()`), used by
server/al/theorycraft/filtercheck.py, sent with the merge answer and shown by
web/filtermerge.js after the saved line in `#filter-merge-said`, a long answer one page at a time with
Prev and Next (FILTER-MERGE-PAGE-FIT). The rules
that bind every template stay in design 0001 section 9
([0001-design-system.md](../0001-design-system.md)). This sheet and the
module are edited together, in one change: tests/test_lootfilter_check.py
pins every sentence below word for word.

## Templates

- Nothing found (CLEAN): `AshLight checked your filter and found nothing
  to report.`
- No cached item list (NOT_CACHED), alone or after the findings:
  `AshLight did not check base or class names: the game's item list is
  not on this computer yet. Turn on web data in Settings, Reading and web
  data.`
- Findings: LEAD, then one sentence per kind found, in this order, then
  TAIL:
  - `AshLight checked your filter.`
  - `AshLight does not know <n> base name(s) (<entries>).`
  - `AshLight does not know <n> class name(s) (<entries>).`
  - `AshLight can't read <n> line(s) (<lines>).`
  - `Check them in your filter.`

## Parts

- `<entries>`: at most 5 of `line <k> "<name>"`, joined by ", ", then
  ` and <m> more` when there are more. The name shows only when it is
  plain words of at most 60 characters (letters, digits, space ' , -);
  otherwise the entry is `line <k>` alone.
- `<lines>`: `line <k>` for one; `lines a, b and c` for up to 5; `lines a,
  b, c, d, e and <m> more` past 5.
- Under a paged answer: `Page <n> of <m>`, then `Prev` and `Next`, named
  `Previous page of the filter answer` and `Next page of the filter answer`
  (web/panels/filter.js; tests/test_play_fit.py pins them).
- Plurals: `1 base name`, `2 base names`; `1 line`, `2 lines`.
