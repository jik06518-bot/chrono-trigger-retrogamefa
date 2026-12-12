"""Generate the persistent Persian name alphabet and the SNES keyboard tiles."""

from PIL import Image, ImageFont

from tools.text.persian import FORMS, STYLES, glyph_ink

FIRST_CODE = 0x70
LETTERS = "ابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهیآأؤئء"
DIGITS = "۰۱۲۳۴۵۶۷۸۹"
ALPHABET = LETTERS + DIGITS
GRID_ROWS = (
    "ابپتثجچحخد", "ذرزژسشصضطظ", "عغفقکگلمنو", "هیآأؤئء   ",
    DIGITS, "          ", "          ", "          ",
)



def menu_tiles(ink, tile_count, colour=3):
    pixels = bytearray(tile_count * ((ink.height + 7) // 8) * 32)
    left = (tile_count * 8 - ink.width) // 2
    for y in range(ink.height):
        for x in range(ink.width):
            if ink.getpixel((x, y)):
                offset, bit = divmod(x + left, 8)
                row = ((y // 8 * tile_count + offset) * 32) + (y % 8) * 2
                for plane in range(4):
                    if colour & (1 << plane):
                        pixels[row + plane % 2 + plane // 2 * 16] |= 0x80 >> bit
    return pixels


def label_assets(path, labels):
    face = ImageFont.truetype(str(path), 37, layout_engine=ImageFont.Layout.RAQM)
    assets = bytearray()
    for label, count in labels:
        assets.extend(menu_tiles(glyph_ink(
            face, label, height=8, baseline=6, max_width=count * 8, threshold=96
        ), count))
    return assets


def battle_choice_assets(path):
    return label_assets(path, (("فعال", 6), ("انتظار", 5)))


def battle_title_assets(path):
    title_face = ImageFont.truetype(str(path), 74, layout_engine=ImageFont.Layout.RAQM)
    title = glyph_ink(title_face, "حالت نبرد", height=24, baseline=17,
                      max_width=96, threshold=96)
    return menu_tiles(title, 12, colour=15) + label_assets(
        path, (("نبرد زمان‌دار", 6), ("نسخهٔ ۲", 6))
    )


def keyboard_guide_assets(path):
    return label_assets(path, (
        ("A افزودن، B حذف", 16),
        ("تأیید نام با START", 16),
    ))


def keyboard_assets(path, dialogue_font):
    small = ImageFont.truetype(str(path), 32, layout_engine=ImageFont.Layout.BASIC)
    tiles, shape_table = bytearray(0x600), bytearray()
    name_tiles = bytearray(256 * 32)
    for i, char in enumerate(ALPHABET):
        ink = glyph_ink(small, char, height=8, baseline=5, max_width=8, threshold=86)
        if not ink.getbbox():
            raise ValueError(f"empty keyboard glyph {char!r}")
        tiles[i * 32:(i + 1) * 32] = menu_tiles(ink, 1)
        forms = FORMS.get(char, {})
        flags = ("final" in forms) | (("initial" in forms) << 1)
        for style in STYLES:
            letter = forms.get(style, forms.get("isolated", char))
            index = dialogue_font.index(letter)
            shape_table.append(index)
            bitmap = glyph_ink(small, letter, height=8, baseline=5, max_width=8, threshold=86)
            if letter != forms.get("isolated", char):
                canvas = Image.new("L", (8, 8))
                offset = 0 if style == "initial" else 8 - bitmap.width if style == "final" else (
                    (8 - bitmap.width) // 2
                )
                canvas.paste(bitmap, (offset, 0))
                # Continue the baseline stroke to the tile edge of each join.
                if style in ("initial", "medial"):
                    for x in range(offset + 1):
                        canvas.putpixel((x, 4), 255)
                if style in ("final", "medial"):
                    for x in range(offset + bitmap.width - 1, 8):
                        canvas.putpixel((x, 4), 255)
                bitmap = canvas
            name_tiles[index * 32:(index + 1) * 32] = menu_tiles(bitmap, 1)
        shape_table.extend((flags, 0, 0, 0))
    codes = {char: i + FIRST_CODE for i, char in enumerate(ALPHABET)}
    grid = bytes(codes.get(char, 0xEF) for row in GRID_ROWS for char in reversed(row))
    if len(grid) != 80 or len(ALPHABET) > 48:
        raise ValueError("keyboard exceeds reserved ROM or VRAM space")
    return tiles, shape_table, grid, name_tiles
