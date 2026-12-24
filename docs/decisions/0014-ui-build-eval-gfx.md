# 0014 - Build view, item check UI and graphics advisor (TC-VIEW, TC-EVAL-UI, GFX-ADVISOR)

Date: 2026-11-17. Trigger: ROADMAP rows TC-VIEW, TC-EVAL-UI, GFX-ADVISOR.
Forks F1-F4 ruled by an adjudicator agent the same day (headless, operator
away); rulings recorded below.

## Decision

- TC-VIEW: a Build card on the dashboard (`web/tc.js` buildView,
  `web/app.js`): class / ascendancy, planned level next to the live level
  and zone from Client.txt, PoB's saved key stats, gear by slot with the
  item text, skill groups and gems, tree summary with an https-only tree
  link, notes, "Copy code for Path of Building" plus a selectable code box.
  Gems and uniques link out to poe2db and the PoE2 wiki by name (decision
  0009: link-out only, no copied text, no GGG art). A paste box loads a
  code or character JSON on paste (no import button). The state snapshot
  carries `build` {loaded, rev, class, ascendancy, level}; a new rev makes
  the dashboard fetch GET /api/build, so the view follows the core with no
  refresh button.
- TC-EVAL-UI: `server/al/theorycraft/live.py` keeps the last item check,
  publishes a trimmed card in the state snapshot (`eval`, with `at` and
  `expires_at`) and re-scores the last item when the weights (PUT
  /api/weights) or the build change. The words come from one template in
  `server/al/state.py` (`eval_card_text`, `stat_delta_text`, exact-output
  tests in `tests/test_eval_text.py`). Dashboard: an Item check card with
  every compared slot (both rings) and a Stat weights editor that saves on
  change. Overlay: a 3-line card (verdict and score delta, item, top
  counted stat), 20 s (`EVAL_CARD_S`), then gone by itself. POST /api/eval
  now accepts a blank string (an empty clipboard reads "Not an item").
- GFX-ADVISOR: `server/al/gfx.py`, GET /api/gfx (token-gated). One hidden
  `powershell.exe` CIM query (Win32_Processor, Win32_ComputerSystem,
  Win32_VideoController) plus the display-adapter class registry key for
  VRAM; pure `parse` and `recommend` on fixture profiles
  (`tests/test_gfx.py`). Setting names and specs: research 0012. RECOMMEND
  ONLY: the module opens no file at all (a test walks its AST), and the
  panel says to apply the settings in game.

## Rulings

- F1 TC-EVAL-UI has its own hotkey (Alt+Shift+E, config `eval_hotkey`) in
  the Electron main process (`app/eval_hotkey.js`): one
  `clipboard.readText()` per press, posted to /api/eval; no timer, no
  watcher, no input to the game. Alternatives: (b) wait for PRICE-1; (c)
  route through the /api/clipboard-read stub. Why: within the 0003 floor
  (one read per manual press); unblocks the row; PRICE-1 can later share
  the same press. Reverses if: PRICE-1 lands with a different hotkey
  contract, or GGG's overlay rules change.
- F2 The item check card takes the one overlay card slot for 20 s, then
  expires by itself; the trade card returns after it (design 0001 section
  10 amended). Alternatives: (b) stack both cards; (c) dashboard only. Why:
  keeps the 2 lines + one card cap and the fixed window size (FPS / RAM
  budget). Reverses if: section 10 is amended to allow two cards.
- F3 The hardware read runs on the first GET /api/gfx, sent when the
  player opens the collapsed panel (a click on the dashboard, so the game
  is not focused then), cached in memory for the core's life.
  Alternatives: (b) read at core start in a thread; (c) read at start and
  poll for change. Why: OS hardware info only, never the game process or
  files; runs on a dashboard click; no polling. Deviation from the row's
  ZERO-CLICK "read on first start": recorded here. Reverses if: the panel
  must be ready with no click (then (b), skipped while the game is
  focused), or hardware-change detection is required. The registry read
  stays on the display-adapter key only, never a game or Steam path.
- F4 "Copy code for Path of Building" writes the code with
  `navigator.clipboard.writeText` on a dashboard click, with a selectable
  text box shown as well. Alternative: a text box only. Why: the floor
  restricts clipboard reads and input to the game; a write from the
  dashboard on the player's own click does neither. Reverses if: CLAUDE.md
  or decision 0003 is amended to restrict clipboard writes.

