# 0002 - Stack: Python stdlib core + browser dashboard + Electron overlay shell

Date: 2026-11-16. Inputs: `docs/research/0007-overlay-tech.md`,
`docs/research/0008-dashboard-tech.md`, `docs/research/0006-existing-tools.md`,
and the sibling trees' conventions (the operator's other game companions use a
Python stdlib local server on 127.0.0.1 plus an Electron dashboard and a
transparent click-through Electron overlay).

## Decision

- **Core (`server/`)**: Python 3.11+ standard library only. Client.txt tailer
  -> parser -> in-process event bus -> state store -> HTTP server on
  `127.0.0.1:8960` with Server-Sent Events. No third-party Python packages at
  runtime. Tests: `pytest` is the one allowed test dependency (dev only,
  never imported by `server/` or `tools/`); anything else a test uses is
  optional and guarded by ImportError (AUDIT-HYGIENE H3, 2026-11-17).
- **Dashboard (`web/`)**: static HTML / CSS / vanilla JS served by the core,
  no framework, no CDN, styled only with the fleet kit design tokens
  (`ops/fleet_kit/tokens.css`). Opens in any browser or an Edge `--app`
  window on the second screen.
- **Overlay (`app/`)**: Electron, exact pin `45.8.2`. One frameless,
  transparent, always-on-top, click-through (`setIgnoreMouseEvents(true)`),
  non-focusable window; toggled by an Electron `globalShortcut`. It renders
  the same SSE feed and draws nothing when nothing changes.
- Amended 2026-11-21 (REL-RUNTIME-SCRIPTS, plan units F-047, DEP-06):
  the stack note above describes a checkout (system Python 3.11+ from
  PATH, Electron from `npm ci`). An installed copy runs the hash-pinned
  private embeddable CPython and the unmodified Electron zip of decision
  0063 (installed runtimes). The scripts find either through
  `scripts/al_env.ps1` only (Get-AlPython, Get-AlPythonCmd, Get-AlPaths,
  Get-AlElectron: `<python> -m <module>` in a checkout,
  `<python> <payload>\boot.py <module>` in an install) and the client
  through `app/client/home.js` pythonCmd(); no script holds its own Python
  lookup (`tests/test_al_env.py`).

## Alternatives

