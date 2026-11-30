# FV-CHECKS: verify Checks, security and diagnostics end to end

Part of the FEATURE-VERIFY set (operator order 2026-11-29: "making sure that
all features are functioning properly"; decision 0102). Lane work, no
operator act, no game input, nothing sent to the game (CLAUDE.md floor).

Features: Checks rows and notes, Tried in game verdicts, copy report (redacted), private runtime ACL, hello proof, token, Host / Origin and CSP checks, budgets, debug counters.

Steps:
1. Run the files `python tools/test_select.py` would name for this area,
   file-named, outside the gate: test_diag_self test_diag_data test_diag_data_age test_diag_dev_notes test_report test_report_route test_live_verdicts test_hello test_http_security test_security_surface test_acl test_budgets (timing files through the suite gate) (calc, live and timing files go
   through `fleet_suite_gate.py run`).
2. Start the isolated demo instance (decision 0049):
   `python -m server.al --demo tests/fixtures/demo`, prove the core with the
   hello handshake, then check: GET /api/report on the demo core holds every Checks row with no path, name or token in it. Stop it.
3. Write docs/ops/feature-verify/FV-CHECKS.md: one line per feature,
   `- <feature>: PASS` or `- <feature>: FAIL <one-line cause> -> <fix row id>`,
   with the date and the HEAD commit.
4. For each FAIL file one fix row with `python tools/roadmap.py new`
   (id FIX-FV-CHECKS-<n>, lane build, its own ACCEPT naming the failing test or
   probe, ZERO-CLICK line) in the same commit. Never weaken a test or move
   a budget to make it pass.

Pass: every feature line reads PASS, or every FAIL names a filed fix row.