## Amendment 2026-11-22 (PLAY-TD-23-RECORDS; plan units TD-17, TD-18, OVL-LINE2-GUIDE; decision 0075)

Ruling F2 is widened, not reversed: the overlay still holds 2 HUD lines
and one card, never two cards, so its own Reverses-if is not met.

- Card slot holders (TD-17, OVL-CARD-SLOT, `server/al/overlayview.py`
  CARD_HOLDERS): the one card slot is held, first match, by the press
  card (item check, price or the merged card of one press; "Copy the
  item first" for an empty clipboard), the Settings sample card (10 s,
  only on its button), the newest open trade card ("+N more" for the
  rest), a zone or act card (12 s, only into a free slot, never queued),
  then the key hint line ("<key>: check an item", until the first press
  or 3 game sessions). When a holder leaves, the next one due shows by
  itself; the trade card coming back after the press card is one case of
  this.
- Card time (TD-18, OVL-TD18-CARD-TIME): the press card shows for 20 s by
  default (`EVAL_CARD_S`); the setting "Keep a card for" picks 20, 60 or
  200 s (layout `card_s`, `server/al/layout.py` CARD_S). The dashboard
  twins (region I on Play, the Item check card on Build and items) stay
  with no timer.
- The guide line on HUD line 2 (OVL-LINE2-GUIDE): an opt-in. The setting
  "Zone guide on the overlay" is On entry (default; the zone card only),
  Always or Never. Only under Always, in a guided campaign zone, the
  guide entry's `short` (at most 34 characters) replaces the level and
  deaths text while no connection, log state, trade count, under-level
  or AFK / DND word is due; a death or a level-up brings them back for
  20 s. It is a line-2 state, not a third line.

Alternatives: (b) a third HUD line for the guide (plan option O-5, not
adopted: 0040-X5 and the placement ruling); (c) a queue of cards (design
C, not adopted: a second card by another name); (d) a fixed 20 s with no
setting (rejected: a slower reader loses the card before reading it,
while the twin stays). Why: every new holder fits the existing 2 lines +
one card cap and the fixed window size, so the decision 0002 budgets are
unchanged. Reverses if: unchanged (section 10 of design 0001 is amended
to allow two cards).

## Amendment 2026-12-04 (CLAUDE-MD-SLIM, decision 0110): settled text moved from CLAUDE.md

The CLAUDE.md Settled entry below moved here verbatim when that section was cut to one short bullet per ruling (decision 0110). The text is unchanged; where it differs from an earlier section of this file, the later dated text wins.

### Moved entry: OVL-KEY-HINT

OVL-KEY-HINT: the hint is the last card-slot holder (after moment). When
the slot is empty it shows one muted line, '<key>: check an item'. The
key is the bound item-check key from the published hotkeys view; no
known key means no hint. The line has no expiry (expires_at null) and
is exempt from the dashboard-twin rule, which points at the item-check
help text. Any card hides it, and so does an open trade request while
parts.trade is on, on both the core and the page; parts.hint off hides
it. It is due while no real press was ever recorded and fewer than 3
game sessions (log_opened seen while a key was known) were counted. The
marker key_hint {pressed, sessions} is validated in the OverlayView
store, so once the hint retires it never returns, across a core
restart. It reads nothing and sends nothing. Reverses if: players miss
the line after 3 sessions, the key-known session rule misfires in play,
or the hint shows over a card in play.

## Amendment 2026-12-23 (OVL-KEY-HINT, LIVE-SEARCHSTR-FIX)

OVL-KEY-HINT (2026-12-23): the empty-slot line reads `Ctrl+C, then <key>`;
past 26 characters `Ctrl+C, <key>`, then `Copy, <key>`; no hint for a key
over 20 characters. When it shows and retires is unchanged. Alternatives:
keep `<key>: check an item` (rejected: the player pressed the key with
nothing copied, verdict note 2026-12-05); AshLight copies for the player
(barred by the floor). Why: the key does nothing useful before the copy.
Reverses if: players read it as AshLight copying for them.

## Amendment 2026-12-23 (OVL-KEY-HINT, OVL-HINT-FAILED-PRESS): which press retires the hint

