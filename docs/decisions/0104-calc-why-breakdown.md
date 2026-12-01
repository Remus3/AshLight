# 0104 - Calc breakdown popover (TC-CALC-WHY)

Date: 2026-12-01. Source: adjudicator ruling 2026-12-01 on the BLOCKED
row TC-CALC-WHY (research 0071 section 5, gap 10). Ruling: reshape and
proceed. Amends decision 0022 (one more read-only bridge command) and
decision 0082 (one more body kind of the shared item info popover). Row:
TC-CALC-WHY.

## Decision

1. Surface. The DPS and EHP figures on the Build card become link-like
   buttons that open decision 0082's one shared item info popover
   (web/iteminfo.js: one open, Escape returns focus, fixed position,
   never resizes a card) with a "breakdown" body kind. No second popover.
2. Bridge. bridge.lua gains one read-only command, calc_why: request
   {"cmd": "calc_why", "stat": "dps" | "ehp"}; any other stat is refused.
   It reads PoB's own breakdown data for the loaded build's main skill:
   the breakdown table PoB fills on its calcs-tab pass
   (build.calcsTab.calcsEnv.player.breakdown, entries such as TotalDPS
   and TotalEHP and the entries they are built from). PoB writes these
   as formatted lines carrying its own label (for example "(base)",
   "(increased/reduced)", "(more/less)"); a line goes into the base,
   increased or more group only by that PoB label, with PoB's own label
   text and number, never recomputed or re-summed. A line PoB does not
   label that way, and a stat PoB did not break down, is left out, never
   guessed. Replies keep the ALB1 prefix (decision 0022). Caps: 3 groups,
   24 rows per group, 80 characters per label, 16 KB per reply, cut at a
   row boundary and marked partial.
3. Lockdown unchanged. The handler only reads; the TC-CALC-CONFINE-LUA
   drops, the job object, Low integrity and the lua_sha256 check stay as
   they are, and support_fit is the precedent for a read-only handler.
4. Run. Click only, on the calc daemon worker, one at a time, one bridge
   call; the R7 ceilings apply (decisions 0024, 0028) and TC-CALC-IDLE's
   hold rules are reused. Cached in memory per build hash (16 keys); a
   build change drops it; a partial is never cached. Calc off says so in
   the popover.
5. Route and words. A token-gated plug route GET /api/calcwhy?stat=dps|ehp
   (decision 0056); its words live in server/al/text/calcwhy.py.
6. Tests: tests/test_tc_calc_why.py (new); tests/test_tc_pob_drift_guard.py
   fails if the pinned PoB stops filling its breakdown table;
   tests/test_iteminfo_ui.py covers the breakdown body.

## Alternatives

- Drop the row. Kept as the fallback if the read cannot stay inside the
  lockdown.
- A separate popover. Rejected: breaks decision 0082's one shared
  popover.
- Inline rows on the Build card. Rejected: breaks the measured card
  slack.
- AshLight's own arithmetic. Rejected: decision 0004, PoB is the only
  calc.

## Why

Players see why PoB gives a figure in PoB's own words and numbers, through
the popover they already know, with one read-only bridge command and no
change to the calc confinement.

## Reverses if

PoB reshapes or drops its breakdown tables, the read needs a lockdown
change, the command breaches R7 live, the shared popover cannot host the
body without a layout regression, players find the grouping misleading,
or the operator rules otherwise.
