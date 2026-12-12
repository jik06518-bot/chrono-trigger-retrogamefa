"""Localize the native 8-pixel menu tiles while retaining its control bytes."""

from bidi.algorithm import get_display
from PIL import Image, ImageFont

from tools.text.keyboard import label_ink, menu_tiles, name_ink
from tools.text.pixel_grid import joining_edges
from tools.text.persian import shape

MENU_LABELS = (
    (0xC503, 4, 'نیرو'), (0xC509, 4, 'شتاب'), (0xC50E, 3, 'ضربه'),
    (0xC513, 3, 'جاگیری'), (0xC517, 4, 'جادو'), (0xC51D, 5, 'استقامت'),
    (0xC523, 6, 'دفاع جادو'), (0xC52C, 3, 'تجربه'), (0xC530, 4, 'تا بعد'),
    (0xC53C, 5, 'سطح'), (0xC5C7, 2, 'جان'), (0xC5DC, 2, 'مانا'),
    (0xC5ED, 6, 'سلاح'), (0xC665, 8, 'جابه‌جایی'), (0xC66E, 11, 'چه کسی'),
    (0xC67A, 8, 'جایگزین شود؟'), (0xC683, 8, 'مصرف/جابه‌جایی'), (0xC68F, 8, 'مرتب‌سازی'),
    (0xC72C, 4, 'تند'), (0xC732, 4, 'کند'), (0xC750, 3, 'خاموش'),
    (0xC765, 7, 'تأیید'), (0xC76D, 6, 'لغو'), (0xC774, 4, 'منو'),
    (0xC779, 4, 'دویدن'), (0xC77E, 3, 'نقشه'), (0xC782, 4, 'انتقال'),
    (0xC789, 5, 'پاک‌کردن'), (0xC78F, 3, 'قدیمی'), (0xC793, 5, 'ذخیره؟'),
    (0xC79B, 3, 'بله'), (0xC7A1, 2, 'نه'), (0xC7A8, 10, 'بازی تازه +'),
    (0xC7B5, 8, 'بازی تازه'), (0xC7C0, 4, 'زمان'), (0xC7D2, 4, 'ذخیره'),
    (0xC7E3, 2, 'سطح'), (0xC7EB, 2, 'جان'), (0xC7F9, 2, 'مانا'),
    (0xC802, 5, 'نمی‌شود'), (0xC808, 8, 'این کار را کرد!'),
    (0xC834, 2, 'جان'), (0xC849, 2, 'مانا'), (0xC85A, 7, 'مانای لازم'),
    (0xC86B, 9, 'امتیاز مهارت'), (0xC875, 4, 'لازم'), (0xC880, 12, 'در دسترس برای'),
    (0xC88D, 2, 'از'), (0xC912, 5, 'پاک‌کردن'), (0xC918, 3, 'قدیمی'),
    (0xC91C, 5, 'ذخیره؟'), (0xC924, 3, 'بله'), (0xC92A, 2, 'نه'),
    (0xC92E, 5, 'تجهیز'), (0xC939, 4, 'فروش'), (0xC943, 3, 'خرید'),
    (0xC94B, 4, 'خرید'), (0xC950, 4, 'فروش'), (0xC971, 6, 'حمله'),
    (0xC97A, 7, 'دفاع'), (0xC993, 7, 'موجودی'), (0xC99D, 10, 'تجهیزشده'),
)
ITEM_TABLE = 0x0B5E
ITEM_COUNT = 242
TILE_LIMIT = 220


def menu_assets(rom, font, items_path, latin_path):
    face = font.vazir_metrics
    latin = ImageFont.truetype(str(latin_path), 37, layout_engine=ImageFont.Layout.BASIC)
    tiles = {}
    overrides = bytearray(0x10000)

    def tile_code(tile):
        if not any(tile):
            return 0xFF
        return tiles.setdefault(bytes(tile), len(tiles) + 1)

    def put(address, data):
        if any(overrides[address:address + len(data)]):
            raise ValueError(f'overlapping menu translations at {address:04X}')
        overrides[address:address + len(data)] = data

    def ink_for(char):
        joins = joining_edges(char)
        ink = name_ink(face, char, joins, max_width=7)
        cell = Image.new('L', (8, 8))
        start = (8 - ink.width) // 2
        cell.paste(ink, (start, 0))
        if joins[0]:
            cell.paste(255, (0, 4, start, 5))
        if joins[1]:
            cell.paste(255, (start + ink.width, 4, 8, 5))
        return menu_tiles(cell, 1)

    def word_cells(text):
        return bytes(0xFF if char == ' ' else tile_code(ink_for(char))
                     for char in get_display(shape(text), base_dir='R'))

    for address, width, text in MENU_LABELS:
        raw = rom[0x3F0000 + address:0x3F0000 + address + width]
        if any(ch < 0xA0 for ch in raw):
            raise ValueError(f'menu label includes a command at {address:04X}')
        visual = get_display(shape(text), base_dir='R')
        if len(visual) <= width:
            data = word_cells(text).ljust(width, b'\xFF')
        else:
            ink = label_ink(latin, face, text, 160)
            if ink.width > width * 8:
                ink = ink.resize((width * 8, 8), Image.Resampling.BOX).point(
                    lambda pixel: 255 if pixel >= 84 else 0)
            packed = menu_tiles(ink, width)
            data = bytes(tile_code(packed[i:i + 32]) for i in range(0, len(packed), 32))
        put(address, data)

    items = {int(key, 16): value for key, value in
             (line.split('\t', 1) for line in items_path.read_text(encoding='utf-8').splitlines())}
    for i in range(ITEM_COUNT):
        address = ITEM_TABLE + 11 * i + 1
        occupied = bool(rom[0x0C0000 + address:0x0C0000 + address + 10].strip(b'\xEF\xFF\0'))
        if occupied != (i in items):
            raise ValueError(f'item name coverage mismatch at {i:02X}')
        if occupied:
            data = word_cells(items[i])
            if len(data) > 10:
                raise ValueError(f'item {i:02X} does not fit: {items[i]}')
            put(address, data.ljust(10, b'\xFF'))
    if len(tiles) > TILE_LIMIT:
        raise ValueError(f'menu atlas uses {len(tiles)} tiles; available {TILE_LIMIT}')
    return b''.join(tiles).ljust(TILE_LIMIT * 32, b'\0'), overrides, len(items)
