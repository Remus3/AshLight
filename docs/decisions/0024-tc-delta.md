# 0024 - TC-DELTA: PoB-backed item deltas and per-mod weights

Date: 2026-11-17. Trigger: ROADMAP row TC-DELTA (decision 0004 phase 2).

Renumbered from 0022 to 0024 on 2026-11-17: 0022 collided with
0022-tc-bridge (kept, earlier commit); 0023 is taken on main and on lane
branches, so 0024 is the next number free on every branch.
Ruled by the build lane itself (CLAUDE.md FLEET item 1).

## Decision

`server/al/theorycraft/delta.py` computes, from an optional calc callable
`calc(build, swaps) -> {"dps", "ehp"}` (swaps: PoB slot name -> item text):
- the DPS and EHP change of the build with the checked item in each slot it
  fits (old, new, delta, percent), and a blended score: 0.5 x DPS percent +
  0.5 x EHP percent (`DEFAULT_BLEND`); verdict upgrade / downgrade outside
  +-1 percent (`SIDEGRADE_PCT`), else sidegrade;
- per-mod weights from PoB deltas: each stat key on the checked or the
  equipped item is probed by appending one line with every number set to 10
  to a carrier item in the slot (the equipped item, else the checked item);
  the weight is the blended percent change per point. At most 24 probes per
  slot (`MAX_PROBES`); flag mods (no number) stay uncounted.

`theorycraft.evaluate(..., calc=)` uses these in place of the hand weights
when a calc is given and answers; the result carries `calc` {source "pob" |
"weights", notice null | "off" | "failed"} and `mod_weights`. With no calc
(component off) or a calc that raises / times out / answers junk, the
TC-EVAL stat-weight result stands unchanged and the card says why: the
dashboard's Item check card shows one line ("Scored with your stat weights.
DPS and EHP need the optional Path of Building calc, which is off." or "...
did not answer ..."); with PoB the line reads the DPS and EHP change and
the overlay card's third line becomes "DPS +x%, EHP +y%".

`LastEval` reads a calc provider at run time (`Core.tc_calc`, None today),
so a build or weights change re-runs the deltas with no click (ZERO-CLICK).
The TC-UPGRADE doc gains `weights` {source "pob" | "hand", top: up to 6
positive per-mod weights of the compared stats}.

## Rulings

- R1 TC-BRIDGE has not landed, so there is no real calc yet. ACCEPT "delta
  tests on fixtures" is met with a deterministic fake calc on the TC-EVAL
  fixture build and items (`tests/test_tc_delta.py`); the core's provider
  returns None, so every card shows the "off" notice until TC-BRIDGE sets
  `Core.tc_calc`. Alternatives: (b) wait for TC-BRIDGE - rejected: the
  engine, fallback and wiring are independent of the process transport;
  (c) build the bridge here - rejected: out of row scope and this machine
  has no compiler for LuaJIT (TC-PIN). Reverses if: TC-BRIDGE needs a
  different calc contract (then delta.outputs adapts).
- R2 Output keys are the neutral "dps" / "ehp"; the bridge client maps
  PoB's own output names (e.g. a combined DPS and total EHP figure) to
  them, so PoB name drift stays in one place (TC-DRIFT). Reverses if: never
  (informational).
- R3 Blend 50/50 and a 1 percent sidegrade band are fixed constants, not in
  the weights file. Alternatives: a user-editable blend in weights.json -
  deferred: adding keys changes the weights schema and the dashboard editor
  for a choice no user has asked for. Reverses if: a user or the operator
  asks for an offence / defence lean.
- R4 Mod weights reach TC-UPGRADE as data on the upgrade doc only; the
  trade URL stays base + rarity because stat filters need permitted trade
  stat ids (TC-UPGRADE-STATS, decision 0017). Reverses if: TC-UPGRADE-STATS
  finds a source (then the top weights become weighted stat filters).
- R5 Probes are not cached across presses: one press costs 1 + per slot
  (1 + 1 + probed keys) calc calls. Reverses if: the real bridge makes a
  press feel slow (then cache per build revision, slot and carrier).
  REVERSED 2026-11-17 (MATH-WEIGHTS): probes are cached per build XML,
  slot, carrier and blend (theorycraft/pobweights.py, in memory, LRU 64),
  taken before the real bridge was measured, because each probe is one full
  PoB calculation; the cache also lets a calc outage score with this
  build's PoB weights (calc.source "pob_cached"). Values stay PoB's own.
