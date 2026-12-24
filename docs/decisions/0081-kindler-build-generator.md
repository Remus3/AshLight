# 0081 - Kindler: generated builds within PoB interop

Date: 2026-11-19. Status: ruled by an adjudicator agent the same day
(operator request 2026-11-19, item 2). Input: research 0060 section 4.
Amends decision 0004 (items 2, 3, 7 and 9 stand; this adds what a
generated build may be). Plan: docs/plan/10-operator-requests-2026-11-19.md
(packages KINDLER-*).

## Decision

1. Name. The theory engine had no name. It is "Kindler" (own word, no GGG
   trademark or game proper noun, no hit among the tools of research
   0054, 0055 and 0006; checked in the repo and the sidecar game-data
   caches 2026-11-19, not on the open web). UI label "Kindler: build
   generator"; UI copy still credits Path of Building as the calculator
   ("Scored by Path of Building").
2. What a generated build is. An AshLight-authored archetype template
   (main skill and support picks by name, a tree route as passive node
   id lists, item stat priorities per slot) in
   server/al/data/archetypes.json, scored only by Path of Building
   through the TC-BRIDGE commands (decision 0022: load_build XML, then
   outputs) over a bounded candidate set. AshLight owns no calc, no free
   tree search and no optimiser. Templates are JSON, never run as code,
   hot reloaded (decision 0042), each entry carrying src and checked
   (decision 0057 style); nothing is copied from another tool.
3. Bounds. At most 12 candidates per Generate, one at a time on the
   existing daemon worker (decision 0024), 60 s in total; on time-out the
   best so far is shown, labelled partial. The 384 MB Lua heap ceiling
   and the calc budgets of 0024 R7 / 0028 stand. Results are cached per
   toggle hash.
4. Trigger. Only the player's Generate click runs it. A toggle change
   marks the result stale (a "stale" chip); nothing regenerates by itself,
   because calc work must not compete with the game for CPU (decision
   0002 budgets outrank the zero-click aim here).
5. Calc component off. The top template by toggle match and stat weights
   is shown, labelled "not scored (calc off)", with no DPS or EHP number.
6. Tree routes. Node ids are checked against the cached GGG tree export
   (decision 0034); an unmapped node is dropped with a note, never
   guessed.
7. Persistence. ops/runtime/gen_builds.json, schema 1, one .bak, a
   jsonfile Saver retry (RUN-DURABLE-STORES), at most 6 generator tabs in
   all (a seventh is refused with a note). Per tab: id, label, class,
   league, toggle values, chosen template id, a result summary (template
   id, PoB headline numbers, time) and the candidate count. Never item
   text. Emptied by Clear run history; included in settings export as an
   allow-listed block; an import never turns web_data on (decision 0036).
   The tab list and the shown tab survive a reload and an app exit.
8. League. Picked from the cached poe.ninja league list (decision 0026)
   while web_data is on, else "Standard" plus a typed value; no new
   request. League changes only price-aware item suggestions and trade
   links (decision 0017); it never changes the template or PoB scoring.
9. Toggles (first slice), each with "not sure": melee, spell, minion,
   bow, crit, and defence (life / energy shield / hybrid). "Not sure" is
   no constraint and lowers no score; several archetype yeses mean a mix,
   ranked by how many chosen groups a template covers. Fast clear vs
   bossing and budget come in slice two.
10. Items shown open the shared item info popover (decision 0082 part 1).

## Alternatives

- Free search over the passive tree: a de facto own calc engine (barred
  by 0004) with unbounded cost.
- Stat weights only: cheap, but no PoB-scored claim.
- Auto-run on every toggle change: CPU contention with the game.
- Per-character generator tabs (decision 0045 style): the operator asked
  for a list of what the player envisions, not per character.
- State in config/local.json: grows the config with player data.
- Names "Hearthwright" (runner-up; "Emberwright" is a test character name
  in tests/test_parser.py, so not used).

## Why

Authored tables plus PoB scoring stay inside 0004's "PoB interop, never
an own calc engine", and the bounds reuse patterns already ruled in 0057,
0034, 0024 and 0036. The calc-off mode says plainly what it did not
score.

## Reverses if

PoB drift makes route XML unreliable; 12 candidates in 60 s breach the
0024 / 0028 budgets; players want automatic regeneration and it is shown
to cost no FPS; 6 tabs prove too few; a name collision or GGG use of the
word is found; or the operator rules generated builds out of scope.

