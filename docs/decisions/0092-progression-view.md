# 0092 - Progression view: own-drawn passive tree, gems and next-up strip

Status: accepted 2026-11-27 (operator order 2026-11-27, widened the same
day: the whole character progression, not only the passive tree); design
review PG-1 to PG-15 applied 2026-11-28 (renumbered from 0088 at merge).
Design: [docs/design/tree-view.md](../design/tree-view.md). Copy sheet:
[docs/design/copy/progression.md](../design/copy/progression.md).

## Decision

1. One "Progression" view, built from shared parts, shows the character's
   progression: (a) the passive tree, (b) the ascendancy tree with its
   points, (c) the skill gems with their support links and gem timing,
   (d) Spirit and weapon-set passive points when the PoB build states
   them, (e) the guide's point books, counted, and (f) a next-up strip of
   at most 3 steps due at the current level.
2. Sources, only those already permitted, never a guess: the pasted Path
   of Building build (spec node ids, skill groups, gem levels, PoB's own
   Spirit and SpiritUnreserved stats, WeaponSet node lists), a Kindler
   tab's plan (decision 0081: ordered passives, ascendancy nodes by
   trial, gem steps, KINDLER-SUPPORT-FIT applies flags), the cached GGG
   tree export (decision 0034: ids are the export's skill ids; positions
   x / y, out / in links, kind flags), the cached gems snapshot
   (DATA-GEMS-SNAP: the level a gem can be used at; a gem it does not
   name reads "unchecked"), the zone guide's 'A book of 2 points' entries
   (DATA-GUIDE-FACTS) and the snapshot's published level, area id and
   zone. A support is a gem whose PoB skillId starts with "Support" (PoB's
   own naming), never a name rule.
3. The tree is drawn by AshLight's own SVG renderer
   (web/panels/tree.js) from the export's positions: own shapes (small
   dot, notable dot, keystone diamond, jewel diamond, class and
   ascendancy start ring), straight lines for the export's links, no GGG
   image, sprite or icon. Colours only from the kit tokens, dark and
   light. Node state by shape and line style, colour only reinforcing
   (design 0001 C4): planned by this level filled, due next a dashed
   ring, planned later a thin ring, not in the plan a dim dot, due since
   the last change a steady outer ring.
4. States. Kindler: the first point_budget(level) planned passives are
   "planned by this level", the next 3 "take next", the rest "later";
   ascendancy nodes of stages before the followed stage are planned, of
   the followed stage due ("after trial N"), later ones later. PoB: the
   shown spec's nodes are planned; the next spec's new nodes are due.
   Nothing ever says a passive was taken, a gem slotted, a trial done or
   a book picked up.
5. TC-SPEC-FOLLOW: progression.pick_specs(build, level, picker) reads the
   chosen spec through one picker(build, level) -> spec index or None,
   falling back to the active spec; the next spec is the picker's first
   other answer within 25 levels. server/al/plug/progression.py
   spec_picker(core) is the one integration point: it answers
   theorycraft/specfollow.py pick() (decision 0089) over the build's specs
   with PoB's own active spec (Build.pob_spec_index) as the fallback, so
   the shown spec is the one the level follows (the build view's
   spec_follow.index) and the next band's spec's new nodes are due; None
   while specfollow.py is absent. This package does not touch the
   spec-selection code.
6. Next-up hook: progression.add_next_source(name, fn, order) adds steps
   ({kind, text}, ASCII, at most 120 characters) from a later package
   (TC-UNCUT-GEM, TC-GEM-UNLOCK); built-in kinds use orders 10 to 40,
   hooks default to 100; the strip is cut to 3 steps of at most 52
   characters. A failing source is skipped.
7. Delivery (decision 0056): the plug server/al/plug/progression.py adds
   one core tick that rebuilds the model only when the build object, the
   level, area id or zone changes (checked every pass), or the tree
   export, Kindler tab result, gems snapshot or guide changes (checked at
   most every 2 s), and publishes a small summary as the snapshot's
   "progression" view (key, source line, level, next steps, counts); with
   nothing loaded no key is published. The whole model (at most 700 main
   tree nodes, 1,400 links, 48 ascendancy nodes, 260 named nodes, 160 KB)
   comes from the token-gated GET /api/progression, which the page reads
   only when the published key changes. The Kindler planner is read with
   busy=True, so a read never starts a PoB run (decision 0081 point 4).