- R6 (2026-11-17, AUDIT-TC-WIRE) R1's provider is now real:
  theorycraft/calcwire.py maps PoB outputs (R2) and the core enables it
  only with local config "tc_calc": true and the component installed.
  Alternatives: always on when installed - rejected: the opt-in already
  exists for setup and a slow first press should be a choice. Reverses if:
  the operator rules the calc on whenever installed.

- R7 (2026-11-17, MATH-PERF) Budget on the real bridge (decision 0028):
  first item check within 60 s (measured 12.4 s), warm check 30 s (3.6
  to 5.5 s), repeat check 10 s (1.3 s), bridge cold start 30 s (1.2 s),
  build load / reload 5 s (0.4 / 0.3 s), luajit.exe peak working set
  768 MB (511 MB with the bridge.lua GC ceiling). Enforced by
  tests/test_math_perf.py and tests/test_math_e2e_live.py. Reverses if:
  a re-measure after a pin move or on the target machine says otherwise.
  R7 amendment 2026-11-18 (RUN-BUDGET-TESTS-LIVE, research 0048 B16):
  the time ceilings tighten to about 2.5 times the 2026-11-17 values:
  cold start 5 s, load 1.5 s, reload 1 s, set item 0.5 s, all probes of
  a first check 30 s and of a warm check 12 s, repeat check 4 s; the
  768 MB peak stays (B17). tests/tc_live_util.py BUDGET holds them. It
  tightens only; nothing above is reversed.
  R7 amendment 2026-12-17 (TC-LOAD-BUDGET-V0-26, adjudicator ruling):
  PoB v0.26.0 ships its ModCache for passive tree 1_0. The reference
  build uses tree 0_5, so its first load in a calc process parses 429
  uncached stat lines (20 on v0.25.0), once per calc process and tree
  version, inside PoB. Medians of 10 interleaved runs at 53-100% CPU: a
  first 0_5 load takes 2.17 s on v0.26.0 (max 2.98 s) against 0.88 s on
  v0.25.0; a cached-tree load takes 0.89 s on v0.26.0 (max 1.32 s);
  start+load is 5.37 s against 5.36 s. The single 1.5 s first-load
  ceiling splits into load_build_uncached_s = 3.5 (the reference's first
  load) and load_build_cached_s = 1.5 (a first load on a tree the pin
  caches, tested with the reference XML's tree version swapped to 1_0,
  not a real 1.0 build). Reload 1.0 s, cold start 5.0 s and set_item 0.5
  s are unchanged. No quiet-machine measurement exists for v0.26.0; the
  estimates are about 1.0 s uncached and about 0.4 s cached (0.41 s was
  measured quiet on v0.25.0, tree 0_5, decision 0028). Both ceilings are
  set against the contended maxima, because the gate runs under load,
  and a ceiling is never set below 1.1 times the highest contended
  sample of those 10 runs (3.3 s uncached, 1.45 s cached). An earlier
  4-sample series on v0.26.0 at 90-100% CPU read 2.38, 3.23, 4.32 and
  4.59 s for the first 0_5 load, so a saturated machine can pass the
  uncached ceiling. Reverses if: a later pin ships a ModCache for the
  build's tree (collapse to one 1.5 s ceiling once 10 interleaved
  contended samples all load at or under 1.5 s); the reload median or
  either first-load case breaches in a way load does not explain (then a
  regression row and a bisect); or the operator rules that a first-use
  warm-up is wanted.

## Reverses if

See R1-R5, R7 and the 2026-11-19 amendment.

## Amendment 2026-11-19 (TC-PRESS-STAGED-LIVE, F-059)

Decision: the item check is published in stages. The press answers at
once with the stat-weight card (evaluate.stages() stage "weights": no calc
call; this build's cached PoB weights score it when every slot has some);
POST /api/eval returns that first stage. Path of Building's DPS / EHP
change (stage "pob") and then its per-mod rows (stage "mods") follow from
one daemon worker per core (theorycraft/live.py LastEval), each an update
of the same card that keeps the press time (state.set_eval keep_time; the
card id moves, its `at` does not), so the overlay does not show the card
again. While a stage is pending the card part cardparts/stage.py adds the
dashboard note "Path of Building numbers are coming."; the last stage
drops it. The stage part owns the pending calc sentence until a state.py
pending key exists: a pending card scored with this build's cached PoB
weights (source "pob_cached", no notice) says those numbers are coming,
not that the calc is off (cardparts WORD_KEYS gains "calc"). One press in flight: a press generation counter, bumped by
every press, every re-score (rerun) and Core.close(), cancels the older
press's pending stages at the next stage boundary (its generator is
closed, so no further calc call) and a stale stage is never published.
A calc error still ends on the weights card with the "failed" /
"implausible" notice (the stages() contract); an unexpected error in a
later stage republishes the last card without the pending note. Core.close()
stops the worker and joins it. A LastEval built without `staged` (tests,
direct callers) runs every stage inline and publishes the last one, as
before.

