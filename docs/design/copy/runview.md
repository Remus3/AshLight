# Copy sheet: runview

Templates for the act split, map run and death recap family
(TEXT-GATE-RUN-EMPTY): `server/al/text/runview.py` (the constants and
`act_no_levels_text`, `avg_text`, `rate_text`, `map_deaths_text`,
`worst_text`, `earlier_empty_text`, `earlier_text`, `death_text`), used by
server/al/acts.py (the `acts` snapshot part) and server/al/runs.py (the
`maps` and `death_recap` parts), which re-export the constants under their
old names. Every `<m:ss>` is runs.clock_text's timer form (`h:mm:ss`
past an hour). The rules that bind every template (one event, one sentence;
missing fields read honestly; line limits; plurals; time words; passive
notifications; an exact-output test per template) stay in design 0001
section 9 ([0001-design-system.md](../0001-design-system.md)). This sheet
and server/al/text/runview.py are edited in both places together, in one
change: tests/test_util_runs.py pins every sentence below word for word.

## Act times card (Run tab)

- Empty state (ACT_EMPTY_TEXT, published as `acts.empty_text`): `No act
  times yet. They start by themselves when you enter a campaign zone.`
- No zone level table downloaded (NO_LEVELS_TEXT, `no_levels_text`):
  `Zone levels aren't downloaded yet. AshLight fetches them by itself
  while "Use web data" is ticked under Settings, Reading and web data.`
  It names the switch and its place, never a script (RUN-NO-DEAD-ENDS).
- Not in a campaign act (NO_ZONES_TEXT, `no_zones_text`): `Zone levels
  show here while you are in a campaign act.`
- In an act the downloaded table has no rows for (`act_no_levels_text`,
  `act_levels_text`): `Zone levels for <act> aren't downloaded yet. They
  show here once the game data has them. AshLight fetches newer game data
  by itself, at most once a day, while web data is on.` The act label is
  `Act <n>`, `Cruel Act <n>` or `Interlude <n>`.
- First split of a run that started mid-campaign (PARTIAL_TEXT,
  `partial_text`): `partial: counted from the first zone AshLight saw`.
  The row itself says only `(partial)`; web/acts.js partialNote prints
  this text once as the reason sentence, capitalised and with a full
  stop added, on the row's Full text page.

## Run history card (Run tab)

- An act this character has finished only in this run, with a saved run
  of it by another character (RUN-SPLIT-PB, `any_best_text`, published
  as the best row's `any_text`; the gap is to the fastest such run):
  `<m:ss> slower than other chars` (ANY_SLOWER), `<m:ss> faster than
  other chars` (ANY_FASTER), or `same as other chars' best` under one
  second either way (ANY_SAME). web/history.js prints it after the row's
  `best so far <m:ss> (this run)` with `; ` between. The same
  character's own saved best always wins; local only, no leaderboard.

## Maps card (Run tab)

- Empty state (MAPS_EMPTY_TEXT, `maps.empty_text`): `No maps yet. Map
  times start by themselves when you open a map.`
- Average (`avg_text`, once a map finished): `Average map: <m:ss> over
  <n> finished map(s).`
- Rate (`rate_text`, once 2 maps finished and 10 minutes passed since the
  first): `<x.y> maps per hour since the first map.`
- Deaths in maps (`map_deaths_text`, once a map opened): `<n> death(s) in
  maps.` or `No deaths in maps.`

## Deaths card (Run tab)

- Empty state (DEATHS_EMPTY_TEXT, `death_recap.empty_text`): `No deaths
  this session. Each one shows here with its zone and level.`
- Empty state when the restored count holds deaths with no details
  (`earlier_empty_text`): `<n> death(s) came before AshLight started
  reading, so their zones aren't known. New deaths show here with their
  zone and level.`
- Under the rows, the same case (`earlier_text`): `<n> death(s) came
  before AshLight started reading.`
- Worst zone (`worst_text`, 2 or more deaths in one zone): `Most deaths:
  <zone> (<n>).`
- One death row (`death_text`): `Died in <zone> (area level <n>) at level
  <n>, <m:ss> into the zone.` Each unknown part is left out: no zone gives
  `Died at level <n>.`; no area level drops the bracket; no level drops
  `at level <n>`; no time in the zone drops the time clause. The area
  level and the time clause show only when a zone is known.
