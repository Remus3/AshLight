# 0068 - Skill rotation advice from Path of Building numbers

Date: 2026-11-29 (SKILL-ROTATION-DIVE, session 50). Status: research done,
design in decision 0100 (draft, adjudicated). No web read was made: every
Path of Building (PoB) fact below comes from the pinned PoB-PoE2 checkout
(config/tc_pins.json pob2, tag v0.23.1, commit 7d6f530c), read as text
on 2026-11-29; every AshLight fact from this tree at commit c1062bf2 on
the same date.

## Question

The operator asked for "the best spell rotation or skill usage" on the
Play area: keep a sustained skill up (Orb of Storms), spend on a main
skill (Arc), switch when swarmed (Spark), mix in a debuff (Frost Bomb),
and tune it per map, zone and boss fight. Binding limits: advice text
only, never input to the game (CLAUDE.md game ToS floor, decision 0003);
no own calc engine, every number from PoB through the bridge or from the
cached snapshots (decisions 0004, 0022, 0024, 0083); zone and boss facts
only from the decision 0043 sources; nothing copied from other tools.

## Findings

### F1. What the bridge reads today

- `outputs` returns the numeric and boolean keys of
  `build.calcsTab.mainOutput`, which is the MAIN skill's output only
  (server/al/theorycraft/bridge.lua, handler "outputs"; read 2026-11-29).
  Tables are dropped, so PoB's per-skill table `SkillDPS` never reaches
  the core.
- `main_skill` returns the main skill's name and PoB's disable verdict;
  `support_fit` walks `env.player.activeSkillList` and reports which
  linked supports PoB put in each skill's effectList (bridge.lua; decision
  0081 KINDLER-SUPPORT-FIT).
- calcwire.OUTPUT_KEYS asks only FullDPS, CombinedDPS, TotalDPS,
  TotalDotDPS, TotalEHP and the EHP parts (server/al/theorycraft/
  calcwire.py, 2026-11-29).

### F2. What PoB computes per active skill

- `calcs.calcFullDPS` loops every active skill whose socket group has
  `includeInFullDPS`, sets `fullEnv.player.mainSkill`, runs
  `calcs.perform` and records `{name, dps = TotalDPS, count, trigger,
  skillPart}` into `fullDPS.skills`, stored as `output.SkillDPS`
  (src/Modules/Calcs.lua, calcFullDPS; pinned commit, read 2026-11-29).
  Only TotalDPS per skill is kept; duration, cooldown and area are not.
