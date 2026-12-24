# 0079 - Shared DLL or SDK for PoE2 game data, and what one companion app does

Date: 2026-12-23. Source: operator question (can AshLight use a common DLL,
as other companion apps are thought to). Verdict: NO usable one. The one
shared vendor component with PoE2 support, Overwolf's game events and
overlay packages, fails the Game ToS floor. No floor change. Two blocked
rows: DATA-CASTLES, LIVE-GEAR-COMPARE.
Status: desk read plus one local observation; not independently verified.

## 1. How it was read

- Web: only through `python tools/webfetch.py` (decision 0050), accessed
  2026-12-23. No forum, no web search, no binary downloaded or run. Files
  that are not .md / .txt were read as text through the GitHub API.
- Local observation (section 3): the Mobalytics desktop app on 2026-12-23,
  about 20 minutes, from its own processes, plain logs, manifests, file
  versions, signers and connection endpoints. No game process or game
  folder access, no unpacking, no interception, no screenshot. Account and
  character data were left out.
- Labels: OBSERVED (in a cited source, or in the app's own files, logs or
  processes), INFERRED (this note's reasoning), UNKNOWN.

## 2. Candidates

### C1. Overwolf game events (ow-electron package "gep") - FAILS

- OBSERVED: the types list `PathofExile2 = 24886` as a game id [OW-IDS]. A
  listed id does not prove by itself that events work.
- OBSERVED: the package detects the running game process, and the app must
  run elevated when the game does [OW-GEP].
- OBSERVED: for PoE1 the documented events are boss kill, death, character
  name and level, zone, open panel, boss-fight outcome, chat and language
  [OW-POE1] (archived repository, last pushed 2024-09-01).
- OBSERVED: it does not load without Overwolf credentials in development
  and both signatures in release [OW-SAMPLE]. The licence is limited,
  non-transferable and revocable, and bars reverse engineering [OW-TERMS].
- Rules failed: no DLL injection (section 3); no process detection (decision
  0029); no unpinned vendor runtime (decisions 0002, 0068). Research 0055
  records Overwolf's monetisation condition, which conflicts with the
  no-revenue rule.

### C2. Overwolf overlay package - FAILS

- OBSERVED: its API has `inject()` ("Inject the overlay into the game") and
  hands frames to "the injected game process" [OW-OVL].
- Rules failed: no DLL injection, no DirectX / DXGI hook, separate window.
  AshLight's own click-through window does this job.

### C3. Mobalytics - NOTHING TO REUSE FOUND

- OBSERVED: no published SDK, DLL or data feed in the sources allowed here.
  A limited search, not proof that none exists. Its mechanism: section 3.

### C4. electron-overlay-window, uiohook-napi (MIT) - NOT ADOPTED

- OBSERVED: Exiled Exchange 2 depends on both [EE2-PKG]; both are MIT [EOW]
  [UIO]. electron-overlay-window finds the game window by title and keeps
  an overlay aligned to it [EOW], with out-of-context window event hooks
  and foreground-window queries [EOW-C]. No injection call was seen in the
  lines read; this was not a full audit. It gives no game data.
- Rules failed: watching the game window is not on the read list (0003,
  0029). uiohook-napi is what research 0064 records as sending the copy
  key; input to the game is barred.

### C5. ExileCore2, GameHelper2 (plugin hosts) - FAIL

- OBSERVED: GameHelper2 "attaches to the running game process, reads game
  state out of its memory" [GH2]. ExileCore2 is published as compiled DLLs
  [EC2]. GitHub detects no licence for either.
- INFERRED: ExileCore2 reads memory too (research 0006 on its family).
- Rule failed: never read game process memory.

### C6. LibGGPK3 (AGPL-3.0), dat-schema (MIT) - NOT ADOPTED

- OBSERVED: LibGGPK3 handles the game's content files [GGPK]; dat-schema
  describes the game's dat files [DAT].
- Rules failed: reading game install files is not on the read list, and
  copyleft code is studied for ideas only. The cached repoe-fork export
  (decision 0009) is the permitted route.

### C7. Public data feeds - USED OR BLOCKED

- OBSERVED: GGG says it does "not officially provide access to any in-game
  data outside of our supported APIs", except the passive trees [EXP].
- OBSERVED: the API serves PoE2 characters under `account:characters`
  [REF]. AshLight's client is prepared and waits (decision 0048).
- OBSERVED: the API Reference lists a public, PoE2-only Endgame Castles
  endpoint: owner, faction, strength and attack flags per castle [REF].

## 3. What the Mobalytics app does for PoE2

### Observed

- Mobalytics 1.956.838 runs on Overwolf's Electron build (44.10.1) with the
  packages GEP 320.3.1, overlay 2.8.5 and utility 2.14.2.
- Its shipped manifest for PoE2 turns the in-game overlay and the
  build window on and window OCR off.
- The utility package matched the running game by process name.
- The vendor logs say the event loader was injected ("injecting gep loader
  via utility") and the overlay too ("injection completed"). The overlay
  log reports a DXGI Present hook and an input hook. So it is not a
  separate click-through window.
- Requested event features: death, kill, match_info, me, game_info. Values
  that arrived: open panel, zone, in town, name, level, class, gold,
  language, scene. No kill or death event was logged in this session.
- The app opens a GGG account connect page, then a character selection step.
- The four app logs searched name neither Client.txt nor the clipboard.

### Inferred

- Gear, skills and passives come from GGG's OAuth API through Mobalytics'
  servers, and the connect succeeded.
- Build guides are Mobalytics web content.

### Unknown

- How the event plugin gets each value (memory, function hooks or a file).
  The injection is the vendor logs' own statement; it was not confirmed
  from the game side, which is outside AshLight's limits.
- What the app does with the events: no app log line reacted to a zone
  change.
- The OAuth scopes, fields and refresh rate.
- Whether Client.txt is used: no log line is weak evidence, not proof.

## 4. The same value by a permitted route

- Zone, level, character name, death: Client.txt, already used.
- Item details: one clipboard read per hotkey press, already used.
- Gear, skills, passives: GGG OAuth, waiting on TC-OAUTH-REG; the compare
  itself is LIVE-GEAR-COMPARE.
- Castle state: GGG's public endpoint, DATA-CASTLES. Low priority: whether
  players want it was not researched.
- Boss kills and map content: maybe Client.txt (RES-MAP-CONTENT-LINES).
- Open panel, gold: no permitted route found.

An app using a component does not show that GGG permits it. No GGG statement
clearing Overwolf for PoE2 was found in the pages allowed here.

Reverses if: GGG states in writing that such a component is permitted for
PoE2 and the operator amends the floor, or GGG ships a local game API.

## Sources (accessed 2026-12-23)

- [OW-IDS] https://api.github.com/repos/overwolf/ow-electron-packages-types/contents/gep-supported-games.d.ts
- [OW-GEP] https://api.github.com/repos/overwolf/ow-electron-packages-types/contents/modules/gep.d.ts
- [OW-OVL] https://api.github.com/repos/overwolf/ow-electron-packages-types/contents/modules/overlay.d.ts
- [OW-SAMPLE] https://raw.githubusercontent.com/overwolf/ow-electron-packages-sample/main/README.md
- [OW-POE1] https://api.github.com/repos/overwolf/overwolf.github.io/contents/pages/api/live-game-data/supported-games/path-of-exile.mdx
- [OW-TERMS] https://api.github.com/repos/overwolf/overwolf.github.io/contents/pages/legal/developer-terms.mdx
  (version of 2024-05-30)
- [EE2-PKG] https://api.github.com/repos/Kvan7/Exiled-Exchange-2/contents/main/package.json
- [EOW] https://raw.githubusercontent.com/SnosMe/electron-overlay-window/master/README.md
- [EOW-C] https://api.github.com/repos/SnosMe/electron-overlay-window/contents/src/lib/windows.c
- [UIO] https://api.github.com/repos/SnosMe/uiohook-napi
- [GH2] https://api.github.com/repos/Gordin/GameHelper2/contents/AGENTS.md
- [EC2] https://api.github.com/repos/exCore2/ExileCore2/contents
- [GGPK] https://raw.githubusercontent.com/aianlinb/LibGGPK3/main/README.md
- [DAT] https://raw.githubusercontent.com/poe-tool-dev/dat-schema/main/README.md
- [REF] https://www.pathofexile.com/developer/docs/reference
- [EXP] https://www.pathofexile.com/developer/docs/data
- Section 3: the app's own files and logs on the dev host, 2026-12-23.
