# FV-LOG-HUD - log tailing, resume and HUD feature verify (2026-11-29)

Row FV-LOG-HUD (operator order 2026-11-29, decision 0102), brief
docs/plan/briefs/FV-LOG-HUD.md. Run by a build lane on the demo instance
(decision 0049), no operator act, nothing sent to the game. HEAD at the
run: 2029a321.

## How it was run

- Named area test files, file-named, `-m "not timing"`: test_tailer,
  test_tail_heal, test_parser, test_resume, test_hud_act,
  test_hud_act_resume, test_util_multichar, test_live_exit,
  test_e2e_replay, test_util_pace, test_util_run_history, test_lang_guard:
  179 passed. Timing tests are left to the loop's gated suite (decision
  0060).
- Demo-instance probe: tests/test_fv_log_hud.py starts one real
  `python -m server.al --demo <tmp copy of tests/fixtures/demo> --port 0`
  core under a tmp sidecar, proves it with the hello handshake (decision
  0054, hello.verify) before the token is sent, then reads GET /api/health,
  the first /events snapshot frame and GET /api/state; the last test
  appends two live level-up lines to the tmp copy (the tracked fixture is
  never written). Result: 11 passed.

## Features

Each line: feature, verdict, evidence (test in tests/test_fv_log_hud.py
unless named).

- Client.txt tail and opt-in indicator: PASS (test_hello_handshake_and_health:
  /api/health tailing true on the proven port; test_tail_opt_in_indicator:
  snapshot tailer consented, reading, not unreadable; test_tailer.py,
  test_tail_heal.py)
- Live tail of appended lines: PASS (test_live_tail_pace_and_idle_wake,
  test_e2e_replay.py)
- /events snapshot reads back character, class, level, zone, area id, area
  level and act: PASS (test_sse_snapshot_reads_back_the_fixture: Demowisp,
  Sorceress, 6, Clearfell, G1_2, 2, G1)
- LIVE-RESUME: PASS (test_live_resume_rebuilds_the_run: level 6, 2 deaths,
  zone and area level from the existing log at core start; test_resume.py)
- Act splits and zone levels: PASS (test_act_splits_and_zone_level: act G1,
  split "Act 1", log area level 2; test_hud_act.py, test_hud_act_resume.py
  for the snapshot zone level table)
- Multi-character keying: PASS (test_multi_character_keying: one character
  Demowisp with its own deaths; test_util_multichar.py)
- game_idle staleness: PASS (test_game_idle_from_stale_log: idle on from the
  old fixture mtime; test_live_tail_pace_and_idle_wake: a fresh line wakes
  it; test_live_exit.py)
- Deaths: PASS (test_deaths: 2 deaths, Clearfell then The Grelwood)
- Pace: PASS (test_pace_empty_after_resume_only: no pace from resumed
  lines, by design; test_live_tail_pace_and_idle_wake: two live level-ups
  give a "Pace: " line; test_util_pace.py)
- Run history: PASS (test_run_history_current_run: on, deaths by zone from
  the current run; test_util_run_history.py)
- Non-English log guard: PASS (test_lang_guard.py)

## Fix rows filed

None: every feature reads PASS.

## Noted, not a fail

- Pace is empty on a resume-only demo: UTIL-PACE counts only level-ups seen
  live (server/al/state.py pace_started_at), so the probe proves it with two
  appended lines instead.
