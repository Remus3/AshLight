# Tree view and Progression view

Package PROGRESSION-VIEW (operator order 2026-11-27, widened the same day
to the whole character progression). Decision:
[0092](../decisions/0092-progression-view.md). Copy sheet:
[copy/progression.md](copy/progression.md). Rules that bind every part:
[0001-design-system.md](0001-design-system.md).

## 1. What already rendered passives (investigated 2026-11-27)

- No drawing. Passives showed only as text: the Kindler plan card's
  Passives page (web/kindler.js, KINDLER-UI-RESULT: names, point count and
  budget per stage), the build view's named nodes
  (theorycraft/model.py TreeSpec.to_dict with treedata.resolve), the
  official viewer link (theorycraft/treeurl.py, TC-TREE-URL) and the
  game's .build download (theorycraft/buildfile.py, decision 0034).
- theorycraft/treedata.py read only ids, names, stats, kind flags, class
  and ascendancy starts and the attribute overrides. archetypes.tree_graph
  read the out / in links for the Kindler validator only.

## 2. The cached GGG tree export

`<sidecar>\Cache\gamedata\skilltree.json` (GGG's public skill tree
export, decision 0009 fetch-only), checked 2026-11-27, 5,140,821 bytes:

- top level: `tree` ("Default"), `classes` (12, each with `ascendancies`
  {id, name}), `groups` (1,623, each {x, y, orbits, nodes}), `nodes`
  (5,153), `edges` (6,076 {from, to}), `skillOverrides` (80), `jewelSlots`
  (31), `min_x` -22597, `min_y` -18720, `max_x` 21814, `max_y` 20053;
- a node: `skill`, `id`, `name`, `icon` (a GGG art path: never used),
  `stats`, `group`, `orbit`, `orbitIndex`, `x`, `y` (the drawing
  position, already resolved from group and orbit), `out` / `in` (linked
  ids as strings; "root" for the pseudo node), `edges` (indexes into the
  top-level list), and the flags `isNotable` (1,192), `isKeystone` (33),
  `isJewelSocket` (19), `isMastery` (368), `isAscendancyStart` (36),
  `classStartIndex` (6), `ascendancyId` (669 nodes over 36 ascendancies),
  `hideConnection` (12), plus `isGenericAttribute`, `grantedSkill` and
  others not used here;
- the main tree spans about -12,600 to 12,650 in both axes; each
  ascendancy tree sits apart (for example x about -22,600).

treedata.Node now keeps `x`, `y`, `links` (out and in, numeric ids only)
and `mastery`; `group` / `orbit` are not kept (x / y already place the
node on its orbit, research 0069). TREE-INGAME-LOOK (2026-11-29, decision
0092 amendment): treedata also keeps the `edges` arc centres
(`orbitX` / `orbitY`, TreeData.arcs), `isGenericAttribute`
(Node.attribute) and `hideConnection` (Node.hide_links); links with a
centre are drawn as orbit arcs, Attribute nodes as a dot with a hole,
hidden links not at all, and the full view adds the class hub circle and
a round ascendancy frame as context lines in the dim link path.

## 3. The model (server/al/theorycraft/progression.py)

```
{schema, source: pob|kindler|none, source_line, level, note, key,
 tree: {box: [x, y, w, h], n: [[id, x, y, kind, state]],
        e: [[i, j, state]], names: {id: [name, stat, stat]}},
 asc: {... same, name}, new: [ids], due: [ids],
 skills: [{name, level, need, checked, ready, meta, with,
           supports: [{name, level, need, checked, ready, applies}]}],
 points: [lines], next: [{kind, text}], empty, notables, tree_label, counts}
```

