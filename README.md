# The Legend of Zelda for Atari ST

A port of Zelda 1 to the Atari ST. It's written in 68000 assembly and runs as a normal TOS `.PRG` on an ST with 512 KB of RAM or more (320x200, 16 colours). I run it on my 520 STFM and in Hatari.

There is no game data in this repo. You have to bring your own ROM and put it in `ext/Original.nes`. The graphics, rooms, music and texts are all read from it when you build. The ROM is gitignored and should never be committed.

**What's new:** see the [changelog](CHANGELOG.md) (latest version: Z-130).

I'm making this together with an AI (Claude, from Anthropic). I decide what to build and what to fix, Claude writes most of the code and the tools. The behaviour follows aldonunez's disassembly of the original, which is in `src/`.

## Status

The First Quest is complete: the whole overworld, all nine dungeons, Ganon, Zelda and the credits, every item, title and story, file select, death and continue, saving to `ZELDA.SAV` and the music. It has been played through from the first cave to Zelda on an Atari 520 STFM with a joystick, and Link walks and goes through doors frame for frame like the original. Turns are the one place it differs on purpose: Link always finishes his 8-pixel step before he turns, so a turn never pulls him back. The Second Quest is in too but has had less play, so expect bugs there. There is a short list of what is left in [`atari_st/PLAN.md`](atari_st/PLAN.md).

The Second Quest starts when you make a file called ZELDA (like the original), or when you finish the game. The `.PRG` is about 270 KB; the title, story, credits and file menu data is in `INTRO.DAT` and each dungeon's data is in a file of its own (`LEVEL1.DAT` ... `LEVEL9.DAT`, and `LEVEL1Q.DAT` ... `LEVEL9Q.DAT` for the Second Quest) that the game reads when you go in. They live in a folder called `DATA` next to the `.PRG`, as on the disk the build makes. It fits a 512 KB ST: it needs about 390 KB free after loading and a 520 STFM has about 407 KB. If there is not enough memory it says so and exits.

## Controls

| Key | Action |
| --- | --- |
| arrow keys, `W` `A` `S` `D`, joystick | walk |
| joystick fire, `Ctrl` or `Shift` | the sword (the box marked FIRE, CTRL or SHFT on the status bar: the key used last) |
| `Space` or `Alternate` | the item in the box marked SPACE: bombs, boomerang, candle, bow, recorder, food, potion or rod |
| `Tab` | the inventory screen (Left/Right or the joystick choose the item for Space, `Tab` goes back) |
| `Help` | How to play: the keys, on a page of their own (any of the fire keys, `Return` or `Help` closes it) |
| `Esc` | pause: the keys, then QUIT WITHOUT SAVING, SAVE AND QUIT, BACK TO TITLE or BACK TO GAME (Up/Down and Return, or Esc again to go back) |
| `T` | debug: show the room id on the ribbon, `RM-37` (`CL-xx` in a cellar); press again to hide it |

A new character sees the How to play page before the first screen. The disk also carries `CONTROLS.TXT`, the same list as a text file (Show it from the desktop).

On the name screen you can type the name on the keyboard. Return moves the heart down to END, and Return again saves the new character.

## What's on the disk

```
ZELDAST.PRG     the game
CONTROLS.TXT    the keys
README.TXT      these instructions, for the ST
DATA\INTRO.DAT  the title, story, credits and file menu
DATA\LEVEL1.DAT ... LEVEL9.DAT, LEVEL1Q.DAT ... LEVEL9Q.DAT
                one file for each dungeon of both quests
```

The game reads the data files while you play, from the folder `DATA` next to `ZELDAST.PRG`, so leave the folder where it is and keep its name.

- **From the floppy:** open drive A on the desktop and double-click `ZELDAST.PRG`. The game saves to `ZELDA.SAV` next to `ZELDAST.PRG`, so keep the disk writable if you want to keep your progress.
- **From a hard disk:** copy `ZELDAST.PRG` and the whole `DATA` folder into a folder of your own, as they are on the disk (`ZELDA\ZELDAST.PRG`, `ZELDA\DATA\INTRO.DAT`, ...). `ZELDA.SAV` is made next to `ZELDAST.PRG`.
- **Coming from an older version (before 1.05):** those had the `.DAT` files next to `ZELDAST.PRG`. If the game says it cannot find a file, make a folder `DATA` next to `ZELDAST.PRG` and move the `.DAT` files into it, or copy the new `DATA` folder from the disk. Saved games still work: leave `ZELDA.SAV` next to `ZELDAST.PRG`.

## Build

The output is `atari_st/build/ZELDA.st`, a floppy image with the game on it. You build it on Linux, or on Windows through WSL (there is no native Windows `make` or m68k toolchain, and I have not tested one). Pick your platform below, then do the ROM steps.

### What you need

