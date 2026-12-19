# 0005 - Core keepalive: detached stdlib supervisor

Date: 2026-11-16. Trigger: ROADMAP row CORE-KEEPALIVE (the core died
unexplained on 2026-11-16; CORE-DETACH made the next death diagnosable).
Fork ruled by an adjudicator agent the same day; ruling recorded below.

## Decision

Option A. `python -m server.al.keepalive` (stdlib only) is started detached
(Start-AlDetached, pythonw) by `scripts/run.ps1` on every run. A
single-instance lock (`ops/runtime/keepalive.lock`) makes a second copy exit
at once. It adopts a running core through `ops/runtime/core.alive`
({pid, port, updated}) and polls every 5 s:

- core pid gone and core.alive left behind: crash, relaunch.
- core pid alive, heartbeat older than 90 s and /api/health failing: hung,
  terminate (only when the image is python), relaunch.
- no heartbeat but /api/health answers (a core from an older build): left
  alone; it is started only once nothing answers.
- core pid gone and core.alive removed (clean exit), or
  `ops/runtime/stop.request` present: user stop. Logged, not restarted, the
  supervisor exits.

User stop: `scripts/stop.ps1` writes stop.request; the core's 0.5 s main loop
sees it and exits cleanly (removes core.alive and its token). After a
timeout stop.ps1 force-stops the pid (python only); stop.request still marks
it a user stop. The core and run.ps1 remove a stale stop.request on start.

Backoff 2, 10, 30, 60, 120 s; cap 5 restarts in a rolling 15 min, then a
logged give-up (`Logs/keepalive.log`, `ops/runtime/keepalive.json` status
`gave-up`) and the supervisor exits. Worst case after a death: 5 s poll +
2 s backoff + core start, well inside the 2 min budget; a hang takes at most
90 + 5 + 2 s. Consent and tail state live in ops/runtime and the config, so
a relaunched core resumes tailing by itself.

Never touches the game process: it only reads, starts and stops AshLight's
own python core (decision 0003 floor).

## Alternatives

- B: a scheduled task polling every minute. Rejected: state between runs is
  fragile, a 1 min cadence plus start latency leaves little margin, and it
  needs a new mechanism.
- C: A plus a logon scheduled task for autostart. Rejected for now:
  autostart is a separate concern with its own opt-in; file it as its own
  row if wanted.

## Reverses if

The supervisor itself proves unreliable (single point of failure) or logon
or reboot survival is wanted (then C, or a scheduled task watching the
supervisor); or the stale-heartbeat kill gives false positives on slow
machines (then restart only on pid death).

## Amendment 2026-11-18 (RUN-SUPERVISOR-CLOCK, plan unit F-136)