- Node built-in http for the core (the dashboard research's pick): one runtime
  for overlay and server. Rejected for now: the core would then need Node for
  every user, and the fleet tooling, tests and lane gates are Python; the
  Python core runs and is tested with zero installs.
- Tauri 2 (WebView2) overlay: smaller footprint on paper (published idle-RAM
  figures conflict, 42 to 142 MB), but click-through and transparency on
  WebView2 are less documented and it adds a Rust toolchain. Second choice;
  re-measure in ROADMAP row OVL-BUDGET.
- WPF / WinUI 3 / Avalonia: WPF AllowsTransparency has a known render cost and
  WinUI transparency is limited; a second UI stack beside the web dashboard.
- Python Qt (PySide6) overlay: large wheel, LGPL packaging care, no shared UI
  code with the dashboard.
- Native Win32 / Rust (winit + wgpu): best footprint, highest build cost; kept
  as the fallback if the Electron overlay misses its budgets.

## Why

- Electron's click-through (`setIgnoreMouseEvents`), always-on-top levels and
  non-focusable windows are documented and proven by the two most-used PoE
  overlays (Awakened PoE Trade, Exiled Exchange 2).
- One HTML / CSS / JS UI for both surfaces; the overlay is optional - the core
  and dashboard work without Node or Electron installed.
- Matches the operator's sibling conventions (same shape, same gates).

## Budgets (tested in `tests/test_budgets.py` and the overlay smoke test)

- Core idle: under 1 percent of one core averaged over 10 s; RSS under 60 MB;
  tail of a 1,000-line burst parsed in under 50 ms.
- Overlay: idle CPU under 1 percent of one core, RAM (all Electron processes)
  under 250 MB, no frames rendered while no event arrives, hardware
  acceleration off (`app.disableHardwareAcceleration()`) so it never contends
  for the game's GPU queue.
- Game FPS: FPS before / after with the overlay idle and active, loss
  under 1 percent (ROADMAP row OVL-FPS). Method per decision 0006: no
  PresentMon / ETW tracing of the game; the in-game FPS display read by the
  human, or system-wide counters only.

## API token (API-TOKEN-HDR, 2026-11-16)

Every `/api/*` and `/events` request carries the per-start token
(`ops/runtime/token`) in one of three forms, checked in this order, the
first one given wins, constant-time compare (`server/al/http.py`
`_token_ok`):

1. header `X-AL-Token: <token>` (dashboard fetch, run.ps1, keepalive);
2. header `Authorization: Bearer <token>` (any standard HTTP client);
3. query `?token=<token>` - kept because EventSource (the SSE feed of the
   dashboard and the overlay) cannot set request headers.

The ROADMAP row assumed only `?token=` worked; X-AL-Token was already
accepted. Bearer was added because it does not weaken the floor: the Host
and Origin checks run before the token check for every form; a cross-origin
page cannot send either header (no CORS preflight is ever granted - OPTIONS
is refused, no `Access-Control-Allow-Headers`); browsers never attach a
Bearer header on their own, and a 401 carries no `WWW-Authenticate`, so no
credential prompt or cached Basic credentials come into play. The query
form never reaches a log (the request logger drops the query string) and
the dashboard keeps its token in the URL fragment, which is never sent.
Tests: `tests/test_api_token_hdr.py`, `tests/test_http_security.py`.
Alternatives: query only (rejected: needlessly puts the token in URLs for
fetch calls); header only (impossible: EventSource). Reverses if: a browser
starts attaching Authorization to cross-origin requests without preflight,
or the SSE feed moves to fetch streaming (then drop `?token=`).

## Reverses if

The Electron overlay misses the RAM or FPS budget on the operator's machine
(then Tauri 2, then native), or the core needs a library the stdlib cannot
replace.

## Measured 2026-11-16

First overlay smoke (app/ at Electron 45.3.3, `app.disableHardwareAcceleration()`,
core running with replayed fixture data, overlay connected to the SSE feed and
idle). Sampled with `Get-Process electron` (all processes summed) 6 s after
launch, over a 10 s window:

- Processes: 4 electron.exe.
- Working set, summed: 248.8 MB (shared pages counted once per process, so
  this overstates the real total); private bytes, summed: 121.2 MB.
  Budget 250 MB: inside, with no margin on the summed working set.
- CPU: 0.000 percent of one core over the 10 s idle window (0.44 CPU-s total
  including start-up). Budget 1 percent: met.
- Environment note: under the agent harness the Chromium GPU-process sandbox
  failed to launch (error_code=18, then "GPU process isn't usable"), so the
  measured run added `--disable-gpu-sandbox` on the command line. The shipped
  app sets no such switch; re-measure from a normal desktop launch
  (ROADMAP OVL-BUDGET), and add a dedicated RAM trim pass if the summed
  working set stays near 250 MB (done: UX-OVL-RAM, below).

## Measured 2026-11-16 (OVL-BUDGET, game running)

Live run on the operator's machine, PoE2 open at CHARACTER SELECT (a light
scene; GPU already at 99-100 percent per nvidia-smi because the menu renders
uncapped). Overlay started detached exactly as scripts\run.ps1 does
(scripts\al_detach.ps1, WMI). Idle: the feed was live but no events arrived.

