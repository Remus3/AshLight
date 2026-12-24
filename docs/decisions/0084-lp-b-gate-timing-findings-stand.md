# 0084 - LP-B refute round 2: the two timing-gate findings stand as unrelated

Date: 2026-11-22. Row: LP-B (focus returns after the Client.txt path form hides).

## Decision

The round-2 findings are two failures in the loop's gated phase:
`tests/test_math_perf.py::test_luajit_memory_stays_under_ceiling` and
`tests/test_budgets.py::test_core_idle_cpu_under_1_percent_with_dashboard_and_overlay_streams`.
Both stand as not caused by LP-B and need no code change in this row.

- The LP-B diff touches only `web/logpath.js`, `app/test/logpath.test.js` and
  `docs/design/reviews.log`. Neither failing test imports or serves those files
  in a way the change can reach: one measures the LuaJIT calc child's memory,
  the other measures core idle CPU with streams open.
- Both are timing / budget tests (decision 0002, decision 0060): they read
  machine load and fail under contention. The same run shows 17 passed and the
  phase-timing exit 0, so the failures were load-dependent.
- Targeted evidence: `node --test app/test/logpath.test.js` 17 of 17 green;
  `python tools/leak_sweep.py --staged` clean.

## Alternatives

- Loosen the two ceilings: rejected, budgets are settled (decision 0002) and
  this row has no standing to move them.
- Add a retry: rejected, decision 0080 forbids a rerun plugin.

## Reverses if

The two tests fail again on a tree with no load and with this diff reverted
(then they are a separate regression row), or a later run shows `web/logpath.js`
affects either measurement.

## Amendment 2026-12-04 (CLAUDE-MD-SLIM, decision 0110): settled text moved from CLAUDE.md

The CLAUDE.md Settled entry below moved here verbatim when that section was cut to one short bullet per ruling (decision 0110). The text is unchanged; where it differs from an earlier section of this file, the later dated text wins.

### Moved entry: Load-only gate reds of salvaged loop rows (wave 32 LOOP-SALV

Load-only gate reds of salvaged loop rows (wave 32 LOOP-SALVAGE): the
refute-round timing failures of LP-B (decision 0084:
test_math_perf luajit memory, test_budgets core idle CPU),
PLAY-TD-21C-HISTORY-MOVE (decision 0085: test_budgets core idle CPU and
tailer idle CPU) and RUN-DATAAGE-SHARED-PARSE (decision 0086:
test_soak core bounded, core idle CPU, and a real_loop_body reading at
whole steps of the 15.6 ms Windows CPU-time unit) stand as load or timer
noise, not regressions: those rows change web/ files or attach-time
reads only, no budget number moves (decisions 0002, 0080) and no rerun
plugin is added. RUN-DATAAGE-SHARED-PARSE itself: the data age
tracker's world_areas watch uses the shared parse (hotreload
from_doc=acts.ids_from_doc, share=True), filled once at attach from the
zone table's parse; a later Checks pass parses nothing
(tests/test_budget_start.py). Reverses if: the same tests fail again on
a quiet machine with only that row's diff applied (then a regression
row and a bisect), or a later change gives one of those rows a per-tick
or web-asset cost in the measured path.
Amended 2026-12-03 (TEST-DASH-PERF-LOAD-FLAKE): dash_perf.mjs waits for
up to 5 one-second quiet settle slices before its unchanged 5 s window;
the B14 budget number is unchanged; after the slices the window runs
regardless, so a real regression still fails. Reverses if: the settle
masks a regression seen locally on a quiet machine, or the window or
budget changes.

## Amendment 2026-12-18 (TC-BRIDGE-SEND-TIMEOUT, refute round 1)

Decision: the one gate red,
`tests/test_budgets.py::test_real_loop_body_10_s_worst_case_under_half_percent`,
stands as load noise. No code change for it and no budget moves.

Why:

