# 0052 - Worn-gear baseline: parsed mod lines in a bounded per-character file

Date: 2026-11-18. Source: package TC-WORN-STORE (wave 4); finding F-070
(docs/plan/02-findings.md, "Worn-gear baseline: 'I wear this'"); ruling
Q-26 (a) and (b) (docs/plan/02-findings.md, rulings; decision 0078).
Inputs: decisions 0003 (read policy), 0004 (theorycraft), 0032
(MATH-COMPARE slot choice), 0036 (bounded player-data files, .bak,
Clear run history), 0038 (character key), 0045 (BUILD-LIVE checked list).
This record covers the store and the baseline object
(server/al/theorycraft/worngear.py). The evaluate / LastEval wiring is
TC-WORN-BASELINE, the endpoint, switch and clear are TC-WORN-WIRE, the
optional key is TC-WORN-KEY.

## Decision

1. What is filed. The player can file an item they checked as the item
   they wear in its slot. The text is the one the item-check press
   already read (decision 0003); the store adds no read of its own and
   never reads the clipboard, the screen or the game log.
2. What is kept: per character and slot the item class, the rarity, the
   base type and the parsed mod lines (the stat text with roll ranges
   removed, and its section: explicit, implicit, rune, enchant and so on).
   Never the item name and never the raw item text (no item level,
   requirements, note, flavour or price note). A magic item whose base
   the parser could not split from its one name line keeps no base, since
   that line is the item's name.
3. Where and how much. One file, `<runtime>/worn_gear.json` (ops/runtime,
   gitignored; `worngear.default_path()` resolves it through
   server/al/paths.py). Bounds per decision 0036: at most 16 slots per
   character (only the PoB slot names of theorycraft/model.SLOTS, 15
   today), 12 characters (the one filed to least recently is dropped
   first), 40 mod lines of at most 200 characters each, 64-character
   names and fields, a 1 MB read cap. Written atomically with one `.bak`
   of the last good copy (jsonfile, F-014); a damaged main file is
   restored from a good .bak on load.
4. Damaged file. A damaged file with no good .bak reads as an empty set
   and is left as it is: only the next wear writes the file again, so a
   hand-broken file can still be looked at or fixed.
5. Clear. `WornGear.clear()` writes the empty set and removes the .bak;
   TC-WORN-WIRE calls it from Clear run history. On by default; the
   `worn_gear` switch is TC-WORN-WIRE's.
6. Characters. Keyed by the character name of decision 0038 (names stay
   on this computer); a wear made before the log names anyone goes to the
   unknown character `""` and is not moved later.
