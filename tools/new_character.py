"""Makes or checks the folder of a new character (docs/new-characters.md):

    python -I tools/new_character.py h901 --name Exile --like h102 --body D:\\somewhere\\body.osm
    python -I tools/new_character.py --check

--like: whose abilities, element and weapons. --face: whose pictures the menus show (left out: the same one). --description: a line about them.
--preview: a clip for the character screen (preview.dat); without one the character moves there like Tan-2. --folder: another runtime/characters.
A folder that is there stays as it is; --replace writes over it."""
import argparse
import json
import os
import shutil
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "server"))
import gate  # noqa: E402,F401  (the modules of the server need each other: this one has to be first)
import roster  # noqa: E402

HEADER, VERTEX = struct.Struct("<8I"), struct.Struct("<8f4B4BI")
MAGIC, BONES, SIDE, MOST = 0x314D534F, 68, 1024, 1 << 20


def body(path):
    """What own_body.c asks of a body, with a word for what is wrong. Gives (vertices, triangles, pictures)."""
    with open(path, "rb") as file:
        head = file.read(HEADER.size)
        if len(head) < HEADER.size:
            raise ValueError("this is no body")
        magic, version, vertices, indices, bones, stride, pictures, side = HEADER.unpack(head)
        if (magic, version) != (MAGIC, 2):
            raise ValueError("this is no body of version 2 (OSM1)")
        if (bones, stride, side) != (BONES, VERTEX.size, SIDE):
            raise ValueError(f"it needs {BONES} bones, {VERTEX.size} bytes for a vertex and pictures of {SIDE}, and has {bones}, {stride} and {side}")
        if not 0 < vertices <= MOST or not 0 < indices <= 4 * MOST or indices % 3 or not 0 < pictures <= 64 or pictures % 2:
            raise ValueError(f"{vertices} vertices, {indices} indices or {pictures} pictures are too many or do not add up")
        if os.path.getsize(path) != HEADER.size + vertices * VERTEX.size + indices * 4 + pictures * SIDE * SIDE * 4:
            raise ValueError("its size is not what its first line says")
        for n, (*_, a, b, c, d, w, x, y, z, picture) in enumerate(VERTEX.iter_unpack(file.read(vertices * VERTEX.size))):
            if max(a, b, c, d) >= BONES or w + x + y + z != 255 or (picture & 255) * 2 + 1 >= pictures:
                raise ValueError(f"vertex {n} has a bone, a weight or a picture that is not there")
        if max(struct.unpack(f"<{indices}I", file.read(indices * 4))) >= vertices:
            raise ValueError("a triangle has a vertex that is not there")
    return vertices, indices // 3, pictures


def look(folder):
    """Checks every character there. Whether all are sound."""
    good = True
    names = sorted(name for name in os.listdir(folder) if os.path.isdir(os.path.join(folder, name))) if os.path.isdir(folder) else []
    for name in names:
        path = os.path.join(folder, name)
        try:
            said = roster.read(path)
            file = os.path.join(path, "body.osm")
            has = "{} vertices, {} triangles, {} pictures".format(*body(file)) if os.path.isfile(file) else "no body.osm: looks like Tan-2"
            print(f"{name}: {said['name']}, abilities of {said['kit']}, {has}{'' if said['enabled'] else ' (not enabled)'}")
        except (OSError, ValueError) as error:
            good = False
            print(f"{name}: WRONG: {error}")
    print(f"{len(names)} in {folder}")
    if len(names) > roster.MOST:
        print(f"Only the first {roster.MOST} are used")
    return good


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("id", nargs="?")
    for name in ("name", "like", "face", "description", "relic", "body", "preview"):
        ask.add_argument("--" + name)
    ask.add_argument("--folder", default=roster.FOLDER)
    ask.add_argument("--check", action="store_true")
    ask.add_argument("--replace", action="store_true")
    want = ask.parse_args()
    if not want.id:
        return look(want.folder)
    said = {"id": want.id, "name": want.name, "kit": {"like": want.like},
            **{name: getattr(want, name) for name in ("face", "description", "relic") if getattr(want, name)}}
    path = os.path.join(want.folder, want.id)
    try:
        roster.check(said, want.id)
        if want.body:
            body(want.body)
        if os.path.exists(path) and not want.replace:
            raise ValueError(f"{path} is there already (--replace writes over it)")
        os.makedirs(path, exist_ok=True)
        for source, name in ((want.body, "body.osm"), (want.preview, "preview.dat")):
            if source:
                shutil.copyfile(source, os.path.join(path, name))
        with open(os.path.join(path, "character.json"), "w", encoding="utf-8", newline="\n") as file:
            json.dump(said, file, indent=2, ensure_ascii=False)
            file.write("\n")
    except (OSError, ValueError) as error:
        print(f"{want.id}: {error}")
        return False
    return look(want.folder)


if __name__ == "__main__":
    sys.exit(not main())
