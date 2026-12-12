"""Shape logical Persian dialogue and rasterize the prototype SNES font."""

import re
import unicodedata as ud
from functools import lru_cache

from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont
from tools.text.pixel_grid import joining_edges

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
VARIABLES = {"value 8": 0x0D, "value 16": 0x0E, "item": 0x1F}
RESERVED = {0x0D: 3 * 16, 0x0E: 5 * 16, 0x1F: 100}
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


DIALOGUE_HEIGHT = 16
DIALOGUE_BASELINE = 11
DIALOGUE_STRIDE = DIALOGUE_HEIGHT * 2
FONT_THRESHOLD = 99


def screen_glyph(face, char):
    """Rasterize the 13 px source on the shared 16 px dialogue baseline."""
    left, top, right, bottom = face.getbbox(char, anchor="ls")
    above = max(-top, DIALOGUE_BASELINE)
    below = max(bottom, DIALOGUE_HEIGHT - DIALOGUE_BASELINE)
    source = Image.new("L", (max(1, right - left), above + below))
    ImageDraw.Draw(source).text((-left, above), char, font=face, fill=255, anchor="ls")
    fitted = Image.new("L", (source.width, DIALOGUE_HEIGHT))
    upper = source.crop((0, 0, source.width, above))
    lower = source.crop((0, above, source.width, source.height))
    fitted.paste(upper.resize((source.width, DIALOGUE_BASELINE), Image.Resampling.BOX))
    fitted.paste(lower.resize((source.width, DIALOGUE_HEIGHT - DIALOGUE_BASELINE),
                              Image.Resampling.BOX), (0, DIALOGUE_BASELINE))
    box = fitted.point(lambda pixel: 255 if pixel >= FONT_THRESHOLD else 0).getbbox()
    if not box:
        raise UnsupportedText(f"empty glyph U+{ord(char):04X}")
    return fitted.crop((box[0], 0, box[2], DIALOGUE_HEIGHT))


