import unittest
import unicodedata

from tools.text.persian import UnsupportedText, encode_dialogue, encode_menu, shape


class FixedWidthFont:
    def __init__(self):
        self.by_char = {}

    def bitmap(self, char):
        return 6, b""

    def index(self, char):
        return self.by_char.setdefault(char, len(self.by_char) + 1)


class PersianTextTests(unittest.TestCase):
    def test_persian_connections_and_half_space(self):
        joined = [unicodedata.decomposition(char).split()[0] for char in shape("ببب")]
        separated = [unicodedata.decomposition(char).split()[0] for char in shape("ب‌بب")]
        self.assertEqual(joined, ["<initial>", "<medial>", "<final>"])
        self.assertEqual(separated, ["<isolated>", "<initial>", "<final>"])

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

    def test_rejects_unsupported_controls_and_overflow(self):
        with self.assertRaises(UnsupportedText):
            encode_dialogue("یک {item}", FixedWidthFont())
        with self.assertRaises(UnsupportedText):
            encode_dialogue("ب" * 50, FixedWidthFont())


if __name__ == "__main__":
    unittest.main()
