| ---------------------------------------------------------------- going under through a black doorway
| The ROM's way into a cave or a level by its black doorway (tile $24; HandleWarpOW, SetTargetMode, InitMode10,
| UpdateMode10Stairs_Full): the music stops, the stairs sound plays and Link sinks into the doorway, a pixel every
| four frames for sixteen pixels, drawn behind the background, so the ground below the doorway hides him from the
| feet up. Then the screen is black (the NES turns rendering off) while the cave or the level is drawn, about 29
| frames, and the new room appears at once: no fade. Coming out through such a doorway is the same backwards
| (mode 4's start): black while the overworld is drawn, the stairs sound, and Link rises out of the doorway.
| Stairs ($70-$73) and the other entrance tile ($88) take him at once, both ways, as in the ROM.
| (Measured on the NES reference, jsnes: 64 frames of sinking, 29 black, then the cave at full colour.)
    .equ WARP_SINK, 1
    .equ WARP_BLACK_IN, 2
    .equ WARP_BLACK_OUT, 3
    .equ WARP_RISE, 4
    .equ WARP_BLACK_FRAMES, 29
    .equ WARP_DEPTH, 16

| From check_warps: Link stands on a black doorway. d0.b = 0 for a cave, else the level it leads to.
warp_sink:
    move.b %d0, OFF_WARP_LEVEL(%a5)
    move.b #WARP_SINK, OFF_WARP_PHASE(%a5)
    clr.b OFF_WARP_T(%a5)
    move.b OFF_LINK_Y(%a5), OFF_WARP_Y0(%a5)
    move.b #1, OFF_WARP_UG(%a5)
    clr.b OFF_COMMIT(%a5)
    clr.b OFF_LINK_BACK(%a5)
    sfx SFX_STAIRS
    rts

| Every update of play while sinking or rising (update_play draws the frame).
warp_play:
    movem.l %d0-%d2/%a0-%a1, -(%sp)
    addq.b #1, OFF_WARP_T(%a5)
    move.b OFF_WARP_T(%a5), %d0
    and.b #3, %d0
    bne 9f                          | a pixel every four frames
    move.b OFF_LINK_Y(%a5), %d0
    cmp.b #WARP_RISE, OFF_WARP_PHASE(%a5)
    beq 5f
    addq.b #1, %d0
    move.b %d0, OFF_LINK_Y(%a5)
    sub.b OFF_WARP_Y0(%a5), %d0
    cmp.b #WARP_DEPTH, %d0
    blo 9f
    | Down: the screen goes black and the cave or the level is drawn behind it.
    move.b #WARP_BLACK_IN, OFF_WARP_PHASE(%a5)
    move.b #WARP_BLACK_FRAMES, OFF_WARP_T(%a5)
    move.b OFF_WARP_Y0(%a5), OFF_LINK_Y(%a5)
    moveq #0, %d0
    move.b OFF_WARP_LEVEL(%a5), %d0
    bne 2f
    bsr warp_black
    bsr warp_cave_x
    bra 3f
2:  move.b OFF_ROOM_ID(%a5), OFF_CAVE_SOURCE_ROOM(%a5)     | uw_enter_level, with the screen black once the level's
    bsr warp_select_x                                    | file is read (so LOADING can be seen)
    bsr warp_history_x
    bsr warp_black
    bsr warp_start_x
3:  bsr warp_black                  | they set the new colours: black again until the time is up
    bra 9f
5:  subq.b #1, %d0                  | rising
    move.b %d0, OFF_LINK_Y(%a5)
    cmp.b OFF_WARP_Y0(%a5), %d0
    bne 9f
    clr.b OFF_WARP_PHASE(%a5)       | up: play goes on (and the music comes back)
9:  movem.l (%sp)+, %d0-%d2/%a0-%a1
    rts

| From main_loop while WARP_PHASE is set: Z clear when this frame is one of the black ones (nothing else runs in it).
warp_frame:
    movem.l %d0, -(%sp)
    move.b OFF_WARP_PHASE(%a5), %d0
    cmp.b #WARP_BLACK_IN, %d0
    beq 1f
    cmp.b #WARP_BLACK_OUT, %d0
    bne 7f
1:  move.l FR_CLOCK, OFF_LAST_CLOCK(%a5)    | not a late frame
    bsr warp_black
    subq.b #1, OFF_WARP_T(%a5)
    bne 8f
    cmp.b #WARP_BLACK_OUT, %d0      | the black is over: this frame shows the room (palette_sync puts the colours back)
    beq 2f
    clr.b OFF_WARP_PHASE(%a5)
    bra 7f
2:  move.b #WARP_RISE, OFF_WARP_PHASE(%a5)
    clr.b OFF_WARP_T(%a5)
    addi.b #WARP_DEPTH, OFF_LINK_Y(%a5)     | he starts under the ground below the doorway
    bsr warp_show_x         | the room without the Link enter_room drew on the doorway
    sfx SFX_STAIRS
7:  moveq #0, %d0
    movem.l (%sp)+, %d0
    rts
8:  moveq #1, %d0
    movem.l (%sp)+, %d0
    rts

| From leave_cave and uw_leave_level (at their start and again at their end): if Link went under by a black doorway,
| he comes up through it: the screen black now, then the rise (warp_frame).
warp_out:
    tst.b OFF_WARP_UG(%a5)
    beq 9f
    move.b #WARP_BLACK_OUT, OFF_WARP_PHASE(%a5)
    move.b #WARP_BLACK_FRAMES, OFF_WARP_T(%a5)
    bsr warp_black
9:  rts

| All sixteen colours black; palette_sync loads the right ones again once it is called after the black.
warp_black:
    movem.l %d0/%a0, -(%sp)
    movea.l #PALETTE_BASE, %a0
    moveq #7, %d0
1:  clr.l (%a0)+
    dbra %d0, 1b
    move.b #0x7e, OFF_PAL_LEVEL(%a5)
    movem.l (%sp)+, %d0/%a0
    rts

| After draw_link while sinking or rising: the clean room back over every line of him outside the doorway's square
| (the NES draws him behind the background, and only the doorway is the background's colour 0).
warp_clip:
    cmpi.b #WARP_SINK, OFF_WARP_PHASE(%a5)
    beq 0f
    cmpi.b #WARP_RISE, OFF_WARP_PHASE(%a5)
    bne 99f
0:  tst.b OFF_ERASE_VALID(%a5)
    beq 99f
    movem.l %d0-%d5/%a0-%a1, -(%sp)
    move.l OFF_ERASE_OFFSET(%a5), %d0
    divu.w #SCREEN_STRIDE, %d0
    moveq #0, %d1
    move.w %d0, %d1                 | d1 = his first line
    swap %d0
    moveq #0, %d2
    move.w %d0, %d2                 | d2 = the byte of his first group in the line
    moveq #0, %d3
    move.b OFF_WARP_Y0(%a5), %d3
    add.w #(3 - NES_PLAY_AREA_TOP + PLAYFIELD_TOP), %d3     | d3 = the doorway square's first line
    moveq #15, %d5
1:  move.w %d1, %d4
    sub.w %d3, %d4
    cmp.w #16, %d4
    blo 8f                          | over the doorway: he shows
    cmp.w #200, %d1
    bhs 8f
    move.w %d1, %d4
    mulu.w #SCREEN_STRIDE, %d4
    add.l %d2, %d4
    movea.l OFF_BG_CUR(%a5), %a0
    adda.l %d4, %a0
    movea.l OFF_SCREEN_PTR(%a5), %a1
    adda.l %d4, %a1
    move.l (%a0)+, (%a1)+           | both his groups
    move.l (%a0)+, (%a1)+
    move.l (%a0)+, (%a1)+
    move.l (%a0)+, (%a1)+
8:  addq.w #1, %d1
    dbra %d5, 1b
    movem.l (%sp)+, %d0-%d5/%a0-%a1
99: rts

| The routines out of a 16-bit branch's reach (farstub, dmon.s).
    farstub warp_cave_x, start_cave_entry
    farstub warp_select_x, uw_select_level
    farstub warp_history_x, history_clear
    farstub warp_start_x, uw_warp_to_start
    farstub warp_show_x, show_background