7. Slot choice for an item with more than one slot (rings, charms, a
   one-hand weapon of a dual wielder): an explicit slot wins (refused when
   the item cannot go there); else the slot the last item check of that
   character compared against, when that check's mod lines are the ones
   being filed (`note_compared`, kept in memory only); else a slot that
   already holds the same mod lines; else an empty slot; else the slot
   filed to longest ago. A one-hand weapon has Weapon 2 as a candidate
   only when the worn Weapon 2 (else the build's) holds a one-hand weapon
   (the dual-wield rule of decision 0032), or when the slot is named.
8. Baseline. `Baseline(store, character, build).equipped(slot)` answers
   from the worn item first and the PoB plan second; `source(slot)` says
   which ("worn", "plan" or None). A worn item comes back as a
   `model.Item` with no name whose text is rebuilt from the stored lines
   (explicit lines under an advanced `{ Modifier }` header, others with
   their `(tag)`), so the item parser gives back the same mod lines and
   stats; the evaluator needs no second code path.
9. The BUILD-LIVE checked list of decision 0045 stays memory-only (Q-26
   (b)); this file holds worn items only.

## Choices the package text left open (ruled by the builder)

- Rebuilt text instead of a second stats path. Alternatives: hand the
  evaluator stored stats directly. Why: evaluate.py and the PoB calc
  already take item text; one parse path keeps verdicts identical.
  Reverses if: a mod line shape fails to round-trip through the parser.
- Unknown character: no adoption of `""` wears by the first named
  character. Alternatives: merge them like the 0045 checked list. Why: a
  saved file outlives the session, and a merge could hand one
  character's gear to another. Reverses if: players file gear before the
  log names them and miss it.
- Slot ages by a per-character wear counter, not wall-clock time.
  Alternatives: timestamps. Why: deterministic, no clock in the file.
  Reverses if: the card needs to show when an item was filed.
- `remove(character, slot)` is offered for a player who takes an item
  off; nothing calls it yet. Reverses if: TC-WORN-WIRE has no use for it.

## Alternatives

- Off by default (Q-26 option): every player would have to find a switch
  before the compare works with no build; the file holds no name, no raw
  text and never leaves the PC. Rejected by ruling Q-26 (a).
- Memory only: a restart would lose every filed item, and one press per
  equipped item would be asked again after each start. Rejected.
- Persist the checked list too (Q-26 (b)): more item-derived data on disk
  for a list that rebuilds itself from presses. Rejected; it stays
  memory-only under decision 0045.
- Store the raw item text: simplest to rebuild, but it keeps names, notes
  and price notes. Rejected (F-070 acceptance: parsed mod lines only).

## Why

The item check today needs a PoB build to say anything about an item's
slot. A worn set filed by the player's own press lets it compare with no
build, and against what the player really wears when a build exists. A
bounded file of parsed lines, cleared with run history, is the smallest
record that survives a restart.

## Reverses if

The operator rules local item-derived files unwanted, or a stored
baseline is shown to leak names or paths.

## Amendment 2026-12-23 (wave 83 rulings 3, 4 and 13, package PARSE)

Decision:

1. The store keeps the item's printed numbers. An entry may carry
   "printed": the damage ranges (type, min, max), attacks per second,
   armour, evasion, energy shield, Spirit, flask recovery (life, mana,
   seconds) and quality. Numbers only, each 0 to 1,000,000, at most 12
   damage ranges, the damage type one of six fixed words. Item 2's list of
   what is never kept stands: no item name, raw text, requirements, item
   level or note.
2. All or nothing for damage: one bad range drops every range of that
   weapon, in the parser and in the store, so nobody adds up half a weapon.
3. An entry from before this amendment has no "printed" key and still
   loads; its numbers read as unknown until the player files the item again.
   The file schema stays 1: an older version ignores the new key.
4. The rebuilt text (item 8) prints the numbers as the game's own property
   lines, so item.parse() reads the same facts back. Path of Building gets
   that text too: with the calc on it now also sees the worn item's quality.
   A rare or unique is rebuilt with the fixed name line "Worn item" in front
   of its base. Without it Path of Building refused every worn rare and
   unique ("PoB did not recognise the item"), so a worn compare never had
   its numbers and TC-WORN-GAP (decision 0106) had none to rank. Proven
   live on the pinned Path of Building: DPS and EHP equal the copied text's.
5. "I wear this" shows on any gear check, also on one with nothing to
   compare against (no build loaded, plan ahead, slot unknown), and on
   flasks and charms, which are worn but never judged. It does not show on
   an unidentified item, a jewel, a waystone, or a price with no item check.
   It hides for an item the character cannot use yet from the moment the
   core sends the codes "later" and "not yet" (package B, same wave); this
   package alone still offers it there. The store itself refuses an
   unidentified item, whoever asks. The button then says "Saved as
   worn" or "Not saved. Try again." until the next press.
6. The plan's note under a worn compare (cardparts/worn.py) covers every
   verdict code of wave 83: unsure, later and unusable each add one line in
   words, and the worn compare keeps its own verdict and head.
7. Filing a hand item clears the other hand's item when the two can't be
   held together: a two-hander clears Weapon 2, an off-hand clears a
   two-hander, and a quiver stays only with a bow. A pair that needs a
   passive stays when the loaded build allocates it: Giant's Blood (a
   two-handed axe, mace or sword with anything but a quiver, spear or wand),
   Instruments of Power (staff and focus), Arcane Archery (bow and wand),
   Lord of the Wilds (talisman and a sceptre that is not unique). Such a
   wand or sceptre is then filed in Weapon 2, beside the worn bow or
   talisman. The rules and the node ids are read from the pinned Path of
   Building. A passive a unique grants, or one the build only plans, is not
   told apart. A cleared slot falls back to the build's planned item. A
   missing worn item is honest; one the player can't be holding is not.
8. The file may hold any JSON: a value of the wrong type is dropped at load
   and never stops the core.

Alternatives: store the DPS alone (the page could not say which part
differs, and a later rule may need the parts); store the raw property lines
(free text on disk); a second stats path beside the rebuilt text (item 8's
reason against it stands); the core sends a can_wear field (nobody ever set
the one the card read, so the button had never shown; the eval already
holds every fact the rule needs).

Why: worn gear is the only comparison a levelling player without a close
build gets, and a weapon's or armour's base numbers are most of its worth.

Reverses if: a stored number is shown to identify an item or a player, a
damage line shape is lost on the way through the store, or players file
items by mistake from cards with no comparison.

## Amendment 2026-12-24 (BUILD-NUMBERS-TRUTH)

Decision:

1. An entry also keeps: the state (corrupted, twice corrupted, mirrored,
   sanctified, unmodifiable), the number of rune sockets, the property lines
   "printed" does not hold (a granted skill, charm slots, critical hit
   chance, a catalyst's quality) and the lines the parser could not read (a
   ward value, a modifier with no number). This replaces the 2026-12-23
   amendment's "numbers only" for those lines: they are the item's own
   printed words, like its modifiers. Still never kept: the item's name, the
   raw text, requirements, item level and note.
2. The rebuilt text prints them, so the parser and Path of Building read the
   same item back. Without them a corrupted item was raised in quality, and
   a wand lost its skill, when compared with itself.
3. A field an entry lacks is unknown, never "none". A bad value, a modifier
   that did not fit, or as many unread lines as the parser takes leaves the
   field out. `Baseline.complete(slot)` is True only with all four; the
   "better in everything" answer and the armour tie need it. The schema
   stays 1.
4. The first card ever that meets an older entry says once: check each item
   you wear again and press "I wear this". The file remembers that it was
   said ("told"). It is not repeated.
5. Known limit: a unique that grants two skills keeps the last one.

Alternatives: drop older entries (the player loses their worn set without a
word); read a missing field as "none" (a firm answer from a guess); a Checks
row until every slot is filed again (nagging).

Why: an item can only be called no worse than another when both are known.

Reverses if: a kept line is shown to identify an item or a player, or a
kept line breaks the way back through the parser.

The stored base of a magic or white item is final: the rebuilt text marks its
one name line as the base alone, so no reader strips a word from it again
("Makeshift Crossbow" read back as "Crossbow" while web data was off). Only the
snapshot base list may still correct it.
