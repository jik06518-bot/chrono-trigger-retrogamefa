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