Decision (adjudicator ruling, session 83): the empty-slot key hint retires
on the first item-key press that received an item or a build. A press that
found an empty clipboard or text that is not an item does not retire it;
every other outcome does, including no build loaded, no gear slot and a
refused share link. The 3-session limit still applies to everyone.

A press that held no item still drops the zone and gem cards and shows its
own card; the hint comes back when that card expires. The outcome is the
press log's own (text/price.py press_outcome), not a second one.

The marker is key_hint {pressed, sessions, rule: 2}. One without rule 2 may
record such a press, so it loads as not pressed with its sessions kept.
Nothing is migrated from logs.

Alternatives: any press retires it (the rule until now, rejected: a player
who has not learned to copy first loses the line that says so); only a
scored item retires it (rejected: a press with no build loaded already
shows the player can copy). Why: the hint teaches the copy, so it stays
until a copy arrived.

Reverses if: players who knew the key complain that the line returned, real
items read as "not an item", or 3 sessions prove too few.

## Amendment 2026-12-23 (wave 83 rulings 10 and 7): one word per claim

Decision (adjudicator ruling, session 83). The item check's verdict set is
Upgrade, Sidegrade, Downgrade, Keep, Vendor, Can't tell, Not yet, Not for
this build, Not checked; waystones keep Risky and No risky mods.

- One list holds every word, code, tone and glyph:
  `server/al/text/itemcheck.py` (VERDICTS, LEVEL_STATUS, ERROR_WORD,
  WORD_KIT and the reason tables). Other modules import it.
- A card carries `verdict` or `error`, plus `reason` and `reason_data`, and
  so does each compared slot. An unknown code reads Not checked and claims
  no comparison; before, it said "about the same" with the points.
- "Can't tell" always shows its reason. Neither a build caveat nor Path of
  Building's numbers take that line; both stay on the dashboard.
- Upgrade notices come from the code `upgrade` only.
- An unidentified item has no comparison. "Downgrade - wrong weapon"
  (decision 0032 amendment, MATH-WEAPON-TYPE) now reads "Not for this
  build".
- An uncut gem's card names the build's matching gems on Play and on the
  overlay in place of "Can't compare this" (decision 0094 holds the data).
- Play shows the mark word alone in the large type when the head only adds
  its reason, so the item name keeps its room. A levelling answer shows its
  own reason there, not "No build loaded".

Alternatives: Better / Worse (churn for no gain); every unknown under "Not
checked" (hides why); warn colour for "Not yet" (warn means act when you
can). Why: worse, unknown and unusable shared words, so a player could sell
a good item on a card that only lacked a fact.

Reverses if: players read "Can't tell" as a failure of AshLight.

## Amendment 2026-12-24 (LEVELUP-OVERLAY-LINE): one card per level-up

Decision (adjudicator ruling, session 83):

- A level-up makes at most one overlay card. It holds the gem holder's place
  in CARD_HOLDERS (after press, sample, open trade and the zone or act card)
  and keeps its kind, so the overlay page is unchanged. No queue, rotation,
  replay or combat rule. A level-up brings no town card; they only meet when
  the player enters town while the card is up.
- Lines, at most 26 characters each. Both parts: `Level <n>` /
  `Passive: <name>` / `Gem: <name>` or `<k> plan gems`. Passive only:
  `Level <n>` / `Passive: <name>` / `toward <notable>`, or a blank third
  line. Gems only, as before: `Plan gem at level <n>` / `<name>` / a second
  name or `and <k> more`. Neither: no card. A name too long for its prefix
  drops the prefix, then is clipped.
- The passive only for a Kindler plan in use, never for a pasted build. Gems
  only when the unlock data has levels. While character_doubt is set: no
  card.
- Time: the "Keep a card for" setting, counted from the level-up line. A
  part that arrives late fills the same card without restarting the clock; a
  newer level-up replaces it.
- A press card wins and drops the level card for good, as before. A zone or
  act card covers it for its 12 seconds, then it returns with its original
  expiry. An open trade card: it waits while the clock runs. A new game run,
  or parts.moment off: no card.

