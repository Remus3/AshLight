# FV-DASHBOARD - dashboard tabs feature verify (2026-11-29)

Row FV-DASHBOARD (operator order 2026-11-29, decision 0102). Run by a
build lane on the demo instance (decision 0049), no operator act.

## Scope note (deviation, adjudicated in the lane)

The brief docs/plan/briefs/FV-DASHBOARD.md and decision 0102 were not in
the lane's tree (main at 09a3e383). Decision: the feature list was taken
from the shipped dashboard itself: the four tabs of decision 0075 and the
cards and regions in web/index.html, plus the routes the web/ modules call.
Alternatives: wait for the brief (refused: lanes never wait), or verify
only the page load (too thin for "end to end"). Why: the tab and card
list is the dashboard's own contract and is what a brief would list.
Reverses if: the brief lands with a feature this list lacks (then add a
row and its test to tests/test_fv_dashboard.py).

## How it was run

- Demo-instance probe: tests/test_fv_dashboard.py starts one real
  `python -m server.al --demo tests/fixtures/demo --port 0` core under a
  tmp sidecar and checks every feature below over HTTP (page, assets,
  every dashboard GET route, the writes each tab makes inside the demo
  scratch, the item-check press, the SSE feed and the token gate).
  Result: 39 passed, 1 xfailed (the FAIL below).
- Named area test files, file-named, `-m "not timing"`: test_webpage,
  test_play_view, test_play_states, test_play_cards, test_playcards,
  test_dash_console, test_card_collapse, test_ui_layout,
  test_kindler_tabs_ui, test_kindler_result_ui, test_iteminfo_ui,
  test_iteminfo_gem_ui, test_progression_ui, test_tc_snap_ui,
  test_ux_settings_io, test_live_verdicts, test_autostart, test_demo_entry,
  test_demo_mode, test_e2e_replay, test_theme_setting, test_play_rotation,
  test_quiet_feed, test_webdata_sentence: 372 passed, 1 xfailed.
  test_play_fit, test_shots (real render from a real demo core),
  test_progress_fit: 53 passed, 1 skipped.
  Timing tests (test_dash_perf and the budget files) are left to the
  loop's gated suite (decision 0060).

## Features

Each line: id, feature, verdict, evidence (test in tests/test_fv_dashboard.py
unless named).

### Whole page

- D1 page served on loopback with the CSP header (default-src,
  frame-ancestors 'none'): PASS (test_page_served_with_csp)
- D2 every script, style and icon the page names loads (200): PASS
  (test_page_assets_all_load)
- D3 four tabs Play, Build and items, Run, Settings with their panels:
  PASS (test_four_tabs_and_panels)
- D4 every card or region of each tab present: PASS
  (test_tab_cards_present, 4 tabs)
- D5 GGG disclaimer in the footer, word for word: PASS
  (test_disclaimer_in_footer)
- D6 token gate: no token and a foreign Origin refused: PASS
  (test_token_gate)
- D7 live feed: /events answers text/event-stream with a first frame:
  PASS (test_sse_feed_first_frame)
- D8 no console error or CSP violation in the real page: PASS
  (test_dash_console.py)

### Play

- P1 strip from the log: character, level 6, 2 deaths, zone, class: PASS
  (test_play_strip_from_log)
- P2 zone guide and Right now context: PASS (test_play_zone_guide)
- P3 Trades and events feed: last death and zone rows: PASS
  (test_play_feed_events)
- P4 Your build region (no build state, paste offer) and Notices: PASS
  (test_play_notices_and_build_region)
- P5 item check press reaches the snapshot and Play region I: PASS
  (test_play_item_check_press)
- P6 game idle from a stale log (decision 0029): PASS
  (test_play_game_idle_from_stale_log)
- P7 zone clock stops while idle (decision 0029): PASS
  (test_play_zone_clock_frozen_after_idle)
- P8 cockpit fit at all sizes, no clipping: PASS (test_play_fit.py,
  test_progress_fit.py)

### Build and items

- B1 Build card: paste a PoB code, build loads, GET /api/build: PASS
  (test_build_card_paste_code)
- B2 Build file for the game download answers: PASS
  (test_build_file_download)
- B3 Search strings and loot filter add-on download: PASS
  (test_search_and_filter_download)
- B4 Prices and web data: web data off in the demo, rates read: PASS
  (test_prices_and_web_data_off_in_demo)
- B5 Item scoring weights read: PASS (test_item_scoring_weights)
- B6 item info popover route: PASS (test_item_info_popover,
  test_iteminfo_ui.py)
- B7 Kindler: add a tab and read it: PASS (test_kindler_tab_add_and_read,
  test_kindler_tabs_ui.py, test_kindler_result_ui.py)
- B8 Progression, Rotation and build source routes: PASS
  (test_progression_rotation_build_source, test_progression_ui.py,
  test_play_rotation.py)
- B9 card collapse saved through PUT /api/ui/layout: PASS
  (test_settings_ui_layout, test_card_collapse.py)

### Run

- R1 Acts card: Act 1 split from the log: PASS (test_run_acts)
- R2 act clock stops while idle (decision 0029): FAIL - filed
  FIX-FV-DASHBOARD-1. The web Acts card itself stops (web/status.js
  clockUntil), but the snapshot's acts.splits[].time_s and cumulative_s
  run on to now (state.py passes now, not _zone_until(now), to
  acts.view). (test_run_act_clock_frozen_after_idle, strict xfail)
- R3 Maps card empty text: PASS (test_run_maps_empty_text)
- R4 Deaths card: both deaths with zone, newest first: PASS
  (test_run_deaths)
- R5 Run history keep switch: PASS (test_run_history_switch)
- R6 Characters card and the pin / unpin toggle: PASS
  (test_run_characters_pin)

### Settings

- S1 Checks: report built on the click: PASS (test_settings_checks_report)
- S2 Tried in game verdicts: list and record one: PASS
  (test_settings_verdicts, test_live_verdicts.py)
- S3 Overlay layout saved and read back: PASS
  (test_settings_overlay_layout_roundtrip)
- S4 hotkey rebind: PASS (test_settings_hotkey_rebind)
- S5 Theme Dark / Light saved: PASS (test_settings_theme,
  test_theme_setting.py)
- S6 settings export and import round trip: PASS
  (test_settings_export_import, test_ux_settings_io.py)
- S7 About: version and graphics advisor routes: PASS
  (test_settings_about_version)
- S8 Start with Windows row: PASS (test_autostart.py)

## Fix rows filed

- FIX-FV-DASHBOARD-1: docs/roadmap/new/FIX-FV-DASHBOARD-1.md (R2).

## Noted, not a fail

- The demo's frozen zone clock reads about 73 h because the core seeds the
  last-line time from the fixture file's mtime (checkout time), not from
  the last line's own stamp; in play the two match (decision 0029).
