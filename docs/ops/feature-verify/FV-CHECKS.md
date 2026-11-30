# FV-CHECKS: Checks, security and diagnostics, verified end to end

Row: FV-CHECKS (FEATURE-VERIFY, operator order 2026-11-29, decision 0102).
Run: 2026-11-29, build lane, on the demo instance (decision 0049); no
operator act.

Result: every feature PASS. No FIX-FV-CHECKS-<n> row was filed.

## Deviation from the row

The row's brief (docs/plan/briefs/FV-CHECKS.md) and decision 0102 were not
in the tree this lane ran on (base 09a3e383). Adjudicated in the lane:
the feature list below is taken from the settled entries of CLAUDE.md
that own the Checks card, the security surface and the diagnostics
records (decisions 0040, 0041, 0042, 0049, 0051, 0054, 0061, 0067, 0071,
RUN-DURABLE-STORES, REL-UPDATE-CHECKS, LOOP-DEV-CHECKS, RUN-VERDICTS-UI,
NO-DISCOVERY). Alternatives: wait for the brief (refused: the loop never
waits on the operator), or verify only the demo probe (refused: the row
asks for the named test files too). Reverses if: the brief lands and names
a feature not listed here; then that feature is run and added below.
The calc child confinement (TC-CALC-CONFINE-*) is left to the theorycraft
verify row, not this one.

## How it was run

- Area test files (Python):
  `python -m pytest -q tests/test_diag_self.py tests/test_diag_data.py
  tests/test_diag_data_age.py tests/test_diag_dev_notes.py
  tests/test_diag_explain.py tests/test_lang_guard.py tests/test_report.py
  tests/test_report_route.py tests/test_live_verdicts.py tests/test_acl.py
  tests/test_acl_check.py tests/test_hello.py tests/test_api_token_hdr.py
  tests/test_audit_http_harden.py tests/test_http_security.py
  tests/test_http_head.py tests/test_http_robust.py tests/test_http_ceilings.py
  tests/test_security_surface.py tests/test_demo_mode.py
  tests/test_demo_entry.py tests/test_no_discovery.py
  tests/test_durable_stores.py tests/test_durable_store_files.py
  tests/test_ledger_consent.py tests/test_ledger_wire.py
  tests/test_ledger_files.py tests/test_probe.py tests/test_budget_log.py
  tests/test_update_checks.py tests/test_metrics.py`
  -> 296 passed, 1 skipped (opt-in live shape), then test_metrics 12 passed.
- Area test files (Electron / page, from app/):
  `node --test test/guards.test.js test/egress.test.js test/hello.test.js
  test/pages.test.js test/crashguard.test.js` -> 45 passed;
  `node --test test/verdicts.test.js test/checks.test.js` -> 26 passed.
- Demo-instance probe: `python -m pytest -q tests/test_fv_checks_demo.py`
  starts one real `python -m server.al --demo tests/fixtures/demo --port 0`
  in a tmp sidecar and probes it over loopback -> 9 passed.

## Features

- Checks card rows (DIAG-SELF, decision 0040): PASS. Snapshot
  diag.checks rows unique, status in the fixed set, failed count matches,
  no path or token in a row (demo probe; test_diag_self, test_diag_explain).
- Data age and data checks rows (decision 0040, RUN-DATAAGE): PASS
  (test_diag_data, test_diag_data_age).
- Developer notes: loop tick age and Electron end of life
  (LOOP-DEV-CHECKS): PASS (test_diag_dev_notes).
- Language guard notice (LANG-GUARD, decision 0040): PASS (test_lang_guard).
- Report built on the click, allow-list and redaction (decisions 0040,
  0067): PASS. GET /api/report on the demo core holds no token, scratch
  path or character name (demo probe; test_report, test_report_route).
- Tried in game verdicts (RUN-VERDICTS-UI): PASS. GET lists the fixed
  checks; a non-ASCII note and a refused verdict without a note are 400; a
  good verdict lands in the demo scratch runtime only (demo probe;
  test_live_verdicts, app verdicts.test.js, checks.test.js).
- Token gate, header only on /api (API-TOKEN-HDR, AUDIT-HTTP-HARDEN): PASS.
  Missing, wrong and ?token= on /api are 401 (demo probe;
  test_api_token_hdr, test_audit_http_harden).
- Host, Origin and cross-site checks (SEC-CROSS-SITE): PASS. Bad Host 400,
  foreign Origin 403, Sec-Fetch-Site cross-site 403 (demo probe;
  test_http_security, test_security_surface).
- HEAD on /api is 405 with Allow: GET (AUDIT-46-P3 P3-8): PASS (demo probe;
  test_http_head).
- CSP and nosniff on the dashboard: PASS (demo probe; test_http_security).
- HTTP ceilings and robustness (stream cap, idle timeouts, backlog): PASS
  (test_http_ceilings, test_http_robust).
- Core hello (decision 0054): PASS. A good client proof gets the server
  proof bound to the port; a wrong proof and the bare token are 401;
  hello.verify() succeeds (demo probe; test_hello, app hello.test.js).
- Electron shell guards, egress lock and app scheme (decision 0061): PASS
  (app guards, egress, pages, crashguard tests).
- Private runtime files and ACL Checks note (decision 0051): PASS
  (test_acl, test_acl_check).
- Demo mode isolation (decision 0049): PASS (test_demo_mode,
  test_demo_entry; the probe ran on it without touching the live runtime).
- No discovery outside the real entry point (NO-DISCOVERY): PASS
  (test_no_discovery).
- Durable stores, restore note and unsaved row (RUN-DURABLE-STORES): PASS
  (test_durable_stores, test_durable_store_files).
- Parse ledger consent, wire and files (decision 0071): PASS
  (test_ledger_consent, test_ledger_wire, test_ledger_files).
- Observability: /api/debug counters (decision 0067): PASS. Token-gated,
  401s counted under http.unauthorized, no token or path (demo probe;
  test_metrics); probe command (test_probe); budget log (test_budget_log).
- Install checks rows (REL-UPDATE-CHECKS): PASS (test_update_checks).

## Fix rows filed

None.
