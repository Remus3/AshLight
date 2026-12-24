# 0060 - Wave gate policy: named-file subset per package, one whole suite per merge batch

Date: 2026-11-19. Source: ruling Q-17 (docs/plan, ultraplan rulings,
decision 0078), unit F-065, package TEST-WAVE-GATE-POLICY; execution
model decision 0077; test selection tool tools/test_select.py
(TEST-SELECT); FLEET item 16c (suite gate).

## Decision

1. A package agent (a session wave builder) runs only the test files
   `python tools/test_select.py` prints for its diff: the ungated list
   file-named, outside the suite gate, and the gated list file-named,
   THROUGH the suite gate (`fleet_suite_gate.py run --owner <id> --`).
2. The ungated list holds no timing test and is capped at about 90 s
   by the tool's static estimate; a timing or budget test, or a subset
   over the cap, goes into the gated list.
3. main moves only after one whole green suite through the suite gate
   per merge batch (the integrator's batch run, or the /done local gate
   for a session's own batch).
4. A headless lane runs its touched tests and the ungated list the tool
   prints; it never runs the whole suite and never calls the suite gate.
   The loop's authoritative gates (ops/loop/gates.txt, whole suite
   included) run once on the finished tree, as before. The lane prompt
   (tools/loop_prompts.py GATES) carries this rule.
5. The /done ritual (.claude/commands/done.md section 1) names the batch
   rule next to its suite-gate command.

## Alternatives

- Ungated subsets without a cap. Rejected: timing tests flake under
  load when several package agents run beside a gated suite.
- The whole suite per package. Rejected: about 200 s per package per
  wave through a machine-wide gate with two slots; a wave of many
  packages queues for most of its run time.

## Why

The kit hook already gates only test runs that name no file, and the
loop prompt already sends producers to targeted tests with the loop
running the authoritative gates. The 90 s cap and the gated timing list
protect against timing flakes under contention. The whole suite per
merge batch keeps the commit gate: the direct map in test_select.py is
not sound, so the batch suite stays the authority and catches what a
subset misses.

## Reverses if

Subset runs cause machine contention or missed regressions, or MAIN's
kit changes item 16c to forbid ungated file-named runs.

## Amendment 2026-11-21 (TEST-SUITE-HOLD-75, adjudicator)

- Target: the gated whole-suite hold target is a 120 s gated median
  (was 75 s); the soak bound (TEST-SUITE-SOAK) is a median under 125 s.
- Workers: phase 1 runs with min(12, CPUs - 4) workers, never under 2;
  phase 2 (the `timing` tests) stays serial.
- Evidence: TEST-SUITE-HOLD-75, third addendum of
  docs/research/0049-test-suite-speed.md: 3 green gated runs at 12
  workers held 117.9, 118.8 and 118.7 s; phase 2 is a fixed 37 to 39 s;
  the one-worker calc group needs 52.7 s on an almost idle box.
- Why 75 s is unreachable: a 75 s hold leaves phase 1 about 37 s, but
  loadgroup keeps the calc group on one worker by design (shared warm
  bridge) and that group alone needs 52.7 s, so no worker count reaches
  75 s on this suite. The target is a suite performance budget, not a
  floor.
- Alternatives: keep 75 s and defer TEST-SUITE-SOAK until the calc group
  is split. Rejected: it blocks the soak proof on a row not yet planned
  while the 120 s gate is already measured green.
- Reverses if: a soak median exceeds 125 s, or a calc group split makes
  under 90 s demonstrable (then tighten).

## Amendment 2026-11-22 (GATE-HOLD, adjudicator)

- Reverse condition of TEST-SUITE-HOLD-75 met: 14 consecutive green
  gated holds since 2026-11-21 20:26 (cmd a9a73e2a48a6e29b, 16 CPUs,
  12 workers, about 5258 tests) have a median of 139.0 s (last 8:
  137.6 s), against the 125 s soak bound (research 0063).
- Interim bound: gated median 145 s, soak bound 150 s. Target: 120 s
  median stays the standing target.
