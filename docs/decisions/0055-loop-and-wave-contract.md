# 0055 - Loop and wave contract: the loop and a session never work one row

Date: 2026-11-18. Source: package AUTO-06 (wave 5) with its split half
LOOP-WAVE-HOLD; finding F-033 (WAVE-INTERPLAY) and F-078 (the six checks)
in docs/plan/02-findings.md; decision 0077 (execution model, HALT removal
point). Code: tools/loop_work.py (reason echo, dispatch re-check),
tools/loop_merge.py (folder hold, merge lock; LOOP-WAVE-HOLD). Tests:
tests/test_loop_wave.py, tests/test_loop_wave_hold.py.

## Decision

1. BLOCKED means not for the loop. A ROADMAP row (in ROADMAP.md or a
   docs/roadmap/new/ file) whose text carries the upper-case word BLOCKED
   is listed in the loop's checklist and never dispatched. Its reason is
   written after `BLOCKED:`: `session wave <n>`, `session`, `operator act`
   or `gate`. The work list echoes the text after `BLOCKED:` up to the next
   full stop, at most 60 characters (a longer one is cut and ends in
   `...`), as `BLOCKED: <reason>` on the checklist row. A bare BLOCKED with
   no reason reads `BLOCKED: operator act (see ROADMAP)`, the old fixed
   wording.
2. Hand-off bullets. A hand-off bullet is loop work only when it starts
   with `LOOP:`; BLOCKED applies to it as to a row (LOOP-HANDOFF-PREFIX,
   unchanged here).
3. Tag, then read: the claim. A session that takes an untagged row first
   commits its `BLOCKED: session` (or `session wave <n>`) tag on main, then
   reads ops/loop/control/loop_items/<ID>.json; when the loop already holds a live
   record for the row (dispatched, ran, committed or merging), the loop's
   record wins and the session drops its tag and leaves the row.
4. Dispatch re-check. Inside the tick lock, right before a row is
   dispatched (also in a dry run), the tick re-reads that row as committed
   at HEAD of the main checkout (`git show HEAD:ROADMAP.md`, plus
   `HEAD:docs/roadmap/new/<ID>.md` and the `HEAD:docs/roadmap/done/<ID>.md`
   mark, composed as tools/roadmap.py load_rows does), and then the main
   tree's rows through the tools/roadmap.py loader. A BLOCKED tag or a
   close found in either read skips the row with the log line
   `<ID>: not dispatched, <reason> (at HEAD|main tree)`; no item record is
   written, so the next work list shows it as blocked. A HEAD that cannot
   be read, or holds no such row, is no evidence: the main tree read
   decides alone.
5. Folder hold (LOOP-WAVE-HOLD; amended 2026-12-24, last section). While a wave owns folders it writes
   ops/loop/control/wave_owned.json (wave, prefixes, time); a loop merge
   whose diff touches a held prefix parks as wave-hold and merges once the
   file is gone; a hold file older than 48 h is one checklist row and is
   not obeyed. The session that ends a wave flips its rows and removes the
   hold file.
6. Shared merge lock (LOOP-WAVE-HOLD). A wave's merge agent merges under
   the loop's merge lock: `python tools/loop_merge.py hold -- <command>`
   (exit 3 when the lock stays busy past --wait-s).
7. The six checks. HALT is removed only by AUTO-21 after the six checks of
   F-078 read back green (decision 0077 item 9): plan rows in ROADMAP and
   the lint green; every session row tagged; the hand-off yields 0 loop
   items; preflight green with the client running; the gate under half
   the cap; a dry-run tick lists only intended rows as would dispatch.

## Alternatives

- A lock file per row instead of the tag: rejected, a second claim channel
  next to the ROADMAP text, and a crashed session leaves a stale lock the
  loop cannot see in the row itself.
- Re-check only the working tree (no HEAD read): rejected, a session's
  committed tag is the claim (item 3), and the main checkout's working
  file may lag or lead it; reading both costs at most three `git show`
  calls per dispatched row.
