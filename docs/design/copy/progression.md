# Copy sheet: Progression

Words of the Progression view (PROGRESSION-VIEW, decision 0092), word for
word: the server-composed words of `server/al/text/progression.py` and the
page's own headings, labels and legend in `web/panels/progression.js`
(WORDS) and `web/panels/tree.js` (hover line words). Rules that bind every
template stay in design 0001 section 9. No word claims the player took a
passive, slotted a gem, finished a trial or picked up a book. Tests:
tests/test_progression.py (test_the_words_are_pinned_exactly,
test_the_copy_sheet_lists_every_template).

## Source line (server)

- `From your pasted build`
- `From your pasted build, tree {title}` (a build with more than one tree)
- `From Kindler tab {label}`
- `Kindler tab {label}, not in use for this character` (a generated plan the
  character being played has not put in use: no level, no steps, and Play
  shows none of it)
- `No build yet. Paste one on Build and items.`
- `Passive tree data isn't on this computer yet. Turn on web data in Settings, Reading and web data.`
- `This build's passives don't match the saved tree data. Paste the build again.`

## Next-up strip (server; at most 3 steps of 52 characters)

- A Kindler plan, in the plan's own order from the passive this level's
  point is planned for (at most 2 names, 116 characters, wrapped on the
  page): `Take next: {names}, toward {toward}.`, the aim being the plan's
  next notable or keystone; `Take next: {names}, then toward {toward}.`
  when that passive is itself a notable or keystone; `Take next: {names}.`
  with none after it. A name next to itself is said once with its count,
  `Attribute (2)`. An Attribute passive stays `Attribute`: which one is
  never said, because no template states it.
- `Next tree: {n} more {passives}` (passive / passives).
- `{kind} ready: {name}` and `{kind} at level {level}: {name}`, kind `Gem`
  or `Support`.
- `After ascendancy trial {trial}: {names}` and `After ascendancy trial {trial} (+{n}): {names}`.
- Empty: `Nothing new is due at this level.`
- Empty, a pasted build with one tree (decision 0097: one tree holds no
  order by level, so AshLight orders nothing):
  `Your build has one tree, with no order by level.`
- Empty, a Kindler plan not in use for this character (Progression page only):
  `To follow this plan with this character, open its Kindler tab and pick Use this plan for Play.`

The zone's bonus is never a step: Right now on Play says it, and the Points
list names the act's zones with a book.

## Notables of a one-tree build (server; beside the picture, not a step)

A to Z, at most 3 names and fewer past 116 characters, main tree only. No word may suggest an order or a choice
(no "next", "first", "take any"), and none may say what is taken.

- `Your build's notables, in no order: {names} and {n} more.`
- `Your build's notables, in no order: {names}.` (3 or fewer)
- `Your build's one notable: {names}.`

## Tree picture label (server; over the picture)

