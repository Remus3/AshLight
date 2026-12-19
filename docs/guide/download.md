# Download

AshLight is a free companion for Path of Exile 2 on Windows. It runs on your
own computer and only reads; it never touches the game.

## Is there a release?

Yes. Open Windows PowerShell as yourself (not with "Run as admin") and paste
the one line from the README's [Install (Windows)](../../README.md#install-windows)
section. It downloads the installer of the latest release, checks every file
against the release's checksums and installs AshLight for your user only.
You need no Python or Node.js of your own, and nothing costs money.

Every version is listed on the releases page.
AshLight releases appear at github.com/Remus3/AshLight/releases.

## What you need

- Windows 10 or 11 and about 400 MB of disk.
- Path of Exile 2 from Steam, played in Windowed Fullscreen if you want the
  overlay on top of the game.

## Install from source

For developers, or to run the newest code. You also need:

- Python 3.11 or newer. For a new install take 3.13 or newer: python.org no
  longer offers a Windows installer for 3.11 or 3.12.
- Node.js 22.12.0 or newer from nodejs.org, only if you want the desktop client and the
  in-game overlay. Without it you still get the dashboard in your browser.

1. Get a copy of the AshLight source code onto your computer: on the
   repository page, use the green Code button (Download ZIP) and unpack it,
   or clone the repository with git if you have it.
2. Open PowerShell in that folder (in File Explorer, click the address bar,
   type `powershell`, press Enter) and run the one setup command from the
   [Quick start](quick-start.md).
3. Start AshLight from the "AshLight" shortcut that setup puts in the Start
   Menu and on the desktop.

Setup is safe to run again: a finished step is skipped and your settings are
kept. To update a source copy later, quit AshLight, get the newer source, run
setup again and start it from the shortcut. An installed copy updates itself
while web data is on (see the README's [Update](../../README.md#update)).

## What you do not need

- No game account login, password or session cookie. AshLight never asks.
- No internet connection for the live log features. Prices and game data need
  the "Use web data" switch, which is off until you turn it on.

Next: [Quick start](quick-start.md).

---

This product isn't affiliated with or endorsed by Grinding Gear Games in any way.
