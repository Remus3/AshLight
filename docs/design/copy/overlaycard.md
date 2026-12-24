# Copy sheet: overlaycard

Templates for the overlay card family: `server/al/text/overlaycard.py`
(`overlay_card`) and the overlay HUD status slot words next to the card.
The rules that bind every template (one event, one sentence; player text
quoted; missing fields read honestly; overlay register; line limits;
plurals; time words; passive notifications; an exact-output test per
template) stay in design 0001 section 9
([0001-design-system.md](../0001-design-system.md)). This sheet holds the
templates only, moved word for word out of design 0001 (TEST-COPY-SHEETS);
a new or changed overlaycard template is edited here, not in design 0001.

## Templates

- open trade count (UX-REVIEW F1, `format.js tradeCount`): HUD status
  slot `1 trade` / `<n> trades` while a card hides the trade card;
  slot order: connection, Client.txt state, trade count, under-level
  word (UTIL-UNDERLEVEL `N lv under`, at most 11 characters), AFK / DND,
  campaign hint word (UTIL-CAMPAIGN-CHECKS, at most 15 characters)
- act card line 3 (OVL-ACT-CARD, RUN-SPLIT-PB): against the character's
  own saved best `New best by <gap>`, `<gap> behind your best`, `Ties
  your best`; when only this run of the character finished the act and
  another character has a saved run of it, against the fastest of those
  `<gap> ahead of any char` (ACT_ANY_FASTER), `<gap> behind any char`
  (ACT_ANY_SLOWER), `Ties any char's best` (ACT_ANY_SAME); each
  within CARD_LINE (26) with a `99:59:59` gap. Empty when no other
  character has a saved run of the act.

## Town zone card (TOWN-CARD-FIX, 2026-12-23)

- Head: the town's short; the town's name when the short is `Next: <zone>`.
- Line 2: `Next: <zone>` while no zone past the town was entered. After
  that the head is the town's name, line 2 `After <zone>:` and
  line 3 the next zone. `<zone>` is the furthest zone entered; for a zone
  whose goal needs others, the newest of those entered. Over 26 characters
  line 2 is `Then back to:` when the next zone is the one that needed
  `<zone>`, else `After your furthest zone:`. The log shows a
  zone entered, never finished: do not write that a zone is done.
- In a zone, `Next: <zone>` over 26 characters is the zone name alone.
- No level line in a town. No known next zone: no card.
