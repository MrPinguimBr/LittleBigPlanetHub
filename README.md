<div align="center">

<img src="hub/icon.png" width="128" alt="LittleBigPlanet Collection">

# LittleBigPlanet Collection

**The LittleBigPlanet recompilations on Linux and Windows, without the RPCS3 emulator.**

One app to install, build, play and back up the native PC ports of LittleBigPlanet 1, 2 and 3,
LittleBigPlanet Karting and the LittleBigPlanet Hub, all from your own copy of the games.

<a href="https://recomplauncher.com"><picture><source media="(prefers-color-scheme: dark)" srcset="https://recomplauncher.com/assets/press/launcher/badge-light.svg"><img alt="Get it on RecompLauncher" src="https://recomplauncher.com/assets/press/launcher/badge-dark.svg" height="48"></picture></a>

[![Release](https://img.shields.io/github/v/release/MrPinguimBr/LittleBigPlanetHub?label=release)](https://github.com/MrPinguimBr/LittleBigPlanetHub/releases/latest)
![Linux](https://img.shields.io/badge/Linux-tested-success)
![Windows](https://img.shields.io/badge/Windows-experimental-orange)
[![windows-check](https://github.com/MrPinguimBr/LittleBigPlanetHub/actions/workflows/windows-check.yml/badge.svg)](https://github.com/MrPinguimBr/LittleBigPlanetHub/actions/workflows/windows-check.yml)

[Português (Brasil)](README.pt-BR.md)

</div>

> [!IMPORTANT]
> **No game files are included, and none are downloaded.** You need your own LittleBigPlanet disc
> (a JB folder), its `EBOOT.BIN` decrypted by RPCS3, and the PS3 firmware installed in RPCS3.
> The collection never decrypts anything by itself.

## The games

| | Game | Status |
| :---: | --- | --- |
| <img src="hub/logos/lbp1.png" height="56" alt=""> | **LittleBigPlanet** | ✅ Playable — US (BCUS98148) and Europe (BCES00141) |
| <img src="hub/logos/lbp2.png" height="56" alt=""> | **LittleBigPlanet 2** | 🚧 In progress — boots, menus, Pod and the first level |
| <img src="hub/logos/lbp3.png" height="56" alt=""> | **LittleBigPlanet 3** | ⏳ Coming soon |
| <img src="hub/logos/lbpkarting.png" height="56" alt=""> | **LittleBigPlanet Karting** | 🚧 Work in progress |
| <img src="hub/logos/lbphub.png" height="56" alt=""> | **LittleBigPlanet Hub** | 🚧 Work in progress |

## Features

- 🪟 **An app of its own.** A window that walks you through each step (no browser, no terminal):
  install, link your disc, find the EBOOT and the firmware, build, play. Every path has a
  **Browse…** button.
- 🐧 **Native Linux.** Built with clang and Vulkan in an SDL window, with an on-disk shader cache:
  the worst frame drops from about 85 ms to about 23 ms from the second time on.
- 🎛️ **F1 menu in the game.** Settings, controls, save backups, trophies and pause, drawn over the game.
- 🌍 **Community levels.** The *Levels* tab downloads, one by one, the levels players published up
  to early 2009, from archive.org's preservation copy of the game's servers.
- 💾 **Save backups.** Back up and restore in one click; nothing is ever deleted (the current save
  becomes a backup first).
- 🇺🇸 **US and European discs**, with the game in your language (Brazilian Portuguese included).
- 🚀 **RecompLauncher ready.** Install, set up, play and change resolution, VSync, volume and more
  from [RecompLauncher](https://recomplauncher.com).
- 🔒 **Local only.** The app's engine listens on `127.0.0.1` with a random token, and knows only
  fixed actions: nothing can make it run an arbitrary command.

## Getting it

### With RecompLauncher (easiest)

Install **LittleBigPlanet Collection** from [RecompLauncher](https://recomplauncher.com) and pick:

1. **Your game folder**, the one with `PS3_GAME` in it (extract an `.iso` first).
2. **The decrypted `EBOOT.elf`** (optional): RPCS3 leaves it beside `EBOOT.BIN`, and the collection
   finds it there by itself.
3. **The PS3 firmware** (optional): RPCS3's `dev_flash` folder, only if RPCS3 isn't in its usual place.

The setup step builds the game from your copy (a few minutes the first time) and then Play starts it.

### With the app

1. Download the release for your system from
   [Releases](https://github.com/MrPinguimBr/LittleBigPlanetHub/releases/latest):
   - Windows: `LittleBigPlanetHub-vX.Y.Z-Windows-x64.zip`
   - Linux: `LittleBigPlanetHub-vX.Y.Z-Linux-x64.tar.gz`
2. Unpack it and open the app:
   - Windows: **`LittleBigPlanetCollection.exe`** (it uses Microsoft Edge WebView2, which Windows 10 and 11 have).
   - Linux: **`./lbpcollection.sh`** — and `./lbpcollection.sh --atalho` puts it in your app menu.
3. Follow the steps in the window: **Install → Link the disc → EBOOT → Firmware → Build → Play**.
   In the game, **F1** opens the settings menu.

To decrypt the EBOOT: open RPCS3, *File > Install Firmware* the first time (with the `PS3UPDAT.PUP`
from PlayStation's website), then *Utilities > Decrypt PS3 Binaries* on `PS3_GAME/USRDIR/EBOOT.BIN`.

## Requirements

| | Linux | Windows |
| --- | --- | --- |
| System | Any recent 64-bit distribution (glibc 2.35+) | Windows 10 or 11 |
| To build the game | git, python, clang, cmake, ninja, pkgconf, Vulkan headers, SDL2, glslang, FreeType, Fontconfig, curl | Git, Python 3.10+, Visual Studio 2022 Build Tools (C++), LLVM (64-bit), CMake, Ninja |
| For the app's window | WebKitGTK for Python | Edge WebView2 (built into Windows) |
| GPU | Vulkan 1.2 | Vulkan 1.2 |

CachyOS / Arch:

```sh
sudo pacman -S --needed git python clang cmake ninja pkgconf vulkan-headers vulkan-icd-loader sdl2-compat glslang freetype2 fontconfig webkit2gtk-4.1 python-gobject
```

Ubuntu / Debian, for the app's window: `sudo apt install gir1.2-webkit2-4.1 python3-gi`.

> [!NOTE]
> **Windows support is experimental.** Every change is checked on a real Windows by GitHub Actions
> (install, runtime and port code compile with clang-cl, and the app starts), but the whole game has
> not been built and played on a Windows PC yet. Reports are welcome in
> [Issues](https://github.com/MrPinguimBr/LittleBigPlanetHub/issues).

## What the setup does

This is what you agree to when you tick **Build the game on this PC** in RecompLauncher
(or press Install / Build in the collection's app). Nothing else runs.

1. **Checks your copy.** The game folder must be your own LittleBigPlanet disc (BCUS98148 or
   BCES00141) and the EBOOT must be one RPCS3 decrypted. Nothing is uploaded anywhere.
2. **Downloads the source code** of [LittleBigRecomp](https://github.com/meandmydawgcoco-collab/LittleBigRecomp)
   and its runtime [ps3recomp](https://github.com/sp00nznet/ps3recomp) with Git, at a fixed version,
   and applies this collection's changes (the files in `games/lbp1/patches`).
3. **Makes a Python environment just for this game** (`.venv` inside the game's folder) and installs
   the libraries the EBOOT translator needs into it with pip. Your own Python is not touched.
4. **Translates your EBOOT to C++ and compiles it** with build tools already on your PC. It does not
   install compilers or anything else on your system: if a tool is missing, it stops and says which.
5. **Only if you tick "Community levels":** reads archive.org's copy of the game's level server
   (2.65 GB, 15 to 30 minutes) to make the list for the Levels page.

Everything it writes stays in the game's own folder: the source and the build, the Python
environment, your saves, settings and shader caches. Removing the game in RecompLauncher removes all of it.
It runs nothing in the background and changes no system settings.

## Without the app

Everything also works from a terminal: `./lbp1.sh setup <folder>`, `./lbp1.sh build <folder>` and
`./lbp1.sh play <folder>` (`lbp1.cmd` on Windows).

## What's in here

```
LittleBigPlanetCollection.exe   the app on Windows (in the release zip)
lbpcollection.sh / .cmd         opens the app (Linux / Windows)
lbp1.sh / .cmd                  LittleBigPlanet's program: the same one the app and RecompLauncher use
recomplauncher.json             how RecompLauncher installs, sets up and starts the game
hub/app.py                      the app: the panel in its own window
hub/collection.py               the panel's engine (Python, no dependencies)
games/lbp1/
  lbp1.py                       install, build, play and RecompLauncher's setup step
  game.json                     pinned commits, supported regions
  patches/lbr/                  changes to the game (LittleBigRecomp)
  patches/ps3recomp/            changes to the runtime (ps3recomp)
games/lbp2, lbp3, lbpkarting, lbphub/   coming
```

## Credits

- [LittleBigRecomp](https://github.com/meandmydawgcoco-collab/LittleBigRecomp), the static
  recompilation of LittleBigPlanet. The collection doesn't copy the project: it downloads it from the
  original repository and applies the patches from here.
- [ps3recomp](https://github.com/sp00nznet/ps3recomp) (MIT), the runtime, in the
  [fork LittleBigRecomp uses](https://github.com/meandmydawgcoco-collab/ps3recomp).
- [RPCS3](https://rpcs3.net), which decrypts the EBOOT and provides the firmware.
- Collection by **Mr. Pinguim**.

LittleBigPlanet is a trademark of Sony Interactive Entertainment. This project is not affiliated with
Sony or Media Molecule.
