# Copy sheet: itemcheck

Templates for the item check family: `server/al/text/itemcheck.py`
(`eval_card_text`, `stat_delta_text`, `_calc_text`) and the item check
card lines the dashboard prints. The rules that bind every template (one
event, one sentence; player text quoted; missing fields read honestly;
overlay register; line limits; plurals; time words; passive notifications;
an exact-output test per template) stay in design 0001 section 9
([0001-design-system.md](../0001-design-system.md)). This sheet holds the
templates only, moved word for word out of design 0001 (TEST-COPY-SHEETS);
a new or changed itemcheck template is edited here, not in design 0001.

## Templates

- item check (TC-EVAL-UI): overlay head `<Verdict> <+delta> vs <slot>`
  (empty slot: `<Verdict> <+delta> - <slot> empty`; over 26 characters
  the verdict and the slot name stay and the number gives way (CL-2): it
  rounds to a whole one, then leaves the head (`<Verdict> vs <slot>`,
  `<Verdict>: <slot> empty`) and the dashboard sentence carries it; only
  a slot too long beside the verdict drops: `<Verdict> <+delta> - slot
  empty`, `<Verdict>: slot empty`, then `<Verdict> <+delta>`; examples
  `Upgrade +5 - Gloves empty`, `Upgrade: Body Armour empty`;
  CARD-LINE-LIMIT-COPY), item name, top
  counted stat (`+35 to maximum Life`; a flag mod `Gains: <mod>` /
  `Loses: <mod>`); dashboard `Upgrade: <n> points more than your <slot>
  (<name>).`, `Downgrade: <n> points less than ...`, `Sidegrade: about
  the same as your <slot> (<name>), <+n> points.`; errors `Not an
  item`, `Can't compare this` with the next step, the rest below;
  a press that held no item (`Not an item`, `Copy the item first`)
  names no item: the item line is empty, never `Unnamed item`, the
  price card head is `Price check`, and the Play card's price row reads
  `No price for this check` instead of repeating the card's words
  (RUN-NO-DEAD-ENDS, research 0042 F20 d); the row stays empty while trade
  links are off in an installed copy, which has no price source
  (TRADE-LINKS-OPT-IN, decision 0017 amendment 2026-12-24);
  a press that held a copied build (TC-PRESS-BUILD) is a status card:
  word and head `Build loaded` (edge tone note, never colour alone),
  line 2 `<ascendancy or class>, level <n>`, line 3 `Item checks use it
  now`, one dashboard note naming the build and character; a share link
  not loaded reads `Build not loaded` (word `Not checked`), `See the
  dashboard`, with the reason as the dashboard note; the error line 3s
  are `Ctrl+C first, then the key` (not an item) and `Only gear is
  compared` (CARD-LINE-LIMIT-COPY)
- mark words (one list, `WORD_KIT` in the module; what each claims: design
  0001 amendment 2026-12-23): `Upgrade`, `Sidegrade`, `Downgrade`, `Not
  for this build`, `Not yet`, `Can't tell`, `Better numbers`, `Worse
  numbers`, `Keep`, `Vendor`, `Not checked`, `Risky`, `No risky mods`
- a verdict code this version does not know: `Not checked`, head `Not
  checked vs <slot>`, line `See the dashboard`, dashboard `Not checked:
  AshLight has no verdict for this item.`; an unknown error: `Can't check
  this item`, `See the dashboard`, `AshLight could not check this item.`
- settled by a printed number, not by points: head `<word> vs <slot>`, line
  `<DPS|Armour|Evasion|ES|Spirit|Block> <new>, yours <old>`, dashboard
  `<word>: printed <line>. Its other mods do not change that.`; better or
  worse in everything: line `Nothing on it is worse` / `Nothing on it is
  better`, dashboard `Upgrade: no number or mod on it is worse, and
  some are better.` / `Downgrade: no number or mod on it is better, and some
  are worse.`; notice `Replaces <item>, with nothing worse.`; Play's kept
  row `with no loss`
