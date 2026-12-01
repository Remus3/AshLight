# 0103 - Support ranking: run window and scope (TC-SUPPORT-RANK)

Date: 2026-12-01. Source: adjudicator ruling 2026-12-01 on the BLOCKED
row TC-SUPPORT-RANK (research 0071 section 5, gap 7). Ruling: reshape and
proceed. Clarifies decision 0081's no-optimiser line. Builds on decisions
0024 (blend, sidegrade band), 0028 (R7 calc ceilings), 0029 (game_idle),
TC-CALC-IDLE (decision 0028 amendment 2026-11-22) and KINDLER-SUPPORT-FIT
(decision 0081). Row: TC-SUPPORT-RANK.

## Decision

1. Run window. One run per build hash, started by the build load on the
   calc daemon worker, and only while the calc is already up. The run
   never starts, restarts or holds the calc (it does not stamp the press
   hold of TC-CALC-IDLE). Nothing runs while game_idle is true (decision
   0029). The run ends at once if the calc is reaped (TC-CALC-IDLE's
   idle stop). An item-check press cancels the run before its next call.
   A partial result is labelled partial and never cached.
2. Budget. At most delta.MAX_PROBES calls in total (24 today, in
   server/al/theorycraft/delta.py), counting the weakest-support
   ablations and the swap probes together, and at most 20 s wall time,
   inside the R7 ceilings (decisions 0024, 0028).
3. Cache. In memory only, keyed by (build hash, PoB commit, gems snapshot
   sha256).
4. Scope. The build's main skill only. Candidates are the supports that
   KINDLER-SUPPORT-FIT (bridge command support_fit, PoB's own effectList
   against supportList) marks as applying to that skill. The weakest
   current support is the one whose removal loses least under the 0024
   blend. Each probe is a single swap of that weakest support for one
   candidate; no multi-swap, combination or tree search. PoB numbers
   only; a nonsense PoB answer (decision 0032's sanity rule) shows
   nothing.
5. Display. Build card only, top 3, worded "PoB estimate, not advice".
   Calc off shows nothing. No overlay line, no Play region I holder, no
   hotkey and no new route.
6. Decision 0081 clarified: its no-optimiser line bars AshLight's own
   scoring or search. A bounded, PoB-scored set of single-swap probes,
   like Kindler ranking and the per-mod weights (decision 0024), is
   outside it.

## Alternatives

- Keep the row's game_idle run window. Rejected: TC-CALC-IDLE stops the
  calc at once while the game is idle (decision 0029 flag), so the run
  would either never happen or have to hold the calc.
- A click-only "Rank supports" button. Kept as the fallback if the
  automatic run is felt in play.
- Drop the row. Rejected: the gap is real and the bridge already answers
  support fit.
- A multi-swap or combination search. Rejected: that is AshLight's own
  optimiser, which decision 0081 bars.

## Why

It gives the player PoB's own measured answer to "which support would
help this skill most" with no new process, route or calc start, inside
the existing calc budget, and it never competes with a press or keeps the
calc alive past TC-CALC-IDLE's rules.

## Reverses if

A press is delayed by the run, the run breaches R7 on the real bridge or
is felt in play, PoB changes how effectList / supportList mark a support
as applying, players read the list as a best build, or the operator wants
click-only or reads decision 0081 as barring any unrequested ranking.
