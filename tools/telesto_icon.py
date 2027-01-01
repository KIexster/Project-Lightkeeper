"""Makes the icon for the catalyst of the Telesto (server/telesto.py, docs/upgrades.md).

python -I tools/telesto_icon.py picture.png [runtime/telesto/icon.dat]

Ours is loader/assets/telesto_icon.png, and goes into the loader as loader/assets/telesto_icon.bin; the player's own goes before it.

The picture is square and has a transparent background; needs Pillow and numpy. The file has it in BC7, in the two sizes that the game has of an icon,
and loader/src/portrait.c puts it in the place of one that nothing in the game shows."""
import os
import sys
from pathlib import Path

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import osiris_mod  # noqa: E402

SIZES = 252, 140
PLACE = Path(__file__).resolve().parent.parent / "runtime" / "telesto" / "icon.dat"


def icon(path):
    from PIL import Image
    image = Image.open(path).convert("RGBA")
    if image.width != image.height:
        sys.exit(f"{path} is not square")
    return b"TIC1" + b"".join(osiris_mod.encode(image if image.width == size else image.resize((size, size), Image.LANCZOS)) for size in SIZES)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    output = Path(sys.argv[2]) if len(sys.argv) == 3 else PLACE
    made = icon(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(made)
    print(f"{output}: {len(made)} bytes")
