"""ACTIVE-BUILD-PICK (decision 0096): the words of the build choice, the
pasted build or a Kindler plan for Play, the item check and Progression.

Copy sheet: docs/design/copy/buildsource.md. The route's refusals
(server/al/plug/buildsource.py) and the Play build line's source words and
its one switch (server/al/playview.py build_view, region B). Row 2 of
region B holds at most 36 characters (playview CAP_BUILD_ROW). Constants
only; stdlib only.
"""

# the route (POST /api/build-source): a refusal is a 400 with one of these
SAVE_FAILED = "AshLight couldn't save your build choice."
# (design review BSC-2: after the page's lead "The build didn't switch. "
# each line stays at 12 words or fewer)
BAD = "That choice isn't available. Pick it again."
NO_CHARACTER = "Play a character first."
NO_RESULT = "Generate this Kindler plan first."
# BUILD-SWITCH-COPY: each refusal also carries one fixed reason word, so a
# page can tell why without reading free text; the word maps to the
# sentence above and nothing else (never a path, a name or free text)
REASONS = {
    "bad": BAD,
    "no_character": NO_CHARACTER,
    "no_result": NO_RESULT,
}

# the Play build line (region B)
KINDLER_NAME = "Kindler: "  # row 1: "Kindler: <tab label>, level N"
SRC_KINDLER = "Kindler plan (generated)"  # row 2 while a Kindler plan is in use
SRC_PASTED = "Pasted build"  # row 2 while the pasted build is, with a plan to switch to
USE_KINDLER = "Use Kindler plan"  # the switch while the pasted build is in use
USE_PASTED = "Use pasted build"  # the switch while a Kindler plan is in use
# row 2 while no pasted build is loaded and the switch takes the paste
# button's place (design review F4: the paste route stays named)
PASTE_TOO = "Or paste a PoB code on Build."

# FIX-FV-KINDLER-1: the player chose a Kindler plan, but it cannot be
# composed yet. The view's "waiting" word names why; the plan applies by
# itself once the missing data lands. WAITING_ROW is region B row 2 (at
# most 36 characters) while web data is on and the fetch is under way;
# WAITING_ROW_OFF is row 2 while the web_data check reads off, so the row
# names the fix (design review P3); WAITING is the one line web/kindler.js
# says after the click (its WAITING table holds the same words, checked by
# test).
WAITING_ROW = {
    "tree": "Kindler plan waits for tree data.",
}
WAITING_ROW_OFF = {
    "tree": "Turn on web data in Settings.",
}
WAITING = {
    # design review: at most 12 words (N6), true whether web data is on
    # (the fetch is under way) or off (the opt-in lives there)
    "tree": "Plan waits for tree data. See Settings, Reading and web data.",
}
