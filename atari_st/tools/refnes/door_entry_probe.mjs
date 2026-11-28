// Door entry probe: how the ROM (jsnes) walks Link into a room he came to through a doorway, and when the
// shutter of that doorway closes.
//
//   node door_entry_probe.mjs [LEVEL] [ROUTE]
//
// ROUTE is a list of directions Link walks, comma separated; he is put at that door's side of the room he is in
// and the key is held until the room has changed. Every step but the last is only reported; the last one is
// printed frame by frame: the game mode (6 = leaving a room, 7 = the scroll, 4 = entering a room, 5 = play),
// Link's X/Y and facing, ObjGridOffset (the pixels left of the walk in, counted down to +/-8), DoorwayDir, the
// door command UpdateDoors is running and its timer, the opened-door mask and the shutter trigger.
//
// What it shows (Level 1, room $53 west into $52, whose east door is a shutter (type 7)):
//   EnteringRoomRelativePositions (Z_05.asm): through a door of type 0 (open), 5 (key) or 6 (key 2) the grid
//   offset starts at +/-$18, so Link walks $10 (16 pixels) in and stands inside the doorway; through any other
//   type, a shutter (7) included, it starts at +/-$28, so he walks $20 (32 pixels) and stands at the room's
//   bound, outside the doorway ($D2..$F1 is the doorway at the right edge), before the door is closed.
//   InitMode_EnterRoom sets the close command ($2) for the door he came through while still in mode 4;
//   UpdateDoors, called only in mode 5, lays the shut tiles on the first frame of play and sets DoorTimer to 8.
import {newGame, BTN} from "./nes.mjs";

const A = {mode: 0x12, level: 0x10, room: 0xEB, x: 0x70, y: 0x84, dir: 0x98, keys: 0x66E, bombs: 0x658,
  grid: 0x394, doorway: 0x53, cmd: 0x54, cmddir: 0x55, timer: 0x27, opened: 0xEE, shutter: 0x4CE};
const HEX = (v) => v.toString(16).padStart(2, "0");
const SIGNED = (v) => (v > 0x7f ? v - 0x100 : v);

function loadLevel(z, level) {
  z.wr(0x10, level); z.wr(0x12, 2); z.wr(0x13, 0); z.wr(0x11, 0);
  if (!z.runUntil(() => z.rd(A.mode) === 5 && z.rd(0x11) === 1, 600)) throw new Error("level did not load: " + z.state());
  z.run(30);
  z.wr(A.keys, 3); z.wr(A.bombs, 8);          // the probe is about doors, not about finding keys
}

const SPOT = {RIGHT: [0xd0, 0x8d], LEFT: [0x20, 0x8d], UP: [0x78, 0x5d], DOWN: [0x78, 0xbd]};

function settle(z) {                                  // wait for the scroll and the walk in to be over
  z.runUntil(() => z.rd(A.mode) === 5 && z.rd(A.grid) === 0 && z.rd(A.timer) === 0 && z.rd(A.cmd) === 0, 400);
  z.run(2);
}

function walkOut(z, dir, verbose) {
  settle(z);
  const from = z.rd(A.room);
  z.wr(A.x, SPOT[dir][0]); z.wr(A.y, SPOT[dir][1]); z.wr(A.grid, 0); z.run(2);
  z.nes.buttonDown(1, BTN[dir]);
  const frames = [];
  for (let i = 0; i < 240; i++) {
    z.wr(0x4F0, 0xF0);                        // invincible: the room's monsters do not interrupt the walk
    z.run(1);
    frames.push({f: i, mode: z.rd(A.mode), room: z.rd(A.room), x: z.rd(A.x), y: z.rd(A.y), dir: z.rd(A.dir),
      grid: SIGNED(z.rd(A.grid)), doorway: z.rd(A.doorway), cmd: z.rd(A.cmd), cmddir: z.rd(A.cmddir),
      timer: z.rd(A.timer), opened: z.rd(A.opened), shutter: z.rd(A.shutter)});
    if (z.rd(A.room) !== from) { z.nes.buttonUp(1, BTN[dir]); break; }
  }
  z.nes.buttonUp(1, BTN[dir]);
  for (let i = 0; i < 200; i++) {              // play on: the walk in runs, then the door closes
    z.wr(0x4F0, 0xF0);
    z.run(1);
    frames.push({f: frames.length, mode: z.rd(A.mode), room: z.rd(A.room), x: z.rd(A.x), y: z.rd(A.y),
      dir: z.rd(A.dir), grid: SIGNED(z.rd(A.grid)), doorway: z.rd(A.doorway), cmd: z.rd(A.cmd),
      cmddir: z.rd(A.cmddir), timer: z.rd(A.timer), opened: z.rd(A.opened), shutter: z.rd(A.shutter)});
  }
  if (verbose) {
    let prev = null;
    for (const f of frames) {
      const key = `${f.mode} ${f.room} ${f.grid} ${f.doorway} ${f.cmd} ${f.timer} ${f.opened} ${f.shutter}`;
      if (prev !== key)
        console.log(`  f=${String(f.f).padStart(3)} mode=${f.mode} room=${HEX(f.room)} X=${HEX(f.x)} Y=${HEX(f.y)}` +
          ` dir=${f.dir} grid=${f.grid} doorway=${f.doorway} cmd=${f.cmd} cmdDir=${HEX(f.cmddir)}` +
          ` doorTimer=${f.timer} opened=${HEX(f.opened)} shutter=${f.shutter}`);
      prev = key;
    }
  }
  const at = frames.findIndex((f) => f.room !== from);
  const walked = frames.filter((f) => f.mode === 4 && f.grid !== 0);
  if (walked.length) {
    const first = walked[0], last = walked[walked.length - 1];
    const dx = Math.abs(last.x - first.x), dy = Math.abs(last.y - first.y);
    console.log(`  walk in: ${HEX(first.x)},${HEX(first.y)} -> ${HEX(last.x)},${HEX(last.y)} ` +
      `(${(dx || dy)} pixels), grid offset ${first.grid} -> ${last.grid}`);
  }
  return frames[at === -1 ? frames.length - 1 : at];
}

const level = Number(process.argv[2] || 1);
const route = (process.argv[3] || "LEFT").split(",");
const z = newGame(false);
loadLevel(z, level);
console.log(`level ${level} starts in room ${HEX(z.rd(A.room))}`);
for (let i = 0; i < route.length; i++) {
  const d = route[i].trim().toUpperCase();
  const from = z.rd(A.room);
  const last = i === route.length - 1;
  if (last) console.log(`== room ${HEX(from)} out ${d}`);
  const r = walkOut(z, d, last);
  console.log(`  ${d}: ${HEX(from)} -> ${HEX(r.room)} at X=${HEX(r.x)} Y=${HEX(r.y)} facing ${r.dir}`);
  z.run(20);
}
