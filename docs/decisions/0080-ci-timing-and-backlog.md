# 0080 - CI timing tolerance and the core's listen backlog

Date: 2026-11-19. Source: adjudicator ruling 2026-11-19 (Option D,
fix-forward under GP-09 while the repository is private) on the red `ci`
runs of package GP-09 (docs/plan/04-go-public.md gate 12); decision 0002
(budgets); decision 0079 (gate 6, same package).

## Finding

The first two `ci` runs on GitHub's shared `windows-2025` runners were
red with failures that are green on the player's PC:

- tests/test_budgets.py: the resume scan of the 32 MB cap took 531.8 ms
  against the 500 ms budget (test-newest).
- tests/test_dash_console.py: the browser logged ERR_CONNECTION_REFUSED
  for /events and /api/overlay-layout; tests/test_play_fit.py: a state
  page "never came live".
- tests/test_e2e_replay.py::test_partial_line_waits_for_its_newline timed
  out; tests/test_procs.py::test_stop_script_leaves_no_ashlight_process
  saw "still running: overlay" right after "overlay stopped".

## Decision

1. Backlog (a code fix): `ALServer.request_queue_size = 128` (socketserver's
   default is 5). Reproduced first: a server bound and listening but not
   accepting gets 50 parallel connects; with a backlog of 5 Windows refused
   36 to 45 of 50 over three runs, with 128 none. tests/test_http_backlog.py
   keeps both halves (ephemeral port, 127.0.0.1). Port, bind address,
   token, Host / Origin checks and CSP are unchanged.
2. AL_CI=1 is set only in the job env of .github/workflows/ci.yml
   (tests/test_ci_workflow.py checks it). Under it, every timing budget of
   tests/test_budgets.py (parse, tail burst, resume scan, tailer and core
   idle CPU) skips with the measured value printed, after the test's
   structural checks ran (`skip_if_ci_timing`, tests/ci_timing.py). The
   memory bound and every structural assert stay hard. Locally nothing
   changes.
3. Under AL_CI=1 test waits widen 3x (`ci_scale`): the CDP scripts
   (app/test/cdp/dash_console.mjs, play_fit.mjs) get one bounded retry of
   the page-live wait at 3x and a 3x watchdog, their Python drivers a 3x
   answer timeout; test_e2e_replay's waits and test_procs' stop-script
   timeouts are 3x. No assertion changes, no rerun plugin. Only if a CDP
   test still fails on a runner after this does it skip in CI only (hard
   locally); that step was not needed when this was written.
4. Two causes found on the way are fixed where they live:
   test_partial_line_waits_for_its_newline now waits for the tailer's
   first look before it writes the partial line (a start_at_end tailer
   that looks after the write skips those bytes, so no timeout could
   help); `procs.stop` waits for a terminated overlay as long as for the
   supervisor (`max(5.0, wait_s)`, stop.ps1 -TimeoutSec), not a fixed 5 s,
   and its final "left running" check counts only overlay pids that are
   still alive (the full rerun of the first green run still saw "still
   running: overlay" with the 3x wait on windows-2025, so the process scan
   there can list an exited process; the stop test now prints what the
   scan sees when it fails). test_hot_reload's SSE wait is 3x under AL_CI.
5. Gate 12 of docs/plan/04 is two consecutive green `ci` runs (same or
   consecutive main commits) with fleet-identity-guard green; a red run
   resets the count.

## Alternatives

- Skip everything timing- or browser-related in CI. Rejected: it hides the
  connection-refused defect, which was real and is fixed in code, and
  drops the CDP checks that catch console and CSP errors.
- Scale the budgets on CI (for example 2x). Rejected: a shared runner's
  noise has no stable bound, so any factor flakes again; decision 0002's
  numbers stay the player-PC contract and stay hard locally.
- A retry plugin (pytest-rerunfailures or similar). Rejected: a new
  dependency, and a blanket rerun hides real failures; the one bounded
  retry lives in the two CDP scripts only.

## Why

Decision 0002's budgets describe the player's PC; shared runners are
slower and noisier, so a wall-clock assert there measures the runner, not
AshLight. The budgets stay enforced where they mean something (the
local gate before every commit). A connection refused, by contrast, can be
a real bug, and it was: a stalled accept loop with a backlog of 5 drops a
page load's parallel connects on Windows.

## Reverses if

Dedicated or otherwise stable runners make timing reliable (then the
AL_CI skips go), an AL_CI skip hides a regression later seen locally, or
the backlog fix shows no effect and connection failures persist on the
runners (then the browser tests get a local-only marker).

## Amendment 2026-12-17 (REL-CI-RELEASE-FLAKES, adjudicator ruling)
Item 2 is widened from ci.yml alone: AL_CI=1 is set only in the job env
of .github/workflows/ci.yml and .github/workflows/release.yml, both of
which run the suite on GitHub shared runners. release.yml (added by
DEP-15, decisions 0073 and 0064) runs the whole python suite and npm test
before rebuilding the release from the tag, and its v0.9.0 run went red
on two wall-clock waits: the SSE state push (250 ms budget, measured
828 ms) and the first shot-clock state frame in capture.mjs. Those waits
now go through the 0080 treatment: test_sse_stream_sends_state_then_events
keeps the 250 ms push hard locally and under AL_CI waits a structural
10 s for the push, then skips the budget with the measured value printed
after every structural assert; capture.mjs frameWaitMs polls for the first
frame 0 ms locally (one check, unchanged) and up to 15 s (3x the local
GET bound) under AL_CI. Tests prove both paths. Locally nothing changes.
No other workflow, script or local run sets AL_CI, and release.yml's
permissions are untouched. Alternatives: remove AL_CI from release.yml
(rejected: a tag's suite is a correctness check, not a timing gate, and
it flaked on runner noise); leave the docs (rejected: they contradicted
the workflow). Reverses if: the release suite should hold the local
budgets hard, shared runners make timing stable, or an AL_CI skip in
release.yml hides a regression that a local run catches.

