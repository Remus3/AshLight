"""ACTIVE-BUILD-PICK (decision 0096): the words of the build choice, the
pasted build or a Kindler plan for Play, the item check and Progression.

Copy sheet: docs/design/copy/buildsource.md. The route's refusals
(server/al/plug/buildsource.py, server/al/plug/starter.py) and the Play build line's source words and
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
# STARTER-PLAN: the refusals of POST /api/starter-plan
BUSY = "Another plan is being made. Wait a minute."
NOT_OFFERED = "No starter plan fits right now."
# after a login that may be another character (the state's character_doubt)
DOUBT = "Level up once first, so AshLight knows you."
# BUILD-SWITCH-COPY: each refusal also carries one fixed reason word, so a
# page can tell why without reading free text; the word maps to the
# sentence above and nothing else (never a path, a name or free text)
REASONS = {
    "bad": BAD,
    "no_character": NO_CHARACTER,
    "no_result": NO_RESULT,
    "busy": BUSY,
    "doubt": DOUBT,
    "not_offered": NOT_OFFERED,
}

# the Play build line (region B)
KINDLER_NAME = "Kindler: "  # row 1: "Kindler: <tab label>, level N"
SRC_KINDLER = "Kindler plan (generated)"  # the name of a plan with no label
SRC_PASTED = "Pasted build"  # row 2 "Pasted build: <name>" with a plan to switch to
USE_KINDLER = "Use Kindler plan"  # the switch while the pasted build is in use
USE_PASTED = "Use pasted build"  # the switch while a Kindler plan is in use
# row 2 while no pasted build is loaded and the switch takes the paste
# button's place (design review F4: the paste route stays named)
PASTE_TOO = "Or paste a code in Build and items."
# row 2 of a Kindler plan whose class or level does not fit (the paste
# remedy is wrong for a generated plan)
KINDLER_WRONG = "Pick a plan for your class."
KINDLER_OLD = "You are past this plan's level."
# row 2 of a Kindler plan in use with no switch beside it: how it was
# scored. The view's "note" picks the word; "calc_off" and "calc_missing"
# are read from the calc as it is now, never from the old result.
NOTE_ROW = {
    "scored": "In use, scored by Path of Building.",
    "partial": "Scored by PoB, but time ran out.",
    "outdated": "No score. Generate: Build and items.",
    "calc_off": "Kindler plan, not scored: calc off.",
    "calc_missing": "Not scored: calc is not installed.",
    "no_score": "Not scored: PoB could not score it.",
    "unscored": "Kindler plan, not scored.",
}

# STARTER-PLAN (wave 83 ruling 8): one click makes a Kindler plan for the
# character's class and puts it in use. The switch and row 2 of region B.
STARTER_USE = "Use a {cls} starter plan"
STARTER_LABEL = "{cls} starter"  # the Kindler tab's name
STARTER_OFFER = "Or paste a code in Build and items."
STARTER_MAKING = "Making your starter plan."  # the calc is off: a moment
STARTER_WAIT = "Making your plan: {s} s of {budget} s."
STARTER_LATE = "Still making it, over a minute now."
STARTER_FAILED = "The plan wasn't made. Try again."
STARTER_TREE = "Starter plan waits for tree data."
STARTER_TREE_OFF = "Turn on web data for a starter plan."
STARTER_FULL = "Close a Kindler tab for a new plan."
# row 2 while the log has not named the character being played
WHO = "Level up once so AshLight knows you."
# ... and, when the log knew somebody before that login, the pin beside it
# (POST /api/character, decision 0038: it holds until the "This is my
# character" toggle on Run, Characters frees it)
PIN = "Pin it"  # short: at 1024 px a name ran out of the region
PIN_ROW = "{name}? Level up, or pin it."
PIN_TITLE = "Stays on {name}, even when you play another. Undo on Run, Characters."
# row 2 when a new plan on the same Kindler tab ended the one in use
REPLACED = "A new plan took your plan's tab."
REPLACED_USING = "Plan replaced. Using {build}."  # beside a build and a button
# row 2 of a Kindler plan after an item check found nothing to compare
# with, until this character's first worn item is filed
WEAR = "Check a worn item, pick I wear this."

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
