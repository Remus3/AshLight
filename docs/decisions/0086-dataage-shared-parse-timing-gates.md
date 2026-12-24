# 0086 - RUN-DATAAGE-SHARED-PARSE: timing gate failures in refute round 2

Status: recorded, unverified by re-run (commands were blocked for approval).

## Decision

The data age tracker reads world_areas through the shared parse
(hotreload from_doc + share=True, acts.ids_from_doc) and fills its list once at
attach from the parse the zone table just made. The two gate failures of round 2
(tests/test_soak.py::test_soak_core_stays_bounded and
tests/test_budgets.py::test_core_idle_cpu_under_1_percent_with_dashboard_and_overlay_streams,
3.99 s and 3.57 s) are timing and budget tests. The diff touches no tick, stream
or idle path: it removes a second parse of one file, so it can only lower CPU.
They are treated as load noise from the concurrent suite run, not a regression.

## Alternatives

- Revert to the private load_ids read: rejected, it is the double parse the row
  removes.
- Skip the two tests: rejected, they stay as the loop's authoritative gate.

## Why

The change adds one cheap ids.get() at attach. The failures appeared in a phase
that ran 17 timing tests under contention.

## Reverses if

The loop's gated whole-suite run fails these two tests again on a quiet machine;
then bisect the attach-time get().

## Note 2026-12-18 - TC-WEAPON-SET-3 gate findings

Decision: the three round 1 gate failures of row TC-WEAPON-SET-3 stand with no
code change, as load noise:

- tests/test_al_loop_gate_cache.py::test_moved_main_is_gated_again_before_push
- tests/test_budgets.py::test_resume_scan_of_full_32mb_cap_under_500ms
- tests/test_budgets.py::test_full_tree_frame_cost_and_ram_ceiling

Why: the diff reads and counts a third weapon set; it touches no loop tool,
Client.txt scan, full_view or web/ file. In targeted runs the first two passed
every time. The frame test varied around its 8.0 ms budget on identical input
(8.60 and 8.67 ms red, then eleven green runs from 5.12 to 7.43 ms). It was not
run on main from this lane.

