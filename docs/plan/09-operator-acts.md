# 09 - Operator acts

Rewritten 2026-12-24 (operator order, decision 0117): "operator does not wish
to do anything manually... you do it." Sessions do not ask the operator for
checks, choices or pastes. The earlier text, with the steps of each act, is in
the git history of this file.

## What only the operator can do

1. The GGG OAuth application (OA-36), and only if GGG reopens registration.
   It needs the operator's own GGG account. The text is ready in
   docs/ops/ggg-oauth-application.md, and the daily docs watch raises
   ops/runtime/ggg_docs/REG_OPEN.
2. Sign-ins, passwords and account safety. A session tells the operator about
   such a matter directly and never describes it in a tracked file.

Nothing else waits for the operator.

## Standing limits

These are not asks. No session performs them, and none raises them as a chore.

- The 1.0.0 release phrase: only the operator types it (decisions 0073 and
  0102).
- Changes to .claude/settings.json, permissions and other settings files:
  only the operator makes them.
- Anything done by hand at the machine or in the game.

## Evidence that normal play gives

Nobody is asked to do any of this. The records are AshLight's own, kept with
the player's consent.

- LIVE-1 rows and LIVE-WAYSTONE: `python tools/live1_report.py` prints
  VERIFIED live for the item.
- PLAY-MAP-MODE-ON: the same report verifies the endgame map area id.
- GATE-ACT5-SEEN, then UTIL-10-LOG: an Act 5 area in the run history or the
  parse ledger.
- RES-MAP-CONTENT-LINES: map shapes in the parse ledger.
- DATA-GUIDE-GAP-TUNE: 14 days of campaign play in the parse ledger.
- RUN-OVL-BUDGET-CLOSE: at least 10 in-map rows in the installed budget log.
- REL-AUTO-E2E: the installed copy's last-update report, once it names what
  started the update (REL-UPDATE-TRIGGER-RECORD).
- Verdicts: `python tools/live_verdicts.py`, read by each session.

## Asks that were never numbered

- A tree link with an ascendancy (TC-TREE-URL-ASC-CHECK): checked against
  PoB's own decoder instead. PoB refuses version 7 links, so only the class
  and ascendancy bytes are compared; Pathfinder and Abyssal Lich differ and
  stay not confirmed (server/al/theorycraft/treeurl.py).
- pob.codes terms (TC-URL-POBCODES): a session reads them once.
- PoB GUI numbers (POB-GUI-REF-V0-26-0): a session reads them.
- Two rc tags and a clean user (REL-UPDATE-E2E-RC): Windows Sandbox and local
  artifacts.
- An uncut gem text and a PoB 1.0 export: authored fixtures, labelled as such.
- An idle run of the installed copy (REL-AUTO-E2E): passive, see above.
- The message to poe2scout (DATA-PRICE-ALT-ASK): stays an unsent draft.
- The overlay rotation line, peer tool B's robots file and the history
  rebuild: ruled in decision 0117 point 9.

## Entries

### OA-1 gh sign-in

- Status: done; signed in with the scopes repo and workflow.
- Unblocks: GP-05, GP-09.
- Default: nothing to do. An expired sign-in is a credential, so it would come
  back to the operator.

### OA-2 Message to poe.ninja (Q-05)

- Status: closed; skipped in writing 2026-11-18. The draft stays unsent.
- Unblocks: DATA-NINJA-RELEASE-ON, DATA-PRICE-CADENCE, DEP-18.
- Default: (Q-05) release builds make no poe.ninja request and show the trade
  link. Reopens on a written yes from poe.ninja.

### OA-3 Immutable releases

- Status: done; read back enabled (GP-15).
- Unblocks: GP-15, REL-RC-LIVE.
- Default: nothing to do.

### OA-4 Social preview image

- Status: done 2026-11-29; read back.
- Unblocks: GP-11.
- Default: nothing to do.

### OA-5 Owner, name and copyright holder (Q-24)

- Status: answered 2026-11-26: the default is kept.
- Unblocks: GP-03, GP-09, DEP-18.
- Default: (Q-24) the signed-in account / AshLight; holder "The AshLight
  authors".

### OA-6 Stale settings line

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: GP-16, PUB-LOCAL-ONLY-TEXT.
- Default: the line may stay; it names a file that does not exist, so it
  grants nothing.

### OA-7 Logon autostart

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: CARRY-15.
- Default: off; one tick in the tray or in Settings turns it on.

### OA-8 Contact for web requests

- Status: done 2026-11-26; the project issues page.
- Unblocks: TC-TREE-URL, DATA-PRICE-TYPE-PROOF, DATA-GUIDE-ACTS-5-6, CARRY-16.
- Default: nothing to do.

### OA-9 Decision 0017 (Q-06)

- Status: answered 2026-11-26: 0017 is kept.
- Unblocks: CARRY-18.
- Default: the app only builds a trade link.

### OA-10 Go for publishing (Q-23)

- Status: done; recorded 2026-11-18, and the repository has been public since
  2026-11-27.
- Unblocks: none.
- Default: (Q-23) nothing to do.

### OA-11 Loop push switch

- Status: done; on since 2026-12-05 (decision 0113).
- Unblocks: PUB-LOCAL-ONLY-TEXT.
- Default: on.

### OA-12 Worktree hook

- Status: done; wired in 021c7b7.
- Unblocks: AUTO-26.
- Default: nothing to do.

### OA-13 Release phrase

- Status: done; decision 0102 lets an interactive session publish. Only 1.0.0
  keeps the phrase.
- Unblocks: REL-RC-LIVE, DEP-18.
- Default: `release.py auto` when its gates hold.

### OA-14 Windows Sandbox stage