8. Placement. Play: region I (the item check region) shows a compact
   "Next up" view (the strip in 20 px rows over a mini-tree framed on the
   due nodes and each one's nearest planned node, with larger node size
   floors). The first paint shows the item card; the view takes the
   region by itself when the progression moves on (a level-up between two
   known levels, or a change between two known builds or trees) and no
   newer item check came in. An item check under 20 s old holds the swap
   until the first push after the hold (no timer); what moved while the
   page was hidden, or a level that comes back after a core restart, is no
   move. A new item check gives the region back to the item card, and
   while the view shows with an item check present one "Item check"
   button does the same. The swap is decided in the page's push hook
   before the regions paint, so the item card's live region is shown
   again before it changes; region I's screen-reader heading reads "Next
   up" or "Item check". The view sits
   inside region I's fixed track (absolute in the cockpit classes, 1.25rem
   foot slack), so the 7 regions, their tracks and the no-scroll rule
   are unchanged. Build and items: a "Progression" button at the end of
   the Builds row opens the full card, which spans the card grid as the
   Kindler card does (two columns: the tree; next up, skills, ascendancy
   and points stacked; skill and point rows wrap and leave for a "+n
   more" line when the column is full); while it shows Pasted build does
   not look picked; "Back to build" or a build sub-tab closes it. Gem
   names open the shared item info popover; a tree node is read on one
   hover line under the tree. The overlay is not changed (2 HUD lines
   plus one card).
9. No motion. The brief asked for newly due nodes to animate and for a
   smooth fit to bounds; design 0001 principle 3 and audit item N7 rule
   out motion on the dashboard, so a newly due node gets a steady outer
   ring and the fit is immediate. Each svg is redrawn at its new size by
   one ResizeObserver (event-driven, no timer); a hidden page paints
   nothing (RUN-FEED-TRUTH). While a new key loads the last tree stays
   drawn; a key whose read failed twice is not read again until the next
   key.
10. Budget (decision 0002): a whole tree is one svg of 10 paths (4 link
   states, 1 ring, 4 node states, 1 new) whatever its size, so the page
   stays under the 1,500 element cap; the model is built in a few ms and
   only on a change.

## Alternatives

- A seventh Play region or a wider region B: rejected, it breaks the
  fixed 7-region tracks (decision 0075) and every fit figure.
- A toggle button in region I while the item card shows: rejected, the
  item card already holds the G6 maximum of 4 controls; the swap follows
  the feed instead (zero clicks).
- One SVG element per node with a title: rejected, a 700-node tree is
  1,400+ elements, near the whole dashboard budget.
- GGG's tree art (frames, orbits, icons): rejected, the ToS floor bars
  GGG art in the app.
- Publishing the whole model in the snapshot: rejected, it would ride
  every state push (about 35 KB); the key-then-read keeps pushes small.
- Animated transitions: rejected (design 0001 principle 3).

## Why

The player sees what to take, slot and do next at a glance, moving on by
itself as they level, without a second tool and without a guess: every
fact comes from the build, the plan, the tree export, the gems snapshot
or the guide, and the view never claims progress it cannot see.

## Reverses if

The tree export drops x / y or the out / in links (then no tree, the rest
stays); PoB's support skillIds stop starting with "Support"; region I
players miss the item card after a level-up in play, or the swap
misfires; the element or push budgets of decision 0002 are breached;
TC-SPEC-FOLLOW needs a different adapter shape; design 0001 allows
motion; or the operator rules the view unwanted.

## Amendment 2026-11-29 (TREE-INGAME-LOOK, research 0069)

Operator ask (session 50): the tree drawing should match the in-game tree
design more closely.

Decision: point 3 changes from "straight lines for the export's links"
to: a link the export's `edges` list gives an arc centre (`orbitX` /
`orbitY`) is drawn as the shorter arc of that circle, when both ends sit
on it within 2 percent (model edge row [i, j, state, x, y]); any other
link stays straight. Attribute nodes (`isGenericAttribute`) get their own
kind "t", a dot with a hole (fill-rule evenodd), so the difference is a
shape. Links of a `hideConnection` node are not drawn, as in the game. The
full view draws the class hub circle (the class starts' mean point and
distance, model "hub") and a round ascendancy frame (model "frame", the
ascendancy box made its square) as context lines inside the dim link path;
the Play mini-tree draws neither. Point 10 is unchanged: still 10 paths a
tree. Every value comes from the cached export; still no GGG image,
sprite, icon or frame art.

Alternatives: an eleventh path for the context circles (rejected, the
dim link path already carries context); arcs computed from group and
orbit in AshLight code (rejected, the export gives the centre); full
orbit rings per group (rejected, not in the game's look and hundreds of
subpaths); masteries as badges (rejected, they would read as points).

Why: the export already holds the curved links, the hub and the
Attribute flag that make the in-game tree recognisable; drawing them
costs no element and guesses nothing.

