"""super_gun.py GUN.osm GRIPS.json NAME characters/h9NN/gun.osm [--gold SHARE]: the gun that a character has in his hand for a Super with "shots"
(docs/new-characters.md). GUN.osm is laid out for itself, all on the bone of the right hand; GRIPS.json has {NAME: {"to_body_rest": 4x4}}, which puts it into that
hand of the body at rest (p' = M p). The loader then moves it with that bone (own_body.c). --gold: it glows like golden fire, 0 (not) to 1.
The models are the player's own copy of a game: keep them below runtime/, never in git."""
import json
import math
import struct
import sys

HEADER, VERTEX, HAND = struct.Struct("<8I"), struct.Struct("<8f4B4BI"), 25
GLOWS = 256
GOLD = 1.0, 0.62, 0.16


def placed(data, matrix, gold=0.0):
    """The same file with every corner moved, and golden."""
    magic, version, vertices, indices, bones, stride, pictures, side = HEADER.unpack_from(data)
    if magic != 0x314D534F or version != 2 or stride != VERTEX.size:
        raise ValueError("this is no OSM1 file of version 2")
    out, turn = bytearray(data), [row[:3] for row in matrix[:3]]
    size = math.sqrt(sum(value * value for value in turn[0]))
    for n in range(vertices):
        at = HEADER.size + n * stride
        *place, a, b, c, u, v, b0, b1, b2, b3, w0, w1, w2, w3, picture = VERTEX.unpack_from(data, at)
        if any(bone != HAND for bone, weight in zip((b0, b1, b2, b3), (w0, w1, w2, w3)) if weight):
            raise ValueError("every corner has to be on the bone of the right hand")
        place = [sum(m * p for m, p in zip(row, (*place, 1.0))) for row in matrix[:3]]
        normal = [sum(m * p for m, p in zip(row, (a, b, c))) / size for row in turn]
        VERTEX.pack_into(out, at, *place, *normal, u, v, b0, b1, b2, b3, w0, w1, w2, w3, picture | (GLOWS if gold else 0))
    if gold:
        first = HEADER.size + vertices * stride + indices * 4
        for which in range(0, pictures, 2):  # the colours: each is followed by its picture of the surface
            start = first + which * side * side * 4
            for at in range(start, start + side * side * 4, 4):
                r, g, b = out[at:at + 3]
                light = (0.35 + 0.65 * (0.3 * r + 0.59 * g + 0.11 * b) / 255) * 255
                out[at:at + 3] = bytes(min(255, round(old + (light * new - old) * gold)) for old, new in zip((r, g, b), GOLD))
    return bytes(out)


def main():
    args, gold = sys.argv[1:], 0.0
    if "--gold" in args:
        at = args.index("--gold")
        gold = float(args[at + 1])
        del args[at:at + 2]
    if len(args) != 4:
        sys.exit(__doc__)
    gun, sheet, name, out = args
    with open(gun, "rb") as file, open(sheet, encoding="utf-8") as grips:
        made = placed(file.read(), json.load(grips)[name]["to_body_rest"], gold)
    with open(out, "wb") as file:
        file.write(made)
    print(f"{out}: {len(made)} bytes")


if __name__ == "__main__":
    main()
