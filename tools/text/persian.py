"""Shape logical Persian dialogue and rasterize the prototype SNES font."""

import re
import unicodedata as ud
from functools import lru_cache

from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont
from tools.text.pixel_grid import MarkLayoutError, joining_edges, mark_for, persian_tile

RIGHT_EDGE = 231
LEFT_EDGE = 12
NAME_WIDTH = 55
ZWNJ = "\u200c"
TOKEN = re.compile(r"\{([^{}]*)\}")
BREAKS = {
    "linebreak+0": 5, "line break": 6, "pause linebreak": 7,
    "pause linebreak+3": 8, "instant full break": 9,
    "page break+3": 10, "full break": 11, "page break": 12,
}
NAMES = dict(zip(
    ("crono", "marle", "lucca", "robo", "frog", "ayla", "magus",
     "crononick", "pc1", "pc2", "pc3", "nadia", "epoch"),
    (*range(0x13, 0x1F), 0x20), strict=True,
))
QUOTES = {'"1': '«', '"2': '»'}
FORMS = {}
STYLES = ("isolated", "final", "initial", "medial")
for start, stop in ((0xFB50, 0xFE00), (0xFE70, 0xFEFD)):
    for point in range(start, stop):
        char = chr(point)
        parts = ud.decomposition(char).split()
        if len(parts) == 2 and parts[0][1:-1] in STYLES:
            FORMS.setdefault(chr(int(parts[1], 16)), {})[parts[0][1:-1]] = char

LAM_ALEF = {
    "آ": ("ﻵ", "ﻶ"), "أ": ("ﻷ", "ﻸ"), "إ": ("ﻹ", "ﻺ"), "ا": ("ﻻ", "ﻼ"),
}


NORMALIZE = str.maketrans({
    "ي": "ی", "ى": "ی", "ك": "ک", "ۀ": "ه", "…": "...",
    "“": "«", "”": "»", "’": "'", "\u00a0": " ",
    **{str(i): chr(0x6F0 + i) for i in range(10)},
})


class UnsupportedText(ValueError):
    """The prototype preserves the corresponding base string."""


def shape(text):
    text = ud.normalize("NFC", text.translate(NORMALIZE))
    text = "".join(c for c in text if ud.category(c) != "Mn")
    result = []
    units = []
    i = 0
    while i < len(text):
        char = text[i]
        following = text[i + 1:i + 2]
        if char == "ل" and following in LAM_ALEF:
            iso, final = LAM_ALEF[following]
            units.append((char, {"isolated": iso, "final": final}))
            i += 2
        else:
            units.append((char, FORMS.get(char, {})))
            i += 1
    for i, (char, forms) in enumerate(units):
        if char == ZWNJ:
            continue
        if not forms:
            result.append(char)
            continue
        previous = units[i - 1][1] if i else {}
        following = units[i + 1][1] if i + 1 < len(units) else {}
        joins_right = "initial" in previous and "final" in forms
        joins_left = "initial" in forms and "final" in following
        form = ("medial" if joins_right else "initial") if joins_left else (
            "final" if joins_right else "isolated"
        )
        result.append(forms.get(form, char))
    return "".join(result)


def glyph_coverage(
    font, char, *, height, baseline, max_width, vertical_grid=None, body_grid=None
):
    """Sample a supersampled outline while keeping its baseline on the grid."""
    left, top, right, bottom = font.getbbox(char, anchor="ls")
    if vertical_grid is None:
        above = max(baseline * 4, -top)
        below = max((height - baseline) * 4, bottom)
    else:
        above, below = vertical_grid
    canvas = Image.new("L", (max(1, right - left), above + below))
    ImageDraw.Draw(canvas).text((-left, above), char, font=font, fill=255, anchor="ls")
    width = min(max_width, max(2, round(canvas.width / 4)))
    small = Image.new("L", (width, height))
    bands = [(0, above, baseline, 0), (above, canvas.height, height - baseline, baseline)]
    if body_grid is not None:
        # Keep the bowls taller without moving the shared cap or baseline.
        body, rows = body_grid
        bands[:1] = [
            (0, above - body, baseline - rows, 0),
            (above - body, above, rows, baseline - rows),
        ]
    for start, stop, rows, y in bands:
        half = canvas.crop((0, start, canvas.width, stop))
        small.paste(half.resize((width, rows), Image.Resampling.LANCZOS), (0, y))
    return small


