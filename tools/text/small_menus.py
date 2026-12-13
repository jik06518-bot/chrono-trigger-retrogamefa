"""Fit Persian Screen to native 8-pixel menus while retaining their controls."""

from functools import cache
from bidi.algorithm import get_display
from PIL import Image, ImageDraw

from tools.text.keyboard import ALPHABET, FIRST_CODE, menu_tiles
from tools.text.menu_pixels import STATUS, hinted_ink
from tools.text.pixel_grid import joining_edges, persian_tile
from tools.text.persian import FORMS, STYLES, shape

MENU_LABELS = (
    (0xB513, 4, 'آیتم'), (0xC4ED, 2, 'سطح'), (0xC4F4, 4, 'زمان'),
    (0xC503, 4, 'نیرو'), (0xC509, 4, 'شتاب'), (0xC50E, 3, 'دقت'),
    (0xC513, 3, 'گریز'), (0xC517, 4, 'جادو'), (0xC51D, 5, 'بنیه'),
    (0xC523, 6, 'دفاع جادو'), (0xC52C, 3, 'تجربه'), (0xC530, 4, 'مانده'),
    (0xC53C, 5, 'سطح'), (0xC5C7, 2, 'جان'), (0xC5DC, 2, 'مانا'),
    (0xC5ED, 6, 'سلاح'), (0xC665, 8, 'جابه‌جایی'), (0xC66E, 11, 'چه کسی'),
    (0xC67A, 8, 'جایگزین شود؟'), (0xC683, 8, 'مصرف/نقل'), (0xC68F, 8, 'مرتب‌سازی'),
    (0xC72C, 4, 'تند'), (0xC732, 4, 'کند'), (0xC750, 3, 'خاموش'),
    (0xC765, 7, 'تأیید'), (0xC76D, 6, 'لغو'), (0xC774, 4, 'منو'),
    (0xC779, 4, 'دویدن'), (0xC77E, 3, 'نقشه'), (0xC782, 4, 'انتقال'),
    (0xC789, 5, 'ذخیره'), (0xC78F, 3, 'پاک'), (0xC793, 5, 'شود؟'),
    (0xC79B, 3, 'بله'), (0xC7A1, 2, 'نه'),
    (0xC7C0, 4, 'زمان'), (0xC7D2, 4, 'ذخیره'),
    (0xC7E3, 2, 'سطح'), (0xC7EB, 2, 'جان'), (0xC7F9, 2, 'مانا'),
    (0xC802, 5, 'نمی‌شود'), (0xC808, 8, 'این کار را کرد!'),
    (0xC834, 2, 'جان'), (0xC849, 2, 'مانا'), (0xC85A, 7, 'مانای لازم'),
    (0xC86B, 9, 'امتیاز مهارت'), (0xC875, 4, 'لازم'), (0xC880, 12, 'برای'),
    (0xC88D, 2, 'از'), (0xC912, 5, 'ذخیره'), (0xC918, 3, 'پاک'),
    (0xC91C, 5, 'شود؟'), (0xC924, 3, 'بله'), (0xC92A, 2, 'نه'),
    (0xC92E, 5, 'تجهیز'), (0xC939, 4, 'فروش'), (0xC943, 3, 'خرید'),
    (0xC94B, 4, 'خرید'), (0xC950, 4, 'فروش'), (0xC971, 6, 'حمله'),
    (0xC97A, 7, 'دفاع'), (0xC993, 7, 'موجودی'), (0xC99D, 10, 'تجهیزشده'),
)
ITEM_TABLE = 0x0B5E
ITEM_COUNT = 242
GOLD_SUFFIXES = (0xC501, 0xC7CD, 0xC965, 0xC98F)
# These gaps avoid the portraits, borders, active window style and keyboard.
TILE_RANGES = ((0x300, 160), (0x3B0, 44), (0x1A0, 16),
               (0x198, 8), (0x3F0, 15), (0x2FD, 3))
TILE_LIMIT = sum(length for _, length in TILE_RANGES)
BADGES_OFFSET = 0x2400
BADGES_LENGTH = 4 * 12 * 32
SHORTCUT_OFFSET = 0x3000


