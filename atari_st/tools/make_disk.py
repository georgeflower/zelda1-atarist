#!/usr/bin/env python3
"""Make a 720 KB double-sided Atari ST floppy image (.st) holding the game: ZELDAST.PRG and CONTROLS.TXT in the root, the
data files (INTRO.DAT, LEVEL*.DAT) in the folder DATA.

The image is plain FAT12 as TOS writes it (80 tracks, 2 sides, 9 sectors of 512 bytes, 2 sectors a cluster, one root
directory of 112 entries). It is not a boot disk: open the drive on the desktop and run ZELDAST.PRG. A Gotek or HxC reads
it as it is, and Hatari takes it as a floppy image.

    make_disk.py OUT.st FILE [FILE ...]        (each FILE is a path, stored under its upper-case 8.3 name in the root;
                                              DIR/=FILE puts it in the folder DIR, one level deep)
"""
from __future__ import annotations

import datetime
import struct
import sys
from pathlib import Path

SECTOR = 512
SECTORS_PER_TRACK = 9
SIDES = 2
TRACKS = 80
TOTAL_SECTORS = SECTORS_PER_TRACK * SIDES * TRACKS      # 1440
PER_CLUSTER = 2
RESERVED = 1
FATS = 2
PER_FAT = 5
ROOT_ENTRIES = 112
MEDIA = 0xF9


class DiskFull(Exception):
    pass


def short_name(name: str) -> bytes:
    base, _, ext = name.upper().partition(".")
    if not 0 < len(base) <= 8 or len(ext) > 3:
        raise ValueError(f"{name!r} is not an 8.3 name")
    return base.ljust(8).encode("ascii") + ext.ljust(3).encode("ascii")


