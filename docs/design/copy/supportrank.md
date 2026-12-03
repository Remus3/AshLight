# Copy sheet: supportrank

Templates for the support swap lines (TC-SUPPORT-RANK, decision 0103):
`server/al/text/supportrank.py` (`rows`, `note`, HEAD_TEXT, ROW_TEXT,
DETAIL_TEXT and PARTIAL_TEXT), published by server/al/plug/supportrank.py
as the snapshot's "support_rank" view and shown by web/panels/build.js in
the Build card's skills and gems list, right after the main skill's gems.
The rules that bind every template stay in design 0001 section 9
([0001-design-system.md](../0001-design-system.md)). This sheet and
server/al/text/supportrank.py are edited in both places together, in one
change: tests/test_tc_support_rank.py pins every sentence below word for
word.

## Templates

Build card rows only; never the overlay, never Play region I. Nothing
shows while the calc is off, after a failed or nonsense PoB answer, or
when no swap was measured. Each row is one pager line (the list clips at
the card width; the row's title holds the whole text).

- Head (HEAD_TEXT): `Swaps: PoB estimate, not advice` (31 characters, so
  the words decision 0103 item 5 requires fit the compact 37-column row).
- Row (ROW_TEXT, at most 3, best first): `Swap <weakest> for <support>:
  <+n%>`, then DETAIL_TEXT ` (DPS <+n%>, EHP <+n%>)` when PoB gave both
  figures. The weakest support is the one whose removal Path of Building
  scores as costing the least; the first figure is the decision 0024
  blend of PoB's DPS and EHP percent changes against the build as it is.
  Each percent has at most 1 decimal and always a sign. The verb and both
  names lead, so the clip at the card edge cuts only the detail.
- Note (PARTIAL_TEXT), only when the run stopped early (a press, an idle
  game, a stopped calc, or the call or time cap), in the muted row style:
  `Partial: <n> of <m> supports checked.`

Gem names are cut to 20 characters with "..." and must be ASCII; a row
with a bad name or no blended figure is left out.
