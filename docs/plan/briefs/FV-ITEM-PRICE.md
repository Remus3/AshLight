# FV-ITEM-PRICE: verify the item check and price card end to end

Part of the FEATURE-VERIFY set (operator order 2026-11-29: "making sure that
all features are functioning properly"; decision 0102). Lane work, no
operator act, no game input, nothing sent to the game (CLAUDE.md floor).

Features: item-check press (clipboard text through POST), unknown item text, stat-weight card, worn-gear compare, campaign keep / vendor, waystone risk and rewards, search strings, trade-search link, poe.ninja price card from the cached book, item info popover.

Steps:
1. Run the files `python tools/test_select.py` would name for this area,
   file-named, outside the gate: test_eval_text test_unknown_item_text test_tc_eval test_tc_eval_api test_tc_worn_gear test_tc_levelrules test_waystone test_waystone_reward test_searchstr test_trade_link test_price_check test_price_card_age test_price_book test_iteminfo test_iteminfo_ui (calc, live and timing files go
   through `fleet_suite_gate.py run`).
2. Start the isolated demo instance (decision 0049):
   `python -m server.al --demo tests/fixtures/demo`, prove the core with the
   hello handshake, then check: posting a fixture rare, a unique and a waystone to the demo core gives a card each with no error field. Stop it.
3. Write docs/ops/feature-verify/FV-ITEM-PRICE.md: one line per feature,
   `- <feature>: PASS` or `- <feature>: FAIL <one-line cause> -> <fix row id>`,
   with the date and the HEAD commit.
4. For each FAIL file one fix row with `python tools/roadmap.py new`
   (id FIX-FV-ITEM-PRICE-<n>, lane build, its own ACCEPT naming the failing test or
   probe, ZERO-CLICK line) in the same commit. Never weaken a test or move
   a budget to make it pass.

Pass: every feature line reads PASS, or every FAIL names a filed fix row.
