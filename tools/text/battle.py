"""Generate a battle-only 2bpp font and localized records for the US engine."""
from bidi.algorithm import get_display

from tools.text.keyboard import ALPHABET, DIGITS, menu_tiles
from tools.text.panels import caption
from tools.text.persian import FORMS, encode_menu, shape
from tools.text.small_menus import small_font


def read_tables(path):
    def records(name):
        return [line.split('\t') for line in (path / name).read_text(encoding='utf-8').splitlines()]

    techs = {int(i, 16): (name, desc) for i, name, desc in records('techs.tsv')}
    enemies = {int(i, 16): name for i, name in records('enemies.tsv')}
    if set(techs) != set(range(1, 117)):
        raise ValueError('incomplete technique table')
    return techs, enemies


def visual(text):
    return get_display(shape(text), base_dir='R')


def write(rom, address, data):
    rom[address:address + len(data)] = data


def redirect(rom, address, old, target, bank_offset):
    if (rom[address] != 0xA2 or rom[address + 1:address + 3] != (old & 65535).to_bytes(2, 'little')
            or rom[address + bank_offset - 1:address + bank_offset + 1] != bytes([0xA9, old >> 16])):
        raise ValueError(f'unexpected text table at {address:06X}')
    write(rom, address + 1, (target & 65535).to_bytes(2, 'little'))
    rom[address + bank_offset] = target >> 16


def write_table(rom, start, end, rows):
    cursor = start + 2 * len(rows)
    for i, row in enumerate(rows):
        if cursor + len(row) > end:
            raise ValueError(f'table overflow at {start:06X}')
        write(rom, start + 2*i, (cursor & 65535).to_bytes(2, 'little'))
        write(rom, cursor, row)
        cursor += len(row)


def battle_assets(rom, font, items, techs, enemies, defaults):
    # Redirect the existing $1000-byte DMA. Preserve icon, border, timer
    # and message tiles including the two live strips $00-1F and $30-4F.
    sheet = bytearray(rom[0x3F8C60:0x3F9C60])
    letter, _ = small_font(font)
    slots = iter([*range(0x80, 0xEF), *range(0xF0, 0xFF), *range(0x50, 0x5B),
                  *range(0x20, 0x2D), 0x71, 0x72])
    tiles = {}

    def set_tile(index, tile):
        data = bytearray(tile[:16])
        # Native dark drop shadow uses palette entry 2.
        for y in range(1, 8):
            data[2*y + 1] |= data[2*y - 2] >> 1
        write(sheet, index * 16, data)

    def code(tile):
        key = bytes(tile[:16])
        if not any(key):
            return 0xFF
        if key not in tiles:
            index = next(slots, None)
            if index is None:
                raise ValueError('battle font exceeds available slots')
            tiles[key] = index
            set_tile(index, tile)
        return tiles[key]

    for i, digit in enumerate(DIGITS):
        set_tile(0x73 + i, letter(digit))

    def cells(text, width):
        data = bytes(0xFF if c == ' ' else 0x73 + DIGITS.index(c) if c in DIGITS
                     else code(letter(c)) for c in visual(text))
        if len(data) > width or any(c < 0x73 for c in data):
            raise ValueError(f'battle record does not fit: {text}')
        return data.rjust(width, b'\xFF')

    # Readers use the native 11-byte stride. None of the gameplay tables
    # or the stock dialog and save-name encodings are modified.
    occupied = {i for i in range(252) if rom[0xC6500+11*i:0xC650B+11*i].strip(b'\xef\xff\0')}
    if occupied != enemies.keys():
        raise ValueError('enemy coverage mismatch')
    for i, text in enemies.items():
        write(rom, 0x5B6500 + 11*i, cells(text, 11))
    for i, (name, _) in techs.items():
        write(rom, 0x5B15C4 + 11*i, cells(name, 11))
    for i, text in items.items():
        write(rom, 0x5B0B5E + 11*i, cells(text, 11))
    # The right-hand label in the item list is four immediate operands,
    # independent of the command window and of the inventory records.
    for i, tile in enumerate(cells('آیتم', 4)):
        at = 0x10A5F + i * 10
        if rom[at:at+2] != bytes([0xA9, (0xA8, 0xCD, 0xBE, 0xC6)[i]]):
            raise ValueError('unexpected battle item label')
        rom[at+1] = tile
    # The original minus glyph at $EB now contains a letter. Reuse
    # the standard numeric separator for all three cost columns.
    for at in (0xCFAA4, 0xCFAB6, 0xCFAC8):
        if rom[at] != 0xEB:
            raise ValueError('unexpected mana separator')
        rom[at] = 0x5F
    for i, text in enumerate(('مهارت دو نفره', 'مهارت سه نفره')):
        write(rom, 0xCFB4B + 18*i, b'\x5b' + cells(text, 16) + b'\x5c')
    # The two status labels share the second tile. Use a heart and a
    # mana diamond, with their common half left blank.
    for slot, mask in ((0x64, '006cfe7c38100000'), (0x65, '0010386c38100000'), (0x66, '00'*8)):
        set_tile(slot, b''.join(bytes([row, row]) for row in bytes.fromhex(mask)))

    for i, (_, name) in enumerate(defaults[:7]):
        write(rom, 0x5BA000 + i*5, cells(name, 5))
    for c in ALPHABET:
        for form in FORMS.get(c, {'isolated': c}).values():
            index = font.index(form)
            rom[0x5BA100 + index] = 0x73 + DIGITS.index(c) if c in DIGITS else code(letter(form))
    rom[0x5BA100 + font.index(' ')] = 0xFF
    # Commands own two rows of four cells. Equipment icons and old H/M/P
    # are unused by the localized battle list, and the two old kana marks
    # are never emitted by the generated name tables.
    for address, labels in ((0xCFA41, ('حمله', 'فن', 'آیتم')),
                            (0xCFA6B, ('حمله', 'تیم', 'آیتم'))):
        for i, label in enumerate(labels):
            strip = menu_tiles(caption(font, label, 32), 4)
            for row in range(2):
                start = row * 128
                tiles_row = bytes(code(strip[j:j+32]) for j in range(start, start+128, 32))
                write(rom, address + 14*i + 7*row + 2, tiles_row)
    write(rom, 0x5B8C60, sheet)

    descriptions = [''] + [techs[i][1] for i in range(1, 117)]
    descriptions.extend(('فرار ممکن نیست', 'مهارت یک نفره', 'مهارت دو نفره', 'مهارت سه نفره'))
    # High IDs refer directly to the translated consumable descriptions
    # in the same bank. Reserve pointer space before writing tech text.
    descriptions.extend([''] * (0xD0 - len(descriptions)))
    write_table(rom, 0x5F8000, 0x5FB000,
                [encode_menu((s,), font, 132 if i >= 0x76 else 216, left_edge=8, clear_tiles=True) if s else b'\0'
                 for i, s in enumerate(descriptions)])
    for item in range(0xBD, 0xD0):
        pos = 0x5F3800 + item*2
        write(rom, 0x5F8000 + item*2, rom[pos:pos+2])
    redirect(rom, 0x02BE63, 0xCC3A09, 0x5F8000, 7)
    redirect(rom, 0x0D0322, 0xCC3A09, 0x5F8000, 8)
    return len(tiles)


