# 0108 - Idle-apply loop bound (REL-APPLY-LOOP-BOUND)

Date: 2026-12-03. Amends 0065 (REL-UPDATE-APPLY-NOW) and the 0102 idle
apply. Adjudicator ruling 2026-12-03 (merge after TEST-WORN-GAP-HOLDER-FLAKE).

## Decision

The automatic idle apply (Core.tick_idle_apply) asks the client to apply a
staged version at most 3 times per version per local day (the day of the
first counted ask; updates.APPLY_ASK_MAX), and at least 10 minutes apart
(updates.APPLY_ASK_GAP_S, also across midnight and either way of a clock
step), counted across core restarts.

- The ask record is `<runtime>/apply_asked.json`: version, count, first_at
  and last_at (epoch seconds), written private through write_private after
  each counted ask; no path and no free text. It keeps no .bak: a lost or
  damaged record reads as no record and the count starts again (at most 3
  more asks that day). A record of another version, or any record while
  nothing is staged, is removed.
- The launcher (app/client/launcher.js writeApplyEnd) adds the fixed word
  the apply ended with ("restarted", "busy" or "rolled-back") and its time
  to that record, only when the record names the version it applied; it
  never makes a record.
- An apply request the client has not taken yet is neither written nor
  counted again. A failed record write asks nothing.
- Past the cap, Checks shows one Update note ("Version <x> could not be
  applied while AshLight ran." plus the quit-and-open sentence), from the
  install facts' apply_capped flag; a rollback row still comes first.
- A click on Update now (POST /api/update-now) is never counted or bounded
  by it.
- No new request, route or process.

## Alternatives

- No bound (0065 / 0102 as they were): rejected, an apply that fails and
  restarts the core could be asked again at every idle tick, a restart loop.
- A bound held in memory only: rejected, the failed apply restarts the core,
  so the count would reset each time.
- Stop idle applies for the version for good after a failure: rejected, a
  passing cause (a busy file, a slow stop) would strand the version until a
  click; the next day tries again.
- Bound the Update now click too: rejected, the click is the player's own
  act and the way out of a capped day.

## Why

The idle apply stops the core and restarts it; if the switch keeps failing
the restarted core sees the same due version and asks again. Three spaced
asks a day keep a passing failure self-healing while a lasting one costs
three restarts a day at most, and the Checks note says what to do.

## Reverses if

A legitimate apply is blocked in practice, the cap hides a lasting failure,
or the operator rules the idle apply needs no bound.
