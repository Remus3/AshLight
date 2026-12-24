# AshLight ROADMAP

Open work only, as lane rows the loop (`tools/al_loop.py`) can dispatch.
Format: `- [ ] ID (lane) title. ACCEPT: ...`; `(priority)` jumps the queue.
Rows are filed as `docs/roadmap/new/<ID>.md` and closed as
`docs/roadmap/done/<ID>.md`, and folded in at /done.

REL-PREP row template, filed at each wave end (AUTO-16): `- [ ] REL-PREP-<n>
(build) Prepare release X.Y.Z: docs_fresh.py index --write, docs_fresh.py check,
shots.py check; release.py bump X.Y.Z; release.py notes X.Y.Z --write; curate the
notes (remove the STUB mark); release.py notes --changelog; commit; release.py
stage. Never tags or pushes. On stage PASS set this row to BLOCKED: operator
phrase "release X.Y.Z" (stage PASS). DEPENDS: <the wave's row ids>. ACCEPT:
stage.json verdict PASS for X.Y.Z at HEAD. ZERO-CLICK: unattended up to the one
operator phrase.`

## Lane: build

- FOLDED 2026-11-18: LIVE-1 -> RUN-LEDGER-CORE, RUN-LEDGER-WIRE, RUN-LEDGER-REPORT, RUN-LIVE1-FIXTURES (docs/plan/07 Coverage; the old row text is in git history).
- FOLDED 2026-11-18: TEST-LIVE-CLICKS -> RUN-LIVE-CLICKS-STRIKE, RUN-LEDGER-WIRE, RUN-LEDGER-REPORT, RUN-LIVE-CLICKS-CLOSE (docs/plan/07 Coverage; the old row text is in git history).
- FOLDED 2026-11-18: OVL-BUDGET -> RUN-BUDGET-LOG-CORE, RUN-BUDGET-LOG-CLIENT, RUN-OVL-BUDGET-CLOSE (docs/plan/07 Coverage; the old row text is in git history).
- [ ] TC-TREE-URL-ASC-CHECK (build) Verify the ruled ascendancy byte of the version 7 tree link (server/al/theorycraft/treeurl.py: 1 + the 0-based position in the class ascendancies list of the cached tree export, placeholders kept) against a real GGG passive tree link that includes an ascendancy; decode it, compare, add it as a fixture and fix the mapping if it differs. ACCEPT: python -m pytest -q tests/test_tc_treeurl.py passes with the real link as a fixture. ZERO-CLICK: the operator pastes one tree link from the game once; the check is automatic. DEPENDS: TC-TREE-URL. BLOCKED: operator act (paste one real GGG tree link with an ascendancy chosen).
  Blocked since 2026-11-24, unblocks on 2026-12-24.
- [ ] LIVE-FILTER-FIX (build) Fix what the game refused: The downloaded AshLight filter snippet imported in game (verdict refused 2026-11-22, research 0022 section 5; refused again 2026-12-05, player note: it does not show up in the in-game item filter list). Built 2026-12-23 (merge 050d04d2): the page and the guide say where to put the file; it is not proven that the game loads it. ACCEPT: python tools/live_verdicts.py lists a worked verdict for LIVE-FILTER. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-VERDICTS-CLOSE. BLOCKED: operator act (one more try in game with a build that has the fix, then Worked or Refused).
  Blocked since 2026-11-24, unblocks on 2027-01-06.
