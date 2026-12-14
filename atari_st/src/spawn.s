| spawn.s - where a room's monsters set out for, as the ROM does it.
|
| The ROM chooses a monster's first heading in InitWalker (Z_04.asm), from where it stands and the chase target:
| across, away from the target, when the vertical distance is the larger (an unsigned compare of the two
| differences, so a quirk of the 6502 decides it more often than geometry), else up or down toward it. The chase
| target is not always Link: ChaseTarget (Z_07.asm, UpdatePlay) swaps every 0 to 7 tenths of a second between Link
| and somewhere else - Link's place mirrored across the room when he has not moved, else the place he was. Before,
| the port aimed every monster at Link all the time and gave it a heading by its slot number.
|
| Included last: the code before the far stubs has no reach to spare.

| d5 = a monster a room's spawn has just put down. Its heading is chosen in the first frame of play, after the
| chase target has had its turn (the ROM runs InitObject there); until then it gets one by its slot.
spawn_dir_later:
    movem.l %d0/%d2/%a0, -(%sp)
    move.b %d5, %d0
    andi.b #3, %d0
    moveq #1, %d2
    lsl.b %d0, %d2
    move.b %d2, OFF_ENEMY_DIR(%a5, %d5.w)
    lea OFF_SPAWN_PEND(%a5), %a0
    move.b #1, 0(%a0, %d5.w)
    movem.l (%sp)+, %d0/%d2/%a0
    rts

| d5 = a monster that walks in from the edge: InitObject runs for it at once.
spawn_dir_now:
    movem.l %d0/%d2, -(%sp)
    move.b %d5, %d0
    andi.b #3, %d0
    moveq #1, %d2
    lsl.b %d0, %d2
    move.b %d2, OFF_ENEMY_DIR(%a5, %d5.w)
    movem.l (%sp)+, %d0/%d2
    bra spawn_walker_dir

| d5 = a monster. When its type is one that InitWalker sets off (walker_types), it faces as InitWalker says.
spawn_walker_dir:
    movem.l %d0-%d3/%a0, -(%sp)
    moveq #0, %d0
    move.b OFF_ENEMY_TYPE(%a5, %d5.w), %d0
    ltab mon_table, %a0
    lsl.w #3, %d0
    move.b 0(%a0, %d0.w), %d0       | the NES type
    and.w #0x7f, %d0
    move.w %d0, %d1
    lsr.w #3, %d1
    ltab walker_types, %a0
    btst %d0, 0(%a0, %d1.w)         | (btst on memory takes the bit number mod 8)
    beq 9f
    move.b OFF_CHASE_X(%a5), %d0
    sub.b OFF_ENEMY_X(%a5, %d5.w), %d0  | d0 = horizontal difference
    bcs 1f
    moveq #DIR_LEFT, %d1            | the target to the right: away from it, left
    bra 2f
1:  moveq #DIR_RIGHT, %d1
2:  move.b OFF_CHASE_Y(%a5), %d2
    sub.b OFF_ENEMY_Y(%a5, %d5.w), %d2  | d2 = vertical difference
    bcs 3f
    moveq #DIR_DOWN, %d3            | toward it
    bra 4f
3:  moveq #DIR_UP, %d3
4:  cmp.b %d0, %d2
    bhs 5f
    move.b %d3, %d1
5:  move.b %d1, OFF_ENEMY_DIR(%a5, %d5.w)
9:  movem.l (%sp)+, %d0-%d3/%a0
    rts

| AssignObjSpawnPositions (Z_05.asm); keeps nothing. a1 = the room's record, d1.w = how many monsters (not 0). The spawn list
| for Link's heading is read from SpawnCycle on, round and round, until nine safe spots have been found (or all
| the monsters have one, when there are more); a spot is safe when the tile at its hotspot can be walked on and
| it is not within $22 of Link on both axes. Monster k takes the k-th safe spot, and SpawnCycle is left where the
| search ended, so the next room starts there: the same screen does not put its monsters in the same places
| every time, and a monster is not always waiting in front of Link. (The port used to start at the list's first
| spot every time and to want all four tiles of a square free.)
spawn_place:

    moveq #0, %d3
    move.b OFF_LINK_DIR(%a5), %d3
    bsr spawn_list_index_x
    lea enemy_spawn_lists(%pc), %a0
    mulu.w #9, %d0
    adda.w %d0, %a0

    moveq #0, %d4               | spawn spots tried
    moveq #0, %d5               | safe spots found (AssignObjSpawnPositions: nine of them, from SpawnCycle on)