Reverses if: the export drops or reshapes `orbitX` / `orbitY`,
`isGenericAttribute` or `hideConnection` (then the old straight look for
that part); an arc is seen bending the wrong way against the game; the
hole in an Attribute dot proves unreadable at the smallest size; or the
hub or frame lines are read as part of the plan in play.

## Amendment 2026-12-12 (decision 0114)

Points 3, 9 and 10: the full interactive tree view (TREE-INTERACTIVE)
lifts the 700-node cap and the single-svg 10-path limit for that view
(layered SVG or canvas with viewport culling, positions from the
export); pan and zoom are direct pointer manipulation only, with no
easing, inertia or animated transition; allocate and deallocate are
instant. Point 9 no-motion otherwise stands; own shapes only; the overlay
is untouched; decision 0002 budgets must hold. See decision 0114.

## Amendment 2026-12-24 (LEVELUP-POINT, wave 83 ruling 6)

Point 1 (f), 2, 4 and 8. On a level-up the view says what the point is
for.

Decision:

1. Kindler states start one passive earlier. Level N has
   point_budget(N) points, and the last of them is the one the level-up to
   N brings. That passive and the 2 after it are "take next"; the ones
   before it are planned; the rest are later. Before, the level's own
   passive was drawn as done and "take next" named the points of the 3
   levels after it (warrior plan, level 21: it said `Two Handed Damage`
   where the plan's point is `Attribute`). The point line still counts the
   level's passive (`Passives: 20 planned by level 21`).
2. The step reads `Take next: <name>, toward <notable>.`: one passive,
   because a level brings one point (a count such as `Attribute (3)` read
   as three points at once). The aim is the nearest notable or keystone
   ahead in the plan that this passive leads to: the passive starts a
   shortest way to it through the plan's own passives. With none the step
   is `Take next: <name>.`. The picture still rings the 2 after it.
3. "Attribute" stays "Attribute". AshLight never infers which one.
4. The zone's bonus is no longer a step: Right now on Play already says it.
   The Points list still names the act's zones with a book.
5. The picture carries a label (`Passive tree: 20 of 69 planned by level
   21.`). Steps wrap instead of losing their end to the page's edge; Play shows the first step and as
   many more as keep the strip within 140 characters, the card shows all 3.
6. The class start is not counted as a planned passive.
7. A Kindler plan's gem rows show a gem's character level the way a pasted
   build's do (decision 0095 amendment 2026-12-23): only from the calc
   component's level index, `from Lv 14` and never `ready`, with Path of
   Building named in the note; a support, an inferred cut or a missing calc
   keeps `unchecked`. The strip then also names the stage's next gem by
   level (`Gem at level 31: X`), which the "Level N opens X" step never
   repeats: that one is for a level reached, this one for a level ahead.
8. A generated Kindler plan belongs to nobody until a character puts it in
   use (decision 0096, "Use this plan for Play"). Point 1 took the first
   generated plan for any character with no build, so after a relog Next up
   gave one character another's steps. Such a plan now shows on the
   Progression page only, as `Kindler tab X, not in use for this
   character`: the whole plan, its first stage's skills, no level, no
   steps. Play shows nothing of it. The page also hides the view in the
   moment after a relog in which it still names the last character, and
   "new since the last change" starts over for another character. After
   a login (a game start or a relog) the log names nobody until the first
   level-up or death (decision 0038). While another character is known, or
   when that login began in the first zone (a new character), the state
   says `character_doubt` and Play shows neither the view nor its button;
   the name line brings them back. A solo player with one known character
   and a pinned character are never in doubt.
9. The overlay is unchanged. Its passive line is designed, not built
   (below).

Overlay line, for a later package: only for a Kindler plan in use, only on
the player's own level-up, `Passive: <name>`, at most 26 characters, the
name being the first due passive (a longer name is cut with "..."). A
one-tree or banded pasted build gets none. It needs a place in the one card
slot beside the town card and the gem unlock card (one level-up may bring
both), so it waits for both.

On Play the notables line is small text, and unplanned passives are drawn
at 45 percent of a planned one's radius. Below 0.04 px per export unit (a
whole pasted tree of 40 or more passives in the small picture) every mark
takes the Progression page's smaller size and plain unplanned passives are
left out; their links stay.

Alternatives: keep the drawn states and change the words only (rejected:
the line and the dashed ring would name different passives); count book
points into the order (rejected: AshLight cannot see which books were
read).

Why: a player glancing over after a level-up needs the passive this point
is for, and the aim stays useful when book points put them ahead.

Reverses if: Kindler plans start to count book points, a template orders
its passives so that the aim is not where the named passive leads, or
players ahead of the plan through books find the names misleading.
