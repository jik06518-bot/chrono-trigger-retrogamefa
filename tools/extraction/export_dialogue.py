"""Export a translator's worksheet from the verified US ROM."""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from ctevent import Event, get_loc_event_ptr
from ctstrings import CTString

ROM_SHA256 = "06d1c2b06b716052c5596aaa0c2e5632a027fee1a9a28439e509f813c30829a9"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.rom.suffix.lower() == ".zip":
        with ZipFile(args.rom) as archive:
            entries = [entry for entry in archive.infolist()
                       if entry.filename.lower().endswith((".sfc", ".smc"))
                       and entry.file_size in (0x400000, 0x400200)]
            if len(entries) != 1:
                parser.error("Expected exactly one 4 MiB SNES ROM in the ZIP")
            rom = archive.read(entries[0])
    else:
        rom = args.rom.read_bytes()
    if len(rom) == 0x400200:
        rom = rom[512:]
    if sha256(rom).hexdigest() != ROM_SHA256:
        parser.error("ROM SHA-256 does not match the project's US base")

    locations = defaultdict(list)
    for location in range(0x200):
        locations[get_loc_event_ptr(rom, location)].append(location)

    count = 0
    unresolved = []
    with args.output.open("x", encoding="utf-8", newline="\n") as output:
        output.write(
            "کنار FA: ترجمه را بنویسید. شناسه‌ها و کدهای میان { } را حفظ کنید.\n"
            "EN متن اصلی است. LOC شناسهٔ محل در ROM است. ترتیب فایل بر اساس محل است.\n"
            "ترجمه را به ترتیب عادی فارسی بنویسید و برای سطر یا صفحهٔ تازه از کد متن اصلی استفاده کنید.\n"
        )
        for pointer, ids in locations.items():
            try:
                event = Event.from_rom(rom, pointer)
            except SystemExit as exc:
                unresolved.append((pointer, ids, str(exc)))
                continue
            for index, raw in zip(event.orig_str_indices, event.strings, strict=True):
                try:
                    source = CTString(raw).to_ascii().removesuffix("{null}")
                except (SystemExit, IndexError) as exc:
                    unresolved.append((pointer, ids, f"string {index:02X}: {exc}"))
                    continue
                count += 1
                locs = ",".join(f"{location:03X}" for location in ids)
                output.write(f"\n[EV-{pointer:06X}-{index:02X}] LOC {locs}\nEN: {source}\nFA: \n")

    print(f"{count} entries, {len(unresolved)} unresolved")
    for pointer, ids, error in unresolved:
        print(f"{pointer:06X} LOC {','.join(f'{loc:03X}' for loc in ids)} {error}")


if __name__ == "__main__":
    main()