The liveness verdict cannot misfire on a clock step, a sleep or one slow
answer. Every interval in `server/al/keepalive.py` (heartbeat age, start
grace, backoff, restart window, reload and snapshot pacing) runs on
`time.monotonic`; the wall clock only stamps records other processes read
(keepalive.json, last-exit.json, the code reload status, the snapshot
starter's file ages). The heartbeat age is the monotonic time since a new
heartbeat value was first seen, corrected by its wall age clamped to one
poll, so a wall step of any size moves it by at most 5 s. A stale kill now
needs two failed `/api/health` checks at least 5 s apart; a check fails when
nothing answers or the new `loop_age_s` field (seconds since the core
loop's last pass, `core.loop_at`; null before the first) is over 60. A step
more than 30 s after the one before (sleep, hibernate, a stalled machine)
opens a 60 s grace with no kill (stale or start timeout) and starts the
failed-check count over. keepalive.json records `last_restart` (wall time
and a reason code: hung, crash, start-crash, start-timeout; a first start
and a code reload are not restarts) when a relaunch happens, carried over
by a new supervisor, and `server/al/plug/supervisor.py` shows it in Checks
as a note for 10 minutes ("AshLight restarted its core at 21:14 (it had
stopped answering)."). Worst-case hang recovery: 90 + 5 + 5 + 2 = 102 s,
inside the 120 s budget.

Alternatives: keep the wall clock and clamp negative ages (a forward step
still kills a healthy core); three checks (recovery past 107 s for no
measured gain); a loop-age-only verdict without the heartbeat (an older
core reports no loop age). Reverses if: a real hang takes longer than the
budget to recover, the grace hides a real hang in play, or the loop age
misfires on a slow tick.

## Amendment 2026-11-18 (RUN-SECOND-LINE-PY, plan unit F-127)

Nothing stays down. `scripts/run.ps1` starts the supervisor right after it
launches the core and before its 15 s health wait, and hands it the new
core's pid (`--adopt-pid`): the supervisor watches that pid as a starting
core for 60 s (`ADOPT_GRACE_S`), so a slow start no longer ends with a core
and no supervisor, and never with a second core. Only a live python process
is adopted; its creation time is read at adoption and must still match
before a start timeout terminates it (decision 0010). The core starts a
missing supervisor itself (`server/al/plug/secondline.py`,
`procs.start_supervisor`: hidden, detached, the one command builder): after
3 Checks ticks in a row (5 s each) with no live supervisor (its recorded pid
proven by pid and creation time, else the single-instance lock), never while
stop.request exists, at most once per 5 minutes, only in the real core (a
test, demo or AL_RUNTIME_DIR core starts nothing). A start shows a Checks
note for 10 minutes: "Keepalive was not running; AshLight started it
again." The supervisor never starts Electron (decision 0041); the client
restarting a missing core is its own package. No new watchdog process.

Alternatives: a third watchdog process (one more thing that can die, and
the same question one level up); run.ps1 waiting longer before starting the
supervisor (a slow start past any wait still loses it); the supervisor
starting without a pid and waiting for the first heartbeat (it would launch
a second core when none is seen). Reverses if: a core and its supervisor
restart each other in a loop in play, the adopted grace hides a core that
never starts, or the 5 minute cap leaves a machine without a supervisor too
long.

## Amendment 2026-11-29 (REL-CONFIRM-CLIENT, research 0066 F11b / G5)

Decision: the keepalive supervisor is not the runner that counts the
starts of a pending update, and it gains no update duty. The outside
runner is the proven previous version's own client: a switch leaves the
shortcuts, the uninstall entry and the logon task on the version that ran
it until the new version confirms, so every start of a pending version
runs the previous client's launcher, which runs `apply-staged --if-due`
(counting the start) and hands over to the marker's version
(app/client/launcher.js handOver; app/parts/45-client-alive.js does the
same step at the parts' ready hook when a core already answers). The
confirm needs the core's health answer and the client heartbeat
<home>/data/client.alive (decision 0065 amendment 2026-11-29).
server/al/keepalive.py is unchanged.

Alternatives: the supervisor running `apply-staged --if-due` (rejected:
run.ps1 starts it only from the client's startCore, so a client that dies
before startCore never has a supervisor, and a supervisor of the old
version is not running at a switch, since apply-staged refuses while one
runs); a stable launcher stub in <home> as the shortcut target (rejected
for now: a new file kind in the home plus changes to shell.py and
install.ps1, which other packages hold this wave, for the same effect the
previous client already gives).

Why: the rollback must not live inside the version it rolls back
(research 0066 F11). The previous client is proven (it confirmed, or it
is the first install), is kept until the next confirm, and already runs
the update step at every start; the supervisor cannot see a start that
never reached startCore.

Reverses if: the heartbeat misfires on slow starts, the hand-over costs a
start past its budget, or the shell entries must name the new version
before its confirm (then a stable home stub).

## Amendment 2026-12-04 (CLAUDE-MD-SLIM, decision 0110): settled text moved from CLAUDE.md

The CLAUDE.md Settled entry below moved here verbatim when that section was cut to one short bullet per ruling (decision 0110). The text is unchanged; where it differs from an earlier section of this file, the later dated text wins.

### Moved entry: RUN-SECOND-LINE-CLIENT (F-127, decision 0005 amendment 2026-

RUN-SECOND-LINE-CLIENT (F-127, decision 0005 amendment 2026-11-18): the
desktop client's main process (app/client/window.js, never the overlay
page) runs the hello health check every 30 s from its first open; after 4
failed checks in a row it runs scripts\run.ps1 once through the launcher,
at most once per 15 minutes, and connect()'s own start counts toward that
limit. run.ps1 converges, so it starts only the missing core and
supervisor. When keepalive.json says "gave-up", Launcher.readGiveUp passes
on only the restart count and a known reason word, and giveUpLine turns
them into a fixed sentence with no path. That sentence shows on the failed
page when there is no start-error line. An open companion follows the
watch's start: the starting page, then the dashboard or the failed page.
There is no tray note (design 0001 section 7.1). Reverses if: the watch
restarts a core the player stopped on purpose, 4 x 30 s proves too slow or
too eager in play, or a give-up reason has to say more than the count and
the reason.

## Amendment 2026-12-19 (row HELLO-HTTP-EXCEPTION stays filed)

Finding (refute of self-fill SF-20261219-AUDIT): the ROADMAP row
HELLO-HTTP-EXCEPTION duplicates the done row "The client restarts a core
that stays down." (RUN-SECOND-LINE-CLIENT, done 2026-11-21); drop it.

Decision: keep the row. It is not the same work.

Why:

- RUN-SECOND-LINE-CLIENT is JavaScript: the desktop client's main process
  runs a hello check and runs scripts\run.ps1 after 4 failures. Its ACCEPT
  is npm test and its files are app/client/window.js,
  app/client/launcher.js and app/test/client.test.js (docs/plan/07).
- HELLO-HTTP-EXCEPTION is Python: an unhandled http.client.HTTPException
  in hello.verify and the request arms behind it. The done row touched none
  of those files.
- Reproduced 2026-12-19 with a loopback socket probe: a non-HTTP answer
  makes both hello.verify and keepalive.health_check raise BadStatusLine.
  A short Content-Length body reads False already; the IncompleteRead path
  is the chunked one (read from code, not probed).
- The client's restart does not cover it: the supervisor that run.ps1
  starts runs the same health check against the same listener, and
  Keepalive.run has no guard around step(). The client watch also needs the
  desktop client to be running.

Alternatives: drop the row, as the finding asks (the crash stays in the
code with no row to fix it); fix the code in the filing run (the row is the
work item and gets its own gates). A separate decision file was not used:
each new one needs its own Settled bullet in CLAUDE.md, which this run does
not edit.

Reverses if: a later change catches http.client.HTTPException at those
request arms (the row's ACCEPT then passes), or the supervisor no longer
calls them.

Round 3 finding: the row duplicates the done row "Probe and restore zoom in
the desktop client." (OVL-CLIENT-ZOOM, done 2026-11-19); drop it.

Decision: keep the row, with a short title.

Why: OVL-CLIENT-ZOOM is window zoom (app/client/zoom.js,
app/parts/30-zoom.js and their tests); this row changes no zoom or app/
file. The match is the self-fill word-overlap check
(tools/loop_roadmap.py is_duplicate, 0.6 of the shorter title): the long
row title held "probe", "desktop" and "client". The title now states the
outcome only and the cause and fix follow ACCEPT:. The RUN-SECOND-LINE-CLIENT
note left the row text; it is recorded above.

Alternatives: drop the row (the crash stays unfiled); change the check's
threshold (loop code, outside a self-fill pass, which files one row).

Reverses if: as above.