def menu_tile_layout():
    transfers = bytearray()
    slots = bytearray(2)  # index 0 is an unmodified native glyph
    source = 0
    for start, count in TILE_RANGES:
        length = count * 32
        transfers.extend(source.to_bytes(2, 'little') + length.to_bytes(2, 'little') +
                         (start * 16).to_bytes(2, 'little'))
        for tile in range(start, start + count):
            slots.extend(tile.to_bytes(2, 'little'))
        source += length
    transfers.extend(BADGES_OFFSET.to_bytes(2, 'little') + BADGES_LENGTH.to_bytes(2, 'little') +
                     b'\x00\x10')
    for i in range(4):
        source = SHORTCUT_OFFSET + i * 0x180
        destination = 0x4040 + i * 0x100
        transfers.extend(source.to_bytes(2, 'little') + b'\x80\x01' +
                         destination.to_bytes(2, 'little'))
    # Caption sprites occupy unused rows $40..$7F of the object sheet.
    transfers.extend(bytes.fromhex('003600080044'))
    # Settings icon and digits live in the regular menu tile set.
    transfers.extend(bytes.fromhex('002C4001400D 402D80000016'))
    # Four tiles per tech tab. The two halves of the inventory badge
    # are separated by the other five stock tab graphics.
    transfers.extend(bytes.fromhex('003F80014016 804040002017 C0404000E017'))
    # BG3 holds the scrolling equipment list. Keep the 2bpp names
    # above the description buffers ($100..$17F).
    transfers.extend(bytes.fromhex('00500006007C'))
    transfers.extend(b'\0' * 6)
    return transfers, slots


def small_font(font):
    face = font.screen.font_variant(size=52)

    @cache
    def ink_for(char):
        hinted = hinted_ink(char)
        if hinted is not None:
            return hinted
        left, _, right, _ = face.getbbox(char, anchor='ls')
        width = max(6 if char == "ﺂ" else 4, min(8, round((right - left) / 6)))
        return persian_tile(face, char, width=width, height=8, baseline=5,
                            joins=joining_edges(char), threshold=90)

    @cache
    def letter_tile(char):
        joins = joining_edges(char)
        ink = ink_for(char)
        cell = Image.new('L', (8, 8))
        start = (8 - ink.width) // 2
        cell.paste(ink, (start, 0))
        if joins[0]:
            cell.paste(255, (0, 4, start, 5))
        if joins[1]:
            cell.paste(255, (start + ink.width, 4, 8, 5))
        return menu_tiles(cell, 1)

    def packed_cells(visual, width, *, align_right=False):
        pieces = []
        right_join = False
        x = 0
        for char in visual:
            if char == ' ':
                x += 3
                right_join = False
                continue
            left_join, next_right_join = joining_edges(char)
            if pieces and not (right_join and left_join):
                x += 1
            ink = ink_for(char)
            pieces.append((x, ink))
            x += ink.width
            right_join = next_right_join
        word = Image.new('L', (x, 8))
        for x, ink in pieces:
            word.paste(ink, (x, 0))
        max_width = width * 8
        if word.width > max_width:
            word = word.resize((max_width, 8), Image.Resampling.BOX).point(
                lambda pixel: 255 if pixel >= 84 else 0)
        canvas = Image.new('L', (max_width, 8))
        canvas.paste(word, (max_width - word.width if align_right else 0, 0))
        packed = menu_tiles(canvas, width)
        return [packed[i:i + 32] for i in range(0, len(packed), 32)]

    return letter_tile, packed_cells


