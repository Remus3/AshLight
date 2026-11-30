# FV-DASHBOARD: verify the dashboard tabs end to end

Part of the FEATURE-VERIFY set (operator order 2026-11-29: "making sure that
all features are functioning properly"; decision 0102). Lane work, no
operator act, no game input, nothing sent to the game (CLAUDE.md floor).

Features: Play cockpit (7 regions, all size classes), Build and items, Run, Settings (theme, web data, hotkeys, autostart, About and data), card collapse, feed truth, footer disclaimer and build stamp.

Steps:
1. Run the files `python tools/test_select.py` would name for this area,
   file-named, outside the gate: test_webpage test_play_states test_play_fit test_play_view test_playcards test_card_collapse test_theme_setting test_quiet_feed test_a11y test_a11y_render test_shots (tools/shots.py check) test_readme (calc, live and timing files go
   through `fleet_suite_gate.py run`).
2. Start the isolated demo instance (decision 0049):
   `python -m server.al --demo tests/fixtures/demo`, prove the core with the
   hello handshake, then check: the demo dashboard loads with the token, every tab paints with no console error, and the footer carries the disclaimer word for word. Stop it.
3. Write docs/ops/feature-verify/FV-DASHBOARD.md: one line per feature,
   `- <feature>: PASS` or `- <feature>: FAIL <one-line cause> -> <fix row id>`,
   with the date and the HEAD commit.
4. For each FAIL file one fix row with `python tools/roadmap.py new`
   (id FIX-FV-DASHBOARD-<n>, lane build, its own ACCEPT naming the failing test or
   probe, ZERO-CLICK line) in the same commit. Never weaken a test or move
   a budget to make it pass.

Pass: every feature line reads PASS, or every FAIL names a filed fix row.
