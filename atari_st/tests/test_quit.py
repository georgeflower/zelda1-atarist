"""The Esc question (src/quit.s) and its wiring: the pieces that must agree with each other."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"


def source(name: str) -> str:
    return (SRC / name).read_text(encoding="utf-8")


def equ(text: str, name: str) -> int:
    match = re.search(rf"^\s*\.equ {name},\s*(\w+)", text, re.M)
    assert match, name
    return int(match.group(1), 0)


class QuitWiringTests(unittest.TestCase):
    def test_the_mode_is_new_and_dispatched(self) -> None:
        main = source("main.s")
        modes = {name: equ(main, name) for name in re.findall(r"^\s*\.equ (MODE_\w+),", main, re.M)}
        self.assertEqual(len(set(modes.values())), len(modes), modes)
        self.assertIn("cmp.b #MODE_QUIT, %d0", main)
        self.assertIn("farstub update_quit_far, update_quit", main)
        self.assertIn('.include "quit.s"', main)

    def test_the_title_and_the_death_still_end_the_game_at_once(self) -> None:
        # main_loop tests the two modes with one compare, which needs them to follow each other
        main = source("main.s")
        self.assertEqual(equ(main, "MODE_DEATH"), equ(main, "MODE_INTRO") + 1)
        self.assertIn("subq.b #MODE_INTRO, %d0", main)

    def test_the_menu_turns_the_request_into_the_question(self) -> None:
        menu = source("menu.s")
        self.assertIn("bsr quit_open", menu)
        self.assertRegex(menu, r"update_menu:[\s\S]*?OFF_EXIT_REQUESTED[\s\S]*?bsr menu_close")

    def test_the_four_choices(self) -> None:
        quit_source = source("quit.s")
        choices = quit_source[quit_source.index("quit_text:"):]
        lines = re.findall(r'\.asciz "([^"]+)"', choices)
        self.assertEqual(lines[:4], ["QUIT WITHOUT SAVING", "SAVE AND QUIT", "BACK TO TITLE", "BACK TO GAME"])
        self.assertEqual(equ(quit_source, "QUIT_LINES"), 4)
        for text in lines[:4]:
            self.assertTrue(re.fullmatch(r"[A-Z0-9 ]+", text))     # text_draw knows capitals, digits and the space
        # the lines fit the rows below the keys: 17, 19, 21, 23 on the screen's 25 rows
        first, step = equ(quit_source, "QUIT_FIRST_ROW"), equ(quit_source, "QUIT_ROW_STEP")
        self.assertEqual([first + step * n for n in range(4)], [17, 19, 21, 23])
        self.assertTrue(all(first + step * n < 25 for n in range(4)))
        self.assertTrue(all(len(text) + equ(quit_source, "QUIT_COL") <= 40 for text in lines[:4]))
        # SAVE AND QUIT saves the profile's slot
        self.assertRegex(quit_source, r"cmp\.b #1, %d2\s+beq 6f[\s\S]*?6:  moveq #0, %d0\s+\| SAVE AND QUIT\s+move\.b OFF_PROFILE\(%a5\), %d0\s+bsr save_store_game\s+bra quit_leave")

    def test_back_to_title_is_a_quit_without_saving_to_the_title(self) -> None:
        quit_source = source("quit.s")
        # the line is taken by the dispatch, and nothing saves on the way
        self.assertRegex(quit_source, r"cmp\.b #2, %d2\s+beq quit_to_title\s+\| BACK TO TITLE")
        body = quit_source[quit_source.index("quit_to_title:"):]
        body = body[:body.index("\n\n") if "\n\n" in body else len(body)]
        self.assertIn("bra intro_start", body)          # the title, with INTRO.DAT and ZELDA.SAV read again
        self.assertNotIn("save_store_game", body)       # | the line that keeps "does not save" from
        self.assertNotIn("save_write", body)            # | being quietly added back later
        self.assertNotIn("exit_program", body)          # and it does not end the program
        self.assertIn("clr.b OFF_HP_HALVES(%a5)", body)  # no low-life beep on the title (music_update)
        # the tail bra needs the registers update_quit pushed back: without them the stack creeps
        # a frame per quit, and the program ends up in the basepage (the harness: "marker more than once")
        pushed = r"update_quit:[\s\S]*?movem\.l %d0-%d2/%a0, -\(%sp\)"
        popped = r"quit_to_title:[\s\S]*?movem\.l \(%sp\)\+, %d0-%d2/%a0[\s\S]*?bra intro_start"
        self.assertRegex(quit_source, pushed + r"[\s\S]*?" + popped)

    def pages(self) -> dict[str, list[tuple[int, int, str]]]:
        """The two pages of quit.s: their lines as (row, column, text)."""
        quit_source = source("quit.s")
        out = {}
        for label in ("quit_keys_page", "quit_help_page"):
            body = quit_source[quit_source.index(label + ":"):]
            body = body[:body.index(".byte 0xff")]
            out[label] = [(int(r), int(c), t) for r, c, t in
                          re.findall(r'\.byte (\d+), (\d+)\s+\.asciz "([^"]*)"', body)]
            self.assertTrue(out[label], label)
        return out

    def test_the_pages_fit_the_screen_and_the_font(self) -> None:
        for label, lines in self.pages().items():
            for row, col, text in lines:
                self.assertTrue(re.fullmatch(r"[A-Z0-9 ,]+", text), text)     # what text_draw knows
                self.assertLess(row, 25, text)
                self.assertLessEqual(col + len(text), 40, text)
            cells = [(row, col + i) for row, col, text in lines for i in range(len(text))]
            self.assertEqual(len(cells), len(set(cells)), f"{label}: two lines overlap")
        # the question's four choices start below the keys
        first = equ(source("quit.s"), "QUIT_FIRST_ROW")
        self.assertLess(max(row for row, _, _ in self.pages()["quit_keys_page"]), first - 1)

    def test_the_pages_name_the_st_keys(self) -> None:
        for label, lines in self.pages().items():
            texts = [text for _, _, text in lines]
            self.assertIn("FIRE, CTRL, SHIFT", texts, label)
            self.assertIn("SPACE, ALT", texts, label)             # the ST has no B button: the B key is left unsaid
            self.assertIn("TAB", texts, label)
            self.assertIn("ENTER, FIRE", texts, label)
        self.assertIn("PRESS FIRE", [text for _, _, text in self.pages()["quit_help_page"]])

    def test_help_and_a_new_character_open_how_to_play(self) -> None:
        self.assertIn("move.b #1, OFF_HELP_REQUESTED(%a5)", source("input.s"))
        self.assertRegex(source("menu.s"), r"OFF_HELP_REQUESTED[\s\S]*?bsr quit_help_open")
        # only a character registered in this sitting, once (krs: a saved game with no sword showed it on every load)
        self.assertRegex(source("filesel.s"), r"file_register_end:[\s\S]*?OFF_SLOT_NEW")
        self.assertRegex(source("filesel.s"), r"filesel_play:[\s\S]*?OFF_SLOT_NEW[\s\S]*?clr\.b[\s\S]*?OFF_HELP_REQUESTED")

    def test_the_variables_are_declared(self) -> None:
        globals_source = source("globals.s")
        for name in ("QUIT_SEL", "QUIT_KEYS", "QUIT_PAGE", "HELP_REQUESTED", "FIRE_LAST", "CTRL_RAW", "SLOT_NEW"):
            self.assertRegex(globals_source, rf"gvar {name},")


class LoadingTests(unittest.TestCase):
    def test_every_read_shows_the_word(self) -> None:
        loader = source("loader.s")
        self.assertRegex(loader, r"level_load:\n\s*movem\.l [^\n]+\n\s*bsr loading_show")
        self.assertIn('" LOADING "', loader)
        # the box is as wide as the word with a blank cell either side
        text = re.search(r'loading_text:\s*\.asciz "([^"]*)"', loader).group(1)
        blank = re.search(r'loading_blank:\s*\.asciz "([^"]*)"', loader).group(1)
        self.assertEqual(len(text), len(blank))


if __name__ == "__main__":
    unittest.main()
