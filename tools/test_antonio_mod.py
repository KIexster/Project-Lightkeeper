"""antonio_mod.py and animations.py with files made up here. python -I tools/test_antonio_mod.py"""
import array
import io
import json
import math
import os
import struct
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import animations  # noqa: E402
import antonio_mod as mod  # noqa: E402


def body(pieces):
    """One triangle for each of `pieces`, and two pictures of one colour for each piece."""
    vertices = b"".join(mod.VERTEX.pack(n, k, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 255, 0, 0, 0, piece) for n, piece in enumerate(pieces) for k in range(3))
    most = max(p & 1023 for p in pieces) + 1
    return (mod.HEAD.pack(0x314D534F, 2, 3 * len(pieces), 3 * len(pieces), 68, 44, 2 * most, 1024) + vertices + struct.pack(f"<{3 * len(pieces)}I", *range(3 * len(pieces)))
            + b"".join(bytes([n]) * mod.PICTURE for n in range(2 * most)))


def read(path):
    with open(path, "rb") as file: return file.read()


def written(one):
    file = io.BytesIO()
    one.write(file)
    return file.getvalue()


def bits(*fields):
    """A block of 16 bytes, of (value, bits) from the lowest bit on."""
    value = at = 0
    for x, n in fields:
        value |= x << at
        at += n
    assert at == 128
    return value.to_bytes(16, "little")


class Gloves(unittest.TestCase):
    def test_out_and_in_again(self):
        whole = body([0, 1 | 32768, 2, 3, 1])
        one = mod.Body(whole)
        made = one.vertices[6 * 44:9 * 44], [0, 1, 2]
        pictures = one.pictures[4:6]
        where = one.without_gloves(2)
        self.assertEqual((where, len(one.pictures), list(one.pieces())[::3]), ({"piece": 2, "vertex": 6, "index": 6}, 6, [0, 1 | 32768, 2, 1]))
        self.assertNotIn(pictures[0], one.pictures)
        again = mod.Body(written(one))
        again.with_gloves(where, made, pictures)
        self.assertEqual(written(again), whole)

    def test_two_places(self):
        with self.assertRaises(mod.Wrong): mod.Body(body([0, 1, 0])).without_gloves(0)

    def test_damaged(self):
        with self.assertRaises(mod.Wrong) as wrong: mod.Body(body([0])[:-1])
        self.assertEqual(wrong.exception.code, 4)


class Pictures(unittest.TestCase):
    def test_one_colour(self):  # mode 6: 7 bits and one more for all of an end
        for colour in ((255, 1, 129, 255), (3, 201, 77, 41)):
            ends = [(c >> 1, 7) for c in colour for _ in "12"]
            self.assertEqual(mod.texels(bits((64, 7), *ends, (1, 1), (1, 1), (0, 63))), [colour] * 16)

    def test_parts(self):  # mode 1, black and white: the left half and the right half are partition 13 turned: eight above, eight below
        ends = [(x, 6) for _ in "rgb" for x in (0, 0, 63, 63)]
        self.assertEqual([t[0] for t in mod.texels(bits((2, 2), (13, 6), *ends, (0, 1), (1, 1), (0, 46)))], [0] * 8 + [255] * 8)

    def test_larger(self):
        self.assertEqual(mod.larger([[9] * 4] * 4, 8, mod.cubic, 2, True), [[9] * 8] * 8)
        steps = mod.larger([[0, 0, 200, 200]] * 4, 8, mod.lanczos, 3, False)[0]
        self.assertEqual((steps[0] < 30, steps[-1] > 180, len(steps)), (True, True, 8))

    def test_lz4(self):
        self.assertEqual(mod.lz4(b"\x32abc\x03\x00\x10!", 10), b"abcabcabc!")
        with self.assertRaises(mod.Wrong): mod.lz4(b"\x32abc\x09\x00", 9)


class Animations(unittest.TestCase):
    def clip(self):
        """Three bones: one still, one that turns about y in three poses (raw numbers), one in a place that changes (16 bits, in a range)."""
        names = b"".join(bytes([len(n)]) + n + struct.pack("<h", p) for n, p in ((b"RootNode", -1), (b"turns", 0), (b"moves", 1)))
        turns, places = [(0, math.sin(a), 0) for a in (0, .25, .5)], [0, 32768, 65535]
        pose = b"".join(struct.pack(">3f", *t) + struct.pack(">3H", p, 0, 65535) for t, p in zip(turns, places))
        head = struct.pack("<13I", 1, 5, 1, 1, 0, 0, 1, 0, 0xFFFFFFFF, 52, 68, 76, 88)
        kinds = [0b00_10_00 << 26, 0b00_01_10 << 26]  # two bits a bone, the first one at the top
        rest = head + struct.pack("<4I", 144, 96, 48, 136) + struct.pack("<2I", *kinds) + struct.pack("<3f", 0, 1, 0) + struct.pack("<6f", 0, 0, 0, 1, 1, 1)
        rest += struct.pack("<6f", 1, 2, 3, 10, 10, 10) + bytes([32, 0, 0, 0, 16]) + bytes(3) + pose + bytes(16)
        buffer = animations.TAG + struct.pack("<IIfI", 3, 3, 30.0, 0x3E) + rest
        return bytes(16) + animations.NAME + struct.pack("<II", 3, 66) + bytes(3) + struct.pack("<H", 3) + names + struct.pack("<II", len(buffer) + 8, 0) + buffer

    def test_poses(self):
        names, rate, poses = animations.read(self.clip())
        self.assertEqual((names, rate, len(poses)), ([("RootNode", -1), ("turns", 0), ("moves", 1)], 30.0, 3))
        self.assertEqual([p[0] for p in poses], [((0, 0, 0, 1), (0, 0, 0))] * 3)
        for a, pose in zip((0, .25, .5), poses):
            self.assertAlmostEqual(pose[1][0][1], math.sin(a), 6)
            self.assertAlmostEqual(pose[1][0][3], math.cos(a), 6)
            self.assertEqual(pose[1][1], (0, 1, 0))
        self.assertEqual([[round(x, 2) for x in p[2][1]] for p in poses], [[1, 2, 13], [6, 2, 13], [11, 2, 13]])

    def test_others(self):
        good = self.clip()
        for bad in (b"", bytes(200), good.replace(b"ANIM", b"ANIX"), good.replace(animations.TAG, bytes(8)), good.replace(struct.pack("<I", 0x3E), struct.pack("<I", 0x3F))):
            with self.assertRaises(animations.Unreadable): animations.read(bad)

    def test_straight(self):
        half = mod.straight([[(x + y) / 2 for x, y in zip(*rows)] for rows in zip(mod.matrix((0, 0, 0, 1)), mod.matrix((0, 0, math.sin(.5), math.cos(.5))))])
        for a, b in zip(half, mod.matrix((0, 0, math.sin(.25), math.cos(.25)))):
            for x, y in zip(a, b): self.assertAlmostEqual(x, y, 9)