## Record 2026-12-19: TEST-SHOTS-CI-FLAKE (the ruling is unchanged)

The 15 s first-frame wait above gave up once on a release runner (the
suite took 973 s). capture.mjs frameWaitMs is now 45 s under AL_CI (3x the
bound that gave up) and still 0 ms locally, so "3x" is of the CI bound: 3x
the local 0 would widen nothing. tools/shots.py `capture_s` gives one
helper run 270 s under AL_CI (90 s locally, unchanged), since its fixed
90 s sat below the helper's own 180 s CI watchdog and could cut the wider
wait short. Alternative: a page reload or a second capture (rejected: a
blanket retry hides a feed that is really dead). Reverses if: a runner
still gets no frame in 45 s (then the feed is a defect, not a slow read).

## Record 2026-12-20: CI-RED-V39 (the ruling is unchanged)

Two light captures came out dark in one `ci` run (test_theme_setting and
test_shots). The page ships dark and turns light when its own GET
/api/theme is answered; capture.mjs waited a fixed time and for the first
state frame, and neither says the theme has landed. Delaying only that
answer by 4 s gives the same dark pixels. capture.mjs now reads the demo
core's choice and captures once the page's data-theme shows it, for up to
15 s locally and 45 s under AL_CI, then fails by name. No assertion and no
settle wait changed. Alternative: a longer --wait-ms (rejected: it slows
every shot and still guesses). Reverses if: a runner still does not show
the theme in 45 s (then the page's one theme read is a defect, not slow).

## Record 2026-12-20: PLAY-FIT-CI (the ruling is unchanged)

tests/test_play_fit.py was red in two `ci` runs, for two causes.

Run 50563881304 (de60738e): the recipe wait gave up after 8 s with the
synthetic log half applied (The Riverbank, level 2). tests/play_states.py
never took item 3's 3x; WAIT_S is now ci_scale(8.0). Why the runner stood
still for 8 s is not known: the reader handles those 20 lines in about
25 ms locally and no wait was found on that path. A timed-out wait now also
says how many looks it took, the slowest one, and how far the reader got,
which tells a slow runner from a stopped reader.

Run 50563820091 (393da407): region B had 0 px of slack in state rows10 at
all 5 cockpit sizes. The layout is not tight (8 to 13 px in every state).
Dropping each script and stylesheet of the page in turn (all but app.js and
registry.js), only a missing web/buildline.css gives that result, exactly
and alone: B's 4 px padding falls back to 8. The page was "complete", so
the file had failed, not come late. The run logged no network error, so why
it failed is not proven; ERR_NO_BUFFER_SPACE (TEST-DASHCONSOLE-NOBUFFER-CI)
is the one known such error on these runners. play_fit.mjs now names every
page file that did not load, and loads the page once more only when that
error is the only one. No slack minimum changed. Reverses if: B is red again
with no file named (then the layout or the runner's fonts are the cause).

## Record 2026-12-17: TEST-RELEASE-ASSETS-FLAKE (the ruling is unchanged)

The release build tests red only in a loaded suite because each build
started one git process per file read, and the CLI test added a Python
probe and re-run per build. A process start is slow on a loaded machine.
Blob reads now go through one `git cat-file --batch` (tools/sbom.py
`read_blobs`), the CLI test sets AL_REL_ANY_PYTHON and runs its two builds
side by side, and a test bounds the process starts of one build. No timeout,
ceiling or sums check changed.

## Record 2026-12-24: SHOTS-TEST-GUARD (the TEST-SHOTS-CI-FLAKE reversal is met)

`ci` run 51546181322 (b7e47ee0, job test, attempt 1) got no first frame in
45 s, so the 2026-12-19 record's "reverses if" holds: it was not a slow read.
Failing one page file at a time locally, a lost script (app.js, registry.js,
fmt.js or panels/feedpace.js) gives that exact message with the tab shown,
after the whole wait (46 s); a lost /api/state read and /events stream
recover in 3.5 s by the page's own retry. So the page had most likely lost a
script, and no wait could help. The run logged no network error, so which
file and why are not proven; ERR_NO_BUFFER_SPACE is the known such error on
these runners. capture.mjs now names a script or stylesheet that did not load
and stops at once, and loads the page once more only when that socket error
is the only one (the play_fit.mjs rule). The first frame is part of the page
load's own bound, so the extra 45 s wait is gone and a local run no longer
checks only once after 0.8 s. That bound is a count of polls (300 of 50 ms,
900 under AL_CI), each plus its browser round trips, as the old 150 of
100 ms were: 15 s of wall clock on a quiet machine, more on a busy one. A
first version stopped at 15 s of wall clock and failed under load. tools/shots.py takes the
16 dashboard shots with 2 page loads in 2 browsers, not 16 of each, which
opens far fewer sockets, and a whole render has one 80 s deadline, below
pytest's 120 s hang guard, in CI too; the demo core's start and log read
count towards it. The first shot of a page load proves that a state frame
came through the shot clock. A later one proves only that the same page is
still there with that state, its tab and its theme: the core sends a state
frame only when the state changed; its 15 s heartbeat is otherwise a
keep-alive event with no state. Reverses if: the test is red again
naming a file with another error (then that error is the defect), or with no
file named (then the feed is).

## Amendment 2026-12-24 (decision 0117 point 3): a second look in the loop

There is still no rerun plugin, and CI and releases rerun nothing. In the
loop's own gate only, a suite whose every red is a proven time limit runs
those tests again alone, 3 times, under the same budgets
(tools/suite_confirm.py). Any other red stays red.