## Amendment 2026-11-19 (operator follow-ups: tabs, determinism, detail, gems, follow)

Ruled by an adjudicator agent the same day. Points 1 to 10 stand except
where changed here. Plan: docs/plan/10 section 3 (KINDLER-* split into
seven packages).

11. Tabs. The Pasted build sub-tab is fixed first and cannot be closed,
    renamed or moved. Kindler tabs: order is the list order in
    gen_builds.json; Move left / Move right buttons (keyboard reachable,
    no drag in slice 1); rename in place, player text capped at 32
    characters, control characters stripped, empty means the default
    label; close needs an inline confirm ("Close <label>? Close / Keep",
    focus on Keep; never window.confirm). The 6-tab cap and the 0036
    bounds stand.
12. Determinism. Same inputs give the same result. Result key = sha256
    of (class, toggle values, archetypes.json sha256, PoB pin, tree
    export version, level band). Candidates are ranked by PoB outputs
    only, using the fixed 50/50 DPS / EHP blend of decision 0024; ties
    break by template id ascending, then variant index ascending. No
    random source, no clock input. A partial result (point 3, 60 s cut)
    is labelled and never cached as final. With the calc off (point 5)
    the one template shown is picked by toggle-match count, then template
    id; it carries no DPS or EHP number.
13. Correctness checks (tests): two runs on one key are byte-identical;
    the 0028 reference build composed through Kindler's XML path scores
    within 0.1 percent of the bridge's direct numbers; every route prefix
    is connected from the class start and inside the point budget at its
    stage's level (a breadth-first connectivity check in the validator
    and tests only); node ids exist in the cached tree export (0034); gem
    names exist in the cached repoe-fork gems snapshot (else
    checked=false); a support that PoB reports as not applying to its
    skill fails the template check. Live checks skip when the calc
    component is off.
14. Passive order. Each stage holds an authored, ordered node list,
    ascendancy nodes listed apart in their own order. No runtime
    pathfinding (point 6 and the rejected free search stand).
15. Stages (levelling to maps). A template is a list of stages. A
    trigger is a character level band (decision 0038's character), an
    act or zone id from the snapshot world_areas, or for the endgame an
    area level band from the log's area generation line; a waystone
    tier name is shown only where a sourced mapping exists. Each stage
    carries: the skills in use; per skill its support gems (the link
    setup, support count bounded by the sockets the stage authors);
    gems to pick up, swap or drop at this stage, with the trigger; the
    passive prefix; per-slot item focus (the stats to aim for, ranked by
    PoB per-mod weights of decision 0024 when the calc is on, by the
    authored priority otherwise; the mods are opened in the item info
    popover); ascendancy points as "after your Nth Ascendancy trial",
    never a claim that the trial was done.
16. Gem timing. The level a gem can be used at comes from the cached
    gems snapshot; else the template's authored level with
    checked=false. Skill numbers per gem come only from PoB through the
    bridge; no own gem calc.
17. Follow Play guidance. A per-tab boolean in gen_builds.json, on by
    default. While on, the result card highlights the stage whose
    trigger matches the zone, act and level the snapshot already
    publishes (ZONE-GUIDE, decision 0043; 0038): no new read, no new log
    parse. It never claims a step was done.
18. Trimmed, plainly: a free optimiser or own tree search (0004); drop
    locations, vendor shopping and crafting steps for levelling items,
    uniques by where they drop, and which quest gives which gem (no
    permitted source, decision 0083 and its amendment); any DPS or EHP
    claim with the calc off; automatic regeneration (point 4); drag and
    drop reorder (slice 2 at most); any input to the game (ToS floor);
    the .build file stays a download on the player's click (decision
    0034), never a write into the game's folder; waystone tier names
    without a sourced mapping.

Alternatives: shortest-path fill between authored waypoint nodes (edges
toward an own search); follow off by default (against the zero-click
aim); fewer, larger packages (the 90-minute package cap).

Why: authored stages plus PoB numbers give a full levelling-to-maps plan
without an own calc or search; a fixed key and a fixed tie order make
the output reproducible and testable; following the Play guidance reuses
state already published.

Reverses if: authored node lists prove too costly to keep (then rule a
waypoint fill again); a real PoB output makes the repeat-run test
non-identical; the follow default annoys players in play; or PoB stops
reporting support applicability through the bridge.

