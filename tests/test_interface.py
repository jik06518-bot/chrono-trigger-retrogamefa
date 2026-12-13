"""Regression checks for the native menu and field renderers."""
import re
import struct
import unittest
from pathlib import Path

from tools.text.battle import read_tables
from tools.text.interface import CHAPTERS, menu_details
from tools.text.keyboard import (
    battle_choice_assets, battle_title_assets, keyboard_guide_assets, wide_keyboard,
)
from tools.text.menu_pixels import DIGITS, STATUS, hinted_ink
from tools.text.panels import caption, load_caption, tab_captions
from tools.text.persian import PixelFont, shape
from tools.text.small_menus import ITEM_TABLE, equipment_tiles, menu_tile_layout, shop_numbers

ROOT = Path(__file__).resolve().parents[1]
FONTS = [ROOT / 'build' / 'fonts' / name for name in
         ('PersianScreen-Regular.ttf', 'Vazirmatn-Medium.ttf', 'Arad-SemiBold.ttf')]


class InterfaceTests(unittest.TestCase):
    def test_equipment_sheet_uses_lower_planes_and_deduplicates(self):
        # The scrolling equipment picker uses BG3. Its tile indices and
        # stride differ from the 4bpp item list in the inventory.
        atlas = bytes(range(96))
        overrides = bytearray(0x10000)
        overrides[ITEM_TABLE:ITEM_TABLE + 5] = bytes([0, 3, 0xFF, 1, 3])
        slots, sheet = equipment_tiles(atlas, overrides)
        self.assertEqual(len(slots), 512)
        self.assertEqual(len(sheet), 96 * 16)
        self.assertEqual(struct.unpack_from('<4H', slots), (0, 0x180, 0, 0x181))
        self.assertEqual(sheet[:32], atlas[:16] + atlas[64:80])
        self.assertFalse(any(sheet[32:]))
        self.assertFalse(any(slots[510:]))
        overrides[ITEM_TABLE:ITEM_TABLE + 97] = bytes(range(1, 98))
        with self.assertRaises(ValueError):
            equipment_tiles(bytes(97 * 32), overrides)

    def test_menu_dma_stays_in_bank_and_does_not_alias(self):
        transfers, _ = menu_tile_layout()
        self.assertLessEqual(len(transfers), 0x100)
        ranges = set()
        for source, length, dest in struct.iter_unpack('<HHH', transfers[:-6]):
            self.assertGreater(length, 0)
            self.assertLessEqual(source + length, 0x10000)
            self.assertLessEqual(dest * 2 + length, 0x10000)
            span = range(dest * 2, dest * 2 + length)
            self.assertTrue(ranges.isdisjoint(span))
            ranges.update(span)
        self.assertTrue(set(range(0xF800, 0xFE00)) <= ranges)
        self.assertTrue(ranges.isdisjoint(range(0xF000, 0xF800)))

    def test_shop_values_preserve_digits_and_leave_room_for_next_icon(self):
        data = shop_numbers()
        self.assertEqual(len(data), 3 * 256)
        for value in range(256):
            row = data[value::256]
            self.assertEqual(''.join(str(c - 0xD4) for c in row if c != 0xFF), str(value))
            if value < 100:
                self.assertEqual(row[-1], 0xFF)

    def test_status_spacing_and_persian_digit_hints(self):
        self.assertEqual(len(set(DIGITS)), 10)
        self.assertEqual(len(menu_details()), 14 * 32)
        for label in STATUS.values():
            self.assertEqual(len(bytes.fromhex(label)), 16)
            self.assertEqual(bytes.fromhex(label)[-2:], bytes(2))
        for letter in 'سش':
            for c in shape(letter * 3)[:2]:
                ink = hinted_ink(c)
                row = ink.crop((0, 2, ink.width, 3)).tobytes()
                self.assertEqual(row.count(255), 3)
                self.assertNotIn(b'\xff\xff', row)
        for char, dot_count in [('ب', 1), ('ی', 2), ('پ', 3), ('چ', 3)]:
            ink = hinted_ink(shape(char + 'ب')[0])
            self.assertFalse(ink.crop((0, 5, ink.width, 6)).getbbox())
            self.assertEqual(ink.crop((0, 6, ink.width, 7)).tobytes().count(255), dot_count)

    def test_translated_battle_and_inventory_tables(self):
        folder = ROOT / 'localization' / 'ui'
        techs, enemies = read_tables(folder)
        self.assertEqual((len(techs), len(enemies), len(CHAPTERS)), (116, 212, 27))
        counts = {'enemies': 212, 'battle-messages': 223, 'techs': 116,
                  'item-names': 212, 'item-descriptions': 103}
        for name, count in counts.items():
            rows = (folder / (name + '.tsv')).read_text(encoding='utf-8').splitlines()
            self.assertEqual(len(rows), count)
            ids = set()
            for row in rows:
                key, *fields = row.split('\t')
                ids.add(int(key, 16))
                for field in fields:
                    self.assertTrue(field.strip(), (name, key))
                    self.assertNotRegex(re.sub(r'\{[^}]*\}', '', field), r'[a-zA-Z]')
            self.assertEqual(len(ids), count)


@unittest.skipUnless(all(p.is_file() for p in FONTS), 'run make font-sources first')
class CaptionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.font = PixelFont(*FONTS)

    def test_native_allocations(self):
        self.assertEqual(len(battle_title_assets(self.font)), 0x600)
        self.assertEqual(len(battle_choice_assets(self.font)), 0x2C0)
        self.assertEqual(len(keyboard_guide_assets(self.font)), 0x800)
        self.assertEqual(len(load_caption(self.font)), 0x100)
        keys = wide_keyboard(self.font)
        self.assertEqual(len(keys), 0x1800)
        self.assertEqual(len({bytes(keys[i:i+128]) for i in range(0, len(keys), 128)}), 48)

    def test_tab_labels_fit_and_hide_unused_sprites(self):
        sheet, records = tab_captions(self.font)
        self.assertEqual(len(sheet), 0x800)
        self.assertEqual(len(records), 6 * 12)
        tiles = set()
        for x, y, tile, attr in struct.iter_unpack('4B', records):
            if y == 0xE0:
                continue
            self.assertTrue(104 <= x <= 136)
            self.assertEqual((y, attr), (97, 0x3E))
            tiles.update((tile, tile + 1, tile + 16, tile + 17))
        self.assertEqual(tiles, set(range(0x40, 0x80)))
        with self.assertRaises(ValueError):
            caption(self.font, 'تنظیمات', 8)
