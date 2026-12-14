| ------------------------------------------------------------------------------- drawing without tearing or stalling
| Two things the screen on show must never see:
|
| scroll_frame (from update_scroll): a scroll writes every line of the playfield straight onto the screen on show (there
| is no spare buffer while two rooms are kept), and Link used to be drawn after the whole picture: the copy is slower
| than the beam and a scroll frame runs over a VBL, so the beam showed his lines without him and he flickered all
| through the scroll and the walk in through a doorway. Now the lines where he was and where he is now (at most 32)
| are put together first in a line buffer (REDRAW_BUF), he is drawn into it and it goes onto the screen in one copy, so
| those lines show the old Link or the new one, never none and never both; the rest of the room follows from the top
| down. While he walks in through the doorway the room stands still, and only those lines are drawn.
|
| uw_redraw_doors (shutters shutting and opening, a key door, a wall bombed open): only doorway tiles change, and
| uw_redraw_room drew all 704 tiles and copied the playfield to both screens, a stall of a few frames each time
| (Link entering a shutter room felt it as a lag when his shutter shut). The map is built again, compared with the
| old one (kept in REDRAW_BUF), and only the tiles that differ are drawn into the clean room and both screens.

    .equ REDRAW_LINES, 32                       | REDRAW_BUF holds this many lines of 160 bytes

| ------------------------------------------------------------------------------------------------------ the scroll
| d0-d7/a0-a4 kept. Uses SCROLL_STEP and SCROLL_DIR as compose_horizontal/compose_vertical do.
scroll_frame:
    movem.l %d0-%d7/%a0-%a4, -(%sp)
    tst.b OFF_LEVEL(%a5)
    beq 0f
    tst.b OFF_LINK_AUTOWALK(%a5)
    bne 0f
    | A dungeon's scroll shows no Link at all (Link_EndMoveAndAnimateBetweenRooms returns at once when CurLevel is
    | not 0); he comes back for the walk in through the doorway. Only the room, then.
    moveq #0, %d0
    move.w #PLAYFIELD_HEIGHT, %d1
    bsr scroll_rows_screen
    clr.b OFF_ERASE_VALID(%a5)          | nothing of him on the screen to clean up after
    bra 9f
0:
    | d6 .. d7-1: Link's lines in the playfield now (rows counted from its top; empty when he is off it)
    moveq #0, %d6
    move.b OFF_LINK_Y(%a5), %d6
    sub.w #(LINK_Y_BIAS + PLAYFIELD_TOP), %d6
    bsr redraw_band
    move.w %d0, %d6
    move.w %d1, %d7
    | d4 .. d5-1: his lines where he was drawn last (ERASE_OFFSET)
    moveq #0, %d4
    moveq #0, %d5
    tst.b OFF_ERASE_VALID(%a5)
    beq 1f
    move.l OFF_ERASE_OFFSET(%a5), %d0
    divu.w #SCREEN_STRIDE, %d0
    ext.l %d0
    sub.w #PLAYFIELD_TOP, %d0
    move.w %d0, %d6                     | (redraw_band takes d6)
    bsr redraw_band
    move.w %d0, %d4
    move.w %d1, %d5
    move.b OFF_LINK_Y(%a5), %d6         | d6, d7 again
    and.w #0xff, %d6
    sub.w #(LINK_Y_BIAS + PLAYFIELD_TOP), %d6
    move.w %d0, -(%sp)
    move.w %d1, -(%sp)
    bsr redraw_band
    move.w %d0, %d6
    move.w %d1, %d7
    move.w (%sp)+, %d1
    move.w (%sp)+, %d0
1:  | d2 .. d3-1: both together (the old lines only if the two fit the buffer)
    move.w %d6, %d2
    move.w %d7, %d3
    cmp.w %d4, %d5
    ble 4f                              | no old lines
    cmp.w %d6, %d7
    bgt 2f
    move.w %d4, %d2                     | no new lines: the old ones alone
    move.w %d5, %d3
    bra 4f
2:  cmp.w %d4, %d2
    ble 3f
    move.w %d4, %d2
3:  cmp.w %d5, %d3
    bge 31f
    move.w %d5, %d3
31: move.w %d3, %d0
    sub.w %d2, %d0
    cmp.w #REDRAW_LINES, %d0
    ble 4f
    move.w %d6, %d2                     | too far apart: the new lines alone
    move.w %d7, %d3
