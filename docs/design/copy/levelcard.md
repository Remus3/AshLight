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
plan's. The plan does not say which attribute an `Attribute` passive is,
so no line does.

## Templates (each line at most 26 characters)

- Passive and gems: `Level {level}` (HEAD), `Passive: {name}` (PASSIVE),
  then `Gem: {name}` (GEM) for one gem or `{n} plan gems` (GEMS) for more.
- Passive alone: `Level {level}`, `Passive: {name}`, then `toward {name}`
  (TOWARD, the notable or keystone it leads to) or an empty line.
- Gems alone: the gem card's own lines, see [gemunlock.md](gemunlock.md).
- Neither: no card.
- A name too long for its prefix drops the prefix, then is clipped with
  "...": `Accuracy and Attack Damage`.
- One gem whose cut AshLight only infers reads `Check: {name}` (decision
  0094) and keeps that word when it is clipped.
- Non-ASCII characters of a name are dropped.
