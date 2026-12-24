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

## Amendment 2026-12-24 (wave 83 rulings 1, 4, 13 and 14, package
LEVEL-RULES)

Problem: the table held only life, resistances and boots speed, so with
nothing to compare against 373 of the 401 cached unique texts and every
weapon read `Vendor` at level 21.

Decision (it replaces items 3 to 5 above where they differ):

1. When. The part answers for the errors `no build loaded`, `plan ahead`
   and `slot unknown`, also with a build loaded whose plan is too far
   ahead. The item class picks the check family, never the character class.
2. Keep by strong lines: weapons, foci and quivers. A listed line is strong
   when its value reaches the minimum of the level band; a magic item needs
   1, a rare item 2. Distinct stat keys count (fire and cold added damage are
   two), and the base type's own implicit line never does. The lines are
   spell skill levels, spell damage, elemental damage, "Gain % of Damage as
   Extra" and cast speed (wand, staff, focus); skill levels, added damage,
   attack speed (attack weapons, quivers) and % physical damage (attack
   weapons). The head names the line highest over its minimum.
3. Keep by presence: any roll of a listed line keeps a sceptre (Spirit, minion
   skill levels, ally or minion lines) or an amulet (skill levels, Spirit).
4. Keep by the level bands: armour, belts, rings, shields, amulets and foci.
   Life, resistances and boots speed keep their numbers; flat energy shield
   is a new check, 18 / 25 / 36 / 42. All resistances added up (a two-element
   line twice, "all Elemental" three times) reaching 16 / 24 / 36 / 50 meet
   the count alone; boots speed stays a `must`.
5. Vendor only when all hold: helmet, body armour, gloves, boots or belt;
   normal, magic or rare; identified; level known; no band check met; no
   `notable` line (skill levels, a granted skill, Spirit, energy shield, move
   speed, added damage, attack or cast speed, other damage, critical hits,
   minion lines); and no line the parser could not read. A white item also
   needs level 16 or more, and never reads Vendor when it is Exceptional,
   Superior or has quality. The slots, rarities and white rule are constants
   in levelrules.py, so an edited table cannot widen them.
6. Everything else is `Can't tell` with its reason: low rolls, one strong
   line on a rare item, a plain base, a base bonus, a count below `need`,
   boots that meet the count but lack move speed, a notable line, an unread
   line, or no line of the class's family.
7. A unique is `Can't tell` at any level. Unidentified is `Can't tell`.
   Jewels, flasks and charms are in no family, so the part is silent. It is
   also silent for an item the character cannot use yet (level, "(unmet)",
   the game's own line); evaluate() answers those with "Not yet".
8. An attack weapon's printed DPS (midpoints of the printed ranges times
   attacks per second, only when all of it parses) is one dashboard note. It
   changes no answer.
9. Table schema 3: a family check may carry `min`, one number per band, and
   its family `need`; without `min` it is a presence check. A strong line
   needs the level, so an unknown level reads "level unknown" there too.

10. No minimum exceeds the best roll of any class in its family at any level
   where the line can roll (adjudicated; it may move one further than a tier).
   So a best possible roll never reads "low rolls". The cap is per check: a
   top roll of a weaker element can still read low.
11. "Low rolls" needs a counted line on the item (a listed line, a band line
   or a resistance); otherwise the answer is "no key lines".
12. A family with armour or belt classes must use the bands: such a table is
   refused, and the answer gives no Vendor without bands and a level.

Minimums, bands 1-15 / 16-32 / 33-52 / 53+. Each is the low roll of the best
tier whose level is at most 8 / 16 / 33 / 46, re-read by the builder from the
pinned Path of Building v0.26.0 src/Data/ModItem.lua on 2026-12-24:

- more spell damage: wand 23 / 27 / 32 / 37, staff 37 / 44 / 51 / 58;
- increased spell or elemental damage: wand 35 / 45 / 55 / 65, staff 69 / 89 /
  109 / 129 (rows of the data that no longer roll, for older items);
- gain as extra: wand 13 / 16 / 19 / 22, staff 26 / 31 / 37 / 43;
- cast speed: wand 9 / 13 / 16 / 19, staff 14 / 19 / 24 / 29;
- attack weapons: physical damage 49 / 65 / 85 / 110, attack speed 5 / 8 /
  14 / 17, added damage 3.5 / 8 / 12 / 18, skill levels 1 / 1 / 1 / 2;