class Zip(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.at = lambda *names: os.path.join(self.folder.name, *names)
        made = self.at("made")
        os.mkdir(made)
        for name in mod.FILES:
            with open(os.path.join(made, name), "wb") as file: file.write(b"{}" if name.endswith(".json") else bytes(1000))
        for name, pieces in (("body", [0, 1, 2]), ("super", [0, 1])):
            with open(os.path.join(made, name + ".osm"), "wb") as file: file.write(body(pieces))
        for name in ("void.pic", "super-blow-1.dat"):
            with open(os.path.join(made, name), "wb") as file: file.write(b"of the game")
        with mock.patch.dict(mod.PIECES, {"body": 1, "super": 1}): mod.pack(made, self.at("a.zip"))
        self.whole = {name: read(os.path.join(made, name + ".osm")) for name in mod.BODIES}

    def add(self, path="a.zip"):
        one = mod.Body(self.whole["body"])
        glove = one.vertices[3 * 44:6 * 44]
        for name, said in (("Game", mock.Mock()), ("void", lambda *_: b"void"), ("blows", lambda *_: {"super-blow-1.dat": b"blow"}),
                           ("gloves", lambda *_: (glove, [0, 1, 2])), ("glove_pictures", lambda *_: one.pictures[2:4])):
            patch = mock.patch.object(mod, name, said)
            patch.start()
            self.addCleanup(patch.stop)
        mod.Game.return_value.files.return_value = mock.MagicMock()
        mod.add(self.at(path), "", self.at("runtime"))

    def test_nothing_of_the_game(self):
        with zipfile.ZipFile(self.at("a.zip")) as z:
            names = z.namelist()
            self.assertEqual(len(mod.Body(z.read("h111/body.osm")).pictures), 4)
        self.assertEqual(set(names), {"mod.json", "h111/gloves.json", "h111/body.osm", "h111/super.osm", *(f"h111/{n}" for n in mod.FILES)})

    def test_added_and_replaced(self):
        here = self.at("runtime", "characters", "h111")
        for _ in "12":
            self.add()
            self.assertEqual(read(os.path.join(here, "body.osm")), self.whole["body"])
            self.assertEqual(read(os.path.join(here, "super-blow-1.dat")), b"blow")
            self.assertEqual(os.listdir(self.at("runtime", "characters")), ["h111"])
        self.assertEqual(os.listdir(self.at("runtime")), ["characters"])

    def test_the_players_own_is_kept(self):
        os.makedirs(self.at("runtime", "characters", "h111"))
        open(self.at("runtime", "characters", "h111", "mine"), "w").close()
        self.add()
        self.assertEqual(os.listdir(self.at("runtime", "h111.old1")), ["mine"])

    def test_wrong_ones_change_nothing(self):
        self.add()
        good = zipfile.ZipFile(self.at("a.zip"))
        self.addCleanup(good.close)

        def other(name, **change):
            with zipfile.ZipFile(self.at(name), "w") as z:
                for n in good.namelist():
                    data = change.get(n.split("/")[-1].split(".")[0], good.read(n))
                    if data is not None: z.writestr(n, data)
        other("nothing.zip", mod=None)
        other("osiris.zip", mod=json.dumps({"format": mod.FORMAT, "id": "osiris"}))
        other("short.zip", body=b"123")
        other("missing.zip", super=None)
        other("texts.zip", profile=b"{")
        other("where.zip", gloves=b"[]")
        open(self.at("text.zip"), "w").close()
        for name, code in (("text", 2), ("nothing", 2), ("osiris", 3), ("short", 4), ("missing", 4), ("texts", 4), ("where", 4)):
            with self.subTest(name), self.assertRaises(mod.Wrong) as wrong: self.add(name + ".zip")
            self.assertEqual(wrong.exception.code, code, name)
        self.assertEqual(os.listdir(self.at("runtime", "characters")), ["h111"])
        self.assertTrue(mod.own(self.at("runtime", "characters", "h111")))


if __name__ == "__main__":
    unittest.main()
