# 0043 - Live zone guide and quest tracker

Date: 2026-11-17. Row ZONE-GUIDE. Inputs: CLAUDE.md "Game ToS floor",
decisions 0003 (read policy), 0009 (no bundled game data), 0020 (zone
table from the world_areas snapshot), 0030 (own zone notes), 0036 (bounded
local history files), 0038 (per-character keying), research 0033 (live
character data; world_areas connections / waypoint fields) and research
0034 (zone guide facts).

## Decision

1. PoE2 zone layouts are random per instance, so "optimal pathing" is
   per-zone guidance, not a drawn route. On every zone change the core
   publishes `zone_guide` in the snapshot (server/al/zoneguide.py); the
   dashboard fills `#zone-guide` (web/zoneguide.js; through
   `ALTabs.fill(document, "zone-guide", node)` when the Play tab provides
   that slot). Zone, goal, first bonus, level lean and next zone
   always show; the rest (the waypoint row too, since the merge design
   review) folds under "More for this zone" so the Play tab stays short. Zero clicks.
2. Guide content lives in the tracked file
   `server/al/data/zone_guide.json`, keyed by act key and the zone name the
   `[SCENE]` line gives (the same keys as zone_notes.json): objective,
   optional content with a permanent reward (kind + text), a layout
   tendency, and the next zone on the main path. All of it is AshLight's
   own short wording. Public sources (research 0034) were read for facts
   only; no sentence is copied, and the wiki / poe2db pages are CC BY-NC-SA,
   so nothing of theirs is redistributed. A fact we could not confirm is
   left out, never guessed. Endgame maps get one generic entry.
3. Waypoint facts come from the cached world_areas snapshot
   (`has_waypoint`, `is_town`, `connections`; decision 0020, read only,
   never fetched here): "Waypoint in this zone" or the nearest waypoint by
   a breadth-first walk of the connections (at most 6 hops). Without the
   snapshot the line is simply absent.
4. Clear-or-push lean: the log's area level (else the snapshot's) against
   the character's level. More than 2 levels under: clear fully. Over by
   more than 3 + level / 16 (the usual experience-penalty band): push to
   the exit. Otherwise "fits". This is AshLight's heuristic, not a game
   formula we verified.
5. Quest tracker, per character (decision 0038 keys; visits before the
   name is known join the character once named): the zones the character
   entered, from the already tailed `[SCENE]` lines with the act from the
   area generation id. A main-path step is done once the zone after it was
   entered. A bonus reward counts only as "zone visited" or "skipped" (its
   zone never entered, and the character has entered a later act). The log
   never says a reward was taken, so AshLight never claims it was. No NPC
   or quest line is parsed (none is verified in a PoE2 log).
6. Visited zones persist in one bounded runtime file
   (`zone_visits.json`: 12 characters, 16 acts, 48 zones each), written
   only while run history is on and emptied by the same Clear button
   (decision 0036). LIVE-RESUME still rebuilds the current game run's
   visits from Client.txt (decision 0008 untouched).
7. Hot reload: the core stats the guide file (and the snapshot) once per
   loop tick and re-reads it only on a new mtime / size. At merge the
   guide file joined the hot reload registry (`hotreload.register`,
   decision 0042): a malformed edit keeps the last good guide and shows a
   Checks note. The snapshot graph keeps its own stat cache (its path is
   per core). Drafted as 0041, renumbered to 0043 at merge.
8. Overlay: it has no zone-notes slot today, so the guide is dashboard
   only; the view carries a 120-character `line` for a future overlay slot
   under the overlay budgets.

