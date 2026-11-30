# FV-DOWNLOADS: verify filter and .build downloads end to end

Part of the FEATURE-VERIFY set (operator order 2026-11-29: "making sure that
all features are functioning properly"; decision 0102). Lane work, no
operator act, no game input, nothing sent to the game (CLAUDE.md floor).

Features: ashlight.filter snippet download, loot filter merge (byte-identical rest), value tiers, the game .build download, settings export / import, player notes.

Steps:
1. Run the files `python tools/test_select.py` would name for this area,
   file-named, outside the gate: test_lootfilter test_lootfilter_merge test_lootfilter_tiers test_tc_buildfile test_audit_buildfile test_download_place test_ux_settings_io test_settingsio test_player_notes (calc, live and timing files go
   through `fleet_suite_gate.py run`).
2. Start the isolated demo instance (decision 0049):
   `python -m server.al --demo tests/fixtures/demo`, prove the core with the
   hello handshake, then check: GET /api/filter and GET /api/buildfile on the demo core return files that parse with the tests' own readers. Stop it.
3. Write docs/ops/feature-verify/FV-DOWNLOADS.md: one line per feature,
   `- <feature>: PASS` or `- <feature>: FAIL <one-line cause> -> <fix row id>`,
   with the date and the HEAD commit.
4. For each FAIL file one fix row with `python tools/roadmap.py new`
   (id FIX-FV-DOWNLOADS-<n>, lane build, its own ACCEPT naming the failing test or
   probe, ZERO-CLICK line) in the same commit. Never weaken a test or move
   a budget to make it pass.

Pass: every feature line reads PASS, or every FAIL names a filed fix row.
