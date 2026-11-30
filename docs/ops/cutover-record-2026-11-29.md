# Cut-over record 2026-11-29 (REL-CUTOVER-LIVE, REL-RC-LIVE home update)

Operator order in session 52: "self adjudicate and run the crossover
yourself". The `release 0.2.0` phrase was not part of it; nothing was
tagged or published.

## Ruling

Adjudicator 2026-11-29: choice A, run cutover.ps1 as written and then the
documented rc.2 update in this session on the operator's order.
Alternatives: B, install rc.2 directly (skips the cut-over-then-update
proof); C, decline (the order removes the only open reason). Conditions:
the checkout shortcuts go to the Recycle Bin, and the run starts after the
gated suite of a parallel agent. Reverses if: a read-back fails, game_idle
reads false, the order was not typed, or the operator re-imposes the
2026-11-21 "agents never start or stop the app" ruling.

## Steps and read-backs

Logs: `<AL sidecar>\Logs\cutover-20261129.log`,
`cutover-rc2-update-20261129.log`, `cutover-rc2-apply-20261129.log`,
`cutover-rc2-direct-20261129.log`, `cutover-checkout-setup-20261129.log`.

1. game_idle read from the live checkout core's /api/state after the hello
   proof: true. Suite gate free.
2. cutover.ps1 ran from an agent copy, `cutover-run.ps1` in the sidecar
   Scratch cutover folder. It differs in three ways:
   - The two checkout shortcuts were copied to `lnk-backup\` and then sent
     to the Recycle Bin, not unlinked.
   - The game_idle wait and the port write run as .py files, not
     `python -c` strings. PowerShell 5.1 strips embedded quotes from those.
   - The exit code was 0.
   Read back:
   - shortcuts: "recycled" for both, backups present.
   - install 0.2.0-rc.0: "done", zip sha256 ba4f4ce4.
   - migrate: "16 of 16 done", "offered web_data". The home keeps web data
     off.
   - stop.ps1: "core stopped cleanly".
   - config "port": 8961, read back.
   - probe 8960: live, version 0.2.0-rc.0, mode installed.
   - probe 8961: live, version 0.2.0-rc.2, mode checkout.
3. rc.2 update as the hand-off documented it.
   - `installer update --zip <rc.2 app zip>` from the checkout: "self-test
     passed, staged 0.2.0-rc.2".
   - The home was stopped with its own stop.ps1.
   - `installer apply-staged --home <home>` from the checkout: "switched
     0.2.0-rc.0 to 0.2.0-rc.2" (exit 10). The marker read back rc.2,
     pending_confirm true, start_attempts 1.
   - The home was started through its Start Menu shortcut, which still
     pointed at rc.0.
   - Six seconds after the switch, last-update.json read "rolled back from
     0.2.0-rc.2 to 0.2.0-rc.0 (no health answer after 2 starts)".
     update_skip.json listed rc.2.
4. Root cause: a version mix, not a fault in rc.2.
   - The checkout's switch (REL-CONFIRM-CLIENT) writes start_attempts 1,
     FIRST_START.
   - The home's own 0.2.0-rc.0 launcher ran its own payload's
     `apply-staged --if-due`. That code has MAX_ATTEMPTS 2.
   - So it counted 1 + 1 >= 2 and rolled back on the first real start.
   - Fix: REL-APPLY-OWN-PAYLOAD (decision 0065 amendment 2026-11-29).
     apply-staged refuses to move the marker unless it runs from the
     home's active or previous payload. Tests are in
     tests/test_update_switch.py.
5. rc.2 went onto the home with no re-stage. The home was stopped (rc.0
   stop.ps1), then rc.2's own install.ps1 ran with `-Zip <rc.2 app zip>
   -InstallDir <home> -NoStart`.
   - install.ps1 output: "extract current, config kept, self-test passed,
     marker switched, shell entries read back".
   - SHA256SUMS sha256 read 6aa8ad9e, equal to publish.json.
   - The first try with `-RuntimeDir <sidecar Cache\electron>` stopped
     before any write. That folder lacks the Python zip.
   - The install path reads no skip list, so update_skip.json was left as
     it was. It still lists rc.2 with "no health answer after 2 starts",
     which only stops a re-offer of rc.2.
   - Then the home was started through its Start Menu shortcut.
6. Read back after the confirm:
   - Marker: version 0.2.0-rc.2, previous 0.2.0-rc.0, pending_confirm
     false, start_attempts 0, electron electron-45.4.1.
   - Installer status, from the home's own boot.py: mode installed,
     version 0.2.0-rc.2, previous 0.2.0-rc.0.
   - Checks: "[ok] Installed copy: Version 0.2.0-rc.2, previous 0.2.0-rc.0
     kept. Last update: 0.2.0-rc.2 started fine".
   - Probe 8960: live, build 0.2.0-rc.2+94b2c7dc72a1, mode installed.
   - Probe 8961: live, version 0.2.0-rc.2, mode checkout.
   - Both shortcuts (Start Menu, Desktop) point to
     `<home>\runtime\electron-45.4.1\electron.exe "<home>\app\0.2.0-rc.2\app"
     --client`.
   - client.alive is absent. rc.2 predates 45-client-alive.js
     (REL-CONFIRM-CLIENT came after it), and rc.2 confirms on core health
     alone.
7. Checkout Electron. run.ps1 refused the checkout client because
   electron.exe was 250093056 bytes against the pinned 249978368.
   - Cause: dist was still 45.3.3. The pin moved to 45.4.1 on 2026-11-24
     (a914f1a3), and setup was never re-run because the client was running
     at the time (session 27 note). Nothing in dist was touched.
   - Fix: `scripts\setup.ps1 -NoShortcut -NoSnapshot` with the checkout
     client closed. It printed "npm ci", "cached archive verified",
     "electron 45.4.1: ready" and exit 0.
   - Read back: dist/version 45.4.1, electron.exe 249978368 bytes,
     node_modules/electron 45.4.1.
   - The checkout client was not started (run.ps1 -NoBrowser: core and
     supervisor no-op).

## Open

- REL-RC-LIVE's attestation checks (`gh attestation verify`, `gh release
  verify-asset` on the rc.2 app zip) were not run here.
- Web data in the installed copy is still off; turning it on is operator
  act (3).
- `release 0.2.0` stays the operator's phrase.
