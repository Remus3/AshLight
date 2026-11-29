# 0069 - Passive tree drawing: matching the in-game look (TREE-INGAME-LOOK)

Date: 2026-11-29. Question (operator, session 50: "the passive skill tree
map needs some work on matching the ingame tree design"): what does the
cached GGG tree export hold that makes the in-game passive tree
recognisable, what does web/panels/tree.js draw today, and which gaps can
close inside decision 0092's limits (AshLight's own shapes, no GGG art,
10 SVG paths a tree, decision 0002 budgets)?

Verdict: four gaps close with export data alone and no new path: links
along the export's own orbit arcs, an own shape for Attribute nodes, the
class hub circle and a round ascendancy frame (both as context lines in the
dim link path), and no line for links the export hides. Node positions
were already right. Decision 0092 point 3 ("straight lines") is amended
(2026-11-29).

## 1. Sources

- The cached GGG passive tree export,
  `<sidecar>\Cache\gamedata\skilltree.json` (GGG's public
  poe2-skilltree-export `data.json`, fetched at build time by the snapshot
  tool, decision 0009; 5,140,821 bytes, file date 2026-11-22). Read
  locally 2026-11-29 with a stdlib script; no request made.
- AshLight's own code read 2026-11-29: web/panels/tree.js,
  server/al/theorycraft/progression.py, server/al/theorycraft/treedata.py,
  docs/design/tree-view.md, decision 0092.
- No web page was read (none was needed: every fact below is in the
  export). No forum, no GGG art, no community tool's code.

## 2. What the export holds (measured 2026-11-29)

- groups: 1,623, each {x, y, orbits, nodes}.
- nodes: 5,153 with `group`, `orbit`, `orbitIndex`, `x`, `y`. The x / y
  are already the orbit placement: for every node, the distance from its
  group centre is one fixed radius per orbit (orbit 0 to 9: 0, 82, 164,
  334, 488, 657, 839, 250, 1,076, 1,320 export units; 5,152 of 5,152
  positioned nodes), and the angle steps evenly by orbitIndex (12 slots on
  orbit 1, 24 on orbits 2, 3 and 7, 72 on 4, 5, 6 and 8, 144 on 9).
  So drawing x / y puts every node on its orbit; nothing to fix there.
- edges: 6,076 {from, to}; 1,878 also carry `orbit`, and 1,735 of those
  carry `orbitX` / `orbitY`. Checked: for all 1,735, both ends sit at the
  same distance from (orbitX, orbitY), and that distance is one of the
  orbit radii above (the edge's `orbit` is the node orbit index minus 1).
  So (orbitX, orbitY) is the centre of the arc the game draws that link
  along. Only 40 of the centres are a group centre; the rest are the
  curved links between and around groups that give the in-game tree its
  look. The 143 entries with `orbit` 0 and no centre are straight.
- 1,603 of 6,070 node links join two nodes of one group and orbit.
- Kind flags: `isNotable` 1,192, `isKeystone` 33, `isJewelSocket` 19,
  `isMastery` 368, `isAscendancyStart` 36, `classStartIndex` 6,
  `isGenericAttribute` 293 (the Attribute nodes, named "Attribute", stat
  "+5 to any Attribute"), `hideConnection` 12 (nodes the game draws no
  link to, all with an empty `out` list).
- Class starts: 6 nodes, at distance 1,468 (mean) from about (0, 0); the
  game frames them with its central class hub.
- Ascendancies: 36 trees of 17 to 24 nodes each, each apart from the main
  tree; the game shows one in a round frame.

## 3. What tree.js drew before this row

- Nodes at x / y (correct, section 2), shapes by kind: small dot,
  notable dot, keystone and jewel diamond, class and ascendancy start ring.
- Every link a straight line, so curved in-game links (fans, half rings
  around clusters) read as zigzags and chords.
- Attribute nodes drawn as ordinary small passives.
- Links of hideConnection nodes drawn.
- No class hub, no ascendancy frame.
- Masteries left out (kept: they are group decorations, not allocatable
  points in this view).
- Budget: 10 paths a tree (4 link states, 1 ring, 4 node states, 1 new).

## 4. Gaps and what closes them

| Gap | Fix | Paths |
|---|---|---|
| Straight links | edge row [i, j, state, x, y] when the export gives an arc centre and both ends sit on its circle within 2 percent; tree.js draws the shorter SVG arc (A command), sweep from the sign of the cross product | 0 new |
| Attribute nodes | kind "t", a dot with a hole (second circle, fill-rule evenodd): a shape, not a colour (design 0001 C4); hover word "Attribute" | 0 new |
| Hidden links | links of a hideConnection node are not sent | 0 new |
| Class hub | "hub" [x, y, r] from the class starts' mean point and distance, drawn as a circle in the dim link path, full view only | 0 new |
| Ascendancy frame | "frame" [x, y, r] around the ascendancy nodes, the box made its square so the frame is never cut, drawn in the dim link path | 0 new |

Measured on the real export (Witch start, 70 planned nodes, level 40):
246 nodes, 256 links of which 112 arcs, hub [5, -2, 1468], model 27,323
bytes (cap 160 KB). The render stays 10 paths a tree.

Alternatives considered:

- One extra path for the context circles: rejected, the 10-path budget
  of decision 0092 point 10 holds, and context lines already have a path.
- Computing arcs from group and orbit in AshLight code: rejected, the
  export gives the centre itself; using it guesses nothing.
- Drawing orbit rings of every group as background: rejected, the in-game
  tree shows no full orbit rings, and it would add hundreds of subpaths.
- Masteries as group badges: rejected for now, they are decorations and
  would read as points to take.

## 5. Not done, and why

- Node frames, icons, background art: GGG art, barred by the ToS floor and
  decision 0092.
- Exact in-game node sizes: no size field in the export; AshLight's own
  sizes (RADIUS in tree.js) stay.
- Pan and zoom by the player: decision 0092 frames by itself (zero click);
  a zoom control is a separate row if players ask.
