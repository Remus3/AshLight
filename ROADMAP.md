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
- [ ] UX-EMPTY-STATE-COPY (build) Every dashboard card with no data says in one plain sentence why it is empty and what fills it (no bare dash, no blank box). ACCEPT: python -m pytest -q tests/test_copy_dead_ends.py tests/test_ascii_lf.py passes with a new case listing each empty card and its sentence. ZERO-CLICK: The card fills by itself once the log or build arrives; no player step.
- [ ] TEST-NINJALINK-EDGES (build) Pin the poe.ninja page link builder against odd input: server/al/ninjalink.py is_page_url must refuse a non-https scheme, a foreign host, userinfo and a port, and url_for must give a link or None (never raise) for an empty, unicode or very long league name and an unknown type. ACCEPT: python -m pytest -q tests/test_price_ninja_link.py tests/test_ascii_lf.py passes with a new case per refusal and per odd league name. ZERO-CLICK: tests run on their own in the gates; no player step.
- [ ] TC-TREE-URL-ASC-CHECK (build) Verify the ruled ascendancy byte of the version 7 tree link (server/al/theorycraft/treeurl.py: 1 + the 0-based position in the class ascendancies list of the cached tree export, placeholders kept) against a real GGG passive tree link that includes an ascendancy; decode it, compare, add it as a fixture and fix the mapping if it differs. ACCEPT: python -m pytest -q tests/test_tc_treeurl.py passes with the real link as a fixture. ZERO-CLICK: the operator pastes one tree link from the game once; the check is automatic. DEPENDS: TC-TREE-URL. BLOCKED: operator act (paste one real GGG tree link with an ascendancy chosen).
  Blocked since 2026-11-24, unblocks on 2026-12-24.
- [ ] LIVE-FILTER-FIX (build) Fix what the game refused: The downloaded AshLight filter snippet imported in game (verdict refused 2026-11-22, research 0022 section 5; the clicks landed within 19 s with no note, so no cause is known yet). Once the retry note says what the game showed, find the cause and fix it, or record a worked verdict if the retry works. ACCEPT: python tools/live_verdicts.py lists a worked verdict for LIVE-FILTER. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-VERDICTS-CLOSE. BLOCKED: operator act (one more try in game, with a note saying what the game showed; one act for all four retry rows: docs/plan/09 OA-38).
  Blocked since 2026-11-24, unblocks on 2026-12-24.