- wand and staff skill levels 1 / 1 / 2 / 2;
- focus and quiver, moved one tier down in the last three bands because their
  measured Keep shares were under the target: focus more spell damage 10 /
  10 / 13 / 16, increased 35 / 35 / 45 / 55, extra 13 / 13 / 16 / 19, cast
  speed 9 / 9 / 13 / 16; quiver added damage 3.5 / 5 / 8 / 12, attack speed
  5 / 5 / 5 / 8; both skill levels 1 in every band.

Item 10 lowered nine rows: wand and staff more spell damage, physical damage
and added damage in the first band, and attack speed and skill levels.
tools/level_rules_share.py caps() recomputes the caps from the pinned data.

Where the ruled number is a rounding and the data differs: added damage is
one row for all elements (one-hand 4.5-7 / 8-10.5 / 11-18.5 / 14-28 by
element, two-hand up to 37 in the last band); bows, crossbows and traps have
no attack speed tier over 17 to 19; skill levels first roll on attack weapons
late in the second band (one-hand 1 then 2, two-hand and crossbow 2 then 3);
"all Spell Skills" on a wand is 1 / 1 / 1 / 2, one school on a staff 1 /
1 / 2 / 3; quiver levels are 1 in every band.

Choices left open by the rulings (ruled by the builder):

- Other damage, critical hits, minion lines and a granted skill stop Vendor too. The ruling's
  list names added damage only, its record line says "no offence". The wider
  reading costs a look, the narrower one an item.
- Trap skill levels count on attack weapons (trap weapons roll nothing else
  of that kind).
- Shields and bucklers use the bands (ruling 1 names no check for them) and
  never read Vendor.
- A chaos two-element resistance line counts twice in the combined sum, like
  the other two-element lines.
- An unread line on a weapon with no listed line reads "unread line".
- Three notes of ruling 14 are shorter than its wording (best line under its
  minimum, base bonus, and "average" for added damage): Play shows 2 rows of
  36 and cut the ruled sentences before their number (design review).

Measured on CONSTRUCTED items made from the cached Path of Building v0.26.0
data, 150 per class, rarity and level (21 and 40). These are not
drop rates: every cached spawn weight is 0 or 1 (repoe-fork's export too), so
the data says which affixes an item can roll, never how often, and it holds
no rate for rarities or bases. tools/level_rules_share.py repeats the "now"
side under two tier assumptions (every tier alike; half the weight per tier
up); tests/test_level_rules_share.py guards the shares.

- 401 uniques, level 21: before Vendor 373, Keep 28; now Can't tell 401.
- Weapons, foci and quivers before: Vendor 98 to 100 percent; now never.
- Rare Keep, flat tiers / low tiers: attack weapons and quivers 25 / 11,
  wands, staves and foci 26 / 20, armour 13 / 7, belts 3 / 2, rings 32 / 22,
  shields 20 / 14 percent.
- Rare armour now: Can't tell 71, Keep 13, Vendor 16 percent (belts 73 / 3 /
  24). White: Vendor 96 percent on armour and 91 on belts from level 16 (the
  rest have a base line that counts), 0 below.

Outside the ruling's targets: some rare one-hand weapons and bows (Keep 18-19,
target 20-65); rare armour and belts (Keep 35-55, Can't tell
35-60) and magic armour and belts (Keep 10-35; measured 0 to 2, since two
thresholds are needed and a magic item has at most two lines). Moving every
band minimum one tier down gives rare armour Keep 30, Can't tell 61 and belts
Keep 19: still short, and two lowest-tier resistances would then keep an
item at level 32. The band minimums therefore stay.

Known limits: a rare sceptre always reads `Keep`; a white ring can read `Keep`
from its base resistance; rare armour past level 15 reads `Can't tell` about
7 times in 10, and its note names what was met or the nearest line.

Alternatives: a profile from the character class (a guess); any roll keeps a
weapon (rare weapons read Keep 94 to 97 percent); three strong lines on a
rare; Vendor for one met threshold or a shorter blocker list (risks a wrong
Vendor); no Vendor at all (loses the fast, usual answer); count implicit
lines (white quivers always Keep).

Why: a wrong Vendor costs the item, a Can't tell costs a look, and a Keep on
everything says nothing.

Reverses if: a "low rolls" or "1 good line" weapon proves a clear upgrade
again and again, or real rare weapons read Keep over 70 percent (then the
next tier's minimums); real rare armour reads Can't tell over 60 percent in
play (then which single line is enough, never a wider Vendor); a Vendor
proves wrong in play; items kept for combined resistances are plainly weak; a
Path of Building pin move changes the tiers; or the operator or a licence
holder objects to numbers derived from them.
