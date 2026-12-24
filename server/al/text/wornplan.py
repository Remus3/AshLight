"""Worn compare text (decision 0052): the note that tells how the checked
item does against the build's planned item, by verdict code. The rule that
picks it: theorycraft/cardparts/worn.py."""

PLAN_NOTE = {
    "upgrade": "Against your build's plan: an upgrade over its {slot} ({name}).",
    "downgrade": "Against your build's plan: a downgrade from its {slot} ({name}).",
    "sidegrade": "Against your build's plan: about the same as its {slot} ({name}).",
    # wave 83 ruling 0.3: the codes that report no trusted comparison
    "unsure": "Against your build's plan: can't tell how this item compares with its {slot} ({name}).",
    "later": "Against your build's plan: you can't use this item yet.",
    "unusable": "Against your build's plan: your main skill can't use this item.",
}
UNNAMED = "an unnamed item"

# theorycraft/cardparts/wornolder.py: the worn item was saved by an older
# version, which did not keep its corrupted state, granted skill or sockets
OLDER_NOTE = "For firmer answers, check each item you wear again and press \"I wear this\"."
AS_FILED_NOTE = "Neither item's quality is raised for this comparison."
