# 0114 - Tree interaction: full interactive tree and path-to-node (TREE-INTERACTIVE, TREE-PATH-TO-NODE)

Date: 2026-12-12. Adjudicator ruling 2026-12-12, taken now under the
operator's standing order for self-adjudication and autonomy (FLEET item
1; decision 0113). The operator asked for an interactive passive tree
like the one in game. Amends decision 0081 point 18, decision 0092 points
3, 9 and 10, and decision 0097. Rows: TREE-INTERACTIVE, TREE-PATH-TO-NODE.

## Decision

A. Path-to-node (TREE-PATH-TO-NODE).

1. A player click on a node that is not adjacent to the allocated set
   fills the fewest-node connected route from the allocated set (or, with
   nothing allocated, the class start) to that node.
2. The route is a breadth-first search over the cached GGG tree export
   graph (decision 0034: ids, out / in links); ties between equal-length
   routes break by the lowest node id at each step. No scoring, no
   weights, no Path of Building call.
3. The player picks the target. AshLight never picks a goal, never
   compares builds and never ranks nodes; that is what keeps it apart
   from an optimiser or own tree search (decision 0004, 0081 point 18).
4. Ascendancy points and the point cap at the shown level are shown, not
   auto-decided: a route past the cap is drawn and the count over the cap
   is named; nothing is refused or trimmed by AshLight.
5. The result is an unordered set of nodes added to the plan. AshLight
   still orders nothing (decision 0097 stands).

B. Full interactive dashboard tree (TREE-INTERACTIVE).

6. The 700-node model cap and the single-svg 10-path limit of decision
   0092 points 7 and 10 are lifted for this view: the whole main tree is
   drawn, as layered SVG or canvas with viewport culling, from the
   export's positions.
7. Pan and zoom are direct pointer manipulation only (drag, wheel, pinch):
   no easing, no inertia, no animated transition. Allocate and deallocate
   on click are instant. Outside direct manipulation, decision 0092 point
   9 (no motion) stands.
8. Own shapes only (decision 0092 point 3 shapes and the 2026-11-29
   in-game-look amendment); no GGG image, sprite or icon. The overlay is
   untouched (2 HUD lines plus one card, decision 0075).
9. Budgets (decision 0002) must hold: the row measures a full-tree frame
   cost and a RAM ceiling on the dashboard and adds both to
   tests/test_budgets.py when built.
10. It is a planning view. It never allocates anything in game and sends
    no input to the game (ToS floor). A planned tree is AshLight state
    only (the Kindler or pasted-build plan copy), never written into a
    game folder (decision 0034).

## Amendment 2026-12-12 (TREE-INTERACTIVE built)

Self-adjudicated by the build lane (decision 0113), recorded here.

Decision: (a) the full tree rides the existing token-gated route as GET
/api/progression?view=tree, built on request and kept per model key, not
a new route and not inside the 160 KB model; (b) the plan copy is page
state only (a {node id: state} map over the model's states): never sent,
never saved, dropped on a page reload, its entries pruned when a new
model already holds them; (c) the focused tree (role application) also
pans and zooms with keys (arrows, + / -, 0 / Home to reset), each step as
direct as a drag, and Enter or Space plans the passive nearest the
centre (design review D1); Ctrl / Meta / Alt keys and a wheel over an
unengaged tree stay the page's (D2, D5); two S3 findings stay open for a
later row: a shape cue for page-changed nodes (D6; today the hover word
and the count line tell them apart) and a polite status for the plan
line (D7; the page's live-region budget); (d) the
measured budgets are a JS frame of the 10 tree paths under 8 ms for the
whole tree and zoomed in, a 12 MB page heap ceiling, a 10 MB core
allocation ceiling and a 768 KB reply cap (tests/test_budgets.py;
measured 4.6 ms, 0.7 ms, 2.1 MB, 4.0 MB, 516 KB on a 4,866-node tree).

Alternatives: a new /api/progression/tree route (rejected: one more
surface row for the same data and guard); the full tree in the model
(rejected: every level-up would re-send 0.5 MB to Play); saving the plan
copy to a runtime file or the Kindler plan (rejected for this row: point
10 allows AshLight state, but a store, its bounds and an export rule are
their own change, and the pointer-only row asks for none); pointer only
with no keys (rejected: a keyboard user could not move the view).

Why: the page already reads the model by key from this route; a request
parameter adds no surface, and building on request keeps the tick cheap.
A page-only copy cannot leak into a report or export and needs no store.

Reverses if: players want the plan copy kept across reloads (then a
bounded store row), the full reply passes 768 KB on a real tree, a frame
passes 8 ms on the dev host, or the keys clash with a page shortcut.

## Amendment 2026-12-12 (TREE-PATH-TO-NODE built)

Self-adjudicated by the build lane (decision 0113), recorded here.

Decision: (a) the route runs in the page (web/panels/tree.js route())
over the full view, because the plan copy is page state only and is
never sent (amendment above, b); server/al/theorycraft/treepath.py is
the reference and tests/test_tree_path.py holds the two equal on a
fixture graph and on a real full view; (b) "the allocated set" is every
node in the plan copy (planned by this level, next or later), so a click
joins the nearest planned node; (c) the tie rule walks back from the
target, taking at each step the lowest-id neighbour one step closer;
(d) links the game hides (hideConnection) are still links and may be
crossed (the full view sends them as "x"); ascendancy nodes, masteries
and other classes' starts are never crossed; (e) the cap is the model's
own budget line, archetypes.point_budget(level) (one point a level after
the first, quest book points not counted), sent as "cap"; the plan line
adds " {n} past the {cap} points you have at this level." while past
it, and a far click says "Also planned {k} on the way." once on the
polite line (design review TP-1);
(f) a second click on the target takes out the target only, the route
stays (Undo my changes clears all); with no route (a cut node) the click
plans the node alone, as before.

Alternatives: a server route taking the plan copy (rejected: it would
send the page-only copy); a weighted or nearest-target route (rejected:
scoring); undoing the whole route on a second click (rejected: the
route is unordered, so which nodes belong to "that click" is not kept).

Why: one deterministic BFS in two languages, held equal by a test, keeps
the page-only rule and the reference testable in stdlib Python.

Reverses if: the page and reference drift on a real tree, players want
book points in the cap, or a hidden link proves not to be a real link.

## Alternatives

- Refuse interaction and keep the read-only view (rejected: the operator
  asked for the in-game feel, and a click-to-plan view guesses nothing).
- Value-suggested nodes: AshLight proposes the best next nodes (rejected:
  a tree search with scoring is the optimiser decision 0004 bars).
- Shortest path weighted by node value (rejected: weights are scoring).
- Animated pan and zoom like the game (rejected: design 0001 principle 3
  and audit N7; direct manipulation already feels immediate).

## Why

The fewest-node route is a fact of the graph, not advice: the player
named the target, and BFS with a fixed tie rule gives the same answer
every time. Lifting the 0092 caps is needed for a whole tree; culling
keeps the element count and frame cost inside the 0002 budgets, which the
row must prove before it lands.

## Reverses if

The path is read as advice in play; the shortest path misleads on a real
tree (for example it crosses a node players never take and a reasonable
equal route exists); a decision 0002 budget breaches; direct manipulation
lags on a real tree; design 0001 changes its motion rule; or the operator
rules it out.
