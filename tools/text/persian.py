"""Shape logical Persian dialogue and rasterize the prototype SNES font."""

import re
import unicodedata as ud
from functools import lru_cache

from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont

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
    for i, char in enumerate(text):
        if char == ZWNJ:
            continue
        forms = FORMS.get(char)
        if not forms:
            result.append(char)
            continue
        previous = FORMS.get(text[i - 1], {}) if i else {}
        following = FORMS.get(text[i + 1], {}) if i + 1 < len(text) else {}
        joins_right = "initial" in previous and "final" in forms
        joins_left = "initial" in forms and "final" in following
        form = ("medial" if joins_right else "initial") if joins_left else (
            "final" if joins_right else "isolated"
        )
        result.append(forms.get(form, char))
    return "".join(result)


def glyph_ink(font, char, *, height, baseline, max_width, threshold):
    """Render at 4x resolution before snapping stems and dots to pixels."""
    left, top, right, bottom = font.getbbox(char, anchor="ls")
    above = max(baseline * 4, -top)
    below = max((height - baseline) * 4, bottom)
    canvas = Image.new("L", (max(1, right - left), above + below))
    ImageDraw.Draw(canvas).text((-left, above), char, font=font, fill=255, anchor="ls")
    width = min(max_width, max(2, round(canvas.width / 4)))
    small = Image.new("L", (width, height))
    for start, stop, rows, y in (
        (0, above, baseline, 0), (above, canvas.height, height - baseline, baseline)
    ):
        half = canvas.crop((0, start, canvas.width, stop))
        small.paste(half.resize((width, rows), Image.Resampling.LANCZOS), (0, y))
    return small.point(lambda pixel: 255 if pixel >= threshold else 0)



class PixelFont:
    """RetroFA Dialogue, a variable-width 12-row SNES font."""

    def __init__(self, path, punctuation_path):
        self.font = ImageFont.truetype(str(path), 46, layout_engine=ImageFont.Layout.BASIC)
        self.punctuation = ImageFont.truetype(
            str(punctuation_path), 42, layout_engine=ImageFont.Layout.BASIC
        )
        self.glyphs = {}

    @lru_cache(maxsize=256)
    def bitmap(self, char):
        if char == " ":
            return 3, bytes(24), bytes(24)
        if ud.category(char) in {"Cc", "Cf", "Cs", "Co", "Cn"}:
            raise UnsupportedText(f"unsupported character U+{ord(char):04X}")
        is_arabic_letter = ud.category(char).startswith("L") and "ARABIC" in ud.name(char, "")
        if ud.category(char).startswith("L") and not (is_arabic_letter or char.isascii()):
            raise UnsupportedText(f"unsupported character U+{ord(char):04X}")
        face = self.font if is_arabic_letter else self.punctuation
        ink = glyph_ink(face, char, height=12, baseline=8, max_width=10, threshold=96)
        if not ink.getbbox():
            raise UnsupportedText(f"empty glyph U+{ord(char):04X}")
        style = ud.decomposition(char).split()[:1]
        left_join = style in (["<medial>"], ["<initial>"])
        right_join = style in (["<medial>"], ["<final>"])
        width = ink.width
        if left_join:
            ink.putpixel((0, 7), 255)
        if right_join:
            ink.putpixel((width - 1, 7), 255)
        advance = width if left_join else width + 1
        left_plane, right_plane = bytearray(), bytearray()
        previous = 0
        for y in range(12):
            fill = sum(0x800 >> x for x in range(width) if ink.getpixel((x, y)))
            # The stock text palette uses colour 3 for the face and 1 for shadow.
            shadow = ((fill >> 1) | previous) & (0xFFF << (12 - min(12, advance)))
            previous = fill
            outline = fill | shadow
            left_plane.extend((outline >> 4, fill >> 4))
            right_plane.extend((outline & 15, fill & 15))
        return advance, bytes(left_plane), bytes(right_plane)

    def index(self, char):
        if char not in self.glyphs:
            if len(self.glyphs) == 255:
                raise ValueError("dialogue font exceeds 255 glyphs")
            self.glyphs[char] = len(self.glyphs) + 1
        return self.glyphs[char]

    def tables(self):
        rows, widths, right = bytearray(256 * 24), bytearray(256), bytearray(128 * 24)
        for char, index in self.glyphs.items():
            width, pixels, nibble = self.bitmap(char)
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

    # Validate the whole string before allocating any font indices.
    rows = []
    pen = right_edge
    for line, tag in commands:
        visual = get_display(shape(line), base_dir="R")
        row = []
        for char in reversed(visual):
            if 0xE000 + 0x13 <= ord(char) <= 0xE000 + 0x20:
                pen -= NAME_WIDTH
                row.extend(((ord(char) - 0xE000,), (2, 1)))
            else:
                pen -= font.bitmap(char)[0]
                row.append(char)
            if pen < LEFT_EDGE:
                raise UnsupportedText("line exceeds the dialogue box")
        if tag in BREAKS:
            row.extend(((BREAKS[tag],), (2, right_edge)))
            pen = right_edge
        elif tag:
            delay = int(tag.removeprefix("delay "))
            if delay > 255:
                raise UnsupportedText("delay exceeds one byte")
            row.append((3, delay))
        rows.extend(row)
    data = bytearray((2, right_edge))
    for op in rows:
        data.extend((1, font.index(op)) if isinstance(op, str) else op)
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
        if left < LEFT_EDGE:
            raise UnsupportedText("line exceeds the menu prompt")
        result.extend((2, left))
        for char in visual:
            result.extend((1, font.index(char)))
    result.append(0)
    return result
