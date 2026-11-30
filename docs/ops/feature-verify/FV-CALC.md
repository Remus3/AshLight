# FV-CALC: optional PoB calc, feature verify

Row: FV-CALC (FEATURE-VERIFY, operator order 2026-11-29, decision 0102).
Run: 2026-11-29, lane worktree at main 09a3e383, on the dev host with the
optional calc component installed (pinned PoB-PoE2 and LuaJIT in the
sidecar), plus the demo-instance probe tests/test_fv_calc.py.

Brief: the named brief file was not in the tree at the run's base commit.
Lane ruling: the feature list below is taken from the settled calc entries
of CLAUDE.md (decisions 0018, 0022, 0024, 0025, 0027, 0028, 0041, 0081,
0091, 0093, 0100 and the TC-CALC-* amendments). Reverses if: the brief
lands with a feature not listed here (then add a row and re-run its file).

Result: 18 features, 18 PASS, 0 FAIL, no FIX-FV-CALC row filed.

## Features

- F01 Calc component pin and setup (decision 0018: hash-pinned PoB and LuaJIT, content digest, opt-in setup, pin policy): PASS - tests/test_tc_pin.py 61 passed, tests/test_install_calc.py green.
- F02 LuaJIT build toolchain (decision 0027: system compiler else pinned WinLibs, re-hash before build, toolchain removed after a verified exe): PASS - tests/test_tc_pin.py toolchain tests green.
- F03 Stdio JSON bridge on the live PoB (decision 0022: ALB1 replies, numeric outputs, reload without leaks, 0.1 percent of PoB GUI): PASS - tests/test_tc_bridge.py live tests green.
- F04 Lua file pin check before each start (0022 amendment TC-CALC-VERIFY-USE): PASS - tests/test_tc_bridge.py green.
- F05 Child confinement (TC-CALC-CONFINE-PROC job object, UI limits mask 0xFF, Low integrity; TC-CALC-CONFINE-LUA lockdown probe): PASS - tests/test_tc_bridge.py test_live_confined_calls_fail and the job tests green.
- F06 PoB API drift guard (decision 0028): PASS - tests/test_tc_pob_drift_guard.py live test green.
- F07 Calc budgets and GC ceiling (decision 0024 R7, 0028: load, reload, item, 384 MB Lua heap): PASS - tests/test_math_perf.py green (luajit memory 5.15 s, load/reload/item 0.99 s), run file-named on a quiet tree.
- F08 PoB-backed item check deltas and per-mod weights, staged press (decision 0024 and its 2026-11-19 amendment): PASS - tests/test_math_e2e_live.py (timed and untimed) and tests/test_tc_press_staged.py green; tests/test_tc_delta.py, tests/test_tc_stages.py green.
- F09 Killed calc falls back, then recovers; idle stop never mid-press (TC-CALC-IDLE): PASS - tests/test_math_e2e_live.py test_killed_calc_falls_back_then_recovers, tests/test_tc_wire.py idle tests green.
- F10 Weapon the main skill cannot use is a worded downgrade (decision 0032 amendment): PASS - tests/test_math_weapon_type.py live test green.
- F11 Build view outputs from the calc (skill split, flasks and charms, defence breakdown): PASS - tests/test_math_skill_split.py, tests/test_audit_pass7.py, tests/test_math_def_breakdown.py green.
- F12 Full stack calc-on leg (core, bridge, press, state): PASS - tests/test_fullstack.py test_fullstack_calc_on_leg green.
- F13 TC-DRIFT release check and trial (decision 0025): PASS - tests/test_tc_drift.py green.
- F14 Kindler build generator scored by PoB (decision 0081: reference build parity, byte-identical repeats, every early attack skill above zero, plan item focus by PoB weights): PASS - tests/test_kindler_live.py, tests/test_kindler_plan_live.py, tests/test_kindler_engine.py, tests/test_kindler_plan.py green.
- F15 Augment what-if stage within the press budget (decisions 0091, 0093): PASS - tests/test_tc_augment_whatif.py and tests/test_math_e2e_live.py test_augment_stage_within_press_budget green (13.87 s call time).
- F16 Skill rotation read (decision 0100: composed XML, rotation model, plug and Play region I): PASS - tests/test_tc_rotxml.py, tests/test_tc_rotread.py, tests/test_tc_rotation.py, tests/test_plug_rotation.py, tests/test_play_rotation.py green; the opt-in live read tests/test_tc_rotation_live.py (AL_ROT_LIVE=1) was not re-run in this lane (the lane's shell refuses an env prefix), its last live read is the merged TC-ROT-LIVE row.
- F17 Calc setup button and Checks calc row (decision 0041 amendment 2026-11-20; diag.check_calc): PASS - app/test/checks.test.js, app/test/client.test.js, app/test/client_controls.test.js 63 passed; tests/test_audit_exe_path.py, tests/test_al_env.py green.
- F18 Calc off on the demo instance (decision 0049 demo, decision 0024 stat weights when the calc is off): PASS - tests/test_fv_calc.py: the real demo core's Checks report names the calc component Off with its step, a pasted PoB code loads, an item press against it is scored with calc source "weights" and no calc wait, a press with no build still scores, the live token and config files keep their stat.

## Runs (all file-named, outside the suite gate)

- 13 bridge, delta and setup files: 392 passed, 1 deselected (timing), 13.0 s.
- 21 Kindler, e2e, rotation and upgrade files: 401 passed, 2 skipped (AL_ROT_LIVE opt-in), 5 deselected (timing), 61.4 s.
- Timed calc proofs (tests/test_math_e2e_live.py, tests/test_fullstack.py, tests/test_tc_press_staged.py, -m "timing or calc"): 9 passed, 87.2 s.
- tests/test_math_perf.py plus 10 tree, code, worn, gem and rotation files: 215 passed, 1 skipped, 10.6 s.
- Checks, Kindler data and trade stat files: 152 passed; setup script files: 47 passed.
- tests/test_fv_calc.py (demo probe): 6 passed.
