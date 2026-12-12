"""Generate the persistent Persian name alphabet and the SNES keyboard tiles."""

from itertools import product

from PIL import Image, ImageFont

from tools.text.persian import FORMS, NAME_WIDTH, STYLES, glyph_ink, strengthen_strokes

FIRST_CODE = 0x70
LETTERS = "ابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهیآأؤئء"
DIGITS = "۰۱۲۳۴۵۶۷۸۹"
EMPTY_KEY = "|"
ALPHABET = LETTERS + DIGITS
GRID_ROWS = (
    "ابپتثجچحخد", "ذرزژسشصضطظ", "عغفقکگلمنو", "هیآأؤئء ||",
    DIGITS, "          ", "          ", "          ",
)



# At 8 pixels these keys need explicit room for their dots and accents.
ONE_DOT = (0x10,)
TWO_DOTS = (0x28,)
THREE_DOTS = (0x10, 0x28)
BOWL = (0x42, 0x42, 0x3C)
JEEM = (0x38, 0x0C, 0x38, 0x40)
REH = (0x0C, 0x04, 0x08, 0x30)
KEY_HINTS = {
    "ب": (0, 0, *BOWL, 0, *ONE_DOT, 0),
    "پ": (0, 0, *BOWL, 0, *reversed(THREE_DOTS)),
    "ت": (0, *TWO_DOTS, 0, *BOWL, 0, 0),
    "ث": (*THREE_DOTS, 0, *BOWL, 0, 0),
    "ج": (*JEEM, 0x40, 0x48, 0x40, 0x38),
    "چ": (*JEEM, 0x40, 0x54, 0x48, 0x30),
    "ح": (*JEEM, 0x40, 0x40, 0x38, 0),
    "خ": (*ONE_DOT, 0, *JEEM, 0x40, 0x38),
    "ذ": (0, *ONE_DOT, 0, 0x18, 0x0C, 0x04, 0x38, 0),
    "ر": (0, 0, 0, *REH, 0),
    "ز": (0, 0x08, 0, *REH, 0),
    "ژ": (0x08, 0x14, 0, *REH, 0),
    "س": (0, 0, 0, 0x4A, 0x4A, 0x3C, 0x20, 0x18),
    "ش": (*THREE_DOTS, 0, 0x4A, 0x4A, 0x3C, 0x20, 0x18),
    "ط": (0, 0x40, 0x40, 0x5C, 0x62, 0x7C, 0, 0),
    "ظ": (0x08, 0x40, 0x40, 0x5C, 0x62, 0x7C, 0, 0),
    "ک": (0, 0x0C, 0x10, 0x1C, 0x42, 0x42, 0x3C, 0),
    "گ": (0x0C, 0x20, 0x0C, 0x1C, 0x42, 0x42, 0x3C, 0),
    "آ": (0x2C, 0x50, 0, 0x0C, 0x0C, 0x0C, 0x0C, 0),
    "أ": (0x0C, 0x10, 0x1C, 0, 0x0C, 0x0C, 0x0C, 0),
    "۰": (0, 0, 0, 0x38, 0x28, 0x38, 0, 0),
}


def key_tile(face, char):
    if char in KEY_HINTS:
        rows = KEY_HINTS[char]
        ink = Image.new("L", (8, 8))
        ink.putdata([255 if row & (0x80 >> x) else 0 for row in rows for x in range(8)])
    else:
        ink = glyph_ink(face, char, height=8, baseline=5, max_width=8, threshold=104)
    if not ink.getbbox():
        raise ValueError(f"empty keyboard glyph {char!r}")
    return bytes(menu_tiles(ink, 1))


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
    return menu_tiles(strengthen_strokes(title), 12, colour=15) + label_assets(
        path, (("نبرد زمان‌دار", 6), ("نسخهٔ ۲", 6))
    )


def keyboard_guide_assets(path):
    return label_assets(path, (
        ("حذف با B", 8),
        ("افزودن با A", 8),
        ("تأیید نام با START", 16),
    ))


def keyboard_assets(path, dialogue_font):
    small = ImageFont.truetype(str(path), 32, layout_engine=ImageFont.Layout.BASIC)
    key_face = ImageFont.truetype(str(path), 40, layout_engine=ImageFont.Layout.BASIC)
    tiles, shape_table = bytearray(0x600), bytearray()
    compact_widths = {}
    name_tiles = bytearray(256 * 32)
    keys = [key_tile(key_face, char) for char in ALPHABET]
    if len(set(keys)) != len(ALPHABET):
        raise ValueError("two keyboard characters have the same appearance")
    tiles[:len(ALPHABET) * 32] = b"".join(keys)
    for char in ALPHABET:
        forms = FORMS.get(char, {})
        flags = ("final" in forms) | (("initial" in forms) << 1)
        widths = compact_widths.setdefault(flags, [0] * len(STYLES))
        for form, style in enumerate(STYLES):
            letter = forms.get(style, forms.get("isolated", char))
            index = dialogue_font.index(letter)
            shape_table.append(index)
            widths[form] = max(widths[form], dialogue_font.bitmap(letter, compact=True)[0])
            bitmap = glyph_ink(small, letter, height=8, baseline=5, max_width=6, threshold=96)
            if letter != forms.get("isolated", char):
                canvas = Image.new("L", (8, 8))
                offset = (8 - bitmap.width) // 2
                canvas.paste(bitmap, (offset, 0))
                # Outer tile columns are blank except on the joining baseline.
                if style in ("initial", "medial"):
                    for x in range(offset + 1):
                        canvas.putpixel((x, 4), 255)
                if style in ("final", "medial"):
                    for x in range(offset + bitmap.width - 1, 8):
                        canvas.putpixel((x, 4), 255)
                bitmap = canvas
            name_tiles[index * 32:(index + 1) * 32] = menu_tiles(bitmap, 1)
        shape_table.extend((flags, 0, 0, 0))
    for sequence in product(compact_widths, repeat=5):
        width = 0
        for i, flags in enumerate(sequence):
            previous = i > 0 and bool(sequence[i - 1] & 2) and bool(flags & 1)
            following = i < 4 and bool(flags & 2) and bool(sequence[i + 1] & 1)
            width += compact_widths[flags][int(previous) + 2 * int(following)]
        if width > NAME_WIDTH:
            raise ValueError(f"compact keyboard names exceed the {NAME_WIDTH}-pixel name budget")
    space = Image.new("L", (8, 8))
    for x in range(1, 7):
        space.putpixel((x, 5), 255)
    space.putpixel((1, 4), 255)
    space.putpixel((6, 4), 255)
    tiles[47 * 32:48 * 32] = menu_tiles(space, 1)
    codes = {char: i + FIRST_CODE for i, char in enumerate(ALPHABET)}
    codes.update({" ": 0xEF, EMPTY_KEY: 0xFE})
    grid = bytes(codes[char] for row in GRID_ROWS for char in reversed(row))
    if len(grid) != 80 or len(ALPHABET) != 47:
        raise ValueError("keyboard exceeds reserved ROM or VRAM space")
    return tiles, shape_table, grid, name_tiles
