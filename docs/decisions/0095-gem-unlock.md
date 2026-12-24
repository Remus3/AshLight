# 0095 - Gem unlock card and next-up steps for a pasted build (TC-GEM-UNLOCK)

Date: 2026-11-28. Row: TC-GEM-UNLOCK (research 0064 G3). Reuses the loop's
WIP (keep ref of the row: the card, its event row, the plug and the
state hook), moved onto the one gem helper of decision 0094.

## Decision

1. On the player's own level-up line (decision 0038 character), the build
   gems of the pasted PoB build (enabled group and gem) whose cached gems
   snapshot level requirement L has prev < L <= level (only L == level
   when prev is unknown) unlock. The lookup is
   `server/al/theorycraft/gemadvice.py` (`table`, `pob_gems`, `unlocked`;
   decision 0094), the snapshot the cached repoe-fork gems.json beside the
   core's base list (DATA-GEMS-SNAP, decision 0009), read only while a
   build is loaded.
2. Card: at most one per level-up, naming every gem that unlocked
   (`Gem usable at level <n>` / `<n> gems usable at level <n>`, then the
   names), the overlayview CARD_HOLDERS "gem" holder after the moment
   card and before the key hint, for the layout's card time (decision
   0014: 20 / 60 / 200 s), under parts.moment; a press or a new game run
   drops it. Dashboard twin: one Recent row `Level <n> unlocks <names>`.
   Since 2026-12-24 (decision 0014 amendment, LEVELUP-OVERLAY-LINE) the
   card is the level-up's one card: when the plan's passive is known too,
   `server/al/text/levelcard.py` words it.
3. Next-up steps (decision 0092 hook): `progression.add_next_source`
   ("gem-unlock", order 15: after the passive step, before the built-in
   gem step) adds one step per build gem whose snapshot level is exactly
   the player's level, at most 2 steps of 52 characters, the last one
   counting the rest (`Gem usable now: <name>`, `Support usable now
   (+<n>): <name>`). Only for a pasted build: a Kindler plan already has
   its own gem steps (decision 0092), so it adds nothing there.
4. Words in `server/al/text/gemunlock.py` (copy sheet
   `docs/design/copy/gemunlock.md`). No word says the player owns,
   picked up or socketed a gem; the names are the build's plan.
5. No build, no snapshot, a gem the snapshot does not name or gives no
   level, another player's level-up or a disabled gem: nothing.

## Alternatives

- One step naming all the gems: rejected, the brief asks for a step per
  gem; the 2-step cap keeps the passive step in the 3-step strip.
- Steps for every gem usable at or below the level: rejected, the strip
  is "due now"; the Skills list already marks every gem ready.
- A step for a Kindler plan too: rejected, it would double the plan's own
  `Gem ready` step.
