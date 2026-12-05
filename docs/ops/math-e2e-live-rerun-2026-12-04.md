# TEST-MATH-E2E-LIVE-RED-20261204 re-run record (2026-12-04)

Row: test_math_e2e_live.py::test_item_check_deltas_come_from_pob[body_upgrade]
and ::test_augment_stage_within_press_budget went red in the
AUDIT-61-CALC-IDLE-READS lane gate (ruled outside that diff, merge 4f61e6a2).

## Runs (main a0819fa7, real calc, lane worktree)

Budgets (tests/tc_live_util.py BUDGET): first_press_s 30 s, press_s 12 s.

The two named tests together, three runs (body is the first press here):

- run 1: pass; body 6.79 s, augment first 15.61 s, augment warm 7.71 s
- run 2: pass; body 14.29 s, augment first 17.57 s, augment warm 8.36 s
- run 3: pass; body 14.27 s, augment first 19.25 s, augment warm 7.30 s

The whole module in file order (body is a warm press after the ring, held
to press_s 12 s, as in the gate), two runs:

- run A: body 12.74 s, red (12.74 > 12.0); the other 6 tests passed
- run B: 7 passed; ring 16.82, body 6.86, amulet 5.55, bow 8.11,
  augment first 6.26, augment warm 6.59 s

System CPU during the runs (GetSystemTimes over 5 s, 16 logical CPUs):
99.5 and 96.7 percent busy, so the machine was not quiet (other lanes and
suites running).

## Verdict

Load noise (decision 0080), not a regression. The press times are bimodal:
about 6.8 s when the box has room and 12.7 to 14.3 s at 97 to 100 percent
system CPU, the same item and the same code. The only server change in the
suspect window (d5dd34bf..a0819fa7) on the calc path is the game_idle gate
of plug/confighonest.py and plug/rotation.py, which only cancels or skips
background reads and adds no work to a press. No budget moves.

## Deviation from ACCEPT

ACCEPT asks for three passes through fleet_suite_gate.py on a quiet main.
A lane may not run the kit suite gate (its shell allow-list has
python -m pytest only), and the machine was saturated. Ruling (lane,
self-adjudicated): the three targeted pytest runs on main, all green, plus
the green whole-module run and the measured load close the row as load
noise. Alternatives: hold the row open until a quiet window (rejected, the
loop has no quiet window while lanes run and the row would idle); raise
press_s (rejected, the quiet figure 6.8 s is far inside 12 s). Reverses if:
the loop's gated whole suite reds either test again on a quiet machine with
main only; then file a regression row and bisect from d5dd34bf.
