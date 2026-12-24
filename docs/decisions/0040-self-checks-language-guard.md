# 0040 - Self checks and the non-English client notice

Date: 2026-11-17. Lane AREA-UTIL batch 12. Inputs: CLAUDE.md "Game ToS
floor", decisions 0003 (read policy), 0013 (web data), 0014 (clipboard
writes on a click), 0020 (zone table), research 0002 (live log facts),
research 0032 sections 3 to 6 with adjudicator rulings J and K, ROADMAP
rows DIAG-SELF and LANG-GUARD.

## Decision

1. DIAG-SELF (`server/al/diag.py`). The core builds one checks view every
   5 s from its loop (`Core.tick_diag`): Client.txt found, permission,
   reading, last log line age, character seen, game language, web data
   and contact, price book age and last fetch error, calc component
   installed and matching its pins (`calcwire.component_status`, lazy,
   only while the calc is on), build-time game data present and its age,
   overlay and keepalive alive (`procs.status`, no window scan), item
   check hotkey registered (read from AshLight's own overlay log, never
   "pressed"), dashboard address. Each check is pass / fail / unknown /
   off (and "note" for a non-English client: nothing to fix). Each fail
   carries one fix line naming an existing step (the consent button,
   `scripts\run.ps1`, `scripts\setup.ps1 -TcCalc`, `scripts\build.ps1
   -Snapshot`, the contact key). The dashboard "Checks" tool in the Tools
   card is folded to one summary line, opens itself when a check newly
   fails, and "Copy report" writes the core's plain-text report inside
   that click only. The report carries no path, user name, contact,
   character name, token or chat: details are written without them and
   `diag.redact` masks the repo, sidecar, home and Client.txt paths, the
   user name, contact, character name, any e-mail and any drive path. No
   network module is imported by diag.py (test).
2. LANG-GUARD (`server/al/langguard.py`). The row's signal ("You have
   entered" missing for 3 loads) cannot work: research 0002 found PoE2
   never writes that line, so every English player would see the notice.
   Replacement, ruled by the adjudicator 2026-11-17: a strike is a
   table-known `area_generated` whose next real `[SCENE]` name differs
   from the English zone name, or a system line (": " body, never chat,
   whisper or NPC text) holding a non-ASCII letter; English evidence is a
   matching scene name or an English system pattern (level-up, death,
   AFK / DND, joined / left, trade accepted / cancelled). 3 strikes in a
   row with no English evidence show the notice; evidence clears it and
   resets the count. Counter in memory only; the notice is hideable
   (browser storage, per notice start) and never says the client is
   broken; DIAG-SELF shows the same verdict; item.py's non-English item
   warning reuses its wording.

## Alternatives

- LANG-GUARD built as the row says: rejected, a false notice for every
  English player.
- Script check only: rejected, misses mostly-ASCII French, German,
  Spanish and Portuguese lines.
- Block LANG-GUARD until a localised log sample exists: rejected, the
  replacement is safe on English clients now.
- Report auto-upload or a "send report" button: floor-no (ruling J, a
  network call outside the web data opt-in).
- Probe the overlay window or the game process for the checks: floor-no
  (ruling J, passive checks only).

## Why

Every check is a local read the core already had; one place now answers
"is AshLight healthy, and what do I do if not" with no click. The
language notice turns silent half-working dashboards into one honest
sentence without guessing a translation.

## Reverses if

A localised Client.txt sample shows the LANG-GUARD signals misfire or stay
silent; the zone snapshot is dropped (decisions 0009, 0020); PoE2 starts
writing `You have entered`; decision 0003 or 0013 changes; or a report
field is found to leak a path or identifier.

## Amendment 2026-11-18 (RUN-VERDICTS-CORE, plan units F-062, OPEN-27)

- Decision: the Checks tool also records the player's verdict on the
  checks only the player can make in game ("Tried in game"). The check
  ids are a fixed list: TC-BUILDFILE-LIVE, LIVE-SEARCHSTR, LIVE-FILTER,
  LIVE-FILTER-MERGE and OVL-FPS; any other id is refused (400). A
  verdict is "worked" or "refused" plus an optional note of printable
  ASCII, at most 200 characters after trimming; a longer or non-ASCII
  note is refused, never cut. The store (`server/al/verdicts.py`) keeps
  the newest 50 rows in one bounded local file,
  `ops/runtime/verdicts.json` (gitignored; written through jsonfile,
  atomic, one .bak); the newest row of a check is its verdict. GET and
  POST `/api/verdicts` are a plug module (`server/al/plug/verdicts.py`,
  decision 0056) behind the handler's Host / Origin / Sec-Fetch-Site /
  token guard, the POST body capped at 4096 bytes; both are pinned in
  tests/test_security_surface.py. `tools/live_verdicts.py` reads the
  file back and prints the drafts: the done line of each ROADMAP row
  whose checks all worked (TC-BUILDFILE-LIVE closes
  RUN-BUILDFILE-LIVE-CLOSE; the three LIVE- checks together close
  RUN-VERDICTS-CLOSE; OVL-FPS its own row) and a fix row for each
  refusal. It writes nothing; the integrator flips the rows. Nothing is
  sent to the game or anywhere else; nothing of the game is read. The
  card that shows the checks is RUN-VERDICTS-UI.