Long names (coordinator decision, same day: the reversal condition "three
lines are too short for real names" was met before the merge). It replaces
"then is clipped" above for the passive:

- No gem on the card and a name over 26 characters: the name wraps over
  lines 2 and 3 and the `toward` line goes.
- With a gem on the card the name is cut at a word. If another passive of
  the tree reads the same once cut, the line is `Passive: see Next up`.
- Measured on Path of Building's 0_4 tree: 208 of 691 small passive names
  and 2 of 965 notables pass 26 characters; 203 of those 210 fit on two
  lines, and no two different names read alike there. Cut at a word to one
  line, 49 of the 210 read like another (10 pairs when cut at the letter).
  In the four Kindler plans 13 of 276 passives pass 26 characters, 6 of them
  in the spark sorceress plan; none of the 13 is doubtful.
- LEVEL-CARD-CUT-TWIN (same day): a cut that is another passive's whole
  name ("Armour and Evasion..." beside "Armour and Evasion") counts as
  reading the same, so that line is `Passive: see Next up` too. Measured on
  the cached tree export: 12 more names, none among those doubtful before.
  The Kindler plans hold one of them, "Projectile Damage against Enemies at
  Distance" (ranger lightning arrow), so "none of the 13" above is the count
  before this rule and before the endgame stages.
- Rejected: naming the stat instead. Only 39 of the 208 have a stat line
  of 26 characters or less, and many give two stats, so one is half true.

Line 3 wording (design review of the built card, adjudicator ruling). On the
card with a passive, line 3 keeps its prefix and the name is cut at a word:
`toward Captivating...`, `Gem: Cast on Elemental...`. This replaces "A name
too long for its prefix drops the prefix" for line 3 only. The gem count
reads `Opens <k> plan gems`, or `Check: <k> plan gems` when a counted gem is
inferred (decision 0094); it replaces `<k> plan gems`. Why: a bare notable
read as a second passive to take, a bare gem name did not say it was a gem,
and a bare count did not say the level opened them. `Opens` claims nothing
about what the player owns. Passive line 2, the two-line wrap and the
gems-only card are unchanged. Alternatives: `to <name>`; `<k> new plan gems`
("new" can read as new to the player). Reverses if: players cannot tell
which notable or gem a cut line means, or `Opens` is read as AshLight saying
they have the gems.

Settled in the build, where the ruling is silent:

- One gem whose cut AshLight only infers reads `Check: <name>`, not
  `Gem: <name>`, so the hedge of decision 0094 stays.
- The card of a new Kindler stage (decision 0095, `New plan stage: 1 gem`)
  is not a level-up card. It keeps its own words and, as before, the newer
  of the two takes the holder's place.
- A level-up is the player's own by its name, not by the counters, which a
  resume restores. The card belongs to that character and shows for no
  other.

Alternatives: two cards in turn; passive only; hold until the next town;
above the zone card; return after a press card. Why: one slot and one
trigger give one card, and the dashboard keeps the full text (Recent row and
Next up).

Reverses if: players miss the news in play, a press often removes it unread,
three lines are too short for real names, or it gets in the way during
fights.

## Amendment 2026-12-24 (ITEM-JUDGE): Better numbers, Worse numbers

Decision (adjudicator ruling, session 83). A granted skill that alone blocks
a verdict reads Better numbers or Worse numbers with the skill change named;
the code stays unsure, so no upgrade notice, no green, no slot rank and no
"Not yet" wording change.

- When: the points or the printed DPS say better or worse, the granted skill
  blocks that answer (decision 0024) and nothing else does. An unscored mod,
  sockets, a unique, mixed DPS or a defence conflict keeps "Can't tell" with
  its own reason, and so does "about the same" with a skill difference.
- The mark is `[ ]` and the tone note. The head and the overlay show no
  points total; the dashboard rows stay. The Checks row keeps its own words,
  as for "Can't tell".
- Settled in the build: names stand without levels when the skills differ, so
  the longest released names fit Play's two rows; the same skill at another
  level gives both levels ("it grants level 4 X, yours level 5"), and against
  a plan the overlay reads "Plan's skill level is N", since nothing drops.

Alternatives: "Can't tell" for every skill change (most wand checks with no
build said nothing); a firm Upgrade (loses a skill the player may cast).

Reverses if: players equip on "Better numbers" and regret losing the skill,
or read it as "Upgrade"; AshLight gains a permitted fact saying which skill
the player casts; or the skill can be scored.