- Recovery: packages TEST-FUZZ-PARALLEL, TEST-LOOP-WINDOW-5S,
  TEST-LUAJIT-RELOADS-12, then TEST-CALC-GROUP-SPLIT, then
  TEST-PROBE-XDIST-2 (research 0063 section 5); a 5-run gated soak
  after the first three and after the split.
- Why: the suite grew 10.5 percent but the hold about 18.5 percent
  (117.3 to 139.0 s); the cost sits in fixed timing windows and the
  one-worker calc group, not in the test count, so it can be fixed. The
  145 s bound sits above the 139 s median; the 155.7 s outlier is a
  single run.
- Alternatives: packages with no interim bound; a permanent 140 s
  target; waiting for a formal soak. Rejected as in research 0063
  section 6.
- Reverses if: a soak median after the packages is at or under 125 s
  (restore the 120 s bound), the split demonstrates under 90 s
  (tighten), or a soak median exceeds 145 s (regression: bisect, do
  not move the number).

## Note 2026-11-24 (GATE-HOLD-BISECT soak record)

- Soak: six exclusive runs of python tools/suite_run.py through the
  suite gate on main eaa74d7 (wave 53 merged), 16 CPUs, 12 workers,
  5904 tests. Pytest-reported phase sums 146.5, 138.5 and 140.8 s;
  then gate-child wall times 140.1, 142.5 and 139.3 s (median 140.1 s).
  The 145 s interim bound holds without a code change, so nothing in
  this decision moves. The 125 s restore condition is not met.
- Where the time goes: phase 1 is throughput-bound, about 950
  worker-seconds over 12 workers (each busy about 78 s, ending 81 to
  84 s), plus a 3 s start. Phase 2 is 47 to 50 s of serial calc and
  budget calls. The one tail in phase 1 is
  tests/test_shots.py::test_real_render_from_a_real_demo_core (about
  24 s). As a single test late in file order it starts at 63 to 66 s
  and ends 6 to 8 s after every other worker, in all six runs.
- Finding: the pinned pytest 9.2.0 with pytest-xdist 3.8.0 ignores
  xdist_group. Pytest 9 builds nodeid from Node._id, and xdist 3.8
  still writes item._nodeid, so no "@group" suffix reaches the
  scheduler. A minimal repro with 8 tests in one group on 4 workers
  spread them over all 4 workers. In the soaks the calc-a, calc-b and
  supervisor groups also spread across workers. --dist loadgroup
  therefore runs as plain load: the calc group split and the
  supervisor group are not in force. A test-side fix (an xdist_group
  on test_shots to start the render in the first wave) measured no
  effect for this reason and was dropped.
- Next: a row to restore grouping (pin a pytest / xdist pair that
  honours xdist_group, or set the group in tests/conftest.py), then
  re-soak. Re-pinning the calc groups may lengthen phase 1 (research
  0063). Starting the render first is worth about 6 s of phase 1 once
  grouping or ordering works.
- Reverses if: a soak median exceeds 145 s (bisect, do not move the
  number), or grouping is restored and the soak median changes by more
  than 5 s (record the new figures here).

## Amendment 2026-11-24 (TEST-XDIST-GROUP-RESTORE)

- Cause confirmed: pytest-xdist 3.8.0 (the newest release) marks a
  grouped item under --dist loadgroup by assigning item._nodeid =
  "<nodeid>@<group>", while pytest 9.2.0 derives Node.nodeid from
  Node._id, so the worker's collection ids carried no group and
  loadgroup ran as plain load. Not the marker registration, not the
  suite_run arguments, not another conftest hook.