1:  cmp.w #90, %d4
    bhs 8f
    cmp.w %d1, %d5
    blo 10f
    cmp.w #9, %d5
    bhs 8f
10: moveq #0, %d0
    move.b OFF_SPAWN_CYCLE(%a5), %d0
    add.w %d4, %d0
    divu.w #9, %d0
    swap %d0                        | spot = (SpawnCycle + tries) mod 9
    move.b 0(%a0, %d0.w), %d0
    addq.w #1, %d4
    move.w %d0, %d6
    lsl.w #4, %d6
    and.w #0x00ff, %d6          | X
    move.w %d0, %d7
    and.w #0x00f0, %d7
    or.w #0x000d, %d7           | Y

    move.w %d6, %d2
    move.w %d7, %d3
    bsr spawn_tile_blocked
    tst.w %d0
    bne 1b

    moveq #0, %d0               | not on top of Link
    move.b OFF_LINK_X(%a5), %d0
    sub.w %d6, %d0
    bpl 2f
    neg.w %d0
2:  cmp.w #0x22, %d0
    bhs 3f
    moveq #0, %d0
    move.b OFF_LINK_Y(%a5), %d0
    sub.w %d7, %d0
    bpl 4f
    neg.w %d0
4:  cmp.w #0x22, %d0
    blo 1b

3:  cmp.w %d1, %d5
    blo 11f
    addq.w #1, %d5              | a safe spot no monster needs: it still counts
    bra 1b
11: move.b %d6, OFF_ENEMY_X(%a5, %d5.w)
    move.b %d7, OFF_ENEMY_Y(%a5, %d5.w)
    moveq #0, %d0
    move.w %d5, %d0
    cmp.w #8, %d0
    blo 5f
    moveq #7, %d0               | a count above eight (the worms, Patra) repeats the record's last monster