- Start-up: the shipped build exited at once ("GPU process launch failed:
  error_code=18" six times, then "GPU process isn't usable. Goodbye.") also
  when started detached by WMI, so this is not only an agent-session effect.
  Fix: `app.commandLine.appendSwitch("in-process-gpu")` in app/main.js
  (acceleration stays off; the software compositor runs in the browser
  process; renderer sandbox unchanged). The overlay then starts and stays up.
- Processes: 3 electron.exe (was 4; no separate GPU process).
- Working set, summed: 201.7 to 204.4 MB over 60 s; private bytes, summed:
  107.4 to 110.2 MB. Budget 250 MB: met (about 46 MB margin).
- CPU: 0.000 CPU-s over a 60.9 s window = 0.000 percent of one core.
  Budget 1 percent: met.
- Overlay's own GPU 3D-engine utilisation (its own pids): 0.000 percent in
  all 12 samples.

Game FPS proxy (decision 0006: system-wide counters only, 5 s samples):

- Total 3D-engine utilisation, overlay off: mean 52.5 percent (12 samples,
  range 49.6 to 66.1); overlay on and idle: mean 53.3 percent (12 samples,
  range 50.8 to 55.7). Difference +0.8 points, inside the off-run spread.
- nvidia-smi GPU utilisation 99-100 percent in both runs.
- Limitation: a utilisation proxy at a saturated GPU cannot show an FPS
  loss; it shows only that the overlay adds no measurable GPU work.
  STILL NEEDED: an in-map run (same map, overlay off vs on idle vs on
  updating), reading the game's own FPS display, Windowed Fullscreen.

## Measured 2026-11-17 (TEST-OVL, automated smoke)

`AL_OVERLAY_SMOKE=1 python -m pytest tests/test_overlay_smoke.py` (isolated
profile, no core, overlay idle): 2 electron.exe processes, peak summed
working set 142.6 MB, idle CPU 0.000 percent of one core over 7 s, rc 0.
Whole-core idle (tailer + HTTP + 2 SSE streams, tests/test_budgets.py):
0.000 percent of one core over 3 s. In-map FPS (OVL-FPS) still needs the
operator's play session.

## Measured 2026-11-17 (UX-OVL-RAM, RAM trim)

Real overlay from app/ against a test core on a spare port in the block
(own runtime and sidecar dirs, scratch Client.txt fed by
`tools/synth_client.py`); per-process working set and private bytes read
with `GetProcessMemoryInfo` over the started overlay's own process tree
every 2 s: 60 s idle, then 30 s with 150 log events (one SSE push each,
5 per second).

- Before: 3 processes (browser, renderer, network-service utility).
  Working set summed 245.4 to 248.0 MB idle, up to 252.2 MB in the burst
  (over the 250 MB budget); private 107.9 to 113.1 MB. The utility
  process alone: 67 MB working set, 12 MB private (mostly shared
  electron.exe image pages counted again).
- Change: `app.commandLine.appendSwitch("enable-features",
  "NetworkServiceInProcess2")` in app/main.js (the feature name carries
  the "2"; the unsuffixed name is ignored, measured). The network
  service, used only for the 127.0.0.1 SSE feed, runs in the browser
  process; the renderer sandbox, acceleration off and in-process GPU are
  unchanged.
- After: 2 processes. Working set summed 179.1 to 181.4 MB idle, up to
  185.7 MB in the burst; private 95.9 to 102.0 MB. Headroom 64 MB at the
  186 MB burst peak (26 percent of 250; 69 MB idle); target of 20
  percent met.
- Tried and dropped (no gain beyond 3 MB run-to-run noise):
  `--js-flags` (max-semi-space-size=1, max-old-space-size=64, jitless,
  lite-mode), `--disable-software-rasterizer`, `--disable-features` for
  spare renderer, Translate, MediaRouter, BackForwardCache,
  OptimizationHints, and background networking / component update. The
  renderer page was already lean: three small scripts, system fonts, no
  images, and only the latest snapshot kept (no event history).
- Smoke test: `tests/test_overlay_smoke.py` now samples the started
  overlay's process tree (the old profile match missed the browser
  process) and asserts at most 2 processes and a summed working set
  under 215 MB (about 15 percent over the 186 MB peak); this budget's
  250 MB stays the decision's ceiling. Live smoke: 2 processes, peak
  181.3 MB.
- Reverses if: the in-process network service crashes the overlay, or
  Electron drops the feature (then the utility process comes back and
  the smoke test fails on the process count).

## Test plugins (Q-16, 2026-11-18)

Clarified (ruling Q-16; research 0049 R3, R7 and its 2026-11-19 addendum,
verdict "XDIST: cleared"; TEST-SUITE-RUNNER):

