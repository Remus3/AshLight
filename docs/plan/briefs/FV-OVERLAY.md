# FV-OVERLAY: verify the overlay and desktop client end to end

Part of the FEATURE-VERIFY set (operator order 2026-11-29: "making sure that
all features are functioning properly"; decision 0102). Lane work, no
operator act, no game input, nothing sent to the game (CLAUDE.md floor).

Features: overlay window (click-through, non-focusable, 2 HUD lines plus one card), card slot holders and card times, key hint, overlay toggle and restart, tray, companion window, hotkey registration and fallback, shell guards and egress lock.

Steps:
1. Run the files `python tools/test_select.py` would name for this area,
   file-named, outside the gate: test_overlay_view test_overlay_feed test_overlay_layout test_overlay_pixels test_moment_cards test_desktop_client test_hotkeys_live test_launcher_paths test_client_zoom; npm test --prefix app; the opt-in overlay smoke (AL_OVERLAY_SMOKE=1) only while game_idle is true (calc, live and timing files go
   through `fleet_suite_gate.py run`).
2. Start the isolated demo instance (decision 0049):
   `python -m server.al --demo tests/fixtures/demo`, prove the core with the
   hello handshake, then check: the overlay feed of the demo core publishes the HUD lines and one card after a demo item post. Stop it.
3. Write docs/ops/feature-verify/FV-OVERLAY.md: one line per feature,
   `- <feature>: PASS` or `- <feature>: FAIL <one-line cause> -> <fix row id>`,
   with the date and the HEAD commit.
4. For each FAIL file one fix row with `python tools/roadmap.py new`
   (id FIX-FV-OVERLAY-<n>, lane build, its own ACCEPT naming the failing test or
   probe, ZERO-CLICK line) in the same commit. Never weaken a test or move
   a budget to make it pass.

Pass: every feature line reads PASS, or every FAIL names a filed fix row.
