"""Field cursor, chest messages and chapter names for save files."""
from tools.text.battle import redirect, write_table
from tools.text.persian import encode_dialogue, encode_menu

CHAPTERS = (
    'جشن هزاره', 'بازگشت ملکه', 'ملکه ناپدید شد', 'برگشتیم!', 'محاکمه',
    'آن سوی ویرانه‌ها', 'ویرانه‌های کارخانه', 'پایان زمان', 'دهکدهٔ جادو',
    'ظهور قهرمان', 'تاتا و قورباغه', 'سنگ سرخ کمیاب', 'رد پا! دنبالش کن!',
    'ماسامونه!', 'قلعهٔ مجوس', 'پیش به سوی گذشته', 'انتخاب غیرطبیعی؟',
    'پادشاهی جادو', 'مهر را بشکن!', 'استاد کوه اندوه', 'آن سو چیست؟',
    'فراخوان لاووس', 'شاه تازه', 'تخم زمان', 'ساعت سرنوشت', 'نبرد آخر', 'خالی',
)


def install_interface(rom, font):
    # The save renderer clears exactly 16 4bpp tile pairs per slot.
    if rom[0x2D299:0x2D2A3] != bytes.fromhex('A9FF8D0F02C230A23ED0'):
        raise ValueError('unexpected save chapter pointer')
    write_table(rom, 0x5FB000, 0x5FC000,
                [encode_menu((name,), font, 122, left_edge=8) for name in CHAPTERS])
    rom[0x2D29A] = 0x5F
    rom[0x2D2A1:0x2D2A3] = b'\x00\xB0'
    # The slot labels have two tiles each. The native shift still centres them.
    if rom[0x2D2D9:0x2D2E3] != bytes.fromhex("A9FF8D0F02C231A2FED3"):
        raise ValueError('unexpected save number pointer')
    write_table(rom, 0x5FC000, 0x5FC100, [b'\0'] * 14 + [
        encode_menu((c,), font, font.bitmap(c)[0], left_edge=0) for c in '۱۲۳'])
    rom[0x2D2DA] = 0x5F
    rom[0x2D2E1:0x2D2E3] = b'\x00\xC0'
    from tools.text.panels import load_caption
    rom[0x5C2E00:0x5C2F00] = load_caption(font)
    contents = ('یک {item} گرفتی!', '{value 16} زر پیدا کردی!', 'خالی است!')
    write_table(rom, 0x5AA000, 0x5AA400,
                [encode_dialogue('{line break}' + text, font) for text in contents] + [b'\0'] * 2)
    redirect(rom, 0x20FD, 0xDEFF00, 0x5AA000, 7)
    mirror_cursor(rom)


def mirror_cursor(rom):
    # Move both halves of each pointer and the corresponding restoration
    # writes from column 2 to 28. Each line is a 16-tile-wide glyph strip.
    def replace(offset, expected, new):
        old = expected.to_bytes(2, 'little')
        if rom[offset:offset+3] != b'\xA2' + old:
            raise ValueError(f'unexpected cursor instruction at {offset:04X}')
        rom[offset+1:offset+3] = new.to_bytes(2, 'little')

    for row, (draw, clear) in enumerate(((0xF094, 0xF159), (0xF0F9, 0xF142),
                                          (0xF0D9, 0xF12B), (0xF0B4, 0xF110))):
        for half in (0, 1):
            dest = 0x1C02 + row * 64 + half * 32
            source = 0x2902 + row * 64 + half * 16
            for addr in (draw, clear):
                replace(addr + half * 13, dest, dest + 26)
            replace(clear + half * 13 + 5, source, source + 42)
            tile = 0x28FC + 2 * half
            replace(draw + half * 13 + 5, tile, tile + 0x4001)
    for address in (0xF09E, 0xF0BE, 0xF0CB, 0xF0E3, 0xF103):
        if rom[address] != 0xE8:
            raise ValueError('unexpected pointer tile increment')
        rom[address] = 0xCA


