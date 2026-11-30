# FEATURE-VERIFY close-out

Row FEATURE-VERIFY-CLOSE (decision 0102, operator order 2026-11-29). The
ten FEATURE-VERIFY records in this folder, folded into one line per area:
the PASS and FAIL counts of the record's feature lines and the fix row ids
it filed. Counts are read from the records (one feature line each, the
verdict after its colon); tests/test_fv_close.py holds this file to them.
Fix row state as read on 2026-11-30 from docs/roadmap/new/ and
docs/roadmap/done/.

## Areas

- FV-LOG-HUD (log tailing, resume and the HUD): PASS 11, FAIL 0, fix rows: none
- FV-OVERLAY (overlay and desktop client): PASS 15, FAIL 0, fix rows: none
- FV-ITEM-PRICE (item check and price card): PASS 10, FAIL 0, fix rows: none
- FV-CALC (optional PoB calc): PASS 18, FAIL 0, fix rows: none
- FV-KINDLER (Kindler build generator): PASS 10, FAIL 1, fix rows: FIX-FV-KINDLER-1 (done 2026-11-30)
- FV-PROGRESSION (Progression and the build view): PASS 7, FAIL 0, fix rows: FIX-FV-PROGRESSION-1 (a noted gap, not a FAIL; closed 2026-11-30 as a duplicate of FIX-FV-KINDLER-1)
- FV-DOWNLOADS (filter and .build downloads): PASS 6, FAIL 0, fix rows: none
- FV-UPDATE-INSTALL (install, update and uninstall): PASS 15, FAIL 1, fix rows: FIX-FV-UPDATE-INSTALL-1 (open)
- FV-DASHBOARD (dashboard tabs): PASS 38, FAIL 1, fix rows: FIX-FV-DASHBOARD-1 (done 2026-11-29)
- FV-CHECKS (Checks, security and diagnostics): PASS 20, FAIL 0, fix rows: none

Total: 150 PASS, 3 FAIL, 4 fix rows filed (3 FAIL rows plus 1 noted gap).

## Fix rows filed

Every fix row a record names is filed as docs/roadmap/new/<ID>.md:

- FIX-FV-KINDLER-1: Use this plan for Play is silent while no passive tree
  export is cached (K11). Done 2026-11-30.
- FIX-FV-PROGRESSION-1: the same defect seen from Progression; closed as a
  duplicate of FIX-FV-KINDLER-1 (ADJ-FV-MERGE).
- FIX-FV-UPDATE-INSTALL-1: `installer status` omits the last update result.
  Open.
- FIX-FV-DASHBOARD-1: the snapshot's open act split keeps counting while
  the game is idle (R2). Done 2026-11-29.

## Notes

- This close-out reads the records, not the ROADMAP.md row boxes, which
  the loop flips when it merges.
- Scope notes and deviations each record adjudicated (the missing briefs,
  live legs left to the loop gate, demo limits) stay in the record itself.
