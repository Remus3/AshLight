# AshLight ROADMAP

Open work only, as lane rows the loop (`tools/al_loop.py`) can dispatch.
Format: `- [ ] ID (lane) title. ACCEPT: ...`; `(priority)` jumps the queue.
Rows are filed as `docs/roadmap/new/<ID>.md` and closed as
`docs/roadmap/done/<ID>.md`, and folded in at /done.

REL-PREP row template, filed at each wave end (AUTO-16): `- [ ] REL-PREP-<n>
(build) Prepare release X.Y.Z: docs_fresh.py index --write, docs_fresh.py check,
shots.py check; release.py bump X.Y.Z; release.py notes X.Y.Z --write; curate the
notes (remove the STUB mark); release.py notes --changelog; commit; release.py
stage. Never tags or pushes. On stage PASS set this row to BLOCKED: session
(stage PASS; release.py auto publishes). DEPENDS: <the wave's row ids>. ACCEPT:
stage.json verdict PASS for X.Y.Z at HEAD. ZERO-CLICK: unattended.`

## Lane: build

- [ ] TC-TREE-URL-ASC-CHECK (build) Check the ascendancy byte of the version 7 tree link (server/al/theorycraft/treeurl.py) against an independent decoder: the pinned Path of Building source reads the same link in src/Classes/PassiveSpec.lua. Encode links for several classes, with and without an ascendancy, and compare with what that code decodes; fix the mapping if they differ. ACCEPT: tests/test_tc_treeurl.py holds the compared cases and passes; the note says it was checked against PoB, not against a link made in game. ZERO-CLICK: automatic, no paste.
- [ ] LIVE-FILTER-FIX (build) Fix what the game refused: The downloaded AshLight filter snippet imported in game (verdict refused 2026-11-22, research 0022 section 5; refused again 2026-12-05, player note: it does not show up in the in-game item filter list). Built 2026-12-23 (merge 050d04d2): the page and the guide say where to put the file; it is not proven that the game loads it. ACCEPT: python tools/live_verdicts.py lists a worked verdict for LIVE-FILTER. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-VERDICTS-CLOSE. BLOCKED: operator act (one more try in game with a build that has the fix, then Worked or Refused).
  Blocked since 2026-11-24, unblocks on 2027-01-06.
