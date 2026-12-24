# Copy sheet: gemunlock

Templates for the gem unlock card, its event row and its next-up steps:
`server/al/text/gemunlock.py` (`card_lines`, `row_text`, `step_lines`
and the constants beside them), used by server/al/overlayview.py (the
card holder "gem"), server/al/state.py (the recent events row, type
`gem_unlock`) and server/al/gemunlock.py `next_steps` (the Progression
next-up source, decision 0092 hook). TC-GEM-UNLOCK, research 0064 G3,
decision 0095; words of GEM-LEVEL-POB (its amendment 2026-12-23). The rules that bind every template stay in design 0001
section 9 ([0001-design-system.md](../0001-design-system.md)). This sheet
holds the templates only; a new or changed template is edited here and in
the module together, in one change. The exact-output tests
`test_card_and_row_words_fit_and_name_every_gem`,
`test_step_words_are_pinned_and_fit_52` and
`test_the_copy_sheet_lists_every_template` in tests/test_tc_gem_unlock.py
pin every template below.

No line says the player owns or socketed a gem, can use it, or meets its
attributes: the names are the plan's (the pasted build's, or the current
stage of the Kindler plan in use), the level Path of Building's.

## Templates

- Card line 1 (the answer first, at most 26 characters):
  `Plan gem at level {level}` (HEAD_ONE, one gem) or
  `{n} plan gems at level {level}` (HEAD_MANY, two or more).
- Card lines 2 and 3: the first gem's name, then the second gem's name
  for two gems, or `and {n} more` (MORE_LINE, n = the other gems) for
  three or more; one gem leaves line 3 empty. A gem whose cut AshLight
  only infers (decision 0094) reads `Check: {name}` (CHECK_LINE). Names
  are the plan's own, non-ASCII characters dropped; a line is clipped with
  "..." at 26 characters.
- A Kindler stage that brings gems whose level has already passed: card
  line 1 `New plan stage: 1 gem` (HEAD_STAGE_ONE) or
  `New plan stage: {n} gems` (HEAD_STAGE_MANY), lines 2 and 3 as above, and
  the row
  `Your plan's new stage adds {names}, already open at level {level}; attributes are not checked.`
  (ROW_STAGE).
- Recent events row, the card's dashboard twin:
  `Level {level} opens your plan's {names}; attributes are not checked.`
  (ROW_TEXT). An inferred gem reads `{name} (check in game)` (ROW_CHECK).
  Names (each clipped at 26 characters) join with " and "; past ROW_NAMES
  (2) names the row names two and ends `and <n> more`, or
  `and {n} more (check in game)` (MORE_CHECK) with an inferred gem among them.
- Progression next-up steps (at most STEPS_MAX, 2, each at most 52
  characters, the name clipped with "..."):
  `Level {level} opens {name}, if attributes allow` (STEP_ONE) and, on the
  last step when gems are left out,
  `Level {level} opens {name} (+{n}), if attributes allow` (STEP_MORE). An
  inferred gem: `Level {level} may open {name}: check in game` (STEP_CHECK)
  and `Level {level} may open {name} (+{n}): check in game`
  (STEP_CHECK_MORE, also when a counted gem is inferred).
- The Progression view's note, after any other note: without the
  calc component `Gem levels need the calc.` (NEED_CALC); with it,
  `Gem levels: Path of Building. Attributes are not checked.` (LEVELS_FROM).
  A pasted build's gem rows then read "needs level 14", never "ready"; an
  inferred gem stays "unchecked".
