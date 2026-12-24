# Copy sheet: levelcard

Templates for the one overlay card a level-up makes:
`server/al/text/levelcard.py` (`card_lines` and the constants beside it),
used by server/al/overlayview.py (the card holder "gem"). Decision 0014
amendment 2026-12-24, LEVELUP-OVERLAY-LINE. The rules that bind every
template stay in design 0001 section 9
([0001-design-system.md](../0001-design-system.md)). This sheet holds the
templates only; a new or changed template is edited here and in the module
together. tests/test_level_card.py pins every line below.

No line says the player took a passive or owns a gem: the passive is the
one the Kindler plan in use puts this level's point in, the gems are the
plan's. An `Attribute` passive stays `Attribute` here; only the Kindler
Passives page names the pick (decision 0081 amendment 2026-12-24).

## Templates (each line at most 26 characters)

- Passive and gems: `Level {level}` (HEAD), `Passive: {name}` (PASSIVE),
  then `Gem: {name}` (GEM) for one gem or `Opens {n} plan gems` (GEMS) for
  more, `Check: {n} plan gems` (GEMS_CHECK) when one of them is inferred.
- Passive alone: `Level {level}`, `Passive: {name}`, then `toward {name}`
  (TOWARD, the notable or keystone it leads to) or an empty line. A name
  over 26 characters wraps at a word over lines 2 and 3 and the `toward`
  line goes: `Energy Shield and Mana` / `Regeneration`. When two lines are
  too short as well, the second is cut at a word with "...".
- Gems alone: the gem card's own lines, see [gemunlock.md](gemunlock.md).
- Neither: no card.
- Line 3 keeps its prefix and the name is cut at a word:
  `toward Captivating...`, `Gem: Cast on Elemental...`.
- A passive too long for its prefix drops the prefix:
  `Accuracy and Attack Damage`. Beside a gem, a name still too long is cut
  at a word: `Energy Shield and Mana...`. When another passive of the tree
  reads the same once cut, or its whole name is the cut text without the
  "...", the line is `Passive: see Next up` (SEE).
- One gem whose cut AshLight only infers reads `Check: {name}` (decision
  0094), cut the same way.
- Non-ASCII characters of a name are dropped.