- For the main skill, CalcOffence.lua sets, among others: `Duration`,
  `DurationSecondary`, `Cooldown`, `EffectiveCooldown`, `CastRate`,
  `Speed`, `HitSpeed`, `AreaOfEffectRadius` and `...Metres`, `ChainMax`,
  `ProjectileCount`, `PierceCount`, `HitChance`, `CritChance`,
  `AverageHit`, `TotalDPS`, and the ailment modifiers `ChillDurationMod`,
  `FreezeDurationMod`, `ShockStackCount` (grep of `output.<key> =` in
  src/Modules/CalcOffence.lua, 2026-11-29). Costs are `ManaCost`,
  `LifeCost`, `ESCost`, `RageCost` (src/Modules/*.lua, 2026-11-29).
- The main socket group comes from the build XML: `<Build
  mainSocketGroup="n">` (or `mainSkillIndex`) is read at load
  (src/Modules/Build.lua line 1118, 2026-11-29); each skill group's
  `enabled` and `includeInFullDPS` attributes are read from `<Skill>`
  (src/Classes/SkillsTab.lua line 306). So every skill's own output is
  reachable WITHOUT a bridge change: load a copy of the XML with another
  `mainSocketGroup` and call `outputs` (the Kindler route, decision 0081,
  already loads composed XML through `load_build`).
- PoB's skill data carries the facts a rotation needs as data, not as
  logic: Frost Bomb has `cooldown = 6`, `storedUses = 1`, skill types
  Duration, Cooldown, Orb, DetonatesAfterTime, and the description "Each
  pulse inflicts Elemental Exposure"; Orb of Storms has types Orb,
  Duration, Sustained, Chains, Limit (src/Data/Skills/act_int.lua,
  entries FrostBombPlayer and OrbOfStormsPlayer, 2026-11-29). The same
  tags reach AshLight through the cached repoe-fork gem_tags and
  gem_details (decision 0083 DATA-GEMS-SNAP), which is the permitted
  route for tags; PoB's Lua stays the calc.

### F3. How PoB values a debuff such as Frost Bomb's exposure

- PoB sets `Condition:CanApply<Element>Exposure` only when some active
  skill in `env.player.activeSkillList` has `<Element>ExposureChance` or
  the `InflictExposure` flag (src/Modules/CalcPerform.lua, the
  hasExposureSource block, 2026-11-29).
- The config options `conditionEnemyFireExposure`, `...Cold...`,
  `...Lightning...` apply -20% resistance only under that flag
  (`ifFlag = "Condition:CanApply<Element>Exposure"`, and the mod carries
  an ActorCondition on the same var; src/Modules/ConfigOptions.lua lines
  1866-1873, 2026-11-29).
- So PoB itself attributes the exposure to the skill: with the config
  checked, a build whose Frost Bomb group is enabled gets the -20%, and
  the same XML with that group `enabled="false"` does not. The
  difference in the damage skill's TotalDPS is PoB's own number for "what
  keeping Frost Bomb up is worth", the same subtraction of two PoB outputs
  that decision 0024's deltas already make.
- Shock and chill are NOT flag-gated: `conditionEnemyShocked` and
  `conditionEnemyChilled` are plain assumptions the player ticks
  (ConfigOptions.lua lines 1790, 1834). Their value cannot be attributed
  to one skill by an ablation; AshLight keeps the build's own setting and
  never ticks them.

### F4. Situation inputs PoB already models

- `enemyIsBoss` (None / Boss / Pinnacle / Uber; ConfigOptions.lua line
  1964) switches PoB's own boss defaults (its tooltip text lives in
  src/Modules/Data.lua `data.enemyIsBossTooltip`).
- `enemyLightningResist`, `enemyColdResist`, `enemyFireResist`,
  `enemyChaosResist` (lines 2147-2156), `enemyLevel` (line 1960),
  `multiplierNearbyEnemies` (line 1104).
- ConfigTab:Load reads `<Input name=... number|string|boolean>` from the
  XML (src/Classes/ConfigTab.lua, Load, 2026-11-29), so a situation is a
  set of Input lines in the composed XML, applied by PoB's unmodified
  load. No bridge command is needed for it.
- PoB models one target. There is no PoB number for "damage to a pack":
  area radius, chains and projectile counts are PoB outputs, but turning
  them into a pack damage figure would be an own calc. A pack ordering
  must be a sort over PoB numbers and snapshot tags, never a formula.

### F5. What AshLight may know about the situation

- Client.txt: the area id and area level of each zone entry, town and
  hideout, map entry (decisions 0003, 0020, 0029; state.py zone fields).
  No line says "swarmed" or "boss fight started"; boss speech lines may
  exist in PoE2 logs but none is verified in this tree (UNVERIFIED; the
  parse ledger, decision 0071, is the only way to find one).
- The guide's `boss` entry gives the boss's damage element, authored for
  2 zones today (server/al/data/zone_guide.json, `boss.element`, 2 hits on
  2026-11-29). It describes what the boss deals, not its resistances, so
  it changes a defence hint (decision 0039), not the skill order.
- The waystone press (decision 0030) gives the map's mod lines from the
  item text; mod lines that name monster resistances can map to PoB's
  `enemy<Element>Resist` inputs through an authored rule table, values
  taken from the line. The press is a manual hotkey press, so this is
  allowed (decision 0003); the link from a pressed waystone to the map
  entered next must be a time rule, labelled, never a guess of which
  waystone was used.
- Nothing else: no screen read outside the press, no memory, no monster
  count. "Swarmed" is therefore the player's own judgement; AshLight can
  only show the pack line beside the boss line.

### F6. Where it can show

- Play is a fixed cockpit of 7 regions with no scroll (decision 0075).
  Region C holds the zone guide plus up to 3 hint rows and is full in a
  guided zone (design 0001, region padding note "so a full guide fits its
  track"). Region I (360 px full) already swaps by itself between the
  item card and the Next up view in the push hook, held 20 s by a fresh
  item check (decision 0092 item 8). A third holder there keeps the
  tracks unchanged.
- The overlay stays 2 HUD lines plus one card slot (decision 0075 item
  7); a new holder needs a decision 0014 amendment. A rotation is a
  standing instruction, not a moment, and fits the dashboard better.

### F7. Budgets

- R7 (decision 0024, amended 2026-11-18): load 1.5 s, reload 1 s, a warm
  item check 12 s; luajit peak 768 MB. A rotation read is N reloads plus N
  `outputs` calls (one per skill per situation, plus one per ablated
  setup skill). At the measured 0.3 s reload (R7 line) a 6-skill build in
  2 situations with 3 ablations is about 15 loads, about 5 s. It must
  therefore run off the press path, on its own daemon worker after a
  build change, cancelled by a press (the decision 0081 / 0093 worker
  pattern), with the calc idle reaper (TC-CALC-IDLE) unchanged.

## Design options weighed

1. Bridge command that loops activeSkillList and calls calcs.perform per
   skill (copying calcFullDPS's loop into bridge.lua): one call, faster,
   but it re-implements PoB's environment rebuild in our Lua and widens
   the lockdown review. Rejected for v1.
2. Composed XML per skill and per situation through the existing
   load_build / outputs / main_skill commands: no bridge change, PoB's
   own load does every switch, slower but bounded. Chosen.
3. An own rotation simulator (casts per second, uptime percentages,
   pack damage): forbidden (decision 0004, no own calc engine).
4. Live situation detection from the screen: forbidden (decision 0003).

## Recommended design (decision 0100)

- Read: per enabled skill group, PoB outputs of that skill as main skill
  under two situations, "packs" (enemyIsBoss None) and "boss" (Boss, or
  Pinnacle for an area the snapshot marks pinnacle; never guessed),
  plus the waystone resist inputs while a map is linked.
- Value of a setup skill: PoB TotalDPS of the top damage skill with that
  skill's group enabled minus disabled, only for flag-gated conditions
  (exposure), at most 4 setup skills (those with a PoB Duration or
  Cooldown output and the lowest own TotalDPS).
- Order: (1) keep up: setup skills whose value clears the 1 percent
  sidegrade band of decision 0024, line "Keep <skill> up: recast every
  <PoB Duration or Cooldown> s"; (2) boss: the highest PoB TotalDPS skill
  under "boss"; (3) packs: skills with an Area, Chaining or Projectile
  snapshot tag ordered by PoB TotalDPS under "packs". Sorts and the
  existing band only; no number is shown that PoB did not produce.
- Show: a third holder "Rotation" in region I, taking the region by
  itself on a zone entry into a map or a guided boss zone (no timer),
  held by a fresh item check like Next up; 3 rows of at most 52
  characters. Overlay unchanged.

## Risks

- ToS: none found while the advice stays text and the only reads are
  the log, the hotkey press and PoB. A "press now" cue timed to the
  player's casts would need cast detection AshLight does not have and
  must never get (decision 0003): rotation lines carry no timer.
- No-own-calc: the ordering rule and the 1 percent band are AshLight
  rules over PoB numbers (precedent: the 0024 blend); a pack "damage"
  figure, an uptime percentage or a cast-per-second plan would be own
  calc and are out.
- Data: boss resistance comes only from PoB's enemyIsBoss defaults;
  per-boss facts wait for an allowed source (decision 0043). Shock and
  chill value cannot be attributed (F3).
- Budget: about 15 loads per build change; capped and off the press.

## Open questions

- Q1: Does PoE2 write a boss-encounter line to Client.txt? Only the
  ledger can tell (decision 0071); until then the boss line always shows
  beside the pack line in a boss zone.
- Q2: Which snapshot field marks a pinnacle arena? Checked by the data
  package against world_areas; absent means "Boss".

## Sources

- Path of Building Community (PoE2) source at the pinned commit,
  https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/tree/7d6f530cbdab20389ff8bc6ba97a37ac27f74e41
  (src/Modules/Calcs.lua, CalcOffence.lua, CalcPerform.lua, Build.lua,
  ConfigOptions.lua, Data.lua; src/Classes/ConfigTab.lua, SkillsTab.lua;
  src/Data/Skills/act_int.lua), read as text from the hash-pinned sidecar
  checkout (config/tc_pins.json, content_sha256 verified at setup),
  accessed 2026-11-29. MIT licence; studied, nothing copied.
- AshLight: server/al/theorycraft/bridge.lua, calcwire.py, zoneguide.py,
  waystone.py; server/al/data/zone_guide.json; decisions 0003, 0004,
  0024, 0075, 0092; design docs/design/0001-design-system.md; read
  2026-11-29 at commit c1062bf2.
- Adjudicator ruling 2026-11-29 (P1 to P5), recorded in decision 0100.