4:  cmp.w %d2, %d3
    ble 6f
    | those lines into the line buffer, which stands for the screen's lines from PLAYFIELD_TOP + d2 on
    lea OFF_REDRAW_BUF(%a5), %a4
    move.w %d2, %d0
    add.w #PLAYFIELD_TOP, %d0
    mulu.w #SCREEN_STRIDE, %d0
    suba.l %d0, %a4
    move.w %d2, %d0
    move.w %d3, %d1
    bsr scroll_rows_to
    cmp.w %d6, %d7
    ble 5f
    move.l OFF_SCREEN_PTR(%a5), -(%sp)
    move.l %a4, OFF_SCREEN_PTR(%a5)
    tst.b OFF_LEVEL(%a5)
    bne 51f
    bsr draw_link_r                     | only his lines d6 .. d7-1 (link_clipped keeps him off the ribbon)
    bra 52f
51: | A dungeon's walk in (the only time he is drawn in a dungeon's scroll): the outer 16 pixels hide him as they do
    | in play (link_rim, which draw_link calls in MODE_PLAY), with the new room as the clean picture: BG_NEXT holds it
    | until finish_scroll swaps the two.
    move.b OFF_GAME_MODE(%a5), -(%sp)
    move.l OFF_BG_CUR(%a5), -(%sp)
    move.b #MODE_PLAY, OFF_GAME_MODE(%a5)
    move.l OFF_BG_NEXT(%a5), OFF_BG_CUR(%a5)
    bsr draw_link_r
    move.l (%sp)+, OFF_BG_CUR(%a5)
    move.b (%sp)+, OFF_GAME_MODE(%a5)
52: move.l (%sp)+, OFF_SCREEN_PTR(%a5)
5:  lea OFF_REDRAW_BUF(%a5), %a0        | onto the screen in one copy
    adda.l #PLAYFIELD_LEFT, %a0
    movea.l OFF_SCREEN_PTR(%a5), %a1
    move.w %d2, %d0
    add.w #PLAYFIELD_TOP, %d0
    mulu.w #SCREEN_STRIDE, %d0
    adda.l %d0, %a1
    adda.l #PLAYFIELD_LEFT, %a1
    move.w %d3, %d0
    sub.w %d2, %d0
    move.w #PLAYFIELD_BYTES, %d1
    bsr blit_rect_r
6:  | the rest of the room, from the top down (not while he walks in: the room stands still and is on show already)
    tst.b OFF_LINK_AUTOWALK(%a5)
    bne 7f
    moveq #0, %d0
    move.w %d2, %d1
    cmp.w %d2, %d3
    bgt 61f
    move.w #PLAYFIELD_HEIGHT, %d1       | nothing went through the buffer: all of it
61: bsr scroll_rows_screen
    cmp.w %d2, %d3
    ble 7f
    move.w %d3, %d0
    move.w #PLAYFIELD_HEIGHT, %d1
    bsr scroll_rows_screen
7:  cmp.w %d6, %d7
    bgt 9f
    bsr draw_link_r                     | he is not over the playfield (or not in the buffer): drawn as before
9:  movem.l (%sp)+, %d0-%d7/%a0-%a4
    rts

| d6.w = the first of sixteen lines (from the playfield's top, may be negative): d0 .. d1-1 = those inside it (d1 <= d0
| when none are).
redraw_band:
    move.w %d6, %d0
    move.w %d6, %d1
    add.w #16, %d1
    tst.w %d0
    bpl 1f
    moveq #0, %d0
1:  cmp.w #PLAYFIELD_HEIGHT, %d1
    ble 2f
    move.w #PLAYFIELD_HEIGHT, %d1
2:  cmp.w #PLAYFIELD_HEIGHT, %d0
    blt 3f
    move.w %d1, %d0
3:  rts

| Rows d0 .. d1-1 of the scroll's picture onto the screen being drawn (SCREEN_PTR).
scroll_rows_screen:
    move.l %a4, -(%sp)
    movea.l OFF_SCREEN_PTR(%a5), %a4
    bsr scroll_rows_to
    movea.l (%sp)+, %a4
    rts

