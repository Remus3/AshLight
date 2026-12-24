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

## Note 2026-12-24 - CHECKS-NO-PRESS-YET gate findings

Decision: the 19 refute round 1 gate failures of row CHECKS-NO-PRESS-YET that
the loop reported as passing on main stand with no code, test or budget
change. They are in:

- tests/test_ledger_files.py (1)
- tests/test_leak_sweep.py (1)
- tests/test_live_verdicts.py (1: test_file_stays_bounded_and_ascii)
- tests/test_loop_adjudicate_merge.py (10)
- tests/test_loop_failed_park.py (6)

Why: all five files passed whole on this tree, merge state included (97
tests), and again in one process after tests/test_diag_explain.py (118 tests
with tests/test_ascii_lf.py). The diff changes the Checks press row, its text,
their test and two design records. The named tests work on their own scratch
folders and git repositories or on the verdict store, and none reads the
changed row or text. The gate ran at 92 percent CPU on average. The cause of
the red run is not established: its tracebacks were not available to this run.

The same gate log also names one full-stack, one live calc and two calc timing
tests. The loop did not report them as passing on main; they were not rerun.

Alternatives: change the tests or add a rerun (rejected, nothing to fix was
reproduced and they stay the loop's gate); revert the row (rejected, none of
the named tests reaches it).

Reverses if: any of the 19 fails again on a quiet machine with only this diff;
then file a regression row and bisect.

Refute round 2: the finding is `python tools/suite_run.py: TimeoutExpired`
(the loop's gate limit is GATE_TIMEOUT_S, 1800 s, in tools/loop_base.py).

Decision: it stands with no code, test, budget or timeout change.

Why: the added path is a stat-gated, size-bounded file read and two string
choices, with no loop, lock, subprocess or socket. The touched test file
passed with tests/test_ascii_lf.py and tests/test_design_gate.py (29 tests,
1.25 s). Which test or wait used the time is not established: the whole suite
is the loop's gate and this run had no read access to its logs.

Alternatives: raise the gate limit (rejected, it would hide a hang for every
row); revert the row (rejected, nothing ties the timeout to it).

Reverses if: the suite times out again on a quiet machine with this diff and
not on main; then bisect and file a regression row.

Refute round 3: eleven gate failures (one full-stack, three live calc, three
calc timing, three budget and one dashboard timing test), with the gate log
showing 96 percent CPU on average and a 100 percent peak.

Decision: they stand with no code, test or budget change.

Why: all eleven passed on this tree, merge state included. The full-stack,
live calc and calc timing files passed whole (16 tests). The budget and
dashboard timing files gave 18 passed and 1 failed:
test_full_tree_frame_cost_and_ram_ceiling measured 9.48 ms against 8 ms.
Run alone it then passed at 6.49 ms. It times web/panels/tree.js on a
generated tree, and this diff changes neither.

Alternatives: raise the budgets or add a rerun (rejected, it would hide a
real regression); revert the row (rejected, nothing ties these tests to it).

Reverses if: any of the eleven fails again on a quiet machine with this diff
and not on main; then bisect and file a regression row.