def menu_assets(rom, font, item_names, names, techs):
    tiles = {}
    overrides = bytearray(0x10000)

    def tile_code(tile):
        if not any(tile):
            return 0xFF
        code = tiles.setdefault(bytes(tile), len(tiles) + 1)
        if code > TILE_LIMIT:
            raise ValueError(f'menu atlas exceeds {TILE_LIMIT} tiles')
        return code

    def put(address, data):
        if any(overrides[address:address + len(data)]):
            raise ValueError(f'overlapping menu translations at {address:04X}')
        overrides[address:address + len(data)] = data

    letter_tile, pack = small_font(font)

    def packed_cells(visual, width, *, align_right=False):
        return bytes(tile_code(cell) for cell in pack(visual, width, align_right=align_right))

    def word_cells(text):
        return bytes(0xFF if char == ' ' else tile_code(letter_tile(char))
                     for char in get_display(shape(text), base_dir='R'))

    for i, text in enumerate(('سلاح', 'کلاه', 'زره', 'زیور')):
        put(0xA3BA + 10*i, word_cells(text).center(10, b'\xFF'))

    for address, width, text in MENU_LABELS:
        raw = rom[0x3F0000 + address:0x3F0000 + address + width]
        if any(ch < 0xA0 for ch in raw):
            raise ValueError(f'menu label includes a command at {address:04X}')
        visual = get_display(shape(text), base_dir='R')
        if width == 2 and text in STATUS:
            label = Image.frombytes('1', (16, 8), bytes.fromhex(STATUS[text]))
            pixels = menu_tiles(label, 2)
            data = bytes((tile_code(pixels[:32]), tile_code(pixels[32:])))
        elif address in (0xC72C, 0xC732):
            # Leave a clear row between the speed numbers and their labels.
            cells = pack(visual, width)
            data = bytes(tile_code(b'\0\0' + tile[:14] + bytes(16)) for tile in cells)
        elif address == 0xC94B:
            # Leave a two-cell gap for the hand over the second option.
            data = packed_cells(visual, 3) + b'\xFF'
        elif len(visual) > width:
            data = packed_cells(visual, width)
        else:
            data = word_cells(text).ljust(width, b'\xFF')
        put(address, data)

    for i in range(ITEM_COUNT):
        address = ITEM_TABLE + 11 * i + 1
        occupied = bool(rom[0x0C0000 + address:0x0C0000 + address + 10].strip(b'\xEF\xFF\0'))
        if occupied != (i in item_names):
            raise ValueError(f'item name coverage mismatch at {i:02X}')
        if occupied:
            data = word_cells(item_names[i])
            if len(data) > 10:
                raise ValueError(f'item {i:02X} does not fit: {item_names[i]}')
            # Right-align the name, keeping one cell free before the
            # price or inventory count whenever its length permits it.
            put(address, data.rjust(9, b'\xFF').ljust(10, b'\xFF'))
    for index, (name, _) in techs.items():
        data = word_cells(name)
        if len(data) > 11:
            raise ValueError(f'tech {index:02X} does not fit')
        put(0x15C4 + 11 * index, data.rjust(11, b'\xFF'))
    # Match the stride of the native-name lookup records in bank $41.
    ui_names = b''.join(word_cells(name).rjust(5, b'\xFF').ljust(12, b'\0')
                        for _, name in names)
    coin = Image.new('L', (8, 8))
    draw = ImageDraw.Draw(coin)
    draw.ellipse((1, 1, 6, 6), outline=255)
    draw.line((4, 3, 4, 4), fill=255)
    code = bytes((tile_code(menu_tiles(coin, 1)),))
    for address in GOLD_SUFFIXES:
        if rom[0x3F0000 + address - 2:0x3F0000 + address + 1] != b'\x63\x7e\xa6':
            raise ValueError(f'unexpected gold suffix at {address:04X}')
        put(address, code)
    # Use the same contextual forms as dialogue for player-entered names.
    flags = bytearray(256)
    name_map = bytearray([0xFF] * 1024)
    for code, char in enumerate(ALPHABET, FIRST_CODE):
        forms = FORMS.get(char, {})
        flags[code] = ('final' in forms) | (('initial' in forms) << 1)
        for neighbours in range(4):
            style = STYLES[neighbours & flags[code]]
            letter = forms.get(style, forms.get('isolated', char))
            name_map[neighbours * 256 + code] = tile_code(letter_tile(letter))
    rom[0x5C4100:0x5C4200] = flags
    rom[0x5C4200:0x5C4600] = name_map
    atlas = bytearray(b''.join(tiles).ljust(TILE_LIMIT * 32, b'\0'))
    # The menu uses ink 3, dark outline 1. Do this after glyph reuse
    # so the battle sheet can keep its own palette and shadow direction.
    for offset in range(0, len(atlas), 32):
        for y in range(1, 8):
            idx = offset + 2*y
            atlas[idx] |= atlas[idx - 1] >> 1
    lookup, equipment = equipment_tiles(atlas, overrides)
    rom[0x5C4E00:0x5C5000] = lookup
    rom[0x5C5000:0x5C5600] = equipment
    rom[0x5C5600:0x5C5900] = shop_numbers()
    return atlas, overrides, ui_names


def shop_numbers():
    """One byte per place, indexed by the game's unsigned stat value."""
    # Reserve a gap before the next character's icon for short values.
    rows = (f'{value:2d}'.ljust(3) for value in range(256))
    return bytes(0xFF if c == ' ' else 0xD4 + int(c)
                 for column in zip(*rows) for c in column)


def equipment_tiles(atlas, overrides):
    """Pack item glyphs into 96 BG3 cells with the same ink and shadow."""
    codes = sorted(set(overrides[ITEM_TABLE:ITEM_TABLE + 11 * ITEM_COUNT]) - {0, 0xFF})
    if len(codes) > 96:
        raise ValueError('equipment names exceed the BG3 tile budget')
    slots, sheet = bytearray(512), bytearray(96 * 16)
    for i, code in enumerate(codes):
        offset = (code - 1) * 32
        if offset + 32 > len(atlas):
            raise ValueError('invalid equipment glyph')
        slots[code * 2:code * 2 + 2] = (0x180 + i).to_bytes(2, 'little')
        sheet[i * 16:i * 16 + 16] = atlas[offset:offset + 16]
    return slots, sheet
