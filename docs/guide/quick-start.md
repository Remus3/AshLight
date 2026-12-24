# Quick start

From nothing to a live dashboard in four steps. Windows only.

## 1. Set it up

The easy way: paste the one install line from the README's
[Install (Windows)](../../README.md#install-windows) section into Windows
PowerShell. It installs AshLight, adds the shortcut and opens it; go on with
step 3. The rest of this step sets up a copy of the source code instead.

From source you need Python 3.11 or newer (3.13 or newer for a new install). Check it
with `python --version` in PowerShell. If it says Python was not found, or
opens the Microsoft Store, run the python.org installer again and tick "Add
python.exe to PATH" on its first page. Node.js 22.12.0 or newer is only
needed for the desktop client and the overlay. [Download](download.md) says
how to get the source code.

Open PowerShell in the AshLight folder (in File Explorer, click the address
bar, type `powershell`, press Enter). Then run once:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

`-ExecutionPolicy Bypass` applies to this one command only. Your Windows
setting stays as it is.

It checks what you have, makes AshLight's folders and, when Node.js is
installed, sets up the desktop client and puts an "AshLight" shortcut in the
Start Menu and on the desktop. The first setup downloads the desktop
client's packages (about 400 MB of disk in all), so allow a few minutes. A
later run skips every finished step.

## 2. Start it

Click the AshLight shortcut. One click starts everything: the companion window
with the dashboard, a tray icon and the in-game overlay. Closing the window
with X keeps AshLight in the tray; click the tray icon to bring it back.
Right-click the tray icon for the menu, where Quit AshLight stops it.

Without Node.js, or from a terminal:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run.ps1
```

## 3. Say yes to the log

On the Play tab, press "Allow reading Client.txt". AshLight reads the game's
own log file only after you allow it, and the status word at the top right
says "reading Client.txt" while it does. If AshLight has no Client.txt path
yet, type the game folder under Settings, Reading and web data and press Use.

From then on the dashboard and the overlay show your zone and zone timer,
level, deaths and session time, plus incoming whispers and trade requests.

## 4. Check an item

To check against your build, first paste your Path of Building code on the
Build and items tab. Then hover an item in the game, press Ctrl+C, let go of
Ctrl, and press AshLight's item check key (Alt+Shift+E by default). AshLight
does not copy for you: it reads the clipboard once for that press and shows a
verdict for 20 seconds.

The overlay shows and hides with Alt+Shift+A by default. Both keys can be
changed with Change a key under Settings, Keys.

## Optional

- Web data: tick "Use web data" under Settings, Reading and web data (a
  contact there is optional). AshLight then fetches game data by itself. Only a
  source copy fetches poe.ninja prices for now.
- Trade links: "Show trade links" under Settings, Appearance and tools puts a
  trade link you open yourself on item checks. Off by default.
- Full build numbers: installed copy, press "Set up the calc" under Settings,
  Checks; in a source copy, `scripts\setup.ps1 -TcCalc` installs the optional calc
  component (Path of Building PoE2 run unmodified as a separate program).
- Start at logon: installed copy, tick "Start with Windows" in the tray menu or
  under Settings, Appearance and tools; in a source copy, `scripts\autostart.ps1 -Enable` starts AshLight in the tray
  when you log on; `-Disable` turns it off.

To stop AshLight, right-click the tray icon and choose Quit AshLight. An
installed copy updates itself while web data is on (or click Update now
under Settings, About and data) and uninstalls from Windows Settings,
Installed apps: see the README's [Update](../../README.md#update) and
[Uninstall](../../README.md#uninstall). To update or uninstall a source
copy, see the README's
[Update from source](../../README.md#update-from-source) and
[Uninstall from source](../../README.md#uninstall-from-source).

Something not working? See [Common issues](common-issues.md).

---

This product isn't affiliated with or endorsed by Grinding Gear Games in any way.
