# 0076 - Path of Building PoE2 v0.25.0 and v0.26.0: what AshLight must adopt

Date: 2026-12-17. Row: RES-POB-0-26-CHANGES. Verdict: the bridge and the
import XML need no change; NO change to the ToS floor. One live defect came
in with the v0.26.0 pin (shield augments, F1) and two gaps came from PoE2
1.0 itself (third weapon set, F2; pob.codes links, F3). Three rows proposed.

## 1. How it was read

- Changelogs, release record and 14 pull request texts through
  `python tools/webfetch.py get` (decision 0050), accessed 2026-12-17; URLs
  in section 6.
- Code claims ("pinned v0.26.0", "v0.25.0") come from the two unmodified
  checkouts setup had already put in the AL sidecar `Cache\pob2`: commits
  9a094f80 (v0.25.0) and 3d6df1a6 (v0.26.0, the pin in
  config/tc_pins.json). They were compared as text; no PoB code was run.
- Not covered: code of v0.23.1 and v0.24.0 is not in the cache, so every
  v0.25.0 entry is judged from its changelog line and the v0.25.0 and
  v0.26.0 code, not from a diff. The pin skipped v0.24.0 (decision 0004 pin
  log); its entries are outside this row and were not judged.
- v0.26.0 was the latest release when read (REL).

## 2. Findings