- only a granted skill holds the answer back (still code `unsure`): head
  `<Better numbers|Worse numbers> vs <slot>` (over 26 the word alone), no
  points; dashboard `<word>: <change> Skills are not scored.`, then `Your
  build uses <name>.` when the loaded build uses the skill lost or gained,
  then the `Compared with` words. Line, over 26 the second form, and change:
  - worn, skill lost: `You lose <old>` / `You lose its granted skill`; `you
    lose <old> and get <new>.` (`you lose <old>.` with no new one)
  - worn item grants none: `Adds <new>` / `Adds a granted skill`; `you get
    <new>.`
  - same skill: `<name> level <drops|rises>` / `Skill level drops` / `Skill
    level rises`; `it grants level <n> <name>, yours level <n>.`; a plan's
    `Plan's skill level is <n>`, `it grants level <n> <name>, the plan has
    level <n>.`; a level not read `Granted skill differs`, `<name>: one
    level was not read.`
  - plan: `Plan's skill: <old>` / `Plan grants another skill`; `it grants
    <new>, the planned one grants <old>.`, never "you lose"
- can't tell, two items (`unsure`): head `Can't tell vs <slot>` (over 26:
  `Can't tell`); the line is the reason; dashboard `Can't tell: <reason>`:
  - `New mod not scored`: `this item has a mod that is not scored. It
    could change the answer. Not scored: <mod>.` (last sentence only when
    the mod is known; `#` reads `N`)
  - `Old mod not scored`: `your <slot> has a mod that is not scored. It
    could change the answer. Not scored: <mod>.`
  - `Some mods not scored`: `both items have mods that are not scored.
    They could change the answer.`
  - `Unique effect not scored`: `a unique's effect is not scored, so the
    numbers can't settle it.`
  - `No base numbers`: `one of the items shows no base numbers to
    compare.`
  - `DPS <new>, yours <old>`: `DPS alone does not decide it: <new>, yours
    <old>.`; no numbers `DPS does not settle
    it`: `the printed DPS does not settle it.`
  - `<Armour|Evasion|ES|Spirit|Block> <new>, yours <old>`: `the mods alone
    do not decide it. <Armour|Evasion|Energy shield|Spirit|Block chance>:
    <new>, yours <old>.` Block chance values end in %; over 26 `Base numbers disagree`; no numbers `the base
    numbers and the mods point different ways.`
  - one defence up, another down: line `<up> up, <down> down`, the
    dashboard `one defence is higher and another lower.` and both pairs,
    `<Armour|Evasion|Energy shield|Block chance>: <new>, yours <old>.`
  - the DPS and defence reasons add `Quality differs: <new>%, yours
    <old>%.` when it does (the numbers are compared as printed); so do
    a verdict from points and one from better rolls (calc off)
  - `Off-hand counts too`: `only one of the two weapons needs both hands.
    The off-hand counts too.`
  - `Both hands would change`: `it can't be held with what your other hand
    holds now.` (either hand)
  - `Granted skill differs`: `it grants <level n skill|no skill>, yours
    <level n skill|none>.`, a planned item `the planned one grants <...>`;
    no names `the granted skills differ and are
    not scored.` A swap the loaded build does not mind keeps its answer and
    adds `It grants <new>, yours <old>. Your build does not use <skill>.`
  - `Sockets <n>, yours <n>`: `the rune socket count is <new>, yours <old>. Empty ones
    are not scored.`; no numbers `Rune sockets differ`, `the rune sockets
    differ, and empty ones are not scored.` Neither is said of a worn item
    saved before these facts were kept
  - `Charm slots <n>, yours <n>`: `the charm slot count is <new>, yours
    <old>. Charm slots are not scored.`; no numbers `Charm slots differ`,
    `the charm slots differ and are not scored.` Not said of a worn item
    saved before these facts were kept, or against a plan item that prints
    no charm slots
  - any other reason `See the dashboard`: `AshLight can't compare these two
    items.`
  - every reason but the old mod one then names the other side: `Compared
    with your <slot> (<name>).`
- not yet (verdict `later`, or error `not yet` with nothing to compare):
  - `Not yet - needs level <n>`, `You are level <c>`; `Not yet: needs
    level <n>, you are level <c>.`, then `At level <n> it would be an
    upgrade.` only when it would; no numbers `Not yet - level too low`, `It
    needs a higher level`, `Not yet: it needs a higher level.`
  - `Not yet - needs more Str`, `Strength too low`; `Not yet - needs more
    Dex`, `Dexterity too low`; `Not yet - needs more Int`, `Intelligence
    too low`; `Not yet: the item says your <attributes> is too low.`
    (`are` for two or more)
  - `Not yet - can't use it`, `The game says so`; `Not yet: the item text
    says you can't use it.`
  - any other reason `Not yet`, `You can't use it yet`; `Not yet: you can't
    use this item yet.`