class PixelFont:
    """Persian Screen Regular in Chrono Trigger's native two-tile glyph slot."""

    def __init__(self, screen_path, vazir_path, arad_path):
        basic = ImageFont.Layout.BASIC
        self.screen = ImageFont.truetype(str(screen_path), 13, layout_engine=basic)
        self.vazir_metrics = ImageFont.truetype(str(vazir_path), 46, layout_engine=basic)
        self.arad_metrics = ImageFont.truetype(str(arad_path), 42, layout_engine=basic)
        self.glyphs = {}

    @lru_cache(maxsize=512)
    def bitmap(self, char, *, compact=False):
        if char == " ":
            return (3 if compact else 4), bytes(DIALOGUE_STRIDE), bytes(DIALOGUE_STRIDE)
        category = ud.category(char)
        if category in {"Cc", "Cf", "Cs", "Co", "Cn"}:
            raise UnsupportedText(f"unsupported character U+{ord(char):04X}")
        is_persian = category.startswith("L") and "ARABIC" in ud.name(char, "")
        if category.startswith("L") and not (is_persian or char.isascii()):
            raise UnsupportedText(f"unsupported character U+{ord(char):04X}")
        if char == "♪":
            source = Image.new("L", (7, DIALOGUE_HEIGHT))
            draw = ImageDraw.Draw(source)
            draw.ellipse((0, 9, 4, 12), fill=255)
            draw.line(((4, 10), (4, 3), (6, 5), (6, 6)), fill=255)
        else:
            source = screen_glyph(self.screen, char)
        left_join, right_join = joining_edges(char)
        before, after = int(not left_join), int(not right_join)
        advance = max(2, min(16, source.width + before + after))
        if compact:
            metrics = self.vazir_metrics if is_persian else self.arad_metrics
            left, _, right, _ = metrics.getbbox(char, anchor="ls")
            advance = max(2, min(10, round((right - left) / 4))) + before
            if advance <= before + after + 1:
                before = 0
        width = advance - before - after
        if source.width > width:
            source = source.resize((width, DIALOGUE_HEIGHT), Image.Resampling.BOX)
        ink = Image.new("L", (advance, DIALOGUE_HEIGHT))
        ink.paste(source, (before, 0))
        if char in "ﺳﺴﺷﺸ":
            # Keep three distinct teeth on the common stroke, even when narrow.
            ink.paste(0, (0, 6, advance, 9))
            for x in (2, advance // 2, advance - 2):
                ink.paste(255, (x, 6, x + 1, 10))
        # Shaped forms meet on the row immediately above the baseline.
        join_row = DIALOGUE_BASELINE - 1
        if left_join:
            ink.putpixel((0, join_row), 255)
        if right_join:
            ink.putpixel((advance - 1, join_row), 255)

        lo, hi = bytearray(), bytearray()
        previous = 0
        mask = (0xFFFF << (16 - advance)) & 0xFFFF
        for y in range(DIALOGUE_HEIGHT):
            fill = sum(0x8000 >> x for x in range(advance) if ink.getpixel((x, y)) >= FONT_THRESHOLD)
            shadow = (previous >> 1) & mask & ~fill
            plane0 = fill | shadow
            lo.extend((plane0 >> 8, fill >> 8))
            hi.extend((plane0 & 255, fill & 255))
            previous = fill
        return advance, bytes(lo), bytes(hi)

    def index(self, char):
        if char not in self.glyphs:
            if len(self.glyphs) == 255:
                raise ValueError("dialogue font exceeds 255 glyphs")
            self.glyphs[char] = len(self.glyphs) + 1
        return self.glyphs[char]

    def tables(self, *, compact=False):
        stride = DIALOGUE_STRIDE
        left, widths, right = bytearray(256 * stride), bytearray(256), bytearray(256 * stride)
        for char, index in self.glyphs.items():
            widths[index], lo, hi = self.bitmap(char, compact=compact)
            start = index * stride
            left[start:start + stride] = lo
            right[start:start + stride] = hi
        return left, widths, right


def tags(text):
    return [tag for tag in TOKEN.findall(text) if tag not in QUOTES]


def encode_dialogue(text, font, right_edge=RIGHT_EDGE, *, choice=None):
    pieces = TOKEN.split(text)
    line = []
    commands = []
    for i, piece in enumerate(pieces):
        if i % 2 == 0:
            line.append(piece)
        elif piece in QUOTES:
            line.append(QUOTES[piece])
        elif piece == "note":
            line.append("♪")
        elif piece in VARIABLES:
            line.append(chr(0xE000 + VARIABLES[piece]))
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
            if ord(char) - 0xE000 in RESERVED:
                row.append((ord(char) - 0xE000,))
            elif 0xE000 + 0x13 <= ord(char) <= 0xE000 + 0x20:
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
    last_page = max((i + 1 for i, (_, tag) in enumerate(rows)
                     if tag in ("instant full break", "page break+3", "full break", "page break")),
                    default=0)
    if choice is not None and not 0 <= choice >> 2 <= choice & 3 < len(rows) - last_page:
        raise UnsupportedText("choice outside final page")
    for line_no, (row, tag) in enumerate(rows):
        selectable = choice is not None and choice >> 2 <= line_no - last_page <= choice & 3
        edge = 216 if selectable else right_edge
        available = edge - LEFT_EDGE
        def width(compact):
            return sum(
                font.bitmap(op, compact=compact)[0] if isinstance(op, str)
                else NAME_WIDTH if len(op) == 3 else RESERVED[op[0]] if len(op) == 1 else 0
                for op in row
            )

        compact = width(False) > available
        if compact and width(True) > available:
            raise UnsupportedText("line exceeds the dialogue box")
        encoded_rows.append((row, tag, compact, edge))

    data = bytearray()
    for row, tag, compact, edge in encoded_rows:
        data.extend((2, edge))
        prefix = (2, 0xFF) if compact else (1,)
        for op in row:
            data.extend((*prefix, font.index(op)) if isinstance(op, str) else op)
        if tag is not None:
            data.append(BREAKS[tag])
    data.append(0)
    return data


def encode_menu(lines, font, right_edge, *, left_edge=LEFT_EDGE, clear_tiles=False):
    # The asynchronous menu uploads tiles in ascending X order.
    result = bytearray()
    for line in lines:
        if result:
            result.append(BREAKS["linebreak+0"])
        visual = get_display(shape(line), base_dir="R")
        left = right_edge - sum(font.bitmap(char)[0] for char in visual)
        compact = left < left_edge
        if compact:
            left = right_edge - sum(font.bitmap(char, compact=True)[0] for char in visual)
            if left < left_edge:
                raise UnsupportedText("line exceeds the menu prompt")
        result.extend((2, 0xFE, left) if clear_tiles else (2, left))
        prefix = (2, 0xFF) if compact else (1,)
        for char in visual:
            result.extend((*prefix, font.index(char)))
    result.append(0)
    return result


def encode_menu_at_origin(text, font):
    if not text:
        return b'\0'
    visual = get_display(shape(text), base_dir='R')
    width = sum(font.bitmap(char)[0] for char in visual)
    # Native menu text uploads start at tile 1 (pen 8).
    return encode_menu((text,), font, right_edge=min(216, width + 8),
                       left_edge=8, clear_tiles=True)
