# Copy sheet: price

Templates for the price family: `server/al/text/price.py`
(`price_card_text`) and the price, points and upgrade search lines of
web/prices.js. The rules that bind every template (one event, one
sentence; player text quoted; missing fields read honestly; overlay
register; line limits; plurals; time words; passive notifications; an
exact-output test per template) stay in design 0001 section 9
([0001-design-system.md](../0001-design-system.md)). This sheet holds the
templates only, moved word for word out of design 0001 (TEST-COPY-SHEETS);
a new or changed price template is edited here, not in design 0001.

## Templates

- price and points (MATH-VALUE-UI, web/prices.js `valueView`): `Asking
  price: <n> <currency>, about <n> <primary>.` (`Buyout price: ...` for
  a b/o note; no "about" when already the primary), `<n> points per
  <primary>.`, `These currency values may be out of date.`, the
  poe.ninja credit; without rates `No currency values are saved yet, so
  AshLight can't compare the item's price with its points.`, without a
  rate for that currency `There is no saved value for <currency> yet,
  so AshLight can't compare the item's price with its points.`; hidden
  when the item has no note price.
- price check (PRICE-1-UI, `price_card_text`): overlay `Price: <item>`,
  `<n> listed, ~<middle>` / `Lowest <amount> <currency>`, `Searching
  prices...`, `Prices in about <n> s`, `Web data is off` / `Contact not
  set` (line 3 `See Prices and web data`; CARD-LINE-LIMIT-COPY2; DATA-CONTACT-FORK-COPY:
  the contact-not-set sentence says `This copy of AshLight has no default contact, so
  poe.ninja prices need yours...`, and the dashboard status says `This copy has no
  default contact, so prices need one more step`, because that state exists only in a
  fork with no repository address; the contact note ends `else its project issues page
  when this copy has one.`), `No
  listings found`, `Price check failed`; dashboard `<n> listed in <league>. The cheapest
  is <a>; the middle of the <k> cheapest is <b>.`; the one card is
  chosen by `overlay_card` (decision 0016)
- contact field (DATA-CONTACT-UI, DATA-CONTACT-CLEAR, web/prices.js
  `contactView` / `contactClearedText`): label `Your contact for
  poe.ninja`; the note while none is set `Optional. An email address or a
  name. poe.ninja asks who runs an app. AshLight sends your contact if you
  add one, else its project issues page when this copy has one. Stored
  only on this computer.` (the page's static note is the same words); the
  field stays once a contact is set, never prefilled, with a `Clear`
  button beside `Save` and the note `Your contact is saved on this
  computer and is not shown here. Type a new one and click Save to change
  it, or click Clear to remove it.`; Clear answers in the status line
  `Contact removed. AshLight now sends its project issues page to
  poe.ninja.` (web data on, nothing blocked), `Contact removed. No default
  contact here, so add your own below.` (a fork with no default; short
  enough for the one-line status, design DCC-2), `Contact removed from
  this computer.` (web data off or a release build), `Not cleared. Try
  again.` (it did not go; a failed Save or Clear is also said on the
  polite line, design DCC-1)
- poe.ninja price (PRICE-UNIQUE / PRICE-STACKABLES, `ninja_text`):
  overlay line `About <amount> <unit>` (`Under 0.001 <unit>` for dust);
  over 26 characters it reads `~<amount> <unit>`; within 24 h of a
  league change the line adds ` in <league>` when that fits (else
  `~<amount> <unit> in <league>`), otherwise the league goes to the
  detail line as `League: <league>`, cut at a whole word with `...`; a
  non-ASCII league name stays in the dashboard sentence only; detail
  `Few listings: rough price`, `<Up|Down> <pct>% in 7 days` (the
  overlay trend line no longer names poe.ninja to fit 26 characters;
  the poe.ninja credit is carried by the dashboard sentence, which
  names it; CARD-LINE-LIMIT-COPY2, CARD-HINT-TWIN CL2-2), `Price
  from <h> h ago` / `Rough price, <h> h ago` (aged) or `From
  poe.ninja`; the empty clipboard reads `Copy the item first`,
  `Ctrl+C first, then the key`; dashboard `Hover an item, press Ctrl+C,
  let go of Ctrl, then press the item key. The clipboard was empty.
  AshLight does not copy for you.`; a clipboard with no item (`Not an
  item`, the same line) says `The clipboard did not hold an item.` as
  its second sentence (LIVE-SEARCHSTR-FIX: the steps lead, so region I's
  two rows show the whole order)
- upgrade search (TC-UPGRADE, `web/prices.js upgradeView`): dashboard
  only, `Your build wears <base> in <slot>, so this finds rare items of
  that base.` (empty slot: `Your build has nothing in <slot>, so this
  uses the checked item's base, <base>.`) then `It matches base type and
  rarity only, not stats.`; link `Search the official trade site for
  rare <base> (<slot>)`
- Unique reroll link (UTIL-UNIQUE-REROLL-LINK, web/prices.js `priceView`
  `rerollLink`): a second trade-site link row on a trade-link price card
  (status `link`), shown only when the core sends a reroll_url (a unique
  press with at least one modifier that has a trade stat id); link
  `Find <item> with at least these rolls (some mods left out)`, visible
  label `Trade site (rolls)`, accessible name the same words plus ` on the
  official trade site (opens in a new tab)`; it opens only on the player's
  click and the app requests nothing for it (pinned in
  app/test/prices.test.js)
- poe.ninja compare link (DATA-GUIDE-ONE-BLOCK, web/prices.js
  `priceView` `ninjaLink`): the price card's second link row, shown only
  on a trade-link price card (status `link`) when the core sends a
  poe.ninja category page; link `Compare prices of
  items like <item> on poe.ninja`, visible label `Price site` (DN-3: one
  `<what it is> site` pattern with `Trade site` and `Trade site (rolls)`;
  the poe.ninja name stays in the sentence and accessible name), accessible name the same words plus
  ` (opens in a new tab)`; it opens only on the player's click and the
  app requests nothing for it (beside the trade link `Search the official
  trade site for <item>`, same name rule)
- trade links switch (TRADE-LINKS-OPT-IN, decision 0017 amendment
  2026-12-24; web/panels/tradelinks.js, server/al/plug/tradelinks.py),
  off by default: Settings, Appearance and tools, under the Theme choice,
  tick box `Show trade links`; help `Adds Trade site links to item checks,
  price checks and Look for next. They open in your browser. AshLight never
  contacts the trade site.`; answers `Trade links are on.` and `Trade links
  are off.`; before the first answer of the core `Not loaded yet.`; a failed
  save `Not saved. Try again.`; Checks, only while it is off: `Trade links`,
  `Off. To open trade searches for your items, tick Show trade links under
  Settings, Appearance and tools.`
- Checks in a copy with no price source (an installed copy, decision 0072),
  whatever web data says: Price book `Prices: not in this version.`, the one
  reason; Web data `Off. Game data is not downloaded until you turn it on.` or
  `On.`
- price check while that switch is off (`hide_trade_links`): a poe.ninja
  price keeps its line, detail and sentence without the sentence about the
  trade site search; a price over a day old reads `Price over a day old`
  and `The poe.ninja price for this item is over a day old, so AshLight
  does not show it.`; with no price there is no price card, so the overlay
  shows the item check.
- a release build's web data status ends `This version of AshLight does not
  ask poe.ninja for prices. For trade links, see "Show trade links" under
  Settings, Appearance and tools.`; its price moves row reads `No price
  moves: this version does not ask poe.ninja. For trade links, see Settings,
  Appearance and tools.`