Alternatives: (a) one synchronous press, as before - rejected: a first
press on the real bridge took 12.4 s (R7) before the card showed anything;
(b) a worker per press - rejected: two presses would race the one shared
calc process and could publish out of order; (c) cancelling inside a
stage (between probes) - not done: stage "mods" is all-or-nothing in
evaluate.py, so cancellation waits for the stage boundary.

Why: the key press must answer within budget B15 (first card under 0.5 s)
with what is already known, and fill in by itself (ZERO-CLICK: same one
press; the card fills in by itself).

Reverses if: the staged updates make the overlay card flicker or re-show
in play, a stage boundary is too coarse to cancel a stale press in time,
or the calc gets fast enough that the first press is under budget whole.

## Amendment 2026-12-23 (ITEM-PROFILE, ruling 5 of wave 83)

Decision: weight profile from main-skill tags. With the calc off the
default weights are fitted to the build's main skill
(`theorycraft/profile.py`). The basis comes only from the gem tags of the
first enabled active gem in the build's main skill group
(mainSocketGroup) that is not a utility gem, read from the cached repoe-fork gems snapshot (decision
0009), found by PoB's gem id, then its skill id, then its name. Never from
the class, the ascendancy or the weapon.

Refinement of ruling 5 (review, 2026-12-24): a buff, a curse or a move that
does not hit never decides. Barrage carries the buff and spell tags and no
attack tag, so first in a bow's main group it zeroed attack speed and added
damage; Blink, Arctic Armour, Despair and Temporal Chains did the same. The
next enabled active gem is looked at instead; when none is left the answer
is `no_kind` and the defaults stay. A move with the attack tag or an element
(Leap Slam) hits, so it still decides. So does an attack that also buffs
(Toxic Domain, Staggering Palm, Walking Calamity), unless it is persistent
or a warcry (the heralds, Ancestral Cry). A minion gem is never passed over,
a minion buff or curse (Raging Spirits, Bone Offering) included: a later
spell in the group must not weigh a minion build for casting, and no basis
is only "unsure" where a wrong one is a firm verdict. Read over the whole
gem table. Cost: a build whose damage comes from a passed-over gem (a
herald, or a spell the export tags as a buff, such as Mana Tempest) keeps
the defaults or takes the next gem's basis.

- `spell`: attack speed, accuracy, physical and added weapon damage and
  the attack-only lines weigh 0; levels and increased damage of an element
  the gem is not tagged with weigh 0 (elemental damage too when the gem
  has another element only).
- `attack`: cast speed, spell damage, spell levels and the spell-only lines
  weigh 0. Increased damage of an element the gem is not tagged with gets
  no row: added damage may carry it, so it is unread, not worthless.
- Both: melee or projectile skill levels weigh 0 unless the gem has that
  tag (Spark has the projectile tag, and PoB gives it those levels).
- No basis, today's defaults unchanged: no build, no snapshot, no or a
  disabled main group, a gem the snapshot does not name (it is never
  skipped for a later gem), only utility gems, a name whose gems differ in tags, both tags,
  neither tag (minion, meta and buff gems), or a minion tag.
- The player's rows always win: a changed, added or removed row is never
  touched. An edit back to exactly the default value is not stored
  (F-134), so it does not count as an edit.
- The result names its basis as data (basis, skill, elements, tags, why);
  the card words are itemcheck.py's.

The new rows apply only with a basis. In the plain defaults they stay
absent, so ruling 12 answers "unsure" for them instead of a guess about an
unknown skill. A row at 0 was judged; a missing row was not:
`profile.unread_offence` names the second kind.