- kind: s small, n notable, k keystone, j jewel socket, c class start,
  a ascendancy start, t Attribute node. An edge row may carry an arc
  centre: [i, j, state, x, y]. tree may carry hub [x, y, r]; asc carries
  frame [x, y, r] (export units). state: h planned, d take next (from this level's own point),
  l planned later, o not in the plan.
- Framing: the box is the planned nodes plus 600 export units (at least
  2,400 wide and tall), else the class start. The view takes the planned
  nodes, then their neighbours ring by ring inside the box, then the
  nearest rest, up to 700 nodes; links among them up to 1,400.
- Bounds: 260 named nodes, 2 stat lines each (90 characters), 60
  characters a name, 8 skill rows of 6 supports, 3 next-up steps of 60
  characters, 160 KB in all (stat lines, then far unplanned nodes go
  first).
- key: 16 hex of the model's own JSON, so the page re-reads only on a
  real change.

## 4. Moving on by itself

The plug's tick (server/al/plug/progression.py) rebuilds the model when
the build object, the published level, area id or zone change (looked at
every core pass), or when the tree export, the Kindler tab result, the
gems snapshot or the guide change (looked at most every 2 s), and
publishes the summary as the snapshot's "progression" view. The page
reads the whole model (GET /api/progression) when the key changes. A
level-up, a new or hot-reloaded build, a TC-SPEC-FOLLOW spec change, a new
Kindler result or a zone with a point book all reach the view with no
click and no page timer. Kindler stages follow the published values only
(kindlerplan.current_stage), never a claim of progress.

TC-SPEC-FOLLOW (decision 0089) is wired in `spec_picker(core)` of
server/al/plug/progression.py: specfollow.pick() over the build's specs
with PoB's own active spec as the fallback, so the shown spec is the one
the level follows and the next band's spec's new nodes are due; without
theorycraft/specfollow.py the active spec shows and nothing is due.
TC-UNCUT-GEM and TC-GEM-UNLOCK add next-up steps with
`progression.add_next_source(name, fn, order)`.

## 5. Placement and fit

- Play, region I: the "Next up" view (head "Next up" and the level, the
  strip, wrapped, a one-tree build's notables, the picture's label, the mini-tree framed on the due nodes and each
  one's nearest planned node within 500 units, with larger node floors
  and a 3 px due ring, the legend and, with an item check present, one
  "Item check" button). The first paint shows the item card; while it
  shows and the progression has something to draw, one "Next up" button
  at the region's top right opens the view at once (PROGRESSION-OFFER,
  operator report 2026-11-28: the view was not found while it waited for
  a level-up; the item head keeps 6.5rem for it). Otherwise the view
  takes the region when the progression moves on (a level-up between two
  known levels, a change between two known builds or trees) and no newer
  check came in, held while an item check is under 20 s old until the
  first push after that; a new check shows the item card. The swap is
  decided in the page's push hook before the regions paint (the item
  card's live region is shown again before it changes) and the region's
  screen-reader heading follows it. In the cockpit classes the view is
  absolute inside region I's box with a 1.25rem foot (the I slack of 16 /
  6 px at s = 1), so the region's track never changes. Measured
  (tests/test_progress_fit.py, worst-case model, 2026-11-28): slack 20 px
  at s = 1 (25 at s = 1.25), no clip, 21 to 22 visible elements and 43 to
  45 words against the region I cap of 60; the mini-tree is 162 to 235 px
  tall at s = 1.
- Build and items: the Progression card spans the card grid (rows 2 and
  3 under the Builds row) like the Kindler card: two columns in the
  cockpit (1.6fr: the tree with its hover line and legend; 1fr: next up,
  skills and supports, ascendancy at 8rem and points stacked), one in the
  flow class. Skill and point rows wrap; when the column is full the last
  rows leave for a "+n more" line (skills first, then points, then steps). While the
  card shows Pasted build does not look picked. Measured: card slack 4 to
  5 px, no column clips, tree 587 x 426 px at 1024x700 and 1128 x 635 px
  at 1920x950.
- Flow class: everything stacks, the trees take fixed heights (12rem
  mini, 18rem full, 8rem ascendancy), no horizontal scroll at 320 px.
- Unplanned nodes use the control edge tone (3:1 on the surfaces),
  their links the border tone, named "Grey lines: context" in the legend.

## 6. Self-review against design 0001 (2026-11-27)

- C1, C2: text uses --fk-text, --al-text-body and --fk-text-muted on the
  surfaces of the 5.2 block; the drawing's informative marks use
  --fk-accent (planned) and --fk-status-warn (due), both kit status and
  accent tokens measured for 3:1 non-text contrast in 5.2; unplanned
  nodes are --fk-border on purpose (context, not state).
- C3: no literal colour in progression.css (tests/test_progression_ui.py).
- C4: every state has a shape or line style (filled, dashed ring, thin
  ring, dot, outer ring) and a legend in words; forced colours map to
  Highlight / CanvasText / GrayText.
