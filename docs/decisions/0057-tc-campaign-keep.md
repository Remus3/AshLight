# 0057 - Keep-or-vendor levelling rules: own table, hot reloaded, used only with no build

Date: 2026-11-18. Source: package TC-CAMPAIGN-KEEP (wave 5); finding F-060
(docs/plan/02-findings.md, "CAMPAIGN-KEEP: keep-or-vendor verdict with no
build loaded"); ruling 0056-Q3 (own table first; decision 0078). Inputs:
decisions 0003 (one clipboard read per manual press), 0039 (campaign
hints, boots_speed_level default 16), 0042 (hot reload), 0045 (checked
items), TC-CARD-PARTS (the card part contract). F-097 later adds its
provenance test over the table; F-070 (worn-gear baseline, decision 0052)
replaces it where worn gear is known.

## Decision

1. Table. `server/al/data/level_rules.json` is AshLight's own levelling
   rule: level bands covering levels 1 to 100 with no gap or overlap,
   each with a count-of-N rule (`need`) and checks for life, each
   resistance (fire, cold, lightning, chaos; an "all Elemental" or a
   two-element mod counts for each element it names) and, from level 16,
   boots movement speed. A check is plain JSON data (`stats`: stat keys in
   theorycraft/weights.stat_key form, `min`, optional `slots` and `must`),
   read by `server/al/theorycraft/levelrules.py` and never evaluated as
   code. Every check carries `src` and `checked`. The thresholds are
   AshLight's own levelling judgement; nothing is copied from another
   tool, guide or site.
2. Hot reload. The table is a `hotreload.Watched` in the core registry
   (one stat per core tick). A file that fails the strict check (schema,
   level coverage, a missing src or checked, a non-number min) keeps the
   last good table and shows the Checks note "Levelling rules did not load
   (<reason>). The last good copy stays in use."; a removed file means no
   table and no keep part.
3. When. The card part `server/al/theorycraft/cardparts/keep.py`
   computes only when evaluate() says "no build loaded" (no build, an
   item with a gear slot) and the slot is one the table covers (weapons,
   off-hand, armour, jewellery, belt; not flasks or charms). A loaded
   build keeps the normal comparison and the part adds nothing.
4. Verdict. In the band of the player's level (the opted-in Client.txt
   tail), an item is Keep when it meets at least `need` of the checks
   counted for its slot and misses no `must` check (boots movement speed
   from level 16, the band start equal to campaign.DEFAULT_BOOTS_LEVEL);
   otherwise Vendor. No level read yet, or an unidentified item: no
   verdict, one note naming the missing input.
