"""Compare the original and applied USA event programs, including choice branches."""

import argparse
from pathlib import Path

from ctevent import get_loc_event_ptr, Event
from ctdecompress import decompress
from eventcommand import EventCommand

from tools.patching.build_prototype import commands, load_translation
from tools.verify_rom import read_rom, verify


def audit_event(base, patched, original, relocated, rows):
    # Work with the raw command stream before JOT normalizes string IDs.
    raw = decompress(base, original)
    event = Event()
    event.num_objects, event.data = raw[0], raw[1:]
    result = decompress(patched, relocated)
    if len(result) != len(raw):
        raise ValueError(f'event size changed at {original:06X}')
    indices = {index: n for n, index in enumerate(sorted(rows))}
    referenced, choices, tables = set(), set(), set()
    for pos, cmd in commands(event):
        operand = pos + 2  # object count byte, opcode, then first operand
        if cmd.command == 0xB8:
            table = int.from_bytes(result[operand:operand+3], 'little')
            if not 0x420000 <= table < relocated:
                raise ValueError(f'invalid text pointer at {original:06X}')
            tables.add(table)
            raw[operand:operand+3] = result[operand:operand+3]
        elif cmd.command in EventCommand.str_commands:
            index = cmd.args[0]
            raw[operand] = indices[index]
            referenced.add(index)
            if cmd.command in (0xC0, 0xC3, 0xC4):
                choices.add(index)
    if len(tables) != 1 or referenced != rows.keys() or raw != result:
        raise ValueError(f'unexpected event or choice change at {original:06X}')
    return len(choices)


def audit(base, patched, translations):
    if len(patched) != 0x600000 or base[0x360000:0x361C00] != patched[0x360000:0x361C00]:
        raise ValueError('unexpected ROM size or changes to location records')
    locations = {}
    for location in range(512):
        old = get_loc_event_ptr(base, location)
        new = get_loc_event_ptr(patched, location)
        if locations.setdefault(old, new) != new:
            raise ValueError(f'inconsistent event alias at location {location:03X}')
    moved = {k for k, v in locations.items() if k != v}
    if moved != translations.keys():
        raise ValueError('relocated event set differs from translation IDs')
    choices = 0
    for old in moved:
        new = locations[old]
        if not 0x420000 <= new < 0x5A0000:
            raise ValueError(f'bad destination for event {old:06X}')
        choices += audit_event(base, patched, old, new, translations[old])
    print(f'512 locations, {len(locations)} unique event pointers, '
          f'{len(moved)} relocated programs, {choices} distinct choice strings checked')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rom', type=Path, required=True)
    parser.add_argument('--patched', type=Path, required=True)
    parser.add_argument('--translation', type=Path, required=True)
    args = parser.parse_args()
    verify(args.rom)
    audit(read_rom(args.rom), args.patched.read_bytes(), load_translation(args.translation))