def battle_messages(rom, font, path, techs, enemies):
    from tools.text.persian import encode_dialogue, UnsupportedText
    phrases = {int(i, 16): s for i, s in
               (line.split('\t') for line in path.read_text(encoding='utf-8').splitlines())}
    original = 0xCCBC9
    populated = {i for i in range(227)
                 if rom[0xC0000 + int.from_bytes(rom[original+2*i:original+2*i+2], 'little')]}
    if populated != phrases.keys():
        raise ValueError(f'battle messages mismatch: {populated ^ phrases.keys()}')
    rows = []
    for i in range(227):
        text = phrases.get(i)
        try:
            rows.append(encode_dialogue(text, font) if text else b'\0')
        except UnsupportedText as error:
            raise ValueError(f'message {i:02X}: {text}') from error
    write_table(rom, 0x5A0000, 0x5A5000, rows)
    redirect(rom, 0xD0298, 0xCCCBC9, 0x5A0000, 8)

    # $12 consumes a selector byte, then one ID from the battle argument
    # stream. Store compact, RTL wide glyphs for each possible selection.
    for start, names, budget in ((0x5A6000, {i: t[0] for i, t in techs.items()}, 95),
                                 (0x5A8000, enemies, 90)):
        for i in range(256):
            letters = visual(names.get(i, '؟'))[::-1]
            if sum(font.bitmap(c, compact=True)[0] for c in letters) > budget:
                raise ValueError(f'entity exceeds battle banner: {names[i]}')
            data = bytes([len(letters)]) + b''.join(bytes([2, font.index(c)]) for c in letters)
            write(rom, start + i * 32, data)

    # Preserve the order of native parameters. $11 takes the party member,
    # $0F the reward, $1F the item, $0E the current and maximum HP.
    actor, tech, enemy = b'\x11\x02\x01', b'\x12\0', b'\x12\x01'
    reward = b'\x0f'
    def banner(*parts):
        data = bytearray((2, 231))
        width = 0
        for part in parts:
            if isinstance(part, bytes):
                width += {actor: 55, tech: 95, enemy: 90, reward: 96, b'\x1f': 100, b'\x0e': 55}[part]
                data.extend(part)
            else:
                for c in reversed(visual(part)):
                    data.extend((2, 255, font.index(c)))
                    width += font.bitmap(c, compact=True)[0]
        if width > 219:
            raise ValueError(f'battle banner too wide: {parts}, {width}')
        return data + b'\0'

    notices = [
        banner(reward, ' تجربه گرفتی!'), banner(reward, ' امتیاز مهارت گرفتی!'),
        banner(reward, ' زر پیدا کردی!'), banner('یک ', b'\x1f', ' گرفتی!'),
        banner('سطح ', actor, ' بالا رفت!'), banner(actor, ' آموخت: ', tech),
        banner('فن دو نفره: ', tech), banner('فن سه نفره: ', tech),
        banner('فرار کردی!'), banner(actor, ' بلند شد!'), banner('چیزی نیست!'),
        banner(enemy, ' ', b'\x0e', ' از ', b'\x0e'), banner(enemy),
        banner('نیتت مهم بود...'),
    ]
    write_table(rom, 0x5A5000, 0x5A6000, notices)
    redirect(rom, 0xD01B6, 0xCEEF11, 0x5A5000, 7)
    redirect(rom, 0xD02F0, 0xCEEF11, 0x5A5000, 10)
    return len(phrases), len(notices)
