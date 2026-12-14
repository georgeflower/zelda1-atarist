# Changelog

What changed between versions of the Atari ST port, for players, newest at the top. From Z-128 on
a version is the number of the disk image it came out on (Z-###); before that the author named
them 1.02 to 1.05.

## Z-134

- Keese beat their wings as fast as they fly, as on the NES: the wings slow down as a keese
  slows down and stop when it rests. Before, they flapped at the same pace all the time,
  even sitting still.
- Monsters start where they do on the NES. The game goes on round its list of starting
  spots from one screen to the next, instead of starting over every time, so the same
  screen does not always put a monster in the same place (often right in front of Link).
- Monsters no longer all make straight for Link: as on the NES, every so often they head
  for somewhere else for a moment, and each one sets off the way the NES sends it.

## Z-133

- During the scroll from one dungeon room to the next, Link is no longer drawn over the
  door frame: as on the NES, he is not shown while the rooms slide, and then comes out of
  the doorway, the wall hiding him until he is through.

## Z-132

- Link no longer flickers while the screen scrolls through a dungeon door, nor while he
  walks in through the doorway afterwards.
- No more hitch when Link walks into a room with shutters, or when a shutter, a locked door
  or a bombed wall opens: only the doorway is drawn again, not the whole room.

## Z-131

- Going into a cave or a dungeon by its black doorway is as on the NES: the music stops, the
  stairs sound plays and Link sinks into the doorway, then the screen is black for half a
  second while the new room is drawn. Coming out, he rises out of the doorway the same way.
  Stairs still take him at once, as they do on the NES.

## Z-130

- Link turns as he did before the November disks: let go part-way through a step and he
  walks on to the next square's edge, and a turn part-way through a step always finishes
  the step forward first. On the NES he stops where he is and a turn can pull him back a
  few pixels, which felt like a jerk.

## Z-129

- Each screen of the file menu shows its keys on the bottom line (TAB NEXT, RETURN DONE and
  so on), so a new player knows how to get past typing a name.

## Z-128

From krs's third report and his patches (the 1.04 beta at 60 Hz on his 1040 STFM), each checked
against the NES:

- Link walks the full 32 pixels into a room through a shutter (16 through an open or
  locked door), as on the NES, so the shutter shuts behind him and not on top of him.
- RETRY after a death goes back to the file menu without saving, as on the NES: the
  character you pick there starts again from your last save. Before it loaded the save
  and put Link straight back at the start of the dungeon he died in, or of the
  overworld, and the death he just had was counted on the menu though it was not saved.
- The Esc menu has a fourth line: BACK TO TITLE leaves the game as the last save has it
  (nothing is written to ZELDA.SAV, what you did since is dropped) and puts the title screen
  back instead of the desktop; from there Start gives the file menu with the characters as the
  disk has them.
- A cleared room's shutters are shut whenever Link comes in, by any door, and open again a
  moment later, as on the NES. Before, they were only shut when he came in by one of them.
- A room whose shutter opens with a push block shuts it again when Link comes back, and the
  block has to be pushed again, as on the NES. Before, one push opened it for good.
- A like-like that has swallowed Link is no longer knocked back by his sword (it jumped away
  and back).

Also:

- `make dist` is back: the game's files in a folder (with `DATA` inside) and as a zip, for
  copying to a hard disk or unpacking on the ST.

## 1.05

- The data files are in a folder called DATA on the disk: only ZELDAST.PRG and
  CONTROLS.TXT are left in the root. If you run the game from a hard disk with the files
  of an older version, put INTRO.DAT and all the LEVEL*.DAT files in a folder DATA next
  to ZELDAST.PRG. The save file ZELDA.SAV stays where it was, next to the program.
- README.TXT on the disk says what is on it and how to run the game from the floppy or
  from a hard disk.
- The white and the magical sword have a white blade again, and the overworld's ground has
  its own colour again, as on the NES. The grey blade and the darker ground were for a
  monitor that showed the blade and the sand as the same colour; on a good one they were
  never the same.
- Building it: plain `make` now makes the floppy image and nothing else; `make dist` is
  gone.

## 1.04

From krs's second report (the 1.02 beta at 60 Hz on his 1040 STFM). Not yet tried on real
hardware.

- A like-like that has swallowed Link no longer keeps taking a heart from him every
  moment. On the NES it bites once and then waits while he hacks his way out; on the ST
  it went on biting, which with the wooden sword meant certain death.
- Link is no longer invisible at the top of the screen after scrolling down: the part of
  him inside the play area is drawn.
- Link carries his shield when facing down, and the magic shield shows from the front and
  the side, as on the NES.
- A dungeon shutter Link walks in through stands open until he is in the room and then
  shuts behind him. In a room already cleared it shuts and opens again, as the NES does.
- A pushed block slides without jumping back to where it started for a moment, and Link
  stays behind it instead of walking into it.
- The key a skeleton carries no longer lies on its own spot before the skeleton appears:
  it is on the skeleton's puff of smoke.
- Hitting a monster without killing it makes the "hit" sound.
- Dying in a room and continuing no longer leaves that room's last monsters missing.
- A zol hit after the boomerang stunned it runs from the blow at once.
- The bomb icon on the status bar is blue, as on the NES.
- A new character's name can be typed on the keyboard: letters, digits, the space and
  the board's signs, in your own keyboard's layout, with Backspace to rub out. Return
  moves down to END, and Return again saves the character. The arrows and Ctrl still
  pick letters from the board.
- The last pause of the story, before the title comes back, is as long as on the European
  NES (2.4 seconds instead of 1.1; the American cartridge has the short one). The intro
  now takes as long as on the NES, so the title song plays the same stretch of its loop
  before it starts again.
As on the NES (not changed): Level 4's gels and like-likes never drop anything; a vire
with one of its keese killed stays away; an armos frozen by the clock cannot be hit;
the ladder does not work over the water at the white sword's screen.

## 1.03

- The item box on the status bar is as wide as the sword box: its lines stand as far apart
  as the ones under CTRL, centred under the word SPACE.
- In a dungeon, Link goes in under the outer wall when he walks out through a doorway.
  Before, he was drawn on top of the bricks.

## 1.02

Mostly from players' reports: two comments on Reddit, and krs's test of the beta at 60 Hz
on a 1040 STFM. The fixes in the second list have not yet been tried on real hardware.

### Controls and screens

- Either Shift swings the sword, as well as Control and the joystick button. The sword
  and an item can now be used with one hand on the keyboard (W A S D, Shift and Space).
- The status bar names the ST's keys instead of the NES's buttons: SPACE over the item
  box and FIRE, CTRL or SHFT (whichever you pressed last) over the sword box.
- A How to play page lists the keys. The Help key opens it, and a newly registered
  character sees it once before the first screen.
- The Esc page lists the keys above the quit question.
- The inventory screen says USE SPACE FOR THIS instead of USE B BUTTON.
- CONTROLS.TXT, the keys as plain text, is on the disk and in `make dist`.

### Fixes

- Link is knocked back the moment he is hit. Before, he stayed put until you walked again,
  sometimes straight into another monster.
- The title music no longer drifts out of step with the pictures when the intro is left
  running. It starts again each time the intro comes back to the title, as on the NES.
- Zols split as they do on the NES. A blow along their path sends them running until
  they hit something, and the two gels come out of a puff of smoke and slide apart.
  Walls stop the slide. Before, both landed on the square below at once, often on Link.
- The outline of the Triforce on the inventory screen has no gaps.
- How to play no longer appears on every load of a game saved before the first sword.
- Link no longer vanishes when he stands on the rupees in the money making game. Caves
  are now drawn off-screen first, as the rest of the game is.
- The room number (the T key) has moved under LEVEL-n, so it no longer runs into SHFT.
- A desk accessory's screen saver (XCONTROL's, for one) can no longer black out the
  game in the middle of play, or leave the game's colours on the desktop afterwards.
  The game switches off the accessories' per-frame routines while it runs and gives
  them back when you quit.

### Building

- The NTSC build (`NTSC=1`) switches a PAL ST to 60 Hz while the game runs and back
  again on the way out.
- The Makefile finds Arch Linux's `m68k-elf-` binutils as well as Debian's and Ubuntu's
  `m68k-linux-gnu-`.
- `make dist NTSC=1` on its own builds everything. `make dist` or `make disk` without
  `NTSC=1` after an NTSC build now warns that it is about to rebuild the PAL version.

### As on the NES (not changed)

- An armos statue hurts Link while it is waking up.
- A zol's gels end up one row lower than where it split, sometimes inside a block.