5:  move.b 6(%a1, %d0.w), %d0   | monster index from the room record
    move.b %d0, OFF_ENEMY_TYPE(%a5, %d5.w)
    ltab mon_table, %a2
    lsl.w #3, %d0
    move.b 1(%a2, %d0.w), %d0
    move.b %d0, OFF_ENEMY_HP(%a5, %d5.w)
    move.b #1, OFF_ENEMY_ACTIVE(%a5, %d5.w)
    bsr spawn_dir_later           | its first heading is chosen in the first frame (InitWalker, spawn.s)
    move.b %d5, %d0
    addq.b #1, %d0
    move.b %d0, OFF_ENEMY_COUNT(%a5)    | a boss that puts down more pieces needs this one counted
    bsr spawn_init_special_x
    bsr spawn_cloud_begin_x                 | a monster is put down in a spawn cloud (when the ROM's initialiser leaves one)
    addq.w #1, %d5
    bra 1b
8:  moveq #0, %d0
    move.b OFF_SPAWN_CYCLE(%a5), %d0
    add.w %d4, %d0
    divu.w #9, %d0
    swap %d0
    move.b %d0, OFF_SPAWN_CYCLE(%a5)    | where the next room starts
    cmp.w %d1, %d5
    bls 12f
    move.w %d1, %d5
12: cmp.b OFF_ENEMY_COUNT(%a5), %d5     | (the pieces a boss made are counted already)
    bls 9f
    move.b %d5, OFF_ENEMY_COUNT(%a5)
9:  rts

| d2.w = X, d3.w = Y of a spawn spot. Returns d0.w = 1 when the tile at its hotspot cannot be walked on
| (IsSafeToSpawn: GetCollidableTileStill, the tile at X, Y + $B).
spawn_tile_blocked:
    movem.l %d1-%d5/%a0-%a2, -(%sp)
    exg %d2, %d3
    add.w #(0x0b - NES_PLAY_AREA_TOP), %d2
    lsr.w #3, %d2                   | row
    lsr.w #3, %d3                   | column
    bsr spawn_fetch_tile_x
    bsr spawn_tile_blocks_x
    movem.l (%sp)+, %d1-%d5/%a0-%a2
    rts

| Once a frame in play, before the monsters move (the ROM's UpdatePlay after UpdatePlayer).
chase_update:
    movem.l %d0-%d1/%d5/%a0, -(%sp)
    moveq #0, %d0                   | the long timers step down every tenth frame
    move.w OFF_FRAME_COUNTER(%a5), %d0
    divu.w #10, %d0
    swap %d0
    tst.w %d0
    bne 1f
    tst.b OFF_CHASE_LONG(%a5)
    beq 1f
    subq.b #1, OFF_CHASE_LONG(%a5)
1:  tst.b OFF_CHASE_OTHER(%a5)
    bne 2f
    move.b OFF_LINK_X(%a5), OFF_CHASE_X(%a5)
    move.b OFF_LINK_Y(%a5), OFF_CHASE_Y(%a5)
2:  tst.b OFF_CHASE_LONG(%a5)
    bne 3f
    bsr spawn_rand8_x
    and.b #7, %d0
    move.b %d0, OFF_CHASE_LONG(%a5)
    eori.b #1, OFF_CHASE_OTHER(%a5)
    beq 3f
    move.b OFF_CHASE_X(%a5), %d0    | Link has not moved since the last frame: his place mirrored across the room
    cmp.b OFF_LINK_X(%a5), %d0
    bne 3f
    not.b OFF_CHASE_X(%a5)
    not.b OFF_CHASE_Y(%a5)
3:  tst.b OFF_FOOD_TIMER(%a5)       | the food on the floor draws them (UpdateFood, after this)
    beq 4f
    cmpi.b #ITEM_FOOD_STATE, (OFF_ITEM_ACTIVE + FOOD_SLOT)(%a5)
    bne 4f
    move.b (OFF_ITEM_X + FOOD_SLOT)(%a5), OFF_CHASE_X(%a5)
    move.b (OFF_ITEM_Y + FOOD_SLOT)(%a5), OFF_CHASE_Y(%a5)
4:  lea OFF_SPAWN_PEND(%a5), %a0    | the monsters put down by the room's spawn choose their headings now
    moveq #0, %d5
5:  tst.b 0(%a0, %d5.w)
    beq 7f
    clr.b 0(%a0, %d5.w)
    tst.b OFF_ENEMY_ACTIVE(%a5, %d5.w)
    bne 6f
    lea OFF_ENEMY_CLOUD(%a5), %a0
    tst.b 0(%a0, %d5.w)
    lea OFF_SPAWN_PEND(%a5), %a0
    beq 7f
6:  bsr spawn_walker_dir
7:  addq.w #1, %d5
    cmp.w #MAX_ENEMIES, %d5
    blo 5b
    movem.l (%sp)+, %d0-%d1/%d5/%a0
    rts

| SpawnPosList0-3 (Z_05.asm): the spawn spots (square row in the high nibble, column in the low) for Link going
| right, left, down and up.
enemy_spawn_lists:
    .byte 0x55, 0xb5, 0x78, 0x98, 0x7a, 0x9a, 0x6c, 0xac, 0x8d
    .byte 0x82, 0x63, 0xa3, 0x75, 0x95, 0x77, 0x97, 0x5a, 0xba
    .byte 0xa3, 0x75, 0xb5, 0x96, 0x87, 0x99, 0x7a, 0xba, 0xac
    .byte 0x63, 0x55, 0x95, 0x76, 0x88, 0x79, 0x5a, 0x9a, 0x6c
    .align 2

| What spawn.s calls, out of a 16-bit branch's reach (farstub, dmon.s).
    farstub spawn_rand8_x, rand8
    farstub spawn_list_index_x, enemy_spawn_list_index
    farstub spawn_init_special_x, enemy_init_special
    farstub spawn_cloud_begin_x, cloud_begin
    farstub spawn_fetch_tile_x, fetch_tile
    farstub spawn_tile_blocks_x, tile_blocks
