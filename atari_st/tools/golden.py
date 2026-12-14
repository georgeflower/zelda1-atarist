#!/usr/bin/env python3
"""Golden-frame regression check: run a fixed set of scenes in Hatari and compare what is on screen.

Each scene starts the game somewhere (a dev build, see `screenshot.py --room/--uw`), runs a fixed number of frames with
optional key presses, and fingerprints the framebuffer plus palette (the `FRAMEHASH` line of screenshot.py). The runs
are deterministic, so a change in the fingerprint means a change in what the game draws or does.

The fingerprints live in `tests/golden/frames/<scene>.txt`, one small file per scene, so two branches that re-record
different scenes never touch the same file. Pictures are not kept in the repository: they would be frames of
Nintendo's artwork. `--png-dir` writes the PNGs of a run so a failure can be looked at, next to the stored hash.

    python3 tools/golden.py                  # compare; exit 1 when a scene changed
    python3 tools/golden.py --update         # accept what the scenes show now
    python3 tools/golden.py --only uw2_dodongo --png-dir build/golden

Needs Hatari and an EmuTOS image (the TOS environment variable or --tos); without them it says so and exits 0 unless
--require is given.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
GOLDEN = PROJECT / "tests" / "golden" / "frames"      # one <scene>.txt per scene: the hash and a newline


def load_stored() -> dict[str, str]:
    """The stored fingerprints, by scene name."""
    if not GOLDEN.is_dir():
        return {}
    return {path.stem: path.read_text(encoding="utf-8").strip() for path in sorted(GOLDEN.glob("*.txt"))}


def store(name: str, digest: str) -> None:
    GOLDEN.mkdir(parents=True, exist_ok=True)
    path = GOLDEN / f"{name}.txt"
    if not path.exists() or path.read_text(encoding="utf-8").strip() != digest:
        path.write_text(digest + "\n", encoding="utf-8")

# name: screenshot.py arguments. Frame counts leave the room time to settle (the game starts at about frame 170).
GANON_ARROW = ("500:=GANON_SCENE=0,500:=LINK_HELD=0,500:=HP_HALVES=40,500:=ENEMY_X.0=0x78,500:=ENEMY_Y.0=0x80,500:=ENEMY_STATE.0=0xff,"
               "500:=INV_ARROW=2,500:=INV_BOW=1,500:=INV_RUPEES=50,500:=B_ITEM=4,505:+up,507:-up,512:+space,514:-space")

def _taps(start: int, keys: list[str], gap: int = 4) -> str:
    """Each key pressed for two frames, one every `gap` frames."""
    events = []
    for number, key in enumerate(keys):
        at = start + number * gap
        events += [f"{at}:+{key}", f"{at + 2}:-{key}"]
    return ",".join(events)


# The file menu (filesel.s), from the title: Start at frame 400 brings up the select screen, Start again on REGISTER the
# name board, where ZELDA is typed (Z: two down and three right; E: two up, one right; L: down, four left; D: up,
# three right; A: three left) and Tab moves on over the other two slots to END; Start leaves it with the new profile.
MENU_TO_REGISTER = "400:+return,410:-return,440:+return,450:-return"
MENU_ZELDA = _taps(500, ["down", "down", "right", "right", "right", "ctrl", "up", "up", "right", "ctrl",
                         "down", "left", "left", "left", "left", "ctrl", "up", "right", "right", "right", "ctrl",
                         "left", "left", "left", "ctrl"])
ZELDA_WIN = "190:=HP_HALVES=40,190:=LINK_Y=0x95"     # Link at Zelda's, with the hearts of the last dungeon
MENU_REGISTERED = f"{MENU_TO_REGISTER},{MENU_ZELDA},{_taps(610, ['tab', 'tab', 'tab'])},630:+return,632:-return"
MENU_TO_ELIMINATION = f"{MENU_REGISTERED},{_taps(710, ['tab', 'tab'], 4)},720:+return,722:-return"

# Level 1 from the start room: out through the west door into the keese room $72, clear it, back east, and (RESPAWN_BACK) west again
RESPAWN_OUT = ("200:=LINK_X=0x20,200:=LINK_Y=0x8d,201:+left,260:-left,300:=ENEMY_COUNT=0,"
               "310:=LINK_X=0xd8,310:=LINK_Y=0x8d,311:+right,360:-right")
RESPAWN_BACK = "370:=LINK_X=0x20,370:=LINK_Y=0x8d,371:+left,430:-left"
RESPAWN_WALK = f"{RESPAWN_OUT},{RESPAWN_BACK}"
HIST_WIPE = ",".join(f"365:=ROOM_HIST.{i}=0" for i in range(6)) + ",365:=ROOM_HIST_I=0"     # the list of the last six rooms emptied

# Walking into a room through a doorway (scroll_walk_due, the ROM's EnteringRoomRelativePositions): 16 pixels
# through an open, key or key 2 door, 32 through a shutter, a hole a bomb made or a false wall - the long walk is
# what gets Link out of the doorway before the shutter shuts behind him (shut_tick, rim.s). Hearts, and the room's
# monsters put to sleep with ENEMY_ACTIVE (poking ENEMY_COUNT=0 would read as the room cleared and open its
# shutters, and a knock-back would disturb the walk).
QUIET = ",".join(f"254:=ENEMY_ACTIVE.{n}=0" for n in range(6))
WALK_IN_SHUT_L1 = f"250:=HP_HALVES=40,{QUIET},260:=LINK_X=0x20,260:=LINK_Y=0x8d,261:+left,300:-left"        # $53 west into $52
WALK_IN_OPEN_L1 = f"250:=HP_HALVES=40,{QUIET},260:=LINK_X=0x78,260:=LINK_Y=0xbd,261:+down,300:-down"        # $53 south into $63
WALK_IN_SHUT_L2 = f"250:=HP_HALVES=40,{QUIET},260:=LINK_X=0x78,260:=LINK_Y=0x5d,261:+up,300:-up"            # $5e up into $4e

# Shutters are never stored (SetDoorFlag leaves type 7 out): Link comes back into a cleared room ($52, among the last six,
# its shutter once opened) by its top door, and the east shutter is shut, then opens a moment later; into the block room
# $42 (pushed before) from $52, and its west shutter stays shut until the block is pushed again; and a like-like that holds
# Link is not knocked back by his sword (Level 4, $32: slot 4 stays on him).
CLEARED_52 = (f"250:=HP_HALVES=40,{QUIET},255:=UW_FLAGS.82=1,255:=UW_OPEN.82=1,255:=UW_FLAGS.66=1,255:=INV_KEYS=3,"
              "255:=ROOM_HIST.5=0x52,260:=LINK_X=0x78,260:=LINK_Y=0xbd,261:+down,320:-down")
BLOCK_42 = (f"250:=HP_HALVES=40,{QUIET},255:=UW_FLAGS.66=1,255:=UW_OPEN.66=6,255:=UW_OPEN.82=8,255:=ROOM_HIST.5=0x42,"
            "260:=LINK_X=0x78,260:=LINK_Y=0x5d,261:+up,320:-up")
LIKELIKE_HELD = ("250:=HP_HALVES=40," + ",".join(f"254:=ENEMY_ACTIVE.{n}=0" for n in (0, 1, 2, 3, 5)) +
                 ",258:=LINK_X=0x78,258:=LINK_Y=0x8d,259:=ENEMY_X.4=0x78,259:=ENEMY_Y.4=0x8d,260:=LINK_EATEN=1,260:=EATER=4,"
                 "265:+ctrl,268:-ctrl")

DEATH = "260:=DYING=1"

# A whole life in one run: register a character, play, die, choose RETRY and answer YES (filesel.s's confirm).
RETRY_AFTER_DEATH = (f"{MENU_REGISTERED},710:+return,712:-return,820:+return,822:-return,900:=DYING=1,"
                     f"{_taps(1400, ['tab', 'tab', 'return'], 10)},1520:+down,1522:-down,1540:+return,1542:-return")

INV_OW = "300:=INV_BOMBS=4,300:=B_ITEM=1,300:=INV_BOOMERANG=1,300:=INV_CANDLE=1,300:=INV_RAFT=1,300:=INV_RING=1,300:=TRIFORCE_PIECES=5"
INV_UW = "300:=INV_MAP=1,300:=INV_COMPASS=1,300:=INV_BOMBS=3,300:=B_ITEM=1,300:=UW_FLAGS.115=32,300:=UW_FLAGS.114=32,300:=UW_FLAGS.116=32,300:=UW_FLAGS.99=32,300:=UW_FLAGS.98=32,300:=UW_FLAGS.100=32,300:=UW_FLAGS.83=32,300:=UW_FLAGS.82=32,300:=UW_FLAGS.84=32,300:=UW_FLAGS.67=32,300:=UW_FLAGS.68=32,300:=UW_FLAGS.66=32,300:=UW_FLAGS.51=32,300:=UW_FLAGS.52=32,300:=UW_FLAGS.53=32,300:=UW_FLAGS.35=32,300:=UW_FLAGS.36=32"

BLOCK_L1 = "300:=ENEMY_COUNT=0,330:=LINK_X=0x80,330:=LINK_Y=0x8d,331:+left"
BLOCK_L5 = "300:=ENEMY_COUNT=0,330:=LINK_X=0x80,330:=LINK_Y=0x8d,331:+left"

# The Second Quest's credits, entered by hand: the credits phase of MODE_INTRO, the profile's name "LAN" and seven deaths.
Q2_CREDITS = ("300:=GAME_MODE=4,300:=INTRO_PHASE=4,300:=INTRO_SUB=0,300:=QUEST=1,300:=SLOT_NAMES.0=21,300:=SLOT_NAMES.1=10,"
              "300:=SLOT_NAMES.2=23,300:=SLOT_NAMES.3=36,300:=SLOT_NAMES.4=36,300:=SLOT_NAMES.5=36,300:=SLOT_NAMES.6=36,"
              "300:=SLOT_NAMES.7=36,300:=SLOT_DEATHS.0=7")

# A bomb at the Dodongo's mouth at frame 300 (it faces down), and another at 430 with the Dodongo put facing right with its mouth on it.
DODONGO_TWO_BOMBS = ("300:=BOMB_X=0x30,300:=BOMB_Y=0xb8,300:=BOMB_TIMER=48,"
                     "430:=ENEMY_X.0=0x61,430:=ENEMY_Y.0=0xad,430:=ENEMY_DIR.0=1,430:=BOMB_X=0x71,430:=BOMB_Y=0xad,430:=BOMB_TIMER=48")

SCENES: dict[str, list[str]] = {
    # The title and the story (intro.s) run in the normal build, which `make` has built (the others are dev builds).
    "title": ["--vbls", "400"],
    "title_fade": ["--vbls", "760"],
    "story_page": ["--vbls", "1600"],
    "story_parade": ["--vbls", "2600"],
    "title_start": ["--vbls", "480", "--keys", "400:+return,420:-return"],
    "title_start_ctrl": ["--vbls", "480", "--keys", "400:+ctrl,420:-ctrl"],       # PRESS FIRE: Ctrl is the keyboard's fire button
    "file_register": ["--vbls", "480", "--keys", MENU_TO_REGISTER],
    "file_register_typed": ["--vbls", "556", "--keys", f"{MENU_TO_REGISTER},{MENU_ZELDA}"],
    "file_named": ["--vbls", "700", "--keys", MENU_REGISTERED],
    # A new character sees How to play first (quit.s, QUIT_PAGE 1); Return goes on to the game.
    "file_howto": ["--vbls", "800", "--keys", f"{MENU_REGISTERED},710:+return,712:-return"],
    "file_play": ["--vbls", "860", "--keys", f"{MENU_REGISTERED},710:+return,712:-return,820:+return,822:-return"],
    "file_eliminate": ["--vbls", "745", "--keys", MENU_TO_ELIMINATION],
    "file_eliminated": ["--vbls", "780", "--keys", f"{MENU_TO_ELIMINATION},750:+return,752:-return"],
    # The Tab inventory screen (menu.s, tools/submenu.py): the ROM's layout, then closing it again.
    "inv_overworld": ["--room", "0x77", "--vbls", "400", "--keys", f"{INV_OW},380:+tab,385:-tab"],
    "inv_overworld_right": ["--room", "0x77", "--vbls", "440", "--keys", f"{INV_OW},380:+tab,385:-tab,420:+right,423:-right"],
    "inv_closed": ["--room", "0x77", "--vbls", "460", "--keys", f"{INV_OW},380:+tab,385:-tab,420:+right,423:-right,440:+tab,443:-tab"],
    "inv_letter": ["--room", "0x77", "--vbls", "400", "--keys", f"{INV_OW},300:=INV_LETTER=1,301:=B_ITEM=9,380:+tab,385:-tab"],
    "inv_letter_round": ["--room", "0x77", "--vbls", "480", "--keys",
                         f"{INV_OW},300:=INV_LETTER=1,301:=B_ITEM=9,380:+tab,385:-tab,420:+right,423:-right,445:+left,448:-left"],
    "inv_dungeon": ["--uw", "0x73", "--level", "1", "--vbls", "400", "--keys", f"{INV_UW},380:+tab,385:-tab"],
    "ow_start": ["--room", "0x77", "--vbls", "420"],
    # Esc asks before the game ends (quit.s). The keys poke the request itself: the harness does not send scancodes through the IKBD.
    "quit_menu": ["--room", "0x77", "--vbls", "400", "--keys", "380:=EXIT_REQUESTED=1"],
    "quit_menu_save": ["--room", "0x77", "--vbls", "440", "--keys", "380:=EXIT_REQUESTED=1,410:+down,413:-down"],
    "quit_menu_back": ["--room", "0x77", "--vbls", "500", "--keys", "380:=EXIT_REQUESTED=1,410:+up,413:-up,430:+return,433:-return"],
    "quit_menu_esc": ["--room", "0x77", "--vbls", "500", "--keys", "380:=EXIT_REQUESTED=1,430:=EXIT_REQUESTED=1"],
    "quit_menu_inventory": ["--room", "0x77", "--vbls", "460", "--keys", "380:+tab,385:-tab,420:=EXIT_REQUESTED=1"],
    "quit_menu_dungeon": ["--uw", "0x73", "--level", "1", "--vbls", "400", "--keys", "380:=EXIT_REQUESTED=1"],
    "quit_menu_dungeon_back": ["--uw", "0x73", "--level", "1", "--vbls", "500", "--keys", "380:=EXIT_REQUESTED=1,430:=EXIT_REQUESTED=1"],
    # BACK TO TITLE (quit.s quit_to_title): the title screen comes back, with INTRO.DAT read again over
    # what the level buffer holds — in the dungeon variant that buffer holds Level 1's tables.
    "quit_menu_title": ["--room", "0x77", "--vbls", "620", "--keys",
                        "380:=EXIT_REQUESTED=1,410:+down,413:-down,420:+down,423:-down,440:+return,443:-return"],
    "quit_menu_title_dungeon": ["--uw", "0x73", "--level", "1", "--vbls", "700", "--keys",
                                "380:=EXIT_REQUESTED=1,410:+down,413:-down,420:+down,423:-down,440:+return,443:-return"],
    "ow_entrance_l2": ["--room", "0x3c", "--vbls", "420"],
    "uw1_start": ["--uw", "0x73", "--level", "1", "--vbls", "420"],
    "uw1_aquamentus": ["--uw", "0x35", "--level", "1", "--vbls", "420"],
    # the key of room $33 rides on its first stalfos (MoveAndDrawRoomItem): put the stalfos somewhere and the key is there too
    "uw1_item_carrier": ["--uw", "0x33", "--level", "1", "--vbls", "302", "--keys", "300:=ENEMY_X.0=0x90,300:=ENEMY_Y.0=0x6d"],
    # Monsters coming back (ModifyObjCountByHistoryUW): Level 1's keese room $72 is cleared, Link goes to the start room and back.
    # Within the last six rooms it stays empty; with the list wiped it starts afresh; a boss room stays dead either way.
    "uw1_cleared_room_empty": ["--uw", "0x73", "--level", "1", "--vbls", "470", "--keys", RESPAWN_WALK],
    "uw1_cleared_room_returns": ["--uw", "0x73", "--level", "1", "--vbls", "470", "--keys", f"{RESPAWN_OUT},{HIST_WIPE},{RESPAWN_BACK}"],
    # back into $35 he now walks 32 pixels in (its east door is a shutter), so the room is reached some frames later: 440, not 420
    "uw1_boss_stays_dead": ["--uw", "0x35", "--level", "1", "--vbls", "440", "--keys",
                            f"200:=ENEMY_COUNT=0,210:=LINK_X=0xd8,210:=LINK_Y=0x8d,211:+right,260:-right,{HIST_WIPE.replace('365:', '280:')},"
                            "290:=LINK_X=0x20,290:=LINK_Y=0x8d,291:+left,360:-left"],
    # Walking into a room through a doorway (scroll_walk_due): he is 32 pixels into Level 1's room $52 before its
    # east shutter falls behind him (shut_tick, rim.s), out of the doorway's tiles; through an open door (room $63)
    # it stays the short 16 pixels and he stands in the doorway, as the ROM does.
    "uw1_shut_walk_in": ["--uw", "0x53", "--level", "1", "--vbls", "356", "--keys", WALK_IN_SHUT_L1],
    "uw1_shut_walk_in_shut": ["--uw", "0x53", "--level", "1", "--vbls", "400", "--keys", WALK_IN_SHUT_L1],
    "uw1_open_walk_in": ["--uw", "0x53", "--level", "1", "--vbls", "350", "--keys", WALK_IN_OPEN_L1],
    "uw1_cleared_shut": ["--uw", "0x42", "--level", "1", "--vbls", "365", "--keys", CLEARED_52],
    "uw1_cleared_reopened": ["--uw", "0x42", "--level", "1", "--vbls", "400", "--keys", CLEARED_52],
    "uw1_block_shut_again": ["--uw", "0x52", "--level", "1", "--vbls", "470", "--keys", BLOCK_42],
    "uw4_likelike_held": ["--uw", "0x32", "--level", "4", "--vbls", "280", "--keys", LIKELIKE_HELD],
    "uw2_shut_walk_in": ["--uw", "0x5e", "--level", "2", "--vbls", "340", "--keys", WALK_IN_SHUT_L2],
    "uw2_shut_walk_in_shut": ["--uw", "0x5e", "--level", "2", "--vbls", "400", "--keys", WALK_IN_SHUT_L2],
    "uw2_start": ["--uw", "0x7d", "--level", "2", "--vbls", "420"],
    "uw2_dodongo": ["--uw", "0x0e", "--level", "2", "--vbls", "420"],
    # Two bombs swallowed with a walk in between (the count must survive the walk): the Dodongo is dead and has left a drop.
    "uw2_dodongo_two_bombs": ["--uw", "0x0e", "--level", "2", "--vbls", "620", "--keys", DODONGO_TWO_BOMBS],
    "uw2_moldorm": ["--uw", "0x3e", "--level", "2", "--vbls", "420"],
    "uw2_traps": ["--uw", "0x3f", "--level", "2", "--vbls", "420"],
    "uw2_goriyas": ["--uw", "0x5e", "--level", "2", "--vbls", "420"],
    # A goriya's boomerang reaches Link on the same row: his shield turns it back (facing it), or it costs a heart.
    "uw2_goriya_parried": ["--uw", "0x5e", "--level", "2", "--vbls", "366", "--keys",
                           "320:=LINK_X=60,320:=LINK_Y=157,320:=LINK_DIR=1"],
    "uw2_goriya_hit": ["--uw", "0x5e", "--level", "2", "--vbls", "366", "--keys",
                       "320:=LINK_X=60,320:=LINK_Y=157,320:=LINK_DIR=2"],
    "uw2_old_man": ["--uw", "0x1f", "--level", "2", "--vbls", "420"],
    # a sword blow on the old man (person_hit) turns his two fires on Link: a fireball is on its way
    "uw2_old_man_fire": ["--uw", "0x1f", "--level", "2", "--vbls", "520", "--keys", "440:+ctrl,442:-ctrl"],
    "uw3_crowd": ["--uw", "0x49", "--level", "3", "--vbls", "420"],
    "uw4_dark": ["--uw", "0x30", "--level", "4", "--vbls", "420"],
    "uw4_stash": ["--uw", "0x11", "--level", "4", "--vbls", "420"],
    "uw7_grumble": ["--uw", "0x28", "--level", "7", "--vbls", "420"],
    "uw7_crowd": ["--uw", "0x5a", "--level", "7", "--vbls", "420"],
    # Aquamentus has his body (the pieces wait out his spawn cloud); Gleeok has three segments on each of his four necks
    "uw7_aquamentus": ["--uw", "0x2a", "--level", "7", "--vbls", "420"],
    "uw8_gleeok": ["--uw", "0x3c", "--level", "8", "--vbls", "500"],
    # the block pushed one square, then a bomb opens the right wall (the room is laid out again): the block stays where it landed
    "uw7_block_bombed": ["--uw", "0x1a", "--level", "7", "--vbls", "600", "--keys",
                         "240:=INV_BOMBS=4,240:=B_ITEM=1,250:=ENEMY_ACTIVE.0=0,250:=ENEMY_ACTIVE.1=0,250:=ENEMY_ACTIVE.2=0,"
                         "250:=ENEMY_ACTIVE.3=0,250:=ENEMY_ACTIVE.4=0,250:=ENEMY_ACTIVE.5=0,250:=UW_FLAGS.26=1,250:=LINK_X=0x70,"
                         "252:+left,330:-left,345:=LINK_X=0xc8,346:+right,348:-right,352:+space,354:-space"],
    "uw2_statues": ["--uw", "0x4f", "--level", "2", "--vbls", "350"],
    "uw9_lanmola": ["--uw", "0x11", "--level", "9", "--vbls", "340"],  # later, the worms have worn the dev start's three hearts down
    "uw9_patra": ["--uw", "0x21", "--level", "9", "--vbls", "420"],
    "uw9_ganon": ["--uw", "0x42", "--level", "9", "--vbls", "420"],
    # The man at Level 9's door with all eight pieces in hand: he is gone and both doors are drawn open.
    "uw9_door_man_gone": ["--uw", "0x76", "--level", "9", "--vbls", "380", "--keys", "250:=TRIFORCE_PIECES=0xff,260:+up"],
    # The recorder in screen $52, where monsters are still to walk in: the whirlwind comes at the first blow, takes Link to
    # the entrance of Level 8 (screen $6D, which also has monsters coming in) and sets him down, visible.
    "ow52_whirlwind_arrives": ["--room", "0x52", "--vbls", "610", "--keys",
                               "250:=INV_RECORDER=1,250:=TRIFORCE_PIECES=0xff,250:=B_ITEM=5,250:=LINK_DIR=4,300:+space,303:-space"],
    "uw9_zelda": ["--uw", "0x32", "--level", "9", "--vbls", "420"],
    "uw1_magic_key_door": ["--uw", "0x73", "--level", "1", "--vbls", "500", "--keys", "190:=ITEMS.13=1,200:+up"],
    "uw5_bombs_man": ["--uw", "0x17", "--level", "5", "--vbls", "420"],
    # The push block (combat.s block_slide / block_land): Link lines up at the right of Level 1's block, pushes, and the block
    # slides left a pixel a frame (picture 358), lands and opens the shutters (392); Level 5's room $05 shows the stairs.
    "uw1_block_slide": ["--uw", "0x42", "--level", "1", "--vbls", "358", "--keys", BLOCK_L1],
    "uw1_block_landed": ["--uw", "0x42", "--level", "1", "--vbls", "392", "--keys", BLOCK_L1],
    "uw5_block_stairs": ["--uw", "0x05", "--level", "5", "--vbls", "480", "--keys", BLOCK_L5],
    # The credits wall (credits.s): Zelda's last words (1300 typing, 1420 done: "FINALLY," and two lines placed as the ROM does),
    # the wall going by (1600, 2000), the last screen with the ash and the Triforce of Power (3250), and Start there: the
    # file menu with the profile reset, without the title (3600 with Start at 3450).
    "uw9_zelda_words": ["--uw", "0x32", "--level", "9", "--vbls", "1300", "--keys", ZELDA_WIN],
    "uw9_zelda_peace": ["--uw", "0x32", "--level", "9", "--vbls", "1420", "--keys", ZELDA_WIN],
    "uw9_credits_start": ["--uw", "0x32", "--level", "9", "--vbls", "1600", "--keys", ZELDA_WIN],
    "uw9_credits_wall": ["--uw", "0x32", "--level", "9", "--vbls", "2000", "--keys", ZELDA_WIN],
    "uw9_credits_end": ["--uw", "0x32", "--level", "9", "--vbls", "3250", "--keys", ZELDA_WIN],
    # Winning the game saves the profile as a Second Quest one before the credits scroll, and Start brings the player select
    # back with the sword beside the name (a profile registered in the menu, then the credits entered by hand).
    "credits_win_select": ["--vbls", "3000", "--keys",
                           f"{MENU_REGISTERED},710:+return,712:-return,850:=GAME_MODE=4,850:=INTRO_PHASE=4,850:=INTRO_SUB=0,850:=QUEST=0,2700:+return,2702:-return"],
    "uw9_credits_menu": ["--uw", "0x32", "--level", "9", "--vbls", "3600", "--keys", ZELDA_WIN + ",3450:+return,3452:-return"],
    # The overworld's hidden spots (secrets.s). Enemies are cleared at frame 300 so nothing disturbs the poked-in Link.
    "ow_bomb_wall": ["--room", "0x01", "--vbls", "470", "--keys",
                     "300:=ENEMY_COUNT=0,300:=LINK_X=0x90,300:=LINK_Y=0x5d,300:=LINK_DIR=8,300:=INV_BOMBS=8,300:=B_ITEM=1,340:+space,343:-space"],
    "ow_bomb_miss": ["--room", "0x01", "--vbls", "470", "--keys",
                     "300:=ENEMY_COUNT=0,300:=LINK_X=0x90,300:=LINK_Y=0x6d,300:=LINK_DIR=8,300:=INV_BOMBS=8,300:=B_ITEM=1,340:+space,343:-space"],
    "ow_tree_burnt": ["--room", "0x28", "--vbls", "600", "--keys",
                      "300:=ENEMY_COUNT=0,300:=LINK_X=0xc0,300:=LINK_Y=0xa5,300:=LINK_DIR=1,300:=INV_CANDLE=1,300:=B_ITEM=3,340:+space,343:-space"],
    "ow_rock_pushed": ["--room", "0x79", "--vbls", "480", "--keys",
                       "300:=ENEMY_COUNT=0,300:=LINK_X=0x80,300:=LINK_Y=0xa5,300:=LINK_DIR=8,300:=INV_BRACELET=1,340:+up"],
    "ow_rock_sliding": ["--room", "0x79", "--vbls", "358", "--keys",
                        "300:=ENEMY_COUNT=0,300:=LINK_X=0x80,300:=LINK_Y=0xa5,300:=LINK_DIR=8,300:=INV_BRACELET=1,340:+up"],
    "ow_grave_sliding": ["--room", "0x21", "--vbls", "358", "--keys",
                         "300:=ENEMY_COUNT=0,300:=LINK_X=0x90,300:=LINK_Y=0xa5,300:=LINK_DIR=8,340:+up,352:-up"],
    "ow_rock_no_bracelet": ["--room", "0x79", "--vbls", "480", "--keys",
                            "300:=ENEMY_COUNT=0,300:=LINK_X=0x80,300:=LINK_Y=0xa5,300:=LINK_DIR=8,340:+up"],
    # The sword beam is not stopped by trees, stones or walls (MoveShot only knows the room's bounds): from the start screen it
    # flies down through the forest and is seen over the trees.
    "ow_beam_over_trees": ["--room", "0x77", "--vbls", "322", "--keys",
                           "280:=ENEMY_COUNT=0,280:=HAS_SWORD=1,280:=LINK_DIR=4,300:+ctrl,302:-ctrl"],
    "ow_grave_pushed": ["--room", "0x21", "--vbls", "420", "--keys",
                        "300:=ENEMY_COUNT=0,300:=LINK_X=0x90,300:=LINK_Y=0xa5,300:=LINK_DIR=8,340:+up,352:-up"],
    "ow_grave_returns": ["--room", "0x21", "--vbls", "1000", "--keys",
                         "300:=ENEMY_COUNT=0,300:=LINK_X=0x90,300:=LINK_Y=0xa5,300:=LINK_DIR=8,340:+up,352:-up,380:=LINK_X=0x80,380:=LINK_Y=0xd5,385:+down,560:-down,570:+up"],
    # The ladder over a dungeon moat (owspec.s): put down in front of Link, picked up again once he is across.
    "uw6_ladder_moat": ["--uw", "0x19", "--level", "6", "--vbls", "290", "--keys",
                        "250:=INV_LADDER=1,250:=ENEMY_COUNT=0,260:+right"],
    "uw6_ladder_across": ["--uw", "0x19", "--level", "6", "--vbls", "310", "--keys",
                          "250:=INV_LADDER=1,250:=ENEMY_COUNT=0,260:+right"],
    # The overworld's ladder is the dungeons' (owspec.s): in room $27 it is laid over the stream in front of Link, and the lake
    # below is thicker than a ladder, so he stops on it.
    "ow27_ladder_stream": ["--room", "0x27", "--vbls", "275", "--keys",
                           "250:=INV_LADDER=1,250:=ENEMY_COUNT=0,250:=LINK_X=0x40,250:=LINK_Y=0x80,250:=LINK_DIR=1,260:+right"],
    "ow27_ladder_lake": ["--room", "0x27", "--vbls", "330", "--keys",
                         "250:=INV_LADDER=1,250:=ENEMY_COUNT=0,250:=LINK_X=0x50,250:=LINK_Y=0x90,250:=LINK_DIR=4,260:+down"],
    # A blade trap that has hit Link goes on to the middle line and creeps home (it used to turn round at the touch and wrap round the room).
    "uw1_trap_hits_link": ["--uw", "0x22", "--level", "1", "--vbls", "400", "--keys", "250:=LINK_Y=0x5d,250:=HP_HALVES=40"],
    # The ladder carries Link one square: Level 4's moat in room $21 is two squares thick, and he stops on the ladder (as in the ROM).
    "uw4_ladder_two_wide": ["--uw", "0x21", "--level", "4", "--vbls", "330", "--keys",
                            "250:=INV_LADDER=1,250:=ENEMY_COUNT=0,250:=LINK_X=0x50,250:=LINK_Y=0x5D,250:=LINK_DIR=4,260:+down"],
    # A moat one square thick (Level 4, room $30, dark: the candle is lit): the ladder carries Link over it, going up (CheckLadder case E).
    "uw4_ladder_one_wide": ["--uw", "0x30", "--level", "4", "--vbls", "345", "--keys",
                            "250:=INV_LADDER=1,250:=ENEMY_COUNT=0,250:=INV_CANDLE=1,250:=B_ITEM=3,260:+space,262:-space,300:+up"],
    # Gleeok has a palette of his own ($2A $1A $0C): green, with dark green and blue (a Level 4 room, shown before he strikes).
    "uw4_gleeok": ["--uw", "0x13", "--level", "4", "--vbls", "420"],
    # Sprite palette row 3 is the level's own: the Zols of Level 4 are black with gold eyes.
    "uw4_zols": ["--uw", "0x32", "--level", "4", "--vbls", "260"],
    # Ganon: brown after the sword, then a silver arrow. He burns solid, the ashes stay under the Triforce of Power.
    "uw9_ganon_brown": ["--uw", "0x42", "--level", "9", "--vbls", "515", "--keys", GANON_ARROW],
    "uw9_ganon_burst": ["--uw", "0x42", "--level", "9", "--vbls", "670", "--keys", GANON_ARROW],
    "uw9_ganon_ashes": ["--uw", "0x42", "--level", "9", "--vbls", "1100", "--keys", GANON_ARROW],
    "uw9_zelda_thanks": ["--uw", "0x32", "--level", "9", "--vbls", "800", "--keys", "190:=HP_HALVES=40,190:=LINK_Y=0x95"],
    # The Second Quest (--quest 2 bakes ZELDA_QUEST into the dev build): its overworld differences, its first dungeon, the
    # black keese of Level 4, and its credits (720 lines, the name and the death count of the profile in line $11).
    "q2_ow_start": ["--room", "0x77", "--quest", "2", "--vbls", "420"],
    "q2_ow_entrance_l2": ["--room", "0x3c", "--quest", "2", "--vbls", "420"],
    "q2_uw1_start": ["--uw", "0x77", "--level", "1", "--quest", "2", "--vbls", "420"],
    "q2_uw1_crowd": ["--uw", "0x78", "--level", "1", "--quest", "2", "--vbls", "420"],
    "q2_uw4_black_keese": ["--uw", "0x22", "--level", "4", "--quest", "2", "--vbls", "420"],
    "q2_credits_name": ["--room", "0x77", "--quest", "2", "--vbls", "1700", "--keys", Q2_CREDITS],
    "q2_credits_end": ["--room", "0x77", "--quest", "2", "--vbls", "2400", "--keys", Q2_CREDITS],
    # Caves (caves.s): --cave starts inside the cave behind the screen; the keys poke rupees and walk to a ware.
    "cave_sword": ["--room", "0x77", "--cave", "--vbls", "420"],
    "cave_magic_sword": ["--room", "0x21", "--cave", "--vbls", "420"],
    "cave_shop": ["--room", "0x25", "--cave", "--vbls", "420"],
    "cave_shop_bought": ["--room", "0x25", "--cave", "--vbls", "560", "--keys",
                         "300:=INV_RUPEES=200,420:+right,425:-right,430:+up,500:-up"],
    "cave_hint": ["--room", "0x70", "--cave", "--vbls", "420"],
    "cave_hint_paid": ["--room", "0x1a", "--cave", "--vbls", "640", "--keys",
                       "300:=INV_RUPEES=100,420:+left,436:-left,440:+up,520:-up"],
    "cave_money_game": ["--room", "0x10", "--cave", "--vbls", "560", "--keys",
                        "300:=INV_RUPEES=100,420:+left,436:-left,440:+up,520:-up"],
    "cave_door_repair": ["--room", "0x01", "--cave", "--vbls", "500", "--keys", "300:=INV_RUPEES=100"],
    "cave_moblin": ["--room", "0x13", "--cave", "--vbls", "600", "--keys",
                    "300:=INV_RUPEES=10,420:+right,425:-right,430:+up,520:-up"],
    "cave_potion_no_letter": ["--room", "0x02", "--cave", "--vbls", "450"],
    "cave_potion_letter": ["--room", "0x02", "--cave", "--vbls", "560", "--keys", "300:=INV_LETTER=1,300:=B_ITEM=9,320:+space,340:-space"],
    "cave_potion_letter_not_on_b": ["--room", "0x02", "--cave", "--vbls", "560", "--keys",
                                    "300:=INV_LETTER=1,300:=INV_BOMBS=4,300:=B_ITEM=1,320:+space,340:-space"],
    "cave_take_any_one": ["--room", "0x06", "--cave", "--vbls", "440"],
    "cave_take_any_road": ["--room", "0x1d", "--cave", "--vbls", "450"],
    "cave_letter_lifted": ["--room", "0x0e", "--cave", "--vbls", "560", "--keys", "420:+right,425:-right,430:+up,520:-up"],
    "cave_white_sword_hearts": ["--room", "0x0a", "--cave", "--vbls", "600", "--keys", "420:+right,425:-right,430:+up,520:-up"],
    "ow_armos_stairs": ["--room", "0x34", "--vbls", "560", "--keys",
                        "400:=LINK_X=0x40,400:=LINK_Y=0x8d,400:=HP_HALVES=0x30,401:+up,430:-up"],
    "ow_fairy_pond": ["--room", "0x39", "--vbls", "440", "--keys", "400:=LINK_Y=0xad,400:=HP_HALVES=2"],
    "ow_pond_stairs": ["--room", "0x42", "--vbls", "900", "--keys",
                       "400:=INV_RECORDER=1,400:=B_ITEM=5,400:=ENEMY_ACTIVE.0=0,420:+space,422:-space"],
    "ow_whirlwind_carries": ["--room", "0x77", "--vbls", "450", "--keys",
                             "400:=TRIFORCE_PIECES=1,400:=INV_RECORDER=1,400:=B_ITEM=5,420:+space,422:-space"],
    # Link's death (death.s): poking DYING at frame 260 is what link_dies does. The blink, the world going red a few
    # lines a frame, the fade, the grey Link and the spark, GAME OVER, then the continue question (filesel.s).
    "death_remap": ["--room", "0x77", "--vbls", "300", "--keys", DEATH],
    "death_red": ["--room", "0x77", "--vbls", "400", "--keys", DEATH],
    "death_fade": ["--room", "0x77", "--vbls", "445", "--keys", DEATH],
    "death_link": ["--room", "0x77", "--vbls", "470", "--keys", DEATH],
    "death_spark": ["--room", "0x77", "--vbls", "495", "--keys", DEATH],
    "death_gameover": ["--room", "0x77", "--vbls", "600", "--keys", DEATH],
    # The question comes up at about VBL 725 (a game at 60 Hz leaves one VBL in six out, and the intro data is read first), so the keys come after it.
    "death_continue": ["--room", "0x77", "--vbls", "770", "--keys", DEATH],
    "death_continue_save": ["--room", "0x77", "--vbls", "800", "--keys", f"{DEATH},{_taps(780, ['tab'])}"],
    "death_continue_flash": ["--room", "0x77", "--vbls", "814", "--keys", f"{DEATH},{_taps(780, ['return'])}"],
    # RETRY asks first: ARE YOU SURE? with YES and NO (the heart on NO); NO is back at the three words with the heart on RETRY
    "death_retry_ask": ["--room", "0x77", "--vbls", "900", "--keys", f"{DEATH},{_taps(780, ['tab', 'tab', 'return'], 10)}"],
    "death_retry_no": ["--room", "0x77", "--vbls", "960", "--keys",
                       f"{DEATH},{_taps(780, ['tab', 'tab', 'return'], 10)},{_taps(905, ['return'])}"],
    # RETRY answered YES after a life played out (RETRY_AFTER_DEATH): death_retry writes nothing, reads the profiles out
    # of their records again and hands the frame to the player select - as on the NES, where mode 8's choice 2 goes to
    # the menu and the character picked there starts from the last save. The frame is that select screen.
    "death_retried": ["--vbls", "1700", "--keys", RETRY_AFTER_DEATH],
    "death_continued": ["--room", "0x77", "--vbls", "1000", "--keys", f"{DEATH},{_taps(780, ['return'])}"],
    # Dying after a room has scrolled: every scroll swaps BG_CUR and BG_NEXT, so intro_leave has to put all three buffers back,
    # not two (the clean room and the spare one were one buffer: the old Link and monsters stayed, the rooms were wrong).
    "death_continued_scrolled": ["--room", "0x77", "--vbls", "1250", "--keys",
                                 f"260:+up,440:-up,470:=DYING=1,{_taps(1010, ['return'])},1100:+left,1130:-left"],
    # Tab inside a cave: the inventory screen opens, and closing it gives the cave back as it was (the same frame as without it); the
    # medicine woman (cave type 10, behind screen $78) wants the letter chosen as the B item there, then B shows it to her.
    "cave_inventory": ["--room", "0x77", "--cave", "--vbls", "450", "--keys", "430:+tab,432:-tab"],
    "cave_inventory_closed": ["--room", "0x77", "--cave", "--vbls", "520", "--keys", "430:+tab,432:-tab,470:+tab,472:-tab"],
    "cave_letter_shown": ["--room", "0x78", "--cave", "--vbls", "800", "--keys",
                          "400:=INV_LETTER=1,430:+tab,432:-tab,450:+right,452:-right,480:+tab,482:-tab,520:+space,522:-space"],
    # The white sword and the magic sword are white, and the overworld's ground is a little darker so they show (issue #96).
    "ow_white_sword": ["--room", "0x77", "--vbls", "272", "--keys", "250:=HAS_SWORD=2,260:+ctrl,262:-ctrl"],
    "ow_magic_sword": ["--room", "0x77", "--vbls", "272", "--keys", "250:=HAS_SWORD=3,260:+ctrl,262:-ctrl"],
    # Continuing in a dungeon: the file menu has used the level buffer, so the level's file is read again.
    "uw1_death_continued": ["--uw", "0x74", "--level", "1", "--vbls", "1000", "--keys", f"{DEATH},{_taps(780, ['return'])}"],
}


RETRIES = 4


def run_scene(name: str, args: list[str], tos: Path, png: Path) -> str:
    command = [sys.executable, str(PROJECT / "tools" / "screenshot.py"), "--tos", str(tos), "--out", str(png), *args]
    result = subprocess.run(command, capture_output=True, text=True, cwd=PROJECT)
    match = re.search(r"^FRAMEHASH (\w+)$", result.stdout, re.M)
    if result.returncode != 0 or not match:
        raise SystemExit(f"{name}: screenshot.py failed\n{result.stdout[-800:]}\n{result.stderr[-800:]}")
    return match.group(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--update", action="store_true", help="store the fingerprints of this run")
    parser.add_argument("--only", action="append", help="a scene name (repeatable)")
    parser.add_argument("--png-dir", type=Path, help="keep each scene's PNG here")
    parser.add_argument("--tos", type=Path, default=Path(os.environ.get("TOS", "")))
    parser.add_argument("--require", action="store_true", help="fail, rather than skip, when Hatari or TOS is missing")
    args = parser.parse_args()

    missing = []
    if not shutil.which(os.environ.get("HATARI", "hatari")):
        missing.append("Hatari")
    if not str(args.tos) or not args.tos.is_file():
        missing.append("an EmuTOS image (TOS or --tos)")
    if missing:
        message = "golden: skipped, needs " + " and ".join(missing)
        sys.exit(message if args.require else print(message) or 0)
    if not (PROJECT.parent / "ext" / "Original.nes").exists():
        message = "golden: skipped, the fingerprints are of the real artwork and need ext/Original.nes"
        sys.exit(message if args.require else print(message) or 0)

    names = args.only or list(SCENES)
    unknown = [n for n in names if n not in SCENES]
    if unknown:
        raise SystemExit(f"unknown scene(s): {', '.join(unknown)}")
    stored = load_stored()
    png_dir = args.png_dir or PROJECT / "build" / "golden"
    png_dir.mkdir(parents=True, exist_ok=True)

    changed = []
    for name in names:
        digest = run_scene(name, SCENES[name], args.tos, png_dir / f"{name}.png")
        # Reading a dungeon's file moves the start of the game by a VBL now and then, and a fight that is decided by
        # chance (Ganon's) can go either way: a scene that does not match is run again, and only fails if it never does.
        for _ in range(0 if args.update else RETRIES):
            if stored.get(name) in (None, digest):
                break
            digest = run_scene(name, SCENES[name], args.tos, png_dir / f"{name}.png")
        if args.update:
            store(name, digest)
            print(f"{name}: {digest[:12]} stored")
        elif stored.get(name) == digest:
            print(f"{name}: ok")
        else:
            changed.append(name)
            print(f"{name}: CHANGED ({'new scene' if name not in stored else stored[name][:12]} -> {digest[:12]}), "
                  f"picture in {png_dir / (name + '.png')}")
    if args.update:
        if not args.only:                       # a full run also drops the files of scenes that are gone
            for path in GOLDEN.glob("*.txt"):
                if path.stem not in SCENES:
                    path.unlink()
        print(f"wrote {GOLDEN}")
    elif changed:
        sys.exit(f"golden: {len(changed)} scene(s) changed; look at the pictures, then --update if intended")


if __name__ == "__main__":
    main()
