import unittest
import unicodedata
from unittest.mock import patch

from PIL import Image

from tools.text.keyboard import ALPHABET, DIGITS, EMPTY_KEY, FIRST_CODE, GRID_ROWS, menu_tiles
from tools.text.persian import (
    PixelFont, UnsupportedText, encode_dialogue, encode_menu, encode_menu_at_origin, shape,
)
from tools.text.pixel_grid import components, mark_for, place_mark
from tools.text.small_menus import menu_tile_layout


class FixedWidthFont:
    def __init__(self):
        self.by_char = {}

    def bitmap(self, char, *, compact=False):
        return 6, b""

    def index(self, char):
        return self.by_char.setdefault(char, len(self.by_char) + 1)


class TwoWidthFont(FixedWidthFont):
    def bitmap(self, char, *, compact=False):
        return (4 if compact else 6), b""


class PersianTextTests(unittest.TestCase):
    def test_persian_connections_and_half_space(self):
        joined = [unicodedata.decomposition(char).split()[0] for char in shape("ببب")]
        separated = [unicodedata.decomposition(char).split()[0] for char in shape("ب‌بب")]
        self.assertEqual(joined, ["<initial>", "<medial>", "<final>"])
        self.assertEqual(separated, ["<isolated>", "<initial>", "<final>"])

    def test_lam_alef_respects_word_join_and_zwnj(self):
        self.assertEqual(shape("لا"), "ﻻ")
        self.assertEqual(shape("بلا")[-1], "ﻼ")
        self.assertEqual(len(shape("ل‌ا")), 2)

    def test_compact_line_keeps_delay_and_preserves_standard_short_row(self):
        font = TwoWidthFont()
        encoded = encode_dialogue("ب" * 22 + "{delay 2}" + "ب" * 22 + "{line break}ا", font)
        self.assertEqual(encoded.count(b"\x02\xff"), 44)
        self.assertIn(b"\x03\x02", encoded)
        self.assertEqual(encoded[-6:], bytes((6, 2, 231, 1, font.by_char[shape("ا")], 0)))

    def test_dynamic_name_and_newline_bytecode(self):
        font = FixedWidthFont()
        self.assertEqual(
            encode_dialogue("{crono}!{line break}ب", font),
            bytes([2, 231, 0x13, 2, 1, 1, 1, 6, 2, 231, 1, 2, 0]),
        )

    def test_mixed_text_and_persian_digits(self):
        font = FixedWidthFont()
        encode_dialogue("ب AB 12", font)
        order = list(font.by_char)
        self.assertLess(order.index("B"), order.index("A"))
        self.assertLess(order.index("۲"), order.index("۱"))

    def test_menu_starts_at_computed_left_and_draws_forward(self):
        font = FixedWidthFont()
        self.assertEqual(
            encode_menu(["AB", "C"], font, right_edge=181),
            bytes([2, 169, 1, 1, 1, 2, 5, 2, 175, 1, 3, 0]),
        )

    def test_description_starts_at_the_native_tile_offset_and_clears_old_text(self):
        font = FixedWidthFont()
        self.assertEqual(encode_menu_at_origin("AB", font), bytes([2, 0xFE, 8, 1, 1, 1, 2, 0]))
        self.assertEqual(encode_menu_at_origin("", font), bytes([0]))

    def test_ui_tile_ranges_keep_native_portraits_and_windows_outside_the_atlas(self):
        transfers, slots = menu_tile_layout()
        self.assertEqual(transfers[-6:], bytes(6))
        tiles = [int.from_bytes(slots[i:i + 2], "little") for i in range(2, len(slots), 2)]
        native_tiles = {*range(0x1B0, 0x2FD), *range(0x3A0, 0x3B0),
                        *range(0x3DC, 0x3F0), 0x3FF}
        self.assertEqual(len(tiles), len(set(tiles)))
        self.assertLessEqual(len(tiles), 254)
        self.assertTrue(native_tiles.isdisjoint(tiles))

    def test_keyboard_covers_persian_letters_and_digits(self):
        self.assertEqual(len(ALPHABET), len(set(ALPHABET)))
        self.assertEqual(FIRST_CODE + ALPHABET.index(DIGITS[0]), 0x95)
        self.assertEqual(FIRST_CODE + len(ALPHABET) - 1, 0x9E)
        self.assertEqual(set(ALPHABET), set("".join(GRID_ROWS)) - {" ", EMPTY_KEY})
        self.assertTrue(all(len(row) == 10 for row in GRID_ROWS))

    def test_tile_planes_and_second_row(self):
        ink = Image.new("L", (8, 16))
        ink.putpixel((0, 0), 255)
        ink.putpixel((7, 8), 255)
        pixels = menu_tiles(ink, 1, colour=15)
        self.assertEqual(len(pixels), 64)
        self.assertEqual([pixels[i] for i in (0, 1, 16, 17)], [128] * 4)
        self.assertEqual([pixels[i] for i in (32, 33, 48, 49)], [1] * 4)

    def test_dialogue_glyphs_keep_all_sixteen_rows_and_columns_independent(self):
        first = Image.new("L", (14, 16))
        first.putpixel((13, 15), 255)
        second = Image.new("L", (2, 16))
        second.putpixel((0, 0), 255)
        font = PixelFont.__new__(PixelFont)
        font.screen = None
        font.glyphs = {"A": 1, "B": 2}
        with patch("tools.text.persian.screen_glyph", side_effect=(first, second)):
            left, widths, right = font.tables()
        self.assertEqual(widths[1:3], bytes((16, 4)))
        self.assertEqual(right[62:64], bytes((2, 2)))
        self.assertEqual(left[64:66], bytes((64, 64)))
        self.assertEqual(right[64:96], bytes(32))

    def test_persian_yeh_dots_depend_on_joining_form(self):
        self.assertIsNone(mark_for(shape("ی")))
        self.assertIsNone(mark_for(shape("بی")[-1]))
        self.assertEqual(mark_for(shape("یی")[0]), (2, False))

    def test_two_and_three_dots_remain_separate_from_strokes(self):
        for letter, height, baseline in (("ت", 8, 5), ("ث", 12, 8), ("پ", 12, 8)):
            with self.subTest(letter=letter):
                ink = Image.new("L", (7, height))
                ink.paste(255, (1, baseline - 1, 6, baseline))
                count, above = mark_for(letter)
                self.assertTrue(place_mark(ink, count, above, 3, 1 if above else 10, baseline))
                self.assertEqual(len(components(ink)), count + 1)

    def test_rejects_unsupported_controls_and_overflow(self):
        with self.assertRaises(UnsupportedText):
            encode_dialogue("یک {unknown}", FixedWidthFont())
        with self.assertRaises(UnsupportedText):
            encode_dialogue("ب" * 50, FixedWidthFont())



