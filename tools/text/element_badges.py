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


def menu_shortcut_icons():
    """Return pairs of 16-pixel bag and lightning icons for the menu sprite sheet."""
    data = bytearray()
    # Each pair spans four neighboring SNES tiles, with 16 tiles between
    # the sprite's upper and lower rows in VRAM.
    for selected in (False, True):
        pixels = Image.new('L', (32, 16))
        draw = ImageDraw.Draw(pixels)
        for x in (0, 16):
            bright, edge, panel, symbol = (15, 11, 14, 9) if selected else (7, 2, 4, 1)
            draw.rectangle((x + 1, 0, x + 14, 15), fill=edge)
            draw.rectangle((x, 1, x + 15, 14), fill=edge)
            draw.rectangle((x + 1, 1, x + 14, 14), fill=panel, outline=bright)
            if x == 0:
                draw.polygon(((5, 3), (10, 3), (9, 6), (12, 9), (12, 12),
                              (11, 13), (4, 13), (3, 12), (3, 9), (6, 6)), fill=symbol)
                draw.line((5, 7, 10, 7), fill=bright)
            else:
                draw.polygon(((25, 2), (20, 9), (23, 9), (22, 14),
                              (28, 6), (24, 6)), fill=symbol)
        data.extend(indexed_menu_tiles(pixels))
    return data