- Fail closed when HEAD cannot be read: rejected, a tree without a
  readable HEAD (tests, a fresh clone mid-setup) would never dispatch;
  the main tree read still applies, which is the pre-0055 behaviour.
- A free-length reason: rejected, the checklist is read on a phone; 60
  characters keep one line.

## Why

F-033: a row worked by the loop and a session at once costs two runs and
a merge conflict. The tag is visible in the row the loop already reads, the
re-check closes the window between the work list and the launch, and the
reason echo tells the operator at a glance why a row waits.

## Reverses if

A row is worked twice in practice, or the tag traffic on ROADMAP.md causes
merge conflicts.

## Amendment 2026-11-24 (LOOP-NOCHANGE-OPEN)

Decision: a plan item whose lane exits rc 0 with a clean worktree and no
blocked marker, while its ROADMAP row (main tree, through the loader) is
still open, is recorded "refused" with the error "no change, row still
open", not "no-change": dispatchable() retries it up to MAX_ATTEMPTS and
reap_lost() then makes it gave-up, which the checklist lists. A closed,
missing or unreadable row, and any non-plan item, keeps the plain
"no-change" done state. The checklist also lists any existing "no-change"
record whose row is still open, with the state "no-change, row still open"
(loop_base.NO_CHANGE_OPEN), so records written before this amendment are
seen. The lane allow-list (tools/al_lane.py GATE_TOOLS) gains
`Bash(python tools/docs_fresh.py:*)`, which makes no request and writes
nothing (DOCS-FRESH); tools/electron_pin.py stays out, since it fetches and
writes the sidecar Cache, so an Electron bump stays a session task.

Alternatives: drop "no-change" from DONE_STATES (rejected: closed rows and
non-plan items would be listed and retried forever); a new state with its
own retry rule (rejected: refused already carries the MAX_ATTEMPTS bound and
the gave-up hand-off); grant every tool a row names (rejected: a fetch or a
write outside the worktree must stay a session act).

Why: rows DOCS-FRESH-20261121 and ELECTRON-45-4-1 were open in ROADMAP.md
but never dispatched again and never shown, because an empty run (the lane
was refused a tool) landed in a done state. A refusal must be bounded and
visible, never silent.

Reverses if: a row that is legitimately left open after a clean run (work
done elsewhere, row not yet flipped) is retried often enough to waste runs,
or the kit gains its own empty-run state.

## Amendment 2026-12-01 (LOOP-LIMIT-NOCOUNT)

Decision: a lane run that ends rc != 0 with a proxy or usage limit in its
error or result text (loop_base.is_limit) gives its attempt back: the lane
worker sets the backoff (backoff_hit, unchanged) and records the item
"paused" with the error "paused: <lane error>" and attempts restored, the
same way a pre-run pause (halt, backoff, runs cap, should_yield) does. The
next tick re-dispatches it once the backoff ends. Any other failing run is
recorded "ran" with its attempt counted, as before. LIMIT_RX also matches
the proxy's "Server is temporarily limiting requests" (that phrase only).

Alternatives: raise MAX_ATTEMPTS (rejected: real failures would burn more
runs); a new state for limit failures (rejected: paused already carries
the no-attempt retry); leave it and requeue by hand (rejected: six rows
were requeued by hand on 2026-12-01 and more in session 56).

Why: two proxy failures made healthy rows gave-up under MAX_ATTEMPTS. A
limit is the account's state, not the row's.

Reverses if: a row whose own work triggers the limit loops without bound
(then count every Nth limit failure), or the kit gains its own limit
retry for lanes.

## Amendment 2026-12-19 (W51, MAIN order N211764)

Decision:
1. W51-AL-1, amends decision 0112 item 2. A WIP subject keeps its reason
   whole: the row id in the scope is cut first, then the title (left out
   under 12 characters). A long test id loses its file name before its test
   name; only a test name over 48 characters on its own is cut. The body's
   `loop item:` and `gate-fail:` lines keep both ids in full.
2. W51-AL-2. `usage_ledger.py spend` reads the kit row's `slot` (build,
   data, review) when the note names no lane; `adjudicate-<id>` runs, which
   hold no lane slot, count as review (the route they run on).
