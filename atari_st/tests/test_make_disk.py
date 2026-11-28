"""The floppy image maker (tools/make_disk.py): what goes in comes out, and an image that is too full is refused."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import make_disk as D  # noqa: E402


class DiskTests(unittest.TestCase):
    def test_files_of_every_size_read_back(self) -> None:
        files = [("ZELDAST.PRG", bytes(range(256)) * 1200), ("LEVEL1.DAT", b"x"), ("LEVEL9Q.DAT", bytes(1024)),
                 ("EMPTY.DAT", b""), ("A.B", b"abc" * 700)]
        image = D.build_disk(files)
        self.assertEqual(len(image), 720 * 1024)
        self.assertEqual(D.read_disk(image), dict(files))

    def test_a_folder_holds_its_files(self) -> None:
        # The game's disk: the PRG and CONTROLS.TXT in the root, the data files in DATA (more than one cluster of entries).
        files = [("ZELDAST.PRG", b"p" * 3000), ("CONTROLS.TXT", b"keys")]
        files += [(f"DATA/LEVEL{n}.DAT", bytes([n]) * (500 * n)) for n in range(1, 40)]
        image = D.build_disk(files)
        self.assertEqual(D.read_disk(image), dict(files))
        root = (D.RESERVED + D.FATS * D.PER_FAT) * D.SECTOR
        names = [image[root + 32 * k : root + 32 * k + 11] for k in range(1, 4)]
        self.assertEqual(names, [b"ZELDAST PRG", b"CONTROLSTXT", b"DATA       "])
        self.assertEqual(image[root + 3 * 32 + 11], 0x10)                      # a folder

    def test_the_boot_sector_describes_a_720_kb_disk(self) -> None:
        boot = D.build_disk([])[:512]
        self.assertEqual(int.from_bytes(boot[11:13], "little"), 512)      # bytes a sector
        self.assertEqual(boot[13], 2)                                       # sectors a cluster
        self.assertEqual(int.from_bytes(boot[19:21], "little"), 1440)       # sectors
        self.assertEqual(boot[21], 0xF9)
        self.assertEqual(int.from_bytes(boot[24:26], "little"), 9)          # sectors a track
        self.assertEqual(int.from_bytes(boot[26:28], "little"), 2)          # sides

    def test_a_disk_that_is_full_is_refused(self) -> None:
        with self.assertRaises(D.DiskFull):
            D.build_disk([("BIG.DAT", bytes(800 * 1024))])

    def test_names_are_eight_dot_three(self) -> None:
        self.assertEqual(D.short_name("zelda.prg"), b"ZELDA   PRG")
        with self.assertRaises(ValueError):
            D.short_name("LONGERNAME.PRG")


if __name__ == "__main__":
    unittest.main()
