"""Generate the persistent Persian name alphabet and the SNES keyboard tiles."""

from itertools import product

from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont

from tools.text.pixel_grid import joining_edges, persian_tile
from tools.text.persian import FORMS, NAME_WIDTH, STYLES, glyph_ink, shape, strengthen_strokes

FIRST_CODE = 0x70
LETTERS = "ابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهیآأؤئء"
DIGITS = "۰۱۲۳۴۵۶۷۸۹"
EMPTY_KEY = "|"
ALPHABET = LETTERS + DIGITS
GRID_ROWS = (
    "ابپتثجچحخد", "ذرزژسشصضطظ", "عغفقکگلمنو", "هیآأؤئء ||",
    DIGITS, "          ", "          ", "          ",
)



def name_ink(face, char, joins=(False, False), *, height=8, max_width=7, compact=False):
    left, _, right, _ = face.getbbox(char, anchor="ls")
    scale = 3 if max_width > 7 else 4
    width = max(3, min(max_width, round((right - left) / scale) - compact))
    return persian_tile(face, char, width=width, height=height,
                        baseline=5 if height == 8 else 8, joins=joins)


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


def label_ink(face, persian_face, label, available):
    visual = get_display(shape(label), base_dir="R")
    for compact in (False, True):
        pieces = []
        width = 0
        for char in visual:
            if char == " ":
                width += 4 - compact
                continue
            joins = joining_edges(char)
            if char.isalpha() and not char.isascii():
                ink = name_ink(persian_face, char, joins, compact=compact)
            else:
                ink = glyph_ink(face, char, height=8, baseline=5, max_width=7, threshold=96)
            width += not joins[0]
            pieces.append((ink, width))
            width += ink.width
        if width <= available:
            canvas = Image.new("L", (width, 8))
            for ink, x in pieces:
                canvas.paste(ink, (x, 0))
            return canvas
    raise ValueError(f"{label!r} exceeds its menu width")


def label_assets(path, labels, persian_face):
    face = ImageFont.truetype(str(path), 37, layout_engine=ImageFont.Layout.BASIC)
    return b"".join(menu_tiles(label_ink(face, persian_face, label, count * 8), count)
                    for label, count in labels)


def battle_choice_assets(font):
    from tools.text.panels import caption

    return b''.join(menu_tiles(caption(font, text, count * 8), count)
                    for text, count in (("فعال", 6), ("انتظار", 5)))


def battle_title_assets(path, persian_face):
    title_face = ImageFont.truetype(str(path), 74, layout_engine=ImageFont.Layout.RAQM)
    title = glyph_ink(title_face, "حالت نبرد", height=24, baseline=17,
                      max_width=96, threshold=96)
    return menu_tiles(strengthen_strokes(title), 12, colour=15) + label_assets(
        path, (("زمان‌دار", 6), ("نسخهٔ ۲", 6)), persian_face
    )


def keyboard_guide_assets(font):
    from tools.text.element_badges import indexed_menu_tiles
    from tools.text.panels import caption

    guide = Image.new("L", (128, 32))
    draw = ImageDraw.Draw(guide)
    for x, text, key in ((0, "حذف", "B"), (64, "افزودن", "A")):
        guide.paste(3, (x, 0, x+44, 16), caption(font, text, 44))
        draw.rounded_rectangle((x+44, 1, x+58, 14), 4, fill=1, outline=2)
        guide.paste(3, (x+44, 0, x+60, 16), caption(font, key, 16))
    guide.paste(3, (0, 16, 128, 32), caption(font, "تأیید نام با استارت", 128))
    return indexed_menu_tiles(guide)


def wide_keyboard(font):
    from tools.text.element_badges import indexed_menu_tiles
    from tools.text.panels import caption

    assets = bytearray()
    for char in ALPHABET + " ":
        cell = Image.new("L", (16, 16))
        draw = ImageDraw.Draw(cell)
        draw.rounded_rectangle((0, 0, 14, 14), 2, fill=1)
        if char == " ":
            draw.line(((3, 7), (3, 9), (11, 9), (11, 7)), fill=3)
        else:
            mask = caption(font, char, 16)
            cell.paste(3, (0, 0, 16, 16), mask)
        assets.extend(indexed_menu_tiles(cell))
    if len(assets) != 0x1800:
        raise ValueError("large keyboard exceeds its DMA allocation")
    if len({bytes(assets[i:i + 128]) for i in range(0, len(assets), 128)}) != 48:
        raise ValueError("two large keys have the same appearance")
    return assets


def keyboard_assets(path, dialogue_font):
    face = dialogue_font.vazir_metrics
    key_face = ImageFont.truetype(str(path), 40, layout_engine=ImageFont.Layout.BASIC)
    tiles, shape_table = bytearray(0x600), bytearray()
    compact_widths = {}
    preview_top, preview_bottom = bytearray(256 * 32), bytearray(256 * 32)
    digits = [glyph_ink(key_face, char, height=8, baseline=5, max_width=7, threshold=104)
              for char in DIGITS]
    keys = [bytes(menu_tiles(name_ink(face, char), 1)) for char in LETTERS]
    keys.extend(bytes(menu_tiles(ink, 1)) for ink in digits)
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
            connected = letter != forms.get("isolated", char)
            joins = (connected and style in ("initial", "medial"),
                     connected and style in ("final", "medial"))
            ink = name_ink(face, letter, joins, height=12)
            canvas = Image.new("L", (8, 16))
            offset = (8 - ink.width) // 2
            canvas.paste(ink, (offset, 4))
            # Connector pixels reach the adjacent cell. Other rows retain bearings.
            if joins[0]:
                for x in range(offset):
                    canvas.putpixel((x, 11), 255)
            if joins[1]:
                for x in range(offset + ink.width, 8):
                    canvas.putpixel((x, 11), 255)
            pair = menu_tiles(canvas, 1)
            preview_top[index * 32:(index + 1) * 32] = pair[:32]
            preview_bottom[index * 32:(index + 1) * 32] = pair[32:]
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
    return tiles, shape_table, grid, preview_top + preview_bottom, wide_keyboard(dialogue_font)
