# 0021 - PoE2 1.0 launch readiness (2026-12-11)

All sources accessed 2026-11-17. Extends 0018 section 1 (patch / league
state) and 0017 (PoB drift). Feeds ROADMAP row UTIL-1.0-POST. Official 1.0
patch notes are NOT published yet; every content figure below is from the
ExileCon 2026 reveal (2026-11-07/08) as reported by outlets that cite the
official forum, Steam page and the official X account. Re-check against the
patch notes when they appear (typically days before launch).

## 1. What is announced

- Date and model: 1.0 leaves Early Access and goes free-to-play on
  2026-12-11 (PST), PC, PS5 and Xbox Series X|S; exact launch hour not
  announced
  (https://www.keengamer.com/articles/news/path-of-exile-2-adds-the-shadow-and-conquerors-of-wraeclast-league-at-its-december-11-launch/ ,
  https://www.poe-vault.com/poe2/news/path-of-exile-2-launches-free-to-play-on-december-11 ,
  accessed 2026-11-17).
- Acts: Acts 5 and 6 finish the campaign, "24 new areas and 18 major
  bosses", ending with a return to Oriath; the endgame gets a new story arc
  and "Atlas progression refinements" (keengamer, same URL, accessed
  2026-11-17). Area names and internal area ids: NOT published.
- Classes: Shadow ("a dagger and trap specialist focused on stealth") and
  Duelist ("the game's first sword class"); 10 of 12 planned classes at
  launch, the last two after launch (keengamer, accessed 2026-11-17).
  Ascendancy names: reported as Assassin / Infiltrator (Shadow) and Knight
  (Duelist, a second one later); outlets conflict - UNVERIFIED
  (https://www.iggm.com/news/poe-2-1-0-conquerors-of-wraeclast-league-shadow-duelist-major-updates-explained ,
  search snippet, accessed 2026-11-17).
- League: "Conquerors of Wraeclast", a siege league: recruit mercenaries,
  place troops before each fight, 23 army battles in the campaign, an
  endgame stronghold and sieges of rival factions' castles (keengamer,
  accessed 2026-11-17); factions contest "sections of the Atlas"
  (https://www.poe-vault.com/poe2/news/conquerors-of-wraeclast-explained-path-of-exile-2s-1-0-league-has-you-raise-an-army ,
  search snippet, accessed 2026-11-17).
- Other: 40 new uniques, 70 revamped uniques, "an overhaul of the passive
  skill tree", balance pass, more support gems
  (https://www.cheatcc.com/articles/path-of-exile-2-sets-december-11-for-1-0-adding-acts-5-and-6-and-two-classes/ ,
  search snippet; page itself returned 403; accessed 2026-11-17).
- League end: Forbidden Rites and Runes of Aldur close at the 1.0 launch,
  per GGG's 2026-08-31 FAQ as reported; whether characters migrate to
  Standard is not stated - UNVERIFIED
  (https://www.playnews.gg/en/guides/path-of-exile-2-forbidden-rites-runs-for-98-days-not-a-month-ggg-s-faq-contradicts-our-august-28-reading ,
  https://timesaver.gg/blog/poe2-1-0-wipe-currency-characters-what-happens ,
  search snippets, accessed 2026-11-17).
- In-game death summary: a third-party article saw a "show death summary"
  button in a GGG performance video and guesses it is for 1.0 - speculation
  only, UNVERIFIED
  (https://www.mmoexp.com/News/path-of-exile-2-1-0-patch-notes-new-classes-death-recap-swords-daggers-and-more.html ,
  accessed 2026-11-17).

## 2. Impact on AshLight

- Client.txt: no announcement touches the log. New lines are likely from
  the league (army battle / siege NPC dialogue, stronghold scene names) and
  Acts 5-6 scenes; nothing known about formats. The debug sink (0002
  section 4) catches them without code changes; review it on launch day.
- Act ids: acts.py already reads `G5_` / `G6_` as Act 5 / 6 (UTIL-1.0-READY,
  done). The real 1.0 prefixes are UNVERIFIED until a live log; the
  return-to-Oriath area may use another prefix.
- Classes: charjson.BASE_CLASSES has Duelist / Shadow; ASCENDANCY_CLASS
  lacks the 1.0 ascendancies (names unverified, add from patch notes or
  the GGG tree export).
