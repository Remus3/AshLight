"""Words for a build Path of Building refuses to load
(theorycraft/refused.py): the reason, by its code."""

# ends the item card's "DPS and EHP are not shown because ..."
CARD = {
    "newer": "this build comes from a newer Path of Building than AshLight knows.",
    "other": "Path of Building can't load this build.",
}
# the Build health card, beside the numbers saved in the build
BUILD = {
    "newer": ("This build comes from a newer Path of Building than AshLight knows, "
              "so item checks show no DPS or EHP."),
    "other": ("Path of Building can't load this build, "
              "so item checks show no DPS or EHP."),
}
# the Build card, when the followed tree has no saved numbers
OTHER_TREE = {
    "newer": ("No saved numbers for this tree: the build comes from a newer Path of "
              "Building than AshLight knows."),
    "other": "No saved numbers for this tree: Path of Building can't load this build.",
}
# the DPS / EHP breakdown popover (plug/calcwhy.py)
WHY = {
    "newer": ("This build comes from a newer Path of Building than AshLight knows, "
              "so there is no breakdown."),
    "other": "Path of Building can't load this build, so there is no breakdown.",
}