- [ ] LIVE-FILTER-MERGE-FIX (build) Fix what the game refused: A merged filter (your filter plus AshLight's blocks) loaded in game (verdict refused 2026-11-22, research 0022 section 5; refused again 2026-12-05, player note: it does not show up in the in-game item filter list). Built 2026-12-23 (merge 050d04d2): the page and the guide say where to put the file; it is not proven that the game loads it. ACCEPT: python tools/live_verdicts.py lists a worked verdict for LIVE-FILTER-MERGE. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-VERDICTS-CLOSE. BLOCKED: operator act (one more try in game with a build that has the fix, then Worked or Refused).
  Blocked since 2026-11-24, unblocks on 2027-01-06.
- [ ] LIVE-SEARCHSTR-FIX (build) Fix what the game refused: A copied search string pasted into a game search box (verdict refused 2026-11-22, research 0025 section 4; refused again 2026-12-05, player note: the item key (alt+shift+e) does not work because nothing gets copied with ctrl+c first). Built 2026-12-23 (merge e2fae454): the item key's texts teach Ctrl+C first; the note is about that key, so the search strings themselves are still untested. ACCEPT: python tools/live_verdicts.py lists a worked verdict for LIVE-SEARCHSTR. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-VERDICTS-CLOSE. BLOCKED: operator act (one more try in game with a build that has the fix, then Worked or Refused).
  Blocked since 2026-11-24, unblocks on 2027-01-06.
- [ ] TC-BUILDFILE-LIVE-FIX (build) Fix what the game refused: An AshLight-made .build file loaded in game (verdict refused 2026-11-22, research 0027 section 5; refused again 2026-12-05, player note: not sure how to load a .build file into the game). Built 2026-12-23 (merge 050d04d2): the page and the guide say where to put the file or upload it; it is not proven that the game loads it. ACCEPT: python tools/live_verdicts.py lists a worked verdict for TC-BUILDFILE-LIVE. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-BUILDFILE-LIVE-CLOSE. BLOCKED: operator act (one more try in game with a build that has the fix, then Worked or Refused).
  Blocked since 2026-11-24, unblocks on 2027-01-06.
- [ ] REL-UPDATE-E2E-RC (build) Research 0066 F15: run rc.1 to rc.2 end to end on a clean Windows user (install rc.1; update --yes on a hand-written rc.2 releases/latest via a test-only allow_prerelease switch; auto trigger, Update now, relaunch, confirm, rollback), record in docs/ops; README troubleshooting names "re-run the install line" as the escape hatch. Why: the first updater cannot fix itself if broken; only injected-fetcher tests cover the network half. ACCEPT: a dated docs/ops record with each read-back; the README line; allow_prerelease refused outside pytest or a rehearsal flag. ZERO-CLICK: a release.py stage step. BLOCKED: session (interactive, game idle: Windows Sandbox is the clean user, two local artifacts, no tag and no publish; mark only the steps read back; decision 0117 point 10).
  Blocked since 2026-11-29, unblocks on 2026-12-29.
- [ ] REL-OWN-COPY-WEBDATA (build) BLOCKED: session (live state of the operator's installed copy on 8960). Set web_data true and web_data_ack in the operator's installed home through its core's POST /api/web-data after the hello proof, citing the order of 2026-11-29; read both back with GET /api/web-data; repeat whenever its snapshot reads ack_needed true. Player copies stay default OFF. Why: decision 0102 item 6. ACCEPT: GET /api/web-data on 8960 reads web_data true, acked true, ack_needed false, recorded in docs/ops with the date. ZERO-CLICK: the session does it; no operator act.
  Blocked since 2026-11-29, unblocks on 2026-12-29.
- [ ] SAVEDSEARCH-REGEX-NEWLINE (build) server/al/savedsearches.py checks an entry id with _ID.match(r"^s[0-9]{1,6}$") and a link host with _HOST.match(r"^...$"), and '$' also matches before a trailing newline, so a hand-edited saved_searches.json id "s1\n" is kept by clean_row (remove("s1") then answers GONE for it) and a link_hosts.json host "poe.ninja\n" is accepted; ninjalink.py already uses fullmatch for this reason. Use fullmatch (or \Z) at both sites. ZERO-CLICK: the stores drop a damaged entry on read by themselves, no player step. ACCEPT: a new test in tests/test_saved_searches.py shows clean_row with id "s1\n" raises SearchError, clean() drops that row, and load_hosts drops "poe.ninja\n" while "s1" and "poe.ninja" still pass.
- [ ] LANE-SEED-WEBDATA (build) A lane worktree follows the main checkout's current web-data setting: the seeding step in tools/al_lane.py copies the gitignored local settings only when the lane has none, so a lane keeps the web_data value of its first seed (dive lanes read it as off, and a copy seeded while on would stay on after the operator turns it off). Refresh that copy on every seed as SEED_FRESH is, and drop web_data from it when the main checkout's settings are gone. ACCEPT: a test in the al_lane seed tests shows a second seed_config moves an existing worktree copy of config/local.json from off to on and from on to off, and a missing main config/local.json leaves the copy's web_data off. ZERO-CLICK: every lane dispatch refreshes it by itself. SOURCE: research 0078 F1, filed 2026-12-22.
- [ ] CHECKED-ITEMS-ONE-NAME (build) The Prices card calls the list "Checked items" (button, page "Your checked items", "Clear checked items"), but its own sentences still name the removed "Price watch" card and "watched" items: server/al/pricewatch.py OFF_TEXT, OFF_EMPTY_TEXT, EMPTY_TEXT and QUIET_TEXT, web/pricewatch.js "Watched items cleared.", and the "price watch list" words of the store status lines in server/al/plug/stores.py. Pressing "Clear checked items" then reports that something else was cleared. Say "checked items" in all of them (design 0001 section 8, plain words) and put the core sentences into server/al/text/ with a docs/design/copy sheet so the design gate covers them. ZERO-CLICK: the card and status lines show the new words by themselves, no manual step. ACCEPT: a new test asserts that no shown sentence in those three sources holds "watch" in any case (identifiers, file names and ids excluded) and that the clear line reads "Checked items cleared.", and the design-reviewer verdict in docs/design/reviews.log is PASS with S1=0 S2=0.
- [ ] TEST-GFX-VRAM-REGBINARY (build) server/al/gfx.py parse() has an untested branch: a registry VRAM value that arrives as a list of bytes (REG_BINARY on some drivers, `isinstance(b, list)`) is decoded little-endian and overrides the CIM AdapterRAM, which stops at 4 GB; every profile in tests/test_gfx.py gives "bytes" as an int, so a wrong byte order or a dropped branch would read an 8 GB card as 4 GB or less with the suite green. ZERO-CLICK: a pure unit test in the suite; nothing for the player, no registry or PowerShell read. ACCEPT: a new test in tests/test_gfx.py gives parse() a profile with vram bytes [0, 0, 0, 0, 2, 0, 0, 0] and AdapterRAM 4293918720 and asserts gpu vram_gb == 8, gives a list holding a non-int entry without raising, and gives an all-zero list and asserts the AdapterRAM figure is used; python -m pytest -q tests/test_gfx.py passes.
- [ ] SAME-PATH-ONE-FORM (build) Seven identical `_same(a, b)` helpers (resolved-path equality, False on OSError, TypeError or ValueError) sit in tools/loop_depbot.py, tools/loop_steps/__init__.py, blocked_due.py, driver_restart.py, overlay_smoke.py, upstream_watch.py and tools/watch_sources/__init__.py; several of them decide whether a step acts on the live checkout, so a fix to one copy would miss the rest. Move the form into one small stdlib leaf module under tools/ and have all seven callers use it, each importing the way its loader allows. ZERO-CLICK: a code row with unchanged behaviour, no player step. ACCEPT: a new test asserts that exactly one function under tools/ has that body and that it answers True for two spellings of one folder and False for two different folders and for None, and python -m pytest -q over the test files python tools/test_select.py prints for the diff passes.
- [ ] ENGINE-RESUME-LINE-BOUND (build) Engine: server/al/resume.py _chunks_backward keeps every byte of a line that has no newline in `carry` and re-copies it with each older 1 MiB chunk, so a long newline-free run in Client.txt (the NUL padding after a crash that the tailer already guards with logfile.MAX_PARTIAL) is held in memory up to the 32 MB scan cap and copied again per chunk at core start. Drop a line longer than logfile.MAX_PARTIAL as the tailer does, skipping back to its starting newline so no piece of it is read as a line; every other line and the resumed state stay the same. ZERO-CLICK: the resume scan at core start is bounded by itself, no player step. ACCEPT: a new test in tests/test_resume.py puts 16 MiB of NUL bytes with no newline between a level-up line and a later zone line, asserts scan() returns that character, level and zone with a tracemalloc peak under 8 MiB, and shows a system-line shaped tail of an overlong line that starts on a chunk boundary is not read; python -m pytest -q tests/test_resume.py passes.
- [ ] UPG-CI-PYTHON-LINE-EOL (build) Upgrade sweep: the 3.11 interpreter branch that the workflows and the release toolchain JSON set comes to end of life in 2027-10 (research 0046 R3: hold it until then, then move on) and no upstream source reads that date, so the move would be noticed by nobody. Add one source (network opt-in only, HALT respected, once per 24 h, truthful User-Agent) that reads only the CPython release cycle file of the python/devguide repository (one exact address, verified when built, listed in a decision 0069 amendment) and files one session-only row from a row template when the branch named by the release toolchain JSON ends within 180 days or has ended; it never edits a workflow or that JSON. ZERO-CLICK: the loop tick reads the date and files the row by itself. ACCEPT: tests with a fake fetch and clock give no finding 181 days before the end date, one finding at 180 days and none on the next run, read a year-month end date as the first day of that month, fail with a shape cause on a missing branch, and make no request while the opt-in is off or HALT exists.

## Lane: data

- [ ] LIVE-1-AFK (data) Live-verify the AFK log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the AFK item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick); re-checked 2026-12-23: NOT SEEN in the installed copy's ledger.
  Blocked since 2026-11-20, unblocks on 2027-01-06.
- [ ] LIVE-1-CRUEL (data) Live-verify the Cruel area id log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the Cruel area id item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
  Blocked since 2026-11-20, unblocks on 2026-12-20.
- [ ] LIVE-1-GUILD (data) Live-verify the guild log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the guild item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick); re-checked 2026-12-23: NOT SEEN in the installed copy's ledger.
  Blocked since 2026-11-20, unblocks on 2027-01-06.
