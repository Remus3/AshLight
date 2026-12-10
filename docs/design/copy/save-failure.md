# Copy sheet: save-failure

The one sentence every dashboard card shows when a save did not land
(SAVE-FAIL-WORDS). It is shared by every `web/` card, so it has no text
module of its own. The rules that bind every string stay in design 0001
([0001-design-system.md](../0001-design-system.md)); section 8's good / bad
table gives the sentence. tests/test_save_fail_words.py scans every string
literal in `web/**/*.js` that ends "Try again." and reads as a failed save,
and fails on any wording outside the list below.

## The sentence

- `Not saved. Try again.`

A failed save of any kind (a tick box, a pick, a key, a pin, a note, a
verdict, an import, a reset or clear on a card with one save) says exactly
this. No "your choice", "your note", "that didn't save", "AshLight couldn't
save ..." or "Nothing changed." wording: the same failure reads the same on
every card, and the step is the same (try again).

## Where one card holds two saves

Only there the second save names its own verb, so the player can tell which
one failed:

- Not cleared. Try again.
- Not reset. Try again.
- Not dismissed. Try again.

Examples: the web data block (save the league, clear the contact), the run
history card (the keep tick box, the clear), the stat weights card (save,
reset). The feed's dismiss keeps `Not dismissed` because a dismiss is not
read as a save (design 0003, second audit).

## Not covered

Failures that are not a save keep their own words, still ending with the
step: `Not loaded. Try again.`, `Couldn't copy the report. Try again.`,
`The build didn't switch. Try again.`, `Sample card not shown. Try again.`.
An unreachable core says `Can't reach AshLight - is it running?` instead.
Core route refusals keep their own sheet's sentence (playernotes
NOTE_SAVE_FAILED, docs/design/copy/playernotes.md); the card shows the web
sentence. The web data tick in `web/tc.js` keeps its longer form, because it
also says what stays off and how to turn it on: `Web data is still off: the
setting was not saved. Try again, ...` (a literal that does not end in "Try
again.", so the test does not read it).