- `pytest` stays the one test dependency. An optional dev-only test plugin
  may speed the suite: `pytest-xdist` (3.8.0, with `execnet` 2.1.2), pinned
  exactly with `--hash` lines in `requirements-dev.txt`, installed by hand.
  No AshLight script runs pip; `setup.ps1` and `build.ps1` never install
  it. `server/`, `tools/` and app code never import it (`tools/suite_run.py`
  only asks `importlib.util.find_spec` whether it is present).
- `tools/suite_run.py` is the one whole-suite command, always started under
  the kit suite gate (`python ops/fleet_kit/fleet_suite_gate.py run --owner
  <id> -- python tools/suite_run.py`; `suite_run.py argv --owner <id>`
  prints it) and refused without the gate's `FLEET_SUITE_SLOT`. Phase 1 runs
  every test except `timing` on min(12, CPUs - 4) workers (never under 2;
  decision 0060 amendment 2026-11-21) with `--dist loadgroup` when xdist
  is importable, serially otherwise (the serial path stays the default on a
  machine without the plugin); phase 2 runs the `timing` tests alone,
  serially, after phase 1. The exit code is the worst phase's; children run
  at below-normal priority. Callers pass no flag.
- Alternatives: stdlib file shards (4 pytest processes, largest-first; the
  plan if xdist had been rejected, more code for the same pins); the loop's
  `-n 8 --dist loadfile` (two gate slots share the box, 4 leaves room and
  loadgroup keeps the calc and fixed-port groups together); serial only
  (237 s and more, past lane eligibility).
- Reverses if: the diagnosed runs show xdist caused flakes or lost workers,
  or the operator rules tests must be stdlib-only.

## Budget log calibration (RUN-BUDGET-CALIBRATE-B11, 2026-11-22)

Amended (BUDGETLOG diagnosis, session 19; adjudicator ruling 2026-11-21,
option A; research 0048 B10 to B18): the budget log's provisional client
ceilings move to measured values in `server/al/budgetlog.py`; the
overlay's 250 MB ceiling above and the smoke test's 215 MB stay.

- B11 (desktop client with the companion open, summed working set): 300
  to B11 384 MB, at most 3 processes as before. The first live budget log
  (3059 rows, 2026-11-20 to 2026-11-22) holds 400 rows with the companion
  open: working set median 319.2, p95 330.2, max 340.5, min 273.8 MB, 3
  processes in every row; 397 of them were over the provisional 300 MB.
  384 MB is about 1.2 times the median and 43.5 MB over the max.
- B18 (all of AshLight, calc off): 350 to B18 460 MB = B11 plus the
  core's max working set in the log (68.2 MB; median 49.4, p95 64.9 over
  3059 rows), 452 MB, rounded up. The 1228 calc-off client rows total
  median 236.5, p95 389.3, max 406.3 MB; the 126 of them with the
  companion open total median 389.2, max 406.3 MB.
- B10 and B12 stay (200 MB working set, 120 MB private; 0.2 and 1
  percent). The log's 1796 companion-closed rows: working set median
  187.6, p95 193.3, max 206.1 MB; private max 112.1 MB; overlay CPU
  median and p95 0.000 percent. Two single rows (2026-11-21 20:48 and
  2026-11-22 00:03, both at an overlay hide, calc on) are over B10's
  working set (204.8, 206.1 MB) and B12 (0.384, 5.831 percent), with the
  rows before and after back at 192 MB and 0 percent; they are transients,
  not a persistent breach, so `python -m server.al.budgetlog check` on
  that log still reports those two rows.