- `Passive tree: {have} of {total} planned by level {level}.` (a Kindler plan)
- `Passive tree: {total} planned. Points by level {level}: {budget}, plus books.`
  (a pasted tree that plans more than the level's points)
- `Passive tree: {total} planned.`

## Ascendancy box (server; PROGRESSION-ASC-EMPTY)

Shown in place of the ascendancy drawing when there is nothing to draw
(14 px, muted); the tree data note covers a missing tree.

- `No ascendancy in this build yet.` (the pasted build names none)
- `No ascendancy in this plan yet.` (the Kindler plan names none)
- `{name} isn't in the saved tree data yet.` (named, but the cached tree
  export has no node of it)

## Point lines (server)

- `Passives: {have} planned by level {level}`
- `Passives: {have} in this tree`
- `{budget} {points} at level {level}, not counting books` (left out for a Kindler plan when it equals the planned count)
- `Ascendancy: {have} planned, {due} after the next trial`
- `Ascendancy: {have} planned, {later} for later trials`
- `Ascendancy: {have} planned`
- `Spirit: {spirit} ({free} free), from Path of Building`
- `Spirit: {spirit}, from Path of Building`
- `Weapon set points: {one} on set 1, {two} on set 2`
- `Weapon set points: {one} on set 1, {two} on set 2, {three} on set 3` (a build with points on a third set)
- `The guide lists {n} {books} of 2 points in {act}: {zones}`
- `The guide lists no point books in {act}.`
- `Point books show once AshLight knows your act.`
- `level unknown`

## Gem rows (server)

- Timing: `ready`, `from Lv {level}` (the character level), `unchecked` (no known
  level). A level from the calc component's files reads `from Lv {level}` even when it is
  met, because attributes are not checked; a Kindler plan's rows read the
  same way, with the note `Gem levels: Path of Building. Attributes are not
  checked.` (docs/design/copy/gemunlock.md). With the PoB gem level
  first, `gem level {level}`.
- Supports: `with {names}`, each `<name> (<timing>)` or `<name> (doesn't fit)`
  (`doesn't fit`: Path of Building's own KINDLER-SUPPORT-FIT answer);
  none: `no supports linked`.

## Play, region I (page)

- Head: `Next up`, then `Level {n}` or `Level unknown`. The steps wrap: the
  passive line is never cut, the others hold at most 52 characters. The region's screen-reader heading reads `Next up` while the view shows, else `Item check`.
- Legend: `Filled: planned. Dashed: next. Thin: later.`; with nothing due
  or later (a one-tree build) `Filled: planned.`
- Button: `Item check` (shows the item card again; with no check made yet
  that is the empty card that teaches the item key).
- Item card button: `Next up`, accessible name and title `Next up and
  passive tree` (first in the region, drawn at its top right while the
  item card shows and the progression has something to draw; opens the
  view at once, PROGRESSION-OFFER).
- Tree label: `Passive tree`.

## Build and items card (page)

- Builds row button: `Progression` (aria-pressed while open).
- Heading `Progression`; the source line and ` - Level {n}` beside it;
  button `Back to build`.
- A plan not in use for this character heads its first two side parts
  `Not in use` and `First stage skills`.
- Column headings: `Next up`, `Skills and supports`, `Ascendancy`
  (`Ascendancy: {name}` when known), `Points`.
- Hover line: `Click a passive to plan it. Drag to move. Click, then scroll to zoom.`;
  empty tree: `No tree to draw
  yet.`; a node reads `<name> (<state>): <first stat>`, the state one of
  `planned by this level`, `take next`, `planned later`, `not in the
  plan`, or for a node changed on the page `planned here`, `taken out
  here`; a nameless node reads its kind: `Passive`, `Notable passive`,
  `Keystone`, `Jewel socket`, `Class start`, `Ascendancy start`,
  `Attribute`.
- Interactive tree (TREE-INTERACTIVE, role application): its aria-label
  is `Passive tree` and its aria-description `Arrow keys move it. Plus and
  minus zoom. 0 or Home resets the view. Enter plans the passive nearest
  the centre.`; a plan change is also said once on the shared polite line; after a
  key move the hover line names that passive; the plan line (wraps)
  `Planned here: {a} added, {r} taken out. Only on this page, never in game.`
  (shown only after a change) and its button `Undo my changes`. When the
  passives planned by this level pass the level's points
  (TREE-PATH-TO-NODE), the line goes on:
  ` {n} past the {cap} points you have at this level.`; a far click that
  planned a route says once on the polite line, after the node's own
  line, `Also planned {k} on the way.` and the same points sentence. A
  second click on the target takes out the target only; each route node
  takes its own click, and `Undo my changes` clears them all.
- Legend: `Filled: planned by this level. Dashed ring: take next. Thin
  ring: later. Dot: not in the plan. Grey lines: context. Outer ring: new
  since the last change.` (14 px, muted); with nothing due or later
  `Filled: planned. Dot: not in the plan. Grey lines: context.`, and the
  hover line's state then reads `planned`.
- More rows (skills, then points, then steps, when the column is full): `+{n} more`.
- Tree labels: `Passive tree`, `Ascendancy tree`.
