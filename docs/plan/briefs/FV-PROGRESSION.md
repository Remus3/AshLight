# FV-PROGRESSION: verify Progression and the build view end to end

Part of the FEATURE-VERIFY set (operator order 2026-11-29: "making sure that
all features are functioning properly"; decision 0102). Lane work, no
operator act, no game input, nothing sent to the game (CLAUDE.md floor).

Features: PoB share code paste and decode, tree spec follow, Progression trees and Next up, gem unlock cards, uncut gem advice, active build pick, rotation holder in region I.

Steps:
1. Run the files `python tools/test_select.py` would name for this area,
   file-named, outside the gate: test_tc_code test_tc_code_real test_tc_spec_follow test_progression test_progression_ui test_progress_fit test_tc_gem_unlock test_tc_uncut_gem test_build_source test_build_live test_play_rotation test_tc_tree (calc, live and timing files go
   through `fleet_suite_gate.py run`).
2. Start the isolated demo instance (decision 0049):
   `python -m server.al --demo tests/fixtures/demo`, prove the core with the
   hello handshake, then check: pasting the reference build code into the demo core gives GET /api/progression a tree with nodes and a Next up strip. Stop it.
3. Write docs/ops/feature-verify/FV-PROGRESSION.md: one line per feature,
   `- <feature>: PASS` or `- <feature>: FAIL <one-line cause> -> <fix row id>`,
   with the date and the HEAD commit.
4. For each FAIL file one fix row with `python tools/roadmap.py new`
   (id FIX-FV-PROGRESSION-<n>, lane build, its own ACCEPT naming the failing test or
   probe, ZERO-CLICK line) in the same commit. Never weaken a test or move
   a budget to make it pass.

Pass: every feature line reads PASS, or every FAIL names a filed fix row.
