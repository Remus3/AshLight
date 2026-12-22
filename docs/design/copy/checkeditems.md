# Copy sheet: checkeditems

Templates of the Prices card's checked items: `server/al/text/checkeditems.py`
(the constants, `quiet_text` and `move_text`), published by
`server/al/pricewatch.py` `view()`, the clear answer of `web/pricewatch.js`
and the list's name in the saved data status lines of
`server/al/plug/stores.py`. The rules that bind every template stay in design
0001 ([0001-design-system.md](../0001-design-system.md)). A new or changed
template is edited here and in the module together, in one change.
tests/test_checked_items_name.py pins every template below.

## One name

The list is called "checked items" wherever a shown text names it: the
button Checked items, the page Your checked items, the button Clear checked
items, the sentences below and the settings import error (its setting is
the "checked items threshold", `server/al/settingsio.py` LABELS). "Price
watch" and "watched" named a card that is gone (F-056).

## Why nothing is listed

- `Prices for your checked items don't update while web data is off. Turn on web data to see which prices moved.`
- `No checked items yet, and web data is off. With web data on, AshLight adds each item you price with the item check hotkey.`
- `No checked items yet. AshLight adds each item you price with the item check hotkey.`
- `Your checked items: no price moved by {pct}% or more since you checked ({items}).`
  ({items} is "1 item" or "2 items")

## A moved item

- `{name}: {word} {pct}%, from {was} to {now} {unit}` ({word} is up or down;
  the Prices list puts "You checked " in front)
- `Moved prices are listed first on the card.` (on the page Your checked
  items while any price moved)

## Answer to Clear checked items

- `Checked items cleared.`
- A failed clear uses the shared sentence of
  [save-failure.md](save-failure.md).

## Saved data status lines

- `AshLight couldn't save your checked items yet. It keeps trying on its own.`
- `Your checked items list was damaged and restored from the last good copy.`
