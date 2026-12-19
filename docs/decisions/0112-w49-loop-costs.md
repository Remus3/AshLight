# 0112 - W49 loop cost and blocker hygiene (order N51140e)

Date: 2026-12-04. MAIN ORDER (fleet insights W49, items AL-W49-1 to 4),
adjudicated in the build lane. Amends decision 0055 (row contract: dated
BLOCKED rows) and the plan 099 route table (tools/loop_base.py ROUTES).

## Decision

1. AL-W49-1, review slot model. ROUTES gains `review: (sonnet, medium)`.
   tools/loop_base.py route_kind() routes a plan row or hand-off bullet
   dispatched to the `review` lane as `review` unless the row text carries
   the marker `HARD:` (then the plan route, opus). An ORDER keeps its opus
   route in any slot (FLEET item 10: sonnet unless the note orders code
   changes), and a `(data)` row keeps `data`. loop.routes in
   config/local.json may override `review` like any other kind.
2. AL-W49-2, park cause. A foreign gate-failure park (LOOP-FAILED-PARK)
   now writes the WIP subject `WIP (gate-fail <file>::<test> [+n],
   adjudicate)` (the file's base name, cut at 48 characters, so the subject
   stays inside SUBJECT_MAX), one `gate-fail: <full test id>` body line per
   failing test, and `park_test` (the first id) beside `gate_foreign` in
   the item record. `python tools/park_causes.py` (or `--json`) counts
   parks per test id over every ref's commit messages; parks from before
   this change count as `(no test id)`.
3. AL-W49-3, refused checks re-asked. The verdict view lists `reask`: the
   checks whose newest verdict is a refusal with no reason (saved before
   AL-1 made the reason required). The 'Tried in game' card shows, for each,
   'Refused on <date>, with no reason saved. Say why once, so it can be
   fixed.', a 'Why was it refused?' note and a Save reason button. POST
   /api/verdicts {check, reask: true, note} records the reason as a new
   refused row that keeps the first refusal's date; a second reason for the
   same refusal is refused (asked once). tools/live_verdicts.py marks a
   reasonless refusal and lists the note once saved. Same route, token and
   body cap; no new file, no request, nothing sent to the game.
4. AL-W49-4, dated blockers. Every open row that carries its BLOCKED tag
   carries one sentence 'Blocked since <YYYY-MM-DD>, unblocks on
   <YYYY-MM-DD>.' (mixed case, so the upper-case tag matcher never reads it
   as a tag). Since = the first ROADMAP.md commit in which the row was open
   and tagged, read from git history. Unblocks on = the date the row names
   for its re-check when it names one (RES-MAP-CONTENT-LINES: 2026-12-06),
   else since + 30 days: a re-check date for conditions with no calendar
   date (operator acts, gates, upstream answers). `python tools/roadmap.py
   blocked --past` lists the rows past that date or undated; the loop step
   tools/loop_steps/blocked_due.py puts one `blocked-due` row naming them on
   every tick's checklist (main checkout only).

## Alternatives

- Item 1: route the whole review lane to sonnet including orders (rejected:
  FLEET item 10 keeps code-changing orders off sonnet), or a per-row
  `(hard)` lane hint (rejected: ROW_RX lane hints are lane names; a hint
  would break the lane parser and lint).
- Item 2: keep the subject and count from the item records only (rejected:
  records are pruned; git history is the durable source); put the full id
  in the subject (rejected: long ids blow the 100-character subject).
- Item 3: a separate reasons file or route (rejected: one store, one route
  keeps decision 0040's bounds and the read-back in one place); re-record
  the refusal with today's date (rejected: the fix rows would misdate the
  refusal).
- Item 4: upper-case `BLOCKED-SINCE:` tokens (rejected: `\bBLOCKED\b`
  matches them, so a stale token would keep a row blocked); a test failing
  on any undated BLOCKED row (rejected: template-filed rows, DEPBOT-PR and
  watcher rows, are filed by the tick without dates and would turn the
  loop gate red; they are listed as undated instead); a SessionStart hook
  in .claude/settings.json (rejected: project settings are kit-shaped and
  apply to headless lanes too).

## Why

W49 numbers: 18 opus review runs cost 31.22 USD against 13.81 USD for 43
sonnet ones; 35 WIP parks said only 'gate failure outside the lane diff';
four checks refused on 2026-11-22 with no reason left their fix rows
unstartable; 48 of 69 open rows were BLOCKED and only 3 carried a date.

## Reverses if

- Item 1: a sonnet review-slot run misses a defect an opus run caught, or
  next week's usage rows still show opus runs in slot review (then find the
  dispatch path that bypasses route_kind).
- Item 2: pytest node ids change shape so the gate parser stops naming
  tests, or the subject clip hides the id.
- Item 3: the player finds the ask repeated or confusing, or decision 0040
  changes the verdict store.
- Item 4: the 30-day re-check floods the session checklist, or decision
  0055 changes the BLOCKED tag (then the sentence follows it).

## Not done in the lane

- The CLAUDE.md Session workflow 'Start' line naming `python tools/roadmap.py
  blocked --past` is the session's edit (lanes never edit CLAUDE.md).
- AL-W49-3's 'Done when' needs the operator's four Save reason clicks on
  the Checks card; AL-W49-1's needs next week's usage rows.

The W51 follow-up (MAIN order N211764), which changes item 2's WIP subject
cut, is recorded in decision 0055 under its 2026-12-19 heading.