Sizes. The existing default sizes stay: they are AshLight's judgement
(decision 0004 phase 1), never measured, and this ruling does not re-size
them. Each new row is an existing row's size times the ratio Path of
Building v0.26.0 measured between the two lines (percent DPS per point,
`delta.mod_weights`, 2026-12-23), where one was measured; sizes by analogy or
judgement say so. 10 sizing builds gave 16 build and slot pairs: 9 stage
builds from 4 Kindler templates on tree 1_0, plus the public reference export. 4 held-out builds
were run (Fireball, Contagion, Gas Arrow, Rolling Slam; all from the same
templates, 3 with the main gem swapped). An 11th sizing build (level 70 Earthquake) and 5
more held-out ones were planned and not run. "PoB alone" means the wording is
in the pinned ModItem.lua and not in the cached repoe-fork
stat_translations; every other wording is in both.

- `#% more Spell Damage` 2: PoB alone. 1.0 to 2.2 times increased Spell
  Damage, median 2.0; it
  grows with the build's other increases.
- `+# to Level of all Fire Spell Skills` 15, `+# to Level of all Cold
  Spell Skills` 15, `+# to Level of all Lightning Spell Skills` 15, `+# to
  Level of all Chaos Spell Skills` 15, `+# to Level of all Physical Spell
  Skills` 15: measured equal to all Spell Skills (ratio 1.0) for lightning
  (3 builds), fire and chaos (one held-out build each). Cold and physical
  were not measured: no cold or physical spell was run. Theirs is by analogy.
- `#% increased Fire Damage` 1, `#% increased Cold Damage` 1, `#%
  increased Lightning Damage` 1, `#% increased Chaos Damage` 1: for a
  matching spell, lightning 0.96 to 1.0 times increased Spell Damage, fire
  0.94 and chaos 1.0 (one held-out build each). Cold was not measured for a
  cold spell; its size is by analogy.
- `#% increased Critical Hit Chance for Spells` 0.5, `#% increased
  Critical Spell Damage Bonus` 0.5: equal to the general critical lines
  for a spell (ratio 1.0).
- `Adds # to # Fire damage to Attacks` 1, `Adds # to # Cold damage to
  Attacks` 1, `Adds # to # Lightning damage to Attacks` 1, `Adds # to #
  Physical Damage to Attacks` 1.5: equal to the plain added lines for the
  elements (ratio 1.0) and on a ring for physical. In the weapon slot, where
  the plain line is local, physical is 0.27 (the level 90 reference bow) to
  0.84, so 1.5 is too much there.
- `Gain #% of Damage as Extra Fire Damage` 1, `Gain #% of Damage as
  Extra Cold Damage` 1, `Gain #% of Damage as Extra Lightning Damage`
  1, `Gain #% of Damage as Extra Chaos Damage` 2, `Gain #% of Damage as
  Extra Physical Damage` 0.5: medians over the sizing spells, times
  increased Spell Damage: fire 1.0 (0.86 to 1.46), cold 1.04 (1.0 to 1.51),
  lightning 1.85 (0.96 to 2.1), chaos 2.0 (1.71 to 2.91), physical 0.5 (0.43
  to 0.73). One size for the three elements undersells lightning; that, and
  using the spell sizes for attacks too, is a judgement (for an attack fire
  is 1.1 to 11 times increased Attack Damage, median 1.9 over the sizing
  builds). 1.5, 3 and 0.75 were tried and agreed less often. The held-out
  results were in view when 1 was chosen, so they influenced that one choice
  and are not independent evidence for it; the sizing builds alone also
  favour 1.

