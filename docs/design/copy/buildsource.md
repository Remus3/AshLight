# Copy sheet: buildsource

Templates for the build choice: `server/al/text/buildsource.py`, used by
server/al/plug/buildsource.py (the refusals of POST /api/build-source)
and server/al/playview.py `build_view` (the Play build line, region B).
ACTIVE-BUILD-PICK, decision 0096. The rules that bind every template stay
in design 0001 section 9 ([0001-design-system.md](../0001-design-system.md)).
This sheet holds the templates only; a new or changed template is edited
here and in the module together, in one change. The exact-output test
`test_the_play_build_line_names_the_source_and_one_switch` in
tests/test_build_source.py pins the Play words.

The page's own words (web/kindler.js USE_WORDS, web/buildline.js
SWITCH_FAILED, web/panels/build.js SOURCE_WORDS "kindler") are listed
here too, so one sheet holds the whole choice.

## Templates

- The name of a Kindler plan in use: `Kindler: {tab label}, level {n}`
  (KINDLER_NAME, then the tab's label). A tab's usual name already starts
  with Kindler, so it stands alone: `Kindler 1, level 24`. An empty label
  reads `Kindler plan (generated)` (SRC_KINDLER).
- Where the name goes: in region B row 1, as today, while there is no
  button beside it. While the switch shows, row 1 holds the state word and
  the button only, and row 2 holds the whole name: the Kindler name above,
  or `Pasted build: {class}, level {n}` (SRC_PASTED). A name is data: the
  ellipsis, never a cut.
- Region B row 2 (at most 36 characters) otherwise:
  `Or paste a code in Build and items.` (PASTE_TOO) while no build is loaded and
  the switch takes the paste button's place; for a Kindler plan with no
  switch, how it was scored (NOTE_ROW):
  `In use, scored by Path of Building.`, `Scored by PoB, but time ran out.`,
  `No score. Generate: Build and items.` (an imported score, or an older AshLight's),
  `Kindler plan, not scored: calc off.`,
  `Not scored: calc is not installed.`,
  `Not scored: PoB could not score it.`, `Kindler plan, not scored.`
  (after a restart, when the reason is not known any more).
- A Kindler plan that does not fit has its own remedy, never the paste
  line: `Pick a plan for your class.` (KINDLER_WRONG) and
  `You are past this plan's level.` (KINDLER_OLD).
- A plan more than 5 levels above the character: the state words are
  `[-] Plan is ahead` (wave 83 ruling 2), and a pasted build with no
  switch says `Its gear is not compared yet.` (playview BUILD_AHEAD).
- Starter plan (STARTER-PLAN), only with no build loaded and nothing to
  switch to. The button: `Use a {cls} starter plan` (STARTER_USE; the
  class from the log). The Kindler tab it makes: `{cls} starter`
  (STARTER_LABEL). Row 2:
  `Or paste a code in Build and items.` before the click;
  `Making your plan: {s} s of {budget} s.` while Path of Building
  works, in steps of 5 s, then `Still making it, over a minute now.`;
  `Making your starter plan.` for the moment it takes with the calc off;
  `The plan wasn't made. Try again.` when it ended with nothing (the
  button stays).
- Starter plan, something missing, no starter button (the paste button
  stays): `Turn on web data for a starter plan.` (web data off),
  `Starter plan waits for tree data.` (web data on, the tree is not
  cached yet), `Close a Kindler tab for a new plan.` (all 6 tabs in use).
  A class with no template says nothing new.
- Waiting (FIX-FV-KINDLER-1, WAITING_ROW / WAITING_ROW_OFF / WAITING,
  view word `tree`): while the chosen Kindler plan cannot be composed
  yet because no passive tree export is cached, region B row 2 reads
  `Kindler plan waits for tree data.` while web data is on and
  `Turn on web data in Settings.` while the web_data check reads
  off (build fits or none; an old or wrong-class build keeps its fix
  line); the switch is `Use pasted build` when a pasted build is
  loaded, which drops the choice. The plan card's chip stays pressed
  and its click says
  `Plan waits for tree data. See Settings, Reading and web data.`
  (web/kindler.js WAITING; at most 12 words, N6). The plan applies by
  itself once the tree lands; nothing else to click.
- After a login that may be another character (the snapshot's
  `character_doubt`): no name, no switch and no starter button. With a
  build loaded the state words are `[-] New login`; with none they stay
  `[ ] No build` and the paste button shows. Row 2 is
  `Level up once so AshLight knows you.` (WHO), also while the log has
  read a zone but named no character yet. When the log knew a character
  before that login, the button is the pin (POST /api/character, decision
  0038), `Pin it` (PIN), with the tooltip
  `Stays on {name}, even when you play another. Undo on Run, Characters.`
  (PIN_TITLE), only when the login did not begin in the first zone (a new
  character: WHO and no pin); row 2 reads `{name}? Level up, or pin it.` (PIN_ROW).
  The name is not counted in the 36 characters: at 1024 px an ordinary
  23-character name fits; wider ones take the ellipsis.
- `A new plan took your plan's tab.` (REPLACED): a new plan was generated on
  the Kindler tab this character used. Row 2, beside the starter or switch
  button, until the character's next choice; beside a build in use at most
  10 minutes, where with a switch button it names the build too:
  `Plan replaced. Using {build}.` (REPLACED_USING). A missing tree or full tabs keep their own line.
- A Kindler plan is named by its stage, `Kindler: {tab}, {stage}`
  (`Kindler: Sorceress starter, Act 2`); a pasted build by its level. The
  stage reads `Plan is ahead` only when it is pinned above its own range.
- Worn gear, once: a Kindler plan holds no gear. After an item check with
  nothing to compare with, row 2 reads
  `Check a worn item, pick I wear this.` (WEAR) until this character's first
  worn item is filed; then the scoring line is back.
- Region B switch, one button in row 1: `Use Kindler plan` (USE_KINDLER)
  while the pasted build is in use and a Kindler tab has a result;
  `Use pasted build` (USE_PASTED) while a Kindler plan is in use and the
  character has a pasted build. Hidden when there is nothing to switch to.
- Refusals: `AshLight couldn't save your build choice.` (SAVE_FAILED),
  `That choice isn't available. Pick it again.` (BAD),
  `Play a character first.` (NO_CHARACTER),
  `Generate this Kindler plan first.` (NO_RESULT),
  `Another plan is being made. Wait a minute.` (BUSY),
  `No starter plan fits right now.` (NOT_OFFERED),
  `Level up once first, so AshLight knows you.` (DOUBT). With the page's lead
  each line stays at 12 words or fewer (design 0001 N6).
- Reason words (BUILD-SWITCH-COPY, REASONS): every refusal of POST
  /api/build-source is `{"error": <sentence>, "reason": <word>}` with one
  fixed word: `bad` (BAD), `no_character` (NO_CHARACTER), `no_result`
  (NO_RESULT); after a login that may be another character
  `doubt` (DOUBT). POST /api/starter-plan answers the same way, with
  `busy` and `not_offered` too. Never a path, a name or free text. The Play switch says
  `The build didn't switch. ` followed by that sentence, e.g.
  `The build didn't switch. Play a character first.`; an unknown word, no answer or no reach keeps
  `The build didn't switch. Try again.`
- Page words: `Use this plan for Play` (the chip on the Kindler plan
  card), `Use pasted build for Play` (the chip on the Pasted build's Build
  card), `Not saved. Try again.`,
  `The build didn't switch. Try again.` (the switch failed for no known
  reason), `The build didn't switch. ` (web/buildline.js SWITCH_REFUSED,
  the lead before a reason's sentence), and the Build
  card's source line `Kindler plan (generated)`. A new Kindler tab starts
  with the class of the character being played, not `Any class`.
