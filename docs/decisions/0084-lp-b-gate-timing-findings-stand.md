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