def glyph_ink(font, char, *, height, baseline, max_width, threshold):
    coverage = glyph_coverage(font, char, height=height, baseline=baseline, max_width=max_width)
    return coverage.point(lambda pixel: 255 if pixel >= threshold else 0)


def strengthen_strokes(alpha):
    """Strengthen stems and bowls without joining separated dots to them."""
    width, height = alpha.size
    core = alpha.point(lambda pixel: 255 if pixel >= 116 else 0)
    result = alpha.copy()
    for y in range(1, height - 2):
        for x in range(1, width - 1):
            if all(core.getpixel((x + offset, y)) for offset in (-1, 0, 1)):
                if not any(core.getpixel((x, row)) for row in (y + 1, y + 2)):
                    result.putpixel((x, y + 1), 200)
    for x in range(width - 1):
        for y in range(1, height - 2):
            if all(core.getpixel((x, row)) for row in (y - 1, y, y + 1, y + 2)):
                next_pixel = core.getpixel((x + 2, y)) if x + 2 < width else 0
                if not core.getpixel((x + 1, y)) and not next_pixel:
                    result.putpixel((x + 1, y), 200)
    return result


class PixelFont:
    """RetroFA Dialogue, an Unixel-derived 12-row font with two widths."""

    def __init__(self, path, punctuation_path, unixel_path, yekan_path, samim_path):
        basic = ImageFont.Layout.BASIC
        self.vazir_metrics = ImageFont.truetype(str(path), 46, layout_engine=basic)
        self.arad = ImageFont.truetype(str(punctuation_path), 42, layout_engine=basic)
        self.unixel = ImageFont.truetype(str(unixel_path), 50, layout_engine=basic)
        self.samim = ImageFont.truetype(str(samim_path), 48, layout_engine=basic)
        self.yekan = ImageFont.truetype(str(yekan_path), 46, layout_engine=basic)
        self.glyphs = {}

    @lru_cache(maxsize=512)
    def bitmap(self, char, *, compact=False):
        if char == " ":
            return (3 if compact else 5), bytes(24), bytes(24)
        if ud.category(char) in {"Cc", "Cf", "Cs", "Co", "Cn"}:
            raise UnsupportedText(f"unsupported character U+{ord(char):04X}")
        is_persian = ud.category(char).startswith("L") and "ARABIC" in ud.name(char, "")
        if ud.category(char).startswith("L") and not (is_persian or char.isascii()):
            raise UnsupportedText(f"unsupported character U+{ord(char):04X}")
        if is_persian:
            face, grid = self.unixel, (44, 16)
        elif char.isdigit() or char in "٬٫":
            face, grid = self.arad, (38, 17)
        elif char in "،؛؟«»":
            face, grid = self.samim, (40, 18)
        elif char == "-":
            face, grid = self.unixel, (44, 18)
        else:
            face, grid = self.yekan, (40, 18)
        alpha = glyph_coverage(
            face, char, height=12, baseline=8, max_width=12, vertical_grid=grid,
            body_grid=(24, 6) if is_persian else None,
        )
        ink_box = alpha.point(lambda pixel: 255 if pixel >= 112 else 0).getbbox()
        if not ink_box:
            raise UnsupportedText(f"empty glyph U+{ord(char):04X}")
        left_join, right_join = joining_edges(char)
        left = 0 if left_join else ink_box[0]
        right = alpha.width if right_join else ink_box[2]
        alpha = alpha.crop((left, 0, right, 12))

        before = int(not left_join)
        after = int(not right_join)
        advance = min(12, max(2, alpha.width) + before + after)
        if compact:
            previous_face = self.vazir_metrics if is_persian else self.arad
            left, _, right, _ = previous_face.getbbox(char, anchor="ls")
            advance = max(2, min(10, round((right - left) / 4))) + before
            if advance <= before + after + 1:
                before = 0

        width = advance - before - after
        if is_persian:
            if mark_for(char) and width < 3:
                # Preserve the advance while giving narrow accents three columns.
                before = 0
                after = max(0, advance - 3)
                width = advance - after
            tile = dict(width=width, height=12, baseline=8, joins=(left_join, right_join))
            try:
                alpha = persian_tile(self.unixel, char, threshold=78, **tile)
            except MarkLayoutError:
                alpha = persian_tile(self.vazir_metrics, char, **tile)
        elif width != alpha.width:
            alpha = alpha.resize((width, 12), Image.Resampling.BOX)
        core_threshold, edge_threshold = (112, 78) if is_persian else (104, 80)
        left_plane, right_plane = bytearray(), bytearray()
        previous = 0
        for y in range(12):
            fill = 0
            fringe = 0
            for x in range(width):
                pixel = alpha.getpixel((x, y))
                if pixel >= core_threshold:
                    fill |= 0x800 >> (x + before)
                elif pixel >= edge_threshold:
                    fringe |= 0x800 >> (x + before)
            # 3 is the bright core. Use a softer edge and a one-row shadow.
            plane0 = fill if is_persian else fill | (previous & ~fringe)
            plane1 = fill | fringe
            previous = fill
            left_plane.extend((plane0 >> 4, plane1 >> 4))
            right_plane.extend((plane0 & 15, plane1 & 15))
        return advance, bytes(left_plane), bytes(right_plane)

    def index(self, char):
        if char not in self.glyphs:
            if len(self.glyphs) == 255:
                raise ValueError("dialogue font exceeds 255 glyphs")
            self.glyphs[char] = len(self.glyphs) + 1
        return self.glyphs[char]

    def tables(self, *, compact=False):
        rows, widths, right = bytearray(256 * 24), bytearray(256), bytearray(128 * 24)
        for char, index in self.glyphs.items():
            width, pixels, nibble = self.bitmap(char, compact=compact)
            widths[index] = width
            rows[index * 24:(index + 1) * 24] = pixels
            for y, value in enumerate(nibble):
                right[(index // 2) * 24 + y] |= value << (0 if index & 1 else 4)
        return rows, widths, right


def tags(text):
    return [tag for tag in TOKEN.findall(text) if tag not in QUOTES]


def encode_dialogue(text, font, right_edge=RIGHT_EDGE):
    pieces = TOKEN.split(text)
    line = []
    commands = []
    for i, piece in enumerate(pieces):
        if i % 2 == 0:
            line.append(piece)
        elif piece in QUOTES:
            line.append(QUOTES[piece])
        elif piece in NAMES:
            line.append(chr(0xE000 + NAMES[piece]))
        elif piece in BREAKS or re.fullmatch(r"delay (?:0|[1-9][0-9]{0,2})", piece):
            commands.append(("".join(line), piece))
            line.clear()
        else:
            raise UnsupportedText(f"control {piece}")
    commands.append(("".join(line), None))

    # Fit each physical line as a unit. Delays do not reset its pen.
    rows = []
    row = []
    for line, tag in commands:
        visual = get_display(shape(line), base_dir="R")
        for char in reversed(visual):
            if 0xE000 + 0x13 <= ord(char) <= 0xE000 + 0x20:
                row.append((ord(char) - 0xE000, 2, 1))
            else:
                row.append(char)
        if tag in BREAKS or tag is None:
            rows.append((row, tag))
            row = []
        else:
            delay = int(tag.removeprefix("delay "))
            if delay > 255:
                raise UnsupportedText("delay exceeds one byte")
            row.append((3, delay))

    encoded_rows = []
    available = right_edge - LEFT_EDGE
    for row, tag in rows:
        def width(compact):
            return sum(
                font.bitmap(op, compact=compact)[0] if isinstance(op, str)
                else NAME_WIDTH if len(op) == 3 else 0
                for op in row
            )

        compact = width(False) > available
        if compact and width(True) > available:
            raise UnsupportedText("line exceeds the dialogue box")
        encoded_rows.append((row, tag, compact))

    data = bytearray((2, right_edge))
    for row, tag, compact in encoded_rows:
        prefix = (2, 0xFF) if compact else (1,)
        for op in row:
            data.extend((*prefix, font.index(op)) if isinstance(op, str) else op)
        if tag is not None:
            data.extend((BREAKS[tag], 2, right_edge))
    data.append(0)
    return data


def encode_menu(lines, font, right_edge):
    # The asynchronous menu uploads tiles in ascending X order.
    result = bytearray()
    for line in lines:
        if result:
            result.append(BREAKS["linebreak+0"])
        visual = get_display(shape(line), base_dir="R")
        left = right_edge - sum(font.bitmap(char)[0] for char in visual)
        compact = left < LEFT_EDGE
        if compact:
            left = right_edge - sum(font.bitmap(char, compact=True)[0] for char in visual)
            if left < LEFT_EDGE:
                raise UnsupportedText("line exceeds the menu prompt")
        result.extend((2, left))
        prefix = (2, 0xFF) if compact else (1,)
        for char in visual:
            result.extend((*prefix, font.index(char)))
    result.append(0)
    return result
