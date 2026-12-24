# FV-OVERLAY - overlay and desktop client feature verify (2026-11-29)

Row FV-OVERLAY (operator order 2026-11-29, decision 0102), brief
docs/plan/briefs/FV-OVERLAY.md. Run by a build lane on the demo instance
(decision 0049), no operator act, no game input, nothing sent to the game.
HEAD at the run: 2029a321.

## How it was run

- Named area test files, file-named, `-m "not timing"` (none of them holds
  a timing test): test_overlay_view, test_overlay_feed, test_overlay_layout,
  test_overlay_pixels, test_moment_cards, test_desktop_client,
  test_hotkeys_live, test_launcher_paths, test_client_zoom: 228 passed,
  1 skipped (test_client_zoom live zoom probe, opt-in AL_ZOOM_PROBE=1).
- `npm test --prefix app`: 935 passed, 0 failed.
- tests/test_overlay_smoke.py static part (window flags, render only on
  change, no input and no clipboard read of its own, budget log limits):
  5 passed; the 2 live shapes skipped (see the deviation below).
- Demo-instance probe: tests/test_fv_overlay.py starts one real
  `python -m server.al --demo tests/fixtures/demo --port 0` core under a
  tmp sidecar, proves it with the hello handshake (decision 0054), reads
  the overlay's own feed (/events?view=overlay), posts a demo item and
  stops the core through stop.request: 12 passed.

## Deviation (adjudicated in the lane)

The live overlay smoke (AL_OVERLAY_SMOKE=1) was not run. The brief allows
it only while the dev host's own core reports game_idle true; the lane
could not read that core (its token lives in the main checkout's runtime
dir, outside the lane worktree), and an unread game_idle is "unknown",
which runs nothing (the same rule as tools/loop_steps/overlay_smoke.py,
OVL-SMOKE-DAILY). Alternatives: run it blind (refused: it puts windows on
the operator's screen and may cut play), or mark O1 FAIL (refused: no test
failed). Why: the daily loop step runs the live smoke on an idle day and
files its own checklist row on red; the static part and the named files
cover the window flags. Reverses if: the daily overlay-smoke row shows red
(then a FIX-FV-OVERLAY row naming it).

## Features

Each line: id, feature, verdict, evidence (test in tests/test_fv_overlay.py
unless named).

- O1 overlay window (click-through, non-focusable, always on top, 2 HUD
  lines plus one card): PASS (test_overlay_smoke.py static part,
  test_overlay_layout.py, test_overlay_pixels.py, app/test/overlayparts,
  overlay_parts, hudline2; demo feed: test_overlay_feed_hud_lines,
  test_overlay_feed_holds_only_hud_fields)
- O2 overlay feed of the demo core: the HUD lines' fields (Clearfell,
  level 6, 2 deaths, tailer, guide block) and only OVERLAY_FIELDS: PASS
  (test_overlay_feed_hud_lines, test_overlay_feed_holds_only_hud_fields,
  test_overlay_feed.py)
- O3 overlay hides while the game is idle (decision 0029): PASS
  (test_overlay_feed_game_idle_hides, app/test/overlay_gate)
- O4 card slot holders in order (press, sample, moment, gem, hint): PASS
  (test_overlay_view.py, test_moment_cards.py; demo: hint -> sample ->
  hint -> press card in test_key_hint_in_empty_slot,
  test_sample_card_holds_the_slot_for_its_time,
  test_sample_card_leaves_by_itself, test_press_card_after_demo_item_post)
- O5 one card after a demo item post: PASS
  (test_press_card_after_demo_item_post: one merged weights + price card)
- O6 card times 20 / 60 / 200 s from the layout (decision 0014): PASS
  (test_overlay_layout_in_frame, test_press_card_after_demo_item_post at
  60 s, test_sample_card_leaves_by_itself at 10 s, test_overlay_view.py)
- O7 key hint (OVL-KEY-HINT): shows with a known key, no expiry, until a
  press holds an item or a build, or 3 key-known sessions; an empty
  clipboard or non-item press keeps it (decision 0014 amendments 2026-12-04
  and 2026-12-23): PASS
  (test_key_hint_in_empty_slot, test_key_hint_retired_after_press,
  app/test/keyhint, test_overlay_view.py)
- O8 overlay toggle and restart (tray, hotkey; restart at most once per
  2 s): PASS (test_desktop_client.py, app/test/client_controls,
  app/test/guards, app/test/tray_mode)
- O9 tray (Minimize-Restore, overlay toggle, Restart overlay, Quit,
  tray-only start): PASS (test_desktop_client.py, app/test/tray_mode,
  app/test/client)
- O10 companion window (own session, X to tray, opens on the non-overlay
  display, returns without focus on wake, zoom): PASS
  (test_desktop_client.py, test_client_zoom.py, app/test/client,
  app/test/zoom)
- O11 hotkey registration and fallback (HOTKEYS-LIVE, OVL-KEYS-CORE): the
  client's runtime file reaches the snapshot, a taken key's fallback is
  published, a game key or the other chord's key is refused: PASS
  (test_hotkey_registration_and_fallback_published,
  test_hotkey_rebind_refuses_game_key, test_hotkeys_live.py,
  app/test/hotkey, hotkeys_live, hotkeys_view)
- O12 shell guards (sandbox, no navigation or popups, inspect switches
  refused, exact IPC sender): PASS (app/test/guards,
  app/test/audit_electron, test_desktop_client.py)
- O13 egress lock (app scheme, loopback core, refused origins logged):
  PASS (app/test/egress, app/test/pages, app/test/link_hosts)
- O14 client proves the core before sending the token (hello): PASS
  (test_core_proven_by_hello, app/test/hello)
- O15 launcher and runtime paths (run.ps1 start, private runtime ACL):
  PASS (test_launcher_paths.py, app/test/launcher, home, home_runtime)

## Fix rows filed

None: every feature line reads PASS.