- The loop WIP's head `New gem at level <n>`: reworded to `Gem usable at
  level <n>`, so the card cannot read as a gem the player got.

## Reverses if

The 2-step cap hides needed steps in play, GGG changes gem level
requirements so the snapshot level misleads, the level-up line format
changes, or players want the steps for a Kindler plan too.

## Amendment 2026-12-23 (GEM-ADVICE-DATA, GEM-LEVEL-POB): levels from PoB

Gem character levels from the pinned PoB curve, calc only.

Fact: the cached repoe-fork poe2 export states no character level
requirement for any gem (0 of 1406 names). So on real data the unlock
card, its Recent row and the steps of this decision had never shown. The
tests passed on an invented snapshot that states levels; fixtures now use
the export's own field names with invented values.

Decision (adjudicator ruling 11 of wave 83, under decision 0091's
conditions):

1. Source: `levelRequirement` in PoB's src/Data/Skills/act_dex.lua,
   act_int.lua and act_str.lua, read as text and never run, each file
   pinned by SHA-256 in config/tc_pins.json pob2_files, only while the calc
   component is on; at most 4 MB a file (the largest is 2 MB, so decision
   0091's 1 MB cap for ModRunes.lua does not apply). Path of Building is
   credited in the view's note. PoB's exporter takes the field from the game's gem level progression as the
   player level a gem of level N needs, and PoB compares it with the
   character level.
2. Method: the three files must hold exactly one non-zero curve
   (pobtext.parse_level_curve). A gem's level is the curve at its tier, the
   gem level of its lowest cut (decision 0094). At v0.26.0: tier 3 level 6,
   4 level 10, 5 level 14, 7 level 22, 8 level 26, 9 level 31, 11 level 41,
   13 level 52, 14 level 58. A second curve, a missing file or a wrong hash
   gives no levels at all. Gem names are never joined to PoB's.
3. A 0 is unknown, not "none": tier 1 gems and every support never open.
4. Without the calc: no card, no row, no level-based step; the Progression
   view says "Gem levels need the calc." once. The curve is not bundled and
   a template's stage levels are never used for it.
5. A Kindler plan in use counts too: its current stage's gems, less the one
   the plan's own gem step already names. This lifts the pasted-build-only
   rule above.
6. Words: "Plan gem at level N", "Level N opens your plan's X; attributes
   are not checked."; no line says "usable". A gem whose cut AshLight only
   infers (decision 0094) is hedged ("Check: X"). The caps stand: one card
   and one row a level-up, at most 2 steps.
7. A pasted build's gem rows show their level, so the view can also say
   which plan gem comes next ("Gem at level 22: X"). A met level still
   reads "from Lv 14", never "ready"; an inferred gem stays "unchecked".

Alternatives: hardcode the curve (bundled game data, decision 0009); join
PoB's skills by name (names collide); stay silent; present the inferred
gems as certain.

Why: it is the only permitted source found, and refusing on any second
curve fails safe. Not proven in game yet: no level has been compared with
a gem's own tooltip.

Reverses if (added): PoB relicenses or reshapes the files, a game menu
contradicts a level or a cut type, or repoe-fork publishes requirements.

### Second review, same day

8. The plan belongs to a character. The first level-up after a relog
   switches the character before its plan is loaded, so it named the old
   character's gem. The plan is now fed with its character's name (the
   Progression model and the build store must agree on it); a level-up of
   anyone else waits and is announced once, from that character's own plan,
   on the next core pass. With no plan it is dropped.
9. A Kindler stage can bring in a gem whose level passed long ago, so no
   level-up ever named it. The first time the plan goes past every stage
   shown so far, such gems get one card ("New plan stage: 1 gem") and one
   Recent row. The stage the plan is first seen at says nothing, and neither
   does one placed only by character level (the login screen) or by a
   hideout's area level. Measured by replaying the four templates over the
   cached zone list, with trips back and to a hideout: at most 1 stage card
   in a whole run. The cap of this decision reads: one card and one row per
   level-up or new stage, and a gem is never named twice to a character
   while AshLight runs.
10. A log line that repeats the current level opens nothing.
11. Path of Building is credited in the Progression view's note for a
   Kindler plan too, whenever its levels are in use; the overlay card and
   the Recent row do not carry it.
12. An empty level read is retried when a pinned file or the checkout marker
   changes, so files set up while AshLight runs are picked up.
13. A Kindler plan counts only while the character has it in use (decision
   0096). With no build the Progression view shows the first generated plan,
   whoever made it, so a new character got another one's gem. Without "in
   use" there is no card, row or gem step, and an uncut gem press reads no
   plan (decision 0094 point 11 follows).
14. A gem row's character level reads "from Lv 14" beside "gem level 3". It
   holds before and after the level is met; "needs level 14" was clearer
   about neither and overflowed the Progression card at 1024x700.
15. GEM-STAGE-RELOG, 2026-12-24 (amends point 9): a level-up can itself move
   a Kindler plan to its next stage, with no zone line yet. The gems it
   opens there join that level-up's card and row on the next core pass.
   When the first zone line of a plan places a stage that holds a gem the
   last level-up opened, that gem gets the "New plan stage" card and row;
   other gems of that first stage stay silent. The zone of before a relog
   places no stage, since it may be another character's. All only for the
   plan in use at the level-up, so putting a plan in use stays silent.
   Alternatives: announce every open gem of the first stage seen (names
   gems the player has long had); wait for the zone line (the level-up's
   card time may be over). Reverses if: a level-up's gem is named twice, or
   a gem of a stage the player has not reached is named too early.

Alternatives: load the new character's plan inside the log event (file
reads under the state lock); drop the level-up (its due gem is lost);
announce a stage's gems at every stage change (repeats on each trip back).
