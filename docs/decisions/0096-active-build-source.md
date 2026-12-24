# 0096 - Active build source per character (ACTIVE-BUILD-PICK)

Date: 2026-11-28. Operator report: "how do i select the build to be seen
and used during the build from Play tab; it is still on a level 100
pasted build, not the progression one I generated." Adjudicator ruling
2026-11-28. Amends decisions 0045 (BUILD-LIVE), 0081 (KINDLER) and 0092
(PROGRESSION-VIEW).

## Before

Play (region B), the item check, the Build card and the stale-build
check used the character's pasted PoB build only. The Progression view
used a Kindler plan only while no pasted build was loaded, and only a
result still in memory: Kindler results were memory-only, so after a
restart no plan was used until Generate was clicked again. The Kindler
tab's "Follow Play guidance" only picks the stage shown on the plan card.
No control made a Kindler plan the build in use.

## Decision

1. One active build source per character: the pasted PoB build (the
   default) or one Kindler tab's plan. Stored in
   ops/runtime/build/source.json (theorycraft/buildsource.py), schema 1,
   only Kindler choices ({"tab", "at"}), at most 12 characters (decision
   0038's bound, the oldest choice leaves), one .bak, a Saver retry (the
   "build choice" unsaved row), not in the settings export, not cleared
   by Clear run history. A choice whose tab is gone or has no result
   reads as the pasted build; the choice of a closed tab is dropped
   (STARTER-PLAN item 4).
2. Set only by the player's click through the token-gated plug route
   (server/al/plug/buildsource.py): GET /api/build-source, POST
   {"use": "pasted"} or {"use": "kindler", "id": <tab>} for the character
   being played; body capped at 4096; Host / Origin / Sec-Fetch-Site
   guard; a refusal is a 400 with a fixed sentence and no path.
3. While a Kindler plan is in use the plug tick composes the PoB XML of
   the plan's stage (kindler.compose_xml: passives up to the stage, its
   skills, the checked weapon base, no other item; model.parse) and puts
   it in the build store in place of the pasted build
   (BuildStore.use_override, source "kindler"). The stage is the one the
   Play guidance matches while the tab's follow flag is on, else the
   result's best stage; a new stage composes again. The item check (stat
   weights with the calc off, PoB stages with it on; worn gear first,
   decision 0052), the Play build line, the Build card and the stale-build
   check follow through the store's listeners. The Progression view uses
   the chosen tab's Kindler path (stage-aware next-up). The pasted build
   file is never touched; "Use pasted build" reads it again.
4. Restart: the tab's result summary gains optional "stage" and
   "variant" (genstore RESULT_FIELDS); the engine restores the result
   from the summary (kindler.from_summary, Engine.restore) with no calc
   and no Generate, marked "restored"; no score number is shown for it.
   An old summary without the fields restores the last stage, variant 0.
5. A new paste (the paste box, an item-key press holding a code) makes
   the pasted build the one in use again; a pasted file that changes on
   disk does so only when its mtime is newer than the choice's "at".
6. UI: region B row 1 reads "Kindler: <tab label>, level N" while a plan
   is in use; row 2 "Kindler plan (generated)" or "Pasted build" when
   there is a choice, else today's calc words; one button in row 1, "Use
   Kindler plan" or "Use pasted build", hidden when there is nothing to
   switch to (with no pasted build and a Kindler result it takes the
   paste button's place, and row 2 reads "Or paste a PoB code on
   Build."). A "Use this plan for Play" chip (aria-pressed) on each
   Kindler plan card (a second click goes back to the pasted build) and
   a "Use pasted build for Play" chip on the Pasted build's Build card
   (shown only while there is a choice). Design review 2026-11-28: PASS
   with fixes (F1 to F4 applied; F5, the route's refusal words on the
   region B switch, and F6, focus when the switch hides, are left: the
   switch is shown only when the route accepts it). Words in server/al/text/buildsource.py (copy sheet
   docs/design/copy/buildsource.md).

## Alternatives

- Two builds at once (pasted and Kindler side by side): breaks decision
  0045's one build per character and the one active source.
- Store the choice in the pasted build file: touches the pasted file.
- A choice that lasts only while the page is open: lost on restart.

## Why

The player generated a plan and found no way to use it. This keeps one
build per character, leaves the pasted file untouched, and makes the
plan survive a restart without a Generate.

## Reverses if

Players want both builds shown side by side; a composed no-items Kindler
build misleads the item check in play; a restored summary is shown to
differ from a fresh result; the paste-wins rule surprises players; the
12-character bound is outgrown; or the operator rules Kindler plans must
not feed the item check. Removing the override and the file returns every
character to its pasted build.

## Amendment 2026-12-24 (ITEM-JUDGE, wave 83 ruling 2)

The active build, pasted or a Kindler plan, feeds the item check only
within 5 levels of the character, and an empty planned slot is unknown,
never "nothing worn". A Kindler plan with no items therefore never makes an
item an upgrade; the worn item judges, or the card says it can't tell
(decision 0024 amendment of this date). Which Kindler stage counts as
current: STARTER-PLAN item 7 below. This answers the second line of
"Reverses if" above. Reverses if: that amendment does.

## Amendment 2026-12-24 (STARTER-PLAN, wave 83 rulings 2 and 8)

Also amends decision 0081 (who starts a Generate) and 0045 (the strip word).

Decision:

1. One click for a player with no build. Region B shows one button, "Use a
   <Class> starter plan", in the paste button's place when there is no
   pasted build, no chosen plan and no plan to switch to, the log has named
   the class, a template fits that class, the passive tree is cached and a
   Kindler tab is free. The click (POST /api/starter-plan, an empty body,
   server/al/plug/starter.py) makes a Kindler tab "<Class> starter", runs one
   Generate and puts the plan in use for the character that clicked.
   Nothing is generated or picked without the click.
2. While it works row 2 counts the time against the 60 s budget in 5 s
   steps; past the budget it says so. With the calc off the plan is there
   within the click and the line says it is not scored. A run that made
   nothing says so and offers the click again, on the same tab. A missing
   passive tree or 6 used tabs is named before the click, with no button
   that would fail.
3. A build pasted, or a plan chosen, while the run works wins.
4. A plan belongs to the character it was made for. source.json gains an
   optional "made" map (tab id to character name; at most 12), not the
   Kindler tabs file, because that one is in the settings export. "Use
   Kindler plan" is offered only for a plan made for this character, or for
   one of unknown maker whose class is known to fit. A
   Generate on the Kindler tab notes its character too, only once the run
   has a result (told by the run, not by the clock); made during a login
   in doubt its maker is unknown. A new plan on a tab ends every other
   character's choice of it: that character reads "A new plan took your
   plan's tab." and gets its button back ("lost" in source.json, until its
   next choice). A closed tab or Clear run history drops the choices and
   makers of its tabs, so a stored choice never hides the button. A run
   that ends after a relog is filed under the character that clicked. The
   published views name their character and Play shows neither while the
   snapshot names another one.