Agreement with PoB's order, over all pairs of offence lines at a typical
roll (the median of PoB's ModItem tiers) whose PoB effect differs by more
than half a percent DPS; equal hand weights count half. Pairs are in-sample
unless marked held out.

- spell, all pairs: 65% before, 81% after; held out 61% and 85%.
- spell, only lines PoB says help: 53% and 72%;
  held out 50% and 78%.
- attack, all pairs: 63% before, 85% after; held out 64% and 86%.
- attack, only lines PoB says help: 61% and 71%;
  held out 62% and 74%.
- minion (no basis, unchanged): 34% and 50%.
- Worse: the level 15 mace on the helpful lines falls (68% to 60%), because
  flat added damage on a starter weapon outweighs everything there.

Evidence: `tests/tc_profile_evidence.py agree` prints these figures and the
ones per build from the committed table of PoB's numbers
(`tests/fixtures/tc_profile/pob_weights.json`: percent DPS per point and
the typical rolls, no build). `measure` runs PoB again; the reference build
is a player's public export and is not committed.

Offence lines (`profile.is_offence`; review, 2026-12-24). An unread offence
line blocks a firm verdict, so a missed one gives a false verdict and an
extra one a needless "unsure". The rule was read against all 3017 item
wordings of the cached modifier data and the pinned ModItem.lua: 1139
count (908 before the review). `tests/tc_profile_evidence.py lines` lists
every wording that does not count, those holding an offence word first.
Exposure, broken armour (Break Armour, Armour Break Duration), Cooldown
Recovery Rate and uses, and "Warcries Empower additional Attacks" count: they
raise damage directly, some only for some skills. Out on purpose:

- damage taken, prevented, avoided or reflected, damage reduction, armour
  against elements, block chance, critical hits against the character; a
  line that only uses one of these as its condition or scale ("per #% Chance
  to Block Attack Damage", "if you've Blocked Recently") does count;
- leech and recovery amounts ("Damage while Leeching" does count);
- ailments on the character;
- arrow, bolt and projectile speed, warcry, weapon swap, mark, mine
  detonation and totem placement speed;
- indirect lines: area of effect, stun, freeze and other build-up, maim,
  daze, blind, charges, Rage, Onslaught, Unholy Might and other buffs, meta
  skill energy, attributes, costs, skill, curse and
  totem durations, minion and totem limits, triggered and granted skills;
- keystones and one-off unique effects that name no stat (Resolute Technique,
  Projectiles Split); ruling 12 already reads a unique as unsure;
- the first game's "Socketed Gems are Supported by" lines, which are in the
  export and not in this game.

Limits: the minion builds keep today's defaults and agree badly (no minion
row exists). Sizes are one number per line, while PoB's depend on the build
(levels 20 to 34 percent, added damage falls with weapon strength), and
gems were at level 20 in low-level templates. Attack critical and "with
Attacks" damage lines have no row for an attack build, so ruling 12 reads
them as unread. The bow audit case (Crude against Obliterator) is unchanged
by this: base damage is not a mod (ruling 3).

Reverses if: the main group is often a utility skill, the export drops or
renames the tags, or the agreement below falls under the plain defaults'
after a pin move.

## Amendment 2026-12-24 (ITEM-JUDGE, wave 83 rulings 2, 3, 4, 12 and 13)

Decision: no item verdict that is wrong, or that a line or base number the
check does not score could reverse. `theorycraft/evaluate.py` decides in
this order; the first that applies gives the answer.

1. Unidentified: error "unidentified", no comparison, points or rows.
2. A jewel, flask or charm: error "not judged", with the calc on too (DPS
   and EHP do not move for a flask). A flask names both recoveries when a
   flask is worn there; the plan's flask prints none.
3. Which item is compared. The worn one first (decision 0052). A planned
   one only while the build's level is at most 5 above the character's
   (`PLAN_LEVELS`), only when its own level requirement is reached, and
   never an empty slot: "nothing planned" is not "nothing worn". Too far:
   error "plan ahead", no calc run against that plan, no upgrade notice.
   No comparator: error "no build loaded", "plan ahead" or "slot unknown". An unknown log level gates nothing.
4. An item the character can't use (its level requirement above the log
   level, an attribute the item marks "(unmet)", or the game's own line)
   reads "later" with what it would be, or error "not yet" with nothing to
   compare. Attributes are never inferred. A level-up re-scores the
   checked items by itself (`plug/evallevel.py`).
5. With the calc on, a valid Path of Building result decides; a weapon its
   main skill can't use reads "unusable". A planned item in one hand that
   can't go with the worn one in the other reads "hands_clash", calc on or
   off.
6. With the calc off, a unique on either side reads "unsure", an item
   against itself included.
   Two kinds of item in one slot (a quiver and a focus) read
   "base_missing".
6b. Better in everything (adjudicator ruling 2026-12-24, amends rulings 3
   and 12). Two items that differ in nothing but what they print are
   compared number by number and line by line, light radius included. When
   one is equal or better throughout, no hidden line or number can turn
   the answer round, so the DPS band and rules 7 and 8 do not apply:
   Upgrade or Downgrade when the points, a printed number or a line that
   counts moved by more than the sidegrade percent, else Sidegrade.
   "Nothing but what they print": one base, or one class of helmet,
   gloves, boots, belt, ring and quiver; the same granted skill at the same
   level, or none stated on both. Any differing line that is reduced, has
   a minus sign, no number, or words where more may be worse (taken, used,
   on you, duration, reflect, cannot) stops the rule, and so do points
   that say the opposite. Signs and "reduced" are part of a line: "-25%"
   never equals "+25%". Rune sockets count, an item that can no longer be
   changed (corrupted, mirrored) is worse for it, and unread property
   lines must match. A fact the worn store did not keep is unknown and
   stops the rule.
   Quality never decides by itself (review of 686ee276, replaces "quality
   need not match"): the winner must win as printed and also at the quality
   each item can reach (20 percent, or its own when fixed or higher),
   where quality multiplies the printed defences and physical damage. Where
   its effect is not known (caster weapons, jewellery, lines about quality)
   the winner's quality may not be the higher one.
7. Printed numbers gate and are never points (`theorycraft/printed.py`).
   Two attack weapons of one class: the DPS (range midpoints times attacks
   per second) must move 20 percent and the other mods must not disagree,
   else "dps_mixed". A defence or Spirit that moves more than 20 percent
   the other way blocks the verdict ("defence_conflict"). A weapon or
   sceptre with no numbers on one side, or armour of two bases with none,
   reads "base_missing". When the points are about the same, two armour
   pieces with no defence lower and one over 20 percent higher follow that
   defence, unless the points lean the other way or any other line, socket
   or fact is lower; body armour, shields and foci only on one base; a
   difference the quality made is none. One two-hander against one one-hander reads
   "two_handed".
8. A line with no weight that could reverse the answer blocks it: a
   benefit on the new item blocks a downgrade, on the other item an
   upgrade, a penalty the opposite, either one a sidegrade. Lines that
   count are the damage side (`profile.is_offence`) and life, energy
   shield, ward, resistances and movement speed, and any line that is no
   plain gain: words that harm ("You take ...", "Take N Damage when"), a
   number pointing the worse way ("increased Mana Cost", "reduced Light
   Radius") or no number at all. Facts the points never hold block the same
   way: a granted skill that is dropped or lower ("skill"; a swap to another
   skill blocks only when the loaded build uses the skill at stake, and
   always with no build or no whole gem list: adjudicator ruling),
   fewer rune sockets with fewer empty ones ("sockets"; a filled one is
   scored by its rune line), charm slots ("charms"), and unread property
   lines such as Runic Ward. A shield's printed block chance is one more
   defence: the same 20 percent gate, better-in-everything and tie rules.
   A worn entry saved before the store kept these facts makes no such
   claim: the points decide, as before.

Choices the rulings left open:

- Unscored lines are compared as differences: the same line with the same
  roll on both items changes nothing. So an item against itself is a
  Sidegrade whatever it carries, unless it is a unique (rule 6).
- "+N% to Fire and Chaos Resistances" gives N to both resistances.
- A verdict a printed number or better rolls settled shows that, never its
  points: they can lean the other way inside the band. Such an upgrade
  has no points per currency and ranks by its printed DPS (20 percent or
  more first, then upgrades by points, then the rest).
- An amulet needs one base: some amulet bases grant a skill.
- When the points already gave the verdict of rule 6b they are shown, and
  the DPS only when it moved 20 percent the same way.
- A line whose direction is unclear ("Enemies deal ...", "... instead")
  blocks both ways.
- Two weapons with the same printed numbers have no DPS difference to
  weigh, so their other mods decide.
- An unscored line alone never breaks a points tie: its size is unknown.
- No ceiling rule ("a line too small to matter does not block"): without a
  value per point its largest effect can't be set against a points lead,
  and an invented rate is what this amendment removes. The calc answers it
  (adjudicator ruling 2026-12-24).
- Lines no gem can use (same ruling, amends ruling 12): with a spell or
  attack main skill and every enabled gem's tags known, "+N to Level of all
  Minion / Trap Skills" and "Allies in your Presence ..." do not block when
  no gem is a minion, companion or trap (`profile.idle_kinds`). The
  dashboard lists them as "not counted for your skills"; rule 6b still
  compares them. Reverses if: an item or ascendancy grants minions the gem
  list misses, an ally line proves to affect you, or party players report
  misleading verdicts.
- A defence trade stays "Can't tell" with both sides named ("Armour up, ES
  down"), and no defence is ignored for the loaded build; the calc settles
  it (adjudicator ruling 2026-12-24). Dropping unused defences was measured
  against Path of Building and stays out: the DEFENCE-UNUSED amendment
  below. It is the largest cause: 1,067
  of 1,710 unsure in 3,240 unlike pairs for a spell build at levels 15, 21
  and 30; counting energy shield alone would leave 1,282. Reverses if:
  players call the check useless over trades and do not set up the calc, or
  that amendment reverses.
- A current Kindler stage is no plan ahead (decision 0096), but its gear
  and the calc wait until its end is at most 5 levels up. The card gives
  that as the reason with the calc on or off: setting it up would not help.
- A magic item's base is known only with the snapshot base list. Without
  it a better copy of a magic weapon still needs 20 percent more DPS.
- A local critical line is out of the points like the other local lines,
  but the DPS does not hold it, so it still counts as unscored.
- A defence that rises more than 20 percent also blocks a Sidegrade the
  tie rule above does not settle.
- "two_handed" applies in both directions and never reads the stored
  off-hand: an old worn file may hold a pair no hands can.
- Several slots: upgrade, then unsure, sidegrade, downgrade, unusable, so a
  slot that can't be told is not hidden behind a downgrade.
- A build whose main skill is a minion has no fitted weights, and the
  default damage weights agree with Path of Building on 34 percent of the
  pairs there (2026-12-23 amendment). So its damage lines and a weapon's
  printed DPS count as unscored (`evaluate.without_offence`): they never
  make an upgrade or a downgrade. The player's own rows, life, energy
  shield and resistances still count.
- A stat the player gave a weight, 0 included, is judged. A 0 that Path of
  Building measured is taken for a plain damage line only: not for Spirit,
  regeneration, movement speed or a resistance, nor for a line with a
  condition the build does not tick.
- The same granted skill at known levels is one more number in the
  better-in-everything comparison; a different, dropped, gained or
  unknown-level skill keeps the item out of it where it is at stake (adjudicator ruling;
  reverses if a higher granted level proves worse in play or in PoB).
- A skill difference that cannot turn a direction round (no gem of the
  loaded build uses the skill at stake) does not switch off the
  better-in-everything and armour tie rules for it.
- A granted skill that alone blocks a verdict reads "Better numbers" or
  "Worse numbers" with the skill change named; the code stays unsure
  (decision 0014 amendment 2026-12-24).
- "Uses" a granted skill: an enabled gem of that name in an enabled group,
  item-granted groups included; a plan more than 5 levels ahead says
  nothing about now. A planned item whose text names no skill or sockets is
  unknown there. Blocking every swap made 335 of 360 wand pairs "Can't
  tell" (44 without the rule). Reverses if: players with no build find wand
  checks useless (then a swap never blocks without one), or a passed swap
  loses a skill the player casts (then every swap blocks).
- Known gap: a worn entry saved by an older version hides a lost skill,
  socket or unread line. With the calc on, movement speed does not move the verdict.

Alternatives: a caveat under a big verdict word (the word still misleads);
refuse on any unscored line (almost no verdicts); printed DPS as points (an
invented rate, and one step from a build calculation); an own model of
base damage for planned weapons (base numbers without quality and local
mods applied would be one more thing to get wrong).

Why: a blocked verdict costs a look, a wrong one costs the item. The
answers are pure text work on the press's first stage; its budgets stand.

Reverses if: an item better in everything proves worse in play or by Path
of Building, or a base hides a drawback its text does not state; most
calc-off checks end "unsure" in play (then score the
commonest blocking lines, which the card names), printed DPS verdicts
contradict Path of Building often, players with a close plan are gated by
the 5 levels, or the log level lags level-ups.

## Amendment 2026-12-24 (BUILD-NUMBERS-TRUTH)

Decision:

1. Both sides of a comparison are raised to the quality they can still
   reach. The bridge raised only the checked item, so a bow against itself
   read "+14.2% DPS". A new bridge command, raise_gear_quality, raises every
   equipped item of the loaded build before the base is read and before each
   swap. The build view, support fit, rotation, support ranking and the
   breakdown read the build as it is.
2. The rule is Path of Building's Item:NormaliseQuality: corrupted and
   mirrored items, charms, bases without quality and items at or over the
   base's quality stay as they are.
3. One step beyond it: the import id is set aside for the call. Path of
   Building skips an item that came from its account import, because it
   carries a "Unique ID"; the game's copied text has none. With the skip
   kept, an imported worn item stays at its quality while the same item,
   copied, is raised, and an item differs from itself again. The id is put
   back after the call.
4. A worn item filed before its corrupted / mirrored state was kept
   (decision 0052, amendment of the same day) may not be able to take
   quality. No quality is raised on either item then, and the card says so.
   What such an entry never recorded is taken from the checked item, so an
   unknown is no difference; the same item again is taken for itself.
   Known limits: the plan note under such a compare still sets the checked
   item, not raised, against the raised plan; the "Biggest gap" rows
   (decision 0106) raise such an item.
5. One process, one user at a time: a calc holds the bridge from its load to
   its last read, and loads again after any other change of the process. A
   replay that fails half way stops the process.
6. The 2026-11-19 amendment's alternative (c), stopping inside a stage, is
   now done between calls: another item, another build or tree, or the calc
   switched off ends the old press before its next call. The same item
   pressed again lets the probes finish, since it reuses them.
7. Off means off. A calc call made after the switch starts no process and
   the card is scored again with the stat weights and the "off" words. The
   stop runs on its own thread: a call in flight has 5 s to end, then the
   process is killed. The core's tick and the request threads never wait.

Alternatives: raise neither side (a found item with no quality reads as
worse than it will be, the reason decision 0093 gives); compare as printed
always (the same); raise the checked item to the worn item's quality (wrong
for a corrupted item).

Why: an item compared with itself must read as no change, or no other
number on the card can be trusted.

Cost: each swap raises the gear as well. The measured press times against
the R7 budgets are in the package's merge record.

Reverses if: Path of Building changes NormaliseQuality, players compare
items as they are and find raised numbers misleading, or the raise breaches
R7.

## Amendment 2026-12-24 (DEFENCE-UNUSED)

Decision: with the calc off the item check does not ignore a defence the
loaded build does not use. A trade between two defences stays "Can't tell".
The rule contradicts Path of Building on all six builds measured, the real
one included, and the row allowed none.

The rule was tried in two readings: a defence is unused when Path of
Building's total for the build is 0 ("total"), or when none of the build's
four armour pieces prints it ("gear"). Its printed number was then read as 0
on both items and the check answered as it does otherwise.

Method: 96 constructed items, 24 in each of the helmet, body armour, gloves
and boots slots: the strongest base of each of the six defence kinds, 40 or
80 life, 0 or 80 percent increased defences, 20 percent quality. Path of
Building v0.26.0 gave DPS and EHP with each item in its slot. Every ordered
pair of a slot is one check, 2,208 a build. In 1,921 of them the check says
"Can't tell" for the defences today. Contradicted: the rule says Upgrade
where Path of Building says Downgrade, or the other way round.

Counts, as settled by the rule / agree / one of the two says about the same
/ contradicted:

- Reference bow build (level 90, evasion and energy shield, no armour), both
  readings ignore armour: 592 / 538 / 48 / 6.
- With Iron Reflexes, "total" ignores evasion: 560 / 352 / 184 / 24.
  "Gear" ignores armour: 592 / 381 / 211 / 0.
- With Eldritch Battery, "total" ignores armour and energy shield: 1261 /
  951 / 278 / 32. "Gear" ignores armour: 592 / 333 / 211 / 48.
- With Chaos Inoculation, both ignore armour: 592 / 528 / 53 / 11.
- With Ruinic Helm (energy shield from the helmet's armour), both ignore
  armour: 592 / 496 / 82 / 14.
- With Leather Bound Gauntlets (evasion from the gloves' armour), both
  ignore armour: 592 / 438 / 124 / 30.

On the same pairs the check as it is gives 287 firm verdicts a build and
contradicts Path of Building on none.

Why it fails: a build with no armour still gains from the first of it. On
the reference build a helmet with 445 armour, 404 evasion and 40 life beats
one with 408 evasion and 80 life by 2.4 percent EHP; without the armour the
check calls it a downgrade. A total of 0 can also mean the defence became
another one: with Iron Reflexes an evasion chest counts as armour.

Limits, and a deviation from the row: one real build is stored (the 0028
reference build), so the five conversion builds are that build with one line
added to its amulet, as a unique or an anoint gives it, not builds players
made. The reference build has passives of its own that turn helmet and body
armour defences into others. The Kindler plans were left out: they hold no
armour, so they do not say which defence they use. The items are constructed.
With Chaos Inoculation some contradictions come from the life line, which is
worth nothing there and still scores. This does not touch the ruling: the
real build alone has contradictions.

Evidence: `tests/fixtures/tc_defence/pob_swaps.json` (items and numbers, no
build), `tests/tc_defence_evidence.py` (the rule, the counts, and the
measurement again), one case a build in `tests/test_item_judge.py`. The rule
is in no product code.

Alternatives: adopt "gear" for builds without a conversion (6 contradictions
on the real build, which is one); ignore a defence only when the difference
is small (a new threshold with no evidence, and the 20 percent band already
does that); wait for more real builds (one contradiction decides, more
builds can't remove it).

Reverses if: a Path of Building pin move leaves the same measurement with no
contradiction, or a rule that also weighs the ignored defence passes it.