- Passive tree overhaul: the build-time GGG tree export snapshot
  (github.com/grindinggear/poe2-skilltree-export) and the id_match guard
  (DATA-TREE-IDS, 0015) must be re-run; old PoB codes may reference removed
  nodes (MATH-POB-DRIFT-GUARD fails loudly, decision 0028).
- poe.ninja: "The first entry is the current temporary challenge league"
  (https://poe.ninja/docs/api , accessed 2026-11-17). ninja.py re-reads the
  league every 6 h and within the hour after a 404 / empty overview
  (UTIL-1.0-READY), so the new league is picked up on day 1; the first
  hours will have few listings (thin-market rules apply).
- PoB-PoE2: latest release still v0.23.1 (2026-07-28), no 0.5.5 or 1.0
  release (https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases ,
  accessed 2026-11-17). A 1.0 PoB release will likely land days after
  launch; TC-PIN stays on HOLD until then (0017), and the calc component
  degrades to "PoB not current" meanwhile.
- Free-to-play: many new players; levelling helpers (HUD-ACT, pace) and the
  first-run path gain value.

## 3. UTIL-1.0-POST checklist (copied into the ROADMAP row)

1. Read the 1.0 patch notes when published: act / area names, ascendancy
   names, chat or log changes, filter syntax changes.
2. Launch day: read the debug sink of the first 1.0 Client.txt; add a
   fixture for every new system line shape (league battles, stronghold,
   Acts 5-6 scenes, death summary if any).
3. Confirm the Act 5 / 6 area-id prefixes and the return-to-Oriath id
   live; fix acts.act_of if not `G5_` / `G6_`.
4. Refresh the repoe-fork world_areas snapshot (build step, decision 0009)
   so Acts 5-6 get zone levels.
5. Add the 1.0 ascendancies to charjson.ASCENDANCY_CLASS.
6. Refresh the GGG passive tree export snapshot and re-run the id_match
   guard (tree overhaul).
7. Confirm poe.ninja lists the new league first and the price card label
   switches within 1 h.
8. When PoB-PoE2 ships a 1.0 release: run TC-DRIFT, bump config/tc_pins.json
   (decision 0018).

## 4. Launch-day read-back (2026-12-11, UTIL-10-NOTES-REDO)

Runbook step 1. Read on 2026-12-11 with web data on, every fetch through
`python tools/webfetch.py get` (decision 0050 allow-list, AshLight
User-Agent). No operator-pasted patch notes were available, so the game
facts below come only from public non-GGG repositories and GGG's two
developer docs pages; anything else stays UNVERIFIED. Detail and the
per-item verdicts: research 0074 section 6.

Launch state: no allowed source shows PoE2 1.0 live at the time of this
read. GGG's tree export head is titled "1.0.0 preview" (watcher metadata
record, commit 73854d1d, 2026-12-11T00:09:41Z) and its 1.0.0 tag sits on
that preview; GATE-POE2-10 had flipped on it at 00:01 local and was
re-opened (GATE-PREVIEW-CHECK, tools/watch_sources/launch.py).

