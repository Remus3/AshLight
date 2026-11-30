# FV-KINDLER - Kindler feature verify (2026-11-29)

Row FV-KINDLER (operator order 2026-11-29, decision 0102), brief
docs/plan/briefs/FV-KINDLER.md. Run by a build lane on HEAD 2628ea61 and
the demo instance (decision 0049), no operator act, nothing sent to the
game.

## How it was run

- Named area test files, file-named, `-m "not timing"`: test_kindler_data,
  test_kindler_templates, test_kindler_engine, test_kindler_store,
  test_kindler_plan, test_kindler_result_ui, test_kindler_tabs_ui,
  test_build_source: 246 passed, none skipped (the base_items and gem
  variant inputs were present).
- Demo-instance probe: tests/test_fv_kindler.py starts one real
  `python -m server.al --demo tests/fixtures/demo --port 0` core under a
  tmp sidecar, proves it with the hello handshake (decision 0054), then
  drives the tabs, POST /api/kindler-generate op generate / read / plan
  and POST /api/build-source. The demo has the calc off, so Generate
  answers one unscored template (decision 0081 point 5). Result: 7
  passed, 1 xfailed (the FAIL below).
- The live calc files test_kindler_live and test_kindler_plan_live
  (calc mark) were not run in the lane: the lane may not take the suite
  gate, and the task leaves gated files to the loop's own gates (decision
  0060). Lane ruling: the 12-candidate / 60 s and PoB-scored rows below
  rest on the engine's unit tests with a fake clock and calc, and the
  loop's gated suite runs the two live files on this tree. Alternatives:
  run them file-named outside the gate (refused: calc files go through
  the gate, CLAUDE.md Gates), or mark the rows FAIL (refused: nothing
  failed). Reverses if: either live file reds in the loop's gated run
  (then a FIX-FV-KINDLER row naming it).

## Features

Each line: feature, verdict, evidence.

- K1 archetype templates (4 authored, 7 stages G1_1 to maps, src and
  checked, point budget, released gems and bases): PASS
  (test_kindler_data.py, test_kindler_templates.py)
- K2 Generate, at most 12 candidates in 60 s, partial labelled and never
  cached, PoB blend rank with template / variant ties: PASS
  (test_kindler_engine.py test_candidates_give_one_variant_per_skill_and_stop_at_twelve,
  test_budget_cut_is_partial, test_engine_never_caches_a_partial,
  test_rank_by_blend_then_template_then_variant; live leg left to the
  loop gate, see above)
- K3 Generate with the calc off on the demo core: one unscored template,
  no DPS or EHP, the same answer twice: PASS
  (test_generate_calc_off_gives_one_unscored_template,
  test_kindler_engine.py test_calc_off_shows_one_unscored_template)
- K4 Generate route refuses an unknown tab, op or a missing token: PASS
  (test_generate_refuses_a_bad_request)
- K5 tabs: add, set toggles and follow, rename (cut at 32 characters),
  move, close, at most 6: PASS (test_tabs_add_set_rename_move_close,
  test_tabs_cap_at_six, test_kindler_store.py, test_kindler_tabs_ui.py)
- K6 plan card stages and pages (stages, Previous / Next stage, Skills and
  gems, Passives, Item focus pages, parts of at most 10 rows, follow
  stage): PASS (test_plan_after_generate_has_stages_and_pages on the demo
  core, test_kindler_plan.py, test_kindler_result_ui.py)
- K7 support fit: applies only from PoB's own answer, null with the calc
  off: PASS (test_kindler_plan.py
  test_support_applicability_comes_only_from_fit,
  test_route_planner_asks_pob_for_support_fit; demo plan links all null)
- K8 weapon base: one authored released base per attack template, checked
  against base_items, composed into Weapon 1, never guessed: PASS
  (test_kindler_data.py weapon tests, test_kindler_templates.py
  test_weapon_bases_are_released_bases_that_fit_in_base_items,
  test_kindler_engine.py compose_xml weapon tests)
- K9 gem variants from the pinned Gems.lua, one variant per weapon class,
  byte-identical without one: PASS (test_kindler_data.py
  test_skill_id_picks_the_one_variant_of_the_weapon_class,
  test_kindler_engine.py variant tests, test_kindler_templates.py
  test_every_attack_skill_gem_has_one_pob_variant_for_its_weapon)
- K10 Use Kindler plan for Play: the choice is refused before a result,
  kept in runtime build/source.json after one, undone by Use pasted build:
  PASS (test_use_kindler_plan_choice_is_kept_and_undone,
  test_build_source.py)
- K11 Use Kindler plan for Play takes effect, or says why it waits: FAIL
  with no cached passive tree export (web data off, the default) the
  choice is saved but Play keeps the pasted build and the page says
  nothing -> FIX-FV-KINDLER-1
  (test_use_kindler_plan_for_play_takes_effect_or_says_why, strict xfail)

## Fix rows filed

- FIX-FV-KINDLER-1: docs/roadmap/new/FIX-FV-KINDLER-1.md (K11).