def build_disk(files: list[tuple[str, bytes]], label: str = "ZELDA", when: datetime.datetime | None = None) -> bytes:
    """The image of a disk with `files` (name, contents) in the given order; a name "FOLDER/NAME.EXT" goes in that folder."""
    when = when or datetime.datetime(2026, 1, 1)
    root_sectors = ROOT_ENTRIES * 32 // SECTOR
    data_start = RESERVED + FATS * PER_FAT + root_sectors
    clusters = (TOTAL_SECTORS - data_start) // PER_CLUSTER
    cluster_bytes = PER_CLUSTER * SECTOR
    image = bytearray(TOTAL_SECTORS * SECTOR)

    boot = bytearray(SECTOR)
    boot[0:3] = b"\xeb\x3c\x90"
    boot[3:8] = b"ZELDA"
    struct.pack_into("<HBHBHHBHHHL", boot, 11, SECTOR, PER_CLUSTER, RESERVED, FATS, ROOT_ENTRIES, TOTAL_SECTORS,
                     MEDIA, PER_FAT, SECTORS_PER_TRACK, SIDES, 0)
    boot[8:11] = b"\x5a\x4c\x31"          # the serial number TOS looks at to see a disk change
    image[:SECTOR] = boot

    fat = bytearray(PER_FAT * SECTOR)

    def set_fat(n: int, value: int) -> None:
        at = n * 3 // 2
        if n & 1:
            fat[at] = (fat[at] & 0x0F) | ((value & 0x0F) << 4)
            fat[at + 1] = (value >> 4) & 0xFF
        else:
            fat[at] = value & 0xFF
            fat[at + 1] = (fat[at + 1] & 0xF0) | ((value >> 8) & 0x0F)

    set_fat(0, 0xF00 | MEDIA)
    set_fat(1, 0xFFF)
    stamp_time = (when.hour << 11) | (when.minute << 5) | (when.second // 2)
    stamp_date = ((when.year - 1980) << 9) | (when.month << 5) | when.day
    root = (RESERVED + FATS * PER_FAT) * SECTOR
    image[root : root + 32] = (label.upper().ljust(11).encode("ascii")[:11] + b"\x08" + bytes(10)
                               + struct.pack("<HH", stamp_time, stamp_date) + bytes(6))
    next_cluster = 2

    def put_data(name: str, data: bytes) -> int:
        """Writes data into a chain of fresh clusters; the first cluster's number."""
        nonlocal next_cluster
        need = max(1, -(-len(data) // cluster_bytes))
        if next_cluster + need > clusters + 2:
            raise DiskFull(f"{name} does not fit: {next_cluster - 2 + need} of {clusters} clusters")
        first = next_cluster
        for k in range(need):
            set_fat(first + k, first + k + 1 if k < need - 1 else 0xFFF)
            at = (data_start + (first + k - 2) * PER_CLUSTER) * SECTOR
            chunk = data[k * cluster_bytes : (k + 1) * cluster_bytes]
            image[at : at + len(chunk)] = chunk
        next_cluster += need
        return first

    def dir_entry(raw_name: bytes, attr: int, cluster: int, size: int) -> bytes:
        return raw_name + bytes([attr]) + bytes(10) + struct.pack("<HHHL", stamp_time, stamp_date, cluster, size)

    folders: dict[str, list[tuple[str, bytes]]] = {}
    top: list[tuple[str, bytes]] = []
    for name, data in files:
        folder, _, leaf = name.rpartition("/")
        if folder:
            if "/" in folder:
                raise ValueError(f"{name!r}: one folder deep at most")
            folders.setdefault(folder.upper(), []).append((leaf, data))
        else:
            top.append((name, data))
    if len(top) + len(folders) + 1 > ROOT_ENTRIES:
        raise DiskFull("too many files")
    entries = []
    for name, data in top:
        entries.append(dir_entry(short_name(name), 0x20, put_data(name, data), len(data)))
    for folder, inside in folders.items():
        size = (len(inside) + 2) * 32
        first = next_cluster
        listing = bytearray(-(-size // cluster_bytes) * cluster_bytes)
        listing[0:32] = dir_entry(b".          ", 0x10, first, 0)
        listing[32:64] = dir_entry(b"..         ", 0x10, 0, 0)
        put_data(folder, bytes(listing))                 # its clusters now, the entries are filled in below
        for k, (leaf, data) in enumerate(inside):
            listing[64 + 32 * k : 96 + 32 * k] = dir_entry(short_name(leaf), 0x20, put_data(leaf, data), len(data))
        at = (data_start + (first - 2) * PER_CLUSTER) * SECTOR
        image[at : at + len(listing)] = listing
        entries.append(dir_entry(short_name(folder), 0x10, first, 0))
    for k, raw in enumerate(entries):
        at = root + (k + 1) * 32
        image[at : at + 32] = raw
    for f in range(FATS):
        at = (RESERVED + f * PER_FAT) * SECTOR
        image[at : at + len(fat)] = fat
    return bytes(image)


def read_disk(image: bytes) -> dict[str, bytes]:
    """The files of an image made by `build_disk`, a file in a folder as "FOLDER/NAME.EXT" (for the tests and a look inside)."""
    if len(image) != TOTAL_SECTORS * SECTOR:
        raise ValueError("not a 720 KB image")
    fat_at = RESERVED * SECTOR
    root = (RESERVED + FATS * PER_FAT) * SECTOR
    data_start = RESERVED + FATS * PER_FAT + ROOT_ENTRIES * 32 // SECTOR

    def next_of(n: int) -> int:
        at = fat_at + n * 3 // 2
        pair = image[at] | (image[at + 1] << 8)
        return (pair >> 4) if n & 1 else (pair & 0xFFF)

    def chain(cluster: int, size: int | None) -> bytes:
        out = bytearray()
        while cluster < 0xFF8 and (size is None or len(out) < size):
            at = (data_start + (cluster - 2) * PER_CLUSTER) * SECTOR
            out.extend(image[at : at + PER_CLUSTER * SECTOR])
            cluster = next_of(cluster)
        return bytes(out if size is None else out[:size])

    def listing(raw_dir: bytes, prefix: str, files: dict[str, bytes]) -> None:
        for at in range(0, len(raw_dir), 32):
            raw = raw_dir[at : at + 32]
            if raw[0] == 0:
                break
            if raw[11] & 0x08 or raw[0] == 0x2E:
                continue
            name = raw[:8].decode("ascii").rstrip()
            ext = raw[8:11].decode("ascii").rstrip()
            cluster, size = struct.unpack_from("<HL", raw, 26)
            if raw[11] & 0x10:
                listing(chain(cluster, None), prefix + name + "/", files)
            else:
                files[prefix + name + "." + ext] = chain(cluster, size)

    files: dict[str, bytes] = {}
    listing(image[root : root + ROOT_ENTRIES * 32], "", files)
    return files


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    out = Path(argv[1])
    files = []
    for arg in argv[2:]:
        folder, eq, path = arg.partition("=")
        if not eq:
            folder, path = "", arg
        files.append((folder.rstrip("/") + "/" + Path(path).name if folder else Path(path).name, Path(path).read_bytes()))
    image = build_disk(files, when=datetime.datetime.now())
    out.write_bytes(image)
    used = sum(-(-len(d) // (PER_CLUSTER * SECTOR)) * PER_CLUSTER * SECTOR for _, d in files)
    print(f"Wrote {out}: {len(files)} files, {used // 1024} KB of {TOTAL_SECTORS * SECTOR // 1024} KB used")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
