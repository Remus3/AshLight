# Common issues

Start here: open the dashboard's Settings tab and look at the Checks list.
Every check that needs a fix says what to do. Copy report copies a short
plain-text report with no file paths, names, contact or chat in it; paste it
where you ask for help.

Some fixes differ by how you got AshLight. An installed copy came from the
one install line in the README; it lives in its install folder,
`%LOCALAPPDATA%\Programs\AshLight` unless you picked another, with your
settings in its `data` folder. A source copy is a folder of AshLight's source
code that you set up yourself.

## The dashboard says there is no Client.txt path

AshLight does not search your drives for the game's log file. Type the Path
of Exile 2 game folder, or the full path to Client.txt (it is in the game's
`logs` folder), under Settings, Reading and web data, then press Use.
AshLight remembers it for next time.

If the path in your settings is missing, the game may have moved: type the
new folder the same way. If the file is not there yet, start the game once so
it writes Client.txt; AshLight reads it as soon as it appears.

## The dashboard says "not reading Client.txt"

You have not allowed it yet. Press "Allow reading Client.txt" on the Play tab.
You can stop it again at any time with "Stop reading Client.txt".

## Checks says AshLight is not reading Client.txt

A part of AshLight stopped.

- Installed copy: quit AshLight from the tray icon, then start it again from
  the AshLight Start Menu shortcut.
- Source copy: quit AshLight from the tray icon, then start it again from its
  shortcut. Without the shortcut (no Node.js), run `scripts\run.ps1` in the
  AshLight folder; it starts only the parts that are not already running.

## "can't reach AshLight"

AshLight itself is not running. Start it again from its Start Menu shortcut.

## "open AshLight from the link it showed at start"

The page was opened without its one-time access link. Use the AshLight window,
or open the link AshLight showed when it started.

## "log quiet, still reading - game closed or AFK?"

Nothing to fix. The game has written nothing to its log for 20 minutes, so it
may be closed or you are away. The overlay hides itself and comes back with
the next log line.

## The overlay does not show over the game

- Play in Windowed Fullscreen; the overlay cannot sit on top of exclusive
  fullscreen.
- Check that Show in-game overlay is ticked in the tray menu.
- Try Restart overlay in the tray menu.

## The item check key does nothing

Another app holds the key. Pick a different item check key with Change a
key under Settings, Keys. No restart is needed. The same goes for
the overlay key.

AshLight does not copy for you. Hover the item in the game, press Ctrl+C, let
go of Ctrl, then press the item check key. If the clipboard is empty, the card
says "Copy the item first".

## The game does not list my loot filter

AshLight sends the file to your downloads (a browser may ask you where to save
it). It never puts the file in a game folder, so you move it yourself.

1. In the game, use its own filter folder button. Move the file into the
   folder that opens.
2. No button? Open your Documents folder, then `My Games\Path of Exile 2`.
3. Put the file straight into that folder: not in a subfolder, and not in
   `onlinefilters`.

If you added AshLight's blocks to your own filter, the new file is named after
yours with `-ashlight` added, such as `My filter-ashlight.filter`. A later copy
may also have a number, such as `My filter-ashlight (1).filter`. Look for that
name in the game.

`ashlight.filter` is an add-on for your own filter. Add this line near the top
of your filter: `Import "ashlight.filter" Optional`. Then pick your own filter
in the game. If your downloads already had that file, the new one may have a
number in its name, such as `ashlight (1).filter`. Rename it to
`ashlight.filter`, and let it replace any older copy in the game's folder.

## How to use the .build file in the game

There are two ways:

- Move it yourself: open your Documents folder, then
  `My Games\Path of Exile 2\BuildPlanner`.
- Upload the file on Grinding Gear Games' website.

If you can't find that folder, use the website.

AshLight has not yet confirmed that the game loads its filter or `.build`
files. If one does not work, go to Settings, Checks. In the "Tried in game"
card, write what the game showed and press Refused.

## No prices

- An installed copy has no prices yet; only a source copy fetches poe.ninja
  prices for now. For a trade link you open instead, tick "Show trade links"
  under Settings, Appearance and tools.
- Prices need web data. Tick "Use web data" under Settings, Reading and web
  data.
- A contact there is optional; without it AshLight names its issues page in
  each request.
- If prices still do not come, check this computer's internet connection.
  AshLight tries again by itself.

## Game data is missing or old

AshLight fetches it by itself while web data is on, at most once a day. If it
stays missing or old, check this computer's internet connection.

## Build numbers are missing from item checks

The optional calc component is off or needs a fix.

- Installed copy: in the AshLight window, press "Set up the calc" under
  Settings, Checks; that one step installs the calc again and turns it on.
- Source copy: press the same button in the AshLight window. In a browser
  dashboard the button is not there: run `scripts\setup.ps1 -TcCalc` in the
  AshLight folder instead.

## Other accounts on this computer can change AshLight's files

- Installed copy: quit AshLight from the tray icon and start it again from
  the AshLight Start Menu shortcut; at every start it makes its `data` folder
  private again. If Checks still names a folder, paste the install line again
  (it repairs in place), or right-click the install folder, open Properties,
  then Security, and take away Write from Everyone, Users and any other
  person's account.
- Source copy: run `scripts\setup.ps1` again. If Checks still names the
  AshLight folder, run `python -m server.al.acl apply .` in the AshLight
  folder.

## Port 8960 is taken by another program

Pick port 8976 or 8977, then quit AshLight from the tray icon and start it
again from its shortcut:

- Installed copy: set "port" in `data\local.json` in the install folder.
- Source copy: set "port" in `config\local.json` in the AshLight folder, or
  start once with `scripts\run.ps1 -Port 8976`.

Next: [FAQ](faq.md).

---

This product isn't affiliated with or endorsed by Grinding Gear Games in any way.
