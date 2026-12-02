# Release read-backs 2026-12-01 (session 58)

Dated read-backs for release operations. No path, token or account id is
recorded here.

## REL-OWN-COPY-REACK (decision 0102; second look 2026-12-02 00:27Z)

Outcome: not done yet. The installed copy still runs 0.2.0-rc.2, so the
wording-3 re-ack has nothing to acknowledge. The copy was not started or
stopped, no update was forced, no token was sent and no POST was made.

Read back 2026-12-02 00:27Z, home under the AL sidecar Install folder:

1. Marker install.json: version 0.2.0-rc.2, previous 0.2.0-rc.0, channel
   rc, updated_at 2026-11-30T00:45:09Z, pending_confirm false,
   start_attempts 0.
2. Core: a core answers on 127.0.0.1:8960 (GET /api/health without a
   token: HTTP 401 "token required"). The listener is the installed
   copy's own runtime Python running its app 0.2.0-rc.2 payload on port
   8960, with its supervisor beside it, both started 2026-11-30 about
   22:43Z. No installed-copy Electron client runs, and data/client.alive
   is absent.
3. logs/reports/last-update.json: from 0.2.0-rc.2 to 0.3.0, status
   staged, every step ok (web_data on, gate idle, download, verify,
   digests checked, selftest passed), superseded 0.2.0, published_at
   2026-11-30T09:53:22Z, apply_after 2026-12-01T09:53:22Z, at
   2026-12-01T07:54:34Z. staged/ holds only 0.3.0.json with the same
   times (staged_at 2026-12-01T07:54:34Z).
4. Cached releases answer: checked_at 2026-12-01T07:54:30Z, next_at
   2026-12-02T07:54:30Z.
5. data/local.json: web_data true, web_data_ack 2.