- [ ] LIVE-1-HIDEOUT (data) Live-verify the hideout log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the hideout item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick); re-checked 2026-12-23: NOT SEEN in the installed copy's ledger.
  Blocked since 2026-11-20, unblocks on 2027-01-06.
- [ ] LIVE-1-MAP (data) Live-verify the endgame Map area id log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the endgame Map area id item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick); re-checked 2026-12-23: NOT SEEN in the installed copy's ledger.
  Blocked since 2026-11-20, unblocks on 2027-01-06.
- [ ] LIVE-1-TRADE (data) Live-verify the trade request log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the trade request item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick); re-checked 2026-12-23: NOT SEEN in the installed copy's ledger.
  Blocked since 2026-11-20, unblocks on 2027-01-06.
- [ ] LIVE-1-WHISPER (data) Live-verify the whisper log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the whisper item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick); re-checked 2026-12-23: NOT SEEN in the installed copy's ledger.
  Blocked since 2026-11-20, unblocks on 2027-01-06.
- [ ] LIVE-WAYSTONE (data) Live-verify the waystone item text shape from the parse ledger's masked waystone block. ACCEPT: python tools/live1_report.py prints VERIFIED live for the waystone item. ZERO-CLICK: The operator only presses the item key on a waystone in normal play; the ledger keeps the masked shape by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick); re-checked 2026-12-23: NOT SEEN in the installed copy's ledger.
  Blocked since 2026-11-20, unblocks on 2027-01-06.
- [ ] DATA-PRICE-ALT-ASK (data) Ask a second PoE2 price source (poe2scout.com first) for written app-use permission and its contact and rate terms, then record the answer in a decision; a yes still needs the operator's floor amendment before any provider row (research 0064 G7; decision 0072 silence is not consent). ACCEPT: a decision file records the request, the answer or its absence, and the operator's ruling. ZERO-CLICK: one message sent by the operator; the rest is desk work. BLOCKED: operator act (draft ready at docs/ops/price-alt-ask-draft.md; operator sends).
  Blocked since 2026-11-27, unblocks on 2026-12-27.