5. After a login that may be another character (`character_doubt`, decision
   0092 amendment of this date) region B reads "New login" or "No build",
   with no build name and no plan button. When the log knew a character
   before that login, one button settles it at once: row 2 reads "<name>? Level
   up, or pin it." and "Pin it" posts the pin (POST
   /api/character, decision 0038; its tooltip says it holds until it is
   freed on Run). A name in the button ran out of the region at 1024 px.
   A
   login that began in the first zone is a new character: no pin. With nobody known, row 2 is "Level up once so AshLight knows you." A click on
   any plan is refused meanwhile, or it would be filed under the last
   character's name.
6. The name of the build in use has a row to itself beside a button: at
   1024 px row 1 has room for the state word and the button only, and the
   name was cut to "Kindler: Ki...". With no button it stays in row 1 and
   row 2 says how the plan was scored.
7. A pasted plan more than 5 levels above the character reads "Plan is
   ahead" (ruling 2). A Kindler stage's level is where the stage ends, so it
   is current when the character is inside the stage's own range or its place
   (zone, act, area level) picked the stage, and within 5 levels as before;
   a place the character has outgrown (its level is past the end of the
   stage that place picks) no longer picks when a later stage follows it:
   the level then does, so a level
   21 character back in an Act 1 zone keeps the Act 2 stage. Past the last
   stage's end the last stage stays the current one and never reads "Old
   build" (KINDLER-LEVEL-CAP; an earlier stage held by hand still can);
   only a pinned stage above its range reads ahead. The line names a Kindler
   plan by its stage ("Kindler: Sorceress starter, Act 2"), never the end
   level. A current stage lends weights and lets the worn item judge, but no
   calc and no cached PoB weights are used until its end is at most 5 levels
   up: its tree and gems are not the character's yet, and a wrong
   "Downgrade" sells a good item while "Can't tell" costs a look
   (adjudicator ruling 2026-12-24, a departure from ruling 2 as written).
8. A Kindler plan is no gear. The weapon base in its XML is there for PoB's
   scoring only and is dropped from the build the item check compares with;
   any weapon was an upgrade over the bare club or bow of the warrior and
   ranger plans. With nothing worn on file a check answers with the
   levelling rule (decision 0057), and row 2 then says "Check a worn
   item, pick I wear this." until this character's first worn item is filed;
   after that the worn item is compared, slot by slot.
9. A generated plan of the wrong class or level names its own remedy, not
   the paste line. A new Kindler tab starts with the class being played.

Alternatives: every Kindler stage current (rejected: a pinned endgame stage
is not); its strict range only (rejected: a new character in Act 1 would read
ahead); the calc on a stage up to 15 levels ahead, with or without a caveat
(rejected: item 7); composing the scoring build at the character's own level
(a follow-up row, new composing code); generate by itself (rejected: 0081 and this decision need a
click); a button that opens the Kindler tab (rejected: four more clicks); an
offer from the last character's class while in doubt (rejected: it may be
another character's plan); the maker in the Kindler tabs file (rejected: a
character name would leave with a settings export).

Reverses if: a place-picked stage misleads an under-levelled character; most
starter-plan checks end in "Can't tell" in play, or the scoring build is
composed at the character's level (then the calc is allowed); players can't
tell which levels a stage covers; players read the template's verdicts as their own build's; the
wait line misleads on a slow machine; players pin the
wrong character from region B; or 0092's
character_doubt goes.
