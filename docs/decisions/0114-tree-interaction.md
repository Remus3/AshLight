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