Why it has not moved: 0.3.0 is staged and due since
2026-12-01T09:53:22Z, but the running 0.2.0-rc.2 code applies a staged
version only at the next client start (no idle apply before decision
0102's rules arrive). Only the core and supervisor run; the client was
not started since the 2026-11-30 restart.

Next: the operator starts the installed client (Start Menu shortcut).
That start applies 0.3.0. Then do the hello proof on 8960 (decision
0054) and POST /api/web-data {"enabled": true, "ack": 3}; read back GET
/api/web-data: web_data true, acked true, ack_needed false,
wording_version 3.

REL-AUTO-E2E facts (the row stays open): v0.3.0 staged
2026-12-01T07:54:34Z; applied and confirmed: none yet. v0.2.0 was
superseded by the 0.3.0 staging and never applied.

## REL-NOUPDATE (operator report; read 2026-12-02 02:35Z to 02:50Z)

Report: the installed copy (home under the AL sidecar Install folder,
-InstallDir) stayed on 0.2.0-rc.2 after a Start Menu start, an Update now
click and a second Start Menu start, with 0.3.0 staged and due.

Read back:
1. install.json: version 0.2.0-rc.2, previous 0.2.0-rc.0, pending_confirm
   false, start_attempts 0 (unchanged at 02:50Z).
2. staged/0.3.0.json: apply_after 2026-12-01T09:53:22Z, staged_at
   2026-12-01T07:54:34Z; app/0.3.0 is laid out; runtimes match the pin.
3. logs/reports/last-update.json: status staged, selftest passed,
   at 2026-12-01T07:54:34Z; no apply line written since (a busy answer
   writes none). update_skip.json holds only 0.2.0-rc.2.
4. data/local.json keys: web_data true, web_data_ack 2 (not a cause:
   apply-staged reads no ack). No apply_now.request and no client.alive
   (0.2.0-rc.2 has no client heartbeat).
5. Start Menu shortcut: electron-45.4.1 electron.exe with app/0.2.0-rc.2/app
   --client (correct for the active version).
6. Processes of the home: keepalive supervisor running since
   2026-11-30T22:43Z (never exited), core restarted at 02:33:50Z and again
   at 02:36:39Z, client started 02:34:37Z by the operator.
7. core.log / run.log / keepalive.log: 02:33:48Z core "stop requested
   (stop.request)"; 02:33:50Z run.ps1 "keepalive supervisor already
   running (no-op)", new core; keepalive "watching core pid <new>", no
   "user stop" line. The same at 02:36:38Z (a second Update now).

Root cause:
(a) Start: the 0.2.0-rc.2 client runs apply-staged --if-due only inside
    startCore (app/client/launcher.js:272 of that payload), and
    connect() calls startCore only when the core does not answer
    (app/client/window.js:461-466). Quit left the core and supervisor
    running, so no start ever ran the update step. Main covers this case
    by the idle apply (decision 0102, commit 9fe4b1e2), which uses applyNow.
(b) Update now: applyNow waited only for the core (health and core.alive,
    launcher.js:369-386 of that payload), then ran apply-staged once. The
    supervisor sees stop.request only on its next 5 s poll
    (server/al/keepalive.py POLL_S), so switch.core_running (supervisor
    lock) answered EXIT_BUSY (switch.py apply, "a core of this home
    runs"); applyNow restarted through run.ps1, which removes stop.request
    (scripts/run.ps1:304-305), and the supervisor stayed. Current main had
    the same applyNow, so the idle apply would have failed the same way.

Fix on main: 30c47058 (applyNow asks apply-staged again every 1 s while it
answers busy, at most 15 s; regression tests in app/test/launcher.test.js).

Side note: the installed client writes no overlay.log (main.js opens the
log only under AL_SIDECAR_ROOT, which a Start Menu start does not set).

Manual apply: not run. The operator's installed client was running
(started 02:34:37Z); this session does not stop a client the operator
started. Marker read back after the check: 0.2.0-rc.2.

Next: the operator quits AshLight from the tray, then runs the manual
apply-staged route of the hand-off (or a session does it once the client
is gone), then starts from the Start Menu once. v0.3.0 carries the idle
apply (9fe4b1e2) but not 30c47058, so its Update now and idle apply keep
the busy race until the next release ships the fix.

Open question (not chased): the client quit at 02:34:23Z
(client-exit.json reason quit) left no stop line in run.log and the core
kept running; tray Quit should run stop.ps1. A start after a quit that
really stops the core would have applied 0.3.0 through startCore.

## REL-APPLY-030 (manual apply; 2026-12-02 02:41Z)

Before: no installed-copy Electron client ran (processes matched by the
home path). The home's supervisor (started 2026-11-30) and core (started
02:36:39Z) still ran after the operator's tray Quit, confirming the open
question above. install.json read 0.2.0-rc.2, previous 0.2.0-rc.0.

Stop: data/stop.request written with 'stop' (the file stop.ps1 and
applyNow of the 0.2.0-rc.2 payload write; the runtime dir of an installed
copy is data/) at 02:41:36Z. Read back at 02:41:38Z: supervisor and core
gone, 8960 not answering, core.alive removed. The home's stop.ps1 was not
needed. The checkout's dev core on 8961 was not touched.

Apply: runtime/python-3.14.10/python.exe app/0.2.0-rc.2/boot.py
server.al.install apply-staged --home <home> (no --if-due) printed
'switched 0.2.0-rc.2 to 0.3.0', exit 10, at 02:41:47Z.

Read back after:
1. install.json: version 0.3.0, previous 0.2.0-rc.2, channel stable,
   pending_confirm true, start_attempts 0, updated_at 02:41:44Z.
2. staged/ is empty. last-update.json switch block: action apply,
   status switched, from 0.2.0-rc.2, version 0.3.0.
3. Start Menu and Desktop AshLight.lnk: electron-45.4.1 electron.exe,
   arguments app/0.3.0/app --client, working dir app/0.3.0/app.
4. No installed-copy process runs; the client was not started.
   data/stop.request stays (run.ps1 removes it at the next start).

Next: the operator starts AshLight once from the Start Menu. That start
confirms 0.3.0 (pending_confirm false); then the web-data re-ack of the
REL-OWN-COPY step above (POST /api/web-data, ack 3) and its read-back.

## REL-OWN-COPY-REACK (done; read 2026-12-02 04:43Z)

The operator started AshLight once from the Start Menu after the manual
apply above. Home under the AL sidecar Install folder.

Read back:
1. install.json: version 0.3.0, previous 0.2.0-rc.2, channel stable,
   pending_confirm false, start_attempts 0, updated_at 04:42:47Z.
2. data/client.alive: schema 1, version 0.3.0, at 04:42:43Z.
3. logs/reports/last-update.json switch block: action confirm, status
   confirmed, from 0.2.0-rc.2, version 0.3.0, at 04:42:48Z; line
   "confirmed 0.3.0; removed 3 old folder(s)".
4. Core on 127.0.0.1:8960: GET /api/health without a token HTTP 401;
   with the token after the hello proof: ok true, version 0.3.0, build
   0.3.0+8494d1911994, mode installed, port 8960.

Re-ack:
1. Hello proof (decision 0054): GET /api/hello with a fresh nonce and the
   client proof; the answer named port 8960 and its server proof matched.
   Only then was the token sent.
2. Before: GET /api/web-data read web_data true, acked false, ack_needed
   true, wording_version 3, blocked none.
3. POST /api/web-data {"enabled": true, "ack": 3}: HTTP 200.
4. Read back 2026-12-02 04:43Z, GET /api/web-data: web_data true, acked
   true, ack_needed false, wording_version 3. data/local.json: web_data
   true, web_data_ack 3.

REL-OWN-COPY-WEBDATA's ACCEPT reads true again on wording 3.

REL-AUTO-E2E facts: v0.3.0 published 2026-11-30T09:53:22Z, staged
2026-12-01T07:54:34Z, applied by hand 2026-12-02T02:41:47Z (REL-APPLY-030,
not by the idle apply), confirmed 2026-12-02T04:42:48Z. v0.3.0 therefore
cannot prove the decision 0102 path (6 h check, 2 h hold, idle apply); the
copy now runs those rules and is acknowledged, so the first release after
v0.3.0 is the E2E candidate. v0.3.0 lacks 30c47058 (applyNow busy retry),
so its idle apply may still hit the supervisor race on that next release.