## Amendment 2026-12-04 (CLAUDE-MD-SLIM, decision 0110): settled text moved from CLAUDE.md

The CLAUDE.md Settled entry below moved here verbatim when that section was cut to one short bullet per ruling (decision 0110). The text is unchanged; where it differs from an earlier section of this file, the later dated text wins.

### Moved entry: KINDLER

KINDLER: the build generator "Kindler" ranks AshLight-authored archetype
templates (server/al/data/archetypes.json, JSON never run as code, src
and checked, hot reloaded, nothing copied) scored only by Path of
Building through the bridge: at most 12 candidates in 60 s on the
Generate click only, a partial labelled; calc off shows one unscored
template with no DPS or EHP; tree node ids checked against the cached
tree export, never guessed; up to 6 tabs in ops/runtime/gen_builds.json
(0036 bounds, cleared by Clear run history, exported, no item text);
tri-state toggles; no own calc, tree search or optimiser (decision 0081,
amends 0004; amended 2026-11-19: Pasted build tab fixed, Kindler tabs
move left / right, rename (32 characters) and close with an inline
confirm; one result key, PoB-ranked by the 0024 blend, ties by template
id then variant, byte-identical repeats, a partial never cached as
final; stages from levelling to maps with skills, support links, gem
timing from the gems snapshot, ordered passives, ascendancy and per-slot
item focus; per-tab "follow Play guidance" on by default, reading only
published zone, act and level, never claiming a step done).
KINDLER-DATA: theorycraft/archetypes.py checks archetypes.json (schema
1, fixed key allow-lists, src and checked per template and stage, hot
reloaded); resolve() only looks up and drops tree node ids missing from
the cached export with a note, gems unchecked until a gems snapshot
exists; the validator check() (connectivity from class and ascendancy
start, order, point budget (level - 1) + bonus_points, gem and zone ids)
runs only in tests and KINDLER-TEMPLATES. KINDLER-TEMPLATES: 4 authored
templates (melee, spell, minion, bow), 7 stages from G1_1 to early maps;
gem names from cached base_items until DATA-GEMS-SNAP, no gem levels or
bonus points authored. KINDLER-ENGINE: POST /api/kindler-generate
{id, op generate|read} runs one Generate at a time on Kindler's own
daemon worker; candidates in toggle-match then id order, one variant
per stage skill, at most 12; PoB XML takes its class index and
ascendancy id from the cached tree export, gem level 20, no items;
ranked by percent of the best candidate under the 0024 blend, ties
template id then variant; key over class, toggles, archetypes sha256,
PoB commit, tree export sha256, 10-level band; final results cached in
memory (16 keys), never partial or calc-off. KINDLER-PLAN:
theorycraft/kindlerplan.py builds the top-ranked template's plan (stages
with skills and support links, gem steps at the snapshot level else the
authored level marked unchecked, ordered passives with point count and
budget, ascendancy nodes by trial, per-slot focus); with the calc on,
non-weapon slots are ranked by PoB per-mod weights from one plain rare
amulet probe item (at most delta.MAX_PROBES calcs per result, one run at
a time on the planner's daemon worker, cached in memory per result key);
weapon slots, calc off and stats with no key or zero weight keep the
authored order; the stage resolver reads only published area_id,
area_level and level (zone, act, area level outside acts, level band,
nearest planned level; since 2026-12-24 a place only until the level is
past the end of its stage, decision 0096) and never claims a step done; POST
/api/kindler-generate op plan answers {state, plan, focus, current},
current null while follow is off; support applies comes from
KINDLER-SUPPORT-FIT: the bridge command support_fit reads, for each active
skill of the loaded build, PoB's own effectList against its supportList
(no own rule); calcwire turns the reply into {skill: {support: bool}}
bounded to 64 skills, 16 supports and 80-character names; the planner asks
it on its own worker in the same run as the focus probes, one composed
build per stage only for stages with an unanswered link (no swap calc),
answers cached per result key; applies is true or false from PoB, and null
before the run ends, with the calc off, or for a gem PoB did not
recognise; no new route; bridge.lua lockdown unchanged. KINDLER-UI-RESULT:
the plan card is built on first
show after the editor card; stages one at a time with Previous / Next
stage, three card pages (Skills and gems, Passives, Item focus) cut into
parts of at most 10 rows, gem and stat names open the shared item info
popover, a Follow Play guidance chip with a Now badge and a why line, no
weight or score number, plan read only via op plan.
KINDLER-WEAPON-BASE: an attack template (toggle melee or bow) names one
authored weapon base, the optional template field "weapon" in
archetypes.json (schema 1, key allow-list widened); archetypes.base_index
reads only released bases of attack weapon classes from the cached
repoe-fork base_items snapshot; a weapon is checked only when that index
names it, else checked=False with a note and nothing is composed (never
guessed); kindler.compose_xml puts a checked weapon in "Weapon 1" as a
plain item ("Rarity: NORMAL" plus the base name), and with no weapon the
empty item set stays byte-identical; check() refuses an attack template
with no weapon and, with the snapshot, a base it does not name, a class
that does not fit the toggle, or a base needing a higher level than the
first stage; the result key keeps decision 0081's inputs; the Kindler
server words (hot reload names, weapon item class names, the resolve
weapon note, which never reaches a player) live in
server/al/text/kindler.py, listed in docs/design/copy/kindler.md under
"Server words".
KINDLER-FIT-MEASURE: tests/test_play_fit.py opens a Kindler tab on a
static copy of the assembled page (real web/kindler.js, fake core, one
srcdoc iframe per size, read by --dump-dom, no core and no port) and
measures the editor card at all 5 cockpit and 2 flow sizes, new tab and
worst case (6 tabs with 32-character labels, full note, stale partial,
longest status words; tools, rename and confirm modes), and the plan
card on every stage, page and part, each keeping the G4 slack and
clipping nothing (flow sizes: no horizontal scroll); kindler.css keeps
New and the head words on one line and the status beside Generate in the
cockpit, and in the compact class the Build panel shows two equal
columns while a plan shows (full keeps editor in column 1, plan in
columns 2-3).
KINDLER-GEM-VARIANT: skill gem variant ids come only from the pinned
PoB-PoE2 src/Data/Gems.lua, read as text (never run as Lua) under its
pob2_files sha256 and the checkout marker; an id is composed only when
PoB holds the gem name under several variants and the template's
checked weapon class picks exactly one of them (Mace Strike with a one
hand mace is Melee1HMacePlayer); otherwise the gem is written by name,
byte-identical to before, never guessed; the result key is unchanged.
Reverses if: PoB drift makes route XML unreliable,
12 candidates in 60 s breach the 0024 / 0028 budgets,
automatic regeneration is wanted and shown to cost no FPS, 6 tabs prove
too few, a name collision or GGG use of the word is found, the operator
rules generated builds out of scope, authored node lists prove too
costly to keep, a real PoB output makes the repeat-run test
non-identical, the follow default annoys players in play, PoB moves
support selection out of effectList / supportList, the extra stage
loads breach the 0024 / 0028 budgets, attack scoring
needs items (KINDLER-WEAPON-BASE), a review rules another rank
baseline, per-slot local mods change the focus ranking in play, the
stage priority misfires in play, PoB stops reading a normal item's name
line as its base, a template needs a weapon per stage, a stale
cached result is seen after a base_items refresh, the plan or editor
card gains rows that break the measured slack, the compact two-column
split feels cramped in use, `@media not (...)` fails in the pinned
Electron, or PoB renames its gem skill ids or drops Gems.lua
(KINDLER-GEM-VARIANT).

## Amendment 2026-12-12 (decisions 0114 and 0115)

Point 18: a player-picked path-to-node route (fewest nodes, BFS over the
tree export, lowest-id ties, no scoring) is not an own tree search;
decision 0114 part A. Points 9 and 15 and the template schema: a final
"endgame" stage kind, text respec advice as a set difference, and the
"no uniques" toggle with constraints.no_uniques and per-slot
allows_unique; decision 0115.

## Amendment 2026-12-17 (KINDLER-INTERLUDE-LABEL)

- Decision: the 54 to 64 stage is labelled "Acts 5 and 6". In the
  `snapshot:world_areas` export of 2026-12-17, Act 4 areas stop at level
  53, Act 5 areas run 54 to 60 and Act 6 areas start at 61. The stage id
  stays `interludes`: it is internal and the label is what is shown. This
  closes the "Not changed" point of the gem rename amendment below.
- Alternative: a level-only label ("Levels 54 to 64"). Rejected: the
  other stages are named by act.
- Reverses if: a later export moves the Act 5 or Act 6 area levels out of
  the band.

## Amendment 2026-12-17 (gem renames in the 1.0 export)

- Decision: the templates use the names the game now shows, matched by
  item id in the cached base_items snapshot of 2026-12-17: "Lightning
  Penetration" is "Elemental Penetration", "Projectile Acceleration I" is
  "Projectile Acceleration", "Overcharge" is "Overamplification". The
  renames landed in commit af2650f9, when the refreshed shared cache failed
  the gem name and gem level tests; this entry records them.
- Known cost: the pinned PoB (v0.25.0) predates 1.0. Its Gems.lua has
  "Lightning Penetration" and no "Elemental Penetration", so Kindler's
  PoB numbers may leave that support out until the pin moves (TC-DRIFT).
  The other two new names were not checked against it.
- Not changed: the template stage labelled "Interludes" is an area level
  band (54 to 64), so it still triggers; its label is stale, filed as row
  KINDLER-INTERLUDE-LABEL.
- Alternative: keep the old names and relax the tests. Rejected: the
  player could not find those gems in game.
- Reverses if: a later export restores a name, or a live copy shows a
  different one.

## Amendment 2026-12-23 (KINDLER-TRUTH, closes KINDLER-TREE-VERSION)

- Decision: Kindler scores a stage as PoB would for a character of that
  stage. PoB stays the only calculator; the 12 candidates and 60 s stand.
  1. The Spec carries treeVersion "1_0" (kindler.TREE_VERSION). Without
     it PoB loads its oldest tree, 0_1, while the routes are authored on
     the 1.0 export. A test fails when the pinned PoB's newest tree is
     another one, or when a route node or link differs between the cached
     export and that tree.
  2. A skill gem scores at the gem level the stage authors, else at the
     highest level a character of the stage's level can use, by the
     levelRequirement rows in the pinned PoB skill data. Supports have one
     level. This replaces FULL_GEM_LEVEL 20 (also named in decision 0083).
  3. The Config block sets PoB's own elemental resistance penalty for the
     stage's act (0 in Act 1 to -50 in Act 6, -60 from area level 65) and
     ticks a check-box quest reward only once the stage's level reaches
     its area. Choice rewards stay at PoB's default, nothing.
  4. A scored result names what was scored and what it assumes: the class,
     the one skill, the stage, its level and the gear: "Sorceress Spark
     (Act 2, level 31, no gear)", "Warrior Earthquake (Act 2, level 31,
     Wooden Club only)". The line says the score is for comparing plans
     and that gear adds more. After a core start the stored result is named
     the same way.
  5. No template names a skill gem above the gem level its stage allows
     (crafting_level of the cached gems export), a gem with no
     crafting_level (Mace Strike is the weapon's own attack, Skeletal
     Warrior comes with a sceptre), or a support before the stage level
     reaches the item level the cached base_items gives the uncut support
     gem of its tier. The last is an AshLight planning rule, not a claim
     about where or when a gem drops; no player text says so.
  6. Trial 1 moves to Act 2 (Trial of the Sekhemas, area G2_13, level 22)
     and trial 2 to Act 3 (Trial of Chaos, area G3_10, level 38), both
     from the cached world_areas. Trials 3 and 4 stay on interludes and
     maps: no permitted source places them.
  7. An Attribute node with a notable still to come in its stage is the
     step right before a node it links to. Two came earlier than needed
     (warrior 54811 before Shockwaves, ranger 42250 before Savagery) and
     move later in their own stage. An Attribute node that no later node
     links to had no use the plan can name: six are dropped (warrior 54811
     in Act 2, five at maps), and those points stay free.
  8. A stored summary carries "rules" (genstore.SCORE_RULES). A score with a
     lower number or none (v0.10.0 and before) shows no numbers: "imported
     or older score. Press Generate for a new one." The
     file keeps the old fields, so an older AshLight still loads it. A
     test holds a digest of the scoring inputs next to the number.
  9. The witch plans with a sceptre (Rattling Sceptre, a level 1 base with
     100 Spirit in the pinned PoB data) as her one item, scored the same
     way. Without it her skeletons took 46 of 30 Spirit in Act 2 and 66 of
     60 in Act 3. Path of Building at the pin now leaves Spirit at every
     stage; the least is 32 of 160 in Act 3 (128 reserved). It reserves
     nothing for the Demon Magus the ascendancy grants: its data marks the
     skill as reserving but gives no amount, and neither does the tree
     export, so that cost is unknown and the Skills page says so.
     The Skills page names the sceptre at every stage. Planning within quest
     Spirit alone was rejected: from Act 2 on it holds one skeleton skill,
     which is another build.
  10. A gem step names the level the gem works from ("from Lv 31"): the
     cached export's crafting_level on GEM_LEVEL_NEEDS, so also without the
     calc component. A gem that plug/gemunlock.py's level index puts at
     another level names none. A support names none: the export has no
     level for it. A gem that works from the start names none.
     Skeletal Arsonist (6) and Skeletal Frost Mage (14) do: the snapshot
     reader infers only which uncut gem makes them, their crafting_level is
     the export's own and the pinned PoB skill data has the same levels.
  11. Gem attribute needs are not checked, and the Passives page says so. The
     cached gem data has no requirement field. By PoB's own formula, as a
     one-off estimate, the witch from Act 2 on and the ranger's endgame have
     fewer Attribute points than their gems ask for without gear; PoB
     scores the gems anyway. Those stages carry attributes_short, and the
     Skills page says so; a test recomputes the mark.
  12. The scored stage is kindlerplan.current_stage's: the player's place,
     else the first stage that ends at or above the level. The old rule
     took the last stage ending inside the level's ten-level band, so
     levels 21 to 30 scored the Act 1 stage while the plan and Play showed
     Act 2. The result key holds the scored stages instead of the band.
  13. A settings export leaves "rules" out: v0.10.0 refuses the whole import
     for a field it does not know. An imported score reads as old.
  14. A support swap must not lower the score of the skill it serves; a
     live test compares both. Lightning Mastery for Lightning Attunement at
     Acts 5 and 6 failed (Spark 102 against 108, Lightning Arrow 16 against
     20) and is dropped: Attunement stays to the endgame.
- Measured (pin v0.26.0, points 1 to 14 and without Multishot I, 70 stage
  and skill scores). Method: each stage and skill is scored once by PoB;
  generate() then ranks those scores, at the commit before this amendment
  with its own scores and now with these. The cases are any class and each
  of the four classes at no level and at levels 5, 15 to 95 (55), and any
  class with each of the four style choices set to yes (44), 99 in all. A
  top pick differs when its template or skill differs; an order differs
  when the list of template and skill pairs does.
- Result: the top pick differs in 45 of 99 and the order in 82. The style
  cases have the same top pick as any class alone, so without them it is
  25 of 55: Witch 10, any class 5, Sorceress 5, Warrior 3, Ranger 2. The
  template of the top pick never changes, only its skill or stage. At most
  10 candidates; the slowest Generate took 7.2 s of its 60 s on a first
  run and 3.1 s when measured last.
- Causes: levels 5, 25, 35 and others now score the stage the player sees
  (point 12); level 20 gems are gone; at Act 3 Spark (139) passes Arc (119)
  on tree 1_0; without Multishot I Spark also leads in Acts 5 and 6 (207
  against 188) and early maps (337 against 317), and Arc in the endgame
  (1,213 against 797); Mace Strike, Skeletal Warrior and the Act 1 Rain of
  Arrows left the templates; the witch's Sniper passes her Frost Mage from
  Acts 5 and 6 on. The numbers compare candidates; they do not say a build
  is the best one.
- Multishot I left Spark and Lightning Arrow: it halved their one-target
  score, and groups are not measured. A live test scores every authored
  support with and without it, at the stage where it gains least. The sweep
  of every stage is opt-in: run it with AL_KINDLER_LIVE=1 on
  tests/test_kindler_live.py when a support in archetypes.json changes or
  the Path of Building pin moves, and update SUPPORT_STAGE from the gains
  it prints (pytest -s).
- Left as authored: the ranger's Act 3 swap of Rain of Arrows (48 if kept)
  for Tornado Shot (10). The 48 is not comparable: Path of Building scores
  Rain of Arrows as one enemy hit every 0.12 s without a pause, whatever
  the arrow count or attack speed, about 7.5 hits per attack. At one hit
  per attack it scores about 6 (row KINDLER-RANGER-RAIN). The same
  assumption makes it the ranger's best Act 2 skill (31 against 15 for
  Lightning Arrow, about 4 at one hit per attack); no other skill of the
  four plans is scored that way (row KINDLER-RAIN-OVERLAP).
