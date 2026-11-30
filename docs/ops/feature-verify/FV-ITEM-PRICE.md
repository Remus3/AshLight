# FV-ITEM-PRICE - item check and price card feature verify (2026-11-29)

Row FV-ITEM-PRICE (operator order 2026-11-29, decision 0102), brief
docs/plan/briefs/FV-ITEM-PRICE.md. Run by a build lane on the demo instance
(decision 0049) at HEAD 2628ea61, no operator act, nothing sent to the game.

## How it was run

- Step 1, named area test files, file-named, outside the gate:
  test_eval_text, test_unknown_item_text, test_tc_eval, test_tc_eval_api,
  test_tc_worn_gear, test_tc_levelrules, test_waystone,
  test_waystone_reward, test_searchstr, test_trade_link, test_price_check,
  test_price_card_age, test_price_book, test_iteminfo, test_iteminfo_ui:
  260 passed, 0 failed. None of the 15 holds a calc, live or timing test
  (`-m "not timing"` deselected nothing), so nothing was left for the gate.
- Step 2, demo-instance probe: tests/test_fv_item_price.py starts one real
  `python -m server.al --demo tests/fixtures/demo --port 0` core under a tmp
  sidecar, proves it with the hello handshake (decision 0054) before the
  token is sent, presses a fixture rare (RARE_GLOVES), a unique
  (UNIQUE_STAFF) and a waystone (RICH) through POST /api/eval, checks each
  feature below, and stops the core through stop.request. Result: 13
  passed (serial, and under `-n 2 --dist loadgroup`).

## Features

Each line: feature, verdict, evidence (test in tests/test_fv_item_price.py
unless named).

- item-check press (item text through POST /api/eval): PASS
  (test_item_check_press_rare, test_item_check_press_unique; the rare, the
  unique and the waystone each publish a card with no error field and a
  price check with error null)
- unknown item text: PASS (test_unknown_item_text: a 'Not an item' card
  asking for a copy, no price link; test_unknown_item_text.py)
- stat-weight card: PASS (test_stat_weight_card: calc off, scored by the
  weights against the build's Old Grip, +21 from per-stat deltas;
  test_tc_eval.py, test_eval_text.py)
- worn-gear compare: PASS (test_worn_gear_compare: POST /api/wear files the
  gloves, the next check compares against the worn item first and keeps the
  plan line; test_tc_worn_gear.py)
- campaign keep / vendor: PASS (test_campaign_keep_with_no_build: no build,
  'Keep - 3 of 5 met, Lv 6' from the level-band table at the log's level 6;
  test_tc_levelrules.py)
- waystone risk and rewards: PASS (test_waystone_risk_and_rewards: 'Risky
  waystone', extra cold, reward totals line; test_waystone.py,
  test_waystone_reward.py)
- search strings: PASS (test_search_strings: five build strings, each at
  most 250 characters; test_searchstr.py)
- trade-search link: PASS (test_trade_search_link: price check and upgrade
  search are trade2 ?q= URLs naming the base, 'Trade link ready'; no trade
  call; test_trade_link.py)
- poe.ninja price card from the cached book: PASS (demo: web data is off
  in a demo core, the card carries no poe.ninja value or link and falls
  back to the trade link with the item name on line 2,
  test_poe_ninja_price_card_off_in_demo; the cached-book price, its age and
  the book refresh: test_price_check.py, test_price_card_age.py,
  test_price_book.py)
- item info popover: PASS (test_item_info_popover: GET /api/iteminfo
  answers an exact name, 200 with empty fields from the demo's empty
  caches, 401 without the token; test_iteminfo.py, test_iteminfo_ui.py)

## Fix rows filed

None: every feature reads PASS.

## Scope notes (adjudicated in the lane)

- "a card each with no error field": read as the published card (snapshot
  `card`, the eval card text and the price check). The item-check result
  of a waystone keeps its routing word `error: "no gear slot for this item
  class"` beside its `waystone` block, and a rare pressed with no build
  keeps `error: "no build loaded"` beside its keep / vendor answer; both
  are the designed shapes (test_waystone_reward.py, decision 0057) and the
  overlay card has no error field. Alternatives: count them as FAILs
  (refused: it would file fixes against the design) or change the shapes
  (out of scope for a verify row). Reverses if: a later ruling says the
  result's error word must be empty whenever a card answers.
- The poe.ninja row cannot show a cached price on the demo instance, since
  decision 0049 keeps web data off there; its cached-book path is covered by
  the named unit files. Reverses if: the demo gains a seeded, web-data-on
  price fixture (then add a demo press that shows the cached value).