9. Design review (design-reviewer, 2026-11-17): PASS WITH FINDINGS; ZG-1
   to ZG-10 applied (steps read "zones passed", a step back to a hub town
   counts on its own zone, the act's last step counts on the next act's
   zone, Act 4 is any order; bonus rows lead with the reward under one
   "Bonus:" label; "not entered yet" instead of "skipped"; "AshLight can't
   see pickups"). ZG-11: the imperative is the guide's register, kept.

## Alternatives

- Draw a route on a map: impossible without reading the game (layouts are
  per instance; screen capture without a press is barred).
- Parse NPC / quest dialogue lines: not verified to exist in PoE2's
  Client.txt; rejected until a live sample shows them (LIVE-1).
- Copy a wiki walkthrough: licence (CC BY-NC-SA) and decision 0009 bar it.
- Key by area id: the scene name is what zone_notes already uses and what
  the log names; the area id is used only for the act and waypoint graph.

## Why

The player gets what to do here, what is worth a detour and whether to
clear, the moment a zone loads, from data already read, with no new read
of the game and no copied text.

## Reverses if

GGG's tool rules change, a source's licence objection appears, a live log
shows quest / NPC lines worth tracking (then mark steps from them), or the
operator rules the visits file unwanted.

## Amendment 2026-11-19 (PLAY-TD-08A-GUIDE-SHORT-FIELD, unit TD-08)

Each guide entry (a zone, or `endgame`) may carry an authored `short`
field of at most 34 characters (`MAX_SHORT`): AshLight's own words, left
empty when unsure, never cut from `objective`; the view publishes it as
`short` ("" when missing), and the overlay shows `short` and never reads
`line`. A short that is not ASCII text or is over 34 characters makes the
file malformed: `load` returns {} and a hot reload keeps the last good
guide with a Checks note.

## Amendment 2026-11-19 (DATA-GUIDE-MERGE, F-122, OPEN-42)

- One authored zone file: the zone notes of decision 0030 point 3 moved
  into `zone_guide.json`. A zone note became its entry's `layout` where
  the entry had none (59 zones), and was dropped where the entry already
  had a layout tendency (6 zones); every changed entry carries its own
  `src` / `checked` pair, the one the note had (F-097). The notes file,
  `server/al/zonenotes.py` and the snapshot key `zone_note` are removed;
  the guide's act defaults stay.
- One level-gap rule (point 4 amended): `advice(level, zone_level, gap)`
  leans "clear" when the zone is at least `gap` levels above the player,
  where `gap` is the player's "underlevel_gap" setting (default 3, the
  same threshold as the under-level line, server/al/underlevel.py). The
  old fixed rule (more than 2 levels under) equals the default. The
  "push" band is unchanged.

## Amendment 2026-12-17 (ZONE-GUIDE-INTERLUDES-GONE)

- The interludes are gone. The repoe-fork world_areas export of
  2026-12-17 (the first with `G5_` / `G6_` areas) lists no `P1_` / `P2_` /
  `P3_` area and links Act 4 to Act 5 to Act 6 to the endgame; research
  0038 recorded the announced removal at 1.0. The guide acts P1-P3 and the
  `G6` "Interlude" entry are removed. acts.py still reads `P` ids, so old
  run history keeps its labels. The point books in the guide are now 8.
- Acts 5 and 6 are authored from `snapshot:world_areas` alone: zone names,
  links, town flag and whether a zone has a boss. `next` is the zone on the
  shortest link route to the next act; a zone off that route is
  `"main": false`. No reward, boss name or element, layout tip or act
  default is claimed. Where two routes are equally short (Fallen Estates)
  no `next` is given.
- Ruling (adjudicator, 2026-12-17): remove P1-P3 now and drop the
  `test_zone_guide.py` skip for unlisted acts (added in af2650f9), without
  the row's later export or patch notes. Neither was read: the patch notes
  are on GGG's forum, which is never read (decision 0050), this lane cannot
  run tools/webfetch.py, and the only export it has is the 2026-12-17 one.
  The evidence is that export and the announced removal in research 0038
  (a press source, not the shipped game).
- Alternative: keep P1-P3 until a second export. Rejected: with no skip,
  the snapshot test fails on acts the export no longer lists.
- Reverses if: a later export or the player's log shows `P` area ids again
  (restore the acts from git), or a zone link or boss proves wrong in play.

## Amendment 2026-12-24 (LAYOUT-CLIP-FIX): rewordings, sources and the tombs