3. W51-AL-3. A commit step that finds a clean lane tree and no merge in
   progress ends the item like any empty run: `no-change`, or `refused` on
   a ROADMAP row that is still open (the 2026-11-24 amendment above
   stands). The tick clears old `failed` records whose error is git's
   "nothing to commit"; a kept commit with a real diff is never cleared.
4. W51-AL-4. Each gate command runs under tools/loop_load.py LoadMeter
   (machine-wide CPU counters, one reading per 5 s, no process list). A red
   verdict's first line, each `gate-fail:` line (else one `gate-load:`
   line) and `gate_load` in the item record read `(cpu 62% avg, 98% peak)`.
   A command under 1 s, or a host without the counters, has no figure.
5. W51-FLEET-4. The loop fast-forwards when the lane branch is one commit
   whose only parent is main's HEAD and the merge would close no row. A
   commit with a ruling keeps its merge commit (the ruling is recorded in
   its body), and so does a salvaged commit (main's hook has to check it).

Alternatives: cut the test name and rely on the body (rejected: subjects
are what the weekly report reads); mark an empty run on an open row
`no-change` too (rejected: the row would never be sent again); one load
reading at the red (rejected: the load that slowed the test may be gone);
fast-forward salvaged commits (rejected: no hook would ever read them); a
new amendment heading in 0112 (rejected: its Settled bullet does not say
amended, and a lane may not edit CLAUDE.md).

Reverses if: subjects without the full row id break a reader, the kit drops
`slot`, the sampler shows in a timing budget, or a reader needs a `merge:`
subject for every loop item.

Gate red on this diff, left standing:
tests/test_budgets.py::test_full_tree_frame_cost_and_ram_ceiling. Decision:
load noise, no budget moves and no rerun plugin. The diff touches nothing
under web/ or app/, and under server/ only the SSE line below. In the lane it
failed once (9.77 ms frame against 8 ms), then passed twice alone.
Alternatives: raise the frame budget (rejected: nothing measured changed);
park the row (rejected: the red is not its code). Reverses if: it fails on a
quiet machine with only this diff (then a regression row and a bisect).

Gate reds of the second round, on a busy machine:
- tests/test_watch_ledger.py
  (test_first_hit_writes_exactly_that_rows_done_file), test_state_equiv.py
  (test_identical_for_head_on_a_clean_tree), test_math_perf.py (three
  budgets) and the slow-test ceilings in test_loop_failed_park.py. Decision:
  load noise, left standing: no slow mark and no budget move. The same
  files run from a `git archive HEAD` export broke the same ceilings by the
  same amounts (1.7 to 3.1 s main, 1.5 to 3.0 s lane, ceiling 1.50 s);
  state_equiv and math_perf passed on a rerun. Reverses if: they fail on a
  quiet machine with only this diff.
- tests/test_hot_reload.py::test_web_change_sends_sse_reload failed on main
  too (1 run in 3): a real race, fixed here. server/al/http.py read
  reload_web after writing the first state frame, so a bump in between never
  reached that stream; it now reads it before the frame. Alternative: a
  sleep in the test (rejected: the dashboard would still miss the reload).
  Reverses if: a stream sends a second reload for one bump.

## Amendment 2026-12-24: folder holds are claimed and released

Changes point 5. ops/loop/control/wave_owned.json is shared: several branches
keep claims in it. A wave no longer writes or removes the whole file. It
claims its prefixes under the name `wave-<n>` before the first builder and
releases them after its last suite:

    python .claude/skills/package/claim.py --branch wave-<n> <prefix> ...
    python .claude/skills/package/claim.py --release --branch wave-<n>

The last release removes the file only when it has no wave number; claim.py
keeps a file that has one, so its hand-written entries stay. The whole file
is cleared by hand only when no package is in flight. The parking rule and the 48 h limit stay.

Why: writing or removing the whole file drops the claims of other branches,
and the loop could then merge into their files. Alternative: one hold file
per branch (rejected: the loop reads one file). Reverses if: claims are left
behind so often that they hold up the loop, or the kit ships its own claims.