- [ ] LIVE-FILTER-MERGE-FIX (build) Fix what the game refused: A merged filter (your filter plus AshLight's blocks) loaded in game (verdict refused 2026-11-22, research 0022 section 5; refused again 2026-12-05, player note: it does not show up in the in-game item filter list). Built 2026-12-23 (merge 050d04d2): the page and the guide say where to put the file; it is not proven that the game loads it. ACCEPT: python tools/live_verdicts.py lists a worked verdict for LIVE-FILTER-MERGE. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-VERDICTS-CLOSE. BLOCKED: operator act (one more try in game with a build that has the fix, then Worked or Refused).
  Blocked since 2026-11-24, unblocks on 2027-01-06.
- [ ] LIVE-SEARCHSTR-FIX (build) Fix what the game refused: A copied search string pasted into a game search box (verdict refused 2026-11-22, research 0025 section 4; refused again 2026-12-05, player note: the item key (alt+shift+e) does not work because nothing gets copied with ctrl+c first). Built 2026-12-23 (merge e2fae454): the item key's texts teach Ctrl+C first; the note is about that key, so the search strings themselves are still untested. ACCEPT: python tools/live_verdicts.py lists a worked verdict for LIVE-SEARCHSTR. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-VERDICTS-CLOSE. BLOCKED: operator act (one more try in game with a build that has the fix, then Worked or Refused).
  Blocked since 2026-11-24, unblocks on 2027-01-06.
- [ ] TC-BUILDFILE-LIVE-FIX (build) Fix what the game refused: An AshLight-made .build file loaded in game (verdict refused 2026-11-22, research 0027 section 5; refused again 2026-12-05, player note: not sure how to load a .build file into the game). Built 2026-12-23 (merge 050d04d2): the page and the guide say where to put the file or upload it; it is not proven that the game loads it. ACCEPT: python tools/live_verdicts.py lists a worked verdict for TC-BUILDFILE-LIVE. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-BUILDFILE-LIVE-CLOSE. BLOCKED: operator act (one more try in game with a build that has the fix, then Worked or Refused).
  Blocked since 2026-11-24, unblocks on 2027-01-06.
- [ ] REL-UPDATE-E2E-RC (build) Research 0066 F15: run rc.1 to rc.2 end to end on a clean Windows user (install rc.1; update --yes on a hand-written rc.2 releases/latest via a test-only allow_prerelease switch; auto trigger, Update now, relaunch, confirm, rollback), record in docs/ops; README troubleshooting names "re-run the install line" as the escape hatch. Why: the first updater cannot fix itself if broken; only injected-fetcher tests cover the network half. ACCEPT: a dated docs/ops record with each read-back; the README line; allow_prerelease refused outside pytest or a rehearsal flag. ZERO-CLICK: a release.py stage step. BLOCKED: operator act (two rc tags, a clean Windows user).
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
- [ ] UTIL-SEARCHSTR-TABLET (data) Extend server/al/theorycraft/searchstr.py with precursor tablet and relic search strings built from the cached snapshot's mod wording, within the in-game box limit (decision 0030) and behind the same Copy button as the waystone strings. ACCEPT: python -m pytest -q tests/test_searchstr.py passes with tablet and relic cases. ZERO-CLICK: rebuilt by themselves on build load and snapshot refresh; only the paste is the player's. DEPENDS: LIVE-SEARCHSTR-FIX. BLOCKED: gate (the game refused a pasted search string on 2026-11-22 and LIVE-SEARCHSTR-FIX is open; the mod wording needs repoe-fork mods.json, today only in the snapshot's OPTIONAL_SOURCES, so a decision 0009 amendment must move it into SOURCES under the same opt-in); unblocks when LIVE-SEARCHSTR-FIX is done and that amendment lands. SOURCE: research 0071 section 5 (gap 8), filed 2026-11-30.
  Blocked since 2026-11-30, unblocks on 2026-12-30.
- [ ] TC-URL-POBCODES (data) Accept pob.codes build links (link https://pob.codes/b/<id>, raw code https://api.pob.codes/<id>/raw) in server/al/theorycraft/shareurl.py, which refuses the host today; the code format is unchanged, so codec.py stays as it is and pasting the code itself already works. ACCEPT: a decision records the site's terms and robots reading, and a share URL test with a fake fetch resolves a pob.codes link only while web data is on and refuses any other path. ZERO-CLICK: the player pastes the link as with the other build sites. SOURCE: research 0076 F3, filed 2026-12-17. BLOCKED: operator act (paste the pob.codes terms and robots.txt text; tools/webfetch.py refuses both hosts, decision 0050).
  Blocked since 2026-12-17, unblocks on 2027-01-16.
- [ ] LIVE-1-CRUEL-RETIRE (data) Retire the Cruel live check if the game data has no Cruel area: confirm the cached world_areas export lists no C_G id, then drop the CRUEL item from tools/live1_report.py and server/al/logshapes.py and close LIVE-1-CRUEL; acts.py keeps reading C_G ids for old run history. ACCEPT: the export check is recorded with its date, python tools/live1_report.py lists no CRUEL item with its tests green, and LIVE-1-CRUEL is closed; if the export lists a C_G id, record that and change nothing. ZERO-CLICK: desk work by the loop, no player step. SOURCE: research 0078 F2, filed 2026-12-22.
- [ ] NINJA-DEEP-JSON (data) A deeply nested poe.ninja body raises RecursionError, which the price refresh does not catch: server/al/leagues.py parse_list and server/al/ninja.py parse_overview call json.loads on a body of up to 4 MB, and ninja.py _league_id and _refresh_rates catch only ValueError and FetchError, so the al-ninja thread dies, no last_error is saved and the cached league is not used. Make both parsers raise ValueError for a RecursionError. ZERO-CLICK: the refresh keeps the last good prices and retries on its own cadence, no player step. ACCEPT: tests with a fake fetch answering b"[" * 100000 for the league list (with a cached league_auto) and for the Currency overview show refresh() returning without raising, the cached league used, the old rates kept and last_error set for the overview.

## Lane: review

- [ ] TEST-SPLIT-B1-WATCH (review) B1 test_real_loop_body red once at 0.920 percent (3 clock steps, 46.9 ms) in the wave 59 batch 3 whole suite while the concurrent timing-calc stream of TEST-SERIAL-PHASE-CUT ran; 3 isolated gated reruns passed (0.616, 0.000, 0.000) and the next whole suite was green. If it reds again under the split phase 2, apply decision 0060's split reverses-if (SPLIT_TIMING False, or run B1 after both streams), never move the budget. ACCEPT: 5 later gated whole suites green on B1, or the split change landed with a soak. ZERO-CLICK: test-side only. DEPENDS: TEST-SERIAL-PHASE-CUT. BLOCKED: session (watch).
  Blocked since 2026-11-24, unblocks on 2026-12-24.
- [ ] TEST-DEMO-PORT-FLAKE (review) The session 30 first gated whole suite red on 3 tests in tests/test_port_lease.py and tests/test_play_states.py (29/29 pass alone, next whole suite green); suspected contention for the demo port block 8970-8975 in the parallel phase 1. Find the shared port or lease, then pin those tests to one xdist group or give them distinct ports; never widen a timeout. ACCEPT: the cause is named and 5 later gated whole suites are green on both files. ZERO-CLICK: test-side only. BLOCKED: session (watch).
  Blocked since 2026-11-27, unblocks on 2026-12-27.
- [ ] OVL-ROT-LINE (review) Decide whether the rotation gets an overlay line (decision 0100 item 7). ACCEPT: decisions 0014 and 0075 hold a dated amendment or a recorded no. ZERO-CLICK: One operator ruling; nothing for the player. DEPENDS: PLAY-ROT-VIEW. BLOCKED: needs an operator ruling to amend the 2 HUD lines plus one card rule; unblocks when the hand-off holds the operator's own line on it (operator).
  Blocked since 2026-11-29, unblocks on 2026-12-29.
- [ ] REL-AUTO-E2E (review) After the first release published by release.py auto, read back on the operator's installed copy: the check found it within 6 h, staged it, held 2 h, applied while game_idle and confirmed (logs/reports/last-update.json, Checks Installed copy row); record in docs/ops with the times; file a fix row on any miss. Why: decision 0102. DEPENDS: REL-AUTO-RUN REL-UPDATE-IDLE-APPLY REL-UPDATE-CHECK-6H REL-OWN-COPY-WEBDATA. ACCEPT: a dated docs/ops record shows published, staged, applied and confirmed times. ZERO-CLICK: read-back only. NOTE 2026-12-17: no idle apply is proven yet. 0.3.0 and 0.4.0 were applied by hand and 0.8.0 probably by an Update now click. Next candidate: 0.9.0 on the installed copy (now 0.8.0), left idle with no click. It also carries the no-manual-step proof of DEP-18.
- [ ] POB-GUI-REF-V0-26-0 (review) Record the PoB GUI reference for the v0.26.0 pin (runbook 9a step 3): load the reference build in the pinned PoB window, read its 17 sidebar outputs into the sidecar Cache tc_bridge gui_expected-v0.26.0.json with "pob": "v0.26.0", then re-measure the decision 0028 calc budgets. ACCEPT: python -m pytest -q tests/test_tc_bridge.py tests/test_tc_pob_drift_guard.py passes with the same-tag comparison (no acceptance used). ZERO-CLICK: none possible, a GUI read. BLOCKED: operator (a GUI read is a physical act). Blocked since 2026-12-17, unblocks on 2027-01-17. SOURCE: POB-V0-26-0, filed 2026-12-17.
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

### Math (non-engine; area-math lane, 2026-11-17)

Legitimate math around PoB interop, never an own damage / EHP calc engine
(decision 0004): parsing, normalisation, value and codec robustness. Stat
weights derived from PoB outputs stay with TC-DELTA.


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
- FOLDED 2026-11-18: TC-BUILDFILE-LIVE -> RUN-BUILDFILE-LIVE-CLOSE (docs/plan/07 Coverage; the old row text is in git history).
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

## Research-filed features, batch 2 (AREA-RES 2026-11-17, research 0022-0023)

Ranked in research 0023; loot filter ruling (adjudicator) in 0022 section 3.


## Research-filed features, batch 3 (AREA-RES 2026-11-17, research 0028)

Ranked in research 0028; floor rulings (adjudicator 2026-11-17) in its
section 6. Phone view over the LAN is an OPERATOR decision (CLAUDE.md:
LAN access stays off), not a row.


## Research-filed features, batch 4 (AREA-RES 2026-11-17, research 0031)

Ranked in research 0031; floor rulings G / H / I (adjudicator 2026-11-17)
in its section 5. UTIL-CRAFT-SLOTS and UTIL-ATLAS-PROGRESS are listed
there only; Acts 5-6 boss / zone data rides UTIL-1.0-POST.


## Research-filed features, batch 5 (AREA-RES 2026-11-17, research 0032)

Ranked in research 0032; floor rulings J / K / L (adjudicator 2026-11-17)
in its section 6. UTIL-ATLAS-PROGRESS and LANG-PACKS are listed there
only (blocked on live 1.0 / localised logs).


## Game settings advisor (operator order 2026-11-16)

## Design and UX audit (operator order 2026-11-16)

Uses the design-reviewer agent (.claude/agents/design-reviewer.md) and the
design docs in docs/design/, both made by a separate agent.




Rows filed by the first audit (docs/design/0002-first-audit.md; S1 = worst).
Run after DESIGN-AUDIT, ahead of DESIGN-GATE.

## Testing and hardening (AREA-TEST, session 4)



## Utility (lane area-util, 2026-11-17)


## Ops

Operator answers 2026-11-26 (session 29): OA-8 done (web_data on, contact = the project's issues
page, web_data_ack 1; read back by GET /api/web-data: web_data true, contact_set true, acked true,
blocked null). OA-5 answered: default kept (the gh account as holder, name AshLight). OA-9
answered: decision 0017 kept (trade link only). Every other operator act keeps its default.


## Audit 2026-11-17 (docs/audit/2026-11-17-audit.md)

Low findings filed by AREA-AUDIT; the medium ones were fixed in the audit
merge. Each row names the finding ids it closes.






- FOLDED 2026-11-18: AUDIT-P8-LOW -> RUN-START-REASON-CORE, RUN-OBS-LOGS-SHELL, RUN-LADDER-TICK, RUN-REPORT-FIELDS, RUN-P8-8-CHARMIX, RUN-BUDGET-TESTS-DASH (docs/plan/07 Coverage; the old row text is in git history); P8-3 to P8-8 all landed, the last RUN-P8-8-CHARMIX in wave 34, 2026-11-23).


- FOLDED 2026-11-18: CODE-HEALTH-FOLLOWUP -> TEST-STATE-EQUIV, RUN-ZONE-RESET, TEST-STATE-TEXT-2, TEST-STATE-TEXT-3, TEST-STATE-TEXT-4, TEST-STATE-TEXT-PINS, TEST-WEB-FMT, RUN-DURABLE-CRLF (docs/plan/07 Coverage; the old row text is in git history). Item (1) state.py text split delivered 2026-11-21 by TEST-STATE-TEXT-PINS (server/al/text/, design gate and reviewer moved); item (2) web/ pad / duration / clock dedup delivered 2026-11-19 by TEST-WEB-FMT; item (3) CRLF runtime writers (F-014) delivered 2026-11-18 by RUN-DURABLE-CRLF. All three done; closed.


- FOLDED 2026-11-18: MERGE-SEAMS-FOLLOWUP -> PLAY-TD-01B-FIT-HARNESS, PLAY-TD-09B-SKELETON, PLAY-TD-09C-BAR (docs/plan/07 Coverage; the old row text is in git history). F1 (Play fit with both slots full) delivered 2026-11-18 by PLAY-TD-01B-FIT-HARNESS (figures in docs/design/play-fit-figures.md); F4 (Play column focus) delivered 2026-11-18 by PLAY-TD-09B-SKELETON; F2 (one bar status word, live-region cap 11) delivered 2026-11-18 by PLAY-TD-09C-BAR; F5 and F7 delivered 2026-11-18 by PLAY-MERGE-SEAMS-F5-F7, folded into PLAY-TD-09C-BAR. All of F1, F2, F4, F5, F7 done; closed.

- FOLDED 2026-11-18: S5-FOLLOWUP -> DATA-GUIDE-FACTS, DATA-GUIDE-GAP-TUNE, OVL-ZONE-CARD, OVL-LINE2-GUIDE (docs/plan/07 Coverage; the old row text is in git history).


## Execution plan (docs/plan/07-execution-plan.md)

One row per package of docs/plan/packages.json (396 rows, landed 2026-11-18 from
`python tools/plan_check.py rows`), grouped by wave in merge order. docs/plan/07 is the
plan; docs/plan/08 says how a session runs a wave and how it flips a row.
Session rows carry `BLOCKED: session wave <n>`: the loop lists them and never dispatches
them (08 section 8). Parked rows (wave 99) carry `BLOCKED: <on>; unblocks when <condition>
(<who>)`. The 16 loop-owned rows carry no BLOCKED and name their deps in `DEPENDS:`; the
current parser does not read `DEPENDS:` (LOOP-ROWFILES-WORK, wave 3, teaches it), so until
then ops/loop/control/HALT alone holds them; HALT stays until AUTO-21 (wave 6), which
depends on LOOP-ROWFILES-WORK (07, HALT removal and the headless loop).
Rows whose id was already an open row were replaced in place (pointer lines below); open
rows that packages cover under other ids keep a FOLDED pointer line where they were.

### Wave 0: plan landing


### Wave 1: loop and watchers, local security, reliability and observability


### Wave 2: loop and watchers, local security, reliability and observability


### Wave 3: loop and watchers, tests and code seams, theorycraft


### Wave 4: go-public, Play tab and dashboard, theorycraft


### Wave 5: Play tab and dashboard, reliability and observability, overlay and client


### Wave 6: Play tab and dashboard, local security, reliability and observability


### Wave 7: Play tab and dashboard, tests and code seams, reliability and observability


### Wave 8: tests and code seams, install and release, reliability and observability


### Wave 9: install and release, tests and code seams, overlay and client


### Wave 10: install and release, overlay and client, tests and code seams


### Wave 11: install and release, theorycraft, tests and code seams


### Wave 12: install and release, overlay and client, theorycraft


### Wave 13: loop and watchers, reliability and observability, theorycraft


### Wave 14: reliability and observability, install and release, theorycraft


### Wave 15: loop and watchers, reliability and observability, theorycraft


### Wave 16: theorycraft, loop and watchers, reliability and observability


### Wave 17: go-public, theorycraft, tests and code seams


### Wave 18: go-public, web data, reliability and observability


### Wave 19: reliability and observability, web data, install and release


### Wave 20: overlay and client, install and release, tests and code seams


### Wave 21: overlay and client, install and release, reliability and observability


### Wave 22: install and release, reliability and observability, overlay and client


### Wave 23: install and release, overlay and client, tests and code seams


### Wave 24: reliability and observability, web data, theorycraft


### Wave 25: local security, overlay and client, theorycraft


### Wave 26: Play tab and dashboard, install and release


### Wave 27: tests and code seams, reliability and observability, Play tab and dashboard


### Wave 28: Play tab and dashboard, reliability and observability


### Wave 29: Play tab and dashboard, overlay and client


### Wave 30: overlay and client, tests and code seams, loop and watchers


### Wave 31: Play tab and dashboard, reliability and observability


### Wave 32: reliability and observability, install and release


### Wave 33: Play tab and dashboard, tests and code seams, reliability and observability


### Wave 34: install and release, tests and code seams, Play tab and dashboard


### Wave 35: theorycraft, tests and code seams


### Wave 36: web data


### Wave 37: reliability and observability


### Wave 38: operator requests 2026-11-19, cores


### Wave 39: operator requests 2026-11-19, popover and templates


### Wave 40: operator requests 2026-11-19, engine and tabs


### Wave 41: operator requests 2026-11-19, Kindler plan and card collapse


### Wave 42: operator requests 2026-11-19, Kindler result card


### Parked

- (TC-IMPORT: its row is replaced in place under '## Theorycraft and item optimization (decision 0004, research 0010)'.)
- [ ] DATA-LOOT-TALLY (build) Loot tally from the items the player checked. ACCEPT: python -m pytest
  -q tests/test_loot_tally.py tests/test_util_price_watch.py tests/test_util_maprun.py passes and
  npm test --prefix app passes. ZERO-CLICK: Counted on presses the player already makes. DEPENDS:
  DATA-CONTACT-FIELD, DATA-DIAG-SEAM, DATA-GUIDE-MERGE, DATA-GUIDE-ONE-BLOCK, DATA-GUIDE-BOSS,
  TC-PRESS-FIXTURES. BLOCKED: a real stackable item text sample confirming the stack-size line;
  unblocks when TC-PRESS-FIXTURES (TC cluster, F-082) is merged: the F-082 sample presses were made
  with the dev-host sample switch on (Q-27) and the stackable fixture with its parsed stack size is
  in the tree (operator); re-checked 2026-12-19: no press samples, TC-PRESS-FIXTURES open.
  Blocked since 2026-11-18, unblocks on 2027-01-02.
- [ ] TC-WAYSTONE-TUNE (build) A waystone card the player can tune (core). ACCEPT: python -m pytest
  -q tests/test_waystone.py tests/test_waystone_reward.py tests/test_ux_settings_io.py
  tests/test_overlay_layout.py passes. ZERO-CLICK: Defaults unchanged; tuning is optional and saved
  on change. DEPENDS: TC-PRESS-FIXTURES, TC-WEIGHTS-DELTA-EXPORT, TC-CALC-IDLE. BLOCKED: a real
  waystone sample as a fixture; unblocks when tests/fixtures/press holds a reviewed waystone fixture
  (package TC-PRESS-FIXTURES); re-checked 2026-12-19: no waystone fixture yet.
  Blocked since 2026-11-18, unblocks on 2027-01-02.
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
  TC-WEIGHTS-DELTA-UI. BLOCKED: the core half; unblocks when TC-WAYSTONE-TUNE is merged (package
  TC-WAYSTONE-TUNE); re-checked 2026-12-19: TC-WAYSTONE-TUNE still blocked.
  Blocked since 2026-11-18, unblocks on 2027-01-02.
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
  RUN-LEDGER-REPORT) prints VERIFIED live for the endgame Map area-id prefix item of LIVE-1, after
  the operator has ticked the parse-ledger consent line once and played one map normally (operator); re-checked 2026-12-19: live1_report shows LIVE-1-MAP NOT SEEN (last play
  2026-11-29).
  Blocked since 2026-11-18, unblocks on 2027-01-02.
- [ ] TC-PRESS-FIXTURES (review) Real item-press fixtures for six shapes. ACCEPT: python -m pytest
  -q tests/test_press_fixtures.py tests/test_math_item.py tests/test_leak_sweep.py passes with six
  fixture shapes present. ZERO-CLICK: A one-time check: six presses during normal play, then the
  tests run themselves. DEPENDS: TC-PRESS-SAMPLES. BLOCKED: six item presses in normal play with
  dev_press_samples on (rare gear, a unique, a currency stack, a waystone, a tablet, a gem; plain
  and advanced copy); unblocks when at least six sanitized candidate files, one per shape, exist
  under the sidecar Scratch press-samples folder (operator); re-checked 2026-12-19: no press-samples folder in the sidecar Scratch.
  Blocked since 2026-11-18, unblocks on 2027-01-02.
- [ ] DATA-GUIDE-GAP-TUNE (build) Tune the clear-or-push threshold from play data. ACCEPT: python -m
  pytest -q tests/test_zone_guide.py tests/test_util_underlevel.py passes and the commit message
  cites the sample size. ZERO-CLICK: Automatic for the player; the data comes from normal play.
  DEPENDS: DATA-GUIDE-MERGE, DATA-GUIDE-BOSS, RUN-LEDGER-WIRE. BLOCKED: two weeks of
  level-minus-zone-level data per campaign zone exit; unblocks when the parse ledger packages
  (RUN-LEDGER-CORE, RUN-LEDGER-CONSENT (folded into RUN-METRICS-SITES), RUN-LEDGER-WIRE; F-061) are
  merged with the per-exit gap bucket, the operator has ticked the ledger consent, and the dev
  host's ledger spans 14 days of campaign play (operator); re-checked 2026-12-19: the ledger spans 2026-11-21 to 2026-11-29, under 14 days.
  Blocked since 2026-11-18, unblocks on 2027-01-02.
- [ ] TC-AFFIX-LINE (build) Affix line on the item card. ACCEPT: python -m pytest -q
  tests/test_tc_affix_line.py tests/test_eval_text.py passes. ZERO-CLICK: Same press; no click.
  DEPENDS: TC-CARD-PARTS, TC-PRESS-FIXTURES. BLOCKED: a real advanced-copy item sample as a fixture;
  unblocks when tests/fixtures/press holds a reviewed advanced-copy gear fixture (package
  TC-PRESS-FIXTURES); re-checked 2026-12-19: no advanced-copy fixture yet.
  Blocked since 2026-11-18, unblocks on 2027-01-02.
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
- (TC-OAUTH-REG: its row is replaced in place under '## Theorycraft and item optimization (decision 0004, research 0010)'.)
- (OVL-FPS: its row is replaced in place under '## Lane: build'.)

## Order Nc2607a - blocked items

MAIN W48 recommendations (note 2026-11-29-1415, six items), lane run 2026-11-29.

- AL-1: DONE. server/al/verdicts.py rejects a new refused verdict with no note (REASON_NEEDED; old rows still load); web/verdicts.js names example reasons and blocks the post; tests/test_live_verdicts.py test_refused_verdict_needs_a_reason, app/test/verdicts.test.js.
- AL-2: DONE (session 52). docs/ops/orchestrator-lessons.md holds the moved text (lane); the session cut the hand-off lines to one pointer line and archived two acted notes; wc -c AL-NEXT-SESSION.txt reads under 24576.
- AL-4: DONE. tests/test_security_surface.py derives the token-rule counts from the served routes; only the token-free, proof, query and refused-verb counts stay pinned (no other test pins a route or Checks row count).
- AL-5: DONE (tool and rule); tools/wave_stats.py merges prints package and sync counts, docs/plan/08 section 7 puts them in the WAVE POINTER line; the first wave line showing both is the next wave close.
- AL-6: DONE (tool and rule); tools/wave_stats.py tokens sums output and cache tokens of sub-agent transcripts, 08 section 7 appends it to the wave record; the first record naming a total is the next wave close.
- AL-7: DONE. tools/wave_stats.py scope refuses a package touching a shared test registry outside its packages.json files (exit 1), 08 section 4 step 0 runs it per batch; tests/test_wave_stats.py.

## Order N51140e - blocked items

MAIN W49 recommendations (note 2026-12-04-2105, four items), lane run 2026-12-04.

- AL-W49-1: DONE. tools/loop_base.py ROUTES review (sonnet, medium); route_kind sends review-slot plan rows and hand-off bullets there unless the row says HARD:, orders keep opus (decision 0112); tests/test_al_loop_routes.py. The cost read-back is next week's usage rows.
- AL-W49-2: DONE. WIP park subject 'WIP (gate-fail <file>::<test> [+n], adjudicate)', one gate-fail: body line per failing test and park_test in the item record (tools/loop_review.py); python tools/park_causes.py counts parks per test id; tests/test_park_causes.py, tests/test_loop_failed_park.py.
- AL-W49-3: DONE (code). GET /api/verdicts lists reask; the Tried in game card asks each reasonless refusal once (Save reason), tools/live_verdicts.py lists the note (decision 0112). The four notes wait on the operator's Save reason clicks in Settings, Checks; then the four -FIX rows can start.
- AL-W49-4: DONE. All open BLOCKED rows of ROADMAP.md (48 at the lane run, re-dated after the 2026-12-05 rebase) carry 'Blocked since <date>, unblocks on <date>.' (since from ROADMAP history; unblocks on = the row's named re-check, else since + 30 days); python tools/roadmap.py blocked --past lists rows past their date or undated, and the loop step blocked_due names them on every tick checklist. The CLAUDE.md Session workflow line naming that command is left for the session (lanes never edit CLAUDE.md).

## Order N4d50c2 - blocked items

MAIN Fleet Insights W50 recommendations (note 2026-12-13-1546, four items), lane run 2026-12-13. Rows filed as docs/roadmap/new/<id>.md.

- W50-AL-1: DONE. tools/rel_auto.py runs a source-commits step after next-version: fewer than 3 non-merge commits touching server/, app/, web/, scripts/, tools/ or config/ since the stable tag stops with exit 3 and changes nothing; tests/test_release_publish.py test_two_source_commits_skip_the_release_three_make_it and test_source_commits_counts_real_history_since_the_tag (real git); decision 0102 amendment 2026-12-13.
- W50-AL-2: DONE. An opus lane dispatch tags the kit usage row's note label ' reason:<plan|order|handoff|hard|...>' (tools/loop_base.py tag_reason, tools/al_loop.py lane_worker; the kit row has no free field); python tools/usage_ledger.py reasons prints this week's opus rows per reason (untagged older rows counted as untagged); tests/test_usage_ledger.py, tests/test_al_loop_routes.py.
- W50-AL-4: BLOCKED (half). docs/plan/09 OA-38 lists one physical act with all four ids and each retry row names OA-38 (tests/test_plan_operator_acts.py); the hand-off link waits for a session because lanes never edit AL-NEXT-SESSION.txt (row W50-AL-4). No check was run.
- W50-FLEET-3: DONE 2026-12-17 (session). Unmerged local refs 109 -> 7 (read back with git for-each-ref --no-merged=main); 102 refs archived to the sidecar bundle ref-archive-20261217.bundle (git bundle verify ok) then deleted with git update-ref -d; kept: 4 refs/al/keep refs held by open loop items and 3 origin Dependabot remote-tracking refs; record docs/ops/ref-archive-20261217.md.

## Order N211764 - blocked items

MAIN Fleet Insights W51 recommendations (note 2026-12-19-1044, five items), lane run 2026-12-19. Rows filed as docs/roadmap/new/<id>.md; decision 0055 amendment 2026-12-19.

- W51-AL-1: DONE. A WIP subject cuts the row id first, then the title, and keeps the gate-fail test name (tools/loop_roadmap.py commit_subject, tools/loop_review.py park_short); tests/test_park_causes.py test_long_row_id_still_shows_the_test_name (40-character row id).
- W51-AL-2: DONE (code). tools/usage_ledger.py spend reads the usage row's slot when the note names no lane, and counts adjudicate-<id> runs as review; tests/test_usage_ledger.py. The live share of other was not read: the lane may not read the main checkout's usage log; read back with python tools/usage_ledger.py spend.
- W51-AL-3: DONE (code). A commit step on a clean lane tree ends as no-change (refused and retried when the item's own row is still open, decision 0055); tests/test_loop_nochange_open.py. The two old records are cleared by the first tick after the merge (tools/loop_steps/failed_supersede.py) if their error is git's nothing to commit; the lane could not read them.
- W51-AL-4: DONE (code). tools/loop_load.py reads the CPU busy share while each gate command runs; a red shows (cpu <n>% avg, <n>% peak) on its verdict line, beside each gate-fail line and as gate_load in the item record; tests/test_loop_load.py. The first live figure comes with the next red gate.
- W51-FLEET-4: DONE. tools/loop_merge.py fast-forwards a one-commit lane branch on an unmoved main when no ROADMAP row closes; a commit with a ruling or one salvaged past a hook keeps its merge commit; tests/test_loop_ff.py.
