# FV-CALC: verify the optional PoB calc end to end

Part of the FEATURE-VERIFY set (operator order 2026-11-29: "making sure that
all features are functioning properly"; decision 0102). Lane work, no
operator act, no game input, nothing sent to the game (CLAUDE.md floor).

Features: pinned PoB-PoE2 and LuaJIT bridge (pins, Low integrity, job object, Lua lockdown), staged DPS / EHP deltas and per-mod weights, augment what-if, skill rotation reads, idle stop.

Steps:
1. Run the files `python tools/test_select.py` would name for this area,
   file-named, outside the gate: test_tc_pin test_tc_bridge test_tc_wire test_tc_delta test_tc_press_staged test_tc_press_build test_tc_augment_whatif test_tc_rotation test_tc_rotation_live test_math_e2e_live test_tc_pob_drift_guard (calc and timing files through the suite gate) (calc, live and timing files go
   through `fleet_suite_gate.py run`).
2. Start the isolated demo instance (decision 0049):
   `python -m server.al --demo tests/fixtures/demo`, prove the core with the
   hello handshake, then check: tools/tc_pin.py status reads the pins as verified and a live calc of the reference build answers DPS and EHP. Stop it.
3. Write docs/ops/feature-verify/FV-CALC.md: one line per feature,
   `- <feature>: PASS` or `- <feature>: FAIL <one-line cause> -> <fix row id>`,
   with the date and the HEAD commit.
4. For each FAIL file one fix row with `python tools/roadmap.py new`
   (id FIX-FV-CALC-<n>, lane build, its own ACCEPT naming the failing test or
   probe, ZERO-CLICK line) in the same commit. Never weaken a test or move
   a budget to make it pass.

Pass: every feature line reads PASS, or every FAIL names a filed fix row.
