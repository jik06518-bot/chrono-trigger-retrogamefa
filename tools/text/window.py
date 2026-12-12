"""Generate the shared dialog and menu skin in native SNES tile format."""

WINDOW_TILES = 0x3F9E10
WINDOW_PALETTE = 0x3FB210
TEXT_PALETTES = (0x007110, 0x007117, 0x3F9C7C, 0x3F9C7E)
PALETTE = (
    (14, 14, 15), (22, 27, 29), (10, 18, 22), (6, 12, 16),
    (4, 8, 13), (4, 7, 12), (3, 7, 12), (1, 3, 6),
)

# Four frame rows, followed by two rows of seamless body tiles.
TILE_COORDS = (
    (0, 0), (1, 0), (2, 0), (3, 0),
    (0, 1), (3, 1), (0, 2), (3, 2),
    (0, 3), (1, 3), (2, 3), (3, 3),
    *((x, y) for y in range(1, 3) for x in range(4)),
)


def rgb555(red, green, blue):
    return (red | green << 5 | blue << 10).to_bytes(2, "little")


def window_pixel(x, y, tile_x, tile_y, framed):
    if framed:
        horizontal = {0: x, 3: 7 - x}.get(tile_x, 8)
        vertical = {0: y, 3: 7 - y}.get(tile_y, 8)
        distance = min(horizontal, vertical)
        if horizontal + vertical <= 3:
            return 7 if horizontal + vertical < 3 else 3
        if distance < 4:
            return (7, 1, 2, 3)[distance]
    # Sparse grain keeps the native vertical fade without a checkerboard
    # under the dots and joins of small text.
    grain = ((x + tile_x * 8) * 73 ^ (y + tile_y * 8) * 137) % 31
    return 6 if grain == 0 else 5 if grain < 6 else 4


def window_assets():
    tiles = bytearray()
    for index, (tile_x, tile_y) in enumerate(TILE_COORDS):
        tile = bytearray(32)
        for y in range(8):
            for x in range(8):
                colour = window_pixel(x, y, tile_x, tile_y, framed=index < 12)
                for plane in range(4):
                    if colour & (1 << plane):
                        tile[2 * y + plane % 2 + 16 * (plane // 2)] |= 0x80 >> x
        tiles.extend(tile)
    return bytes(tiles), b"".join(rgb555(*colour) for colour in PALETTE)


def install_window(rom):
    # The caller has already checked the base ROM hash. Style index zero is
    # shared by the field and menus. Indices 1–7 retain their stock graphics.
    tiles, palette = window_assets()
    rom[WINDOW_TILES:WINDOW_TILES + len(tiles)] = tiles
    rom[WINDOW_PALETTE:WINDOW_PALETTE + len(palette)] = palette
    for address, expected, colour in zip(
        TEXT_PALETTES, (0x18C6, 0x739C) * 2, ((15, 17, 20), (30, 31, 31)) * 2,
    ):
        if rom[address:address + 2] != expected.to_bytes(2, "little"):
            raise ValueError(f"unexpected text palette at {address:06X}")
        rom[address:address + 2] = rgb555(*colour)
    return tiles, palette
