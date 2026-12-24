# Copy sheet: calcwhy

Templates for the calc breakdown popover body (TC-CALC-WHY, decision
0104): `server/al/text/calcwhy.py`, used by the plug route
server/al/plug/calcwhy.py (GET /api/calcwhy) and shown by web/iteminfo.js
in the one shared item info popover (decision 0082). The rules that bind
every template stay in design 0001 section 9
([0001-design-system.md](../0001-design-system.md)). This sheet and
server/al/text/calcwhy.py are edited in both places together, in one
change: tests/test_tc_calc_why.py pins every sentence below word for word
(the page words too).

## Titles

- DPS: `Damage per second (DPS)`
- EHP: `Effective health (EHP)`

## Groups

The popover shows Path of Building's own lines, as PoB writes them, under
at most three headings, in this order; an empty group is left out:

- `Base`
- `Increased and reduced`
- `More and less`

Each row is a label and PoB's line. The label names the part of the calc
the line belongs to, in plain words (PART_WORDS: for example `Attack or
cast speed`, `Critical hit chance`, `Life`, `Fire resistance`), plus `,
main hand` or `, off hand` for one weapon's attack pass.

## Notes (one sentence each)

- Credit, under the groups (CREDIT): `Path of Building's own numbers for
  your build.`
- Calc off (OFF): `Turn on the Path of Building calc in Settings, Checks
  to see this breakdown.`
- No build (NO_BUILD): `Paste a build first to see this breakdown.`
- Still running past the wait (PENDING): `Path of Building is still
  working. Click the figure again in a moment.`
- No labelled lines (NONE): `Path of Building gives no Base, Increased and
  reduced, or More and less lines for this figure.`
- Bridge error (FAILED): `Path of Building can't answer right now. Try
  again in a moment.` A build Path of Building refuses gets its reason
  instead ([refused.md](refused.md), `WHY`).
- Cut to the caps (PARTIAL): `Only part of the breakdown fits here.`
- A bad stat in the request (BAD_STAT, the route's 400 error, never shown
  by the page): `Ask for stat=dps or stat=ehp.`

## Page words (web/iteminfo.js)

- While the click's read runs (WHY_READING): `Asking Path of Building for
  the breakdown.`
- The request itself failed (WHY_FAILED), the same words as FAILED:
  `Path of Building can't answer right now. Try again in a moment.`

## Build card

The DPS figures (Total DPS, Combined DPS) and the Effective health figure
of the Build card's key stats are link-like buttons; their accessible
name is `<stat> <figure>: show Path of Building's breakdown`. Effective
health joins the key stats after Total DPS; with six stats shown, a build
that has all of Life, Energy shield, Mana, Spirit, Total DPS and Effective
health no longer shows Combined DPS there (it opens the same breakdown as
Total DPS).