def menu_details():
    """Menu digits and the info-toggle icon use separate native palettes."""
    from PIL import Image, ImageDraw
    from tools.text.element_badges import indexed_menu_tiles
    from tools.text.menu_pixels import DIGITS

    digits = Image.new('L', (80, 8))
    for i, pattern in enumerate(DIGITS):
        ink = Image.frombytes('1', (8, 8), bytes.fromhex(pattern))
        digits.paste(5, (i*8+1, 1, i*8+9, 9), ink)
        digits.paste(7, (i*8, 0, i*8+8, 8), ink)
    icon = Image.new('L', (16, 16), 1)
    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle((1, 2, 14, 12), 2, outline=7)
    draw.line(((4, 12), (4, 14), (7, 12)), fill=7)
    draw.line((4, 5, 11, 5), fill=6)
    draw.line((6, 8, 11, 8), fill=6)
    return indexed_menu_tiles(digits) + indexed_menu_tiles(icon)


def install_years(rom, compress, decompress):
    """Replace only the small date sign's lettering in overworld sheet 7."""
    if rom[0x6FE05:0x6FE08] != bytes.fromhex('88DAC5'):
        raise ValueError('unexpected overworld graphics pointer')
    tiles = decompress(rom, 0x05DA88)
    if len(tiles) != 0x1000:
        raise ValueError('unexpected overworld sprite sheet')
    # Little-endian SNES planes, two 8-pixel rows separated by 16 tiles.
    def pixel(tile, x, y, colour):
        addr = (tile + (x // 8) + (y // 8) * 16) * 32 + 2 * (y % 8)
        mask = 128 >> (x % 8)
        for i, offset in enumerate((0, 1, 16, 17)):
            pos = addr + offset
            tiles[pos] = (tiles[pos] & ~mask) | (mask if colour & (1 << i) else 0)

    glyphs = {
        '۰': (0, 0, 2, 5, 2, 0), '۱': (4, 2, 2, 2, 2, 2),
        '۲': (5, 5, 7, 4, 4, 4), '۳': (21, 21, 31, 16, 16, 16),
        '۵': (2, 5, 5, 5, 2, 0), '۶': (3, 4, 4, 3, 2, 4),
        '۹': (7, 5, 7, 1, 1, 1),
    }
    for tile, text, inset in ((12, '۶۵۰۰۰۰۰۰', 0), (33, '۱۲۰۰۰', 3), (36, '۶۰۰', 3),
                              (38, '۱۰۰۰', 0), (40, '۱۹۹۹', 0), (42, '۲۳۰۰', 0)):
        for y in range(5, 12):
            x = inset
            for c in text:
                # The two teeth of ۳ need five columns. In ۲۳۰۰, the
                # trailing pair of zeroes use two columns each instead.
                compact = text == '۲۳۰۰' and c == '۰'
                width = 2 if compact else (5 if c == '۳' else 3)
                row = glyphs[c][y - 5] if y < 11 else 0
                if compact:
                    row = 3 if y in (7, 8) else 0
                for bit in range(width - 1, -2, -1):
                    pixel(tile, x, y, 12 if bit >= 0 and row & (1 << bit) else 5)
                    x += 1
    for tile, rows in ((8, (0x000A, 0, 0x181C, 0x2424, 0x7C44, 0x4044, 0x4858, 0x4000)),
                       (10, (0, 0, 0x00C0, 0x0120, 0x03E0, 0x0200, 0x0600, 0x0400))):
        for y, row in enumerate(rows):
            for x in range(1, 14):
                pixel(tile, x, y+4, 12 if row & (0x8000 >> x) else 5)
    packed = compress(tiles)
    if len(packed) > 0x2000 or decompress(packed, 0) != tiles:
        raise ValueError('date sign failed compression round-trip')
    rom[0x5AC000:0x5AC000 + len(packed)] = packed
    rom[0x6FE05:0x6FE08] = bytes.fromhex('00C05A')
