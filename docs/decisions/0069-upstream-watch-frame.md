# 0069 - Upstream watcher frame

Date: 2026-11-19. Source: package AUTO-05 (WATCH-CORE, wave 13); unit
F-030 (docs/plan/02-findings.md); docs/plan/06-automation.md "The watcher
frame (F-030)" and "Decisions"; rulings Q-12 and Q-13; decisions 0009,
0013, 0025, 0044, 0050; the web-data gate of LOOP-WATCH-GATE
(tools/watch_gate.py).

## Decision

One tool and one state file run every upstream source on the dev loop.

1. Registry. `tools/upstream_watch.py` discovers one source per file of
   `tools/watch_sources/` (file-name order; a file starting with `_` is
   skipped). A source module exposes `SOURCE = {name, home, cadence_s,
   window, needs_web_data, hosts, urls, check}` (contract in
   `tools/watch_sources/__init__.py`); `check(state, now, fetch, ctx)`
   returns typed findings `{source, kind, key, tokens}`. A file that does
   not import, breaks the contract or repeats a name is skipped with one
   tick line; the rest still run.
2. Scheduling: `run_due(root, now, halted=False, fetch=None,
   directory=None, ctx=None)`, sources of home `loop` or `both` only.
   Local sources (hosts and urls empty) and the two settled sources
   (`needs_web_data` false: the docs watch, decision 0044, and the PoB
   release check, decision 0025) run whenever due, every one of them.
   Every other source is a network source: at most one runs per tick, the
   oldest due first (never run first, then the oldest `last_run`, then
   file-name order), with at most 2 requests and a 10 s timeout per
   request. A source is due when `cadence_s` (0 = every tick) has passed
   since `last_run`; inside a dated window (`{from, to, cadence_s}`, local
   dates, inclusive) the window's cadence applies.
3. Web-data gate. Every request of every source goes through
   `watch_gate.fetch` (LOOP-WATCH-GATE): the opt-in read at call time,
   repository metadata through the documented GitHub API or an exact URL
   the source lists, `webfetch.user_agent(<purpose>)`, no cookie; the
   frame also refuses a host the source does not list. While `web_data`
   is off a gated network source is not called at all (0 requests) and
   its state reads `idle: web data off`; a source whose fetch raises
   `WebDataOff` reads the same. Idle is never a failure. A local source's
   fetch refuses every URL.
4. State: `ops/runtime/watch/state.json` `{sources: {<name>: {last_run,
   last_ok, fails, etag, seen, idle, cause, data}}}`. A good run sets
   `last_ok`, clears `fails`, `cause` and `idle`, and keeps the check's
   changes to `etag` and `data`; a failed run adds one to `fails`, names
   the `cause` and keeps `last_ok`, `etag` and `data`.
5. Findings: `ops/runtime/watch/pending.json` `{findings: [{source, kind,
   key, tokens, found}]}`. A finding is queued once per (source, key) for
   all time (`seen`); a malformed finding is dropped with one tick line;
   the frame stamps the source name itself.
6. HALT (Q-13): a HALTed run still reads and queues; the frame never files
   a row (that is tools/watch_file.py, which does not file while HALT
   exists) and prints one line naming the queued count.
7. `request_dive(root, topic, urls)` writes
   `ops/runtime/watch/dive_request.json` `{topic, urls, at}` only when every
   URL passes the dive allow-list of tools/webfetch.py (decision 0050).
   docs/plan/06 named `ops/loop/control/dive_request.json`; it moved under
   `ops/runtime/watch/` so the test guard of tests/conftest.py needs no new
   ignore line.
8. CLI: `python tools/upstream_watch.py run` (one pass now, HALT read from
   the root) and `status` (one line per source). Writes are atomic
   (`loop_base.atomic_write`, ASCII) until the hardened write path of
   F-014 exists. A watcher is plain Python and costs 0 headless runs.

## Choices the package text left open (ruled)