F1. Shield types and traps (#2748, #2749). ROW TC-SHIELD-TYPES-1-0.
- PoE2 1.0 "separated all shields into 4 types. Buckler, Targe, Crest
  Shield, and Tower Shield" (P2748).
- src/Data/ModRunes.lua, parsed by AshLight's own pobtext.parse_augments:
  v0.25.0 has a "shield" slot key on 14 augments; v0.26.0 has none, and has
  "tower shield" (15), "targe" (16), "crest shield" (15) and "buckler" (18)
  instead. New keys too: "dagger", "trap" and the sword keys.
- server/al/theorycraft/augment.py CLASS_KEYS still maps "shields" to
  ("armour", "shield"). With the v0.26.0 pin a shield press therefore ranks
  only the general "armour" rows; the shield-only augments are silently
  missing. The drift guard (tests/test_tc_pob_drift_guard.py) pins the
  augment COUNT, not the slot keys, so it stayed green.
- The cached repoe-fork 1.0 base_items.json (read locally, the decision
  0009 snapshot) names the item classes TowerShield, Targe, CrestShield,
  Buckler and TrapTool; it has no Shield class.
  evaluate.slots_for_class answers no slot for "Tower Shields", "Targes",
  "Crest Shields" and "Traps", so if the game's "Item Class:" line uses
  such names the item check compares nothing. UNKNOWN: the exact line in
  the 1.0 client; no 1.0 shield or trap copy is in the repo. The row must
  accept the old and the new names.

F2. Third weapon set (#2684). ROW TC-WEAPON-SET-3.
- PoB saves the set index and a third set's tree nodes as a WeaponSet3
  child of Spec (pinned src/Classes/PassiveSpec.lua), and its gear as
  "Weapon 1 Set 3" / "Weapon 2 Set 3" (src/Classes/ImportTab.lua slotMap,
  GGG inventory ids Weapon3 / Offhand3).
- server/al/theorycraft/model.py _spec_sets reads only WeaponSet1 and
  WeaponSet2 (checked: a spec with three sets gives two). The nodes stay in
  the build; only their set is lost, so progression.py counts sets 1 and 2
  only.
- charjson.py writes WeaponSet3 nodes but its SLOTS table has no Weapon3 /
  Offhand3, so pasted character JSON loses third-set weapons.
- treeurl.py writes a set byte only for sets 1 and 2. UNKNOWN whether the
  game's link accepts 3: leave the byte out, as now.
- The calc is not affected: PoB loads the player's own XML.

F3. pob.codes share links (#2641). ROW TC-URL-POBCODES (blocked).
- PoB now offers pob.codes for import and export: link
  https://pob.codes/b/<id>, raw code https://api.pob.codes/<id>/raw (pinned
  src/Modules/BuildSiteTools.lua; P2641). The code format is unchanged, so
  codec.py needs nothing.
- server/al/theorycraft/shareurl.py refuses such a link today ("host not
  allowed: pob.codes"). Pasting the code itself works.
- GAP: webfetch.py refuses both hosts (decision 0050), so their terms,
  robots file and real answer are unread. Not worked around.

F4. `.build` export ids (#2730). Recorded no.
- PoB v0.25.0 wrote display names where the game wants PassiveSkills ids;
  v0.26.0's 1_0 tree carries the ids. AshLight never used PoB's table:
  buildfile.py takes the id from GGG's export (decision 0034).
- Cross-check: all 5422 nodes with an id in the v0.26.0 1_0 tree are in the
  cached GGG export with the same id string, 0 differ. This does not
  explain the refused file of TC-BUILDFILE-LIVE-FIX.

F5. Tree data and variant nodes (#2699, #2760, #2818). Recorded no.
- The 1_0 tree has the same 7290 entry ids in both releases. AshLight draws
  and resolves nodes from GGG's export, not PoB's tree.lua (treedata.py).
- A build that lists only allocated ids now gets its multiple-choice nodes
  restored by PoB on load (PassiveSpec RestoreVariantsFromAllocations), so
  charjson.py's XML gains this with no change.

F6. Item and build loading (#2675, #2762, #2761, #2652, #2784). Recorded no.
- A copied item whose "Grants Skill:" lines sit in their own section no
  longer loses mods PoB cannot parse; saved rolls on items with runes load
  on the right line; a removed stat set no longer crashes a load. All three
  happen inside PoB on bridge.lua's load_build / set_item path, whose names
  (loadBuildFromXML, new("Item"):Item, NormaliseQuality, GetPrimarySlot)
  are unchanged. HeadlessWrapper.lua is identical in both releases.
- PoB ships 29 renames of base types (src/Data/RenamedBases_1_0.lua) and
  resolves old names itself. None of the old names is in server/, and none
  is in the cached 1.0 base_items.json, so an old build's popover leaves
  the base facts out, as decision 0083 asks (unknown omitted). A rename
  table of our own is not needed.

F7. Renamed and new outputs (#2733, #2734, #2764). Recorded no.
- "Darkness" became "Nightguard" in outputs and config; no AshLight file
  names either. PoB converts an old saved input itself (ConfigTab.lua).
- Guard is a manual config number that counts into TotalEHP; calcwire.py
  reads TotalEHP, so it is included with no change. A wrong number typed in
  PoB raises EHP, like any other PoB config value.

F8. Prospero's Coin slots (#2732). Recorded no.
- New slots "Prospero's Coin 1" / "2", usable only with one passive. The
  cached base_items has 2 released bases and pinned Uniques/coin.lua is
  empty. An item check on one gives no comparison, which is honest.
  Reopen if a player asks or coin items become common.

F9. Text data read by AshLight (#2752 and the 1.0 data update). Recorded no.
- TradeSiteStats.lua, WorldAreas.lua, Gems.lua, ModRunes.lua,
  ConfigOptions.lua and the Uniques files changed content; the pin move
  re-hashed them (commit eeadc39a). Apart from F1's keys the parsers read
  them as before: the three exposure gates are equal, and all 42 gem names
  used by the Kindler templates exist in v0.26.0 (39 in v0.25.0).
- #2752 is about PoB's own trade categories; AshLight's link sets no
  category from PoB (server/al/tradestats.py reads stat ids only).

## 3. Every entry, with its ruling

F1 to F9: see section 2. Other codes, each a recorded no:
- C: PoB's own calculation or mod parsing. AshLight reads PoB's outputs and
  never recomputes them (decision 0004), so it arrives with the pin.
- U: PoB's window, reports, trader or crafting. The bridge calls none of it.
- D: data only, re-hashed by the pin move; same shape.

Each line's source is the changelog named in the heading (section 6), which
links the pull request of that number.

v0.26.0 (C26):

- (no number) Update new base types, modifiers, and skills: F1, F6, F9 and D
- #2710 Add support for updated 1.0 passive wording: C
- #2715 Show only the selected Warband's passives on Master at Arms: U
- #2729 Add support for Companion Revival Time: C
- #2708 Add support for `attack area of effect` and `movement speed penalty per skill type`: C
- #2709 Add support for 1.0 capped scaling and 8-second hazard trigger passives: C
- #2701 Add support for new Keystone "Withering Disintegration": C
- #2713 Add support for Cat O' Nine Tails thorns damage percent of life parsing: C
- #2732 Add support for Prospero's Blade and Coins: F8
- #2733 Add support for Guard: F7
- #2734 Add support for flask-based Guard gain sources: F7
- #2727 Add the 1.0 Decay debuff: C
- #2749 Add support for trap crafting and import: F1
- #2752 Fix trade categories for 1.0: F9
- #2771 Add support for Hand Wraps defences per 2 player levels: C
- #2806 Add support for Knight and Master at Arms ascendancy wording: C
- #2774 Add support for 1.0 Brutality: C
- #2737 Fix Bone Shrapnel and Frozen Spite crashing Full DPS calculations: C
- #2745 Fix several crashes involving skill gems, searches and Charm Limit: U
- #2722 Fix modifiers without sources in breakdowns: C
- #2784 Fix crash when loading builds with removed skill stat sets: F6
- #2769 Report unrecognised skills and supports on character import: U
- #2793 Show multiple choice description when nothing is selected: U
- #2717 Update Twister hit rate to not scale with attack speed: C
- #2616 Fix Gem Studded not accepting equally numerous gems and only affecting mana cost: C
- #2812 Apply additional base attack time to several skills: C
- #2687 Fix support granted skills gaining corruption level of the supported gem: C
- #2622 Fix Flicker Strike granting attack speed to the first hit: C
- #2603 Fix charged staff not being limited to quarterstaff attacks: C
- #2748 Fix runes for new shield types: F1
- #2804 Fix Living Bomb being an item skill: C
- #2818 Fix import of multiple choice variant nodes: F5
- #2764 Rename Darkness to Nightguard: F7
- #2718 Fix nil index for gems with Vaal in their id but no secondary effect: C
- #2730 Fix .build export using wrong passive IDs: F4
- #2721 Fix `tracePath` being lost when allocating attributes via popup: U
- #2719 Fix calculation failing when trap or remote mine limit constants are missing: C
- #2675 Fix unsupported mods being dropped when pasting items with a granted skill section: F6
- #2760 Fix Abyssal Lich nodes missing: F5
- #2790 Fix hyphenated gem names being dropped when pasting: U
- #2762 Keep mod rolls on items with runes when loading a build: F6
- #2761 Fix equipment and character import issues following the 1.0 data export: F6

v0.25.0 (C25):

- #2699 Add 1.0 passive tree: F5
- #2684 Add support for a third weapon set: F2
- #2659 Update Critical Weakness for 1.0: C
- #2658 Update Withered for 1.0: C
- #2692 Update Inevitable Crits for 1.0: C
- #2706 Add support for many 1.0 mods and conditions: C
- #2662 Update Fully Broken armour to 25%: C
- #2680 Add support new Keystone Arcane Archery: C
- #2698 Add partial support for new Keystone "Trarthan Ingenuity": C
- #2652 Add support for Runeforged items with different stats but the same name: F6
- #2583 Add missing Runeforged quarterstaff bases: D
- #2641 Add pob.codes build sharing support: F3
- #2639 Support added attack damage of any type equal to % of maximum Life: C
- #2640 Support resistances per equipped item with a resistance modifier: C
- #2638 Add support for elemental and minion damaging ailment magnitude mods: C
- #2589 Implement support for PoE2 triggers: C
- #2626 Add support for PoE2 leech calculation, breakdowns, and mod parsing: C
- #2678 Add support for various Unique mods: C
- #2681 Add support for Tetzlapokal's Desire Life recharge: C
- #2676 Add the Talisman attack to Manifest Weapon: C
- #2671 Support Grasping Mail properly: C
- #2669 Allow catalysts to be used on unique jewels: C
- #2555 Add per damage type Max Hit to power stat options: U
- #2613 Add support for Selfless Remnants: C
- #2690 Add Empowered Sparks II: C
- #1665 Add Traveler's Wisdom Support: C
- #2636 Compare tab: pin calcs breakdowns, fix items scroll height, show jewels in item sockets: U
- #2630 Highlight nodes allocated in a different weapon set in tree comparisons: U
- #2637 Mark config conditions that something else already grants: U
- #2682 Set gem colour to normal if missing for skill select: U
- #2672 Add in-game Ctrl+Shift+Click shortcut for weapon sets: U
- #2668 Highlight same name nodes like the official site tree: U
- #2644 Apply Mana Tempest extra lightning damage to spells: C
- #2643 Fix Spell Totem and Ancestral Bond totem limit: C
- #2633 Fix Bitter Dead damage not using spell and area flags: C
- #2621 Fix chill and slow magnitude on bosses: C
- #2620 Fix some incorrect calculations of More modifiers: C
- #2559 Fix Node Power giving nodes another node's score: U
- #2697 Fix Mana Cost on Archmage: C
- #2695 Fix power report correctness when factoring in Armour Break: U
- #2660 Fix Innervate and Ice Bite I/II leaking global base Duration: C
- #2628 Fix Herald of Blood explosion ignoring Attack AoE and Attack Area Damage mods: C
- #2610 Fix stale crafted affixes when affix limits shrink: U
- #2629 Fix uniques losing their first mod when added from the unique database: U
- #2646 Fix gem group count warning persisting on builds with no skills: U
- #2645 Fix minimap drawing background on wrong layer: U
- #2635 Fix accuracy breakdown crash for distances and hit chances with unexpected length: C
- #2694 Fix Inspiring Ally permanently tagging the player's skill as CreatesCompanion: C
- #2691 Calculate EHP for the Max Hit power stats: U
- #2679 Improve speed of Node Power calculation: U
- #2673 Improve tree report performance: U

## 4. Numbers that moved

The pin log (decision 0004, 2026-12-17) already records the reference build:
CombinedDPS -11.29%, FullDPS -2.16%, Life -1.43%, TotalEHP -0.75%. The GUI
read is owed by POB-GUI-REF-V0-26-0. Nothing here adds to it.

## 5. Unknown

- The 1.0 client's "Item Class:" text for the three shield types and traps.
- Whether the version 7 tree link accepts weapon set 3.
- pob.codes terms, robots file and raw answer.
- The effect of v0.24.0, never pinned and never reviewed.

## 6. Sources (all accessed 2026-12-17)

- C25 https://raw.githubusercontent.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/v0.25.0/CHANGELOG.md
- C26 https://raw.githubusercontent.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/v0.26.0/CHANGELOG.md
- REL https://api.github.com/repos/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases/latest
- P<number> https://api.github.com/repos/PathOfBuildingCommunity/PathOfBuilding-PoE2/pulls/<number>
  for 2641, 2652, 2675, 2684, 2730, 2733, 2737, 2748, 2752, 2760, 2761,
  2762, 2764 and 2784.
- Refused by `webfetch.py check`: https://pob.codes/ and
  https://api.pob.codes/ (host not allowed).
