# Copy sheet: confighonest

Templates of the config-honest family: `server/al/text/confighonest.py`
(`rows`, `condition_words`, `dps_text`, `pct_text` and the constants
beside them), built from `server/al/theorycraft/confighonest.py` `read()`
and `top()` (TC-CONFIG-HONEST, decision 0105). The rules that bind every
template stay in design 0001 section 9
([0001-design-system.md](../0001-design-system.md)). This sheet holds the
templates only; a new or changed template is edited here and in the module
together, in one change. tests/test_tc_config_honest.py
(`test_the_copy_sheet_lists_every_template` and `test_rows`) pins every
template below.

The rows sit on the Build card under the "You are level ..." line: at most
2 rows of at most 52 characters, each one line with its whole text in the
title. Every DPS is a raw Path of Building output with thousands commas
and no decimals; the percent is decision 0024's change of two Path of
Building figures, rounded, written `+N%`, or `under +1%`. A condition is
named from Path of Building's own option name in lower case
(conditionEnemyShocked reads "enemy shocked"). A row too long is clipped
with `...`. Nothing shows while the calc is off, while the read runs,
after a failed read or when the build ticks no condition. Row 2 holds
whole items only: an item that does not fit beside the first is dropped,
never cut; only a lone first item too long for the row is clipped.

## Rows

- `DPS with PoB conditions off: {dps}` (row 1: every condition the build's
  config ticks cleared)
- `DPS with PoB conditions off: {dps} (partial)` (row 1 when Path of
  Building stopped early: the load or time cap, or a press)
- `Biggest DPS gains: {items}` (row 2: the two ticked conditions that add
  the most DPS, larger first, joined with ", ")
- `{name} {pct}` (one item of row 2)
- `No ticked condition adds DPS in PoB.` (row 2 when none adds any)
- `PoB stopped before every condition was read.` (row 2 of a partial read
  with no condition that adds DPS)
- `...` (the clip mark)
