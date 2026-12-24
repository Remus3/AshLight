# 0094 - Uncut gem advice on the item-check press (TC-UNCUT-GEM)

Date: 2026-11-28. Row: TC-UNCUT-GEM (research 0064 G2). Reuses the loop's
WIP (keep ref of the row, filed there as 0088; that number was taken on
main by another decision, so this record is 0094).

## Decision

1. A card part (`server/al/theorycraft/cardparts/uncut.py`) over the one
   gem lookup helper `server/al/theorycraft/gemadvice.py` answers on the
   existing item-check press when the pressed text is an Uncut Skill,
   Support or Spirit Gem of level N. It names the build's gems of that
   kind that a level N cut can make and that the build does not show as
   socketed at that level. The build is the pasted PoB build, else the
   Kindler stage the Progression view shows (decision 0092 model, ctx key
   `plan_gems` from `server/al/plug/gemadvice.py`; no Kindler run and no
   calc is started). No build or no gems snapshot adds nothing.
2. Words are dashboard notes only (`server/al/text/gemadvice.py`, copy
   sheet `docs/design/copy/gemadvice.md`, at most 20 words each); the
   verdict word, tone and head stay as they were, so no design 0001
   section 9 word is added. No line says the player owns or socketed a
   gem.
3. Inputs: the press's own item text (the one clipboard read, decision
   0003), the build's gems and the cached repoe-fork gems snapshot
   (DATA-GEMS-SNAP, decision 0009), read through hotreload with the last
   good copy kept. Nothing is fetched or sent.
