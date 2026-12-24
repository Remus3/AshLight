# Copy sheet: wornplan

Templates of the build's plan note under a worn compare:
`server/al/text/wornplan.py` (`PLAN_NOTE`, `UNNAMED`), picked by
`server/al/theorycraft/cardparts/worn.py` (decision 0052). The rules that
bind every template stay in design 0001 section 9
([0001-design-system.md](../0001-design-system.md)). This sheet holds the
templates only; a new or changed template is edited here and in the module
together, in one change. tests/test_tc_worn_baseline.py pins every template
and this list.

One dashboard note, only when the card's verdict is against the item the
player wears and the loaded build plans an item in that slot too. It never
changes the card's word, head or overlay line.

- `Against your build's plan: an upgrade over its {slot} ({name}).` (upgrade)
- `Against your build's plan: a downgrade from its {slot} ({name}).` (downgrade)
- `Against your build's plan: about the same as its {slot} ({name}).` (sidegrade)
- `Against your build's plan: can't tell how this item compares with its {slot} ({name}).` (unsure)
- `Against your build's plan: you can't use this item yet.` (later)
- `Against your build's plan: your main skill can't use this item.` (unusable)

An item worn since before AshLight kept everything about it
(`server/al/theorycraft/cardparts/wornolder.py`):

- `For firmer answers, check each item you wear again and press "I wear this".` (`OLDER_NOTE`; one dashboard note, on the first such card ever)
- `Both items are compared at the quality they have now.` (`AS_FILED_NOTE`; ends the Path of Building sentence in place of the quality note)

`{name}` is the planned item's name, else its base, cut at 40 characters,
else `an unnamed item`.