class EventTests(unittest.TestCase):
    def test_control_reflow(self):
        from tools.text.events import controls_match
        self.assertTrue(controls_match('{crono}{line break}', '{line break}{crono}'))
        self.assertFalse(controls_match('{crono}{page break}', '{page break}{crono}'))
        self.assertFalse(controls_match('{delay 0}', '{delay 1}'))

    def test_choices_are_never_rewrapped(self):
        from tools.text.events import event_text
        page = ('ب' * 24 + ' ' + 'ب' * 20) + '{line break}آره{line break}نه'
        with self.assertRaises(UnsupportedText):
            event_text(page, FixedWidthFont(), True)
        self.assertEqual(event_text(page, FixedWidthFont(), False).count('{line break}'), 2)

    def test_choice_hand_reserves_only_selected_rows_on_last_page(self):
        text = 'ا{page break}ا{line break}ا{line break}ا'
        data = encode_dialogue(text, FixedWidthFont(), choice=6)
        self.assertEqual(data, bytes([2, 231, 1, 1, 12, 2, 231, 1, 1, 6,
                                      2, 216, 1, 1, 6, 2, 216, 1, 1, 0]))
        with self.assertRaises(UnsupportedText):
            encode_dialogue(text, FixedWidthFont(), choice=7)

    def test_delay_zero_is_not_the_string_terminator(self):
        data = encode_dialogue('ا{delay 0}ا', FixedWidthFont())
        self.assertEqual(data, bytes([2, 231, 1, 1, 3, 0, 1, 1, 0]))

    def test_runtime_arguments_stay_native(self):
        font = FixedWidthFont()
        self.assertEqual(encode_dialogue('{item}{line break}{value 8}{line break}{value 16}', font),
                         bytes([2, 231, 31, 6, 2, 231, 13, 6, 2, 231, 14, 0]))


if __name__ == "__main__":
    unittest.main()
