# FV-PROGRESSION - Progression and build view feature verify (2026-11-29)

Row FV-PROGRESSION (operator order 2026-11-29, decision 0102), brief
docs/plan/briefs/FV-PROGRESSION.md. Run by a build lane on the demo
instance (decision 0049), no operator act. HEAD at the run: 2029a321.

## How it was run

- Named area test files, file-named, outside the gate (brief step 1):
  test_tc_code, test_tc_code_real, test_tc_spec_follow, test_progression,
  test_progression_ui, test_progress_fit, test_tc_gem_unlock,
  test_tc_uncut_gem, test_build_source, test_build_live,
  test_play_rotation, test_tc_tree: 264 passed, 1 skipped
  (test_tc_code_real: no real PoB2 export present, decision 0021). Calc,
  live and timing files are left to the loop's gated suite (decision 0060).
- Demo-instance probe (brief step 2): tests/test_fv_progression.py starts
  one real `python -m server.al --demo <copy of tests/fixtures/demo>
  --port 0` core under a tmp sidecar, proves it with the hello handshake
  (hello.verify, decision 0054; a wrong token fails), and checks each
  feature over HTTP. The fixture folder is copied so a level-up line can
  be appended without touching the tracked fixture. Web data is off in the
  demo, so the synthetic tree export (tests/progression_fixtures.py) and a
  synthetic repoe-fork shaped gems snapshot (invented names) are written
  into the demo's own scratch runtime cache, where a real snapshot run puts
  them. Result: 11 passed (one is the fix-row lint check).

## Features

Each line: feature, verdict, evidence (test in tests/test_fv_progression.py
unless named).

- PoB share code paste and decode: PASS (test_f1_pob_code_paste_and_decode:
  the code round-trips, POST /api/build-code loads it, GET /api/build names
  its gems; test_tc_code.py)
- Tree spec follow: PASS (test_f3_tree_spec_follows_the_level_up: a
  level-up 6 -> 7 in the log moves the shown spec from "Level 1-6" to
  "Level 7-20", 5 -> 15 passives, with no click; test_tc_spec_follow.py)
- Progression trees and Next up: PASS (test_f2_progression_tree_and_next_up:
  after the paste GET /api/progression carries a tree with nodes and links,
  5 allocated, and the Next up strip "Next tree: 10 more passives";
  test_progression.py, test_progression_ui.py, test_progress_fit.py,
  test_tc_tree.py)
- Gem unlock cards: PASS (test_f4_gem_unlock_card_row_and_step: the level-up
  to 7 puts a card naming Frost Lance in the card slot, its Recent twin row
  and a gem-unlock Next up step; test_tc_gem_unlock.py)
- Uncut gem advice: PASS (test_f5_uncut_gem_advice: an Uncut Skill Gem
  (Level 10) press names Ember Bolt in the item check; test_tc_uncut_gem.py)
- Active build pick: PASS (test_f6_active_build_pick_pasted: the pasted build
  is the default, a bad Kindler id is refused and the pasted build stays;
  test_f6_kindler_choice_without_tree_ids_keeps_the_pasted_build; the
  composed Kindler override is test_build_source.py, which needs the
  template's tree node ids the demo cannot have). Noted gap filed as
  FIX-FV-PROGRESSION-1, see below.
- Rotation holder in region I: PASS (test_f7_rotation_holder_in_region_i:
  calc off in the demo, the Rotation holder publishes show true with its one
  calc-off sentence; the region I swap is test_play_rotation.py)

## Fix rows filed

- FIX-FV-PROGRESSION-1: docs/roadmap/new/FIX-FV-PROGRESSION-1.md. With no
  cached tree export holding the template's node ids, "Use this plan for
  Play" answers saved true but the pasted build stays in use and the chips
  show no word (plug/buildsource.py _compose returns None while the offer
  is still shown). Not a FAIL of the feature as designed (decision 0096
  composes only from the cached export); filed so the click says why.

## Noted, not a fail

- The demo cannot compose a Kindler stage or run the calc (web data and the
  calc component are off by design, decisions 0009, 0013, 0049), so the
  composed-plan and PoB-scored paths stay with their unit tests above.