| | needed | what for |
| --- | --- | --- |
| Python 3 | yes | the tools that turn the ROM into ST data |
| `make` | yes | runs the build |
| GNU m68k binutils (`m68k-linux-gnu-as`, `ld`, `objcopy`, `nm`) | yes | assembles and links the 68000 code |
| Your ROM at `ext/Original.nes` | yes, for a `.PRG` | every picture, room, text and sound comes from it |
| `pip install py65` | no | without it the game is silent (the sound bank is ripped from the ROM's own sound engine) |
| Hatari and a TOS image (EmuTOS 1.4 512k, or TOS 1.04) | no, only to run it | an emulator to play it, and `make check` uses them for the golden frames |
| `pip install machine68k` | no | extra tests of the music player |

The ROM I build and test with is *The Legend of Zelda (Europe) (Rev 1)*: 131,088 bytes, SHA-1 `4a29a5157f1948b2b8c25978ce6d9ff7a3c14708`. I don't know how other dumps behave. You are responsible for being allowed to have the ROM.

### Linux (Debian / Ubuntu)

1. Install the tools:
   ```sh
   sudo apt-get install git make python3 python3-pip binutils-m68k-linux-gnu
   ```
   On other distributions look for a `binutils` package for the target `m68k-linux-gnu` or `m68k-elf` (on Arch Linux, `m68k-elf-binutils` from the AUR). The `m68k-atari-mint` binutils are not a substitute, the old 2.30 in them rejects the `.section` lines in the source.
2. Optional, for the sound bank: `pip install --break-system-packages py65` (or use a virtual environment).
3. Get the code: `git clone https://github.com/georgeflower/zelda1-atarist.git` and `cd zelda1-atarist`.
4. Continue with [Build the game](#build-the-game).

### Windows with WSL (manual, in a terminal)

The build itself runs in Linux inside WSL; Windows only supplies the terminal and, if you like, the emulator.

1. Install WSL with Ubuntu, once. In PowerShell run as administrator:
   ```powershell
   wsl --install -d Ubuntu
   ```
   Restart if it asks, and make the Ubuntu user it asks for. Open the "Ubuntu" app (or `wsl` in PowerShell) for the steps below.
2. In Ubuntu, install the tools, same as on Linux:
   ```sh
   sudo apt-get update
   sudo apt-get install git make python3 python3-pip binutils-m68k-linux-gnu
   ```
3. Clone the repository **inside** WSL, in your Linux home (`~/zelda1-atarist`), not under `/mnt/c/...`:
   ```sh
   cd ~
   git clone https://github.com/georgeflower/zelda1-atarist.git
   cd zelda1-atarist
   ```
   It is much faster there, and the shell scripts keep their Unix line endings. If you did clone with Windows git, `bash` stops on `\r` errors; either clone again inside WSL, or run `git config core.autocrlf false` and check out the files again.
4. Optional: `pip install --break-system-packages py65`.
5. Put the ROM in place (see [Build the game](#build-the-game)). From Windows Explorer you can open `\\wsl$\Ubuntu\home\<you>\zelda1-atarist\ext` and drop it there, or copy it from the Windows side: `mkdir -p ext && cp /mnt/c/Users/<you>/Downloads/zelda.nes ext/Original.nes`.
6. Build as in [Build the game](#build-the-game), then play with the Windows version of Hatari (see [Running it](#running-it)): the file is at `\\wsl$\Ubuntu\home\<you>\zelda1-atarist\atari_st\build\ZELDAST.PRG`.

The tests of the Python tools (not the build) also run with a plain Windows Python 3 from PowerShell: `py -m unittest discover -s atari_st\tests`.

### Windows with Visual Studio Code (or Visual Studio) and WSL

This is the setup I use. The editor is only a window onto the same WSL toolchain, so you need steps 1-2 of the previous section first (WSL, Ubuntu, `make`, `python3`, `binutils-m68k-linux-gnu`). The compiler is not Visual Studio's, and MSVC/MSBuild can not build this: it is 68000 assembly with GNU binutils.

1. Install [Visual Studio Code](https://code.visualstudio.com/) and its **WSL** extension (`ms-vscode-remote.remote-wsl`). Optional: the Python extension.
2. In Ubuntu: clone the repository into your Linux home as in step 3 above.
3. Open the folder in VS Code from the Ubuntu terminal: `code ~/zelda1-atarist`. The bottom left corner now says "WSL: Ubuntu".
4. Put the ROM at `ext/Original.nes` (drag it into the `ext` folder in the Explorer pane, or use `cp`).
5. Open a terminal in VS Code (`` Ctrl+` ``). It is a Linux shell in the repository, so the commands below are the same as on Linux.

Full Visual Studio 2022 works the same way, as an editor: open the folder over `\\wsl$\Ubuntu\...` and use a WSL terminal for `make`. It adds nothing to the build, and I have not tried it, so use VS Code if you can.

### Build the game

There is no ready-made `.PRG` in the repository, since it would contain the game's data, and the build stops at the first step if the ROM is missing (all the graphics, rooms, music and texts are read from it, there is no stand-in art).

1. Put your ROM at `ext/Original.nes` in the repository root (make the `ext` folder if it isn't there). `ext/` and `*.nes` are gitignored, it never goes into git. Check it:
   ```sh
   ls -l ext/Original.nes       # 131088 bytes
   sha1sum ext/Original.nes     # 4a29a5157f1948b2b8c25978ce6d9ff7a3c14708
   ```
   (Windows PowerShell: `Get-FileHash -Algorithm SHA1 ext\Original.nes`.) The same data can instead be given as the extracted blocks in `bin/`; the file is the easy way.
2. Build the game:
   ```sh
   make -C atari_st
   ```
   It reads the ROM, builds the data in `atari_st/build/generated/`, assembles, links, checks that every branch reaches its target and puts it all on `atari_st/build/ZELDA.st`, a 720 KB floppy image (for a real drive, a Gotek or an emulator): `ZELDAST.PRG` (about 300 KB), `CONTROLS.TXT` and `README.TXT` in the root, and `INTRO.DAT` and the 18 `LEVEL*.DAT` (packed, about 225 KB together) in the folder `DATA`. Open the disk on the desktop and run `ZELDAST.PRG`. (The loose files are in `atari_st/build/` and `atari_st/build/generated/` on the way.) A rebuild only redoes what changed. `make -C atari_st clean` removes `atari_st/build`.
3. Optional, to check your work: `make -C atari_st check` runs the unit tests, verifies the generated data, checks the `.PRG` header and runs the golden frames. The golden frames need Hatari and an EmuTOS image in the `TOS` environment variable; without them they are skipped.

The Makefile finds the binutils as `m68k-linux-gnu-*` (Debian, Ubuntu) or `m68k-elf-*` (Arch: the AUR package `m68k-elf-binutils`) by itself. If a tool has another name or lives somewhere else, give it to make: `make -C atari_st all TOOLCHAIN_PREFIX=m68k-none-elf- PYTHON=python`.

**NTSC / 60 Hz:** with a USA ROM (*The Legend of Zelda (USA)*, PRG0 tested: SHA-1 differs from the one above, that is expected) build with `make -C atari_st NTSC=1`. The game then switches the ST to 60 Hz, a PAL one too (and back when it ends), and the game and the music run at the speed of the NTSC NES, one step a frame (the default build plays at the PAL speed everywhere), and the music's pitches are converted with the NTSC clock. Give `NTSC=1` to every `make` (`make -C atari_st NTSC=1` alone builds it all). Details in [atari_st/README.md](atari_st/README.md#ntsc--60-hz-option).

### Running it

You need an ST with 512 KB of RAM or more, real or in an emulator, and a TOS image for the emulator: [EmuTOS](https://emutos.sourceforge.io/) 1.4 (the 512k version) is free. Hatari is on [hatari-emu.org](https://hatari-emu.org/) (also as a Windows build) or `sudo apt-get install hatari`.

```sh
make -C atari_st
hatari --tos /path/to/etos512us.img --machine st --memsize 1 --disk-a atari_st/build/ZELDA.st
```

Open drive A on the desktop and double-click `ZELDAST.PRG`. The save file `ZELDA.SAV` is written next to it, on the disk. The same thing can be done from the Hatari menus (F12): set the TOS image, 1 MB of RAM (512 KB is enough too) and the disk in drive A. To run it from a hard disk or a GEMDOS drive folder instead, copy the disk's files over as they are: `ZELDAST.PRG` with the folder `DATA` beside it. `make -C atari_st dist` puts those files in a folder ready to copy, `atari_st/build/dist`, and zips the same folder as `atari_st/build/ZELDA.zip`, to unpack on the ST (fetched over FTP, say) or anywhere else. On Windows give the paths in Windows form.

`atari_st/README.md` has more on the tools, the test harness and how the build works inside. The `build.ps1` and `util.ps1` in the root belong to the original disassembly (they rebuild the NES ROM with ca65), not to the Atari ST port.

## Layout

- `atari_st/` - the port: 68000 source, the tools that turn the ROM into ST data, tests and a headless Hatari harness
- `src/` - the original Zelda 1 disassembly, used as the reference
- `ext/` - where your ROM goes (gitignored)
- `AGENTS.md` - notes for AI assistants working on the project (`CLAUDE.md` only points to it)

## Credits

Based on aldonunez's labelled Zelda 1 disassembly and camthesaxman's zeldasource. The zeldadungeon.net walkthrough was used for checking levels and items. Zelda is Nintendo's; this is a fan project and has nothing to do with them.