- Failure cause. The state record carries one extra key, `cause` (one of
  network, status, shape, rate-limit, workflow), so the watch-health
  source (AUTO-08) can fill its `<cause>` token without re-running the
  source. `SourceError(cause)` lets a source name it; a fetch error or
  OSError reads `network`; any other exception reads `shape`; HTTP 429 and
  503 raise `SourceError("rate-limit")` inside the frame's fetch, so no
  source has to remember to stop. Other statuses go back to the source
  (a moved endpoint is the source's own finding). Alternatives: no cause
  (health cannot word its row); a cause per tick line only (lost on the
  next tick).
- Settled sources and the gate. `needs_web_data` false only exempts a
  source from the up-front skip and from the one-network-source count;
  its frame fetch still goes through `watch_gate.fetch` and so still
  stops while web data is off. The two settled reads keep their own
  request paths through ctx (LOOP-WATCH-SETTLED). Alternative: an
  ungated frame fetch for them (it would open a request path around the
  gate that only the two settled tools need, and they do not use it).
  Stricter reading wins.
- Local sources obey `cadence_s` too (0 by default, so they run each
  tick); a daily local check sets its cadence. Alternative: ignore
  cadence for local sources (a daily check would have to keep its own
  clock).
- Idle bookkeeping. A gated source idled by the gate keeps its
  `last_run`, so it is due at once when web data turns on; the idle line
  is printed once when the state changes, not every tick.
- `seen` is unbounded per source ("for all time"); keys are short and
  sources file at most a few a week.
- `request_dive` takes an optional `now` beside the three named
  arguments, for a fake clock in tests.
- Home `ci` sources do not run on the loop; the CI failover belongs to
  LOOP-CI-ISSUES and AUTO-19.

## Alternatives

- One tool per source: three or more state files and three silent
  failure modes; each source repeats the gate and the throttle.
- Watchers in the shipped core: decision 0044 rejected it; the core keeps
  only its own player-facing refreshes under the web-data opt-in.
- CI reading poe.ninja or a GGG host: needless traffic, outside the floor
  reading of docs/plan/06.
- Row text written by a source: upstream text could enter ROADMAP rows;
  rows come only from tracked templates (LOOP-WATCH-ROWS).

## Why

One frame makes each source about 30 lines and lets one health check
cover every source. One gate in front of every request keeps the web-data
opt-in and the metadata-only rule in one place, and the one-network-source
rule keeps the tick under its 60 s target.

## Reverses if

A source's owner asks tools not to read it automatically, the
metadata-only rule hides a break that only a data read shows, or the
operator exempts a source from the web-data gate in writing.

## Amendment 2026-11-21

Amended 2026-11-21 (LOOP-CI-ISSUES, adjudicator ruling): METADATA_TAILS gains
/issues, /actions/workflows/watch.yml and /actions/workflows/watch.yml/runs,
read-only repository metadata on api.github.com for the CI issue protocol
(decision 0076 item 6); other /actions/ and /issues/ sub-paths stay refused.
Reverses if: GitHub treats these as non-metadata, or the operator limits
watchers to the earlier tails.

## Amendment 2026-11-27

Amended 2026-11-27 (AUTO-20, DEPBOT-WATCH): METADATA_TAILS gains /pulls and
/dependabot/alerts on api.github.com (the open pull request list and the
alert list; every sub-path such as /pulls/<n> or /dependabot/alerts/<n>
stays refused). The alert list needs an authenticated read, so the
dependabot source (tools/watch_sources/dependabot.py) reads both through
`gh api` in the main checkout, as npm-audit reads through npm: only while
web data is on, only URLs that pass check_url, the AshLight User-Agent,
hidden and below-normal, never in a lane. No CI workflow holds the alert
scope: the dev loop does this read, so the watch job keeps its smaller
permission set. Alternatives: a watch-dependabot.yml job with
vulnerability-alerts: read (a new workflow scope for one read the dev host
already has), or the frame's anonymous fetch (cannot read alerts).
Reverses if: the operator wants the read while the dev host is off (then
the CI job of docs/plan/06 W9), GitHub treats these as non-metadata, or gh
leaves the dev host.

Amended 2026-11-27 (REVIEW-GH, decision 0090): METADATA_TAILS gains
/community/profile on api.github.com (which community files exist and the
health percentage; every sub-path stays refused), read by the github-page
source through the same gh path and web-data gate as the dependabot
source, main checkout only. The README version comes from the commit list
(/commits?path=README.md), never the /readme content endpoint. Reverses
if: GitHub treats the profile as non-metadata, or decision 0090 reverses.

## Amendment 2026-12-04 (CLAUDE-MD-SLIM, decision 0110): settled text moved from CLAUDE.md

The CLAUDE.md Settled entry below moved here verbatim when that section was cut to one short bullet per ruling (decision 0110). The text is unchanged; where it differs from an earlier section of this file, the later dated text wins.

### Moved entry: Upstream watcher frame

Upstream watcher frame: One tool and one state file run every upstream
source on the dev loop (tools/upstream_watch.py); new sources read
repository metadata or the exact public metadata and docs pages they list,
and only while the dev host's web_data is on; the docs watch and the
release check keep their settled reads; CI reads GitHub and public
registries only, never a GGG host or poe.ninja, and never commits; row
text comes only from tracked templates (decision 0069). Amended
2026-11-21 (LOOP-CI-ISSUES, adjudicator ruling): METADATA_TAILS gains
/issues, /actions/workflows/watch.yml and /actions/workflows/watch.yml/runs,
read-only repository metadata on api.github.com for the CI issue protocol
(decision 0076 item 6); other /actions/ and /issues/ sub-paths stay refused.
Reverses if: GitHub treats these as non-metadata, or the operator limits
watchers to the earlier tails. Reverses if: a
source's owner asks tools not to read it automatically, the metadata-only
rule hides a break only a data read shows, or the operator exempts a
source from the web-data gate in writing.
Amended 2026-11-27 (AUTO-20, DEPBOT-WATCH): METADATA_TAILS gains /pulls
and /dependabot/alerts (sub-paths stay refused); the dependabot source
reads both lists through gh api in the main checkout only while web_data
is on, never in a lane and with no CI workflow; DEPBOT-PR-<n> rows are
BLOCKED: session (lanes have no gh). Reverses if: the operator wants the
read while the dev host is off (then the docs/plan/06 W9 CI job), GitHub
treats these as non-metadata, or gh leaves the dev host.

## Amendment 2026-12-17 (UPG-LUAJIT-TOOLCHAIN-WATCH)

Decision: the 'tc-pins' source (tools/watch_sources/tc_pins.py) reads the
LuaJIT v2.1 branch head and the newest WinLibs releases from api.github.com
and files LUAJIT-PIN-* / WINLIBS-* rows as BLOCKED: session, because a pin
move needs archive downloads and a green build. It counts only WinLibs tags
of the pinned thread model and C runtime, and never writes the pin.
Alternatives: dispatchable rows (a lane cannot download or hash the assets).
Why: decisions 0018 and 0027 put pin moves in a session. Reverses if: lanes
gain a safe way to fetch and verify the assets.

The game-data test reds seen during refute were fixed on main by
ZONE-GUIDE-INTERLUDES-GONE and KINDLER-INTERLUDE-LABEL; no separate row is
needed.

## Amendment 2026-12-19 (UPG-NODE-CI-PIN-WATCH)

Decision: the 'node' source (tools/watch_sources/node.py) reads two exact
URLs once per 24 h while web data is on and HALT is absent:
https://nodejs.org/dist/index.json and
https://raw.githubusercontent.com/nodejs/Release/main/schedule.json. It
compares them with the oldest exact node-version of .github/workflows/ and
files NODE-<version> for a newer release of that major (dispatchable) or
NODE-EOL-<major> for an end of life within 90 days (BLOCKED: session, as a
major move changes the CI toolchain). It never edits a workflow. watch_gate
gains EXACT_FILE_URLS: the schedule URL passes only when exact and listed by
the source; every other raw or file host URL stays refused. watch.yml does
not run the source. Alternatives: a third-party end-of-life API (not the
publisher); the GitHub contents API (a contents path, refused too); end of
life dates typed into the tree (they go stale unseen). Why: the schedule is
published only as that file, and the dates are metadata, not game data.
Reverses if: the Node project publishes the schedule on nodejs.org or as
API metadata, an owner asks tools not to read it, or the workflows stop
pinning an exact Node version.

Refute round 2, finding that stands: one whole-suite run reported
tests/test_al_loop_gate_cache.py::test_merged_plan_is_pushed_on_the_lane_verdict
red. Decision: no code change. Alternatives: change the test or the loop
without a traceback (a guess at a cause). Why: the test passed alone, with
the tc-pins tests and in 40 repeated runs; the loop reaches this source only
through the watcher step, which on a test's scratch root makes no request
and finds no pin file. The cause of the one red is not known. Reverses if:
it reds again, then a regression row with the traceback.

Refute round 1/3 of the gate, findings that stand: one whole-suite run
reported eight reds in the loop, stub git, commit message, wave hold and
Electron pin tests, and one in
tests/test_budgets.py::test_full_tree_frame_cost_and_ram_ceiling.
Decision: no code, ceiling or budget change. Alternatives: mark the tests
slow or raise a ceiling (moves a number for a load effect); change the
source (none of the tracebacks seen reach it). Why: the reds seen again in
targeted runs were wall-clock ceilings (TEST-SLOW-BUDGET: git and
PowerShell children at 1.57 to 4.09 s against 1.50 s) and the frame time
(8.53 and 10.78 ms against 8 ms); the set of red tests changed from run to
run, with and without tests/test_watch_node.py; the same six files then
passed 99 of 99 in 23 s and the frame test passed at 5.55 ms. This reads
as machine load. It also covers the round 2 red above. Reverses if: any of
them reds on a quiet machine with only this diff, then a regression row
and a bisect.

Refute round 2/3 of the gate, finding that stands: the gated run reported
tests/test_budgets.py::test_full_tree_frame_cost_and_ram_ceiling as its one
red (13 passed beside it in the timing-rest phase) and marked it green on
main. Decision: no code, ceiling or budget change. Alternatives: raise the
8 ms frame budget or mark the test slow (moves a number; decision 0002
budgets are not this row's); change the source (nothing to change: the test
runs server/al/theorycraft/progression.py and web/panels/tree.js, and this
diff touches neither, nor anything they load). Why: 13 targeted runs on this
tree with the whole diff in place were all green (whole frame 4.85 to
6.01 ms, zoomed 0.75 to 1.21 ms, page heap 2.1 MB, core peak 4.7 MB); it is
a wall-clock median that has reddened the same way on unrelated diffs
(decision 0086, note 2026-12-18). Its green on main is one sample, not
evidence of a cause. Not run on main from this lane. Reverses if: it reds on
a quiet machine with only this diff, then a regression row and a bisect.

## Amendment 2026-12-23 (UPG-CI-PYTHON-LINE-EOL)

Decision: the 'python-eol' source (tools/watch_sources/python_eol.py) reads
one exact URL once per 24 h while web data is on and HALT is absent:
https://raw.githubusercontent.com/python/devguide/main/include/release-cycle.json.
It looks up the branch named by config/release_toolchain.json and files
PYTHON-EOL-<major>-<minor> (BLOCKED: session) once, when that branch ends
within 180 days or has ended. A year-month end date is read as the first day
of that month. A missing branch or an unreadable date fails the run with the
cause "shape". It never edits a workflow or that JSON. watch_gate's
EXACT_FILE_URLS gains this one URL; every other raw or file host URL stays
refused. watch.yml does not run the source. Alternatives: the rendered
devguide page (HTML, more to break); a third-party end-of-life API (not the
publisher); folding it into the 'cpython' source (that one follows the
embeddable runtime pin, a different branch); a date typed into the tree (it
goes stale unseen). Why: 180 days leaves room for a toolchain move and a
release on it, and the file is release metadata, not game data.

Deviation: the row asks for the address to be verified when built. The build
lane had no network read (WebFetch was not granted), so the address and the
field names (branch key, "end_of_life") are from knowledge of the file, NOT
checked live. Alternative: leave the row unbuilt. Why: a wrong address or
shape cannot misfile; it fails the run with the cause "status" or "shape" and
a tick line naming it. The first tick with web data on is the check; a
session reads the 'python-eol' record of ops/runtime/watch/state.json then
and corrects the URL here, in the source and in the gate if it failed.

Reverses if: the first live read fails on the address or shape, the devguide
moves the file or publishes it on python.org, an owner asks tools not to read
it, or the workflows stop building on a named branch.