- can't tell, one item (errors):
  - `Can't tell - identify it`, `Mods hidden: identify it`; `Can't tell:
    its mods are hidden. Identify the item, then check it again.` No
    comparison, points or rows
  - `Can't tell - no build`, `No build to compare`; `No build loaded yet.
    Paste a Path of Building code under Build, or copy the code in Path of
    Building and press the item key, then check the item again.` (Play: `No
    build loaded yet. Paste a PoB code under Build and items.`)
  - `Can't tell - plan ahead`, `Plan is level <n>, not used` (over 26 or
    unknown `Plan too high, not used`); `Can't tell: your plan is level <p>
    and you are level <c>. Its gear is not compared.` (unknown: `your plan
    is far above your level.`)
  - `Can't tell - no item`, `Nothing to compare with`; `Can't tell: AshLight
    does not know what you wear there.`
- the way out: the dashboard sentence of `No build to compare`, `Plan is
  level <n>, not used` and `Nothing to compare with` ends with `Check what
  you wear here, pick I wear this, then check this again.` Play, in the
  same order: `No build. Check what you wear here, pick I wear this, then
  recheck.`, `Plan too high. Check what you wear here, pick I wear this,
  recheck.`, `Your worn item is unknown. Check it, pick I wear this, then
  recheck.` Only while the worn gear
  setting is on, since the button is hidden without it
- two weapons judged by their printed DPS (calc off): head `<Verdict> vs
  <slot>`, no points; line `DPS <new>, yours <old>`; dashboard `<Verdict>:
  printed DPS <new>, yours <old>. Its other mods do not change
  that. Compared with your <slot> (<name>).`, with the quality sentence before
  the last one when it differs
- weights fitted to the main skill (decision 0024, 2026-12-23): the
  dashboard's scoring line starts `Weighted for <skill> (<spell|attack>).`
- not checked (error `not judged`): `Not checked - jewel`, `Jewels are not
  judged`, `AshLight does not judge jewels.`; `Not checked - flask`, `Flasks
  are not judged`, `AshLight does not judge flasks.`, with both numbers
  `Recovers <new>, yours <old>` and `This one recovers <new>, yours
  <old>.`; `Not checked - charm`, `Charms are not judged`,
  `AshLight does not judge charms.`; any other kind `Not checked`, `This
  kind is not judged`, `AshLight does not judge this kind of item.`
- the other side by its source, dashboard only: `your worn <slot>`, `your
  build's <slot>` (a planned item), `your <slot>` when it is not stated;
  the overlay head stays `vs <slot>`; beside a number the other side is
  `yours <n>`, or `plan <n>` for a planned item (DPS, defences, quality)
- uncut gem (wave 83 ruling 7; word `Not checked`; notes: gemadvice sheet):
  head `Level <n> <kind> gem` (level unknown: `Uncut <kind> gem`), no
  item name on the overlay and Play (the head has it); the dashboard's
  Last item card shows no head, so it keeps the name;
  - `Can make: <gem>[, <gem>] [+<n>]` (no count beside a long name); `Your build plans a gem this can make.` /
    `Your build plans <n> gems this can make.`
  - `Check: <gem>, <gem>` (tier unknown or inferred); `Your build plans a
    gem this might make. Check the cut in game.`
  - nothing to name, by the answer's `none` word: `No plan gem at this
    level`, `The gem list finds no <kind> gem of your build that needs this
    cut.` (none); `Build already lists it`, `Your build already lists its
    <kind> gems at this level.` (shown); `Check the cut in game`, `AshLight
    can't tell if your build needs this cut. Check it in game.` (unsure, or
    no word given)
  - `No build to match it`; `Load a build to see which of its gems this
    can make.`
  - `Not matched to your build` (no gem list, or a build with no gems);
    `AshLight has no gem list yet, or your build names no gems.`
  - Play rows under `Gems your build plans`: `<gem>` with `can make` or
    `check in game`, over 5 the last is `+<n> more`. No line says the player owns a gem
- levelling notes (`LEVEL_NOTES`, printed by text/levelling.py): `None
  of its mods counts toward the levelling rule for this item.`, `Judged on mods only; base defence is
  not checked.`, `Unique: its effect is not judged.`, `Keep or vendor needs
  the item identified first.`, `Keep or vendor needs your character level
  from Client.txt.` On Play a levelling answer shows its first note as the
  sentence