- Rewording exemption: an entry whose text or path fields are reworded to
  agree with what another entry already says, with no new fact, keeps its
  old `src` / `checked` pair and may still cite a research note. Each such
  change is listed old to new in tests/test_provenance.py (`BOOK_*`,
  `SHORT_REWORD`, `LAYOUT_REWORD`, `OBJECTIVE_REWORD`, `PATH_REWORD`); an
  edit outside those lists is a changed entry and needs a snapshot, GGG
  export, log or operator source as before.
- Source pointers: `research:0025` is the search box and filter note and
  holds no zone fact; the merge of the zone notes carried its number over.
  The zone facts are in `research:0034`. Corrected here for the six entries
  this row changes (The Red Vale, Valley of the Titans, Infested Barrens,
  The Drowned City and the two tombs); the others are a row of their own.
  `checked` stays 2026-11-17: nothing was read again.
- The two tombs are main steps, because the Cemetery's goal is "Clear both
  tombs". Their order and `next`, and the Red Vale's: the GUIDE-PARTS
  amendment below.
- Clearfell no longer calls Mud Burrow, its own next step, a "detour". It
  does not say the cave is required: no source settles that.
- Alternatives: re-source each reworded entry from the snapshot (rejected:
  the snapshot does not hold bosses or goals, so the pointer would be
  false); keep the tombs optional (rejected: a goal then asks for a zone the
  guide calls optional).
- Reverses if: a reworded line proves to add a fact, or the player's log
  shows the act can be finished without a tomb.

## Amendment 2026-12-24 (GUIDE-PARTS): a goal that needs other zones

- An entry may carry `part_of`: the zone of its act whose goal needs it (the
  hub). The part's `next` is that hub; the hub's `next` is its way on once
  the goal is met. Parts are main-path zones listed after the hub; a hub is
  no part itself, and an any-order act has none. A bad `part_of` makes the
  file malformed (`zoneguide.part_problem`).
- Tracker: a part entered shows the hub was entered, not that the hub's goal
  or another part is done. The hub is done once its `next` or a later step
  was entered. A part is done with its hub, or once another part was entered
  after it. So the parts work in any order.
- Town and in the zones: the next zone is the first part not entered, then
  the hub, then (from the hub) its own `next`. A character past the hub is
  never sent back, not even on a return to the hub; a part still names its
  hub as its way on. The hub being entered is enough; no zone link is needed.
- The card's line 2 is "Then back to:" when "After <part>:" is over 26
  characters and the hub is next.
