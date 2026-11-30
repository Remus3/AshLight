# FV-DOWNLOADS - filter and .build downloads feature verify (2026-11-29)

Row FV-DOWNLOADS (operator order 2026-11-29, decision 0102), brief
docs/plan/briefs/FV-DOWNLOADS.md. Run by a build lane on the demo instance
(decision 0049) at HEAD 3db54975, no operator act, nothing sent to the game.

## How it was run

- Named area test files, file-named, `-m "not timing"`: test_lootfilter,
  test_lootfilter_merge, test_lootfilter_tiers, test_tc_buildfile,
  test_audit_buildfile, test_download_place, test_ux_settings_io,
  test_settingsio, test_player_notes: 139 passed. None of them is a calc,
  live or timing file, so nothing went through the suite gate.
- Demo-instance probe: tests/test_fv_downloads.py starts one real
  `python -m server.al --demo tests/fixtures/demo --port 0` core under a
  tmp sidecar, proves it with the hello handshake (decision 0054), loads a
  pasted PoB code, and reads every download back with the area tests' own
  readers (test_lootfilter.check_grammar, buildfile.validate,
  settingsio.notes_of): 7 passed. The core is stopped through its
  stop.request.

## Features

- ashlight.filter snippet download: PASS (GET /api/filter is a token-gated
  attachment named ashlight.filter that passes check_grammar, with and
  without a build; test_filter_snippet_download_parses,
  test_filter_with_build_names_its_bases_and_parses, test_lootfilter.py)
- loot filter merge (byte-identical rest): PASS (POST /api/filter-merge
  returns the marked AshLight section then the player's CRLF bytes
  unchanged; a re-merge keeps one section; a non-octet-stream body is 415;
  test_filter_merge_keeps_player_bytes, test_lootfilter_merge.py)
- value tiers: PASS (tiers from cached poe.ninja prices, Show only, never
  Hide, in test_lootfilter_tiers.py; on the demo, web data off, the snippet
  carries no tier and no Hide: test_filter_without_web_data_has_no_value_tiers)
- the game .build download: PASS (GET /api/buildfile is a token-gated
  attachment ashlight-<name>.build that buildfile.validate accepts;
  test_buildfile_download_validates, test_tc_buildfile.py,
  test_audit_buildfile.py, test_download_place.py)
- settings export / import: PASS (GET /api/settings-export is an
  attachment with no notes block unless ?notes=1; both forms import back
  with 200; test_player_note_save_and_export_import, test_ux_settings_io.py,
  test_settingsio.py)
- player notes: PASS (POST /api/player-note saves the note, the snapshot's
  player_note shows it, an import keeps the local note and an empty Save
  removes it; test_player_note_save_and_export_import, test_player_notes.py)

## Fix rows filed

None: every feature reads PASS.