4. Uncut text: the name line `Uncut <Kind> Gem (Level N)` (the base_items
   snapshot's own base names) or the `Item Class: Uncut <Kind> Gems`
   header gives the kind; N comes from a `Level: N` property, else the
   name's `(Level N)`. The item level is never read as the cut level.
5. Gem kind: an explicit snapshot `gem_type`, else `is_support`, else a
   persistent / meta / spirit tag (spirit), else a SupportGem base id
   (support), else skill. Unreleased and legacy entries are skipped.
6. Tiers are never guessed: a gem whose snapshot tier (`gem_tier` /
   `tier`) is above N is left out; a gem the snapshot gives no tier is
   named in a separate "check the cut in game" note, never claimed
   makeable. The level made is N clamped to the highest `per_level`
   level. Socketed at that level: enabled group, enabled gem, PoB level at
   least the level made (a Kindler stage has no socketed level). Build
   gems absent from the snapshot are left out.

## Deviation from ACCEPT

The ACCEPT line asks for "real uncut gem item text fixtures". No live
Ctrl+C text of an uncut gem is in the tree or its fixtures, and the forum
is not a permitted source (decision 0050). `tests/fixtures/uncut_gems/`
holds SYNTHETIC texts in the item-text structure the item parser handles,
with the cached base_items snapshot's own name, description and direction
lines for those bases; the "Item Class:" display words are assumed. A
second shape (the level as a `Level: N` property) is covered too. A
dev-host press sample (decision 0045 amendment) replaces them when one is
captured.

## Alternatives

- Tier from the gem's level-1 requirement: rejected, PoE2 requirements
  follow the gem level, not the gem tier, so it would mislead.
- Treat a gem with no snapshot tier as makeable: rejected (a guess).
- Drop a gem with no snapshot tier silently: rejected, the player would
  not learn the build has a candidate; it is named as unchecked instead.
- A new verdict word on the overlay card: rejected for now, it needs a
  design 0001 section 9 entry first; the notes are enough for the row.

## Reverses if

The live copy shape differs from both fixture shapes (then fix the parser
from the captured sample), repoe-fork names the tier or kind under another
field, GGG changes how uncut gems cut, or players need the advice on the
overlay card itself.

## Amendment 2026-12-23 (GEM-ADVICE-DATA): the tier is `crafting_level`

Defect: point 6 read the tier from `gem_tier` / `tier`. The repoe-fork
poe2 export has neither, so none of its 1406 gem names had a tier and
every press said "check the cut in game", or, wrongly, "No skill gem of
your build needs a level 5 cut." The tests passed because their snapshot
was invented with a `gem_tier` (and `is_support`, `per_level`,
`requirements`) the export has never had.

Decision:

1. Tier = the export's `crafting_level`. Evidence (cache and PoB pin
   v0.26.0, both read 2026-12-23): it equals PoB's Gems.lua `Tier` for
   all 1247 gem ids the two share (joined by PoB's `gameId`). PoB is only the check, not a source.
   By name one skill seems to differ, Skeletal Sniper: PoB gives that name
   to two ids, tier 1 and tier 0. The export's `crafting_level` 0 has
   `crafting_types` null.
2. A name on several entries (a gem, and a skill an item or passive
   grants) reads as the entry with a tier, then the lowest tier.
3. Kind: gem_type words are `active`, `support`, `spirit`. A gem with a
   spirit tag or gem_type `spirit` counts as a skill gem cut when its tier
   is 1, 3, 5, 7, 9, 11 or 13. INFERENCE, not stated by the export: all
   232 tiered gems with no spirit tag have one of those tiers, the
   persistent buffs 4, 8 or 14. It decides 16 gems: the skeletal minions,
   Tame Beast, Bind Spectre and the meta attacks and totems.
4. A support has one level (the export's skill details; the uncut support
   gem's text names no level), so the level made is 1, not N.
5. A build made for a higher character level than the player's is a plan:
   its gem levels are not read as socketed. Before, a level 90 build with
   level 20 gems told a level 21 player that no gem needed the cut.
   With either level unknown, PoB's levels count as before.
6. The words of the "can make" notes are unchanged; points 7 to 9 change
   the others. Test fixtures use the export's real field names with
   invented values (tests/fixtures/gems_shape/; decision 0009 item 1 bars
   an excerpt).

Alternatives: read the tier from PoB's Gems.lua (needs the calc, and
gives the same number); leave the 16 gems as spirit (the press would then
say a spirit cut makes them); keep PoB levels as socketed for every build
(wrong for every pasted levelling plan).

Reverses if (added): `crafting_level` stops matching PoB's Tier, a live
uncut gem menu contradicts point 3, or players import their own lower
level character while marked with a higher build level.

### Review fixes, same day

7. Point 3's 16 gems are flagged in the data (table row `inferred`) and
   always hedged: "A level 5 skill cut should make your build's Skeletal
   Frost Mage, so check in game." They are in the answer's `unchecked`,
   named again in `inferred`, and never in `gems` or the "can make" note.
8. A gem no uncut gem makes is left out, not shown as "check the cut": a
   `crafting_level` of 0 with no `crafting_types` (a granted skill, a
   default attack) and a lineage support (`is_lineage`). 689 entries. Only
   a gem with no `crafting_level` at all still says the list gives no tier.
9. "No skill gem of your build needs a level 3 cut." read as "your build
   needs no cut". Now "A level 3 skill cut makes none of your build's
   gems."; when the build lists each such gem at that level already,
   "Your build already shows every gem a level 3 skill cut can make for
   it."; on a spirit press with one of the 16 in the build, the hedged
   "should make none of your build's gems, so check in game."
10. PoB marks a skill group that an item, a passive or the default attack
   grants with a `source` attribute; its first gem is the granted skill.
   model.SkillGroup keeps it and gemadvice.pob_gems leaves that one gem
   out, so a granted skill that shares a gem's name is never advised.
11. A Kindler plan in use is read from its stage, not from the build
   composed from it: that one holds every gem at level 20 for scoring. A
   plan that is only generated, not in use, is not read (decision 0095
   amendment 2026-12-23 point 13).

Answer keys (decision 0094's card part value): kind, level, gems [{name,
level, have}], more, unchecked [names], unchecked_more, inferred [names, a
subset of unchecked], none (null, "none", "shown" or "unsure").

## Amendment 2026-12-24 (VERDICT-WORDS): the names on Play and the overlay

Decision: uncut gem names appear on the Play and overlay card: "Can make"
only for gems with a known tier, "Check" for the rest, never a claim that
the player owns a gem. This lifts the "dashboard notes only" limit above;
the notes stay.

Why: the card said "Can't compare this" where it could name the gems a cut
is for (decision 0014 amendment 2026-12-23).

Alternative: keep the names in the notes only (rejected: the player has to
look away from the game for the one useful fact).

Reverses if: live text differs from the fixtures, or cut menus contradict
the tiers.
