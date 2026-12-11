"""Verify a local SNES base ROM or ZIP before extraction."""
import argparse
import hashlib
import json
from pathlib import Path
import zlib
from zipfile import ZipFile

MANIFEST = Path(__file__).resolve().parents[1] / "references/manifests/usa-snes.json"


def read_rom(path):
    if path.suffix.lower() == ".zip":
        with ZipFile(path) as archive:
            entries = [entry for entry in archive.infolist()
                       if Path(entry.filename).suffix.lower() in {".sfc", ".smc"}
                       and entry.file_size in {0x400000, 0x400200}]
            if len(entries) != 1:
                raise ValueError("ZIP must contain exactly one 4 MiB SNES ROM")
            data = archive.read(entries[0])
    else:
        data = path.read_bytes()
    return data[512:] if len(data) == 0x400200 else data


def verify(path):
    data = read_rom(path)
    expected = json.loads(MANIFEST.read_text(encoding="utf-8"))
    actual = {
        "size": len(data),
        "crc32": f"{zlib.crc32(data):08X}",
        **{name: hashlib.new(name, data).hexdigest() for name in ("md5", "sha1", "sha256")},
    }
    mismatches = [key for key, value in actual.items() if expected[key] != value]
    if mismatches:
        raise ValueError("ROM does not match USA 1.0: " + ", ".join(mismatches))
    return actual


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.rom), indent=2))
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