5. Words (design 0001 section 9, AshLight's own). Word `Keep` with the
   upgrade edge, or `Vendor` with the note edge (never colour alone: the
   word changes with it). Overlay head `<word> - <k> of <n> met at level
   <lv>`; a Vendor caused by a missed `must` check reads `Vendor - no
   <label> at level <lv>` instead (`Vendor - no <label>` where the level
   would pass the limit), so a count never reads like a pass; every head
   at most 34 characters (rule 6). Dashboard notes `Worth keeping:
   it meets <k> of <n> levelling thresholds for level <lv>.`, `Vendor: it
   meets <k> of <n> levelling thresholds for level <lv>, and <need>
   is|are needed.` or `Vendor: it lacks <label> <min>+, which this
   levelling rule needs at level <lv>.`, then `Thresholds met: <label>
   <min>+, ...` when any is met; `Keep or vendor needs your character
   level from Client.txt.` and `Keep or vendor needs the item identified
   first.` when it cannot answer. The part sets `answers`, so the overlay
   keeps the item card (merged with a same-press price line) instead of
   the price card alone.

## Choices the package text left open (ruled by the builder)

- Line 3 and the dashboard sentence. The package notes say the part sets
  line and sentence, but the card part contract (cardparts WORD_KEYS)
  lets a part change only notes, word, tone, head and answers, and the
  package edits no shared file. Ruled: the head carries the verdict and
  count, the notes carry the sentence and the thresholds met; line 3 stays
  `Paste a build on the dashboard` and the sentence stays the no-build
  next step. Alternatives: edit cardparts/__init__.py to allow line and
  sentence (outside this package's files); stop and wait (the plan says
  decide). Reverses if: a later package widens WORD_KEYS, then line 3 can
  list the thresholds met.
- Owed (design review TCK-2): line 3 `Levelling rule, no build` is owed
  when a later package widens cardparts WORD_KEYS.
- Edges. Keep takes the upgrade edge, Vendor the note edge (not
  downgrade: nothing was compared). Alternatives: note for both;
  downgrade for Vendor. Reverses if: the design reviewer rules otherwise.
- Boots speed is a `must` check. Alternatives: one count among the rest.
  Why: it matches the campaign hint "Boots: no speed" from level 16, so
  the two never disagree. Reverses if: levelling play shows it too strict.
- Level bands only, no act key. F-060 mentions acts; the package goal
  names level bands only, and the level is the fact the log gives on
  every level-up. Reverses if: bands misfire for players far over or
  under the zone level.

## Alternatives

- Use the default stat weights with no build (score only): no threshold,
  no level, no keep or vendor answer.
- Import a community levelling table: licence and copy risk (0056-Q3
  rules own table first).
- Evaluate expressions in the table: barred (JSON conditions, never run
  as code).

## Why

A levelling player without a PoB build gets a one-press keep or vendor
answer from the item-check key they already use, labelled a levelling
rule and naming the thresholds met, with no new read, no new press and
nothing sent anywhere. The table is tunable live (hot reload) and a bad
edit cannot break the card.

## Reverses if

The thresholds misfire in levelling play, a licence objection to a fact
source appears, or the worn-gear baseline (F-070) makes the table unused.

## Amendment 2026-12-24 (wave 83 rulings 1, 4 and 13, package LEVEL-RULES)

Problem: the table held only life, resistances and boots speed, so with
nothing to compare against 373 of the 401 cached unique texts and every
weapon read `Vendor` at level 21.

Decision (it replaces items 3 to 5 above where they differ):

1. When. The part answers for the errors `no build loaded`, `plan ahead`
   and `slot unknown`, also with a build loaded whose plan is too far
   ahead. The item class picks the check family, never the character class.
2. Keep by presence. Any roll of a listed line, whatever the level:
   - wand, staff, focus: spell skill levels, spell damage, elemental damage,
     "Gain % of Damage as Extra", cast speed;
   - sceptre: Spirit, minion skill levels, ally or minion lines;
   - attack weapons and quivers: melee, projectile, attack or trap skill
     levels, added damage, % physical damage, attack speed;
   - amulet: any skill level line, Spirit, or the level bands.
   The base type's own implicit line never counts here: every drop of that
   base has it, so a white quiver would always read `Keep`.
3. Keep by threshold. Armour, belts, rings, shields and amulets use the level
   bands unchanged (same numbers, same count, boots speed still a `must`).
4. Vendor only when all hold: helmet, body armour, gloves, boots or belt;
   normal, magic or rare; identified; level known; no band check met; no
   `notable` line (skill levels, a granted skill, Spirit, energy shield, move speed, added
   damage, attack or cast speed, other damage, critical hits, minion lines);
   and no line the parser could not read. The slots and rarities are
   constants in levelrules.py, so an edited table cannot widen them.
5. Everything else is `Can't tell` with its reason: a count below `need`,
   boots that meet the count but lack move speed, a notable line, an unread
   line, or no line of the class's family.
6. A unique is `Can't tell` at any level. Unidentified is `Can't tell`.
   Jewels, flasks and charms are in no family, so the part is silent. It is
   also silent for an item the character cannot use yet (level, "(unmet)",
   the game's own line); evaluate() answers those with "Not yet".
7. An attack weapon's printed DPS (midpoints of the printed ranges times
   attacks per second, only when all of it parses) is one dashboard note. It
   changes no answer.
8. Table schema 2: `families` and `notable` join the bands. Words and tones
   come from text/itemcheck.py.

Choices left open by the rulings (ruled by the builder):

- Other damage, critical hits, minion lines and a granted skill stop Vendor too. The ruling's
  list names added damage only, its record line says "no offence". The wider
  reading costs a look, the narrower one an item.
- Trap skill levels count on attack weapons (trap weapons roll nothing else
  of that kind).
- Shields and bucklers use the bands (ruling 1 names no check for them) and
  never read Vendor.

Measured on CONSTRUCTED items made from the cached Path of Building v0.26.0
data, 60 per class, rarity and level (1, 10, 21, 40 and 60). These are not
drop rates: every cached spawn weight is 0 or 1 (repoe-fork's export too), so
the data says which affixes an item can roll, never how often, and it holds
no rate for rarities or bases. tools/level_rules_share.py repeats the "now"
side under two tier assumptions (every tier alike; half the weight per tier
up), which differ by 10 points or less over all levels;
tests/test_level_rules_share.py guards the shares.

- 401 uniques, level 21: Vendor 373, Keep 28; now Can't tell 401.
- Weapons, foci and quivers, normal / magic / rare: Vendor 100, 100 and 98
  percent; now Can't tell 100 / 37 / 3 percent, Keep 0 / 63 / 97 percent.
- Armour and belts, Vendor: normal 100, magic 88, rare 67 percent; now 95, 54
  and 16 percent. Keep is unchanged at 0, 12 and 33 percent.

Known limits: a rare weapon nearly always reads `Keep`, because one of its
four to six lines is on the list and any roll counts. A rare armour piece
past level 20 reads `Can't tell` about 7 times in 10. White armour reads
`Vendor` even at level 1, where any base beats an empty slot.

Alternatives: a profile from the character class (a guess); numeric weapon
thresholds (false precision, no data on what levels need); no Vendor at all
(loses the fast, usual answer); count implicit lines (white quivers always
Keep).

Why: a wrong Vendor costs the item, a Can't tell costs a look.

Reverses if: Can't tell dominates armour checks in play, a Vendor proves
wrong in play, or Keep on rare weapons proves too common to mean anything
(then a level-based floor per line).
