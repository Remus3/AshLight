"""Setup card step text (UX-SETUP-STEP-PLACES, docs/reviews/ux/2026-11-28.md
P1-3).

The step rows of the Play tab's setup card: a step that is not done names
its place, each row at most 52 characters (playcards.CAP_ROW). The rows
are composed by server/al/playcards.py setup_block from the published
hotkeys view and the copy kind; this module only holds the words. State a
(first run) keeps the Play page at most 110 words (design 0001 G5,
tests/test_play_fit.py), so the three rows hold 17 words together.
Templates: docs/design/copy/setup.md, edited in both places together;
tests/test_playcards.py pins every row exactly. Constants only; stdlib only.
"""

# (step, label, done word): a done step reads "<label>: <done word>"
STEPS = (
    ("build", "Build", "loaded"),
    ("prices", "Prices", "on"),
    ("overlay", "Overlay", "on"),
)
# the bound item-check key; a key the row cannot hold takes the paste place
BUILD_KEY = "Build: copy a PoB code, press {key}"
BUILD_PASTE = "Build: paste in Build and items"
# the switch's own label in Settings > Reading and web data (web/index.html)
PRICES_PLACE = "Prices: Settings > Use web data"
# an installed copy is a release build: ninja.RELEASE_POLLING is off
# (decision 0072); trade links are the player's own switch (decision 0017)
PRICES_INSTALLED = "Prices: not in this version"
# the tray item's own label (app/client/tray_menu.js)
OVERLAY_PLACE = "Overlay: tray > Show in-game overlay"
