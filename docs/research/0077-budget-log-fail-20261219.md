# 0077 Budget log FAIL: 1034 B10 and 9 B12 breaches (BUDGET-LOG-B10-B12)

Date: 2026-12-19. Question: why does `python -m server.al.budgetlog check`
on the checkout's log print FAIL with 1043 breaches, and does decision
0002's "B10 or B12 breach persistently" clause apply?

## Sources and limits

- S1: the ROADMAP row BUDGET-LOG-B10-B12 and the re-check line of row
  RUN-OVL-BUDGET-CLOSE (read 2026-12-19): every log figure below is theirs.
  This lane could not open the live log, so it did not repeat the tally.
- S2: the code: app/metrics.js, app/main.js, app/client/window.js,
  server/al/budgetlog.py, server/al/plug/budget.py, server/al/paths.py.
- S3: research 0048, addendum 2026-11-22 (the calibration log).
- S4: docs/ops/cutover-record-2026-11-29.md and the hand-off archive line
  DEV-PORT in AL-2026-12-11.txt.
- S5: git history of config/electron_pin.json's bumps (45.4.1 on
  2026-11-24, 45.5.0 on 2026-11-30).
- S6 (read 2026-12-20, B12 only): the live budget log, overlay log and
  runtime files of the checkout, tests/test_overlay_smoke.py and
  app/client/home.js. The smoke's overlay-alone run moves only the sidecar
  (logs), not the runtime folder, so its client resolves to the checkout's
  ops/runtime. On 2026-11-30 that folder's hotkeys.json (00:03:03) holds the
  smoke's own test keys, overlay-state.json is from 00:03:03, and
  client-exit.json reads a normal quit at 00:03:17, the smoke's 14 s limit;
  the smoke's state file reads green at 00:03:32. The live overlay log has no
  client start near 00:03 on any of the three nights. The loop's daily jobs
  ran at 00:03 to 00:05 on all three.

Each verdict says PROVEN (follows from the figures and the code) or
INFERRED (fits them; no record shows it directly).

## B10: 1034 breaches, a real cost in one day's rows

Figures (S1): 517 rows of 2026-11-27, game_idle and calc_on, working set
218 to 224 MB (limit 200), private 136 to 141 MB (limit 120), no
companion_open tag.

- Not a missing tag (PROVEN). B10 has three limits. 517 rows with two
  breaches each are exactly 1034, so the process count never passed 2. A
  companion window has its own renderer and session, and all 400
  companion-open rows of S3 hold 3 processes. The tag is also set for a
  hidden or minimised window: metrics.js asks only whether the window exists,
  and window.js drops its reference only on "closed".
- Not a repeated sample (PROVEN). One sample reaches at most three rows
  (CLIENT_FRESH_S 150 s, one row a minute), so 517 rows are at least 173
  samples.
- Not the calc (PROVEN). The client figures hold only Electron's own
  processes; luajit is a separate field.
- Real (PROVEN): about 31 to 36 MB over the S3 working-set median (187.6)
  and 30 to 35 MB over the private median (106.3), for about 8.6 hours of
  rows. Private bytes rose as much as the working set, so it is memory the
  client held, not shared pages counted twice.
- Not the Electron pin alone (INFERRED): 45.4.1 was pinned from 2026-11-24
  to 2026-11-30, and the client rows of 2026-11-28 to 30 do not breach B10.
- Which process grew, and after what: UNKNOWN. A row held only the client's
  sum. Memory kept after a companion window closes is one candidate, but S3
  has rows near 192 MB after a seven-hour companion session, so it is not
  shown.

Verdict: a real cost, not explained. Regression row filed:
B10-CLIENT-GROWTH. Rows now carry the browser's and the renderer's working
set and private bytes, so a next breach names the process. The budget stays.

## B12: 9 breaches, 3 samples counted three times

Figures (S1): 3 client samples, each in 3 rows, overlay 0.23 to 0.47 percent
(limit 0.2), game_idle, overlay hidden, 2026-11-28 to 30.

- Repeated (PROVEN): 6 of the 9 are the same sample read again. The core
  takes a sample for up to 150 s; a client that stops writing leaves its last
  file behind for up to three rows. So the client stopped after each of the
  three samples. The three samples were taken at 00:03:04, 00:03:02 and
  00:03:03 local on 2026-11-28, 11-29 and 11-30, the same minute each night.
  That matches the daily live overlay smoke (a short-lived client, 29.5 s on
  11-30), not restarts from the cut-over or self-updates (the cut-over was
  11-29). The smoke's client does write into the live runtime folder (S6:
  PROVEN for 11-30). INFERRED for 11-28 and 11-29: no smoke record is left
  for those days, because the smoke's state file keeps only its last run.
- The 3 samples (INFERRED): Electron's CPU percent covers the time since the
  previous read. noteState() writes at once when the overlay hides or shows,
  so that sample may cover a second or two and reads high; a full minute of
  the hidden overlay reads 0.000 (S3 median and p95). Both transients of S3
  were at an overlay hide too. The old file did not say how long its window
  was, so this cannot be shown for these three. The smoke's short window
  also explains the high percent.

Verdict: a sampling fault. The likely cause (INFERRED) is the daily smoke's
short-lived client, not a lasting overlay cost. Fixed:

- check() judges a client sample once for B10 to B12, in its first row. On
  the same log B12 would go from 9 breaches to 3.
- overlay-state.json carries cpu_window_s, and the core leaves out an overlay
  CPU percent measured over less than 30 s. A lasting cost still shows in the
  next full-minute sample.

## No row since 2026-11-30: the log moved

- The core writes a row a minute even with no client, so a log with no new
  row means the checkout's core was not running (PROVEN from the code, unless
  every write failed).
- The cut-over of 2026-11-29 gave port 8960 and the shortcuts to the
  installed copy and made the checkout a dev core on 8961 (S4). An installed
  core writes to its own home's logs folder (paths.sidecar_dir), which the
  checkout's check never reads.

Verdict: the sampler is not broken; daily use moved to the other log. The
check now prints the newest row's time, so a stopped log is visible. Row
RUN-OVL-BUDGET-CLOSE reads the checkout's log and waits for normal play, so it
cannot close that way; row OVL-BUDGET-INSTALLED-LOG filed.

## tests/test_budgets.py on this diff

Three runs of the file on 2026-12-19: red, red, green (9 passed). The one
red was test_full_tree_frame_cost_and_ram_ceiling (limit 8 ms): 11.12, 8.72
and 7.04 ms, and 7.67 ms when run by itself. This change touches nothing that
test measures, and decisions 0055 and 0086 record the same red under load.
Machine load was not measured here. All four readings are above the 4.6 ms of
2026-12-12, so a red on a quiet machine needs the bisect the hand-off names.

## Decision 0002

The reverse clause "B10 or B12 breach persistently" is not met for B12. For
B10 it is open: one day of rows, with none after it. Budgets unchanged. The
old rows stay in the log, so the check keeps printing FAIL for at most 1034
B10 and 3 B12 breaches (not re-run on the live log here) until those rows are trimmed or the log is replaced; they
are not filtered out.
