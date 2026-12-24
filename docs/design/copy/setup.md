# Copy sheet: setup

The step rows of the Play tab's setup card (region C, before the
Client.txt opt-in), composed by `setup_block` in server/al/playcards.py
(UX-SETUP-STEP-PLACES, docs/reviews/ux/2026-11-28.md P1-3). The rows
carry no control (the card's one button is the opt-in); a step that is
not done names its place instead (design 0001 section 8 rule 4). Every
row is at most 52 characters (CAP_ROW), and the three rows hold at most
17 words together so state a keeps its 110-word Play total (design 0001
G5; the review's longer wording reached 114). The rows say "optional"
no more: the card's one button is the only required act, and the
`[ ]` glyph rows read as a list to work through when the player wants.
This sheet and the constants in server/al/text/setup.py (re-exported by
server/al/playcards.py as SETUP_*) are edited together, in one change:
tests/test_playcards.py pins every row below word for word.

## Templates

- Build, with the bound item-check key from the published hotkeys view
  (`hotkeys.eval.key`) when the row holds it:
  `Build: copy a PoB code, press {key}` (SETUP_BUILD_KEY). With no key,
  or a key the row cannot hold:
  `Build: paste in Build and items` (SETUP_BUILD_PASTE).
  Done: `Build: loaded`.
- Prices in a checkout, naming the switch's own label in Settings >
  Reading and web data:
  `Prices: Settings > Use web data` (SETUP_PRICES_PLACE). The section
  name is left out on purpose (word budget); the switch label is unique
  in Settings.
  Done: `Prices: on`.
- Prices in an installed copy (the "install" Checks row is present; a
  release build asks poe.ninja for nothing, decision 0072), whatever the
  web data switch says, with the neutral glyph:
  `Prices: not in this version` (SETUP_PRICES_INSTALLED). With trade links
  off as well there is no prices row (decision 0017 amendment 2026-12-24).
- Overlay, off or not running, naming the tray item's own label
  (app/client/tray_menu.js):
  `Overlay: tray > Show in-game overlay` (SETUP_OVERLAY_PLACE).
  Done: `Overlay: on`.
