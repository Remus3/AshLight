# FV-UPDATE-INSTALL: verify install, update and uninstall end to end

Part of the FEATURE-VERIFY set (operator order 2026-11-29: "making sure that
all features are functioning properly"; decision 0102). Lane work, no
operator act, no game input, nothing sent to the game (CLAUDE.md floor).

Features: install.ps1 per-user home, pinned runtimes, self-test, release check, stage, hold, apply, confirm, rollback, withdrawn release, Update now, migrate, uninstall.

Steps:
1. Run the files `python tools/test_select.py` would name for this area,
   file-named, outside the gate: test_installer test_install_home test_install_paths test_install_payload test_install_ps1 test_install_selftest test_install_shell test_updates test_updater test_update_switch test_update_checks test_migrate test_uninstall test_release_gates test_release_stage (calc, live and timing files go
   through `fleet_suite_gate.py run`).
2. Start the isolated demo instance (decision 0049):
   `python -m server.al --demo tests/fixtures/demo`, prove the core with the
   hello handshake, then check: the installed copy's status command (run from its own payload) reads its version, previous version and last update result, and its Checks shows the Installed copy row. Stop it.
3. Write docs/ops/feature-verify/FV-UPDATE-INSTALL.md: one line per feature,
   `- <feature>: PASS` or `- <feature>: FAIL <one-line cause> -> <fix row id>`,
   with the date and the HEAD commit.
4. For each FAIL file one fix row with `python tools/roadmap.py new`
   (id FIX-FV-UPDATE-INSTALL-<n>, lane build, its own ACCEPT naming the failing test or
   probe, ZERO-CLICK line) in the same commit. Never weaken a test or move
   a budget to make it pass.

Pass: every feature line reads PASS, or every FAIL names a filed fix row.
