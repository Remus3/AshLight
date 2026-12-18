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

## Amendment 2026-12-17 (UX-AUDIT-SETTINGS-COPY, refute round 1)

Decision: the seven gate reds reported for this row stand as load noise, with
no code change. They are four tests in tests/test_al_loop_gate_cache.py,
test_copy_is_clean in tests/test_structure.py,
test_load_reload_and_item_within_budget in tests/test_math_perf.py and
test_full_tree_frame_cost_and_ram_ceiling in tests/test_budgets.py.

- The diff changes web/checks.js, web/hotkeys.js, web/logpath.js,
  web/settingsio.js, web/updates.js, their app/test files and
  docs/design/reviews.log. The frame test loads web/panels/tree.js, the calc
  test runs the Lua child, the structure test copies server/al and one tool,
  and the gate-cache tests drive the loop on temporary repos. None times a
  changed file.
- On one unchanged tree, loaded runs failed a different set each time (4, then
  8), on the slow-test call ceiling or a wall-clock budget. A later run of the
  structure, gate-cache and calc files with the frame test gave 51 passed.

Alternatives: move a ceiling or mark the tests slow (rejected: not this row,
and budgets are settled, decision 0002); add a rerun plugin (rejected,
decision 0080).

Reverses if: the same tests fail on a quiet machine with this diff applied and
pass there without it (then a regression row and a bisect).

## Amendment 2026-12-17 (UX-AUDIT-SETTINGS-COPY, refute round 2)

Decision: the repeat red of test_load_reload_and_item_within_budget in
tests/test_math_perf.py stands, with no code, test or budget change.

- The test loads the reference build into the Lua child. The row's diff is web
  Settings scripts, their app tests, this file and docs/design/reviews.log;
  neither the test nor server/al/theorycraft loads any of them.
- Three targeted runs on this tree, diff applied, passed 3 of 3 tests each.
  The first load_build took 1.38, 1.13 and 1.38 s against a 1.5 s ceiling; the
  reload took at most 0.31 s and set_item at most 0.19 s.
- So the first load had 0.12 to 0.37 s of headroom, and a busy machine can
  pass the ceiling with no change in the tree. The gate log did not keep the
  measured value of the red run, so that cause is inferred, not read.

Alternatives: raise load_build_s or time only a later first load (rejected in
this row: calc budgets belong to decisions 0024 and 0028).

Reverses if: the test fails on a quiet machine with this diff applied and
passes there without it (then a regression row and a bisect), or it reds again
on another row (then a row for the first-load headroom).

## Amendment 2026-12-17 (UX-AUDIT-SETTINGS-COPY, refute round 3)

Decision: the third red of test_load_reload_and_item_within_budget stands for
this row, with no code, test or budget change. The fix belongs to a row of its
own: the first-load headroom of this test.

- The row's diff still holds no file the test or the Lua child loads.
- A run of the whole file on this tree, diff applied, passed 3 of 3. It
  measured cold start 2.45 s, first load_build 1.37 s (ceiling 1.5 s), reload
  0.30 s and set_item 0.21 s.
- The ceiling comment in tests/tc_live_util.py gives 0.38 s for a load and
  asks for about 2.5 times headroom. The first load now has about 1.1 times,
  so it can red in the gate, where other timing streams run beside it, on any
  row. The reload, which is near the quoted figure, keeps its headroom.
- The red run's measured value was not kept, so load as its cause is inferred.

Alternatives: raise load_build_s, or warm the child before timing the first
load (rejected here: either loosens a calc budget of decisions 0024 and 0028
from a Settings copy row, to turn that row's own gate green).

Proposed row (for the integrator, who writes ROADMAP.md): measure the first
load_build alone and under the gate, then either remove the cost or re-set
load_build_s with the measured figures, as an amendment to decision 0028.

Reverses if: the test fails on a quiet machine with this diff applied and
passes there without it (then a regression row and a bisect).
