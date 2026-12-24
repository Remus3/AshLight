# Copy sheet: levelling

Templates of the item check with nothing to compare against (keep or
vendor): `server/al/text/levelling.py`, shown by
`server/al/theorycraft/cardparts/keep.py` (decision 0057). The words, tones
and fixed notes per status are in [itemcheck.md](itemcheck.md). The rules that
bind every template stay in design 0001 section 9
([0001-design-system.md](../0001-design-system.md)). This sheet holds the
templates only; a new or changed template is edited here and in the module
together, in one change.

Overlay head, at most 26 characters:

- `Keep - <line>` (`Keep - spell damage`); `Keep - <n>% resistances`
- `<Keep|Vendor|Can't tell> - <k> of <n> met, Lv <lv>`; over 26 `, Lv <lv>`
  drops
- `Vendor - no added mods` (a white item)
- `Can't tell - ` with `1 good line`, `low rolls`, `plain base`, `base bonus`,
  `unread line`, `no mod counts`, `unique`, `identify it` or `level unknown`;
  with a line the rule does not judge (`Can't tell - cast speed`); with a
  missed must check (`Can't tell - no move speed`)

First note (also the Play sentence):

- `Worth keeping: it has <lines>.` (at most 2)
- `Its resistances total <n>%; level <lv> needs <min>%.`
- `Worth keeping: it meets <k> of <n> levelling thresholds for level <lv>.`
- `<word>: it meets <k> of <n> levelling thresholds for level <lv>, and <need>
  is|are needed.`
- `It has one strong line, <label>; a rare needs 2.`
- `Under <min> for level <lv>: <line>.`; added damage `Under <min> average for
  level <lv>: <line>.`
- `Can't tell: no line reaches a levelling threshold for level <lv>.`
- `Can't tell: it has <label>, so it may be worth keeping.` (armour or a belt)
- `Can't tell: it has <label>; compare it yourself.` (an item that can never
  read Vendor: a ring, shield, amulet or focus)
- `Can't tell: AshLight could not read one of its lines.`
- `Can't tell: it lacks <label> <min>+, which this levelling rule needs at
  level <lv>.`
- `Quality or base bonus: the rule does not judge it.`
- `<Vendor|Can't tell>: a white item has no added mods to judge.`

Further notes:

- `Thresholds met: <label> <min>+, ...`
- `Nearest: <label> <have>, under <min> for level <lv>.` (while too few are met;
  beside `Thresholds met` it starts `Next closest:`)
- `Check what you wear here, pick I wear this, then check this again.` (any Can't tell with
  the worn gear switch on; not for a unique, an unidentified item or an
  unknown level)
- `If that slot is empty, wear it.` (a white item)
- `Base defence is not checked.` (a white Vendor)
- `Printed DPS: <dps>. The levelling rule does not use it.`