- [ ] RES-MAP-CONTENT-LINES (data) List the PoE2 Client.txt lines that name a map mechanic or a named boss encounter, from AshLight's own masked shape ledger (decision 0071) and operator-pasted log only, each anchored and with a sighting count; propose map content tags for the map ladder (research 0064 G6). ACCEPT: a research note lists each line with its source and count, indexed in docs/research/README.md. ZERO-CLICK: the ledger fills while the operator plays; the read is the loop's. BLOCKED: gate (no map shapes; re-checked 2026-12-05: ledger span 2026-11-21T22 to 2026-11-29T21 UTC, about 8 days, the 7-day span is met; logshapes.json last written 2026-11-29 15:12; 53 shapes, campaign only, area_ids and waystone empty; re-check 2026-12-06; re-checked 2026-12-07, ops/runtime/logshapes.json unchanged since 2026-11-29 (no play); re-check 2026-12-14; re-checked 2026-12-17, logshapes.json still last written 2026-11-29 15:12, 53 shapes, area_ids and waystone empty, no map shapes (no play since); re-check 2026-12-31).
  Blocked since 2026-11-27, unblocks on 2026-12-31.
- [ ] UTIL-SEARCHSTR-TABLET (data) Extend server/al/theorycraft/searchstr.py with precursor tablet and relic search strings built from the cached snapshot's mod wording, within the in-game box limit (decision 0030) and behind the same Copy button as the waystone strings. ACCEPT: python -m pytest -q tests/test_searchstr.py passes with tablet and relic cases. ZERO-CLICK: rebuilt by themselves on build load and snapshot refresh; only the paste is the player's. The mod wording needs repoe-fork mods.json: move it from OPTIONAL_SOURCES into SOURCES under the same opt-in, with a dated decision 0009 amendment. The strings are not confirmed in game; no text claims they are (decision 0117). SOURCE: research 0071 section 5 (gap 8), filed 2026-11-30.
- [ ] TC-URL-POBCODES (data) Accept pob.codes build links (link https://pob.codes/b/<id>, raw code https://api.pob.codes/<id>/raw) in server/al/theorycraft/shareurl.py, which refuses the host today; the code format is unchanged, so codec.py stays as it is and pasting the code itself already works. ACCEPT: a decision records the site's terms and robots reading, and a share URL test with a fake fetch resolves a pob.codes link only while web data is on and refuses any other path. ZERO-CLICK: the player pastes the link as with the other build sites. SOURCE: research 0076 F3, filed 2026-12-17. BLOCKED: session (reads robots.txt, then the terms page, once, as the decision 0050 amendment of 2026-12-24 says; closes as rejected if either forbids the use).
  Blocked since 2026-12-17, unblocks on 2027-01-16.
- [ ] LIVE-1-CRUEL-RETIRE (data) Retire the Cruel live check if the game data has no Cruel area: confirm the cached world_areas export lists no C_G id, then drop the CRUEL item from tools/live1_report.py and server/al/logshapes.py and close LIVE-1-CRUEL; acts.py keeps reading C_G ids for old run history. ACCEPT: the export check is recorded with its date, python tools/live1_report.py lists no CRUEL item with its tests green, and LIVE-1-CRUEL is closed; if the export lists a C_G id, record that and change nothing. ZERO-CLICK: desk work by the loop, no player step. SOURCE: research 0078 F2, filed 2026-12-22.
- [ ] NINJA-DEEP-JSON (data) A deeply nested poe.ninja body raises RecursionError, which the price refresh does not catch: server/al/leagues.py parse_list and server/al/ninja.py parse_overview call json.loads on a body of up to 4 MB, and ninja.py _league_id and _refresh_rates catch only ValueError and FetchError, so the al-ninja thread dies, no last_error is saved and the cached league is not used. Make both parsers raise ValueError for a RecursionError. ZERO-CLICK: the refresh keeps the last good prices and retries on its own cadence, no player step. ACCEPT: tests with a fake fetch answering b"[" * 100000 for the league list (with a cached league_auto) and for the Currency overview show refresh() returning without raising, the cached league used, the old rates kept and last_error set for the overview.

## Lane: review

- [ ] TEST-SPLIT-B1-WATCH (review) B1 test_real_loop_body red once at 0.920 percent (3 clock steps, 46.9 ms) in the wave 59 batch 3 whole suite while the concurrent timing-calc stream of TEST-SERIAL-PHASE-CUT ran; 3 isolated gated reruns passed (0.616, 0.000, 0.000) and the next whole suite was green. If it reds again under the split phase 2, apply decision 0060's split reverses-if (SPLIT_TIMING False, or run B1 after both streams), never move the budget. A rescued B1 red (decision 0117) counts as a red here, not as green. ACCEPT: 5 later gated whole suites green on B1, or the split change landed with a soak. ZERO-CLICK: test-side only. DEPENDS: TEST-SERIAL-PHASE-CUT. BLOCKED: session (watch).
  Blocked since 2026-11-24, unblocks on 2027-01-07.
- [ ] TEST-DEMO-PORT-FLAKE (review) The session 30 first gated whole suite red on 3 tests in tests/test_port_lease.py and tests/test_play_states.py (29/29 pass alone, next whole suite green); suspected contention for the demo port block 8970-8975 in the parallel phase 1. Find the shared port or lease, then pin those tests to one xdist group or give them distinct ports; never widen a timeout. ACCEPT: the cause is named and 5 later gated whole suites are green on both files. ZERO-CLICK: test-side only.
- [ ] OVL-ROT-LINE (review) Decide whether the rotation gets an overlay line (decision 0100 item 7). ACCEPT: decisions 0014 and 0075 hold a dated amendment or a recorded no. ZERO-CLICK: One operator ruling; nothing for the player. DEPENDS: PLAY-ROT-VIEW. BLOCKED: needs an operator ruling to amend the 2 HUD lines plus one card rule; unblocks when the hand-off holds the operator's own line on it (operator).
  Blocked since 2026-11-29, unblocks on 2026-12-29.
- [ ] REL-AUTO-E2E (review) After the first release published by release.py auto, read back on the operator's installed copy: the check found it within 6 h, staged it, held 2 h, applied while game_idle and confirmed (logs/reports/last-update.json, Checks Installed copy row); record in docs/ops with the times; file a fix row on any miss. Why: decision 0102. DEPENDS: REL-AUTO-RUN REL-UPDATE-IDLE-APPLY REL-UPDATE-CHECK-6H REL-OWN-COPY-WEBDATA REL-UPDATE-TRIGGER-RECORD. ACCEPT: a dated docs/ops record shows published, staged, applied and confirmed times. ZERO-CLICK: read-back only. NOTE 2026-12-24: the installed copy went 0.8.0 to 0.10.0 on 2026-12-20 (staged 15:44:08Z, switched 15:45:31Z, confirmed 15:45:35Z, gate "idle"), but last-update.json does not say whether the idle apply or an Update now click started it. First record the trigger there; the next release then proves it.
- [ ] POB-GUI-REF-V0-26-0 (review) Record the PoB GUI reference for the v0.26.0 pin (runbook 9a step 3): load the reference build in the pinned PoB window, read its 17 sidebar outputs into the sidecar Cache tc_bridge gui_expected-v0.26.0.json with "pob": "v0.26.0", then re-measure the decision 0028 calc budgets. ACCEPT: python -m pytest -q tests/test_tc_bridge.py tests/test_tc_pob_drift_guard.py passes with the same-tag comparison (no acceptance used). ZERO-CLICK: a session does it. BLOCKED: session (game idle; the hash-pinned v0.26.0 portable build in the sidecar, no synthesized input, only its own window captured, no self-update; decision 0117 point 10. If that is not possible, record "not GUI confirmed"). Blocked since 2026-12-17, unblocks on 2027-01-17. SOURCE: POB-V0-26-0, filed 2026-12-17.
- [ ] TC-LOAD-BUDGET-QUIET (review) Replace the quiet estimates of the decision 0024 R7 amendment of 2026-12-17 with measurements: at the first gate on an idle machine, record the `MATH-PERF measured:` values of the uncached (tree 0_5) and cached (tree 1_0) first loads on the pinned PoB. ACCEPT: both measured quiet values are in that amendment, any ceiling change is justified against the full contended record (including the 4.32 and 4.59 s samples at 90-100 percent CPU), tests/test_math_perf.py is green under the gate, and no other budget moved. ZERO-CLICK: the loop reads the measured line from gate output. SOURCE: TC-LOAD-BUDGET-V0-26, filed 2026-12-17.
- [ ] LUAJIT-PIN-B82D612FE6D4 (review) LuaJIT v2.1 head is b82d612fe6d4 (pin 63c8f1a9b479): move the luajit pin of config/tc_pins.json, or record why not. ACCEPT: the pin names the new commit with re-computed hashes and green bridge tests, or a HOLD line says why. BLOCKED: next PoB pin move (decision 0018 amendment 2026-11-21 item 2: LuaJIT moves only together with a PoB move; a pin move needs two archive downloads and green bridge tests). HOLD 2026-12-18: not moved; the PoB pin moved to v0.26.0 on 2026-12-17 without needing LuaJIT, and a LuaJIT-only move would rebuild luajit.exe for every player with no calc gain; re-check at the next PoB move. Blocked since 2026-12-18, unblocks on 2027-01-17. SOURCE: watch tc-pins luajit b82d612fe6d4, filed 2026-12-18.
- [ ] POB-V0-27-0 (review) PoB-PoE2 v0.27.0 is out (pin v0.26.0); the static records are on main and the pin is on HOLD (decision 0004 pin log, ruling 2026-12-23). Move the pin once the later-move conditions hold: (1) in the same release or earlier, a notice when the active spec has none of the 19 quest nodes (ids in decision 0004), the ids read from the pinned tree and guarded; (2) Kindler states or composes quest rewards; (3) a live-green trial with every delta traced; (4) a 1_0 reference build with quest nodes. ACCEPT: tc_drift.py status shows the pin at v0.27.0 or later with the four conditions recorded, or the HOLD line is renewed. ZERO-CLICK: a session runs the trial and the move. BLOCKED: gate (v0.27.0 drops Config quest rewards with no migration, so a move now would silently lower saved builds); re-check on the date below or at the next PoB release. Blocked since 2026-12-20, unblocks on 2027-01-09. SOURCE: watch pob-release v0.27.0, filed 2026-12-20.

## Theorycraft and item optimization (decision 0004, research 0010)

Phase 1 is stdlib-only file interop with Path of Building PoE2; phase 2
adds the optional pinned LuaJIT + PoB calc subprocess. Rows run in order.
Every row carries the minimal-interaction constraint (CLAUDE.md, decision
0004): no click the app can safely make for the user, state updates itself,
and the row's own dev / test steps run unattended. ZERO-CLICK states how.

- [ ] TC-OAUTH-REG (review) Send the GGG application when registration reopens, record the answer.
  The application is ready: docs/ops/ggg-oauth-application.md (decision 0048); scopes:
  account:characters only.
  ACCEPT: python -m pytest -q tests/test_ascii_lf.py tests/test_research_numbers.py
  tests/test_leak_sweep.py tests/test_audit_pass2.py passes; the decision holds a dated line for the
  send and, when it comes, GGG's reply to each of the three questions. ZERO-CLICK: No reminder: the
  watch raises the flag and the loop files the row; one operator act when it does. DEPENDS:
  DATA-GGG-APPLICATION. BLOCKED: GGG reopens OAuth application registration; unblocks when
  ops/runtime/ggg_docs/REG_OPEN exists (the settled decision 0044 watch; its index-page read is
  under operator decision A-01), or the hand-off holds the operator's own line 'REG OPEN (operator)'
  (GGG). GGG registration still closed (checked 2026-12-17).
  Blocked since 2026-11-16, unblocks on 2027-01-16.
- [ ] TC-IMPORT (build) Character import through GGG's OAuth, one browser approval per 7 days at
  most (decision 0048). ACCEPT: python -m pytest -q
  tests/test_tc_import.py tests/test_gggapi.py tests/test_floor_static.py passes. ZERO-CLICK: One
  Connect click per session and one Refresh click per re-read until GGG's written yes; after it no
  click between approvals. A lapse shows the last import with its age on the dashboard, never the
  overlay. DEPENDS: TC-CHARJSON-SHAPES, TC-GGG-CLIENT-CORE, TC-OAUTH-REG, DATA-GGG-APPLICATION.
  BLOCKED: GGG reopens OAuth registration (the docs watch raises ops/runtime/ggg_docs/REG_OPEN) and
  grants AshLight a public client; event fetches and stored refresh also wait for GGG's written
  answers to F-083 questions 1 and 2; unblocks when a client id granted to AshLight is recorded in
  gitignored config/local.json after the operator sends the prepared application (F-149) (GGG).
  GGG registration still closed (checked 2026-12-17).
  Blocked since 2026-11-16, unblocks on 2027-01-16.

## Research-filed features (AREA-RES 2026-11-17, research 0020)

Ranked in research 0020; floor checks there. Rulings by adjudicator
recorded in research 0018 section 3.

- [ ] GATE-ACT5-SEEN (data) Gate: the operator's own log shows Act
  5. BLOCKED: gate, flipped by the launch watcher (run history or
  parse ledger); re-checked 2026-12-19: no G5_ area in zone visits, run history or
  the ledger (last play 2026-11-29).
  Blocked since 2026-11-18, unblocks on 2027-01-02.
- [ ] UTIL-10-LOG (build) PoE2 1.0 log shapes: runbook steps 2, 3
  and 5 from tools/live1_report.py output. ACCEPT: every new shape
  has a fixture and a passing test. DEPENDS: GATE-POE2-10,
  GATE-ACT5-SEEN. ZERO-CLICK: opens after the first 1.0 session.
- [ ] TC-CURX (build) Hourly exchange history from GGG's documented public Currency Exchange API
  (`web.poecdn.com/api/currency-exchange/poe2/<hour>`, research 0018). Deferred (F-206): opens on
  GGG's written answer to question 3 or an own client. BLOCKED: no AshLight OAuth
  client (adjudicator ruling 2026-11-17: standalone executables must use a public OAuth client);
  unblocks when GGG grants AshLight a public OAuth client (TC-OAUTH-REG done) or exempts scope-less
  endpoints in writing (question 3 of DATA-GGG-APPLICATION) (GGG; a session records it). No package
  in docs/plan/07 (Coverage: not adopted, F-206 disposition); cut if poe.ninja's exchange data stays
  sufficient. ACCEPT: when unblocked, OAuth UA, immutable-hour cache, parser tests. ZERO-CLICK:
  background fetch on the hourly boundary once enabled.
  Blocked since 2026-11-17, unblocks on 2027-01-17 (re-dated 2026-12-18: no OAuth client yet).

## Execution plan (docs/plan/07-execution-plan.md)

The packages of docs/plan/packages.json that are still parked; every other
package is done (docs/roadmap/archive/). docs/plan/08 section 9 says how a
parked row is released.

### Parked

- [ ] DATA-LOOT-TALLY (build) Loot tally from the items the player checked. ACCEPT: python -m pytest
  -q tests/test_loot_tally.py tests/test_util_price_watch.py tests/test_util_maprun.py passes and
  npm test --prefix app passes. ZERO-CLICK: Counted on presses the player already makes. DEPENDS:
  DATA-CONTACT-FIELD, DATA-DIAG-SEAM, DATA-GUIDE-MERGE, DATA-GUIDE-ONE-BLOCK, DATA-GUIDE-BOSS,
  TC-PRESS-FIXTURES. The fixtures are authored, so the feature is "not confirmed in game" (decision 0117).
- [ ] TC-WAYSTONE-TUNE (build) A waystone card the player can tune (core). ACCEPT: python -m pytest
  -q tests/test_waystone.py tests/test_waystone_reward.py tests/test_ux_settings_io.py
  tests/test_overlay_layout.py passes. ZERO-CLICK: Defaults unchanged; tuning is optional and saved
  on change. DEPENDS: TC-PRESS-FIXTURES, TC-WEIGHTS-DELTA-EXPORT, TC-CALC-IDLE. The fixtures are authored, so the feature is "not confirmed in game" (decision 0117).
- [ ] TC-BUILD-FILEPICK (build) Load a build from a save file the player picks. ACCEPT: python -m
  pytest -q tests/test_tc_build_filepick.py tests/test_http_security.py passes and npm test --prefix
  app passes. ZERO-CLICK: One pick per build change, the player's own act; no folder read, no
  watcher. DEPENDS: TC-CARD-PARTS-WEB. BLOCKED: operator decision Q-02 file half: one line in the
  CLAUDE.md read list allowing a file the player picks in AshLight's own page (bytes only, never a
  path or a stored copy); unblocks when the operator adds that read-list line to CLAUDE.md in their
  own words; until then nothing of F-058 is built (operator); re-checked 2026-12-19: no Q-02 line in CLAUDE.md.
  Blocked since 2026-11-18, unblocks on 2027-01-18.
