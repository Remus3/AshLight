# FV-UPDATE-INSTALL - install, update and uninstall feature verify (2026-11-29)

Row FV-UPDATE-INSTALL (operator order 2026-11-29, decision 0102), brief
docs/plan/briefs/FV-UPDATE-INSTALL.md. Run by a build lane at HEAD
2029a321, no operator act, nothing sent to the game.

## How it was run

- Named area test files, file-named, outside the suite gate:
  test_installer, test_install_home, test_install_paths,
  test_install_payload, test_install_ps1, test_install_selftest,
  test_install_shell (260 passed); test_updates, test_updater,
  test_update_switch, test_update_checks, test_migrate, test_release_gates,
  test_release_stage (319 passed); test_uninstall (38 passed). Total 617
  passed, 0 failed. Timing and budget files are left to the loop's gated
  suite (decision 0060).
- Demo-instance probe: tests/test_fv_update_install.py lays out a scratch
  installed home (marker 0.4.0, previous 0.3.9, an apply report written by
  the installer's own switch.add_line) whose app/0.4.0/ payload is a copy
  of server/, config/ (never config/local*.json) and boot.py. From that
  payload through boot.py (no AL_HOME: the marker two levels up makes it an
  installed copy) it runs `installer status`, then starts the isolated demo
  core (decision 0049, `--demo tests/fixtures/demo --port 0`), proves it
  with the hello handshake (decision 0054; a wrong token fails), reads the
  Checks report (GET /api/report) and stops the core through its scratch
  stop.request. Result: 4 passed, 1 strict xfail (the FAIL below).

## Scope note (deviation, adjudicated in the lane)

The brief's probe says the status command is "run from its own payload".
Decision: the payload is a copy of the checkout's server/ package, config/
and boot.py run on the system Python, not a release zip on the private
embeddable CPython. Alternatives: build and install a real release zip
(test_release_stage's round trip already does that when the pinned
runtimes are cached, and its tests pass), or run status from the checkout
with AL_HOME (does not exercise the payload's own marker lookup). Why: the
copy exercises the same boot.py and marker-above-payload path with no
download and no runtime cache. Reverses if: the release payload gains a
file the status command or the core needs that the copy lacks.

## Features

Each line: feature, verdict, evidence.

- install.ps1 per-user home: PASS (test_install_ps1 verify and hand-over,
  AL_INSTALL_DIR / -InstallDir, game-folder home refused, zip and CPython
  pin checks before extract; test_install_paths default home under
  LOCALAPPDATA; test_installer clean install layout)
- pinned runtimes: PASS (test_install_payload runtime fetch to listed hosts
  only with the installer agent, wrong hash places nothing, size cap;
  test_installer missing runtime installs no marker; test_install_shell
  electron.exe verified without the pin tool)
- self-test: PASS (test_install_selftest; test_installer marker only after
  a passing self-test, failed self-test leaves no marker; test_updater
  self-test on the new pin's interpreter, client stage)
- release check: PASS (test_updates daily read only with web data on and
  the wording acknowledged, retry 1 h / 4 h / daily; test_update_switch
  next_at far ahead is due). Note: the 6 h cadence of decision 0102 item 5
  is the open row REL-UPDATE-CHECK-6H, not built yet, so not a fail here.
- stage: PASS (test_updater staged file fields, size / sha256 / digest
  mismatch stages nothing, rerun changes nothing, skip list; test_release_stage
  for the release-side stage)
- hold: PASS (test_updater hold 2 h after published_at, skewed clock still
  holds; test_update_switch due apply waits 1 h after staged_at, younger
  than apply_after not applied)
- apply: PASS (test_update_switch due apply switches marker and shell
  entries, foreign payload refused; test_updates due staged version
  applies while idle once per version, a real press holds it;
  test_update_checks idle apply from the installer's own staged file)
- confirm: PASS (test_update_switch confirm needs the active version's own
  answer and the client heartbeat, a failed shell move keeps previous)
- rollback: PASS (test_update_switch never-confirmed version rolled back at
  the third start, early-crash client rolled back, rollback by hand, never
  while a core runs; test_update_checks rollback row with its fix)
- withdrawn release: PASS (test_update_switch withdrawn release dropped even
  when due or on Update now, only an older stable answer of this repository
  withdraws, reads the cache and sends nothing)
- Update now: PASS (test_updates POST /api/update-now token and host checks,
  a staging run writes apply_now.request, click-only waits for it;
  test_update_switch apply without --if-due)
- migrate: PASS (test_migrate copy only, checkout byte for byte, CLI with
  --force and --dry-run)
- uninstall: PASS (test_uninstall, purge to the Recycle Bin, checkout keeps
  dev history folders; test_install_shell uninstall script in the home root)
- installed copy status command reads version and previous: PASS
  (test_fv_update_install test_status_from_payload_reads_version_and_previous)
- installed copy status command reads the last update result: FAIL -
  status.py prints no last update line -> FIX-FV-UPDATE-INSTALL-1
  (test_status_from_payload_reads_the_last_update_result, strict xfail)
- demo core from the payload: hello proven, Checks shows the Installed copy
  row with version, previous and the last update: PASS
  (test_demo_from_payload_proves_hello_and_shows_installed_copy_row)

## Fix rows filed

- FIX-FV-UPDATE-INSTALL-1: docs/roadmap/new/FIX-FV-UPDATE-INSTALL-1.md.