- dashboard stat rows (Last item card, web/tc.js `statRowText`; CL-3):
  `<slot>: <mod text> (<points>)`, e.g. `Ring: +35 to maximum Life (+35
  points)` or `Ring: +Some stat 4 (not counted)` (`not counted` is the
  honest word for a mod AshLight cannot weigh), or `(not counted for your
  skills)` when no enabled gem of the build can use the mod (minion and
  trap skill levels, `Allies in your Presence`); the points sit in
  brackets like the sentence's `(<+n> points)`, never run on from the mod
  text after a bare space; with no points the row is `<slot>: <mod text>`
- keep or vendor (TC-CAMPAIGN-KEEP, decision 0057, cardparts/keep.py):
  the levelling heads and notes with nothing to compare against are in
  [levelling.md](levelling.md)
- item check scoring source (TC-DELTA, decision 0024, `_calc_text`):
  when Path of Building scored the item the overlay third line is `DPS
  <+pct>%, EHP <+pct>%` (a 0 base reads `unknown`) and the dashboard adds
  `Path of Building: this item in <slot> replaces <name>. DPS <+pct>%
  (from <old> to <new>). EHP <+pct>% (from <old> to <new>). Both items are
  compared at the quality they can still reach, usually 20%.` (the last
  sentence only here: never on the overlay or Play; `this item
  goes in the empty <slot> slot.` for an empty slot; `(the better of the
  <n> slots it fits)` after the slot when it fits several; MATH-COMPARE,
  decision 0032) and each other compared slot shows `Path of Building:
  DPS <+pct>%, EHP <+pct>%.` under its sentence; when PoB's numbers make
  no sense (MATH-DPS-SANITY) it adds `Scored with your stat weights. DPS
  and EHP are not shown because Path of Building's numbers for this item
  don't add up. Try the check again.` (implausible); when PoB says the
  main skill cannot use the checked weapon type (MATH-WEAPON-TYPE,
  decision 0032 amendment) the overlay head is `Not for this
  build`, the third line `Main skill can't use it` (both within 26
  characters, CARD-LINE-LIMIT-COPY2), the dashboard
  adds `Your main skill can't use this weapon type, so this item is not
  for this build. Path of Building counts no damage from
  <skill> with it in <slot>.` (`that skill` without a name) and that
  slot's sentence reads `Not for this build: your main skill can't use this weapon
  type in <slot> (<name>).` (no name for an empty slot); otherwise the dashboard
  adds `Scored with your stat weights. To see DPS and EHP, press "Set up
  the calc" under Settings, Checks in the AshLight window.` (off;
  RUN-NO-DEAD-ENDS: the Checks row's button, never a file) or
  `Scored with your stat weights. DPS and EHP are not shown because Path
  of Building could not be reached. Try the check again.` (failed), or
  `Scored with your stat weights. DPS and EHP are not shown because your
  build is planned for a much higher level.` (plan ahead, calc on or off);
  `Scored with your stat weights. DPS and EHP show once you are within 5
  levels of this stage's end.` (a current
  Kindler stage that ends more than 5 levels up, calc on or off); with
  PoB scoring, uncounted mods read `Not counted (the mod has no number):
  <mods>.`
- cached PoB weights (MATH-WEIGHTS, `CALC_CACHED_TEXT`): with the calc
  off or failing but weights Path of Building measured earlier for the
  same build, the dashboard adds `Scored with the stat weights Path of
  Building measured for this build earlier. To see DPS and EHP, press "Set
  up the calc" under Settings, Checks in the AshLight window.` (off) or
  `... DPS and EHP are not shown because Path of Building could not be reached. Try the check again.` (failed) or
  `... because its numbers for this item don't add up. Try the check
  again.` (implausible); uncounted mods read `Not counted (Path of
  Building has not measured
  these for this build yet): <mods>.`
- roll potential (MATH-POTENTIAL-UI, web/tc.js `rollsText`): muted line
  on the item check card, `Rolls: worth <n> points now, <n> at the worst
  and <n> at the best, so <pct>% of the way up.`; at the top `Rolls:
  worth <n> points now, the best these rolls can be.`; hidden when there
  is no spread, the numbers are junk or the check failed.
