"""Populate the exact licensed source fonts used for the SNES pixel assets."""

from hashlib import sha256
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen


SOURCES = (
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
