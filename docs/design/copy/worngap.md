# Copy sheet: worngap

Templates of the worn gear gap line: `server/al/text/worngap.py` (`rows`,
`figures` and the constants beside them), built from
`server/al/theorycraft/worngap.py` `rank()` (TC-WORN-GAP, decision 0106).
The rules that bind every template stay in design 0001 section 9
([0001-design-system.md](../0001-design-system.md)). This sheet holds the
templates only; a new or changed template is edited here and in the module
together, in one change. tests/test_tc_worn_gap.py
(`test_the_copy_sheet_lists_every_template` and the row tests) pins every
template below.

The rows show on the Build card's main page, under the source line: at most
3 rows, the biggest gap first. Every figure is a Path of Building percent
change of wearing the worn item instead of the planned one, rounded to a
whole number; a figure that rounds to 0 is left out, and a slot with no
figure left gets no row. Only slots behind the plan by more than the 1
percent sidegrade band (decision 0024) get a row. Nothing shows while the
read runs, with the calc off, with no worn item in a planned slot, or with
the worn gear switch off.

## Rows

- `Biggest gap: {slot}, about {figures} behind the plan` (the first row;
  wording fixed by the TC-WORN-GAP row)
- `Then: {slot}, about {figures} behind` (rows 2 and 3, muted; "Then", not
  "Next", so it never reads like the Progression Next up strip)

A row over 84 characters clips only the slot name with `...`; the figures
and "behind" always stay.

## Figures

- `{dps} percent DPS / {ehp} percent EHP` (both behind)
- `{dps} percent DPS` (only DPS behind)
- `{ehp} percent EHP` (only EHP behind)

## State row

- `Partial: Path of Building stopped early, so more gaps may exist.` (a
  read that hit its call or time cap; it takes the last of the 3 rows)

The rows are silent by design (no live region), like the build line: they
change only on a worn item, build or level band change.