- Meat Shield I on the witch's Skeletal Arsonist is the one support that
  scores lower with it (Act 4: 24 with, 38 without): minions deal and take
  35 percent less damage, and the score has no minion life in it (row
  KINDLER-MEAT-SHIELD).
- Alternatives: move the pin instead (rejected: pin ruling 2026-12-23, and
  it would fix point 1 only); PoB's gem level guess for the character
  (rejected: it is a GUI default, not applied to a loaded gem); compose
  assumed gear per act (rejected: invented items); drop early stage numbers
  (rejected: the ranking needs them).
- Stays approximate: no gear beyond a starter weapon; one level per stage;
  the pin's quest list predates 1.0; gem attribute needs (point 11); Acts
  5 and 6 share one stage scored with the Act 5 penalty.
- Reverses if: a PoB pin adds a newer tree (then the routes are checked
  first), changes levelRequirement, the penalty list or the reward names;
  the crafting_level field leaves the export; a permitted source places a
  trial elsewhere; or players read the gear note as gear advice.

## Amendment 2026-12-24 (KINDLER-ATTRIBUTE-PICK, replaces point 11 above)

- Decision: the plan names Str, Dex or Int on each Attribute passive its
  gems or weapon need (theorycraft/attrpick.py), on the Passives page. The
  scoring does not change.
