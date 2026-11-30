# Copy sheet: rotation

Templates of the rotation family: `server/al/text/rotation.py` (`rows`,
`keep_row`, `packs_row`, `boss_row`, `seconds` and the constants beside
them), built from `server/al/theorycraft/rotation.py` `order()`
(TC-ROT-MODEL, decision 0100 items 5, 7 and 9). The rules that bind every
template stay in design 0001 section 9
([0001-design-system.md](../0001-design-system.md)). This sheet holds the
templates only; a new or changed template is edited here and in the module
together, in one change. tests/test_tc_rotation.py
(`test_the_copy_sheet_lists_every_template` and the row tests) pins every
template below.

The rows fill the Rotation holder of Play region I: at most 3 rows of at
most 52 characters. Every number is a raw Path of Building output (a
skill's Duration, else its Cooldown, written with at most 2 decimals and
no trailing zeros); no uptime, no damage figure, no timer and no cue timed
to the player's casts. A skill name too long for its row is clipped with
`...`; a skill whose name has no ASCII character left gets no row. Row
order: keep-up rows, then the pack row, then the boss row; the
pack and boss rows keep their place and keep-up rows take what is left,
so a partial order with both a pack and a boss row shows no keep-up row.
The boss row says "Boss skill" so it never reads like the campaign hint's
boss element.

## Order rows

- `Keep {skill} up: recast every {n} s` (wording fixed by decision 0100
  item 5; one per setup skill whose Path of Building gain clears the 1
  percent band; larger gain first)
- `Pack skills: {names}` (Area, Chaining or Projectile skills by Path of
  Building damage, joined with ", ")
- `Pack skills: {names} and {n} more` (names cut until the row fits 52
  characters)
- `Boss skill: {skill}` (the highest boss damage skill)
- `Pinnacle boss skill: {skill}` (the same, where the area is marked as a
  pinnacle fight)

## State rows

- `Rotation needs the calc component: Settings, Checks.` (calc component
  off; the Checks row is "Calc component")
- `Ordering your skills in Path of Building.` (read running)
- `Rotation failed. It reruns on a new build or zone.` (the read reruns
  on a build, level band or situation change)
- `Partial order: Path of Building stopped early.` (first row of a partial
  read, followed by up to 2 order rows)
- `No keep-up or pack skill in this build.` (nothing to show, also where
  the boss row is left out for the zone)
- `Packs need the skill gem list: Settings, Checks.` (no gem snapshot, in
  place of the pack row; the Checks row is "skill gem list")

## Situation note

- `Enemy resistances from your last waystone check.` (TC-ROT-SITUATION,
  decision 0100 item 6: the published `note` beside the rows, only in a
  map whose enemy resistances came from a waystone press made at most 10
  minutes before the map entry; not one of the 3 rows)

## Holder words

The page's own words for the Rotation holder (web/panels/rotation.js
WORDS, PLAY-ROT-VIEW, decision 0100 item 7); the rows and the note above
come from the core. tests/test_play_rotation.py
(`test_the_holder_words_are_on_the_copy_sheet`) pins them.

- `Rotation` (the holder's heading, also region I's heading while it
  shows)
- `In a map` (the situation word beside the heading in a map)
- `Boss zone` (the same in a campaign zone with a guided boss)
- `Item check` (the button that gives region I back to the item card)
