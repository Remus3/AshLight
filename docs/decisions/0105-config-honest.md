# 0105 - DPS with no PoB conditions (TC-CONFIG-HONEST)

Date: 2026-12-02. Source: research 0071 section 5 (gap 1), ROADMAP row
TC-CONFIG-HONEST (filed 2026-11-30). Builds on decision 0100 item 1
(composed copies, rotxml.py) and decision 0004 (PoB is the only calc).
Does not amend decision 0024: the item check and Kindler are unchanged.

## Decision

1. Conditions. A "condition" is a PoB config check box: an Input line of
   the build's active config set named `condition<Name>`
   (rotxml.CONDITION_RE: PoB's own ConfigOptions.lua var prefix for enemy
   conditions such as conditionEnemyShocked and self conditions such as
   conditionFullLife) holding exactly a name and boolean="true".
   rotxml.set_conditions lists them in file order. An exposure name PoB
   lacks (conditionEnemyChaosExposure) stays refused. Buffs (buff...),
   charges and multipliers (multiplier..., numeric inputs) stay as the
   build sets them: they are not check-box conditions, and no own list of
   "inflating" options is written.
2. Copies. rotxml.compose accepts those names with a boolean value and
   writes them as it writes the exposure lines: text edits of the active
   config set only, re-parsed and compared element by element, None on
   any other change, never a guess. One copy has every ticked condition
   set to false (the base); one copy per ticked condition sets only that
   one back to true.
3. Run. theorycraft/confighonest.Reader, its own daemon worker
   ("al-config-honest"), loads the copies through calcwire's existing
   load_read (bridge.lua unchanged): at most 8 loads and 8 s per read; a
   press cancels it before its next call and the plug asks nothing within
   30 s of a press (the TC-CALC-IDLE hold). More than 7 ticked conditions
   give a partial read (labelled, never cached as final). Final reads are
   cached in memory per (build XML sha256, PoB pin), 8 keys. A build with
   no ticked condition loads nothing.
4. Numbers. Only PoB's own DPS output is kept (calcwire.DPS_KEYS, first
   present wins: the figure the item check uses). The two conditions whose
   copy has the highest PoB DPS above the base are named, with decision
   0024's percent change; one that adds nothing is left out.
5. Surface. plug/confighonest.py (decision 0056 seam, tick
   "config_honest", press hook) publishes the snapshot view
   "config_honest" {key, state, rows}; no route. The Build card shows the
   two rows under the "You are level" line (web/panels/build.js, mount
   #build-config, each row one line with its text as the title). Words in
   server/al/text/confighonest.py, copy sheet
   docs/design/copy/confighonest.md. Nothing shows with the calc off,
   while the read runs, after a failed read or with no ticked condition.
6. Zero-click: the tick asks again whenever the active build's XML
   changes: a paste, a build swap, a Kindler plan in use (decision 0096)
   or a level-up that moves the followed spec (decision 0089 rewrites
   activeSpec, so the hash changes).

## Alternatives

- Read PoB's ConfigOptions.lua for the list of condition vars (as
  pobconfig.py does for exposure gates). Rejected for now: the build's own
  Input names are already PoB's var names, and the prefix rule needs no
  pinned file; the calc component is needed for the loads anyway.
- Also clear buffs, charges and multipliers. Rejected: the row names
  conditions, and choosing which numeric inputs "inflate" would be an own
  culprit rule (research 0071 item 12).
- Feed the base DPS into the item check. Rejected by the row until a
  decision amends 0024.
- A separate card or popover. Rejected: two one-line rows on the Build
  card are enough and add no control.

## Why

An inflated PoB config skews every DPS number a player reads. The base
and the two biggest conditions, from PoB's own loads, show how much of the
figure rests on conditions the player ticked, with no own calc and nothing
off the press path.

## Reverses if

PoB renames its condition vars away from the `condition` prefix or moves
config out of Input lines; the loads breach the decision 0024 R7 or 0028
budgets on the real bridge; a press is delayed by the run in play; the two
rows break the Build card's measured slack; players read the base as
advice; or a decision amends 0024 to rank items against the base.