- Status: moved to a session (decision 0117 point 10), row REL-UPDATE-E2E-RC.
- Unblocks: REL-STAGE-SANDBOX, DEP-18.
- Default: a session runs it while the game is idle.

### OA-15 Install on a second machine

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: DEP-14, DEP-18.
- Default: the README says this is unverified. Reopens on a player report.

### OA-16 Code signing (Q-22)

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: DEP-14, DEP-08.
- Default: unsigned releases with hashes. Reopens if SmartScreen blocks
  installs.

### OA-17 Update default (Q-21)

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: nothing.
- Default: automatic, as decisions 0065, 0102 and 0108 say, with a click-only
  switch.

### OA-18 Floor question A-01: GGG developer-docs pages

- Status: closed 2026-12-24 (decision 0117).
- Kind: decision (floor).
- Steps: the strict answer first: "no". Only the operator words the floor;
  a read-list line in their own words would reopen this.
- Unblocks: AUTO-24.
- Default: (A-01) no new work reads the four other pages; the 0044 watch is
  unchanged.

### OA-19 Parse-ledger consent

- Status: done; the installed copy keeps its ledger.
- Unblocks: RUN-LEDGER-WIRE, RUN-LIVE1-FIXTURES, PLAY-MAP-MODE-ON,
  DATA-GUIDE-GAP-TUNE, RUN-LIVE-CLICKS-CLOSE.
- Default: nothing to do.

### OA-20 Play as usual

- Status: replaced by passive evidence; see the list above.
- Unblocks: RUN-LIVE1-FIXTURES, RUN-LIVE-CLICKS-CLOSE, RUN-OVL-BUDGET-CLOSE,
  PLAY-MAP-MODE-ON, DATA-GUIDE-GAP-TUNE, UTIL-10-LOG.
- Default: nobody is asked to play anything.

### OA-21 Fleet owner's inbox

- Status: done; notes are delivered and re-hashed.
- Unblocks: LOOP-KIT-REPORT-SEND.
- Default: nothing to do.

### OA-22 Patch-notes forum (Q-07)

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: nothing.
- Default: (Q-07) no forum reads and no paste is asked for; the log shapes and
  the data snapshots show what changed.

### OA-23 Electron watch while web data is off

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: nothing.
- Default: it waits for web_data.

### OA-24 Floor question Q-01: PoB's builds folder

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: F-071.
- Default: (Q-01) no read of that folder. Reopens on an operator read-list
  line.

### OA-25 Floor question Q-02: a build file the player picks

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: TC-BUILD-FILEPICK.
- Default: (Q-02) no file pick for builds. Reopens on an operator read-list
  line.

### OA-26 Two key checks (Q-09)

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: OVL-ITEM-KEY-CTRL.
- Default: (Q-09) the keys stay as they are and can be changed in Settings.
  Reopens on a reported clash.

### OA-27 Phone view (Q-11)

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: F-205, OPEN-18, CARRY-19.
- Default: (Q-11) none; 127.0.0.1 only.

### OA-28 Floor question A-02: package tools

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: nothing.
- Default: (A-02) strict: npm sends an AshLight User-Agent.

### OA-29 Floor question A-03: Steam library scan

- Status: closed; the strict branch was built (decision 0003 amendments).
- Kind: decision (floor).
- Steps: the strict answer first: "no". Only the operator words the floor;
  a read-list line in their own words would reopen this.
- Unblocks: SEC-STEAM-SCAN-A03.
- Default: (A-03) no scan; the player types the path.

### OA-30 "NLM" (Q-15)

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: nothing.
- Default: natural-language messaging.

### OA-31 Monitor and distance (Q-14)

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: nothing.
- Default: the reference setup: 24 inch 1080p, 80 cm and 60 cm.

### OA-32 Six sample presses (Q-27)

- Status: replaced: a session writes the fixtures from research 0003, labelled
  "authored, not confirmed in game".
- Unblocks: TC-PRESS-FIXTURES, DATA-LOOT-TALLY, TC-WAYSTONE-TUNE,
  TC-WAYSTONE-TUNE-UI, TC-AFFIX-LINE.
- Default: the sample switch stays off. A real sample later replaces its
  fixture.

### OA-33 FPS check on a map

- Status: closed; the FPS display check read Worked on 2026-11-22 and the row
  is done.
- Unblocks: OVL-FPS.
- Default: budgets rest on the tests and the budget log. No in-map FPS claim
  is made.

### OA-34 In-game tries

- Status: closed; see OA-38.
- Unblocks: RUN-BUILDFILE-LIVE-CLOSE, RUN-VERDICTS-CLOSE.
- Default: see OA-38.

### OA-35 Screen-reader run

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: PLAY-F-204B-SR-RUN.
- Default: never run with a real screen reader; browser checks only, and
  nothing claims support. Reopens on a reported defect.

### OA-36 GGG OAuth application

- Status: open; see the list above.
- Unblocks: TC-OAUTH-REG, TC-IMPORT, TC-IMPORT-UI, TC-CURX, DATA-CASTLES,
  LIVE-GEAR-COMPARE.
- Default: no OAuth client; the import stays off.

### OA-37 Zone-guide facts

- Status: closed 2026-12-24 (decision 0117).
- Unblocks: DATA-GUIDE-FACTS.
- Default: unsure facts are left out.

### OA-38 The four refused in-game checks

- Status: closed 2026-12-24 (decision 0117).
- Kind: physical act (nobody is asked for it any more).
- Unblocks: TC-BUILDFILE-LIVE-FIX, LIVE-FILTER-FIX, LIVE-FILTER-MERGE-FIX,
  LIVE-SEARCHSTR-FIX.
- Default: built, but "not confirmed in game". A new Refused verdict files a
  row; a Worked verdict confirms it. The search strings were never tried: that
  note was about the item key.
