# Desktop Cat 🐈

A playful cat that lives on your desktop, for **Ubuntu (Linux)** and **Windows**.

The cat walks along the top of your taskbar, naps, grooms, stretches and
chases toys. It is drawn in code, so it stays sharp at any size and needs no
image files.

![poses](docs/poses.png)

## What it does

| You do | The cat does |
| --- | --- |
| **Click** it | Purrs, with little hearts. Pet it too much and it hisses and runs off. |
| **Drag** it | Dangles by the scruff. Let go to drop it, or flick the mouse to throw it. |
| **Double-click** it | Meows and hops. |
| **Right-click** it | Opens a menu: feed, nap, change coat, rename, remove, plus everything in the tray menu. |
| **Toss a yarn ball** | Chases and bats it around. You can drag and throw the ball as well. |
| **Drop a fish** | The nearest cat runs over and eats it (and gets its energy back). |
| **Laser pointer** | A red dot follows your mouse. Cats stalk it, wiggle, and pounce or jump at it. |
| Leave it alone | Walks, sits, grooms, gets the zoomies, gets sleepy and naps (Zzz). |

You can have up to 12 cats in 7 coats: orange tabby, black, grey tabby,
white, tuxedo, calico and siamese. Cats, names and size are remembered between
runs. Use **Start at login** in the menu to have the cat come back after
every reboot.

The tray icon has the full menu. A single click on it makes every cat say
hi; a double click drops a fish.

## Install

Download the latest build from the repository's **Releases** page, or from the
artifacts of the **Build** workflow run on the **Actions** tab.

### Ubuntu / Debian

```bash
sudo apt install ./desktop-cat_1.0.0_amd64.deb
```

Then start **Desktop Cat** from the app menu, or run `desktop-cat`.
If you'd rather not install a package, unpack `desktop-cat_*_linux_amd64.tar.gz`
and run `desktop-cat/desktop-cat`.

Notes for Linux:

* **Wayland** (the Ubuntu default) doesn't let apps place their own windows, so
  Desktop Cat runs through XWayland automatically. Nothing to set up.
* The tray icon needs a desktop with a system tray. On Ubuntu that's the
  built-in "Ubuntu AppIndicators" extension. Without a tray, right-click a cat
  for the menu.
* Transparency needs a compositor. GNOME, KDE and Cinnamon all have one.

### Windows 10 / 11

Run `DesktopCat-Setup-1.0.0.exe`. You can also use the portable
`desktop-cat_1.0.0_windows_x64.zip`: unzip it and run `desktop-cat.exe`.
Windows SmartScreen may warn because the build isn't code-signed. Choose
**More info → Run anyway**.

## Desktop Lion edition

![Desktop Lion poses and coats](docs/lions.png)

The same app with lions instead of cats: a shaggy mane, round ears, a tufted
tail, and roars instead of meows. Five coats: **Lion**, **Lioness**,
**White lion**, **Black-maned lion** and **Red-maned lion**. Everything else
works the same (petting, yarn, fish, laser pointer, throwing, naps, tray menu).

On Windows, run `DesktopLion-Setup-1.0.0.exe` or unzip
`desktop-lion_1.0.0_windows_x64.zip` and run `desktop-lion.exe`. It installs
separately from Desktop Cat and keeps its own settings, so you can have both.

From source, set `DESKTOP_PET_EDITION=lion`:

```bash
DESKTOP_PET_EDITION=lion python -m desktop_cat          # Windows: set DESKTOP_PET_EDITION=lion
```

## Run from source

```bash
python3 -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m desktop_cat
```

Command-line options:

```
desktop-cat [--add-cat] [--coat orange|black|grey|white|tuxedo|calico|siamese] [--reset]
```

Only one copy runs at a time. Launching it again with `--add-cat` adds a cat
to the running copy.

On Ubuntu, Qt needs a few X libraries if they're not there already:

```bash
sudo apt install libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libegl1
```

## Build the packages yourself

Every push runs `.github/workflows/build.yml`, which runs the tests and builds:

| Runner | Output |
| --- | --- |
| `ubuntu-22.04` | `desktop-cat_<ver>_amd64.deb`, `desktop-cat_<ver>_linux_amd64.tar.gz` |
| `windows-latest` | `DesktopCat-Setup-<ver>.exe` (Inno Setup), `desktop-cat_<ver>_windows_x64.zip`, and the same for Desktop Lion: `DesktopLion-Setup-<ver>.exe`, `desktop-lion_<ver>_windows_x64.zip` |

Pushing a tag like `v1.0.0` also attaches these files to a GitHub Release.

To build locally:

```bash
pip install -r requirements-dev.txt
bash packaging/linux/build_deb.sh          # on Ubuntu
```

```powershell
pip install -r requirements-dev.txt
powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1   # on Windows
powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1 -Edition lion   # Desktop Lion
```

PyInstaller can't cross-compile, so build each package on its own OS.

## Project layout

```
desktop_cat/
  main.py        entry point, single-instance handling
  playground.py  the world: clock, screens, cats, toys
  cat.py         cat behaviour (state machine + physics)
  toys.py        yarn ball, fish, laser dot
  render.py      all drawing (cat poses, toys, effects, icon)
  palettes.py    coat colours
  sprite.py      transparent always-on-top window
  menu.py        tray icon and menus
  settings.py    settings file and start-at-login
packaging/       PyInstaller spec, .deb script, Inno Setup script
tools/           icon generator
tests/           headless tests (pytest)
```

Settings live in `~/.config/desktop-cat/settings.json` on Linux and
`%APPDATA%\DesktopCat\settings.json` on Windows.