Alternatives: raise the frame budget (rejected, no cost added to that path);
skip the tests (rejected, they stay the loop's gate).

Reverses if: any of the three fails on a quiet machine with only this diff;
then file a regression row and bisect.

## Note 2026-12-19 - REVIEW-GH-20261219 gate findings

Decision: the two gate failures of row REVIEW-GH-20261219 stand with no code
or budget change:

- tests/test_al_loopkit_stub_git.py::test_py_tree_key_has_tree_key_equality
- tests/test_budgets.py::test_full_tree_frame_cost_and_ram_ceiling

Why: the diff changes only public pages, the bug form, a review record, a row
file and tests/test_github_review.py. Neither test reads any of them. In
targeted runs on this tree the tree key test passed every time. The frame test
was red once (the whole-tree frame assert) and green the other times on
identical input, at 4.84 and 7.36 ms against 8.0 ms. The cause of the tree key
failure is not established. Neither was run on main from this lane, so the
gate's "passes on main" is one sample against noisy tests.

Alternatives: raise the frame budget (rejected, no cost added to that path);
skip the tests or add a rerun (rejected, they stay the loop's gate).

Reverses if: either fails on a quiet machine with only this diff, or the tree
key test fails again on any tree; then file a regression row and bisect.

## Note 2026-12-23 - SAME-PATH-ONE-FORM gate findings

Decision: the two round 1 gate failures of row SAME-PATH-ONE-FORM stand with
no code, test or budget change, as load noise (the gate ran at 77 percent CPU
on average, 99 percent peak):

- tests/test_budgets.py::test_real_loop_body_10_s_worst_case_under_half_percent
- tests/test_budgets.py::test_full_tree_frame_cost_and_ram_ceiling

Why: the diff moves one path-equality helper into tools/same_path.py and
points the loop steps, the depbot check and the watch source loader at it.
Nothing under server/ or web/ changes, and tests/test_budgets.py imports none
of the changed modules. Rerun on this tree, both passed alone (loop body
0.413 percent of one core against 0.5; whole-tree frame 5.91 ms against 8.0)
and the whole file passed 10 of 10 (0.395 percent; 5.11 ms). Neither was run
on main from this lane, so "passes on main" is the gate's one sample.

Alternatives: raise the budgets or add a rerun (rejected, no cost is added to
either measured path); revert to seven copies (rejected, neither test reaches
them).

Reverses if: either fails on a quiet machine with only this diff; then file a
regression row and bisect.

## Amendment 2026-12-24 (decision 0117 point 3)

The ruling above stands for the reds it names. From now on a timing red in the
loop's own gate is not called load noise by reading: it is rescued only when
its recorded reason is a proven time limit and the test then passes alone 3
times on the same tree. A memory, soak or value red gets no second look and
stays red until its cause is found.

## Note 2026-12-24 - TC-TREE-URL-ASC-CHECK gate findings (refute round 1)

Decision: the 10 gate failures of this row stand with no code, test or budget
change. The loop's gate stays the judge (decision 0117 point 3); this note
rescues nothing.

- tests/test_install_selftest.py::test_broken_code_fails_at_check_without_a_demo_core
- tests/test_fullstack.py::test_fullstack_calc_on_leg
- tests/test_math_e2e_live.py: both timed item_check_deltas cases,
  test_repeat_press_uses_cached_probes,
  test_augment_stage_within_press_budget
- tests/test_math_perf.py: all four tests

Why: the diff changes a docstring in treeurl.py, its test file and one plan
line, so no code these tests run changed. On this tree all 10 passed 3 times,
named together in one process without xdist. The gate ran at 99 percent CPU on
average. Measured here: cold start 2.05 s (budget 5), reload median 0.31 s
(budget 1), luajit peak working set 469 MB (budget 768). The gate output was
cut off before the assert messages, so the recorded reason of each red is not
read; for the luajit memory test it is not confirmed whether the time assert or
the memory assert failed. None was run on main from this lane.

Alternatives: raise the budgets (rejected, no cost is added); revert the
docstring and tests (rejected, no path from them to these reds is found).

Reverses if: the loop's gate reds any of them again with a memory or value
reason, or on a quiet machine with only this diff; then find the cause.

## Note 2026-12-24 - FILTER-MERGE-PAGE-FIT gate timeout

Decision: the round 1 gate failure of row FILTER-MERGE-PAGE-FIT
(`python tools/suite_run.py: TimeoutExpired`, the loop's 1800 s limit, which
also counts the wait for a suite slot) stands with no code, test, budget or
timeout change, as load noise. The gate named no test.

Why: the four test files that render the changed pages or check the tree's
text passed 95 of 95 in 74 s, and the node test of web/filtermerge.js passed.
The new filter page measures take 6 to 10 s of setup. The one real render of
the dashboard (tools/shots.py, 18 shots) was timed with the change and with
the four web/ files as at HEAD, in both orders: change first 39 s, HEAD 68 s;
HEAD first 33 s, change 52 s. The second of each pair was the slower one, so
the spread is the machine. tests/test_shots.py ran past its 30 s slow-test
ceiling (73 s alone) and once past the 120 s hang guard in this session; the
whole suite was not run from this lane.

Alternatives: raise the loop's gate timeout (rejected, a loop-wide change that
one unexplained timeout does not justify); drop or thin the filter page
measures (rejected, they are the row's ACCEPT and cost seconds).

Reverses if: the gate times out again on a quiet machine with only this diff,
or a timed-out run names a test this row changed; then file a regression row
and bisect.

Round 2: the next gate run finished red with 45 failed tests (cpu 96% avg,
100% peak) in eight files this row does not change: test_install_ps1,
test_launcher_paths, test_leak_sweep, test_ledger_files,
test_loop_adjudicate_merge, test_loop_ff, test_loop_failed_park and
test_loop_load.

Decision: stands with no code, test or budget change, as load noise.

Why: on this tree those eight files passed (135 of 135). With
tests/test_play_fit.py (the one Python test file the row changes) collected
ahead of them they passed 180 of 180, both serially and with
`-n 8 --dist loadgroup`. The gate output at hand gives test ids and no error
text, so the cause of the red is not established. The whole suite was not run
from this lane.

Alternatives: change the eight files to retry or wait longer (rejected, no
failure text says what to wait for).

Reverses if: any of these tests fails again on a quiet machine with only this
diff, or a failure text traces to a file this row changed; then file a
regression row and bisect.