- Fix (test side, pins unchanged): tests/conftest.py wraps
  pytest_collection_finish and, only for an item holding an
  xdist-written _nodeid that differs from its nodeid, puts the
  suffixed id in place (the id's own parse) while the worker sends its
  collection, then restores the plain id. The scheduler dispatches by
  index, so reports, the slow budget and nodeid-keyed tables keep the
  plain id. xdist is not imported. tests/test_xdist_group.py runs a
  child pytest on 4 workers and fails when a group splits (it failed
  before the fix with 6 grouped tests on gw0 to gw3).
- Order: tools/suite_run.py names the test_shots render in
  AL_SUITE_FIRST and tests/conftest.py moves it to the front of the
  collection, so it is dispatched in the first wave after the
  multi-test groups.
- Soak: three exclusive runs of python tools/suite_run.py through the
  suite gate on the package commit, 16 CPUs, 12 workers, 5898 passed
  plus 9 skipped in phase 1 and 21 timing tests in phase 2, all green.
  Gate-child wall 135.6, 137.7 and 136.9 s, median 136.9 s (phase 1
  80.1, 82.1, 81.3 s; phase 2 54.6, 54.7, 54.6 s). Against the
  140.1 s median of the GATE-HOLD-BISECT record, 3.2 s faster: under
  the 5 s record threshold, inside the 145 s interim bound, above the
  125 s restore condition, so no bound moves.
- Alternatives: pin an older pytest that still honours item._nodeid.
  Rejected: it moves a hash-pinned test dependency back across a major
  version and there is no newer xdist release with a fix; the
  conftest wrapper is smaller and untouched by a future fixed xdist
  (it acts only when the ids differ).
- Reverses if: pytest-xdist ships a release that sets the group
  through Node._id (then drop the wrapper and keep the test), pytest
  stops parsing a "@group" id through NodeId.parse, a soak median
  exceeds 145 s (bisect, do not move the number), or a soak median
  reaches 125 s or under (restore the 120 s bound).

## Amendment 2026-11-24 (GATE-HOLD-D dropped)

- Soak: three exclusive runs of python tools/suite_run.py through the
  suite gate on main with TEST-XDIST-GROUP-RESTORE merged (wave 57),
  all green: gate hold 139.7, 136.8 and 134.5 s, median 136.8 s
  (phase 1 about 84 s, phase 2 about 55 s, 21 timing tests).
- History of exclusive soak medians: 146 s (wave 52), 140.1 s
  (GATE-HOLD-BISECT), 136.9 s (TEST-XDIST-GROUP-RESTORE), 136.8 s
  (wave 57). Inside the 145 s interim bound, above the 125 s restore
  condition, so no bound moves.
- Decision: GATE-HOLD-D is dropped (adjudicator ruling 2026-11-24).
  Its only work, kept branch worktree-w52-GATE-HOLD-D at tip
  4f493017b82ad93cce73aa799843cc60b7fb5e9a (a shared session git
  template in tests/al_loopkit.py and tests/test_al_loop_gate_cache.py,
  measured at about 0.5 s), cannot close the 12 s gap to 125 s and is
  not merged; the gain sits inside the about 5 s soak spread. The
  interim bound stays at a 145 s median (soak 150 s) and the target
  stays 120 s. Follow-up row: TEST-SERIAL-PHASE-CUT (the serial timing
  phase, about 55 s).
- Alternatives: re-defer it (rejected: a package that cannot meet its
  accept line stays open for ever); cherry-pick 4f49301 alone
  (rejected: 0.5 s cannot be measured against the soak spread and
  costs a gated run).
- Reverses if: a later soak shows the shared git template alone is
  worth 5 s or more (then cherry-pick the recorded sha), a soak median
  after a later package is at or under 125 s (restore 120 s), a soak
  median exceeds 145 s (bisect, do not move the number), or the
  operator rules the interim bound tightened or the 120 s target
  dropped.

## Amendment 2026-11-24 (TEST-SERIAL-PHASE-CUT, adjudicator)

- Measured first (gated, file-named): phase 2 was 21 timing tests in
  52.05 s, about 51 s of it test time and about 1 s of extra whole-tree
  collection. The calc timing tests (live PoB through LuaJIT, plus the
  fake slow calc) took about 35 s: test_fullstack_calc_on_leg 12.1 s
  (10.9 s of it the measured cold first press), killed calc 5.7 s,
  body_upgrade 5.0 s, luajit memory 4.2 s. The other timing tests took
  about 17 s, with the B1 real loop body's fixed 5 s window at 5.45 s,
  core idle CPU 3.6 s and soak bounded 4.8 s. Each slow test's time is
  the thing its budget measures, so no per-test cut reaches 12 s.
  test_soak bounded and luajit memory red under load (decisions 0084,
  0086), so they are not moved to phase 1.
- Decision: phase 2 of tools/suite_run.py runs as two serial pytest
  streams side by side, still after phase 1 and never beside its xdist
  workers. timing-calc runs the timing tests of CALC_TIMING_FILES
  (test_fullstack, test_math_e2e_live, test_math_perf,
  test_tc_press_staged). timing-rest runs every other timing test: the
  tree with those files ignored, so a newly marked file still runs. One
  switch (SPLIT_TIMING) turns the split off. No assert or budget number
  changes. tests/test_marks.py checks that every timing test that also
  runs the live calc sits in the calc stream.
- Soak: three exclusive runs of python tools/suite_run.py through the
  suite gate on the package commit, 16 CPUs, 12 workers. Every phase was
  green in every run (5932 passed plus 9 skipped in phase 1, 9 calc plus
  12 other timing tests in phase 2) and no timing test was red. Gate
  holds 122.6, 119.6 and 121.3 s, median 121.3 s. Phase 1 took 86.0,
  83.7 and 86.1 s. Phase 2 took about 36 s (timing-calc 35.9, 35.2 and
  34.6 s beside timing-rest 23.9, 22.5 and 22.5 s), against about 55 s
  as one serial run.
- Bound: the soak median is at or under 125 s, so the reverse condition
  of the 2026-11-22 GATE-HOLD amendment is met. The 120 s gated median is
  the bound again, the soak bound is a median under 125 s, and the
  145 s interim bound (soak 150 s) is withdrawn. The TEST-SUITE-HOLD-75
  line "phase 2 stays serial" now reads: each phase 2 stream is serial.
- Alternatives: B, small cuts only (pass the timing files explicitly,
  about 1 s; overlap phase 2 start with the phase 1 tail, 2 to 3 s),
  which comes to about 133 s and misses 125 s; C, drop the row now with
  no soak. C gives up the one lever with a path to the target before it
  is tried.
- Why: phase 2 is about 52 s, about 35 s of calc work and 17 s of the
  rest, so only overlapping the two reaches 125 s. The CPU-share tests
  (B1 loop body, idle CPU, sampler cost) read their own process CPU
  time, which the other process does not add to. The calc tests are
  wall-clock press budgets beside a mostly idle stream on a 16-CPU box.
  The rule that changes is the TEST-TIMING-ALONE "alone, serial"
  isolation, a process choice of research 0049 R3, not a ToS floor or
  a settled budget.
- Reverses if: a later 3-run gated soak median exceeds 125 s, or any
  timing test reds under the split with only this change applied (B1
  real_loop_body at 3 or more clock steps, a calc press budget, an idle
  CPU test). In either case set SPLIT_TIMING to False, restore the
  single serial phase 2 and the 145 s interim bound, and record the
  figures. It also reverses if a later kit change forbids concurrent
  serial streams, or if a soak median exceeds 145 s (bisect, do not
  move the number).

## Note 2026-11-29 (SUITE-WALL-SOAK, adjudicator)

- Runs: python tools/suite_run.py through the suite gate on main
  d854e0dc, 16 CPUs, 12 workers, no loop lane running and no other
  suite in the gate. Run 1: wall 193.5 s, parallel 126.5 s (6464
  passed, 8 skipped, 12 teardown errors), timing-calc 65.6 s,
  timing-rest 26.4 s. Run 2: wall 194.4 s, green, parallel 124.8 s,
  timing-calc 68.3 s, timing-rest 26.6 s. A third run was stopped at
  its start. No timing test was red; the B1 real loop body passed in
  both (its share is printed only on a failure under -q).
- Not quiet: the game ran beside both runs, about 4.4 cores busy in a
  10 s sample during run 2 and the box at 100 percent CPU, against the
  idle box of the TEST-SERIAL-PHASE-CUT soak (phase 1 about 85 s,
  timing-calc about 35 s). Both phases grew by about that load, as in
  session 48 (145.5, 142 and 145 s, also not quiet). These are not a
  valid soak and decide nothing.
- Run 1's 12 errors were all fleet_test_guard reports of
  ops/loop/control/loop.lock/pid deleted at one moment on every
  worker: the scheduled loop tick ending mid-run, not a test fault.
  A whole suite that spans a tick's end can red this way.
- Decision: no reversal. SPLIT_TIMING stays True and the bound stays
  a 120 s gated median with a soak median under 125 s. Turning the
  split off makes phase 2 serial (about 35 + 23 s in place of the
  longer of the two), so it cannot shorten the wall under any load.
- Quiet, for a soak, now also needs the game idle or closed: the
  operator's word or Client.txt idle (decision 0029), never a process
  look. A soak runs only while the operator is away or the game is
  idle, since 12 workers beside the game cost its frame rate.
- Alternatives: reverse on the literal median (rejected: the trigger
  means a quiet soak); keep running soaks until one is under 125 s
  (rejected: it costs the operator's game frame rate and the game
  closing cannot be seen without a process look).
- Reverses if: a soak that meets this quiet rule (no lane, empty
  gate, game idle or closed) gives a 3-run median over 125 s, or a
  timing test reds under the split with only that change applied;
  then SPLIT_TIMING False, the 145 s interim bound back, a 0060
  amendment and the CLAUDE.md Settled edit.

## Amendment 2026-11-29 (SUITE-WALL-SOAK ruling, adjudicator)

- Decision: the quiet 3-run gated soak on main eda583dc (no lane
  running, suite gate empty before run 1, Client.txt last written 33
  to 41 min before, game idle) measured 148.9, 144.2 and 146.0 s wall,
  median 146.0 s, all green (6549 passed, 8 skipped, no reds; no red in
  test_colour_never_alone or test_play_cards). This breaches the 125 s
  soak bound. SPLIT_TIMING stays True. No budget or bound moves, and
  the 145 s interim bound is not restored. The growth is bisected under
  row SUITE-CALC-TIMING-CUT.
- Measurements: parallel phase 95.7, 91.3 and 93.1 s; timing-calc
  52.4, 52.1 and 52.1 s; timing-rest 23.7, 24.7 and 23.8 s. Wall is
  parallel plus max(timing-calc, timing-rest) plus about 1 s, since the
  phase 2 streams run side by side. The TEST-SERIAL-PHASE-CUT soak had
  parallel about 85 s and timing-calc about 35 s.
- Alternatives: (a) SPLIT_TIMING False per the literal reversal text,
  which makes phase 2 serial (about 52 + 24 s) and the wall about
  170 s; (c) raise the bound to about 150 s; (d) leave the Settled
  entry stale. All rejected.
- Why: the split saves about 24 s per run. The growth is in the calc
  timing phase (+17 s; e.g. test_math_e2e_live
  test_augment_stage_within_press_budget 17.0 s, test_fullstack
  test_fullstack_calc_on_leg 11.3 s) and in phase 1 (+8 s), not in the
  split. The reversal clause was written for a split-caused regression.
  Reverting lengthens the wall and cures nothing; moving the number is
  barred (the bisect rule of the withdrawn interim bound).
- Reverses if: a timing test reds under the split with only that change
  applied (then SPLIT_TIMING False); a later quiet soak shows the split
  costs more than it saves (serial total at or below the concurrent
  wall, or a measured split-caused flake); the kit forbids concurrent
  serial streams; or SUITE-CALC-TIMING-CUT brings the 3-run median back
  under 125 s (then this breach note closes).
- Read back: the three runs' wall times and suite_run phase lines in
  the sidecar Logs suite-wall-soak run logs, and fleet_suite_gate.py
  status before each run (empty before run 1; from run 2 another
  AshLight suite_run sat queued "waiting tree-busy" and did not run
  beside the soak).

## Amendment 2026-11-29 (SUITE-CALC-TIMING-CUT, adjudicator ruling)

- Cause: the timing-calc growth (35 to 52 s) is one test,
  test_math_e2e_live test_augment_stage_within_press_budget (16.5 s:
  a cold bow press, then a warm press of a fresh variant), added by
  da6a5d96 (2026-11-28, TC-AUGMENT-WHATIF-LIVE), the only change to the
  four calc timing files since 2026-11-24. Phase 1 grew with the test
  count (6549 to 6606) and with module-scoped fixtures rebuilt on every
  worker that drew one of their tests under --dist loadgroup: per
  phase-1 run test_play_fit 95.9 s of setup over 10 workers (one
  browser sweep is about 16 s), test_floor_static 52.0 s over 10,
  test_kindler_result_ui 41.4 s over 6, test_a11y_render 32.2 s over 5,
  test_marks 28.8 s over 6, plus test_release_notes and test_updater.
- Decision: phase 2 runs three serial streams side by side:
  timing-calc-a (test_fullstack.py and test_math_e2e_live.py with the
  augment test deselected; the fullstack ring press and the e2e
  presses share one probe cache), timing-calc-b (suite_run.CALC_B: the
  augment test, test_math_perf.py, test_tc_press_staged.py) and
  timing-rest unchanged. SPLIT_CALC in tools/suite_run.py (default
  True) merges a and b into the one timing-calc stream. The seven
  modules above each take one xdist_group of their own, so their
  fixture is built once per run (distribution only; their tests are
  not timing tests). No budget, assertion, bound or rerun plugin moves.
- Alternatives: (b) move test_math_perf.py alone into timing-rest
  (saves about 6 s, the bound still missed); (c) no phase-2 change,
  record and leave the row open. Both rejected.
- Why: two calc streams halve the serial calc wall (51 s to about
  29 s); each luajit is single-threaded on a 16-CPU box, the press
  margins are about 2x (warm about 6 s against 12 s, cold about 10 s
  against 30 s), and the memory and cold-start budgets are per
  process.
- Measured (quiet: no lane running, gate empty, Client.txt 63 to 76
  min old): a first soak read 109.7 / 107.0 / 104.0 s but each run had
  one red, the leak sweep's structural check on a new test line (an
  escaped newline before a decorator read as an address); fixed and
  not counted. The counted gated soak: 120.1 / 105.2 / 106.0 s wall,
  median 106.0 s, all green (6606 passed, 8 skipped; 5 + 5 + 12 timing
  tests). Phases: parallel 75.8 / 75.1 / 76.8 s; timing-calc-a 28.5 /
  29.3 / 28.4 s; timing-calc-b 25.4 / 26.2 / 25.6 s; timing-rest 22.9 /
  23.8 / 24.0 s. The 2026-11-29 breach note closes.