- [ ] LIVE-FILTER-MERGE-FIX (build) Fix what the game refused: A merged filter (your filter plus AshLight's blocks) loaded in game (verdict refused 2026-11-22, research 0022 section 5; the clicks landed within 19 s with no note, so no cause is known yet). Once the retry note says what the game showed, find the cause and fix it, or record a worked verdict if the retry works. ACCEPT: python tools/live_verdicts.py lists a worked verdict for LIVE-FILTER-MERGE. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-VERDICTS-CLOSE. BLOCKED: operator act (one more try in game, with a note saying what the game showed; one act for all four retry rows: docs/plan/09 OA-38).
  Blocked since 2026-11-24, unblocks on 2026-12-24.
- [ ] LIVE-SEARCHSTR-FIX (build) Fix what the game refused: A copied search string pasted into a game search box (verdict refused 2026-11-22, research 0025 section 4; the clicks landed within 19 s with no note, so no cause is known yet). Once the retry note says what the game showed, find the cause and fix it, or record a worked verdict if the retry works. ACCEPT: python tools/live_verdicts.py lists a worked verdict for LIVE-SEARCHSTR. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-VERDICTS-CLOSE. BLOCKED: operator act (one more try in game, with a note saying what the game showed; one act for all four retry rows: docs/plan/09 OA-38).
  Blocked since 2026-11-24, unblocks on 2026-12-24.
- [ ] TC-BUILDFILE-LIVE-FIX (build) Fix what the game refused: An AshLight-made .build file loaded in game (verdict refused 2026-11-22, research 0027 section 5; the clicks landed within 19 s with no note, so no cause is known yet). Once the retry note says what the game showed, find the cause and fix it, or record a worked verdict if the retry works. ACCEPT: python tools/live_verdicts.py lists a worked verdict for TC-BUILDFILE-LIVE. ZERO-CLICK: One more try by the player ends in one click plus a short note; the fix is automatic from there. DEPENDS: RUN-BUILDFILE-LIVE-CLOSE. BLOCKED: operator act (one more try in game, with a note saying what the game showed; one act for all four retry rows: docs/plan/09 OA-38).
  Blocked since 2026-11-24, unblocks on 2026-12-24.
- [ ] REL-UPDATE-E2E-RC (build) Research 0066 F15: run rc.1 to rc.2 end to end on a clean Windows user (install rc.1; update --yes on a hand-written rc.2 releases/latest via a test-only allow_prerelease switch; auto trigger, Update now, relaunch, confirm, rollback), record in docs/ops; README troubleshooting names "re-run the install line" as the escape hatch. Why: the first updater cannot fix itself if broken; only injected-fetcher tests cover the network half. ACCEPT: a dated docs/ops record with each read-back; the README line; allow_prerelease refused outside pytest or a rehearsal flag. ZERO-CLICK: a release.py stage step. BLOCKED: operator act (two rc tags, a clean Windows user).
  Blocked since 2026-11-29, unblocks on 2026-12-29.
- [ ] REL-OWN-COPY-WEBDATA (build) BLOCKED: session (live state of the operator's installed copy on 8960). Set web_data true and web_data_ack in the operator's installed home through its core's POST /api/web-data after the hello proof, citing the order of 2026-11-29; read both back with GET /api/web-data; repeat whenever its snapshot reads ack_needed true. Player copies stay default OFF. Why: decision 0102 item 6. ACCEPT: GET /api/web-data on 8960 reads web_data true, acked true, ack_needed false, recorded in docs/ops with the date. ZERO-CLICK: the session does it; no operator act.
  Blocked since 2026-11-29, unblocks on 2026-12-29.
- [ ] LOOP-ADJUDICATE-DISPATCH (build) An item record in state adjudicate never gets an adjudicator spawned: KINDLER-NO-UNIQUES waited 4 h for a session (session 74), and no tool re-queues an item or moves its keep ref (the session used git update-ref plus a hand edit of the record). Fix: the tick spawns one distinct adjudicator run per adjudicate record (within the runs cap) and applies the ruling through tools/loop_merge.py; add a loop_merge subcommand that moves the keep ref and re-queues an item. ZERO-CLICK: the loop rules and acts unattended. ACCEPT: tests/test_loop_adjudicate_merge.py proves the dispatch, the cap and the re-queue / keep-ref move; python -m pytest -q on it passes.
- [ ] LOOP-PARK-CAUSES-ROW (build) tools/park_causes.py counts WIP parks per failing test id only, so a row that parks on three different tests reads as three unrelated causes. Fix: add a per-row view (python tools/park_causes.py rows) listing each ROADMAP row id with its park count and the test ids behind it, most parked first, read-only from the item records. ZERO-CLICK: the loop prints it in its tick report; no operator step. ACCEPT: tests/test_park_causes.py proves the per-row grouping and the ordering; python -m pytest -q tests/test_park_causes.py passes.
- [ ] LOOP-PARK-FOREIGN-CAUSE (build) tools/loop_review.py park_foreign (lines 174-190) calls a red gate foreign by file name only: session 74 found KINDLER-NO-UNIQUES' own web/kindler.js change turned tests/test_play_fit.py red, yet the row was parked as a foreign break. Fix: a failing test is the lane's own (fix rounds go on) when it passes on main and fails on the kept commit; only a test that also fails on main is foreign. ZERO-CLICK: the loop decides it in the review step, no session. ACCEPT: tests/test_loop_failed_park.py proves a red outside the diff that passes on main is not parked and one red on main is; python -m pytest -q on it plus tests/test_park_causes.py passes.
- [ ] KEEPALIVE-HEARTBEAT-READ-BOUND (build) server/al/keepalive.py read_heartbeat reads the heartbeat file with an unbounded read_text and catches only OSError, ValueError, KeyError and TypeError: a hand-edited or damaged file holding "pid": Infinity makes int() raise OverflowError out of the supervisor check, and "updated": NaN parses as a float that never compares as stale, so a hung core reads as alive for good. Fix: cap the read (for example 64 KB), catch OverflowError, and return None unless pid and port are ints in range and updated is finite (math.isfinite), so a bad file reads as no heartbeat and the supervisor restarts the core. ZERO-CLICK: the supervisor loop treats a damaged heartbeat as dead by itself, no player step. ACCEPT: a pytest in tests/test_keepalive.py writes heartbeat files with Infinity pid, NaN updated, a negative pid and a 1 MB body to tmp_path and asserts read_heartbeat returns None for each without raising, and a valid file still reads; python -m pytest -q tests/test_keepalive.py passes.
- [ ] TEST-PACE-LEVEL-BOUNDS (build) server/al/pace.py on_level has two boundaries no test pins: MAX_LEVEL (1000 is accepted, 1001 and a float level are refused (a bool is not pinned: isinstance(True, int) passes, so True counts as level 1) with False and leave ups and gained unchanged) and the MIN_HOUR_S edge in view (599.9 s elapsed gives per_hour None, 600.0 s gives a rate); tests/test_util_pace.py covers only the middle cases. Add both as asserts. ACCEPT: python -m pytest -q tests/test_util_pace.py passes with the new boundary cases. ZERO-CLICK: test-side only; runs in the suite.
- [ ] PLURAL-ONE-FORM (build) Five identical `_plural(n, word)` helpers returning "<n> <word>" with an s sit in server/al/mapladder.py, text/augment.py, text/mapstats.py and text/runview.py, and two more with an optional `many` form in playcards.py and playview.py (buildfile.py's returns the bare word and stays). Move the shared form into one small leaf module (for example server/al/text/plural.py, no upward imports) and have each caller import it, keeping the many= variant as one function. ZERO-CLICK: a code row with unchanged output, no player step. ACCEPT: a test in tests/test_structure.py or a new tests/test_plural.py fails if any server/al module other than the shared one defines a def _plural returning an f-string count; python -m pytest -q on that file plus tests/test_map_stats.py, tests/test_play_cards.py and tests/test_play_view.py passes.
- [ ] TEST-AUTOSTART-OPTIN-FAIL-CLOSED (build) server/al/autostart_entry.py read_optin is the fail-closed gate for the logon autostart (decision 0011) yet no test names it. Pin it: {"enabled": true} reads True; a missing file, an empty file, invalid JSON, non-UTF-8 bytes, a JSON list, {"enabled": 1}, {"enabled": "true"} and {"enabled": false} all read False without raising. ZERO-CLICK: test-side only; runs in the suite. ACCEPT: a new tests/test_autostart_optin.py holds those cases against tmp_path files; python -m pytest -q tests/test_autostart_optin.py passes.
- [ ] HOTRELOAD-TOKEN-REUSE-DECODE (build) server/al/hotreload.py take_token_reuse reads the kept token file with Path(token_file).read_text(encoding="ascii") inside `except OSError` only: a damaged token file holding a non-ASCII byte raises UnicodeDecodeError (a ValueError) out of the token-keeping restart, and the read is unbounded. Fix: read at most 256 bytes with open(..., "rb"), decode inside a try that also catches ValueError, and return None on any failure so a bad file means a fresh token. ZERO-CLICK: the restart falls back to a new token by itself, no player step. ACCEPT: a test in tests/test_hot_reload.py writes a token file with a 0xff byte to tmp_path next to a fresh reuse mark and asserts take_token_reuse returns None without raising and consumes the mark, and a valid 48-hex token still returns; python -m pytest -q tests/test_hot_reload.py passes.
- [ ] FILE-SHA256-ONE-FORM (build) Four identical chunked file-SHA-256 loops sit in server/al/theorycraft/bridge.py _hash_file (returns size and hex), tools/tc_drift.py _file_sha256 (hex and size), tools/rel_stage.py _sha256_file and tools/electron_pin.py _sha256 (hex only), each reading 1 MiB blocks into hashlib.sha256. Add one stdlib helper in server/al/pinfetch.py (it already owns file_matches) returning (hex, size) and have each caller use it, keeping their return shapes at the call sites; supportrank.file_sha256 (cached) and exepin stay. ZERO-CLICK: a code row with unchanged output, no player step. ACCEPT: tests/test_tc_bridge.py, tests/test_tc_drift.py and tests/test_rel_stage.py stay green plus one new pinfetch test that the helper's digest and size equal hashlib over a tmp_path file, and a grep test that no listed module keeps its own 1 MiB sha256 loop.
- [ ] UPDATES-WAIT-UNICODE-DIGIT (build) server/al/updates.py _wait_s (line ~499) guards X-RateLimit-Reset with str.isdigit(), true for non-ASCII digits such as U+00B2 (a legal latin-1 header byte), then calls int(): a reset of "\u00b2" with X-RateLimit-Remaining 0 raises ValueError out of the update check tick instead of reading as no wait; tools/tc_drift.py _get (lines 173-177) and server/al/procs.py _as_int (line 88, a damaged pid record) share the same guard. Fix: test text.isascii() and text.isdigit() in all three (webfetch.retry_after_s already does), and cap the tc_drift reset wait. ZERO-CLICK: the update check and drift read treat an odd header as no wait by themselves, no player step. ACCEPT: a pytest in tests/test_updates.py calls _wait_s with headers {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "\u00b2"} and asserts it returns 0 without raising, plus procs._as_int("\u00b2") == 0 and a tc_drift 403 with Retry-After "\u00b2" raising RateLimited or FetchError, never ValueError; python -m pytest -q tests/test_updates.py tests/test_tc_drift.py passes.
- [ ] HOTRELOAD-LOAD-JSON-BOUND (build) server/al/hotreload.py load_json (line ~117) is the loader for every Watched built with no check, and reads the file with an unbounded read_text: the core's runtime code-status watch (core.py code_status, a user-writable ops/runtime file) and plug/rotation.py rotation_mods read a huge hand-edited or damaged file whole on the tick thread, while check_json already caps at 32 MB. Fix: give load_json the same size cap (check_json's default, a shared constant) and raise ValueError past it, so Watched keeps the last good copy with a note. ZERO-CLICK: a file over the cap is refused by itself on the next poll, no player step. ACCEPT: a pytest in tests/test_hot_reload.py writes a sparse file one byte over the cap to tmp_path and asserts load_json raises ValueError, that a Watched using it with no check keeps its last good value and sets a note, and a small valid file still loads; python -m pytest -q tests/test_hot_reload.py passes.
- [ ] NUM-PLAIN-ONE-FORM (build) Four identical private `_num(v)` helpers ("an int or float that is not a bool, else None") sit in server/al/plug/explain.py, theorycraft/gemdetail.py, theorycraft/health.py and theorycraft/searchstr.py (server/al/num.py already owns the finite-number form). Add one `plain(v)` to server/al/num.py with that exact rule and have the four modules call it (drop their copies); the finite, rounding and text-form `_num` variants elsewhere stay. ZERO-CLICK: a code row with unchanged output, no player step. ACCEPT: a new test in tests/test_num.py (or the existing num test file) pins plain(True) None, plain(3) 3, plain(2.5) 2.5, plain("3") None, plain(None) None; a grep test fails if any of the four modules defines its own `def _num`; the existing tests of those modules stay green via python tools/test_select.py.

## Lane: data

- [ ] LIVE-1-AFK (data) Live-verify the AFK log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the AFK item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
  Blocked since 2026-11-20, unblocks on 2026-12-20.
- [ ] LIVE-1-CRUEL (data) Live-verify the Cruel area id log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the Cruel area id item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
  Blocked since 2026-11-20, unblocks on 2026-12-20.
- [ ] LIVE-1-GUILD (data) Live-verify the guild log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the guild item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
  Blocked since 2026-11-20, unblocks on 2026-12-20.
- [ ] LIVE-1-HIDEOUT (data) Live-verify the hideout log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the hideout item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
  Blocked since 2026-11-20, unblocks on 2026-12-20.
- [ ] LIVE-1-MAP (data) Live-verify the endgame Map area id log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the endgame Map area id item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
  Blocked since 2026-11-20, unblocks on 2026-12-20.
- [ ] LIVE-1-TRADE (data) Live-verify the trade request log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the trade request item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
  Blocked since 2026-11-20, unblocks on 2026-12-20.
- [ ] LIVE-1-WHISPER (data) Live-verify the whisper log shape of LIVE-1 from the parse ledger. ACCEPT: python tools/live1_report.py prints VERIFIED live for the whisper item. ZERO-CLICK: The operator only plays; the ledger counts the first live hit by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
  Blocked since 2026-11-20, unblocks on 2026-12-20.
- [ ] LIVE-WAYSTONE (data) Live-verify the waystone item text shape from the parse ledger's masked waystone block. ACCEPT: python tools/live1_report.py prints VERIFIED live for the waystone item. ZERO-CLICK: The operator only presses the item key on a waystone in normal play; the ledger keeps the masked shape by itself. DEPENDS: RUN-LEDGER-WIRE. BLOCKED: first live hit in the parse ledger (normal play after the ledger consent tick).
  Blocked since 2026-11-20, unblocks on 2026-12-20.
- [ ] DATA-PRICE-ALT-ASK (data) Ask a second PoE2 price source (poe2scout.com first) for written app-use permission and its contact and rate terms, then record the answer in a decision; a yes still needs the operator's floor amendment before any provider row (research 0064 G7; decision 0072 silence is not consent). ACCEPT: a decision file records the request, the answer or its absence, and the operator's ruling. ZERO-CLICK: one message sent by the operator; the rest is desk work. BLOCKED: operator act (draft ready at docs/ops/price-alt-ask-draft.md; operator sends).
  Blocked since 2026-11-27, unblocks on 2026-12-27.
- [ ] RES-MAP-CONTENT-LINES (data) List the PoE2 Client.txt lines that name a map mechanic or a named boss encounter, from AshLight's own masked shape ledger (decision 0071) and operator-pasted log only, each anchored and with a sighting count; propose map content tags for the map ladder (research 0064 G6). ACCEPT: a research note lists each line with its source and count, indexed in docs/research/README.md. ZERO-CLICK: the ledger fills while the operator plays; the read is the loop's. BLOCKED: gate (no map shapes; re-checked 2026-12-05: ledger span 2026-11-21T22 to 2026-11-29T21 UTC, about 8 days, the 7-day span is met; logshapes.json last written 2026-11-29 15:12; 53 shapes, campaign only, area_ids and waystone empty; re-check 2026-12-06; re-checked 2026-12-07, ops/runtime/logshapes.json unchanged since 2026-11-29 (no play); re-check 2026-12-14; re-checked 2026-12-17, logshapes.json still last written 2026-11-29 15:12, 53 shapes, area_ids and waystone empty, no map shapes (no play since); re-check 2026-12-31).
  Blocked since 2026-11-27, unblocks on 2026-12-31.
- [ ] UTIL-SEARCHSTR-TABLET (data) Extend server/al/theorycraft/searchstr.py with precursor tablet and relic search strings built from the cached snapshot's mod wording, within the in-game box limit (decision 0030) and behind the same Copy button as the waystone strings. ACCEPT: python -m pytest -q tests/test_searchstr.py passes with tablet and relic cases. ZERO-CLICK: rebuilt by themselves on build load and snapshot refresh; only the paste is the player's. DEPENDS: LIVE-SEARCHSTR-FIX. BLOCKED: gate (the game refused a pasted search string on 2026-11-22 and LIVE-SEARCHSTR-FIX is open; the mod wording needs repoe-fork mods.json, today only in the snapshot's OPTIONAL_SOURCES, so a decision 0009 amendment must move it into SOURCES under the same opt-in); unblocks when LIVE-SEARCHSTR-FIX is done and that amendment lands. SOURCE: research 0071 section 5 (gap 8), filed 2026-11-30.
  Blocked since 2026-11-30, unblocks on 2026-12-30.
- [ ] CI-WATCH-REPOE-FORK-1-0-0-4 (data) The CI watch holds an open finding for repoe-fork (live version 1.0.0.4, research 0075): after UTIL-10-DATA has refreshed the snapshot and the probes pass, move the repoe-fork live_version in tools/watch_ci.py BASELINE from 0.5.5.10 to the acted version. ACCEPT: python -m pytest -q tests/test_watch_ci.py passes and BASELINE names the new version. DEPENDS: UTIL-10-DATA. ZERO-CLICK: a one-value edit the loop makes.


## Lane: review

- [ ] TEST-SPLIT-B1-WATCH (review) B1 test_real_loop_body red once at 0.920 percent (3 clock steps, 46.9 ms) in the wave 59 batch 3 whole suite while the concurrent timing-calc stream of TEST-SERIAL-PHASE-CUT ran; 3 isolated gated reruns passed (0.616, 0.000, 0.000) and the next whole suite was green. If it reds again under the split phase 2, apply decision 0060's split reverses-if (SPLIT_TIMING False, or run B1 after both streams), never move the budget. ACCEPT: 5 later gated whole suites green on B1, or the split change landed with a soak. ZERO-CLICK: test-side only. DEPENDS: TEST-SERIAL-PHASE-CUT. BLOCKED: session (watch).
  Blocked since 2026-11-24, unblocks on 2026-12-24.
- [ ] TEST-DEMO-PORT-FLAKE (review) The session 30 first gated whole suite red on 3 tests in tests/test_port_lease.py and tests/test_play_states.py (29/29 pass alone, next whole suite green); suspected contention for the demo port block 8970-8975 in the parallel phase 1. Find the shared port or lease, then pin those tests to one xdist group or give them distinct ports; never widen a timeout. ACCEPT: the cause is named and 5 later gated whole suites are green on both files. ZERO-CLICK: test-side only. BLOCKED: session (watch).
  Blocked since 2026-11-27, unblocks on 2026-12-27.
- [ ] TEST-GAP-STRUCTURE-ONLY (review) Some server/al modules are named only by structure or import-shape tests (for example tests/test_structure.py, tests/test_file_sha256_one_form.py style) with no behaviour test of their error and edge paths. List every server/al/*.py whose only tests/ mentions are such checks, then add one behaviour test file per module, starting with the three smallest (bad input, missing file, boundary value). Never widen a timeout or loosen an assertion. ACCEPT: docs/ops holds the dated list, and each of the first three listed modules has a tests/test_<module>.py with at least 3 behaviour tests green through tools/test_select.py. ZERO-CLICK: test-side only.
- [ ] OVL-ROT-LINE (review) Decide whether the rotation gets an overlay line (decision 0100 item 7). ACCEPT: decisions 0014 and 0075 hold a dated amendment or a recorded no. ZERO-CLICK: One operator ruling; nothing for the player. DEPENDS: PLAY-ROT-VIEW. BLOCKED: needs an operator ruling to amend the 2 HUD lines plus one card rule; unblocks when the hand-off holds the operator's own line on it (operator).
  Blocked since 2026-11-29, unblocks on 2026-12-29.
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

- [x] GATE-POE2-10 (data) Gate: PoE2 1.0 is live. BLOCKED: gate, -- done 2026-12-15 (watch: launch poe2-10:repoe-fork:1.0.0.4)
  flipped by the launch watcher (date and one upstream signal).
  Re-opened 2026-12-11 (GATE-PREVIEW-CHECK): the 00:01 flip read the
  ggg-tree "1.0.0 preview" record (preview true, its tag as
  live_version); launch.py now skips a live_version equal to a pending
  preview's version. Confirmed 2026-12-17 (LAUNCH-CHECK-20261214): the
  2026-12-15 flip read repoe-fork, not ggg-tree; its record is titled
  "[skip ci] Export 1.0.0.5", preview false, version equal to
  live_version (a game-data export, not a preview tag), and the
  refreshed world_areas snapshot holds G5_ / G6_ ids: not a repeat of
  the 51ade173 false flip.
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] GATE-ACT5-SEEN (data) Gate: the operator's own log shows Act
  5. BLOCKED: gate, flipped by the launch watcher (run history or
  parse ledger).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] UTIL-10-DATA (data) (priority) PoE2 1.0 data refresh: runbook
  steps 4, 6, 7 and 8. ACCEPT: the zone table has Act 5 and 6 rows;
  id_match passes; read-back per step. DEPENDS: GATE-POE2-10.
  ZERO-CLICK: the loop works it. Done 2026-12-11: step 7 (GGG tree
  export 1.0.0, a preview head, id_match 145/146 ok) and step 6 (7
  ascendancies from that export). Unblocked 2026-12-17: repoe-fork is
  1.0.0.5 and the step 4 fetch ran in session (snapshot.py, world_areas
  558 areas with G5_ / G6_ ids in the sidecar cache); the lane does the
  rest of steps 4 and 8: the zone table gains G5_ / G6_ rows and
  id_match passes.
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
  Blocked since 2026-11-17, unblocks on 2026-12-17.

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
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] TC-WAYSTONE-TUNE (build) A waystone card the player can tune (core). ACCEPT: python -m pytest
  -q tests/test_waystone.py tests/test_waystone_reward.py tests/test_ux_settings_io.py
  tests/test_overlay_layout.py passes. ZERO-CLICK: Defaults unchanged; tuning is optional and saved
  on change. DEPENDS: TC-PRESS-FIXTURES, TC-WEIGHTS-DELTA-EXPORT, TC-CALC-IDLE. BLOCKED: a real
  waystone sample as a fixture; unblocks when tests/fixtures/press holds a reviewed waystone fixture
  (package TC-PRESS-FIXTURES).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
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
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] TC-BUILD-FILEPICK (build) Load a build from a save file the player picks. ACCEPT: python -m
  pytest -q tests/test_tc_build_filepick.py tests/test_http_security.py passes and npm test --prefix
  app passes. ZERO-CLICK: One pick per build change, the player's own act; no folder read, no
  watcher. DEPENDS: TC-CARD-PARTS-WEB. BLOCKED: operator decision Q-02 file half: one line in the
  CLAUDE.md read list allowing a file the player picks in AshLight's own page (bytes only, never a
  path or a stored copy); unblocks when the operator adds that read-list line to CLAUDE.md in their
  own words; until then nothing of F-058 is built (operator).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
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
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] AUTO-24 (build) POLICY-QUOTES: the floor's 12 source quotes under watch. ACCEPT: `python -m
  pytest -q tests/test_policy_wording_watch.py tests/test_ggg_docs_watch.py
  tests/test_watch_rows.py` passes. ZERO-CLICK: Unattended once allowed: same six pages, cadence and
  identity as decision 0044, no new request. DEPENDS: AUTO-05, LOOP-WATCH-ROWS, LOOP-WATCH-WIRE,
  AUTO-11. BLOCKED: operator decision A-01: one floor line saying whether GGG's developer-docs pages
  outside the API Reference and Data Exports may be read (the 12 quotes live on the index page);
  unblocks when the operator writes that floor line in CLAUDE.md and it allows the index page
  (operator).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] TC-WAYSTONE-TUNE-UI (build) Waystone rule switches on the dashboard. ACCEPT: npm test --prefix
  app passes and python -m pytest -q tests/test_ux_review.py tests/test_a11y.py passes. ZERO-CLICK:
  Defaults unchanged; one change per rule the player wants different. DEPENDS: TC-WAYSTONE-TUNE,
  TC-WEIGHTS-DELTA-UI. BLOCKED: the core half; unblocks when TC-WAYSTONE-TUNE is merged (package
  TC-WAYSTONE-TUNE).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] TC-IMPORT-UI (build) Connect and Refresh controls on the Build tab. ACCEPT: npm test --prefix
  app passes and python -m pytest -q tests/test_ux_review.py tests/test_a11y.py passes. ZERO-CLICK:
  One Connect click per session and one Refresh click per re-read until GGG's written yes; none
  after it. DEPENDS: TC-IMPORT, TC-CARD-PARTS-WEB. BLOCKED: the core half of the import; unblocks
  when TC-IMPORT is merged (package TC-IMPORT).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] OVL-ITEM-KEY-CTRL (build) Item-check default chord moves under Ctrl once the operator names a
  free letter. ACCEPT: node --test app/test/hotkey.test.js app/test/eval.test.js and python -m
  pytest -q tests/test_audit_pass5_low.py tests/test_floor_static.py pass with the new default in
  the case table. ZERO-CLICK: Two presses under one hold (the player's own Ctrl+C, then the AshLight
  key); the floor forbids fewer with the clipboard. Nothing is sent to the game. DEPENDS:
  OVL-KEYS-WEB, OVL-COPY-FIRST. BLOCKED: operator decision Q-09 (two one-minute key checks);
  unblocks when the operator reports whether Alt+Shift+E / Alt+Shift+A flip the keyboard layout with
  two layouts installed and names one unbound Ctrl+letter next to C from the game's key binds
  (operator).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] DATA-NINJA-RELEASE-ON (build) Turn release-build poe.ninja polling on after poe.ninja's yes.
  ACCEPT: python -m pytest -q tests/test_price_cadence.py passes and the decision file quotes the
  answer with its date. ZERO-CLICK: Nothing for players. DEPENDS: DATA-PRICE-CADENCE. BLOCKED:
  poe.ninja's answer to the Q-05 message; unblocks when the operator pastes poe.ninja's written yes
  (or its mirror request, which opens a new decision instead); silence is not consent (poe.ninja).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] PLAY-MAP-MODE-ON (build) Switch map mode on in region C. ACCEPT: python -m pytest -q
  tests/test_play_view.py tests/test_play_fit.py passes with play.map_ok true: the map state shows
  mode map in region C within its track and a replayed session shows the map block in a map and the
  guide in a campaign zone. ZERO-CLICK: Follows the log; no click. DEPENDS: PLAY-TD-07B-PLAY-CARDS,
  PLAY-TD-11-CONTEXT, RUN-LEDGER-REPORT. BLOCKED: A live sighting of the endgame map area prefix in
  the parse ledger of F-061 (RUN cluster); unblocks when python tools/live1_report.py (built by
  RUN-LEDGER-REPORT) prints VERIFIED live for the endgame Map area-id prefix item of LIVE-1, after
  the operator has ticked the parse-ledger consent line once and played one map normally (operator).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] DATA-GUIDE-ACTS-5-6 (data) Guide entries for Acts 5-6 and the interlude decision after the 1.0
  launch. ACCEPT: python -m pytest -q tests/test_zone_guide.py tests/test_util_10_fixtures.py
  tests/test_provenance.py passes with a 1.0 world_areas snapshot in the cache. ZERO-CLICK: The
  launch gate opens the row by itself; the guide then follows the log. DEPENDS: DATA-GUIDE-FACTS,
  AUTO-07. BLOCKED: PoE2 1.0 is live and a 1.0 world_areas snapshot is cached on the dev host;
  unblocks when the launch gate GATE-POE2-10 (F-052 / AUTO-07) has flipped: local date 2026-12-11 or
  later and the snapshot metadata shows 1.0; the cache refresh needs web data on and the contact set
  on the dev host (act g, OA-8 done 2026-11-26), or an operator-run build.ps1 -Snapshot (GGG).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] TC-PRESS-FIXTURES (review) Real item-press fixtures for six shapes. ACCEPT: python -m pytest
  -q tests/test_press_fixtures.py tests/test_math_item.py tests/test_leak_sweep.py passes with six
  fixture shapes present. ZERO-CLICK: A one-time check: six presses during normal play, then the
  tests run themselves. DEPENDS: TC-PRESS-SAMPLES. BLOCKED: six item presses in normal play with
  dev_press_samples on (rare gear, a unique, a currency stack, a waystone, a tablet, a gem; plain
  and advanced copy); unblocks when at least six sanitized candidate files, one per shape, exist
  under the sidecar Scratch press-samples folder (operator).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] DATA-GUIDE-GAP-TUNE (build) Tune the clear-or-push threshold from play data. ACCEPT: python -m
  pytest -q tests/test_zone_guide.py tests/test_util_underlevel.py passes and the commit message
  cites the sample size. ZERO-CLICK: Automatic for the player; the data comes from normal play.
  DEPENDS: DATA-GUIDE-MERGE, DATA-GUIDE-BOSS, RUN-LEDGER-WIRE. BLOCKED: two weeks of
  level-minus-zone-level data per campaign zone exit; unblocks when the parse ledger packages
  (RUN-LEDGER-CORE, RUN-LEDGER-CONSENT (folded into RUN-METRICS-SITES), RUN-LEDGER-WIRE; F-061) are
  merged with the per-exit gap bucket, the operator has ticked the ledger consent, and the dev
  host's ledger spans 14 days of campaign play (operator).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] TC-AFFIX-LINE (build) Affix line on the item card. ACCEPT: python -m pytest -q
  tests/test_tc_affix_line.py tests/test_eval_text.py passes. ZERO-CLICK: Same press; no click.
  DEPENDS: TC-CARD-PARTS, TC-PRESS-FIXTURES. BLOCKED: a real advanced-copy item sample as a fixture;
  unblocks when tests/fixtures/press holds a reviewed advanced-copy gear fixture (package
  TC-PRESS-FIXTURES).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] PLAY-F-204B-SR-RUN (build) One real screen-reader pass: the run and its transcript. ACCEPT:
  python -m pytest -q tests/test_sr_pass.py tests/test_ascii_lf.py tests/test_leak_sweep.py passes
  with docs/design/screen-reader-pass.md present: it is dated, lists the five steps, and has no
  unnamed or doubled announcement. ZERO-CLICK: A dev task run once with the operator's go-ahead; no
  player step. DEPENDS: PLAY-F-204A-SR-TOOL. BLOCKED: The operator confirms the game is closed (not
  only that they are not playing) and game_idle is true; speech output and a visible browser on this
  machine; unblocks when The operator says in their own words that the game is closed and allows one
  run with speech output and a visible browser; the agent then runs python tools/sr_pass.py with the
  operator flag once, game_idle true, and commits the transcript (operator).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] RUN-LIVE-CLICKS-CLOSE (review) Close TEST-LIVE-CLICKS from the passive read-back. ACCEPT:
  python tools/live1_report.py prints all five read-back fields as seen and python -m pytest -q
  tests/test_ascii_lf.py tests/test_research_numbers.py tests/test_leak_sweep.py passes. ZERO-CLICK:
  The operator only logs in as usual with the client running. DEPENDS: RUN-LIVE-CLICKS-STRIKE,
  RUN-LEDGER-WIRE, RUN-LEDGER-REPORT. BLOCKED: one normal login to town or hideout while the core
  runs; unblocks when python tools/live1_report.py prints the five TEST-LIVE-CLICKS fields as seen
  (operator).
  Blocked since 2026-11-18, unblocks on 2026-12-18.
- [ ] RUN-OVL-BUDGET-CLOSE (review) Close OVL-BUDGET from the budget log. ACCEPT: python -m
  server.al.budgetlog check exits 0 and prints at least 10 rows tagged in map with the overlay
  shown, and python -m pytest -q tests/test_ascii_lf.py tests/test_research_numbers.py
  tests/test_leak_sweep.py passes. ZERO-CLICK: The operator only plays one map with the client
  running. DEPENDS: RUN-BUDGET-LOG-CORE, RUN-BUDGET-LOG-CLIENT, RUN-BUDGET-TESTS-LIVE. BLOCKED:
  normal play with the budget log on (no operator act); closes from the log.
  Blocked since 2026-11-18, unblocks on 2026-12-18.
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