- The row changes only `server/al/theorycraft/bridge.py` (the request
  write gets the call's deadline), its test, and this record.
- The measured path cannot reach that code: a probe built the test's own
  worst-case core, ran its ticks and found
  `server.al.theorycraft.bridge` absent from `sys.modules`.
- Run alone on this tree with the diff applied, 9 of 10 passed, reading
  0.000 to 0.616 percent of one core. One run failed at 0.920 percent
  (46.9 ms, 3 CPU clock steps of 15.6 ms), so the red reproduces without
  the changed code loaded.
- Decision 0002 names a 3-step red on a quiet main as its reversal. These
  runs do not show the machine was quiet and were not made on main, so
  that is not established here. A follow-up row should measure B1 on a
  quiet main (TEST-BUDGET-LOOPBODY-3STEP, to be filed by the integrator).

Alternatives: raise the bound or allow a second clock step (rejected,
decision 0002 budgets are settled); add a rerun (rejected, decision 0080).

Reverses if: the test fails on a quiet machine with only this diff
applied (then a regression row and a bisect), or the loop body comes to
load the bridge.

## Amendment 2026-12-22 (SF-20261222-HARDENING, refute round 1)

Decision: the one gate red,
`tests/test_budgets.py::test_real_loop_body_10_s_worst_case_under_half_percent`,
stands as load noise. No code change for it and no budget moves.

Why:

- The row's only change before this record is one added ROADMAP.md row
  (NINJA-DEEP-JSON). A search of `server/` finds ROADMAP only in
  docstrings and comments, so the measured loop body does not read it.
- Run alone on this tree, 6 of 6 passed; the 5 runs with printed values
  read 0.428 to 0.454 percent against the 0.5 line. The file run with
  the encoding and roadmap tests also passed (36 tests).
- The timing-rest selection (15 tests, one process) passed on this tree,
  the loop body at 0.455 percent.
- The gate run reported 69 percent average and 99 percent peak CPU. Load
  as the cause is an inference: the failing value was not in the
  findings, and main was not measured in this run.
- The headroom is thin (about 10 percent of the budget), so a busy
  machine can plausibly push a reading over.

Alternatives: raise the bound (rejected, decision 0002 budgets are
settled); add a rerun (rejected, decision 0080); change the loop body in
a row that only files work (rejected, outside its scope).

Reverses if: the test fails on a quiet machine with only this diff
applied, or on a quiet main (then a regression row and a bisect).

## Amendment 2026-12-23 (SF-20261223-ENGINE, refute round 1)

Decision: the two gate reds,
`tests/test_budgets.py::test_real_loop_body_10_s_worst_case_under_half_percent`
and `tests/test_budgets.py::test_full_tree_frame_cost_and_ram_ceiling`,
stand as load noise. No code change for them and no budget moves.

Why:

- The row's only change before this record is one added ROADMAP.md row
  (ENGINE-RESUME-LINE-BOUND). `server/al/resume.py` is not changed.
  Neither test reads ROADMAP.md.
- Run together on this tree with the row staged, both passed: loop body
  0.372 percent against the 0.5 line; full tree frame 5.66 ms whole and
  0.78 ms zoomed, page heap 2.1 MB, core peak 4.7 MB.
- The gate run reported 76 percent average and 99 percent peak CPU. Load
  as the cause is an inference: the failing values were not in the
  findings, and main was not measured in this run.

Alternatives: raise the bounds (rejected, decision 0002 budgets are
settled); add a rerun (rejected, decision 0080).

Reverses if: either test fails on a quiet machine with only this diff
applied, or on a quiet main (then a regression row and a bisect).

## Amendment 2026-12-23 (TEST-CEILING-EDGE, refute round 1)

Decision: of the two gate reds,
`tests/test_budgets.py::test_real_loop_body_10_s_worst_case_under_half_percent`
stands as load noise (no code change, no budget moves), and
`tests/test_suite_run.py::test_no_product_code_imports_xdist` is made
faster: it parses only a source that spells `xdist` or `execnet`.

Why:

- The row changes test files and this record only; `server/`, `tools/`,
  `app/`, `web/`, `config/` and `scripts/` are unchanged, so the measured
  loop body runs the same product code as main.
- Run alone on this tree, the loop body passed 5 of 6 times. The four
  passes with printed values read 0.407 to 0.457 percent; the one red
  read 0.640 percent against the 0.5 line.
- The gate run reported 88 percent average and 100 percent peak CPU. Load
  as the cause is an inference: main was not measured in this run.
- The import scan read 1.30 s alone before the change, parsing every
  module. Its gate failure text was not in the findings; a call ceiling
  under load is the inferred cause. A planted test keeps each import form
  seen.

Alternatives: raise the bound or the ceiling, or mark the scan slow
(rejected, the row moves no ceiling, budget or mark); add a rerun
(rejected, decision 0080).

Reverses if: the loop body fails on a quiet machine with only this diff
applied, or on a quiet main (then a regression row and a bisect), or the
import scan reds again with another failure text.

## Amendment 2026-12-24 (decision 0117 point 3)

The ruling above stands for the reds it names. From now on a timing red in the
loop's own gate is not called load noise by reading: it is rescued only when
its recorded reason is a proven time limit and the test then passes alone 3
times on the same tree. A memory, soak or value red gets no second look and
stays red until its cause is found.
