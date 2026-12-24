# Copy sheet: explain

Templates for the five Checks cause rows (RUN-EXPLAIN-ROWS, F-129):
`server/al/text/explain.py`, used by the row logic in
`server/al/plug/explain.py`. The rules that bind every template (one
event, one sentence; missing fields read honestly; plurals; time words;
an exact-output test per template) stay in design 0001 section 9
([0001-design-system.md](../0001-design-system.md)). This sheet holds the
templates only, word for word as the text module holds them; a new or
changed template is edited in both places together.

## Templates

- overlay on screen (`LABEL_OVERLAY` `Overlay on screen`; the four
  `OVERLAY_WORDS` are app/overlay_gate.js HINTS word for word):
  - shown (pass): `The overlay is shown. If you can't see it over the
    game, set the game to Windowed Fullscreen. An exclusive fullscreen
    game covers every other window.`
  - hidden_user (off): `The overlay is hidden because you turned it
    off. The show / hide key or the tray brings it back.`
  - hidden_idle (note): `The overlay is hidden because the game looks
    closed (no new game log line for a while). It comes back on the
    next one.`
  - starting (unknown): `The overlay is starting. This takes a few
    seconds.`
  - stuck start (fail, `STUCK_TEXT`): `The overlay has been starting for
    over 2 minutes.`; fix (`STUCK_FIX`): `Choose Restart overlay in
    AshLight's tray menu. If it stays stuck, quit AshLight from the tray
    and start it again.`
- last item check (`LABEL_PRESS` `Last item check`; detail
  `PRESS_DETAIL` `Pressed at <HH:MM> (<age>). <outcome text>`; age `under 5 min ago`,
  `<n> min ago` in 5 minute steps, `<n> h ago`, `<n> days ago`):
  - no press yet, key bound (note, `PRESS_NONE`): `AshLight has not seen an
    item check key press since it started. Hover an item, press Ctrl+C, let
    go of Ctrl, then press <key>. If nothing happens, press "Change a key"
    under Settings, Keys and pick another.`
  - no press yet, key refused (note, `PRESS_NO_KEY`): `No item check key
    is bound. The Item check hotkey row says how to fix it.`
  - no press yet, key not known (note, `PRESS_KEY_UNKNOWN`): `AshLight has
    not seen an item check key press since it started. If the key does
    nothing, quit AshLight from the tray if it is there, then open its
    Start Menu shortcut.`
  - item (pass): `The item was checked.`; with the card's verdict word
    (`PRESS_VERDICT`, also for an unscored press whose card has one):
    `The item was checked. Verdict: <word>.` (Upgrade, Sidegrade,
    Downgrade, Not for this build, Not yet, Keep, Vendor, Risky or No
    risky mods; never item text; a card reading Can't tell, Better numbers, Worse numbers or Not checked
    keeps the row's own sentence, which points at the card)
  - build (pass): `A build was loaded from the copied text.`
  - build_failed (note; a copied share link that did not load):
    `AshLight couldn't load a build from the copied share link. The Last
    item card under Build and items says why.`
  - unscored (note): `AshLight couldn't score what was copied. The item
    card says why.`
  - not_item (note): `The clipboard did not hold an item. Hover an item,
    press Ctrl+C, let go of Ctrl, then press the item check key. AshLight
    does not copy for you.`
  - empty (note): `The clipboard was empty. Hover an item, press Ctrl+C,
    let go of Ctrl, then press the item check key. AshLight does not
    copy for you.`
  - error (fail): `The item check stopped with an error.`; fix
    (`PRESS_FIX`): `Press the key again. If it keeps failing, copy this
    report and add it to a new issue on the AshLight issues page.`
- calc in use (`LABEL_CALC` `Calc in use`; `FALLBACK` `Item checks use
  your stat weights meanwhile.`):
  - ok (pass): `Working. The last calculation took <sec> s.` (no time
    known: `Working.`)
  - timeout (fail): `The last calculation took too long, so AshLight
    stopped it. <FALLBACK>`; fix (`FIX_CALC_SLOW`): `Nothing to do right
    now: AshLight tries the calc again on the next item check. If it
    keeps happening, close other heavy programs while you play.`
  - crash (fail): `The calc closed twice in a row during a calculation.
    <FALLBACK>`; fix (`FIX_CALC_SETUP`, the same words as diag.FIX_CALC):
    `Press "Set up the calc" under Settings, Checks in the AshLight
    window. It installs the calc and turns it on.` (RUN-NO-DEAD-ENDS: the
    Checks row's button, never a script)
  - unavailable (fail): `The calc could not start. <FALLBACK>`; fix
    `FIX_CALC_SETUP`
  - error (note): `The last calculation returned an error, so that item
    check used your stat weights.`
- log lines understood (`LABEL_LINES` `Log lines understood`):
  - pass (`LINES_PASS`): `Yes. AshLight understands the game log.`
  - fail (`LINES_FAIL`): `AshLight read <n> game log lines in a row and
    understood none of them. Zone, level and death counts stop
    updating.`; fix (`LINES_FIX`): `Set the game's language to English:
    AshLight reads English game text only. If it is already English, a
    game update may have changed the log, and an AshLight update will
    follow.`
- restarts (`LABEL_RESTARTS` `Restarts`; shown only from 3 restarts in
  24 hours):
  - fail (`RESTARTS_TEXT`): `AshLight restarted itself <n> times in
    the last 24 hours, last at <HH:MM> (<reason words>).`; fix
    (`RESTARTS_FIX`): `AshLight keeps running by itself. To help find
    the cause, copy this report and add it to a new issue on the AshLight
    issues page.`

- setup card facts line (`SETUP_PROMISE`, web/setupcard.js the same): `Read only. Play in Windowed Fullscreen.` One row, at most 52 characters; it drops with the promise line where the setup budget is tight. Replaces "Read only. AshLight never touches the game."; the no-touch promise lives in the README and About.
- setup card ask line (`SETUP_ASK`, server/al/playcards.py and web/setupcard.js the same): `AshLight follows your game through its log file.` No colon and no "read": the promise line is the one place that says read only (UX-46-P3, review P3-4). Replaces "Let AshLight read the game's log, read only:".