| Rows d0 .. d1-1 of the picture of this scroll step into the screen at a4 (its playfield rows d0 .. d1-1 are written).
| Sideways, each row is the old room's part and the new room's part side by side; up and down, a row comes from one
| room or the other (compose_horizontal and compose_vertical, the same pieces).
scroll_rows_to:
    movem.l %d0-%d7/%a0-%a4, -(%sp)
    move.w %d0, %d6                     | d6 = first row
    move.w %d1, %d7                     | d7 = end row
    cmp.w %d6, %d7
    ble 9f
    movea.l OFF_BG_CUR(%a5), %a2
    adda.l #PLAYFIELD_ORIGIN, %a2
    movea.l OFF_BG_NEXT(%a5), %a3
    adda.l #PLAYFIELD_ORIGIN, %a3
    adda.l #PLAYFIELD_ORIGIN, %a4
    move.w OFF_SCROLL_STEP(%a5), %d5
    move.b OFF_SCROLL_DIR(%a5), %d0
    and.b #DIR_VERTICAL, %d0
    bne 20f
    | Sideways: d3 bytes of the new room, d4 of the old, on every row.
    mulu.w #SCROLL_STEP_BYTES, %d5
    move.w %d5, %d3
    move.w #PLAYFIELD_BYTES, %d4
    sub.w %d3, %d4
    move.w %d6, %d0
    mulu.w #SCREEN_STRIDE, %d0
    adda.l %d0, %a2
    adda.l %d0, %a3
    adda.l %d0, %a4
    move.w %d7, %d0
    sub.w %d6, %d0                      | rows
    btst #0, OFF_SCROLL_DIR(%a5)
    beq 12f
    movea.l %a2, %a0                    | leaving to the right: the old room's right part, then the new room's left
    adda.w %d3, %a0
    movea.l %a4, %a1
    move.w %d4, %d1
    bsr blit_rect_r
    movea.l %a3, %a0
    movea.l %a4, %a1
    adda.w %d4, %a1
    move.w %d3, %d1
    bsr blit_rect_r
    bra 9f
12: movea.l %a3, %a0                    | leaving to the left: the new room's right part, then the old room's left
    adda.w %d4, %a0
    movea.l %a4, %a1
    move.w %d3, %d1
    bsr blit_rect_r
    movea.l %a2, %a0
    movea.l %a4, %a1
    adda.w %d3, %a1
    move.w %d4, %d1
    bsr blit_rect_r
    bra 9f
20: | Up and down: screen rows below `split` come from room P at row + p0, the rest from room Q at row - split.
    mulu.w #SCROLL_STEP_PIXELS, %d5
    move.w %d5, %d3                     | lines of the new room on screen
    move.w #PLAYFIELD_HEIGHT, %d4
    sub.w %d3, %d4                      | lines of the old room
    btst #2, OFF_SCROLL_DIR(%a5)
    beq 21f
    move.w %d4, %d2                     | leaving downwards: P = the old room from row d3, Q = the new room
    move.w %d3, %d5                     | d5 = p0
    movea.l %a2, %a0                    | a0 = P
    movea.l %a3, %a1                    | a1 = Q
    bra 22f
21: move.w %d3, %d2                     | leaving upwards: P = the new room from row d4, Q = the old room
    move.w %d4, %d5
    movea.l %a3, %a0
    movea.l %a2, %a1
22: movea.l %a1, %a3                    | a3 = Q
    movea.l %a0, %a2                    | a2 = P
    | piece 1: rows d6 .. min(d7, split)-1 from P
    move.w %d7, %d1
    cmp.w %d2, %d1
    ble 23f
    move.w %d2, %d1
23: move.w %d1, %d0
    sub.w %d6, %d0                      | rows in piece 1
    ble 24f
    move.w %d6, %d1
    add.w %d5, %d1
    mulu.w #SCREEN_STRIDE, %d1
    movea.l %a2, %a0
    adda.l %d1, %a0
    move.w %d6, %d1
    mulu.w #SCREEN_STRIDE, %d1
    movea.l %a4, %a1
    adda.l %d1, %a1
    move.w #PLAYFIELD_BYTES, %d1
    bsr blit_rect_r
24: | piece 2: rows max(d6, split) .. d7-1 from Q
    move.w %d6, %d1
    cmp.w %d2, %d1
    bge 25f
    move.w %d2, %d1
25: move.w %d7, %d0
    sub.w %d1, %d0                      | rows in piece 2
    ble 9f
    move.w %d1, %d3                     | first screen row
    sub.w %d2, %d1
    mulu.w #SCREEN_STRIDE, %d1
    movea.l %a3, %a0
    adda.l %d1, %a0
    mulu.w #SCREEN_STRIDE, %d3
    movea.l %a4, %a1
    adda.l %d3, %a1
    move.w #PLAYFIELD_BYTES, %d1
    bsr blit_rect_r