- Inputs: the cached gems export states each gem's attribute split
  (requirement_weights), not a finished number. The number comes from Path
  of Building's own requirement formula at the planned gem level, and 5 per
  support gem; a test compares both with the pinned checkout. The weapon's
  numbers are the base_items export's. The class start values and the fixed
  attribute lines of the route are the tree export's. Gear is not counted.
- Rule: a stage needs the highest single requirement per attribute. Each
  node, in plan order, goes to its own stage's largest shortfall (Str, Dex,
  Int on a tie), then to the first later levelling stage that lacks
  something. An endgame node shared with levelling keeps its pick. A node
  nothing needs stays "Attribute".
- Unknown: a gem with no split, or with entries that disagree, a weapon the
  export does not state, or no class or tree data. That stage names none,
  no earlier node is picked for it, and the page says "not checked".
- The Skills page's "may need more attributes" line follows the worked-out
  need, so both pages agree; the authored attributes_short mark counts only
  while the need is unknown. They differ at one stage: the witch's Act 3
  carries the mark, which leaves out her 6% increased Intelligence passive.
- Alternatives: only the split, without the formula (rejected: it cannot say
  when a need is met or which of two attributes is short); only a stage's
  own lack (rejected: the witch takes no Attribute node in Act 2, where she
  is short, and three in Act 1); reading the choice from Path of Building
  (rejected: it scores the gems whatever the attributes, and the plan must
  work with the calc off).
