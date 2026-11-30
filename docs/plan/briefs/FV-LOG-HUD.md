# FV-LOG-HUD: verify log tailing, resume and the HUD end to end

Part of the FEATURE-VERIFY set (operator order 2026-11-29: "making sure that
all features are functioning properly"; decision 0102). Lane work, no
operator act, no game input, nothing sent to the game (CLAUDE.md floor).

Features: Client.txt tail and opt-in indicator, LIVE-RESUME, act splits and zone levels, multi-character keying, game_idle staleness, deaths and pace, run history.

Steps:
1. Run the files `python tools/test_select.py` would name for this area,
   file-named, outside the gate: test_tailer test_tail_heal test_parser test_resume test_hud_act test_hud_act_resume test_util_multichar test_live_exit test_e2e_replay test_util_pace test_util_run_history test_lang_guard (calc, live and timing files go
   through `fleet_suite_gate.py run`).
2. Start the isolated demo instance (decision 0049):
   `python -m server.al --demo tests/fixtures/demo`, prove the core with the
   hello handshake, then check: GET /api/health and the /events snapshot read back the fixture's character, level, act, zone and area level. Stop it.
3. Write docs/ops/feature-verify/FV-LOG-HUD.md: one line per feature,
   `- <feature>: PASS` or `- <feature>: FAIL <one-line cause> -> <fix row id>`,
   with the date and the HEAD commit.
4. For each FAIL file one fix row with `python tools/roadmap.py new`
   (id FIX-FV-LOG-HUD-<n>, lane build, its own ACCEPT naming the failing test or
   probe, ZERO-CLICK line) in the same commit. Never weaken a test or move
   a budget to make it pass.

Pass: every feature line reads PASS, or every FAIL names a filed fix row.