- C6: dark and light both checked by screenshot.
- C7: text sizes from the type tokens only (row-micro, row-meta,
  row-body, row-title, card-h3).
- P1 to P8: plain words, honest unknowns ("unchecked", "level unknown"),
  no claim of progress; the empty strip says "Nothing new is due at this
  level."
- N1, N2: no new required click; no modal. N6: no live region added. N7:
  region I keeps its size; the swap is a state change inside it.
- O1 to O8: the overlay is unchanged.
- S2: the three buttons are 24 px; S3: 320 px without horizontal scroll;
  S4: native buttons, focus ring of the page; the mini and ascendancy
  trees are role="img" with a label; the full tree is a labelled role="application"
  and a plan change is said on the page's shared polite line; every fact on them is
  also in text (strip, points).
- Motion: none (principle 3); see decision 0092 point 9.

## 7. The interactive full tree (TREE-INTERACTIVE, 2026-12-12)

Decision [0114](../decisions/0114-tree-interaction.md) part B and its
2026-12-12 amendment.

- Data: GET /api/progression?view=tree (the same token-gated route)
  answers progression.full_view(): every drawable main-tree node and every
  export link among them, no 700 / 1,400 cap, the model's plan states,
  names with one stat line, "key" of the model, under 768 KB. The plug
  builds it on the first request for a model and keeps it until the next
  model; the tick never builds it. The page reads it only while the
  Progression card is open, at most 2 tries a key; until then the model's
  framed tree is drawn.
- Viewport: it opens on the model's own box (where the plan is). tree.js
  pan(), zoom() and fit() return the final export-unit box at once; the
  closest zoom keeps 1,200 units on the shorter side, the farthest 1.5x
  the whole tree. paths() culls nodes outside the area and links whose
  chord box (grown by half the chord) misses it before any arc maths. The
  svg keeps its 10 paths at every zoom.
- Input, direct only: drag pans (a press moving under 4 px is a click;
  the cursor reads grabbing meanwhile), the wheel zooms 1.25x a step at
  the pointer while the tree is engaged (focused or pressed; a passing
  wheel scrolls the page, Ctrl / Meta wheel is the page's), two pointers
  pinch (the spread zooms, the midpoint pans; touch pinch in the cockpit
  only, the flow page keeps vertical touch scroll), and the focused tree
  (tabindex 0, role application, its label names the keys) pans 60 px
  with the arrows, zooms with + and -, resets with 0 / Home, and Enter or
  Space plans the passive nearest the centre, which the hover line names
  after every key move; Ctrl / Meta / Alt keys pass to the page. Each
  step paints in the same event: no timer, no animation frame, no easing.
  The tree's edge is --al-control-edge (a control now, design 5.2).
- Plan copy: a click plans a passive not in the plan (filled, as planned)
  or takes a planned one out (a dim dot); a second click undoes it; class
  and ascendancy starts do not toggle. The copy lives in the page only
  (never sent, never saved, never in game). One line under the tree
  counts it, "Planned here: n added, m taken out. Only on this page,
  never in game.", with one "Undo my changes" button; the hover line
  names a changed node "planned here" or "taken out here". A new model
  drops entries it already holds.
- Path to node (TREE-PATH-TO-NODE, decision 0114 part A): a click on a
  passive not next to the plan also plans the fewest-node route that
  joins it (breadth first over the export links, hidden ones included,
  from every planned node, else the class start; equal routes keep the
  lowest node id at each step back from the target; other starts never
  crossed). The added nodes are a set, drawn as planned, with no order.
  A route past the level's points is drawn whole and the plan line adds
  "n past the c points you have at this level."; nothing is trimmed.
  The polite line says the route once: "Also planned k on the way.". A
  second click on the target takes out the target only (deliberate: the
  route is a set, so which nodes came with which click is not kept);
  "Undo my changes" clears them all.
- Measured (tests/test_budgets.py, 4,866 nodes, 9,706 links, 2026-12-12):
  4.6 ms a frame for the whole tree and 0.7 ms zoomed in (budget 8 ms,
  half a 60 Hz frame), 2.1 MB page heap (ceiling 12 MB), 4.0 MB core
  peak building it (ceiling 10 MB), 516 KB reply.
