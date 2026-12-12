"""Redirect the inventory and shop description table to verified Persian strings."""

from tools.text.persian import UnsupportedText, encode_menu
from tools.text.small_menus import ITEM_COUNT


def install_item_descriptions(rom, font, names, translations):
    phrases = {int(key, 16): value for key, value in
               (line.split('\t', 1) for line in translations.read_text(encoding='utf-8').splitlines())}
    original = 0x0C2EB1
    pointers = [int.from_bytes(rom[i:i + 2], 'little')
                for i in range(original, original + 2 * ITEM_COUNT, 2)]
    populated = {pointer for pointer in pointers if rom[0x0C0000 + pointer]}
    if populated != phrases.keys():
        raise ValueError(f'item description coverage mismatch: {populated ^ phrases.keys()}')
    start = 0x5F3800
    cursor = start + 2 * ITEM_COUNT
    moved = {}
    translated_pointers = bytearray()
    for item, pointer in enumerate(pointers):
        phrase = phrases.get(pointer, '')
        name = names.get(item, '')
        if phrase and name:
            try:
                # The selection panel can show a readable name above the
                # native 8-pixel equipment and inventory rows.
                data = encode_menu((f'{name}: {phrase}',), font, right_edge=216,
                                   left_edge=8, clear_tiles=True)
            except UnsupportedText:
                data = encode_menu((phrase,), font, right_edge=216, left_edge=8, clear_tiles=True)
        else:
            data = (encode_menu((phrase or name,), font, right_edge=216, left_edge=8, clear_tiles=True)
                    if phrase or name else b'\0')
        data = bytes(data)
        if data not in moved:
            moved[data] = (cursor & 0xFFFF).to_bytes(2, 'little')
            rom[cursor:cursor + len(data)] = data
            cursor += len(data)
        translated_pointers.extend(moved[data])
    if cursor > 0x5F8000:
        raise ValueError('item description table overflows its ROM allocation')
    rom[start:start + 2 * ITEM_COUNT] = translated_pointers
    instruction = 0x02F317
    if rom[instruction:instruction + 8] != bytes.fromhex('A2B12E8E0D02A9CC'):
        raise ValueError('unexpected inventory description pointer')
    rom[instruction + 1:instruction + 3] = (start & 0xFFFF).to_bytes(2, 'little')
    rom[instruction + 7] = start >> 16
    return len(phrases)
