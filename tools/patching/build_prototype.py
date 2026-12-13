"""Build the Stage A Persian dialogue prototype against the verified USA ROM."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from ctevent import Event, get_loc_event_ptr
from ctdecompress import compress, decompress
from ctstrings import CTString
from eventcommand import get_command
from byteops import to_file_ptr

from tools.verify_rom import read_rom, verify
from tools.patching.bps import encode
from tools.text.persian import PixelFont, UnsupportedText, encode_dialogue, encode_menu

from tools.text.interface import install_interface, CHAPTERS, install_years, menu_details
from tools.text.battle import read_tables, battle_assets, battle_messages
from tools.text.events import controls_match, event_text, install_variables
from tools.text.keyboard import (
    ALPHABET, FIRST_CODE, battle_choice_assets, battle_title_assets, keyboard_assets,
    keyboard_guide_assets,
)
from tools.text.element_badges import install_element_badges, menu_shortcut_icons
from tools.text.item_descriptions import install_item_descriptions
from tools.text.window import install_window
from tools.text.panels import tab_captions, panel_icons
from tools.text.scene_labels import install_scene_labels
from tools.text.small_menus import BADGES_OFFSET, SHORTCUT_OFFSET, menu_assets, menu_tile_layout
from tools.text.settings import install_settings

ROOT = Path(__file__).resolve().parents[2]
EVENT_TABLE = 0x3CF9F0
EVENT_ID = re.compile(r"EV-([0-9A-F]{6})-([0-9A-F]{2})")
DEFAULT_NAMES = (
    ("Crono", "کرونو"), ("Marle", "نادیا"), ("Lucca", "لوسیا"),
    ("Robo", "روبو"), ("Frog", "گلن"), ("Ayla", "آیلا"),
    ("Magus", "مجوس"), ("Epoch", "اپوک"), ("Nadia", "نادیا"),
)


def word(value, size=2):
    return value.to_bytes(size, "little")


def commands(event):
    pos = event.get_object_start(0)
    while pos < len(event.data):
        cmd = get_command(event.data, pos)
        yield pos, cmd
        pos += len(cmd)


def raw_string(rom, table, index):
    table_offset = to_file_ptr(table)
    start = table_offset & ~0xFFFF
    offset = table_offset + 2 * index
    pos = start + int.from_bytes(rom[offset:offset + 2], "little")
    body = bytearray()
    while pos < start + 0x10000:
        char = rom[pos]
        body.append(char)
        pos += 1
        if char == 0:
            return body
        if char == 3:
            # $03 $00 closes timed field text (C0:2096). Its zero
            # operand is also the worksheet's last byte.
            if rom[pos] == 0:
                body.append(0)
                return body
            body.extend(rom[pos:pos + 1])
            pos += 1
        elif char in (1, 2):
            raise UnsupportedText("original wide glyph in relocated table")
    raise UnsupportedText("unterminated original string")


class Expansion:
    def __init__(self, rom):
        self.rom = rom
        self.cursor = 0x420000

    def allocate(self, size):
        if not 0 < size <= 0x10000:
            raise ValueError(f"invalid bank allocation size: {size}")
        if (self.cursor & 0xFFFF) + size > 0x10000:
            self.cursor = (self.cursor + 0xFFFF) & ~0xFFFF
        address = self.cursor
        self.cursor += size
        if self.cursor > 0x5A0000:
            raise ValueError("prototype expansion is full")
        return address

    def put(self, data):
        start = self.allocate(len(data))
        self.rom[start:start + len(data)] = data
        return start


def load_translation(path):
    doc = json.loads(path.read_text(encoding="utf-8-sig"))
    grouped = defaultdict(dict)
    for row in doc["entries"]:
        match = EVENT_ID.fullmatch(row["id"])
        if not match:
            raise ValueError(f"invalid dialogue ID: {row['id']}")
        event, index = (int(value, 16) for value in match.groups())
        if index in grouped[event]:
            raise ValueError(f"duplicate dialogue ID: {row['id']}")
        grouped[event][index] = row
    return grouped


def insert_event(base, expanded, address, rows, font, skipped, validated, compact_entries):
    event = Event.from_rom(base, address)
    indices = event.orig_str_indices
    opcodes = list(commands(event))
    tables = {cmd.args[0] for _, cmd in opcodes if cmd.command == 0xB8}
    if tables != {event.orig_str_index}:
        skipped["event uses multiple string tables"] += len(rows)
        return None
    if not rows.keys() <= set(indices):
        raise ValueError(f"unknown index in event {address:06X}")
    # C0 carries custom positioning. C3/C4 keep the stock choice cursor.
    special = {indices[cmd.args[0]]: cmd.args[1] for _, cmd in opcodes if cmd.command in (0xC0, 0xC3, 0xC4)}
    try:
        strings = [raw_string(base, event.orig_str_index, index) for index in indices]
    except UnsupportedText as error:
        skipped[str(error)] += len(rows)
        return None
    inserted = []
    for new_index, index in enumerate(indices):
        if index not in rows:
            continue
        row = rows[index]
        # Check against the same source representation used for the delivered worksheet.
        source = CTString(event.strings[new_index]).to_ascii().removesuffix("{null}")
        if source != row["en"]:
            raise ValueError(f"source mismatch: {row['id']}")
        validated.append(row["id"])
        try:
            full_source = CTString(strings[new_index]).to_ascii().removesuffix("{null}")
            if full_source != source:
                raise UnsupportedText("worksheet source ends before original terminator")
            if not row["fa"].strip():
                raise UnsupportedText("empty translation")
            if not controls_match(source, row["fa"]):
                raise UnsupportedText("control sequence differs from source")
            text = event_text(row["fa"], font, index in special)
            encoded = encode_dialogue(text, font, choice=special.get(index))
            strings[new_index] = encoded
            if b"\x02\xff" in encoded:
                compact_entries.append(row["id"])
            inserted.append(row["id"])
        except UnsupportedText as error:
            skipped[str(error)] += 1
    if not inserted:
        return None
    pointer_bytes = 2 * len(strings)
    string_table = expanded.allocate(pointer_bytes + sum(map(len, strings)))
    next_string = string_table + pointer_bytes
    table = bytearray()
    for payload in strings:
        table.extend(word(next_string & 0xFFFF))
        next_string += len(payload)
    expanded.rom[string_table:next_string] = table + b"".join(strings)
    for pos, cmd in opcodes:
        if cmd.command == 0xB8:
            event.data[pos + 1:pos + 4] = word(string_table, 3)
    raw = event.get_bytearray()
    packed = compress(raw)
    if decompress(packed, 0) != raw:
        raise ValueError(f"event compression failed to round-trip: {address:06X}")
    return expanded.put(packed), inserted


def insert_menu_prompts(expanded, font):
    rom = expanded.rom
    offsets = (0x02E4D2, 0x02E5F0, 0x02CA84, 0x02E854)
    expected = bytes.fromhex("A23BCF8E0D02A9FF8D0F02")
    prompts = [
        ("افزودن با A، حذف با B", "تأیید نام با استارت"),
        ("دشمن حمله می‌کند،", "حتی اگر آماده نباشی!"),
        ("با حوصله آیتم بردار.", "با برنامه بجنگ."),
    ]
    strings = [encode_menu(lines, font, right_edge=181, clear_tiles=True) for lines in prompts]
    for lines in (("کدام", "ذخیره؟"), ("جای", "چه کسی؟"), ("ممکن", "نیست!"), ("برای",)):
        strings.append(encode_menu(lines, font, 63, left_edge=8))
    table_size = 2 * len(strings)
    table = 0x5F0000
    start = table + table_size
    pointers = bytearray()
    for payload in strings:
        pointers.extend(word(start & 0xFFFF))
        rom[start:start + len(payload)] = payload
        start += len(payload)
    rom[table:table + table_size] = pointers
    for address in offsets:
        if rom[address:address + len(expected)] != expected:
            raise ValueError(f"unexpected menu prompt pointer: {address:06X}")
        rom[address + 1:address + 3] = word(table & 0xFFFF)
        rom[address + 7] = table >> 16


def insert_default_names(rom):
    table = bytearray()
    position = 0x3B00
    for index, (original, localized) in enumerate(DEFAULT_NAMES):
        if not 1 <= len(localized) <= 5:
            raise ValueError(f"default name cannot fit the naming screen: {localized}")
        payload = bytes(FIRST_CODE + ALPHABET.index(char) for char in localized).ljust(6, b"\0")
        source = CTString.from_str(original)
        pointer = 0x6146 if original == "Nadia" else 0x2C23 + 6 * index
        table.extend(word(pointer) + word(position) + bytes((len(localized), len(source))))
        table.extend(source.ljust(6, b"\0"))
        rom[0x410000 + position:0x410000 + position + len(payload)] = payload
        position += len(payload)
    rom[0x413A00:0x413A00 + len(table)] = table


def fix_header(rom):
    rom[0xFFD5] = 0x35
    rom[0xFFD7] = 0x0D
    rom[0xFFDC:0xFFE0] = b"\xff\xff\0\0"
    rom[0x408000:0x410000] = rom[0x8000:0x10000]
    checksum = (sum(rom[:0x400000]) + 2 * sum(rom[0x400000:])) & 0xFFFF
    encoded = word(checksum ^ 0xFFFF) + word(checksum)
    for offset in (0xFFDC, 0x40FFDC):
        rom[offset:offset + 4] = encoded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", type=Path, required=True)
    parser.add_argument("--translation", type=Path, required=True)
    parser.add_argument("--font", type=Path, required=True)
    parser.add_argument("--dialogue-font", type=Path, required=True)
    parser.add_argument("--arad", type=Path, required=True)
    parser.add_argument("--rooyin", type=Path, required=True)
    parser.add_argument("--unixel", type=Path, required=True)
    parser.add_argument("--samim", type=Path, required=True)
    parser.add_argument("--asar", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--location", type=lambda s: int(s, 16), action="append",
                        help="restrict prototype to hexadecimal map IDs")
    args = parser.parse_args()
    verify(args.rom)
    base = read_rom(args.rom)
    grouped = load_translation(args.translation)
    rom = bytearray(base + bytes(0x200000))
    expanded = Expansion(rom)
    font = PixelFont(args.dialogue_font, args.font, args.arad)
    index_by_event = defaultdict(set)
    locations = args.location if args.location else range(0x200)
    for location in locations:
        address = get_loc_event_ptr(base, location)
        index = int.from_bytes(base[0x360008 + location * 14:0x36000A + location * 14], "little")
        index_by_event[address].add(index)
    # A pointer alias outside a restricted selection must still use its own table entry.
    skipped, inserted, validated, compact_entries = Counter(), [], [], []
    selected = 0
    for address, rows in grouped.items():
        if address not in index_by_event:
            continue
        selected += len(rows)
        result = insert_event(
            base, expanded, address, rows, font, skipped, validated, compact_entries
        )
        if result is None:
            continue
        new_address, ids = result
        inserted.extend(ids)
        for index in index_by_event[address]:
            pos = EVENT_TABLE + 3 * index
            rom[pos:pos + 3] = word(new_address, 3)
    if not inserted:
        raise ValueError("no text was inserted")
    if len(inserted) + sum(skipped.values()) != selected:
        raise ValueError("prototype coverage counts do not reconcile")

    insert_menu_prompts(expanded, font)
    map_labels = install_scene_labels(rom, font)
    install_settings(rom, font)
    install_interface(rom, font)
    install_years(rom, compress, decompress)
    rom[0x5C2C00:0x5C2DC0] = menu_details()
    ui_path = ROOT / "localization/ui"
    item_names = {int(key, 16): value for key, value in
                  (line.split("\t", 1) for line in
                   (ui_path / "item-names.tsv").read_text(encoding="utf-8").splitlines())}
    item_descriptions = install_item_descriptions(
        rom, font, item_names, ui_path / "item-descriptions.tsv"
    )
    insert_default_names(rom)
    install_variables(rom, font, item_names)
    window_tiles, window_palette = install_window(rom)
    keyboard, name_forms, grid, preview_tiles, wide_keyboard = keyboard_assets(args.rooyin, font)
    techs, enemies = read_tables(ui_path)
    battle_tiles = battle_assets(rom, font, item_names, techs, enemies, DEFAULT_NAMES)
    messages, notices = battle_messages(rom, font, ui_path / "battle-messages.tsv", techs, enemies)
    pixels, widths, right = font.tables()
    compact_pixels, compact_widths, compact_right = font.tables(compact=True)
    rom[0x5E0000:0x5E2000] = pixels
    rom[0x5E2000:0x5E4000] = right
    rom[0x5E4000:0x5E4100] = widths
    rom[0x5E5000:0x5E7000] = compact_pixels
    rom[0x5E7000:0x5E9000] = compact_right
    rom[0x5E9000:0x5E9100] = compact_widths
    rom[0x415000:0x415000 + len(keyboard)] = keyboard
    rom[0x41C000:0x41C000 + len(wide_keyboard)] = wide_keyboard
    rom[0x417000:0x419000] = preview_tiles[:0x2000]
    rom[0x41E000:0x420000] = preview_tiles[0x2000:]
    rom[0x415600:0x415600 + len(name_forms)] = name_forms
    rom[0x4157F0] = font.glyphs[" "]
    rom[0x3FC9AC:0x3FC9AC + len(grid)] = grid
    choices = battle_choice_assets(font)
    ui_tiles, ui_overrides, ui_names = menu_assets(rom, font, item_names, DEFAULT_NAMES, techs)
    rom[0x5C0000:0x5C0000 + len(ui_tiles)] = ui_tiles
    rom[0x5C2000:0x5C2000 + len(ui_names)] = ui_names
    transfers, tile_slots = menu_tile_layout()
    rom[0x5C2100:0x5C2100 + len(transfers)] = transfers
    rom[0x5C2200:0x5C2200 + len(tile_slots)] = tile_slots
    badges = install_element_badges(rom, args.dialogue_font)
    rom[0x5C0000 + BADGES_OFFSET:0x5C0000 + BADGES_OFFSET + len(badges)] = badges
    shortcuts = menu_shortcut_icons()
    rom[0x5C0000 + SHORTCUT_OFFSET:0x5C0000 + SHORTCUT_OFFSET + len(shortcuts)] = shortcuts
    captions, sprites = tab_captions(font)
    rom[0x5C3600:0x5C3E00] = captions
    rom[0x5C3E00:0x5C3E48] = sprites
    rom[0x5C3F00:0x5C4100] = panel_icons(font)
    rom[0x5D0000:0x5E0000] = ui_overrides
    rom[0x416800:0x416800 + len(choices)] = choices
    guide = keyboard_guide_assets(font)
    rom[0x5C4600:0x5C4600 + len(guide)] = guide
    title = battle_title_assets(args.unixel, font.vazir_metrics)
    rom[0x416000:0x416000 + len(title)] = title
    if rom[0x02FC61:0x02FC68] != bytes.fromhex("001800367E0006"):
        raise ValueError("unexpected title graphics DMA record")
    rom[0x02FC63:0x02FC66] = word(0x416000, 3)
    fix_header(rom)
    args.output.mkdir(parents=True, exist_ok=True)
    output_rom = args.output / "chrono-trigger-fa-test.sfc"
    output_patch = args.output / "chrono-trigger-fa-prototype.bps"
    output_report = args.output / "coverage.json"
    font_files = {
        "retrofa-dialogue.2bpp": pixels,
        "retrofa-dialogue-widths.bin": widths,
        "retrofa-dialogue-right.2bpp": right,
        "retrofa-dialogue-compact.2bpp": compact_pixels,
        "retrofa-dialogue-compact-widths.bin": compact_widths,
        "retrofa-dialogue-compact-right.2bpp": compact_right,
        "retrofa-keyboard.4bpp": keyboard,
        "retrofa-naming-grid.4bpp": wide_keyboard,
        "retrofa-name-preview.4bpp": preview_tiles,
        "retrofa-mode-labels.4bpp": choices,
        "retrofa-mode-title.4bpp": title,
        "retrofa-element-badges.4bpp": badges,
        "retrofa-menu-shortcuts.4bpp": shortcuts,
        "retrofa-keyboard-guide.4bpp": guide,
        "retrofa-window.4bpp": window_tiles,
        "retrofa-window-palette.bin": window_palette,
        "retrofa-dialogue-map.json": (
            json.dumps(font.glyphs, ensure_ascii=False, indent=2) + "\n"
        ).encode("utf-8"),
    }
    outputs = (output_rom, output_patch, output_report,
               *(args.output / name for name in font_files))
    if any(path.exists() for path in outputs):
        raise FileExistsError("select a new prototype output directory")
    with TemporaryDirectory(dir=args.output) as temporary:
        working_rom = Path(temporary) / output_rom.name
        working_rom.write_bytes(rom)
        subprocess.run(
            [str(args.asar.resolve()), "--no-title-check", "--fix-checksum=off",
             str(ROOT / "asm/rtl/dialogue.asm"), str(working_rom)], check=True,
        )
        target = bytearray(working_rom.read_bytes())
    fix_header(target)
    patch = encode(base, target)
    output_rom.write_bytes(target)
    output_patch.write_bytes(patch)
    for name, data in font_files.items():
        (args.output / name).write_bytes(data)
    report = {
        "selected": selected, "source_validated": len(validated),
        "inserted": len(inserted), "skipped": dict(skipped),
        "chapters": len(CHAPTERS), "map_labels": map_labels, "techs": len(techs), "enemies": len(enemies),
        "battle_tiles": battle_tiles, "battle_messages": messages, "battle_notices": notices,
        "menu_item_names": len(item_names),
        "menu_item_descriptions": item_descriptions,
        "inserted_ids": inserted, "glyphs": len(font.glyphs),
        "entries_with_compact_lines": len(compact_entries),
        "compact_entry_ids": compact_entries,
        "expansion_end": f"{expanded.cursor:06X}",
        "target_sha256": sha256(target).hexdigest(),
        "bps_sha256": sha256(patch).hexdigest(),
    }
    output_report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print({key: value for key, value in report.items() if key not in {"inserted_ids", "compact_entry_ids"}})


if __name__ == "__main__":
    main()
