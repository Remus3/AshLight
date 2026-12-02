# Copy sheet: swapreqs

Template for the swap requirement note (TC-SWAP-REQS, research 0071
section 5 gap 2): `server/al/text/swapreqs.py` (`note` and SHORT_TEXT),
used by the item check card part
server/al/theorycraft/cardparts/swapreqs.py. The rules that bind every
template (one event, one sentence; missing fields read honestly; line
limits; plurals; an exact-output test per template) stay in design 0001
section 9 ([0001-design-system.md](../0001-design-system.md)). This sheet
and server/al/text/swapreqs.py are edited in both places together, in one
change: tests/test_tc_swap_reqs.py pins every sentence below word for
word.

## Template

A dashboard note of the item check card (at most 20 words, design 0001
section 8 rule 1; the card keeps at most cardparts NOTES_MAX (4) notes);
it never reaches the 3-line overlay card.

- Short after the swap (SHORT_TEXT): `Path of Building says this item in
  <slot> leaves you <n> <Attribute> short.` The source leads, since the
  figure is Path of Building's estimate for the build. With the longest
  slot name (Weapon 2 Swap) and three attributes it is 19 words. Two
  attributes read
  `<n> Strength and <n> Dexterity`, three read `<n> Strength, <n>
  Dexterity and <n> Intelligence`, biggest shortfall first. The numbers
  are Path of Building's own requirement minus its attribute after the
  swap (at most 1 decimal); the attribute names are the words
  theorycraft/health.py uses. The note shows only when the swap makes a
  shortfall new or bigger, so a standing shortfall the Build card already
  names is not repeated on every item.
