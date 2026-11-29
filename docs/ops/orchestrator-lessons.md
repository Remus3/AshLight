# Orchestrator lessons and standing wave follow-ups

Moved out of AL-NEXT-SESSION.txt by MAIN W48 item AL-2 (Order Nc2607a,
2026-11-29) so the hand-off keeps only continuity. These are standing
lessons, not next actions. The hand-off keeps one pointer line to this file.
The full older text stays in the session archive blocks each item names.

## Orchestrator lessons (sessions 18 and 19)

Full text: archive blocks "SESSION 18 /done" and "SESSION 19 /done".

- Dispatch the next step right after each child report.
- Builders and verifiers also run tests/test_test_layout.py.
- A fresh integrator per merge batch.
- Keep a progress heartbeat (FLEET item 12).
- Read every sha back from git, never from a child's report.
- A red batch suite is reverted and deferred, never fixed forward.
- Use the exact docs/design/reviews.log line format.
- "needs <path>" = a packages.json patch plus a fix round (ruling A).
- An element-cap red is fixed, never the cap moved (KINDLER-UI-TABS).
- Review folds file new rows already tagged "BLOCKED: session wave <n>"
  (06 line 39); an untagged fold row is what kept HALT in wave 6.

## Session 23 finding: shared count tests

Builders edited tests/test_security_surface.py route counts and Checks row
order tests outside their files, and git merged identical count edits
silently wrong. Fixes (W48): the route-table counts are derived from the
served routes (AL-4, test_route_table_matches_http_py), and
`python tools/wave_stats.py scope <ID> <base>..<tip>` refuses a package that
touches a shared test registry it does not own (AL-7, 08 section 4).

## Wave record lines (W48 AL-5, AL-6)

- The wave pointer line names package and sync merges apart:
  `python tools/wave_stats.py merges <wave base>..main` prints
  `merges: package <p>, sync <s>`.
- After each wave the orchestrator sums its sub-agent transcripts:
  `python tools/wave_stats.py tokens <session transcript dir>/subagents`
  prints `tokens: output <o>, cache <c>, total <t> (<n> transcripts)`,
  appended to the wave record (the wave's hand-off line).

## Standing wave follow-up lists (still open)

Each list's full text is in the archive block it names.

- WAVE 4-5 NOTES: archive block "SESSION 43 /done" of AL-2026-11-28.txt
  (DPC-2, TCK-1, TCK-2 templates in design 0001 section 9; test_p5_5
  midnight flake; PGR-1..3 pager button cues; TD9B-1, TD9B-3 text-spacing
  setter, region G h2s, footer overflow; notice kinds 2 and 7; test_ux_review
  test-to-test import).
- Design findings left OPEN (waves 7 and earlier): archive block "SESSION
  31 /done" of AL-2026-11-27.txt (BAR-1/2, PC-1/2, BL-4, N14-5, DPC-2, F1,
  PH-1..3, TVC-1..3, DS-1/2/4, KC-1/2, CTX-1..6, IC-1..4, STRIP-1/2).
- WAVE-10 NOTES and DESIGN FINDINGS OPEN: archive block "SESSION 31 /done"
  of AL-2026-11-27.txt (GLANCE-PENDING-OUT skip, test_floor_static_cache
  importlib load, TWB-1/2, LO-1..LO-4, DA-1/2, OCF-1/2, SU-1/2, SRW-1..3,
  OLD-1..4, FMT-1/2, ZR-1, TWR-1..3, TCS-2).
- WAVE-11 TO WAVE-14 FOLLOW-UPS and DESIGN FINDINGS OPEN: archive block
  "SESSION 32 /done" of AL-2026-11-27.txt (W14 RUN-BUDGET-LOG-CORE accessor,
  REL-INSTALL-CMD zip size, TDF-1..3; W13 DATA-SNAP-AT-START FIX text,
  TEST-STATE-TEXT-3/4, RUN-BUILD-STAMP-UI, TC-UPGRADE-PER-SLOT,
  TC-CALC-CONFINE-PROC, TST3-1, BS-1/2, TUP-1/2; W12 DATA-GUIDE-MERGE Cruel
  default, DEP-10, REL-INSTALL-SHELL, TEST-WEB-ASSEMBLE,
  TC-WEIGHTS-DELTA-STORE reset, README overlay wording, F159-1..3; W11
  PLAY-LEGACY-OUT-2 shims, TEST-CAPTURE-HELPER, REL-INSTALL-PAYLOAD, DEP-16,
  DATA-PROVENANCE, TSM2-1/2, TCO-1..4, PLO2-1/2/4/5/6, CH-1..4, PNF-1).
- WAVE-15/16/17 FOLLOW-UPS and OPEN FINDINGS: archive block "SESSION 48
  /done" of AL-2026-11-29.txt (nits CP-3, PN6-1, TD23-E; GATE-HOLD load-flake
  list; W17 SC-1, SC-3, OVL-1, OVL-2, BG-9, BG-10; W16 LW-1..LW-3, KW-7,
  CB-4..CB-6; W15 EXPECTED_STALE, TF-1, RL-1..RL-3, TST4-1, TC-WORN-KEY).
- WAVE-23 AND WAVE-24 FOLLOW-UPS: archive block "SESSION 43 /done" of
  AL-2026-11-28.txt (W24 DATA-CONTACT-UI D-1..D-3, TC-WEIGHTS-DELTA-EXPORT
  D-1, RUN-HISTORY-UNDO Escape, PLAY-PAGER-SCALE-24 sizes,
  OVL-APP-SCHEME-STRICT capture.mjs file://, RUN-BUDGET-TESTS-LIVE B10,
  TEST-SUITE-T0, DATA-PRICE-TYPES-FILE fallback; W23 PLAY-TD-21A old wording,
  REL-UPDATE-CHECKS copy nits, TEST-SHOTS-RENDER README nits, OVL-KEY-HINT
  D-1, OVL-APP-SCHEME live render, RUN-LIVE1-FIXTURES LIVE1_VERIFIED, AUTO-13
  idle line, Dependabot group titles).

## Hand-off cut (left to the session)

A lane may not edit AL-NEXT-SESSION.txt (decision 0077: the integrator or
the session is its one writer). The next session cuts these hand-off lines
and leaves the single pointer line
`STANDING LESSONS AND WAVE FOLLOW-UPS: docs/ops/orchestrator-lessons.md`:
the "Orchestrator lessons" paragraph of Next action, the SESSION-23 FINDING
line, the OPEN FINDINGS AND WAVE-15/16/17 line, the WAVE-23 AND WAVE-24,
WAVE-11 TO WAVE-14, WAVE-10, waves-7 design findings, review-folds and
WAVE 4-5 bullets. Then `wc -c AL-NEXT-SESSION.txt` must read under 24576.