- Reverses if: a timing or calc test reds under the three streams with
  only this change applied, or a quiet 3-run gated soak median exceeds
  125 s (then SPLIT_CALC False, a regression row, or the augment test in
  a stream of its own); or the kit forbids three concurrent streams. A
  grouped module reverses to no group if its group becomes the phase-1
  critical path.
- Read back: the sidecar Logs suite-calc-cut soak1..3 logs and
  results.json (counted run), first-red/ (the uncounted soak),
  durations0.log and phase1-dur.log (the per-test durations).

## Note 2026-12-05 (TEST-SUITE-WALL-SOAK-20261204)

- Runs: python tools/suite_run.py through the suite gate on main
  65445e8b, three back to back. Quiet: loop HALTed for the soak, no lane
  running, gate empty before each run, Client.txt last written
  2026-11-29 (game idle). Wall 112.9, 117.1 and 116.7 s, median
  116.7 s, all green (7293 passed, 9 skipped; 5 + 5 + 13 timing tests).
  Phases: parallel 79.3 / 83.2 / 81.9 s; timing-calc-a 28.2 / 29.5 /
  29.9 s; timing-calc-b 32.5 / 32.7 / 32.5 s; timing-rest 32.3 / 32.5 /
  33.5 s. No calc red and B14 task_ms_per_push passed in all three.
