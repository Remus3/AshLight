# 0004 - Scope: theorycraft and item optimization; PoB2 interop path

Date: 2026-11-16. Trigger: operator order 2026-11-16 (scope expands to
theorycrafting builds and item optimization). Input:
`docs/research/0010-theorycraft-scope.md`. Amends decision 0002 (stack).
Forks ruled by an adjudicator agent the same day; rulings recorded below.

## Decision

1. Scope. AshLight is the live companion plus a theorycraft and
   item-optimization layer: view the build you play, evaluate an item
   against it, and search for upgrades. Crafting simulation is out of scope
   (link out to Craft of Exile). Commercial use stays out (GGG IP rule,
   research 0010 section 2).
2. Calc integration path: interoperate with Path of Building for PoE2
   (MIT), never reimplement its engine. Phased (adjudicator ruling, option
   D = C then A):
   - Phase C, file-level interop, stdlib only: decode / encode PoB2 share
     codes (URL-safe base64 of deflated XML) with `base64` + `zlib`, show
     the build (tree, gear, skills, PoB's saved stats), open it in the PoB
     GUI. Item evaluation in this phase uses stat-weight scoring.
   - Phase A, optional calc component: a separate `luajit.exe` subprocess
     runs an unmodified, pinned PoB-PoE2 SOURCE checkout through a stdio
     JSON bridge written fresh by us (no code from pob-mcp or pob2-mcp; the
     latter is GPL-3.0, ideas only). The bridge only loads build XML / JSON
     and item text and returns computed outputs (DPS, EHP, deltas). Killed on
     timeout; the core runs without it. Not ctypes on PoB's `lua51.dll`
     (in-process crash risk, fragile).
3. Stack amendment to 0002 (adjudicator ruling): "Python stdlib only" binds
   AshLight's own code. Optional external tools (LuaJIT, a PoB-PoE2 source
   checkout) are allowed only as hash-pinned, unmodified subprocesses,
   fetched at setup into the AL sidecar (`Cache\pob2\`, `Build\luajit\`,
   resolved by `server/al/paths.py`), never vendored in the tracked tree,
   never imported, off by default. A tracked pin file holds the PoB tag,
   commit and archive SHA-256 and the LuaJIT version and SHA-256 (no
   absolute paths); setup refuses on a hash mismatch; the pin moves only by
   a commit with the bridge tests green. The PoB MIT notice (and its
   third-party notices) ship in a THIRD-PARTY file.
4. Character import: GGG OAuth public client (PKCE, loopback redirect in
   the AL port block, scopes `account:profile` + `account:characters`,
   realm `poe2`) once GGG reopens registration - registering is an operator
   act. Until then: the user imports in PoB2 and pastes the share code, or
   pastes character JSON. Never POESESSID, never `character-window` or other
   undocumented endpoints (ToU 7i), never poe.ninja's internal builds /
   profile endpoints, never another app's OAuth client id.
5. Item input: the existing per-press clipboard read (decision 0003) feeds
   both price check and "evaluate against my build". No new read path.
6. Upgrade search (adjudicator ruling): allowed through trade2 weighted
   (`"type": "weight"`) stat queries, opt-in, one search per manual user
   action, through the single PRICE-1 limiter that obeys `X-Rate-Limit-*`
   and `Retry-After` dynamically, query complexity under the site's cap of
   200, truthful User-Agent, no POESESSID, no polling or auto-refresh. Mod
   weights are computed locally (stat weights in phase C, PoB deltas in
   phase A, including EHP weights, which PoB's own generator lacks).
7. Game data: build-time snapshots only, with a manifest (URL, date,
   sha256) and attribution: GGG's poe2-skilltree-export and the RePoE fork
   PoE2 export (MIT code, GGG-owned data) after DATA-LICENSE rules; poe2db
   and the PoE2 wiki (CC BY-NC-SA 3.0) link out only.
8. Name: keep AshLight (research 0010 section 6); no flag to the name
   review.
9. Minimal-interaction principle (operator order 2026-11-16): the repo and
   the app aim for as little user interaction as possible. In play, state
   progresses and updates itself with no clicks (the loaded build reloads,
   deltas recompute on change, one hotkey press yields price, verdict and,
   when opted in, the upgrade search). In build / debug, setup, snapshots,
   tests and pin checks run unattended. Every ROADMAP row carries a
   `ZERO-CLICK:` line. Bound: it never overrides the ToS floor - reads of
   clipboard / screen stay one per manual AshLight press, opt-ins stay
   explicit (Client.txt, trade requests), and no input goes to the game.
10. Game settings advisor (operator order 2026-11-16): an optional panel
    reads this machine's hardware and recommends PoE2 graphics settings,
    Windowed Fullscreen required. Recommend only: the user applies them in
    game; AshLight never reads or writes the game's config files (the read
    list in CLAUDE.md allows only Client.txt from the game install).
11. Design / UX: a design-reviewer audit pass (agent and docs/design/ made
    by a separate agent) covers the new panels; ROADMAP DESIGN-AUDIT and
    DESIGN-GATE.

## Alternatives

- Own Python calc engine (B): would chase PoB's rules every patch and drift
  from the community standard that poe.ninja also uses. Rejected.
- Phase A alone: delivers nothing until the LuaJIT toolchain works.
  Rejected in favour of C first.
- Phase C alone: no computed DPS / EHP, so no real upgrade deltas. Kept as
  phase 1 and as the fallback.
- ctypes on PoB's bundled `lua51.dll`: no extra binary, but in-process
  crashes and fragile ABI coupling. Rejected.
- Vendor PoB and LuaJIT in the repo: bloats the tree, breaks the sidecar
  rule. Rejected. Make PoB required: rejected, the core must work without it.
- Undocumented character endpoints or POESESSID for import: ToS floor.
  Rejected outright.
- Settings advisor that writes the game's config file (one-click apply):
  game file modification, ToS floor. Rejected; recommend only.
- Fully automatic upgrade search on a timer (zero clicks): polling the
  unofficial trade2 API without a user action. Rejected; the search rides
  on the item-evaluation press.

## Why

PoB2 is MIT, actively maintained (v0.23.1, 2026-07-28), already the
calculator the community trusts, and ships a headless wrapper; build codes
are plain deflated XML, readable with the stdlib. Interop keeps AshLight
small, keeps the core dependency-free, adds no contact with the game, and
puts the effort into what no existing tool does: the build next to the live
session and one-press "is this an upgrade for me".

## Pin log (TC-DRIFT, decision 0025)

One dated line per drift check that changed nothing or moved the pin;
`python tools/tc_drift.py note` prints the next line.

- 2026-11-17 HOLD: no PoB-PoE2 release after v0.23.1 (2026-07-28); latest
  v0.23.1; pin stays (tag v0.23.1, commit 7d6f530c). dev is 109 commits
  ahead (0.5.5 rune / runemastered data, HeadlessWrapper "Restore headless
  global cache cleanup", .build export) but untagged (research 0017). At
  the next tag the unattended trial runs the bridge tests, including the
  new reload-leak test, before any pin move.
- 2026-11-17 HOLD (no move needed). Read back from the GitHub API
  (`repos/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases/latest` and
  `/tags`): the latest PoB-PoE2 release is still v0.23.1 (published
  2026-07-28, tag commit 7d6f530c), equal to `config/tc_pins.json`; the
  newer-looking v2.49.x tags in that repo are inherited PoE1 PoB tags, not
  PoE2 releases. LuaJIT `v2.1` branch head read back as 63c8f1a9 (committed
  2026-11-11), equal to the pin. No bridge tests exist yet (TC-BRIDGE open),
  so nothing to re-run. Next check: the next PoB-PoE2 release tag `v0.*`.
- 2026-12-11 MOVED v0.23.1 -> v0.25.0 (commit 9a094f80, released
  2026-12-11; POB-V0-25-0, v0.24.0 skipped). Read back: `tc_drift.py
  trial --tag v0.25.0 --live` live-green (117 tests, 8 live), then
  `tc_drift.py apply` and `tc_pin.py check` (pins ok). Bridge unchanged
  (PoB now sets the global `__mainObject__`); the drift guard and the
  ModRunes text parser follow the v0.25.0 shapes. The v0.23.1 GUI
  reference carries the session's dated acceptance of the v0.25.0 deltas
  (14 of 17 outputs equal; FullDPS +0.253%, TotalEHP -0.537%); a v0.25.0
  GUI reference is still owed (runbook 9a step 3).
- 2026-12-17 MOVED v0.25.0 -> v0.26.0 (commit 3d6df1a6, released
  2026-12-14; POB-V0-26-0). Read back: `tc_drift.py trial --tag v0.26.0
  --live` live-green, then `tc_drift.py apply` and `tc_pin.py check`
  (pins ok). Bridge and ModRunes parser unchanged (same field set, 318
  augments / 686 slots parsed, equal to the raw block count); the drift
  guard records the new augment count. The v0.25.0 GUI reference carries
  the session's dated acceptance of the v0.26.0 deltas (11 of 17 outputs
  equal; CombinedDPS -11.29%, FullDPS -2.16%, Life -1.43%, TotalEHP
  -0.75%), traced to PoB 1.0 gem data (Rapid Attacks II 25 -> 20 attack
  speed, Ice Shot projectiles, Cold Attunement, Ice Bite II); a v0.26.0
  GUI reference is owed (POB-GUI-REF-V0-26-0).
- 2026-12-23 HOLD v0.26.0, v0.27.0 prepared (commit fe64d19f, released
  2026-12-20; POB-V0-27-0). The live trial has not run. The static red was
  two missing per-commit records, now added from the raw file: ModRunes.lua
  has 318 augments / 686 slots under the same 27 slot keys, and differs from
  v0.26.0 only in statOrder numbers. HeadlessWrapper.lua, Launch.lua,
  runtime/ and the disableReason texts are unchanged. Source changes that
  can move the reference build, read but not yet measured:
  - Quest rewards left the Config tab (QuestRewards.lua and ConfigOptions
    addQuestModsRewardsConfigOptions are gone) and exist only as nodes of the
    1_0 tree. The reference is a 0_5 tree with no such nodes, and PoB has no
    migration, so it loses +100 Spirit, +20 and 5% Life, 5% Mana, +10% to
    each elemental resistance, 30% increased defences, +5 to each attribute,
    25% stun threshold, one charm slot and two list choices (30% flask Life
    recovery, 12% cooldown recovery). Any build saved by PoB v0.26.0 or
    older loses them the same way.
  - SkillStatMap.lua now maps channel_end_duration_as_%_of_use_time, so
    Snipe's hit time is 1.33 times its attack time (FullDPS).
  - "Enemies you Mark have reduced Accuracy" is now a condition on the enemy
    (ModParser.lua), and a mark no longer sets Cursed (CalcPerform.lua):
    TotalEHP.
- 2026-12-23 RULING (adjudicator) HOLD v0.26.0: v0.27.0 drops Config quest
  rewards with no migration (confirmed by reading; not run); checkbox rewards
  were never saved, so nothing can be carried over exactly. A later move
  needs the missing-quest-node notice and a live-green trial. 0.11.0 ships on
  v0.26.0. Conditions of the later move:
  - in the same release or earlier, a notice when the active spec has none of
    the 19 quest nodes; the ids are read from the pinned tree and guarded;
  - Kindler states or composes the quest rewards;
  - a live-green trial with every delta traced;
  - a 1_0 reference build with quest nodes.
  The 19 node ids: 7753, 7855, 9654, 14354, 17386, 22820, 30762, 34570,
  44745, 46213, 48343, 49123, 49308, 52660, 55625, 57906, 61559, 61963,
  64768.

## Reverses if

- PoB-PoE2 internals drift breaks the bridge at every release: pin harder
  or fall back to phase C only (then remove the stack amendment).
- PoB ships an official headless API: adopt it in place of our bridge.
- PoB's license changes away from a permissive license.
- GGG documents trade search, opens a character endpoint without OAuth, or
  changes its tool policy: re-rule items 4 and 6 (research 0001 refresh).

## Amendment 2026-11-18 (decision 0048)

- Item 4: AshLight's own GGG OAuth public client asks for
  `account:characters` only (not `account:profile`, not
  `account:item_filter`), with loopback redirects on 8979 and 8978 and
  the access token in memory only until GGG answers the refresh question
  in writing; scope, ports and token handling are in decision 0048, the
  ready application in docs/ops/ggg-oauth-application.md.

## Amendment 2026-11-18 (TC-PRESS-BUILD, ruling Q-02, press half)

- Item 4: build text the player supplies is either pasted (the paste
  box) or copied and loaded by the item-key press: a PoB code, character
  JSON or share link in the text of that press's ONE clipboard read
  (decision 0003) loads the build for the character being played, with
  the paste box's rules (a share link only with web data on, decision
  0013; else the existing refusal words and no request). Any other text
  is the item check as before. No second read, no new read path, nothing
  sent to the game; the build card uses the one overlay card slot and
  says "Build loaded"; the replaced build file is kept as one undo copy
  (`<stem>.undo`, one per character). The optional calc component still
  gets only player-supplied build text and hotkey-read item text.
- Alternatives: the paste box only (Q-02 "no"); the press and a save
  file the player picks in the browser (Q-02 "yes for both": the file
  half waits on the operator's read-list line, F-058).
- Why: the press is the player's own act, the bytes are the same as a
  paste, and the one-read-per-manual-press floor is kept.
- Reverses if: GGG's tool rules or decision 0003 restrict what a press
  may carry, or loads by accident (the card names the build; the undo
  copy holds the old one) prove common in play.

## Amendment 2026-12-24 (ITEM-JUDGE, wave 83 ruling 3): boundary note

Arithmetic on numbers the game itself prints on an item (a weapon's range
midpoints times its attacks per second, a defence against another) is
allowed as a fact and as a gate on the item verdict. It is not a build
calculation: no critical hits, conversion, skill or character enter it, and
it is never added into points. Everything else stays Path of Building's.
Reverses if: a printed number is ever used to model a build.
