# 0030 - Player helpers: waystone check, search strings, zone notes

Date: 2026-11-17. Lane AREA-UTIL batch 5. Inputs: CLAUDE.md "Game ToS
floor", decisions 0003 (read policy), 0004 (theorycraft scope), 0009
(data license), 0014 (clipboard write on the player's click), research
0022 (loot filters) and 0023 (player value gaps), ROADMAP rows
UTIL-WAYSTONE, UTIL-SEARCHSTR, UX-ZONE-NOTES.

## Decision

1. UTIL-WAYSTONE. The existing item-check press (one clipboard read per
   manual press, decision 0003) also recognises a waystone (item class
   `Waystones` or a `Waystone` base) and flags its mods that are risky for
   the loaded Path of Building build. Rules are an AshLight-authored,
   data-driven table (`server/al/theorycraft/waystone.py` RULES: id,
   regex on the mod line, condition, label, short overlay word, search
   term). Conditions read only the build's PoB PlayerStat numbers
   (FireResist, ColdResist, LightningResist, ChaosResist, Life,
   EnergyShield): an element the build resists below 75% (chaos below 0%
   for poison), a pool that is at least half of life + energy shield, or
   always. A missing number is unknown and unknown is risky. The result
   rides the eval card (`eval.waystone`); the overlay shows "Risky for
   this build" plus short words within the 34-character card line; the
   dashboard says the full sentence. No new read, no new button.
2. UTIL-SEARCHSTR. The core builds stash / vendor search strings from the
   loaded build (resistances it still needs, life or energy shield,
   movement speed, its own gear bases) and a waystone "avoid" string from
   the same RULES, each at most 250 characters (the reported search box
   limit, unverified in game, research 0023), dropping whole terms, never
   cutting one. The dashboard shows them with a Copy button that writes
   the clipboard only on the player's click (decision 0014). AshLight
   never types into the game.
3. UX-ZONE-NOTES. One short AshLight-written note per campaign zone (Acts
   1-4 and Interludes), kept in a tracked data file written by us
   (`server/al/data/zone_notes.json`), keyed by act and zone name, with an
   act default so every campaign area id has a note. Shown in the
   dashboard act card on zone entry; no wiki or poe2db prose (decision
   0009). Notes are general guidance with a source and a check date
   each; superseded by the one guide file (Amendment 2026-11-19).

## Amendment 2026-11-17 (AREA-UTIL batch 6, research 0025)

- The rule table was checked against the snapshot's waystone mod pool:
  11 rules now (removed 5 that no waystone mod carries, added
  penetration, bleed, ailments, speed); `less_recovery` is risky always
  (the mod cuts life and energy shield recovery alike); a rule's `avoid`
  may hold several terms.
- The 250-character search limit is GGG's own since PoE2 0.5.0 (patch
  notes), no longer "reported".
- Three Act 2 zone-note names were corrected to the snapshot area names.

## Amendment 2026-11-19 (DATA-GUIDE-MERGE, F-122, OPEN-42)

- Point 3 is superseded: the zone notes were folded into the one guide
  file, `server/al/data/zone_guide.json` (decision 0043, amendment
  2026-11-19). Each campaign zone note became its guide entry's `layout`
  where that was empty; where the guide already had a layout tendency,
  the note was dropped. `server/al/zonenotes.py`,
  `server/al/data/zone_notes.json` and the snapshot key `zone_note` are
  gone; the dashboard and Play tab read the guide only.
- The sentence "Notes are general guidance and not yet checked in play"
  is replaced: every moved note carries its own source and check date
  (`src` / `checked`, F-097; `tools/provenance.py` lists them, and the
  re-verify list before the 1.0 launch names them). They are AshLight's
  general guidance, checked against the snapshot area names, not in play.
- The act defaults of the notes file are not carried: the guide's own act
  defaults (Acts 1-4, Interludes) stand, and Cruel acts get no default
  until the guide has an entry for them.

## Alternatives

- Waystone: a third-party mod list (poe2.re, Exile-UI): rejected, copied
  data and licence work for little gain; flagging every mod without the
  build: rejected, noise; a separate waystone hotkey: rejected, the
  existing press is enough (ZERO-CLICK).
- Search strings: typing the string into the game: forbidden (no input to
  the game). Auto-copy when the build loads: rejected, decision 0014 limits
  clipboard writes to the player's click.
- Zone notes: area-id keyed notes only: rejected for now, the ids of Acts
  3-4 and the Interludes are not seen live yet; names come from the same
  log line and the act default covers any id.

## Why

All three use inputs AshLight already has (the per-press item text, the
loaded build, the tailed area line) and add no read, no write into game
folders and no input to the game.

## Reverses if

GGG's overlay or tool rules change for item text or clipboard use; the
search box rejects these strings or its limit is not 250 characters (then
the cap changes, not the design); a zone note is found copied from a
licensed source (then it is rewritten); a real waystone shape is not
recognised (then the parser, not the rule table, changes).

## Amendment 2026-12-24 (UTIL-SEARCHSTR-TABLET)

- Decision: the build view adds two strings, precursor tablets and Trial
  relics, with the same 250-character limit and Copy button. A term is the
  words a short AshLight want list matches in the cached snapshot's own
  prefix / suffix lines for those bases (decision 0009 amendment of the
  same date); a want no mod carries gives no term, and with no snapshot
  there is no string. The bases are picked by item_class
  (`TowerAugmentation`, research 0065; `Relic`) and their own domain and
  tags.
- Not confirmed (decision 0117): the strings were not tried in game, and
  the `Relic` class name and the file's mod shape were not checked against
  a real download (tests use authored stand-ins). A wrong guess gives no
  string, never a made-up term; the snapshot log line
  `snapshot: endgame_mods: written (N tablet, M relic lines)` shows the
  counts.
- The row's BLOCKED reason LIVE-SEARCHSTR-FIX (research 0071) is not a gate
  here: the row was released into the loop on 2026-12-24.
- Alternatives: every mod line of the pool as a term - rejected: far over
  250 characters and the string would match every tablet; terms chosen
  from the build's numbers - rejected: tablet and relic rewards do not
  depend on the build, so none is claimed to.
- Reverses if: the box rejects the strings, the real pools come out empty
  (then the class names change), or players want other wants.
