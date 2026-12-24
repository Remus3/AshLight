# 0106 - Worn gear gap on the Build card (TC-WORN-GAP)

Date: 2026-12-02. Source: ROADMAP row TC-WORN-GAP (research 0071 section
5, gap 3). Builds on decisions 0004 (PoB computes), 0024 (blend, 1 percent
sidegrade band), 0028 (R7 ceilings, TC-CALC-IDLE), 0029 (game_idle), 0052
(worn gear), 0056 (plug seam) and 0103 (run window of an unrequested calc
run). Row: TC-WORN-GAP. Decided by the build lane (adjudicated in-lane).

## Decision

1. What is measured. For each gear slot where the current character has a
   worn item filed (decision 0052) and the active build plans an item, the
   worn item's text (worngear.item_text) is swapped into that slot through
   the calc, the same swap an item check makes (delta.item_delta). The
   DPS and EHP percent changes and their 0024 blend are PoB's numbers;
   nothing is recomputed. A swap PoB marks unusable or that fails is left
   out; a failing base calc fails the read.
2. Ranking. Slots whose blend is behind the plan by more than the 1
   percent band, worst first (model.SLOTS order breaks ties), at most 3.
3. Words. Row 1 'Biggest gap: <slot>, about <figures> behind the plan',
   rows 2 and 3 'Then: <slot>, about <figures> behind'; figures are
   '<n> percent DPS / <m> percent EHP' or one of the two, whole numbers, a
   0 left out. A capped read keeps its last row for 'Partial: Path of
   Building stopped early, so more gaps may exist.' Copy sheet
   docs/design/copy/worngap.md. The rows are silent (no live region).
4. Where. The Build card's main page only, under the source line
   (web/panels/build.js, #build-gap), from the snapshot's small
   "worn_gap" view. Play region I is not used (it needs a decision 0092
   amendment first, as the row says).
5. When (ZERO-CLICK). A plug tick (server/al/plug/worngap.py) keys the
   read by sha256 of the build XML, the worn pairs, the 10-level band
   (kindler.level_band) and the PoB pin, so a worn item, build or band
   change starts a new read and nothing else does. The read runs on its
   own daemon worker, at most delta.MAX_PROBES calls and 12 s (R7 warm
   press ceiling), never within 30 s of a press (the TC-CALC-IDLE hold),
   never while game_idle is true; a press cancels it before its next call
   and it is retried after the hold. Final reads are cached in memory (8
   keys); partial and failed reads are never cached and are not retried
   until the key changes.
6. Calc window (deviation from the row's literal "on the calc worker").
   The read uses the calc only while it is already up and never starts
   the process (decision 0103 item 1's window), and a TC-CALC-IDLE reap
   ends it before its next call. It runs on its own worker beside the
   press worker, as the rotation read does (decision 0100), not on the
   press's LastEval worker, so a press never queues behind it. With the
   calc off nothing shows, not even a cached read.

## Alternatives

- Start the calc for the read (as the rotation read does). Rejected: an
  unrequested luajit start costs memory and about 1.5 s of CPU in play;
  0103 already ruled that an unrequested calc run waits for a calc that is
  up. The calc is up after any press or rotation read, so the line shows
  in normal play.
- Run on the LastEval stage worker. Rejected: a gap read would delay the
  next press's PoB stages; a press cancelling its own worker's job is
  simpler with a separate worker, as rotread shows.
- One line only. Rejected: the row asks for up to 3 ranked slots.

## Reverses if

The rows mislead in play (a worn item PoB scores oddly), the Build card's
measured slack breaks with three rows, players want the line before any
calc start (then start the calc, as the rotation read does), Play region I
gets a decision 0092 amendment for it, or decision 0103's run window is
withdrawn.

## Amendment 2026-12-24 (ITEM-JUDGE, wave 83 ruling 2)

The pairs follow the item check's rule for a planned item
(`evaluate.plan_item`): none while the build is planned more than 5 levels
above the character, and none for a planned item whose level requirement
the character has not reached. Flask and charm slots are left out, since
DPS and EHP do not move for them. The rows are then silent as before.
Reverses if: decision 0024's amendment of this date does.