- Alternatives: keep 300 MB and close the companion to the tray by
  default (research 0048 open question 4; the companion is the dashboard
  players open on purpose); trim the companion renderer first (no
  measured lever beyond UX-OVL-RAM's flags); a per-row transient filter
  for B10 / B12 (out of this row's scope; it would hide a real spike).
- Why: 300 MB was a guess written before any companion-open figure
  existed; the check failed on every companion-open row and so said
  nothing. A ceiling just above the measured range keeps a real growth
  visible.
- Reverses if: B10 or B12 breach persistently in the log, the operator
  keeps 300 MB, or a later log puts the companion-open median over 350 MB
  (then trim or default the companion to the tray).

## Loop body clock step (TEST-BUDGET-LOOPBODY-NOISE, 2026-11-24)

Amended 2026-11-24 (TEST-BUDGET-LOOPBODY-NOISE, hand-off session 23
finding 2): `test_real_loop_body_10_s_worst_case_under_half_percent` (B1,
the README "tailer idle" figure) keeps its 0.5 percent budget; its assert
allows one measured step of the process CPU clock on top of it.

- Quiet figure: six gated runs of the test alone on main (2026-11-24,
  nothing else holding the suite gate) read 0.000 percent each, 10 passes
  over 5.1 s: the loop body used less than one clock step.
- Cause: `time.process_time()` is GetProcessTimes on Windows and moves only
  in whole 15.6 ms steps (`get_clock_info` reports 1e-07, which is not the
  real step). A 5 s window can read 0, 1 or 2 steps, that is 0, 0.31 or
  0.62 percent, and the 0.5 percent line lies between 1 and 2 steps. The
  intermittent batch-suite red of about 0.615 percent is exactly 2 steps
  (31.25 ms over about 5.08 s): load shifts the work across one step
  boundary, not a regression.
- Rule: the test measures the step (`_cpu_clock_unit`, the largest of three
  observed changes, capped at 20 ms) and asserts share < 0.005 x
  load_factor + step / wall, that is CPU used under the budget plus one
  step. Three or more steps in the window still fail. On a clock with a fine step (Linux) the allowance is about a
  microsecond, so the assert is the plain share. The budget literal stays
  `0.005 * load_factor()`, so tools/docs_fresh.py and README keep 0.5.
- Alternatives: a longer window (a 20 s window cuts a step to 0.08 percent
  but adds 15 s to every gated suite under the 145 s hold, and the slow-test
  ceiling is 15 s); a median of several windows (each window is still
  quantized to the same steps, so the median keeps the same 0 / 1 / 2
  outcomes); a cycle-count clock through ctypes (QueryProcessCycleTime
  needs a cycles-to-seconds guess that is itself load-dependent); a rerun
  plugin (settled out); moving the budget (no quiet figure supports it).
- Why: the reading's error is one clock step by construction; allowing
  exactly that and no more removes the noise without loosening the share
  the test guards.
- Reverses if: the test reds at 3 or more steps on a quiet machine with
  main only (then a regression row and a bisect), Windows gives the
  process clock a finer step (the allowance then shrinks by itself), or
  the window or the budget changes (then re-derive the step arithmetic).

## Budget log judging (BUDGET-LOG-B10-B12, 2026-12-19)

Amended (research 0077): the budgets stay; how the log is judged changes.

- A client sample that several rows repeat is judged for B10 to B12 once.
- An overlay CPU percent measured over less than 30 s (a sample written at
  an overlay state change) is not recorded, so B12 does not judge it.
- B10's 517 rows of 2026-11-27 are a real client growth of about 30 MB with
  no known cause: regression row B10-CLIENT-GROWTH, no budget move.
- Alternatives: raise B10 (hides the growth); drop every sample written at a
  state change (loses its memory figures); shorten the 150 s freshness (a
  late client write would then leave rows with no client figures); filter the
  old rows out of the check (hides the finding).
- Reverses if: a lasting overlay cost shows only in short windows, or a
  repeated sample proves to be a new one with equal figures.

## Loop body cycle clock (TEST-B1-CYCLE-CLOCK, 2026-12-20)

Amended 2026-12-20 (TEST-B1-CYCLE-CLOCK, session 80 merge batch): on
Windows B1 reads the process cycle counter instead of `process_time()`, and
the one-step allowance of the 2026-11-24 amendment is dropped there. The
0.5 percent budget and its `0.005 * load_factor()` literal are unchanged.

- Finding: with a 15.6 ms step one noisy step decided the verdict; session
  80 read 3 steps (0.906 percent) on a tree whose server/ equalled main's,
  while QueryProcessCycleTime over the same body read about 0.36 percent.
- Rule: `_CpuClock` reads kernel32 QueryProcessCycleTime (stdlib ctypes)
  and scales cycles to seconds with the highest rate of five 20 ms busy
  loops on this thread's QueryThreadCycleTime (preemption only lowers a
  burst's rate); its step is 0, so the assert is the plain share. Off
  Windows it keeps `process_time()` plus one measured step.
- Second cause found: run 20 times in one process the share climbed from
  0.36 to 0.61 percent, with flat thread counts and cycle scale: a gen-2
  garbage pass over earlier tests' objects landed in the window. The test
  now calls `gc.collect()` before the window opens; the climb is gone.
- Evidence (2026-12-20, one dev host, lane worktree): 20 runs in one
  process 0.350 to 0.397 percent, all green; a planted 10 ms per 1 s busy
  loop reads 1.365 percent and reds; `test_cycle_clock_resolves_a_one_
  percent_busy_loop` keeps a 1 s resolution check in the suite.
- Alternatives: keep the one-step allowance on top of the cycle clock (it
  would hide 0.3 percent of real growth the finer clock can now see); the
  nominal TSC frequency from the registry (a registry read the test does
  not need, and invariant-TSC versus cycle-time scaling differ per CPU);
  a longer window (cost noted in the 2026-11-24 amendment).
- Why: the 2026-11-24 objection (a load-dependent cycles-to-seconds guess)
  is met by measuring the scale on the same thread at test time; the scale
  read 4.488 to 4.491 GHz over 20 runs.
- Reverses if: the cycle scale proves unstable (power states, hybrid cores)
  so B1 reds on a quiet main, ctypes is refused for tests, or a reading on
  main passes 0.45 percent on a quiet host (then a regression row and a
  bisect, not a budget move).

## Companion close holds B10 (B10-CLIENT-GROWTH, 2026-12-20)

Amended 2026-12-20 (B10-CLIENT-GROWTH, research 0077): B10 is unchanged; the
daily live overlay smoke gains a third shape that opens the companion, closes
it, and then checks B10.

- Shape: tests/test_overlay_smoke.py
  `test_live_client_companion_closed_holds_b10` starts the client (`--client`)
  against its own test core in a tmp profile and home. At 10 s
  app/parts/50-smoke-close.js closes the companion to the tray the way its X
  does. That part is armed only by AL_OVERLAY_SMOKE_S plus
  AL_OVERLAY_SMOKE_CLOSE_S, in a client start, never in the self-test. The
  samples from 16 s to 22 s must hold B10's 2 processes, 200 MB working set
  and 120 MB private bytes. The loop step tools/loop_steps/overlay_smoke.py
  runs the whole file once a local day, so it runs with no click.
- Evidence (2026-12-20, one dev host, lane worktree, Electron of the main
  checkout): with the companion open, the peak was 317 to 323 MB over 3
  processes. After the close, three runs read 2 processes, 191.3 to 194.4 MB
  working set, and 109.0 to 114.7 MB private. In those runs the largest
  process (the browser) held 115 to 118 MB working set and 85 to 91 MB
  private. The
  overlay-alone shape read 176.4 MB / 111.4 MB in the same session.
- Finding: opening and closing the companion is not the 2026-11-27 cause.
  The closed window's renderer exits, and the browser keeps about 15 MB of
  working set and 3 MB of private bytes over overlay-alone. That is half of
  the 30 MB growth or less, and the result stays under B10. Long uptime and
  repeated page reloads are not reproduced here: each would need hours of
  smoke time on the daily run. Since research 0077 the budget-log rows carry
  per-process figures, so a repeat names the process. The 2026-11-27 rows
  stay unexplained.
- Alternatives: a multi-hour soak in the smoke (it would hold the idle
  window for hours each day, against OVL-SMOKE-DAILY's bounded run); a
  dashboard reload loop in the smoke (it needs a new reload trigger in the
  client for a test only); raising B10 (it would hide the growth).
- Why: the row's question was whether the companion leaves memory behind
  after it closes. The smoke now answers that every day, and it fails if the
  answer changes.
- Reverses if: the closed shape reds on a quiet host (then a regression row
  and a bisect); a budget-log row with the companion closed breaches B10
  again with per-process figures (then a row for the named process); or the
  margin under B10 private (about 5 MB) proves too small and the smoke flaps.

## Tray-only margin under B10 (CLIENT-TRAY-RAM-MARGIN, 2026-12-24)

Amended 2026-12-24: B10 is unchanged and no release-on-close step is added.
The row asked for 10 MB of room under B10 with the companion closed, or a
record of what was tried. This is the record.

- Start: the Electron 45.8.2 trial read 197.0 MB summed working set after
  the close (45.7.0: 194.2 MB).
- Measured with Electron 45.5.0, the only build the lane could run, so the
  figures compare the steps with each other and say nothing new about 45.8.2.
  Not confirmed on 45.8.2.
- Method: the shape of `test_live_client_companion_closed_holds_b10`, one run
  per step unless said, the peak sample 14 to 20 s after the start, the close
  at 9 s, each step 1 s after the close or set at start.
- Unchanged client, four runs: 185.9, 188.4, 189.0, 191.8 MB working set
  (spread 5.9 MB) and 107.9 to 119.6 MB private. 2 processes in every run of
  every step.
- On close, working set in MB: clear the companion session's HTTP and code
  caches, storage caches, host and auth caches and connections 188.0; forced
  garbage collection in the main process, three runs, 185.7, 188.0, 189.5;
  purge and critical memory pressure on the overlay page through the
  debugger 195.6, with the collection 194.2; rebuild the overlay window
  192.9.
- At start, working set in MB: no HTTP cache 191.2; a cacheless companion
  partition 187.9; V8 optimize-for-size in the renderers 191.0, in the main
  process 189.4; one raster thread and a 32 MB GPU memory cap 187.7;
  low-end device mode 192.3, with the collection and the pressure 196.3.
- Finding: no step moves the total by more than the spread of the unchanged
  client, and none gives the 7 MB the 45.8.2 figure needs. After the close
  the browser process holds about 111 to 115 MB and the overlay renderer 74
  to 81 MB. The closed window's renderer has already exited; what stays is
  in Chromium, and no tried Electron call returned it.
- Alternatives: ship the collection on close (its three runs overlap the
  unchanged client's, so it is not a shown gain); restart the whole client
  after a close (the tray icon would blink and a start costs more than it
  saves); a native working-set trim (a new dependency, and it moves pages
  out without releasing memory); raising B10 (the row forbids it).
- Why: a step whose effect cannot be told from noise adds code and no room.
  The daily live smoke still checks B10 after the close, so a breach reds by
  itself.
- Reverses if: the closed shape reds on a quiet host, an Electron major
  changes what stays after a close (measure again), or a release call is
  found that gains more than the run-to-run spread over repeated runs.

## Amendment 2026-12-04 (CLAUDE-MD-SLIM, decision 0110): settled text moved from CLAUDE.md

The CLAUDE.md Settled entry below moved here verbatim when that section was cut to one short bullet per ruling (decision 0110). The text is unchanged; where it differs from an earlier section of this file, the later dated text wins.

### Moved entry: OVL-SMOKE-DAILY (AUTO-22, F-199)

OVL-SMOKE-DAILY (AUTO-22, F-199): the loop step
tools/loop_steps/overlay_smoke.py runs the opt-in live overlay smoke
(python -m pytest -q tests/test_overlay_smoke.py with AL_OVERLAY_SMOKE=1,
hidden, below-normal priority, 600 s limit) from post_work at most once a
local day (state ops/runtime/watch/overlay_smoke.json), never HALTed or
dry, and only when the dev host's own core reports game_idle true
(loopback, ports.resolve, runtime token after the hello proof, no proxy);
a core that is not reachable is unknown, runs nothing and leaves the day
open; a scratch root without injected seams reads no core and starts
nothing; a red verdict is one checklist row 'overlay-smoke' that stays
until a later green run and files nothing; it never lists processes or
windows and sends no input (decision 0029). Reverses if: the smoke breaks
play on an idle day, game_idle misfires as idle while the operator plays,
or the operator rules the smoke must stay manual.