- Not covered: Play's "Take next: Attribute" line and the level-up overlay
  card's "Passive: Attribute" line stay unnamed, and the popover rule of
  decision 0083 stands (no requirement computed there). Why: the row asks
  for the plan to name the pick; both lines would need the pick carried into
  the progression payload and new card wording. Alternative: pass it through
  now (rejected for this row). Reverses if: players spend the point wrongly
  from the card or Play, or a row asks for the pick there.
- Reverses if: Path of Building changes the formula or the support cost, the
  export states finished requirement numbers (then those are used), or a
  picked attribute leaves a planned gem unusable in game.

## Amendment 2026-12-24 (KINDLER-RAIN-OVERLAP)

- Decision: Rain of Arrows and Orb of Storms are never scored as the main
  skill (kindler.OVERLAP_SKILLS). They stay in the plan's gems and in the
  composed XML. SCORE_RULES is 3, so a stored score from before shows no
  numbers until the next Generate.
- Why: Path of Building scores Rain of Arrows as a hit every 0.12 s, and
  Orb of Storms as one hit per cast though its data gives a bolt every 4 s.
  Neither number compares with another skill's.
- Alternative: mark the score. Rejected: a marked score would still rank the
  class and still lead; it needs new player words for a number AshLight
  cannot vouch for.
- A stage whose skills are all on the list gives no scored candidate (the
  result reads as not scored); a test keeps every authored stage from that.
- Reverses if: a PoB pin scores either skill by its real hit rate, or a
  live comparison shows the number is close.
