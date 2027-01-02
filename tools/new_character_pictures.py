"""Gives a new character pictures of its own in the menus (docs/new-characters.md). Needs Pillow and numpy.

    python -I tools/new_character_pictures.py h901 D:\\somewhere\\pictures
    python -I tools/new_character_pictures.py --sizes

The folder has PNG files with a transparent background: head.png, body.png, tall.png, duel.png, card.png, draw.png, and story.png, file.png,
sign.png, relic.png, relicfile.png, page.png, relicpage.png for his story pages, and first.png, second.png, secondon.png, super.png, bar.png, restless.png,
wild.png for the screen during play, and crystal.png for his Light Crystal. Each can be left out: then the character has that of his face. --sizes says how large they should be and how many places are left. --folder: another runtime/characters.
Writes pictures.dat (for the loader) and pictures.json (for the server) beside character.json. Start the game again afterwards.
The pictures belong to the player: never in the repository."""
import argparse
import json
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "server"))
import gate  # noqa: E402,F401  (first, as in new_character.py, and before tools/, whose dis.py is not the one that Python's own modules want)
sys.path.insert(1, os.path.join(ROOT, "tools"))
import osiris_mod  # noqa: E402
import roster  # noqa: E402
import roster_pictures  # noqa: E402

ENTRY = struct.Struct("<QII")  # portrait.c: place


def used(folder, but):
    """The names that the other characters there borrow."""
    names = set()
    for role in os.listdir(folder) if os.path.isdir(folder) else ():
        if role != but and os.path.isdir(os.path.join(folder, role)):
            try:
                names |= {*roster_pictures.read(os.path.join(folder, role)).values()}
            except (OSError, ValueError):
                pass  # the server does not take these either
    return names


def places(kinds, taken):
    """{kind: (name, hash, width, height)}: a free place for each, or ValueError."""
    found = {}
    for kind in kinds:
        want = roster_pictures.KINDS[kind][1]
        free = [one for one in roster_pictures.FREE if one[0] not in taken and roster_pictures.fits(kind, *one[2:])]
        if not free:
            raise ValueError(f"no picture of the game is left for {kind}.png: leave it out")
        found[kind] = min(free, key=lambda one: abs(one[2] - want[0]))
        taken = taken | {found[kind][0]}
    return found


def write(folder, source, taken):
    """Both files, from the PNG files in the folder `source`. Gives {kind: the name that it borrows}."""
    from PIL import Image
    kinds = [kind for kind in roster_pictures.KINDS if os.path.isfile(os.path.join(source, kind + ".png"))]
    if not kinds:
        raise ValueError(f"no {', '.join(kind + '.png' for kind in roster_pictures.KINDS)} in {source}")
    chosen, data = places(kinds, taken), []
    for kind in kinds:
        _, _, *size = chosen[kind]
        with Image.open(os.path.join(source, kind + ".png")) as image:
            wide, high = roster_pictures.KINDS[kind][1]
            if abs(image.width / image.height / (wide / high) - 1) > roster_pictures.SHAPE:
                raise ValueError(f"{kind}.png is {image.width}x{image.height}, but has to have the shape of {wide}x{high}")
            data.append(osiris_mod.encode(image.convert("RGBA").resize(tuple(size), Image.LANCZOS)))
    head = b"CPT1" + struct.pack("<I", len(kinds)) + b"".join(ENTRY.pack(*chosen[kind][1:]) for kind in kinds)
    with open(os.path.join(folder, "pictures.dat"), "wb") as file:
        file.write(head + b"".join(data))
    names = {kind: chosen[kind][0] for kind in kinds}
    with open(os.path.join(folder, "pictures.json"), "w", encoding="utf-8", newline="\n") as file:
        json.dump(names, file, indent=2)
        file.write("\n")
    return names


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("id", nargs="?")
    ask.add_argument("pictures", nargs="?")
    ask.add_argument("--sizes", action="store_true")
    ask.add_argument("--folder", default=roster.FOLDER)
    want = ask.parse_args()
    taken = used(want.folder, want.id)
    if want.sizes:
        for kind, (fields, (wide, high)) in roster_pictures.KINDS.items():
            left = sum(one[0] not in taken and roster_pictures.fits(kind, *one[2:]) for one in roster_pictures.FREE)
            print(f"{kind}.png: {wide}x{high}, {left} places left ({', '.join(fields or roster_pictures.STORY.get(kind, ('on the screen during play',)))})")
        return True
    if not want.id or not want.pictures:
        ask.error("an id and a folder with pictures, or --sizes")
    try:
        roster.read(os.path.join(want.folder, want.id))
        print(f"{want.id}: {write(os.path.join(want.folder, want.id), want.pictures, taken)}")
    except (OSError, ValueError) as error:
        print(f"{want.id}: {error}")
        return False
    return True


if __name__ == "__main__":
    sys.exit(not main())
