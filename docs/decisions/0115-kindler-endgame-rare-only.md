# 0115 - Kindler: endgame stage, respec advice and rare-only builds (KINDLER-ENDGAME-STAGE, KINDLER-RESPEC-ADVICE, KINDLER-NO-UNIQUES)

Date: 2026-12-12. Adjudicator ruling 2026-12-12, taken now under the
operator's standing order for self-adjudication and autonomy (FLEET item
1; decision 0113). The operator asked for a guided levelling plan
distinct from the endgame build and tree, and for builds that do not rely
on uniques. Amends decision 0081 points 9, 15 and 18 and the
archetypes.json template schema. Rows: KINDLER-ENDGAME-STAGE,
KINDLER-RESPEC-ADVICE, KINDLER-NO-UNIQUES.

## Decision

C. Endgame stage and respec advice.

1. A template's stage list (decision 0081 point 15) gains a final stage
   of kind "endgame": an AshLight-authored, ordered passive node list
   (ascendancy nodes apart, as point 14), validated against the cached
   tree export (point 6: an unmapped node is dropped with a note, never
   guessed), scored by Path of Building only, never optimised.
2. The four current templates each gain an authored endgame list.
3. Respec advice is text: the set difference between the last levelling
   stage's spec and the endgame spec, as "refund" (in levelling, not in
   endgame), "take" (in endgame, not in levelling) and the count of each.
   No search, no order beyond the authored lists, no cost estimate that
   needs a source AshLight lacks.

D. Rare-only builds.

4. The toggle slice of decision 0081 point 9 gains "no uniques" with the
   same "not sure" state.
5. The template schema gains constraints.no_uniques (boolean, default
   off) and a per-slot allows_unique flag.
6. With the toggle on, candidates and item swaps that need a unique are
   filtered out. A template that cannot work without one stays listed
   and shows "needs a unique"; it is never silently hidden.

## Alternatives

- Generate the endgame tree from the levelling tree by search (rejected:
  own tree search, decision 0004 and 0081 point 18).
- Respec advice as an ordered step list (rejected: AshLight orders
  nothing beyond the authored lists, decision 0097).
- Hide unique-dependent templates when the toggle is on (rejected: a
  silent hide reads as "no build fits"; the label is honest).
- A unique budget or price-aware unique filter (rejected for now: no
  permitted price-per-unique path beyond poe.ninja reads already capped by
  decision 0026; slice two at most).

## Why

An authored endgame list plus a set difference is the same kind of data
Kindler already holds for levelling, scored by the same PoB path; it
answers "what changes at maps" without any own calc. The rare-only toggle
is a filter over authored flags, so it guesses nothing.

## Reverses if

PoB drift breaks the stage XML; the authored endgame lists go stale each
patch (then a row-driven refresh per patch cycle); the respec advice
misleads in play; too few templates survive the no-uniques filter to be
useful; or the filter hides a legitimate result.