- Alternatives: (a) a free-text check id - rejected: an unbounded key
  space and a route that stores anything a page posts; (b) cut an
  over-long or non-ASCII note to fit - rejected: the player would not
  see what was dropped, and the stricter reading refuses; (c) the script
  edits ROADMAP.md itself - rejected: ROADMAP.md has one writer, the
  integrator; (d) one row per check, overwritten - rejected: a refusal
  followed by a fixed try keeps both in the history the fix row needs;
  (e) a built-in route in http.py - rejected: RUN-SEAMS (decision 0056)
  makes a new token route one plug module.
- Why: the in-game tries are the last open part of four rows; one click
  each records them where the session can read them back, with no typed
  report.
- Reverses if: a check needs more than worked / refused to close its
  row, the 50-row bound drops a verdict a row still needs, or the
  operator rules the verdict file unwanted.

## Amendment 2026-12-04 (CLAUDE-MD-SLIM, decision 0110): settled text moved from CLAUDE.md

The CLAUDE.md Settled entries below moved here verbatim when that section was cut to one short bullet per ruling (decision 0110). The text is unchanged; where it differs from an earlier section of this file, the later dated text wins.

### Moved entry: RUN-VERDICTS-UI

RUN-VERDICTS-UI: the Checks tool's 'Tried in game' card (web/verdicts.js;
the #verdicts mount with its h4 sits after #checks-list) reads GET
/api/verdicts once at wire time and lists the fixed checks. A check stays
open, with Worked and Refused buttons, until its newest verdict is worked.
One click posts the verdict with the optional note typed above the list;
the note is printable ASCII of at most 200 characters, and a bad note is
refused, never cut. No timer, no clipboard, no modal, text only through
textContent. GET /api/report (server/al/plug/report.py, a token-gated plug
route) returns {"report": diag.report()} built from fresh diag_facts on
the click. The player's click that opens the Checks fold builds the
read-only preview (#checks-preview), and Copy report writes exactly the
previewed text, synchronously inside its own click. With no preview yet
(the fold opened by itself, or the build failed) that click builds the
preview and the next click copies. The clipboard is never written after a
wait; nothing is uploaded (decisions 0014, 0040, 0056). Reverses if: a
browser or Electron refuses the synchronous copy, the summary click proves
unreliable as the build trigger, players re-record worked checks often
enough to need a retry control, or RUN-QUIET-FEED reshapes the report.

### Moved entry: LOOP-DEV-CHECKS (F-125, AUTO-08, F-130)

LOOP-DEV-CHECKS (F-125, AUTO-08, F-130): diag.check_loop_tick shows a
developer NOTE row (dev_loop) while the "updated" stamp of
ops/loop/control/progress/loop.json is more than 2 h old; it reads that
file only, never a process list or the scheduled task, and a missing or
bad file means no row. diag.check_electron_eol shows a NOTE row
(electron_eol) for every user while the "eol" of the tracked
config/electron_pin.json is 30 days away or less, or past, worked out
offline and naming the date: a checkout is told to update and run
AshLight's setup again (no script name, RUN-NO-DEAD-ENDS), an installed
copy that a newer release brings it by itself; no pin file or a bad value
means no row. Core.diag_facts adds loop_tick_age_s and electron_eol, read
only by a real core. No request, no process. Reverses if: the loop moves
its status file or the "updated" field, the pin drops "eol", or the 2 h
or 30 day thresholds misfire in use.

## Amendment 2026-12-24 (CHECKS-PRESS-VERDICT-PAIR)

Decision: the Checks "Last item check" row shows a card's verdict only when
the card belongs to the press it reports. The `press` emit (decision 0067)
carries `at`, the epoch press time its item card carries, or null, beside
outcome and ms. It reaches the typed event log as a number; no item text.
The verdict shows only when the two times are equal.

Alternatives: emit the metric before the card is published (the outcome and
ms are only known at the end of the press); compare the record's `t` with a
time window (guesses). Why: an exact pairing key. Reverses if: a record may
not hold a press time, or cards get their own press id.

Gate findings, refute rounds 1 and 2: `tools/suite_run.py: TimeoutExpired`
stands with no code change. The loop gives the gate command 1800 s
(tools/loop_base.py GATE_TIMEOUT_S), which includes the suite gate's queue
wait of up to 3600 s (ops/fleet_kit/fleet_suite_gate.py), and the loop
classes the timeout as an infrastructure failure (INFRA_RX). Nothing added
by this change waits or loops; the cause of the timeouts was not measured.
Alternatives: raise GATE_TIMEOUT_S above the queue wait (loop behaviour,
outside this row). Reverses if: a gate log shows the suite itself running
past the limit on this diff.
