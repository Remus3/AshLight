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
- [ ] OVL-FPS (review) OVL-FPS: record the in-map overlay check result (budget B19, ruling Q-18) and close the
  row. ACCEPT: budget B19, documented as a proxy: no change on the game's own FPS display with the
  HUD on (the operator's same / dropped answer), AshLight CPU under 1 percent, system totals within
  noise; method: tools/ovl_check.py; the numbers go in decision 0006 (not 0002, ruling Q-18):
  python -m pytest -q tests/test_ascii_lf.py tests/test_research_numbers.py tests/test_leak_sweep.py
  passes and git grep -n B19 -- docs/decisions/0006-fps-measurement-method.md shows the dated result
  line with the report's figures. ZERO-CLICK: The operator plays one map they would play anyway; the
  schedule, the record and this write-up need no further act. DEPENDS: OVL-CHECK, RUN-BUDGET-LOG-CORE.
  BLOCKED: operator plays one map with tools/ovl_check.py armed (Q-18, B19); the loop skips it until
  then (operator). The 'Tried in game' Worked verdict of 2026-11-22 is answer (1) only (same); no
  ovl_check report exists in the sidecar Logs dir, so the CPU (2) and system-total (3) figures the
  B19 line needs are unmeasured (checked 2026-11-29).
- [ ] TC-TREE-URL-ASC-CHECK (build) Verify the ruled ascendancy byte of the version 7 tree link (server/al/theorycraft/treeurl.py: 1 + the 0-based position in the class ascendancies list of the cached tree export, placeholders kept) against a real GGG passive tree link that includes an ascendancy; decode it, compare, add it as a fixture and fix the mapping if it differs. ACCEPT: python -m pytest -q tests/test_tc_treeurl.py passes with the real link as a fixture. ZERO-CLICK: the operator pastes one tree link from the game once; the check is automatic. DEPENDS: TC-TREE-URL. BLOCKED: operator act (paste one real GGG tree link with an ascendancy chosen).
- [ ] LIVE-FILTER-FIX (build) Fix what the game refused: The downloaded AshLight filter snippet imported in game (verdict refused 2026-11-22, research 0022 section 5; the clicks landed within 19 s with no note, so no cause is known yet). Once the retry note says what the game showed, find the cause and fix it, or record a worked verdict if the retry works. ACCEPT: python tools/live_verdicts.py lists a worked verdict for LIVE-FILTER. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-VERDICTS-CLOSE. BLOCKED: operator act (one more try in game, with a note saying what the game showed).
- [ ] LIVE-FILTER-MERGE-FIX (build) Fix what the game refused: A merged filter (your filter plus AshLight's blocks) loaded in game (verdict refused 2026-11-22, research 0022 section 5; the clicks landed within 19 s with no note, so no cause is known yet). Once the retry note says what the game showed, find the cause and fix it, or record a worked verdict if the retry works. ACCEPT: python tools/live_verdicts.py lists a worked verdict for LIVE-FILTER-MERGE. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-VERDICTS-CLOSE. BLOCKED: operator act (one more try in game, with a note saying what the game showed).
- [ ] LIVE-SEARCHSTR-FIX (build) Fix what the game refused: A copied search string pasted into a game search box (verdict refused 2026-11-22, research 0025 section 4; the clicks landed within 19 s with no note, so no cause is known yet). Once the retry note says what the game showed, find the cause and fix it, or record a worked verdict if the retry works. ACCEPT: python tools/live_verdicts.py lists a worked verdict for LIVE-SEARCHSTR. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-VERDICTS-CLOSE. BLOCKED: operator act (one more try in game, with a note saying what the game showed).
- [ ] TC-BUILDFILE-LIVE-FIX (build) Fix what the game refused: An AshLight-made .build file loaded in game (verdict refused 2026-11-22, research 0027 section 5; the clicks landed within 19 s with no note, so no cause is known yet). Once the retry note says what the game showed, find the cause and fix it, or record a worked verdict if the retry works. ACCEPT: python tools/live_verdicts.py lists a worked verdict for TC-BUILDFILE-LIVE. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-BUILDFILE-LIVE-CLOSE. BLOCKED: operator act (one more try in game, with a note saying what the game showed).
- [ ] REL-UPDATE-E2E-RC (build) Research 0066 F15: run rc.1 to rc.2 end to end on a clean Windows user (install rc.1; update --yes on a hand-written rc.2 releases/latest via a test-only allow_prerelease switch; auto trigger, Update now, relaunch, confirm, rollback), record in docs/ops; README troubleshooting names "re-run the install line" as the escape hatch. Why: the first updater cannot fix itself if broken; only injected-fetcher tests cover the network half. ACCEPT: a dated docs/ops record with each read-back; the README line; allow_prerelease refused outside pytest or a rehearsal flag. ZERO-CLICK: a release.py stage step. BLOCKED: operator act (two rc tags, a clean Windows user).
- [ ] REL-OWN-COPY-WEBDATA (build) BLOCKED: session (live state of the operator's installed copy on 8960). Set web_data true and web_data_ack in the operator's installed home through its core's POST /api/web-data after the hello proof, citing the order of 2026-11-29; read both back with GET /api/web-data; repeat whenever its snapshot reads ack_needed true. Player copies stay default OFF. Why: decision 0102 item 6. ACCEPT: GET /api/web-data on 8960 reads web_data true, acked true, ack_needed false, recorded in docs/ops with the date. ZERO-CLICK: the session does it; no operator act.
- [ ] AUDIT-61-APPLY-ASYNC (build) app/client/launcher.js startCore runs apply-staged through execFileSync (up to 120 s) on every core start of an installed copy, freezing the Electron main thread (hotkeys, tray, overlay IPC) while the core is down. Run the installer with async execFile or spawn and chain startCore on it, or skip apply-staged on watch restarts. Why: docs/reviews/audit/2026-12-03.md P2-1. ACCEPT: npm test --prefix app passes with a launcher.test.js case proving startCore never calls execFileSync and still applies a due staged version. ZERO-CLICK: no player act; restarts stay automatic.
- [ ] AUDIT-61-BUS-GUARD (build) server/al/bus.py runs listeners before subscriber fan-out with no guard, so one state.apply exception hides the event from SSE subscribers and skips the ledger feed. Guard each listener (log the first, count the rest), always fan out, feed the ledger in a finally. Why: docs/reviews/audit/2026-12-03.md P3-7. ACCEPT: python -m pytest -q tests/test_bus_state.py passes with a raising listener case where subscribers still get the event. ZERO-CLICK: nothing for the player.
- [ ] AUDIT-61-CALC-DLL-PIN (build) bridge.py LUA_CPATH starts with a cwd-relative ?.dll and the per-start digest hashes only .lua, so a planted or changed lua-utf8.dll runs in the calc child unchecked. Drop the cwd entry and add runtime/*.dll to the per-start digest (pin in config/tc_pins.json pob2_files). Why: docs/reviews/audit/2026-12-03.md P3-11. ACCEPT: python -m pytest -q tests/test_tc_bridge.py passes with a changed-DLL start refused. ZERO-CLICK: setup records the pin. BLOCKED: session (pin file move and decision 0022 amendment).
- [ ] AUDIT-61-CALC-IDLE-READS (build) plug/confighonest.py and plug/rotation.py have no game_idle gate, so a read in flight can cold-start luajit again after the idle reap (TC-CALC-IDLE). Cancel the reader and start nothing while core.game_idle() is true, as plug/supportrank.py does. Why: docs/reviews/audit/2026-12-03.md P3-4. ACCEPT: python -m pytest -q tests/test_tc_config_honest.py tests/test_plug_rotation.py passes with an idle case that starts no load. ZERO-CLICK: the read resumes by itself after idle.
- [ ] AUDIT-61-DEV-SETUP-HINTS (build) scripts/setup.ps1 and build.ps1 advise an unpinned pytest install; CONTRIBUTING.md says the hooks run tests and CI runs the same checks; no script calls tools/install_hooks.py. Print the requirements-dev.txt --require-hashes line, reword CONTRIBUTING, and run install_hooks.py from setup.ps1 in a checkout (idempotent). Why: docs/reviews/audit/2026-12-03.md P3-9, P3-10. ACCEPT: python -m pytest -q tests/test_public_docs.py tests/test_setup_client_guard.py passes with cases for the hint, the wording and the hook step. ZERO-CLICK: setup installs the hooks.
- [ ] AUDIT-61-HEALTH-PROBE (build) (priority) The client health check answers from hello.js check()'s cache, so a crashed or hung core whose token file stays never trips the second-line watch and connect() loads a dead dashboard. Add verifier.probe() (always runs the handshake; failure calls forget()) and use it in app/client/link.js makeHealthCheck; keep check()'s cache for the guard. Why: docs/reviews/audit/2026-12-03.md P1-1. ACCEPT: npm test --prefix app passes with a hello.test.js or client.test.js case where the token file stays, the port is closed and healthy() answers false. ZERO-CLICK: the watch restarts the core by itself.
- [ ] AUDIT-61-IDLE-REASK (build) server/al/core.py sets _idle_apply_asked once per core life, so after an idle apply ends "busy" the same core never asks again, under the decision 0108 cap. Clear it when the ask record reads busy with a result_at newer than the ask, and let ask_gate's 10 min gap and 3 a day cap bound it. Why: docs/reviews/audit/2026-12-03.md P3-6. ACCEPT: python -m pytest -q tests/test_updates.py passes with a busy-then-ask-again case still capped at 3 a day. ZERO-CLICK: the update applies at the next idle window by itself.
- [ ] AUDIT-61-INSTALL-STREAM-CAP (build) scripts/install.ps1 Get-AlDownload writes the whole body before its MaxBytes check, so an oversized answer from an allowed host can fill the disk. Stream with HttpClient ResponseHeadersRead and stop past MaxBytes (Content-Length or running count), deleting the partial file. Why: docs/reviews/audit/2026-12-03.md P3-12. ACCEPT: python -m pytest -q tests/test_install_ps1.py passes with an oversized-answer case cut at the cap, and install.ps1 parses under PowerShell 5.1. ZERO-CLICK: the installer refuses by itself.
- [ ] AUDIT-61-LEAK-SWEEP-GAPS (build) tools/leak_sweep.py staged arm drops every added line under diff.noprefix or diff.mnemonicPrefix (and ignores ext-diff / textconv), and the commit-msg arm skips '#' lines that git commit -F keeps. Run the staged diff through _git_raw with fixed prefixes, --no-ext-diff and --no-textconv; scan '#' lines unless commit.cleanup strips them. Why: docs/reviews/audit/2026-12-03.md P2-4, P3-8. ACCEPT: python -m pytest -q tests/test_leak_sweep.py passes with a needle caught under each diff config and in a '#' message line. ZERO-CLICK: hooks only.
- [ ] AUDIT-61-OVL-RESTART-RACE (build) app/main.js: a Restart overlay in the first 1.5 s makes an orphaned second overlay window, and an old window's grace timer calls graceOver() on the new gate, flashing the overlay while the game is idle. restartOverlay returns until the overlay started (or firstDoc skips an existing win); the grace timer captures its own gate. Why: docs/reviews/audit/2026-12-03.md P3-2, P3-3. ACCEPT: npm test --prefix app passes with overlay_gate.test.js cases for both races. ZERO-CLICK: nothing for the player.
- [ ] AUDIT-61-POBOUT-PENDING (build) theorycraft/pobout.py drops a build pasted while another build's fetch runs; if that fetch fails no on_ready fires, so the new build is never fetched and calc_pending stays true. Remember the latest wanted build and fetch it (or call on_ready) when any fetch ends; cap _failed. Why: docs/reviews/audit/2026-12-03.md P2-6. ACCEPT: python -m pytest -q tests/test_math_skill_split.py passes, plus a new pobout case where build B pasted during a failing fetch of A is fetched. ZERO-CLICK: the view updates by itself.
- [ ] AUDIT-61-PREPUSH-TAG (build) tools/rel_publish.py prepush_check passes a lightweight tag or one with a stale or missing sums-sha256 line, which release.yml then refuses and the version is stranded. Require an annotated tag, exactly one sums-sha256 line equal to the stage's sums_sha256, and the toolchain zlib check. Why: docs/reviews/audit/2026-12-03.md P2-5. ACCEPT: python -m pytest -q tests/test_release_publish.py tests/test_pre_push_hook.py passes with lightweight, stale-sums and missing-sums tags refused. ZERO-CLICK: pre-push hook only. BLOCKED: session (release tag tooling, decision 0073).
- [ ] AUDIT-61-QUIT-BALLOON (build) Tray Quit closes the companion while the tray still exists, so app/client/window.js noteClosedToTray shows the false "AshLight keeps running here" balloon as the app exits. Set a quitting flag in quit() and on app before-quit; noteClosedToTray returns while it is set. Why: docs/reviews/audit/2026-12-03.md P2-2. ACCEPT: npm test --prefix app passes with a tray_quit.test.js case where Quit with a never-closed companion shows no balloon. ZERO-CLICK: nothing for the player.
- [ ] AUDIT-61-REAP-QUIET (build) calcwire Provider.reap closes the bridge while a quiet support-rank call holds its lock, so the core tick waits up to 60 s. Close only when no bridge call is in flight (an inflight counter held() ignores), or flag a stop and close on the next tick; TC-CALC-IDLE's reap rules stay. Why: docs/reviews/audit/2026-12-03.md P3-5. ACCEPT: python -m pytest -q tests/test_tc_support_rank.py passes with a case where reap during a quiet call returns at once. ZERO-CLICK: nothing for the player.
- [ ] AUDIT-61-SPAWN-ERROR (build) app/client/launcher.js startCore's run.ps1 child and stopAll's child have no "error" listener, so a spawn EACCES / ENOENT is an uncaughtException that crashguard counts toward a relaunch loop. Attach child.on("error") with a log line on both. Why: docs/reviews/audit/2026-12-03.md P3-1. ACCEPT: npm test --prefix app passes with a launcher.test.js case where a failing spawn raises no uncaught error. ZERO-CLICK: nothing for the player.
- [ ] AUDIT-61-TEST-GUARD-LIVE (build) tests/conftest.py installs fleet_test_guard with the default WATCH only, so a test that writes the dev host's live config/local.json or ops/runtime stores passes green. Pass watch=WATCH + ("config/local.json",) and, where quiet beside a live core, ops/runtime/consent.json and the player stores; the kit file stays unedited. Why: docs/reviews/audit/2026-12-03.md P2-7. ACCEPT: python -m pytest -q tests/test_fleet_kit_conformance.py passes and a probe test writing config/local.json fails under the guard. ZERO-CLICK: suite only.
- [ ] AUDIT-61-WORNGAP-GATE (build) plug/worngap.py gates on Provider.running(), which is true once _calc exists after a reap with no process, so a worn-gap read can cold-start luajit against decision 0106. Gate on the process (quiet calls raising CalcDown mapped to a retry partial, or Provider.process_up()) and use the same fact for the Checks calc_running row. Why: docs/reviews/audit/2026-12-03.md P2-3. ACCEPT: python -m pytest -q tests/test_tc_worn_gap.py tests/test_tc_wire.py passes with a case where a reaped calc plus a provider() call starts no process. ZERO-CLICK: the read waits for the next calc start by itself.
- [ ] TEST-DASH-PERF-IDLE-FLAKE (build) tests/test_dash_perf.py::test_dashboard_elements_task_time_and_heap red in the session 61 /done whole suite (timing-rest phase): idle_ms_per_s 3.42 over the 3.0 budget after one 1.76 s settle slice, on a tree identical to the green 76c9b8f1 while the lane loop ran. Find whether the idle window still catches load after the TEST-DASH-PERF-LOAD-FLAKE settle (e812fbcd); keep the B14 budget number (decision 0002); no rerun plugin (decision 0080). Why: load-only red, CLAUDE.md Load-only addendum 2026-12-03. ACCEPT: the gated whole suite passes 3 times in a row with the test green and the budget unchanged. ZERO-CLICK: nothing for the player.
- [ ] TEST-UPDATES-CONFIRM-FLAKE (build) tests/test_updates.py::test_still_latest_at_the_confirming_read_is_asked red again in the session 61 /done whole suite (parallel phase, -n 12; line 1133: no thread named al-update-confirm found, assert None is not None), on a tree identical to the green 76c9b8f1; red once session 58 too (FLAKE WATCH). Make the test wait for the confirm thread by a bounded join or event, not a one-shot thread lookup; never a rerun plugin (decision 0080). Why: FLAKE WATCH bullet of AL-NEXT-SESSION.txt. ACCEPT: python -m pytest -q tests/test_updates.py -n 8 passes 5 times in a row. ZERO-CLICK: nothing for the player.

## Lane: data

- [ ] LIVE-1-AFK (data) Live-verify the AFK log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the AFK item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
- [ ] LIVE-1-CRUEL (data) Live-verify the Cruel area id log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the Cruel area id item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
- [ ] LIVE-1-GUILD (data) Live-verify the guild log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the guild item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
- [ ] LIVE-1-HIDEOUT (data) Live-verify the hideout log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the hideout item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
- [ ] LIVE-1-MAP (data) Live-verify the endgame Map area id log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the endgame Map area id item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
- [ ] LIVE-1-TRADE (data) Live-verify the trade request log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the trade request item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
- [ ] LIVE-1-WHISPER (data) Live-verify the whisper log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the whisper item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
- [ ] LIVE-WAYSTONE (data) Live-verify the waystone item text shape from the parse ledger's masked waystone block. ACCEPT: python tools/live1_report.py prints VERIFIED live for the waystone item. ZERO-CLICK: The operator only presses the item key on a waystone in normal play; the ledger keeps the masked shape by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
- [ ] ITEM-INFO-POB-CURRENCY (data) When a PoB-PoE2 pin move brings src/Data/CurrencyNames.lua, add its sha256 to config/tc_pins.json pob2_files and a text parser for its real shape in server/al/theorycraft/pobtext.py (never run as Lua, repoe-fork wins), so currency where_found rows show (ITEM-INFO-POB-TEXT follow-up; the file is absent from the current pin). ACCEPT: python -m pytest -q tests/test_tc_pobtext.py tests/test_tc_pob_drift_guard.py tests/test_iteminfo.py passes. ZERO-CLICK: read with the pinned calc component; no setting. DEPENDS: ITEM-INFO-POB-TEXT. BLOCKED: gate, until a PoB pin carries src/Data/CurrencyNames.lua.
- [ ] DATA-PRICE-ALT-ASK (data) Ask a second PoE2 price source (poe2scout.com first) for written app-use permission and its contact and rate terms, then record the answer in a decision; a yes still needs the operator's floor amendment before any provider row (research 0064 G7; decision 0072 silence is not consent). ACCEPT: a decision file records the request, the answer or its absence, and the operator's ruling. ZERO-CLICK: one message sent by the operator; the rest is desk work. BLOCKED: operator act (draft ready at docs/ops/price-alt-ask-draft.md; operator sends).
- [ ] RES-MAP-CONTENT-LINES (data) List the PoE2 Client.txt lines that name a map mechanic or a named boss encounter, from AshLight's own masked shape ledger (decision 0071) and operator-pasted log only, each anchored and with a sighting count; propose map content tags for the map ladder (research 0064 G6). ACCEPT: a research note lists each line with its source and count, indexed in docs/research/README.md. ZERO-CLICK: the ledger fills while the operator plays; the read is the loop's. BLOCKED: gate (ledger span 2026-11-21T22 to 2026-11-23T04, about 30 h, under 7 days, no map shapes, ledger not written since 2026-11-22; re-checked 2026-11-29: logshapes.json still last written 2026-11-22 22:05, no play since, span unchanged; re-check 2026-12-06).
- [ ] UTIL-SEARCHSTR-TABLET (data) Extend server/al/theorycraft/searchstr.py with precursor tablet and relic search strings built from the cached snapshot's mod wording, within the in-game box limit (decision 0030) and behind the same Copy button as the waystone strings. ACCEPT: python -m pytest -q tests/test_searchstr.py passes with tablet and relic cases. ZERO-CLICK: rebuilt by themselves on build load and snapshot refresh; only the paste is the player's. DEPENDS: LIVE-SEARCHSTR-FIX. BLOCKED: gate (the game refused a pasted search string on 2026-11-22 and LIVE-SEARCHSTR-FIX is open; the mod wording needs repoe-fork mods.json, today only in the snapshot's OPTIONAL_SOURCES, so a decision 0009 amendment must move it into SOURCES under the same opt-in); unblocks when LIVE-SEARCHSTR-FIX is done and that amendment lands. SOURCE: research 0071 section 5 (gap 8), filed 2026-11-30.


## Lane: review

- [ ] TEST-SPLIT-B1-WATCH (review) B1 test_real_loop_body red once at 0.920 percent (3 clock steps, 46.9 ms) in the wave 59 batch 3 whole suite while the concurrent timing-calc stream of TEST-SERIAL-PHASE-CUT ran; 3 isolated gated reruns passed (0.616, 0.000, 0.000) and the next whole suite was green. If it reds again under the split phase 2, apply decision 0060's split reverses-if (SPLIT_TIMING False, or run B1 after both streams), never move the budget. ACCEPT: 5 later gated whole suites green on B1, or the split change landed with a soak. ZERO-CLICK: test-side only. DEPENDS: TEST-SERIAL-PHASE-CUT. BLOCKED: session (watch).
- [ ] TEST-DEMO-PORT-FLAKE (review) The session 30 first gated whole suite red on 3 tests in tests/test_port_lease.py and tests/test_play_states.py (29/29 pass alone, next whole suite green); suspected contention for the demo port block 8970-8975 in the parallel phase 1. Find the shared port or lease, then pin those tests to one xdist group or give them distinct ports; never widen a timeout. ACCEPT: the cause is named and 5 later gated whole suites are green on both files. ZERO-CLICK: test-side only. BLOCKED: session (watch).
- [ ] OVL-ROT-LINE (review) Decide whether the rotation gets an overlay line (decision 0100 item 7). ACCEPT: decisions 0014 and 0075 hold a dated amendment or a recorded no. ZERO-CLICK: One operator ruling; nothing for the player. DEPENDS: PLAY-ROT-VIEW. BLOCKED: needs an operator ruling to amend the 2 HUD lines plus one card rule; unblocks when the hand-off holds the operator's own line on it (operator).
- [ ] REL-AUTO-E2E (review) After the first release published by release.py auto, read back on the operator's installed copy: the check found it within 6 h, staged it, held 2 h, applied while game_idle and confirmed (logs/reports/last-update.json, Checks Installed copy row); record in docs/ops with the times; file a fix row on any miss. Why: decision 0102. DEPENDS: REL-AUTO-RUN REL-UPDATE-IDLE-APPLY REL-UPDATE-CHECK-6H REL-OWN-COPY-WEBDATA. ACCEPT: a dated docs/ops record shows published, staged, applied and confirmed times. ZERO-CLICK: read-back only.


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
  (GGG).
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

### Math (non-engine; area-math lane, 2026-11-17)

Legitimate math around PoB interop, never an own damage / EHP calc engine
(decision 0004): parsing, normalisation, value and codec robustness. Stat
weights derived from PoB outputs stay with TC-DELTA.


## Research-filed features (AREA-RES 2026-11-17, research 0020)

Ranked in research 0020; floor checks there. Rulings by adjudicator
recorded in research 0018 section 3.

- [ ] GATE-POE2-10 (data) Gate: PoE2 1.0 is live. BLOCKED: gate,
  flipped by the launch watcher (date and one upstream signal).
- [ ] GATE-ACT5-SEEN (data) Gate: the operator's own log shows Act
  5. BLOCKED: gate, flipped by the launch watcher (run history or
  parse ledger).
- [ ] UTIL-10-DATA (data) (priority) PoE2 1.0 data refresh: runbook
  steps 4, 6, 7 and 8. ACCEPT: the zone table has Act 5 and 6 rows;
  id_match passes; read-back per step. DEPENDS: GATE-POE2-10.
  ZERO-CLICK: the loop works it.
- [ ] UTIL-10-NOTES (review) PoE2 1.0 notes: runbook step 1 from
  the allowed sources only (pasted text, public repositories, the
  API Reference and Data Exports pages). ACCEPT: a dated research
  note. DEPENDS: GATE-POE2-10. ZERO-CLICK: a requested dive.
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
  in the tree (operator).
- [ ] TC-WAYSTONE-TUNE (build) A waystone card the player can tune (core). ACCEPT: python -m pytest
  -q tests/test_waystone.py tests/test_waystone_reward.py tests/test_ux_settings_io.py
  tests/test_overlay_layout.py passes. ZERO-CLICK: Defaults unchanged; tuning is optional and saved
  on change. DEPENDS: TC-PRESS-FIXTURES, TC-WEIGHTS-DELTA-EXPORT, TC-CALC-IDLE. BLOCKED: a real
  waystone sample as a fixture; unblocks when tests/fixtures/press holds a reviewed waystone fixture
  (package TC-PRESS-FIXTURES).
- [ ] DEP-18 (build) First public release 0.2.0. ACCEPT: gh release view v0.2.0 shows a published
  immutable release with digests equal to the staged SHA256SUMS.txt, and GET /api/health on the
  operator's installed copy answers version 0.2.0 after its own staged update (no manual step).
  ZERO-CLICK: One operator phrase for the tag; the live copy updates itself. DEPENDS: REL-RC-LIVE,
  REL-AUTOSTART-SETTINGS, REL-UPDATE-TRIGGER, DEP-19, REL-CUTOVER-LIVE, REL-STAGE-SANDBOX, DEP-02,
  DEP-14, DEP-04, GP-12, GP-15, DATA-PRICE-CADENCE. BLOCKED: the public flip, the project's address
  in tracked files, the release build's poe.ninja switch settled (off by default) and the operator's
  release phrase; unblocks when the repository is public (go-public flip package done, all P0
  packages green at the flip commit), the address package has put the real owner/name into the
  tracked config and the README install line, the release build's poe.ninja switch is settled (off,
  or a decision records poe.ninja's yes), and the operator types 'release 0.2.0' in an interactive
  session (operator).
- [ ] TC-BUILD-FILEPICK (build) Load a build from a save file the player picks. ACCEPT: python -m
  pytest -q tests/test_tc_build_filepick.py tests/test_http_security.py passes and npm test --prefix
  app passes. ZERO-CLICK: One pick per build change, the player's own act; no folder read, no
  watcher. DEPENDS: TC-CARD-PARTS-WEB. BLOCKED: operator decision Q-02 file half: one line in the
  CLAUDE.md read list allowing a file the player picks in AshLight's own page (bytes only, never a
  path or a stored copy); unblocks when the operator adds that read-list line to CLAUDE.md in their
  own words; until then nothing of F-058 is built (operator).
- [ ] SEC-STEAM-SCAN-A03 (build) Apply operator decision A-03 to the Steam library scan. ACCEPT:
  Strict branch: `git grep -n -i "libraryfolders\|winreg" -- server` prints nothing and `python -m
  pytest -q tests/test_no_discovery.py tests/test_e2e_replay.py tests/test_tailer.py
  tests/test_diag_self.py tests/test_floor_static.py` passes. Allowed branch: decision 0003 cites
  the operator's read-list line and the same test run passes unchanged. ZERO-CLICK: No player click
  on either branch. With the scan gone the first-run card shows the typed path field and one Checks
  line; consent and the visible indicator are unchanged. Narrows what is read; reads nothing new.
  DEPENDS: SEC-NO-DISCOVERY, SEC-LOG-PATH-FIELD. BLOCKED: operator decision A-03 (one floor line: is
  finding Client.txt through Steam's registry key and libraryfolders.vdf on the read list); with no
  answer the stricter reading applies once the typed path field exists; unblocks when the hand-off
  records the operator's A-03 answer, or the ROADMAP row of SEC-LOG-PATH-FIELD is flipped and no
  answer is recorded (then the strict branch is built) (operator).
- [ ] AUTO-24 (build) POLICY-QUOTES: the floor's 12 source quotes under watch. ACCEPT: `python -m
  pytest -q tests/test_policy_wording_watch.py tests/test_ggg_docs_watch.py
  tests/test_watch_rows.py` passes. ZERO-CLICK: Unattended once allowed: same six pages, cadence and
  identity as decision 0044, no new request. DEPENDS: AUTO-05, LOOP-WATCH-ROWS, LOOP-WATCH-WIRE,
  AUTO-11. BLOCKED: operator decision A-01: one floor line saying whether GGG's developer-docs pages
  outside the API Reference and Data Exports may be read (the 12 quotes live on the index page);
  unblocks when the operator writes that floor line in CLAUDE.md and it allows the index page
  (operator).
- [ ] TC-WAYSTONE-TUNE-UI (build) Waystone rule switches on the dashboard. ACCEPT: npm test --prefix
  app passes and python -m pytest -q tests/test_ux_review.py tests/test_a11y.py passes. ZERO-CLICK:
  Defaults unchanged; one change per rule the player wants different. DEPENDS: TC-WAYSTONE-TUNE,
  TC-WEIGHTS-DELTA-UI. BLOCKED: the core half; unblocks when TC-WAYSTONE-TUNE is merged (package
  TC-WAYSTONE-TUNE).
- [ ] TC-IMPORT-UI (build) Connect and Refresh controls on the Build tab. ACCEPT: npm test --prefix
  app passes and python -m pytest -q tests/test_ux_review.py tests/test_a11y.py passes. ZERO-CLICK:
  One Connect click per session and one Refresh click per re-read until GGG's written yes; none
  after it. DEPENDS: TC-IMPORT, TC-CARD-PARTS-WEB. BLOCKED: the core half of the import; unblocks
  when TC-IMPORT is merged (package TC-IMPORT).
- [ ] OVL-ITEM-KEY-CTRL (build) Item-check default chord moves under Ctrl once the operator names a
  free letter. ACCEPT: node --test app/test/hotkey.test.js app/test/eval.test.js and python -m
  pytest -q tests/test_audit_pass5_low.py tests/test_floor_static.py pass with the new default in
  the case table. ZERO-CLICK: Two presses under one hold (the player's own Ctrl+C, then the AshLight
  key); the floor forbids fewer with the clipboard. Nothing is sent to the game. DEPENDS:
  OVL-KEYS-WEB, OVL-COPY-FIRST. BLOCKED: operator decision Q-09 (two one-minute key checks);
  unblocks when the operator reports whether Alt+Shift+E / Alt+Shift+A flip the keyboard layout with
  two layouts installed and names one unbound Ctrl+letter next to C from the game's key binds
  (operator).
- [ ] DATA-NINJA-RELEASE-ON (build) Turn release-build poe.ninja polling on after poe.ninja's yes.
  ACCEPT: python -m pytest -q tests/test_price_cadence.py passes and the decision file quotes the
  answer with its date. ZERO-CLICK: Nothing for players. DEPENDS: DATA-PRICE-CADENCE. BLOCKED:
  poe.ninja's answer to the Q-05 message; unblocks when the operator pastes poe.ninja's written yes
  (or its mirror request, which opens a new decision instead); silence is not consent (poe.ninja).
- [ ] PLAY-MAP-MODE-ON (build) Switch map mode on in region C. ACCEPT: python -m pytest -q
  tests/test_play_view.py tests/test_play_fit.py passes with play.map_ok true: the map state shows
  mode map in region C within its track and a replayed session shows the map block in a map and the
  guide in a campaign zone. ZERO-CLICK: Follows the log; no click. DEPENDS: PLAY-TD-07B-PLAY-CARDS,
  PLAY-TD-11-CONTEXT, RUN-LEDGER-REPORT. BLOCKED: A live sighting of the endgame map area prefix in
  the parse ledger of F-061 (RUN cluster); unblocks when python tools/live1_report.py (built by
  RUN-LEDGER-REPORT) prints VERIFIED live for the endgame Map area-id prefix item of LIVE-1, after
  the operator has ticked the parse-ledger consent line once and played one map normally (operator).
- [ ] DATA-GUIDE-ACTS-5-6 (data) Guide entries for Acts 5-6 and the interlude decision after the 1.0
  launch. ACCEPT: python -m pytest -q tests/test_zone_guide.py tests/test_util_10_fixtures.py
  tests/test_provenance.py passes with a 1.0 world_areas snapshot in the cache. ZERO-CLICK: The
  launch gate opens the row by itself; the guide then follows the log. DEPENDS: DATA-GUIDE-FACTS,
  AUTO-07. BLOCKED: PoE2 1.0 is live and a 1.0 world_areas snapshot is cached on the dev host;
  unblocks when the launch gate GATE-POE2-10 (F-052 / AUTO-07) has flipped: local date 2026-12-11 or
  later and the snapshot metadata shows 1.0; the cache refresh needs web data on and the contact set
  on the dev host (act g, OA-8 done 2026-11-26), or an operator-run build.ps1 -Snapshot (GGG).
- [ ] TC-PRESS-FIXTURES (review) Real item-press fixtures for six shapes. ACCEPT: python -m pytest
  -q tests/test_press_fixtures.py tests/test_math_item.py tests/test_leak_sweep.py passes with six
  fixture shapes present. ZERO-CLICK: A one-time check: six presses during normal play, then the
  tests run themselves. DEPENDS: TC-PRESS-SAMPLES. BLOCKED: six item presses in normal play with
  dev_press_samples on (rare gear, a unique, a currency stack, a waystone, a tablet, a gem; plain
  and advanced copy); unblocks when at least six sanitized candidate files, one per shape, exist
  under the sidecar Scratch press-samples folder (operator).
- [ ] DATA-GUIDE-GAP-TUNE (build) Tune the clear-or-push threshold from play data. ACCEPT: python -m
  pytest -q tests/test_zone_guide.py tests/test_util_underlevel.py passes and the commit message
  cites the sample size. ZERO-CLICK: Automatic for the player; the data comes from normal play.
  DEPENDS: DATA-GUIDE-MERGE, DATA-GUIDE-BOSS, RUN-LEDGER-WIRE. BLOCKED: two weeks of
  level-minus-zone-level data per campaign zone exit; unblocks when the parse ledger packages
  (RUN-LEDGER-CORE, RUN-LEDGER-CONSENT (folded into RUN-METRICS-SITES), RUN-LEDGER-WIRE; F-061) are
  merged with the per-exit gap bucket, the operator has ticked the ledger consent, and the dev
  host's ledger spans 14 days of campaign play (operator).
- [ ] TC-AFFIX-LINE (build) Affix line on the item card. ACCEPT: python -m pytest -q
  tests/test_tc_affix_line.py tests/test_eval_text.py passes. ZERO-CLICK: Same press; no click.
  DEPENDS: TC-CARD-PARTS, TC-PRESS-FIXTURES. BLOCKED: a real advanced-copy item sample as a fixture;
  unblocks when tests/fixtures/press holds a reviewed advanced-copy gear fixture (package
  TC-PRESS-FIXTURES).
- [ ] PLAY-F-204B-SR-RUN (build) One real screen-reader pass: the run and its transcript. ACCEPT:
  python -m pytest -q tests/test_sr_pass.py tests/test_ascii_lf.py tests/test_leak_sweep.py passes
  with docs/design/screen-reader-pass.md present: it is dated, lists the five steps, and has no
  unnamed or doubled announcement. ZERO-CLICK: A dev task run once with the operator's go-ahead; no
  player step. DEPENDS: PLAY-F-204A-SR-TOOL. BLOCKED: The operator confirms the game is closed (not
  only that they are not playing) and game_idle is true; speech output and a visible browser on this
  machine; unblocks when The operator says in their own words that the game is closed and allows one
  run with speech output and a visible browser; the agent then runs python tools/sr_pass.py with the
  operator flag once, game_idle true, and commits the transcript (operator).
- [ ] RUN-LIVE-CLICKS-CLOSE (review) Close TEST-LIVE-CLICKS from the passive read-back. ACCEPT:
  python tools/live1_report.py prints all five read-back fields as seen and python -m pytest -q
  tests/test_ascii_lf.py tests/test_research_numbers.py tests/test_leak_sweep.py passes. ZERO-CLICK:
  The operator only logs in as usual with the client running. DEPENDS: RUN-LIVE-CLICKS-STRIKE,
  RUN-LEDGER-WIRE, RUN-LEDGER-REPORT. BLOCKED: one normal login to town or hideout while the core
  runs; unblocks when python tools/live1_report.py prints the five TEST-LIVE-CLICKS fields as seen
  (operator).
- [ ] RUN-OVL-BUDGET-CLOSE (review) Close OVL-BUDGET from the budget log. ACCEPT: python -m
  server.al.budgetlog check exits 0 and prints at least 10 rows tagged in map with the overlay
  shown, and python -m pytest -q tests/test_ascii_lf.py tests/test_research_numbers.py
  tests/test_leak_sweep.py passes. ZERO-CLICK: The operator only plays one map with the client
  running. DEPENDS: RUN-BUDGET-LOG-CORE, RUN-BUDGET-LOG-CLIENT, RUN-BUDGET-TESTS-LIVE. BLOCKED:
  normal play with the budget log on (no operator act); closes from the log.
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