9:  movem.l (%sp)+, %d0-%d7/%a0-%a4
    rts

| ------------------------------------------------------------------------------------------------------- the doors
| Draw again only what the doors changed in the room Link is in (uw_redraw_room for door changes alone).
uw_redraw_doors:
    movem.l %d0-%d7/%a0-%a4, -(%sp)
    lea OFF_UW_MAP(%a5), %a0            | the map as it is drawn now
    lea OFF_REDRAW_BUF(%a5), %a1
    move.w #(704 / 4 - 1), %d0
1:  move.l (%a0)+, (%a1)+
    dbra %d0, 1b
    moveq #0, %d0
    move.b OFF_ROOM_ID(%a5), %d0
    lea OFF_UW_MAP(%a5), %a0
    move.b OFF_UW_ENTER_MASK(%a5), %d1
    bsr uw_build_map_r
    move.b #1, OFF_BLOCK_KEEP(%a5)      | (as uw_redraw_room: a landed block stays where it landed)
    bsr block_keep_r
    clr.b OFF_BLOCK_KEEP(%a5)
    lea OFF_UW_MAP(%a5), %a0
    bsr uw_open_false_walls_r
    tst.b OFF_ROOM_DARK(%a5)
    beq 2f
    tst.b OFF_ROOM_LIT(%a5)
    beq 9f                              | a dark room shows no doors: the map is all that changes
2:  lvtab TILES, %a3
    lea OFF_UW_MAP(%a5), %a0
    lea OFF_REDRAW_BUF(%a5), %a1
    moveq #0, %d7                       | d7 = tile index
3:  move.b 0(%a0, %d7.w), %d0
    cmp.b 0(%a1, %d7.w), %d0
    beq 8f
    | tile d7 changed: row d7 / 32, column d7 & 31
    move.w %d7, %d1
    lsr.w #5, %d1
    mulu.w #(SCREEN_STRIDE * 8), %d1
    move.w %d7, %d2
    and.w #31, %d2
    move.w %d2, %d3
    lsr.w #1, %d2
    lsl.w #3, %d2                       | the 16-pixel group's 8 bytes
    and.w #1, %d3                       | which half of it
    add.w %d3, %d2
    ext.l %d2
    add.l %d2, %d1
    add.l #PLAYFIELD_ORIGIN, %d1        | d1 = the tile's byte offset in a screen
    movem.l %d7/%a0, -(%sp)
    adda.w %d7, %a0                     | uw_draw_tile reads (a0)+
    movea.l OFF_BG_CUR(%a5), %a2
    adda.l %d1, %a2
    bsr uw_draw_tile_r
    movem.l (%sp)+, %d7/%a0
    movea.l OFF_SCREEN_PTR(%a5), %a2
    bsr redraw_tile_copy
    tst.b OFF_DBL_ACTIVE(%a5)
    beq 8f
    movea.l OFF_BG_NEXT(%a5), %a2       | the other screen as well
    bsr redraw_tile_copy
8:  addq.w #1, %d7
    cmp.w #704, %d7
    blo 3b
9:  movem.l (%sp)+, %d0-%d7/%a0-%a4
    rts

| The tile at byte offset d1 copied from the clean room to the screen at a2 (eight lines, four plane bytes each).
redraw_tile_copy:
    movem.l %d0/%a2/%a4, -(%sp)
    movea.l OFF_BG_CUR(%a5), %a4
    adda.l %d1, %a4
    adda.l %d1, %a2
    moveq #7, %d0
1:  move.b (%a4), (%a2)
    move.b 2(%a4), 2(%a2)
    move.b 4(%a4), 4(%a2)
    move.b 6(%a4), 6(%a2)
    lea SCREEN_STRIDE(%a4), %a4
    lea SCREEN_STRIDE(%a2), %a2
    dbra %d0, 1b
    movem.l (%sp)+, %d0/%a2/%a4
    rts

| What redraw.s calls, out of a 16-bit branch's reach (farstub, dmon.s).
    farstub draw_link_r, draw_link
    farstub blit_rect_r, blit_rect
    farstub uw_build_map_r, uw_build_map
    farstub block_keep_r, block_keep
    farstub uw_open_false_walls_r, uw_open_false_walls
    farstub uw_draw_tile_r, uw_draw_tile
