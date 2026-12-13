"""Draw the status screen's Persian elemental badges at their native size."""

from PIL import Image, ImageDraw, ImageFont

from tools.text.keyboard import menu_tiles
from tools.text.window import rgb555

ELEMENTS = (
    ("آذرخش", 0xCD64, (24, 15, 5), (11, 6, 2), (31, 28, 19)),
    ("سایه", 0xCD84, (15, 12, 24), (7, 5, 15), (30, 28, 31)),
    ("آب", 0xCDA4, (7, 19, 28), (2, 8, 17), (25, 30, 31)),
    ("آتش", 0xCDC4, (26, 13, 7), (15, 5, 4), (31, 26, 20)),
)


def indexed_menu_tiles(pixels):
    stride = pixels.width // 8
    data = bytearray(stride * (pixels.height // 8) * 32)
    for plane in range(4):
        layer = menu_tiles(pixels.point(lambda value: value & (1 << plane)), stride, 1 << plane)
        for byte, value in enumerate(layer):
            data[byte] |= value
    return data


def install_element_badges(rom, font_path):
    assets = bytearray()
    face = ImageFont.truetype(str(font_path), 13, layout_engine=ImageFont.Layout.RAQM)
    layout = dict(direction='rtl', language='fa', anchor='ls')
    for index, (text, palette_ptr, edge, shade, ink) in enumerate(ELEMENTS):
        tile_word = int.from_bytes(rom[0x3FCE88 + index * 2:0x3FCE8A + index * 2], 'little')
        original_palette_ptr = rom[0x3FCE92 + index * 2:0x3FCE94 + index * 2]
        if tile_word != 0x1900 + 12 * index or original_palette_ptr != palette_ptr.to_bytes(2, 'little'):
            raise ValueError(f'unexpected element badge record {index}')

        mask = Image.new('L', (48, 16))
        left, _, right, _ = face.getbbox(text, **layout)
        if right - left > 44:
            raise ValueError(f'element badge exceeds 44 pixels: {text}')
        ImageDraw.Draw(mask).text(((48 - right + left) // 2 - left, 11),
                                  text, fill=255, font=face, **layout)
        pixels = Image.new('L', mask.size)
        for y in range(16):
            for x in range(48):
                if (x in (0, 47) and y in (0, 15)):
                    colour = 0
                elif x in (0, 47) or y in (0, 15):
                    colour = 1
                elif mask.getpixel((x, y)) >= 99:
                    colour = 4
                elif y and mask.getpixel((x, y - 1)) >= 99:
                    colour = 5
                else:
                    colour = 2 if y < 8 else 3
                pixels.putpixel((x, y), colour)
        assets.extend(indexed_menu_tiles(pixels))
        palette = ((0, 0, 0), edge, tuple((a + b) // 2 for a, b in zip(edge, shade)),
                   shade, ink, (2, 3, 5))
        start = 0x3F0000 + palette_ptr
        rom[start:start + 2 * len(palette)] = b''.join(rgb555(*colour) for colour in palette)
    return assets


# Status, bag, tech, settings, party, save. One bit per pixel.
SHORTCUTS = (
    (0x003, 0x007, 0x00E, 0x01C, 0x238, 0x170, 0x0E0, 0x0E0, 0x170, 0x230, 0x400, 0x800),
    (0x0F0, 0x1F8, 0x108, 0x7FE, 0xFFF, 0x801, 0xF9F, 0x891, 0x891, 0x861, 0x801, 0x7FE),
    (0x030, 0x060, 0x0E0, 0x1C0, 0x3C0, 0x7FE, 0x7FE, 0x03C, 0x038, 0x070, 0x060, 0x0C0),
    (0x000, 0x100, 0x380, 0xFFF, 0x380, 0x100, 0x008, 0x01C, 0xFFF, 0x01C, 0x008, 0x000),
    (0x000, 0x008, 0x004, 0xFFE, 0x004, 0x008, 0x100, 0x200, 0x7FF, 0x200, 0x100, 0x000),
    (0xFFE, 0xC13, 0xC13, 0xC13, 0xC03, 0xFFF, 0xFFF, 0x801, 0x801, 0xBFD, 0x801, 0xFFF),
)


def menu_shortcut_icons():
    """Both rows of the six 16px buttons, preserving the game's cursor tiles."""
    data = bytearray()
    for selected in (False, True):
        pixels = Image.new('L', (96, 16))
        draw = ImageDraw.Draw(pixels)
        edge, panel, gloss, symbol = (15, 9, 14, 15) if selected else (4, 1, 3, 7)
        for i, mask in enumerate(SHORTCUTS):
            x = i * 16
            draw.rounded_rectangle((x, 0, x+14, 15), 2, fill=panel, outline=edge)
            draw.line((x+2, 1, x+12, 1), fill=gloss)
            for y, row in enumerate(mask):
                for bit in range(12):
                    if row & (0x800 >> bit):
                        pixels.putpixel((x+bit+2, y+2), symbol)
        data.extend(indexed_menu_tiles(pixels))
    return data