- Zones: the two tombs (Cemetery of the Eternals: "Clear both tombs") and
  the Red Vale (The Grelwood: "take the runes from the Red Vale to the Tree
  of Souls here"). No new fact: both goals already said so. Every other
  main-path goal was read; none asks for another zone and a return. The
  Halani Gates' "later" names no zone, so it stays as it is.
- Saved zones need no change: the file holds every entered zone by name in
  the order of first entry, side areas too, so 0.10.0's files read right.
- A dashboard town line over 52 characters takes two rows, "After Cemetery
  of the Eternals:" and "Mausoleum of the Praetor."; each row stays one line
  (design 0001 section 9 rule 6), so CAP_ROW does not move here.
- Alternatives: naming the zones in code (rejected: data edits would break
  it); a `next` list (rejected: it cannot say "back to the hub").
- Reverses if: the log shows a hub's goal met without a part, or a verified
  quest line marks the steps.

Known limits (row TOWN-HUB-RETURN):

- Saved zones keep only the first entry. After the Grelwood, the Red Vale,
  the Grelwood and then town, the town card says "After The Red Vale: The
  Grelwood" although the player went back there already.
- With cleared history the Cemetery names the tombs even if both are done.

## Amendment 2026-12-04 (CLAUDE-MD-SLIM, decision 0110): settled text moved from CLAUDE.md

The CLAUDE.md Settled entry below moved here verbatim when that section was cut to one short bullet per ruling (decision 0110). The text is unchanged; where it differs from an earlier section of this file, the later dated text wins.

### Moved entry: ZONE-GUIDE

ZONE-GUIDE: per-zone guide in AshLight's own words (facts from public
sources, nothing copied, unsure facts left out), one guide file (goal,
bonus, layout, next, boss element); src and checked on every entry, a boss
entry its own; facts only from the attributed snapshots, GGG Data Exports,
AshLight's own Client.txt observations and operator-pasted text
(DATA-GUIDE-BOSS: campaign.BOSS_ZONES is gone, the boss hint reads the
guide's boss element), waypoints from the snapshot graph, quest tracker from entered zones per character (never claims a reward
was taken), visits file under the run-history switch, guide file hot
reloaded via hotreload.register (decisions 0043, 0042); each guide entry may
carry an authored short (at most 34 characters, own words, empty when
unsure) that the view publishes as `short` and the overlay shows instead of
`line`, and a bad short makes the file malformed (decision 0043 amendment
2026-11-19). Reverses if: a licence objection, verified PoE2 quest log
lines, or the operator rules the file unwanted.
DATA-GUIDE-FACTS: every campaign area id of the cached world_areas snapshot
has a guide entry with a goal (an objective, or a bonus for a side zone) or
`"skip": true` (no permitted source for a goal; such an entry carries only
skip, src and checked; it shows no act default, only its waypoint; a bad
skip makes the file malformed). New or changed entries cite only snapshot:,
ggg-export:, log or operator, never a research note, checked against a
frozen baseline in tests/test_provenance.py. Root Hollow, Library of Kamasa,
Isle of Decay and Brinerot Cove are skips until OA-37 pastes text. The point
books read 'A book of 2 points' (kind other), with no passive or weapon-set
claim. Reverses if: the operator pastes the reward or zone text (OA-37), an
allowed source settles the kind of point, or a skipped area proves to need a
guide in play.

## Amendment 2026-12-23 (TOWN-CARD-FIX): towns

- No level advice in a town or hideout. `underlevel.is_quiet` is the one
  check for the under-level line and the guide's advice (point 4). The area
  id decides: "_town", or "hideout" except a `Map...` id (the snapshot lists
  monsters in MapHideoutShoreline_Claimable). The zone name is read only
  without an id, and the snapshot's town flag also counts.
- In a town `next` is the main-path zone after the furthest one the
  character entered (`zoneguide.town_next`), the tracker's rule of point 5.
  It is None when not known: no visits, an any-order act, a later act under
  way, nothing left, or an earlier main-path zone never entered. That last
  case still names the zone when the snapshot links it to an entered zone
  and to no town, so there is one way in.
- A town's authored words name its first next zone. Once `next` is another
  zone, an objective that points at the old zone gives way to the act
  default, and such a short or layout line is left out. A town card whose
  short names the next zone is headed by the town's name.
- The log shows a zone entered, never finished. So once a zone past the town
  was entered, the view's `after` names the furthest one and the words are
  "After Clearfell:" / "Mud Burrow" (card lines 2 and 3; "After your
  furthest zone:" when the name does not fit) and "After Clearfell: Mud Burrow." on
  the dashboard. It holds with Clearfell half done, done, or with zones
  AshLight missed. "Next:" stays only when no zone past the town was
  entered. Rejected: "Finish your zone first" (wrong once it is finished).
- Whose zones they are: decision 0038 amendment 2026-12-23. While that is in
  doubt the guide uses this login's zones only and says "Quest progress
  shows after your next level-up." in place of the quest tracker.
- Outside a town `next` stays the authored way on, visited or not.
- Alternatives: the first main-path zone not entered (rejected: it names the
  Trial of the Sekhemas for good when the player passes it by, against the
  tracker's rule); always the zone after the furthest one (rejected: act 2
  branches at the caravan, so it would name Deshar with Keth still open).
- Reverses if: a branch is named too early in play, the blank next zone in
  act 2 leaves players stuck, or a verified quest line gives the step.