- [ ] AUTO-24 (build) POLICY-QUOTES: the floor's 12 source quotes under watch. ACCEPT: `python -m
  pytest -q tests/test_policy_wording_watch.py tests/test_ggg_docs_watch.py
  tests/test_watch_rows.py` passes. ZERO-CLICK: Unattended once allowed: same six pages, cadence and
  identity as decision 0044, no new request. DEPENDS: AUTO-05, LOOP-WATCH-ROWS, LOOP-WATCH-WIRE,
  AUTO-11. BLOCKED: operator decision A-01: one floor line saying whether GGG's developer-docs pages
  outside the API Reference and Data Exports may be read (the 12 quotes live on the index page);
  unblocks when the operator writes that floor line in CLAUDE.md and it allows the index page
  (operator); re-checked 2026-12-19: A-01 still unanswered, the floor line is unchanged.
  Blocked since 2026-11-18, unblocks on 2027-01-18.
- [ ] TC-WAYSTONE-TUNE-UI (build) Waystone rule switches on the dashboard. ACCEPT: npm test --prefix
  app passes and python -m pytest -q tests/test_ux_review.py tests/test_a11y.py passes. ZERO-CLICK:
  Defaults unchanged; one change per rule the player wants different. DEPENDS: TC-WAYSTONE-TUNE,
  TC-WEIGHTS-DELTA-UI.
- [ ] TC-IMPORT-UI (build) Connect and Refresh controls on the Build tab. ACCEPT: npm test --prefix
  app passes and python -m pytest -q tests/test_ux_review.py tests/test_a11y.py passes. ZERO-CLICK:
  One Connect click per session and one Refresh click per re-read until GGG's written yes; none
  after it. DEPENDS: TC-IMPORT, TC-CARD-PARTS-WEB. BLOCKED: the core half of the import; unblocks
  when TC-IMPORT is merged (package TC-IMPORT); re-checked 2026-12-19: TC-IMPORT waits on GGG
  (registration closed).
  Blocked since 2026-11-18, unblocks on 2027-01-16.
- [ ] OVL-ITEM-KEY-CTRL (build) Item-check default chord moves under Ctrl once the operator names a
  free letter. ACCEPT: node --test app/test/hotkey.test.js app/test/eval.test.js and python -m
  pytest -q tests/test_audit_pass5_low.py tests/test_floor_static.py pass with the new default in
  the case table. ZERO-CLICK: Two presses under one hold (the player's own Ctrl+C, then the AshLight
  key); the floor forbids fewer with the clipboard. Nothing is sent to the game. DEPENDS:
  OVL-KEYS-WEB, OVL-COPY-FIRST. BLOCKED: operator decision Q-09 (two one-minute key checks);
  unblocks when the operator reports whether Alt+Shift+E / Alt+Shift+A flip the keyboard layout with
  two layouts installed and names one unbound Ctrl+letter next to C from the game's key binds
  (operator); re-checked 2026-12-19: Q-09 still unanswered.
  Blocked since 2026-11-18, unblocks on 2027-01-18.
- [ ] DATA-NINJA-RELEASE-ON (build) Turn release-build poe.ninja polling on after poe.ninja's yes.
  ACCEPT: python -m pytest -q tests/test_price_cadence.py passes and the decision file quotes the
  answer with its date. ZERO-CLICK: Nothing for players. DEPENDS: DATA-PRICE-CADENCE. BLOCKED:
  poe.ninja's answer to the Q-05 message; unblocks when the operator pastes poe.ninja's written yes
  (or its mirror request, which opens a new decision instead); silence is not consent (poe.ninja); re-checked 2026-12-19: no answer recorded (OA-2 skipped in writing).
  Blocked since 2026-11-18, unblocks on 2027-01-18.
- [ ] PLAY-MAP-MODE-ON (build) Switch map mode on in region C. ACCEPT: python -m pytest -q
  tests/test_play_view.py tests/test_play_fit.py passes with play.map_ok true: the map state shows
  mode map in region C within its track and a replayed session shows the map block in a map and the
  guide in a campaign zone. ZERO-CLICK: Follows the log; no click. DEPENDS: PLAY-TD-07B-PLAY-CARDS,
  PLAY-TD-11-CONTEXT, RUN-LEDGER-REPORT. BLOCKED: A live sighting of the endgame map area prefix in
  the parse ledger of F-061 (RUN cluster); unblocks when python tools/live1_report.py (built by
  RUN-LEDGER-REPORT) prints VERIFIED live for the endgame Map area-id prefix item of LIVE-1 (normal play is enough); re-checked 2026-12-19: live1_report shows LIVE-1-MAP NOT SEEN (last play
  2026-11-29).
  Blocked since 2026-11-18, unblocks on 2027-01-02.
- [ ] TC-PRESS-FIXTURES (review) Item-text fixtures for six shapes (rare gear, a unique, a currency stack, a waystone, a tablet, a gem; plain and advanced copy), written from research 0003. Label each "authored, not confirmed in game"; the Path of Building spec files may be read for the shape, never copied. An unrecognised line must show nothing, never a guess. ACCEPT: python -m pytest -q tests/test_press_fixtures.py tests/test_math_item.py tests/test_leak_sweep.py passes with six shapes present and labelled. ZERO-CLICK: no sample presses; dev_press_samples stays off, and a real sample later replaces its fixture. DEPENDS: TC-PRESS-SAMPLES.
- [ ] DATA-GUIDE-GAP-TUNE (build) Tune the clear-or-push threshold from play data. ACCEPT: python -m
  pytest -q tests/test_zone_guide.py tests/test_util_underlevel.py passes and the commit message
  cites the sample size. ZERO-CLICK: Automatic for the player; the data comes from normal play.
  DEPENDS: DATA-GUIDE-MERGE, DATA-GUIDE-BOSS, RUN-LEDGER-WIRE. BLOCKED: two weeks of
  level-minus-zone-level data per campaign zone exit; unblocks when the parse ledger packages
  (RUN-LEDGER-CORE, RUN-LEDGER-CONSENT (folded into RUN-METRICS-SITES), RUN-LEDGER-WIRE; F-061) are
  merged with the per-exit gap bucket, and the player's ledger spans 14 days of campaign play (normal play is enough); re-checked 2026-12-19: the ledger spans 2026-11-21 to 2026-11-29, under 14 days.
  Blocked since 2026-11-18, unblocks on 2027-01-02.
- [ ] TC-AFFIX-LINE (build) Affix line on the item card. ACCEPT: python -m pytest -q
  tests/test_tc_affix_line.py tests/test_eval_text.py passes. ZERO-CLICK: Same press; no click.
  DEPENDS: TC-CARD-PARTS, TC-PRESS-FIXTURES. The fixtures are authored, so the feature is "not confirmed in game" (decision 0117).
- [ ] PLAY-F-204B-SR-RUN (build) One real screen-reader pass: the run and its transcript. ACCEPT:
  python -m pytest -q tests/test_sr_pass.py tests/test_ascii_lf.py tests/test_leak_sweep.py passes
  with docs/design/screen-reader-pass.md present: it is dated, lists the five steps, and has no
  unnamed or doubled announcement. ZERO-CLICK: A dev task run once with the operator's go-ahead; no
  player step. DEPENDS: PLAY-F-204A-SR-TOOL. BLOCKED: The operator confirms the game is closed (not
  only that they are not playing) and game_idle is true; speech output and a visible browser on this
  machine; unblocks when The operator says in their own words that the game is closed and allows one
  run with speech output and a visible browser; the agent then runs python tools/sr_pass.py with the
  operator flag once, game_idle true, and commits the transcript (operator); re-checked 2026-12-19: no go-ahead recorded.
  Blocked since 2026-11-18, unblocks on 2027-01-18.
- [ ] RUN-OVL-BUDGET-CLOSE (review) Close OVL-BUDGET from the installed copy's budget log (play
  runs on the installed copy since the cut-over of 2026-11-29; it logs to its own home, research
  0077). ACCEPT: python -m server.al.budgetlog check --file <installed home>/logs/budget.jsonl
  --since 2026-12-01 exits 0 and prints at least 10 rows tagged in map with the overlay
  shown (the home is the installed copy's AL_HOME / install dir, resolved from the host's
  gitignored config/local.json, never written in a tracked file), and python -m pytest -q
  tests/test_ascii_lf.py tests/test_research_numbers.py tests/test_leak_sweep.py passes.
  ZERO-CLICK: The operator only plays one map with the installed client running. DEPENDS:
  RUN-BUDGET-LOG-CORE, RUN-BUDGET-LOG-CLIENT, RUN-BUDGET-TESTS-LIVE. BLOCKED:
  normal play on the installed copy with the budget log on (no operator act); closes from the
  installed log; re-checked 2026-12-19: the checkout's budgetlog check has
  0 in_map rows (4438 rows) and FAIL on 1043 breaches (1034 B10, 9 B12; row BUDGET-LOG-B10-B12).
  Blocked since 2026-11-18, unblocks on 2027-01-02.
