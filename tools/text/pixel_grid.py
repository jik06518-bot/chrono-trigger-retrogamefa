"""Fit Persian letter bodies and their marks independently on small tiles."""

import unicodedata as ud

from PIL import Image, ImageDraw

# Three dots point away from the body. Persian yeh takes dots only when
# followed by a joining letter.
DOTS_ABOVE = {"ت": 2, "ث": 3, "خ": 1, "ذ": 1, "ز": 1, "ژ": 3, "ش": 3,
              "ض": 1, "ظ": 1, "غ": 1, "ف": 1, "ق": 2, "ن": 1, "ة": 2}
DOTS_BELOW = {"ب": 1, "پ": 3, "ج": 1, "چ": 3}
SYMBOL_MARKS = {
    "آ": (".##", "##."),
    "أ": (".##", ".#.", "###"),
    "إ": (".##", ".#.", "###"),
    "ؤ": (".##", ".#.", "###"),
    "ئ": (".##", ".#.", "###"),
    "گ": (".##", "##."),
}
ORTHOGONAL = ((-1, 0), (1, 0), (0, -1), (0, 1))
OUTLINE_NEIGHBORS = (*ORTHOGONAL, (-1, -1), (-1, 1), (1, -1), (1, 1))


class MarkLayoutError(ValueError):
    """The source or tile cannot fit a readable mark."""


def joining_edges(char):
    style = ud.decomposition(char).split()[:1]
    return style in (["<medial>"], ["<initial>"]), style in (["<medial>"], ["<final>"])


def mark_for(char):
    base = ud.normalize("NFKC", char)[-1]
    if base in DOTS_ABOVE:
        return DOTS_ABOVE[base], True
    if base in DOTS_BELOW:
        return DOTS_BELOW[base], False
    if base == "ی" and ud.decomposition(char).startswith(("<initial>", "<medial>")):
        return 2, False
    if base in SYMBOL_MARKS:
        return SYMBOL_MARKS[base], base != "إ"
    return None


def components(ink, neighbors=ORTHOGONAL):
    remaining = {(x, y) for y in range(ink.height) for x in range(ink.width)
                 if ink.getpixel((x, y)) >= 120}
    groups = []
    while remaining:
        seed = min(remaining)
        remaining.remove(seed)
        points = [seed]
        for x, y in points:
            for dx, dy in neighbors:
                point = x + dx, y + dy
                if point in remaining:
                    remaining.remove(point)
                    points.append(point)
        groups.append(points)
    return sorted(groups, key=len, reverse=True)


def mark_rows(mark, above, width, height):
    if not isinstance(mark, int):
        return (mark, (".##", "###"))
    if mark == 1:
        return (("##", "##"), ("#",)) if height > 8 else (("#",),)
    if mark == 2:
        return (("##.##", "##.##"), ("#.#",)) if height > 8 else (("#.#",),)
    if width >= 5:
        spread = ("..#..", ".....", "#...#") if height > 8 else ("..#..", "#...#")
    else:
        spread = (".#.", "...", "#.#") if height > 8 else (".#.", "#.#")
    return (spread, (".#.", "#.#")) if above else (spread[::-1], ("#.#", ".#."))


def place_mark(ink, detail, above, anchor_x, anchor_y, baseline):
    body = {(x, y) for y in range(ink.height) for x in range(ink.width)
            if ink.getpixel((x, y))}
    for rows in mark_rows(detail, above, ink.width, ink.height):
        width, height = len(rows[0]), len(rows)
        marks = [(x, y) for y, row in enumerate(rows) for x, pixel in enumerate(row) if pixel == "#"]
        candidate = None
        best = float("inf")
        for y in range(ink.height - height + 1):
            if (above and y + height > baseline - 1) or (not above and y < baseline - 3):
                continue
            for x in range(ink.width - width + 1):
                points = [(x + dx, y + dy) for dx, dy in marks]
                if any(point in body for point in points):
                    continue
                touches = sum(
                    (px + ox, py + oy) in body
                    for px, py in points for ox, oy in ORTHOGONAL
                )
                if touches:
                    continue
                cost = abs(x + (width - 1) / 2 - anchor_x) + 2 * abs(y + (height - 1) / 2 - anchor_y)
                if cost < best:
                    best, candidate = cost, points
        if candidate:
            for point in candidate:
                ink.putpixel(point, 255)
            return True
    return False


def persian_tile(face, char, *, width, height, baseline, joins=(False, False), threshold=98):
    """Draw a connected body and place intact, legible pixel marks."""
    left, top, right, bottom = face.getbbox(char, anchor="ls")
    above, below = max(40, -top), max(24, bottom)
    source = Image.new("L", (max(1, right - left), above + below))
    ImageDraw.Draw(source).text((-left, above), char, font=face, fill=255, anchor="ls")
    mark = mark_for(char)
    if mark:
        # Diagonal pixel steps in Unixel belong to the same body.
        groups = components(source, OUTLINE_NEIGHBORS)
        if len(groups) < 2:
            raise MarkLayoutError(f"{char!r} has no separate outline mark")
        body = max(groups, key=lambda group: (len(group), -min(abs(y - above) for _, y in group)))
        details = [group for group in groups if group is not body]
        points = [point for part in details for point in part]
        x0, x1 = min(x for x, _ in points), max(x for x, _ in points)
        y0, y1 = min(y for _, y in points), max(y for _, y in points)
        anchor_x = (x0 + x1 + 1) * width / (2 * source.width) - 0.5
        center = (y0 + y1 + 1) / 2
        anchor_y = (center * baseline / above if center <= above else
                    baseline + (center - above) * (height - baseline) / below) - 0.5
        source.paste(0, (0, 0, *source.size))
        for point in body:
            source.putpixel(point, 255)
    # Keep one shared baseline when the body needs to make space for a mark.
    for inset in range(3 if mark else 1):
        top_inset = inset if mark and mark[1] else 0
        bottom_inset = inset if mark and not mark[1] else 0
        upper = source.crop((0, 0, source.width, above))
        lower = source.crop((0, above, source.width, source.height))
        ink = Image.new("L", (width, height))
        ink.paste(upper.resize((width, baseline - top_inset), Image.Resampling.BOX), (0, top_inset))
        ink.paste(lower.resize((width, height - baseline - bottom_inset), Image.Resampling.BOX),
                  (0, baseline))
        ink = ink.point(lambda pixel: 255 if pixel >= threshold else 0)
        if any(joins):
            join_row = baseline - 1
            pixels = [x for x in range(width) if ink.getpixel((x, join_row))]
            for index, joins_side in enumerate(joins):
                if joins_side:
                    # Meet the body at the common joining row.
                    start, end = (0, min(pixels, default=width // 2)) if index == 0 else (
                        max(pixels, default=width // 2), width - 1)
                    for x in range(start, end + 1):
                        ink.putpixel((x, join_row), 255)
        if not mark or place_mark(ink, *mark, anchor_x, anchor_y, baseline):
            return ink
    raise MarkLayoutError(f"{char!r} cannot fit its mark in {width}×{height}")