- Decision: no reversal. The session 62 146 s and 234 s walls and the
  B14 5.20 ms red were load, not regression; SPLIT_TIMING and SPLIT_CALC
  stay True, no budget or bound moves.
- Read back: the sidecar Logs soak-20261205 run1..3 logs and summary.

## Amendment 2026-12-24 (BATCH-GATE-COVERS, session 83 ruling)

- Decision: when a package's gated selection has not started and its merge
  batch gets a full gate, the batch gate covers that selection, and the
  package withdraws its queued run. If the batch gate reds, the integrator
  finds the package at fault, takes it out and gates the rest again. One
  full gate per batch.
- Why: the whole suite holds the same tests. Checked 2026-12-24 by
  collection: the phases of tools/suite_run.py collected 8051 + 5 + 6 + 15
  = 8077 test ids, the same set as one plain collection, none missing. A
  test that skips by itself (an opt-in switch, no calc component) skips in
  a package's selection too.
- Alternative: run every selection and then the batch gate (rejected: the
  queue was about 16 runs deep, near the gate's wait limit).
- Reverses if: a selection holds a test the whole suite deselects, or
  batch reds often cannot be traced to one package.

## Amendment 2026-12-24 (BATCH-GATE-EXCLUSIVE, session 83 ruling)

- Decision: the merge gate of the session 83 batch (f6a23006) runs with the
  kit's `--exclusive` option, plus one rerun if needed. No standing use.
- Why: FLEET item 16 c provides it for a suite that needs the whole box. Two
  gates of this batch went red mostly on time limits while other suites
  shared the box, and a third red costs every tree more slots than one
  exclusive run.
- Alternatives: queue as usual (rejected: the same load again); loosen the
  limits or accept a partial proof (rejected: the calc phases must be green
  on the exact tree, or proven alone and explained, before a push).
- Result: green on the first exclusive run; the rerun was not used.
- With decision 0117: its wider per-test ceilings came later that day by a
  ruling of their own, no product budget moved, and its second look at a
  red is for the loop's own gate only, never for a merge batch.
- Reverses if: an exclusive run is wanted as a habit (then a ruling of its
  own), or MAIN withdraws the option.

## Amendment 2026-12-24 (decision 0117)

- The 120 s median and 125 s soak bound on the whole suite's hold no longer
  apply. The 260 s suite ceiling does.
- Suite children run at normal CPU priority and SPARE_CPUS is 0. An agent's
  own run outside the gate waits while this tree holds the gate and runs below
  normal.
- In the loop's own gate, a suite whose every red is a proven time limit runs
  exactly those tests again alone, 3 times (tools/suite_confirm.py). A rescue
  of B1 or of a test in a split stream counts as a red for the split's
  reverses-if above; every tick names the rescues.
- The per-test ceilings are 6 s unmarked and 30 s slow.
- TC-LOAD-BUDGET-QUIET: quiet values not measured; the estimates of 0024 R7
  stand, budgets unchanged.
- Why, evidence and reverses-if: decision 0117.

## Amendment 2026-12-24 (A11Y-EMPTY-STATUS-LINES, B2 tick test is timing)

- Decision: tests/test_budget_tick.py's B2 test (the wall-clock tick budget)
  carries the `timing` mark, so it runs in phase 2, never beside the phase 1
  workers. B3 (stat and open counts) stays unmarked. No budget or assert
  moves.
- Why: a loop gate red on B2 alone in phase 1 (CPU 58 percent average, 99
  peak) against a lane diff of web/, app/test/ and one browser test, none of
  which the tick reads (a test core watches no web root). On the same tree
  the test alone read 0.294 ms net on the worst case (limit 2 ms) and 0.120
  ms net on the campaign (limit 0.3 ms). Item 2 already puts a timing or
  budget test apart. The gate output held no measured value, so load is the
  inferred cause; the same diff adds a little browser work to phase 1
  (tests/test_a11y_render.py, 9 s for the whole file alone).
- Alternatives: change nothing and rerun (rejected: an unmarked test gets no
  second look, so the same load reds it again); widen the budget (rejected:
  no budget moves for load noise).
- Reverses if: B2 reds in phase 2 too (then a regression row and a bisect),
  or the split is withdrawn.
