"""Populate the exact licensed source fonts used for the SNES pixel assets."""

from hashlib import sha256
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen


SOURCES = (
    (
        "jik06518-bot/zalttp", "d799886e0b1b05f862612d226707020ec71ffefd",
        "ALttP_Persian_Patch/assets/font/PersianScreen-Regular.ttf",
        "bba8356ba639f5ef9960ad9a0fad9bacf013bb0b3cf0dfe6ab06f179fcad8044",
    ),
    (
        "rastikerdar/vazirmatn", "6e553e33489a8f9dfaccc76860a2e3f3c1e66de7",
        "fonts/ttf/Vazirmatn-Medium.ttf",
        "b986623e4ddef10755e04be39f8ea7bcb1dc08bfe8dd0aa6af395736f256ad4a",
    ),
    (
        "MohamadDarvishi/Arad", "ae7c35e3fa28eca3b1bdcce932205006186c905e",
        "Fonts/Main_Fonts/Static_TTF/Arad-SemiBold.ttf",
        "69bc5ae86d53abb125937618a3091556c89a981a4d763cbbadcd04d200a2fc6b",
    ),
    (
        "MohamadDarvishi/Rooyin", "34547205edfc77a11eebe1f9bd20de849870729f",
        "Fonts/Font Family/RooyinFree-Bold.ttf",
        "7544d722e6771dfcf4669050bd202d657a7b887f9516c97c4a0bf10f2ad458c7",
    ),
    (
        "MDarvishi5124/Unixel", "8b826de3f93d5981df9bdf6d471fd694d909f5a5",
        "font/unixel-Regular.ttf",
        "9790977667195b2cfe53f764d90438fd7c1f6542b5c4c0c28f2986ca83eaaa8b",
    ),
    (
        "rastikerdar/samim-font", "ee3ab5791d96818e0311d82e43a4887a059507e4",
        "dist/Samim-Medium.ttf",
        "00b91524be48d2f1db7eb3067fe12a3dafb71ff69c0fc043fd6181a5809edf61",
    ),
)


def main():
    directory = Path(__file__).resolve().parents[2] / "build" / "fonts"
    directory.mkdir(parents=True, exist_ok=True)
    for project, revision, path, expected in SOURCES:
        dist = directory / Path(path).name
        if dist.exists():
            if sha256(dist.read_bytes()).hexdigest() != expected:
                raise ValueError(f"{dist} differs from the pinned font")
            print(f"Verified {dist.name}")
            continue
        url = f"https://raw.githubusercontent.com/{project}/{revision}/{quote(path)}"
        with urlopen(url, timeout=30) as response:
            data = response.read(1024 * 1024)
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"source hash mismatch for {dist.name}")
        with dist.open("xb") as file:
            file.write(data)
        print(f"Installed {dist.name}")


if __name__ == "__main__":
    main()