Verified (source, accessed 2026-12-11):
- PoB-PoE2 v0.25.0 "Release 0.25.0", published 2026-12-11T12:29:48Z, not a
  prerelease; section "1.0 Updates": 1.0 passive tree (#2699), a third
  weapon set (#2684), Critical Weakness / Withered / Inevitable Crits
  updated for 1.0, "many 1.0 mods and conditions" (#2706), Fully Broken
  armour to 25% (#2662), new keystones Arcane Archery (#2680) and
  Trarthan Ingenuity (partial, #2698); also pob.codes sharing (#2641)
  (GitHub API releases/tags/v0.25.0 and raw CHANGELOG.md). v0.24.0
  (2026-12-08) added the PoE2 BuildPlanner (.build) export (#2432).
- PoB-PoE2 PR #2699 (merged 2026-12-11T05:23:42Z) says GGG published the
  official export as release 1.0.0 of grindinggear/poe2-skilltree-export;
  PoB loads it as tree version `1_0`: 5422 nodes, 1326 notables, 38
  keystones, 26 ascendancies, "including the new Assassin, Infiltrator,
  Knight and Master at Arms", 10 classes with ascendancies. Export format
  changes it names: the global `edges` array and `node.edges` are gone,
  arcs live in `node.connections` ({to, orbit, orbitX, orbitY});
  `unlockConstraint` is no longer Oracle-only; constraint ids 19007, 19993
  and 20051 are missing from the export; sprites are .webp. New 1.0
  mechanics PoB cannot parse yet: Infusions, Surpassing chance, Boosted
  skills, Ambush (15.8 percent of stat lines unparsed). Game data (gems,
  items, mods) was not updated in that PR (GitHub API pulls/2699).
- repoe-fork/poe2: master head 4eb02627 "[skip ci] Version 0.5.5.10"
  (2026-11-29), no tags: no 1.0 data yet, so no Act 5 / 6 world_areas
  (GitHub API commits/master and tags).
- GGG Data Exports page: PoE2 still lists only the passive tree export
  (github.com/grindinggear/poe2-skilltree-export); no 1.0 note
  (https://www.pathofexile.com/developer/docs/data).
- GGG API Reference: still "There are currently limited APIs that return
  PoE2 game information"; a keyword scan found no 1.0 entry
  (https://www.pathofexile.com/developer/docs/reference).

Impact to check (no row filed here; the carriers are UTIL-10-DATA and
UTIL-10-LOG):
- Tree snapshot and id_match: the export's `edges` removal and the new
  `node.connections` shape must be handled by the snapshot reader
  (runbook step 7); the export is a preview until GGG's head drops the
  word.
- Ascendancy names (runbook step 6): the four names above are verified;
  their base classes are not stated by any source read here.
- PoB pin (runbook step 8 / TC-DRIFT): v0.25.0 is the first release with
  the 1.0 tree; the pin moves only through `tc_drift.py apply` after a
  live-green trial (decision 0025).
- A third weapon set: swap and slot code that assumes two sets needs a
  check once a 1.0 PoB export is in hand.

Still UNVERIFIED (needs the operator's pasted 1.0 patch notes or a live
log): Act 5 / 6 area names and ids (G5_ / G6_ prefixes, the
return-to-Oriath id); ascendancy-to-class mapping; chat, log and filter
syntax changes; whether the display mode is still "Windowed
Fullscreen"; the league name and mechanics; the unique counts; league
end and Standard migration; the death summary; the launch hour.

## Sources

- https://www.keengamer.com/articles/news/path-of-exile-2-adds-the-shadow-and-conquerors-of-wraeclast-league-at-its-december-11-launch/ (accessed 2026-11-17)
- https://www.poe-vault.com/poe2/news/path-of-exile-2-launches-free-to-play-on-december-11 (search snippet, accessed 2026-11-17)
- https://www.poe-vault.com/poe2/news/conquerors-of-wraeclast-explained-path-of-exile-2s-1-0-league-has-you-raise-an-army (search snippet, accessed 2026-11-17)
- https://www.iggm.com/news/poe-2-1-0-conquerors-of-wraeclast-league-shadow-duelist-major-updates-explained (search snippet, accessed 2026-11-17)
- https://www.cheatcc.com/articles/path-of-exile-2-sets-december-11-for-1-0-adding-acts-5-and-6-and-two-classes/ (search snippet, accessed 2026-11-17)
- https://www.playnews.gg/en/guides/path-of-exile-2-forbidden-rites-runs-for-98-days-not-a-month-ggg-s-faq-contradicts-our-august-28-reading (search snippet, accessed 2026-11-17)
- https://timesaver.gg/blog/poe2-1-0-wipe-currency-characters-what-happens (search snippet, accessed 2026-11-17)
- https://www.mmoexp.com/News/path-of-exile-2-1-0-patch-notes-new-classes-death-recap-swords-daggers-and-more.html (accessed 2026-11-17)
- https://poe.ninja/docs/api (accessed 2026-11-17)
- https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases (accessed 2026-11-17)
- https://api.github.com/repos/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases/tags/v0.25.0 (accessed 2026-12-11)
- https://raw.githubusercontent.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/dev/CHANGELOG.md (accessed 2026-12-11)
- https://api.github.com/repos/PathOfBuildingCommunity/PathOfBuilding-PoE2/pulls/2699 (accessed 2026-12-11)
- https://api.github.com/repos/repoe-fork/poe2/commits/master and /tags (accessed 2026-12-11)
- https://www.pathofexile.com/developer/docs/data (accessed 2026-12-11)
- https://www.pathofexile.com/developer/docs/reference (accessed 2026-12-11)
