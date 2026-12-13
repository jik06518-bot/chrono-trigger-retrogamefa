"""Rasterize short interface captions with the same metrics as field dialogue."""
from bidi.algorithm import get_display
from PIL import Image

from tools.text.persian import shape


def caption(font, text, width):
    """Centre a single line on a native two-tile strip. Never scale the dots."""
    glyphs = [font.bitmap(c) for c in get_display(shape(text), base_dir='R')]
    advance = sum(w for w, _, _ in glyphs)
    if advance > width:
        raise ValueError(f'caption {text!r} needs {advance} pixels, available {width}')
    image = Image.new('L', (width, 16))
    pen = (width - advance) // 2
    for step, lo, hi in glyphs:
        for y in range(16):
            row = (lo[y*2+1] << 8) | hi[y*2+1]
            for x in range(step):
                if row & (0x8000 >> x):
                    image.putpixel((pen+x, y), 255)
        pen += step
    return image


def load_caption(font):
    # BG3 is 2bpp. Tile zero is a plus, then seven tiles of normal text.
    ink = Image.new('L', (64, 16))
    ink.paste(caption(font, '+', 8))
    ink.paste(caption(font, 'بازی تازه', 56), (8, 0))
    data = bytearray(256)
    for y in range(16):
        for x in range(64):
            offset = (y//8 * 8 + x//8)*16 + (y%8)*2
            mask = 128 >> (x % 8)
            if ink.getpixel((x, y)):
                data[offset] |= mask
                data[offset+1] |= mask
            elif x and y and ink.getpixel((x-1, y-1)):
                data[offset] |= mask
    return data


def tab_captions(font):
    """Build 16 large sprites and six three-entry OAM records."""
    from tools.text.keyboard import menu_tiles

    sheet = Image.new('L', (128, 32))
    records = bytearray()
    slot = 0
    for text, count in (('تجهیزات', 3), ('آیتم', 2), ('مهارت', 3),
                        ('تنظیمات', 3), ('گروه', 2), ('ذخیره', 3)):
        mask = caption(font, text, count*16)
        for i in range(count):
            x, y = slot % 8 * 16, slot // 8 * 16
            sheet.paste(mask.crop((i*16, 0, (i+1)*16, 16)), (x, y))
            records.extend((128 - count*8 + i*16, 97, 0x40 + y*2 + x//8, 0x3E))
            slot += 1
        if count == 2:
            records.extend(b'\0\xe0\0\xe0')
    if slot != 16 or len(records) != 72:
        raise ValueError('shortcut caption sprite budget exceeded')
    return menu_tiles(sheet, 16, colour=13), records


def panel_icons(font):
    """Match the inventory badge to the shortcut and number the tech tabs."""
    from tools.text.element_badges import indexed_menu_tiles, SHORTCUTS
    from PIL import ImageDraw

    digits = bytearray()
    for c in '۱۲۳':
        face = Image.new('L', (16, 16))
        draw = ImageDraw.Draw(face)
        draw.rounded_rectangle((0, 0, 15, 15), 3, fill=6, outline=3)
        face.paste(1, (0, 0, 16, 16), caption(font, c, 16))
        digits.extend(indexed_menu_tiles(face))
    bag = Image.new('L', (16, 16))
    ImageDraw.Draw(bag).rounded_rectangle((0, 0, 15, 15), 2, fill=1, outline=6)
    for y, row in enumerate(SHORTCUTS[1]):
        for x in range(12):
            if row & (0x800 >> x):
                bag.putpixel((x+2, y+2), 7)
    return digits + indexed_menu_tiles(bag)
