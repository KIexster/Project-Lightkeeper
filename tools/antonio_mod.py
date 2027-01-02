# antonio_mod.py add ZIP --dump DUMP --runtime RUNTIME     puts Antonio (docs/antonio.md) into the player's game
# antonio_mod.py pack FOLDER ZIP                           makes that zip from a finished folder of his
#
# The zip has only what was made for this project: his bodies, texts, pictures and movements. Three things on him are of the game: the gloves, which are
# Wolf's, the pictures of which the Void on him is made, and the five blows of his Super. `pack` leaves them out, and `add` makes them from the player's own
# copy, which it only reads. It needs nothing but Python: the one of a release has neither numpy nor Pillow.
# What went wrong is the code it ends with: 2 no mod, 3 another mod or a later kind, 4 damaged, 5 not in this copy of the game, 1 anything else.
import argparse, array, json, math, os, shutil, struct, sys, zipfile, zlib

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import animations, gamefiles

ROLE, FORMAT = 'h111', 'lightkeeper-mod-1'
SIDE, PICTURE = 1024, 4 << 20
HEAD, VERTEX = struct.Struct('<8I'), struct.Struct('<3f3f2f4B4BI')
CLIPS = ['first', 'first-near', 'super', 'super-hold', 'super-blink', 'super-charge', 'super-shot', 'super-move', 'super-move-back', 'super-move-left', 'super-move-right']
# name in the folder: the most bytes that it can have
FILES = {'character.json': 1 << 20, 'profile.json': 1 << 20, 'swarm.txt': 1 << 16, 'pictures.dat': 1 << 24, 'pictures.json': 1 << 16,
         **{f'diary-{x}.md': 1 << 20 for x in ('en', 'es_la', 'cn', 'hk', 'ja')}, **{f'{x}.dat': 1 << 22 for x in CLIPS}}
BODIES = ('body', 'super')
PIECES = {'body': 17, 'super': 10}  # which of their pieces the gloves are, for `pack`
ABOUT, GLOVES = 'mod.json', 'gloves.json'
BONES = 68
# Where the game has them (the names of its files), in the packs of LocalData/Patch
MESH, SKIN = '34/3480631a-921d-5545-8724-d341506c44c5', '53/53b4fbfe-eeef-566f-bf59-afc1f523614e'  # the arms of Wolf in first person, and their bones
COLOUR, MIXED, NORMAL = 'aa/aaa9c846-e720-4957-a839-cfecd4f319c0.6', 'c0/c00a431c-c844-4a8b-9718-8518e638d078.6', '9d/9d240cec-493d-4a08-81b7-c96770e0922c.6'
FIBRES, TENDRILS, DUST, VEINS = '36/362c892c-242e-4de1-932d-0b763ba82d27.6', '87/87ddcf6b-d093-4760-94ea-cde356cd85c4.6', 'ad/ad9edf88-11a2-4d17-a372-4bca8d0b3b98.6', '81/81715993-2db5-4503-ac67-ddb049c2c528.6'
FLAMES, SMOKE = '33/3371b34e-91b2-4613-9a32-b245c83bf2c2.6', 'e3/e3a82d82-b699-4a23-9664-73b08198b483.6'
CORNER = 717  # of Wolf's picture of 1024: from here to its end, in both directions, is the glove
HAND = ('hand', 'index', 'middle', 'pinky', 'ring', 'thumb')
FLIP = -1  # the gloves are wound the other way round than a body
# bone of Wolf's arms: its number in a body (docs/osiris.md)
SLOTS = {'b_pelvis': 48, 'b_spine_1': 4, 'b_spine_2': 28, 'b_spine_3': 42, 'b_neck_1': 66, 'b_neck_2': 13, 'b_head': 12}
for _side, _arm, _fingers in (('l', (63, 49, 52, 27), (16, 0, 10, 24, 3, 26, 14, 46, 36, 40, 62, 58, 17, 18, 64)),
                              ('r', (59, 22, 21, 25), (55, 2, 23, 7, 51, 47, 19, 50, 31, 9, 43, 1, 15, 34, 54))):
    SLOTS |= {f'b_{_side}_{name}': n for name, n in zip(('clav', 'upperarm', 'forearm', 'hand'), _arm)}
    SLOTS |= {f'b_{_side}_{name}_{k + 1}': _fingers[3 * i + k] for i, name in enumerate(('index', 'middle', 'pinky', 'ring', 'thumb')) for k in range(3)}


LEGS = {f'b_{_side}_{name}': n for _side, _leg in (('l', (65, 39, 20, 60)), ('r', (5, 11, 33, 41))) for name, n in zip(('thigh', 'calf', 'foot', 'toe'), _leg)}
REST = 'ea/ea396d65-7ad9-53dc-8ae7-1cddf1505680'  # the bones of a body of Wolf: how they are turned where nothing moves
# The blows: the game's clip (the light blows with a sword, and the turn with Gwynn's scythe), how high his hips are (times that of the clip, and more), and
# which second of the clip he is at, by picture of 60 a second: fast up, faster through, and a moment of weight where it hits. The numbers are ours.
BLOWS = (('combat_sword_any_melee_weak_1', (1.006, .095), ((0, 0), (7, .067), (8, .087), (9, .15), (14, .237), (17, .246), (18, .258), (35, .529), (39, .613), (42, .692), (46, .762), (48, .817), (58, 1.025))),
         ('combat_sword_any_melee_weak_2', (.94, .145), ((0, 0), (10, .2), (13, .25), (14, .279), (18, .3), (26, .417), (34, .592), (36, .65), (52, 1.0))),
         ('combat_sword_artifact_melee_weak_1_air', (.878, .196), ((0, 0), (6, .05), (9, .087), (12, .142), (15, .146), (16, .158), (48, .662))),
         ('combat_103_10_attack1', (.271, .545), ((0, 0), (9, .042), (14, .142), (17, .146), (32, .442), (33, .458), (35, .463))),
         ('combat_sword_any_melee_weak_3', (.97, .126), ((0, 0), (16, .287), (21, .296), (38, .562), (59, 1.021))))
SMALL, OPEN = .96, .55  # he is drawn that much smaller than the body of the clips; how far the hand that held the sword opens


class Wrong(Exception):
    def __init__(self, what, code=5):
        super().__init__(what)
        self.code = code


# ---- the packs ----
class Game:
    def __init__(self, dump):
        self.patches, self.key = gamefiles.Patches(dump), None
        with open(os.path.join(dump, 'apk', 'lib', 'x86_64', 'libGame.so'), 'rb') as f: self.library = f.read()

    def named(self, names):
        """The same for files that have a name: {the last part of it, without what comes after the dot: what is in it, unpacked}"""
        files = self.patches.files
        tail, found = gamefiles.find_tail(files), {}
        ends = {f'/{name}.anim'.encode().translate(gamefiles.swap(tail)): name for name in names}
        for name, entry in files.items():
            for end, plain in ends.items():
                if name.endswith(end): found[entry] = plain
        missing = set(names) - set(found.values())
        if missing: raise Wrong(f'this copy of the game has no {min(missing)}')
        return {found[entry]: self.plain(blob) for entry, blob in self.patches.read(found)}

    def files(self, names):
        """{name: what is in it}"""
        missing = [n for n in names if n.encode() not in self.patches.files]
        if missing: raise Wrong(f'this copy of the game has no {missing[0]}')
        entries = {self.patches.files[n.encode()]: n for n in names}
        return {entries[entry]: blob for entry, blob in self.patches.read(entries)}

    def plain(self, blob):
        if blob[:3] != b'108': return blob
        if not self.key:  # the sample that finds it has to be one of zstd
            entry = next(iter(self.patches.levels.values()))
            self.key = gamefiles.find_key(self.library, next(blob_ for _, blob_ in self.patches.read([entry])))
        if blob[:4] == b'108D': return gamefiles.unpack(blob, self.key)
        if blob[:4] != b'1084': raise Wrong('a file of the game is packed in another way')
        return lz4(bytes(~(c ^ self.key[i % 32]) & 255 for i, c in enumerate(blob[8:264])) + blob[264:], struct.unpack_from('<I', blob, 4)[0])


def lz4(blob, size):
    out, at, end = bytearray(), 0, len(blob)
    while at < end:
        token = blob[at]; at += 1
        n = token >> 4
        if n == 15:
            while True:
                more = blob[at]; at += 1; n += more
                if more != 255: break
        out += blob[at:at + n]; at += n
        if at >= end: break
        back = blob[at] | blob[at + 1] << 8; at += 2
        n = token & 15
        if n == 15:
            while True:
                more = blob[at]; at += 1; n += more
                if more != 255: break
        n += 4
        start = len(out) - back
        if not back or start < 0: raise Wrong('a file of the game is damaged')
        out += out[start:start + n] if back >= n else (out[start:] * (n // back + 1))[:n]
    if len(out) != size: raise Wrong('a file of the game is damaged')
    return bytes(out)


# ---- its pictures ----
# BC7, a public format (Direct3D 11, "BC7 Format Mode Reference"). By mode: subsets, bits of: the partition, the rotation, which index, a colour, an alpha,
# p for each end, p for each subset, an index, a second index
MODES = ((3, 4, 0, 0, 4, 0, 1, 0, 3, 0), (2, 6, 0, 0, 6, 0, 0, 1, 3, 0), (3, 6, 0, 0, 5, 0, 0, 0, 2, 0), (2, 6, 0, 0, 7, 0, 1, 0, 2, 0),
         (1, 0, 2, 1, 5, 6, 0, 0, 2, 3), (1, 0, 2, 0, 7, 8, 0, 0, 2, 2), (1, 0, 0, 0, 7, 7, 1, 0, 4, 0), (2, 6, 0, 0, 5, 5, 1, 0, 2, 0))
WEIGHTS = {2: (0, 21, 43, 64), 3: (0, 9, 18, 27, 37, 46, 55, 64), 4: (0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64)}
# which subset each of the 16 texels is in (one bit, or two), and the texels whose index has a bit less: that of the second subset, of the second and third
PARTS2 = tuple(int(x, 16) for x in '''
    cccc 8888 eeee ecc8 c880 feec fec8 ec80 c800 ffec fe80 e800 ffe8 ff00 fff0 f000 f710 008e 7100 08ce 008c 7310 3100 8cce 088c 3110 6666 366c 17e8 0ff0
    718e 399c aaaa f0f0 5a5a 33cc 3c3c 55aa 9696 a55a 73ce 13c8 324c 3bdc 6996 c33c 9966 0660 0272 04e4 4e40 2720 c936 936c 39c6 639c 9336 9cc6 817e e718
    ccf0 0fcc 7744 ee22'''.split())
PARTS3 = tuple(int(x, 16) for x in '''
    aa685050 6a5a5040 5a5a4200 5450a0a8 a5a50000 a0a05050 5555a0a0 5a5a5050 aa550000 aa555500 aaaa5500 90909090 94949494 a4a4a4a4 a9a59450 2a0a4250
    a5945040 0a425054 a5a5a500 55a0a0a0 a8a85454 6a6a4040 a4a45000 1a1a0500 0050a4a4 aaa59090 14696914 69691400 a08585a0 aa821414 50a4a450 6a5a0200
    a9a58000 5090a0a8 a8a09050 24242424 00aa5500 24924924 24499224 50a50a50 500aa550 aaaa4444 66660000 a5a0a5a0 50a050a0 69286928 44aaaa44 66666600
    aa444444 54a854a8 95809580 96969600 a85454a8 80959580 aa141414 96960000 aaaa1414 a05050a0 a0a5a5a0 96000000 40804080 a9a8a9a8 aaaaaa44 2a4a5254'''.split())
LAST2 = tuple(int(x, 16) for x in 'fffffffffffffffff282288f28228822ff6828ff28222ff66268ff22fffff22f')
LAST3 = tuple(int(x, 16) for x in '''
    3f 38 f8 f3 8f 3f f3 f8 8f 8f 6f 6f 6f 5f 3f 38 3f 38 8f f3 3f 38 6f a8 53 8f 86 6a 8f 5f fa f8 8f f3 3f 5a 6a a8 89 fa f6 3f f8 5f f3 f6 f6 f8 3f f3
    5f 5f 5f 8f 5f af 5f af 8f df f3 cf 3f 38'''.split())


def texels(block):
    """The 16 texels of a block of BC7, as (r, g, b, a)."""
    mode = (block[0] & -block[0]).bit_length() - 1
    if mode < 0: return [(0, 0, 0, 0)] * 16
    bits, subsets = int.from_bytes(block, 'little') >> mode + 1, MODES[mode][0]

    def take(n):
        nonlocal bits
        value = bits & (1 << n) - 1
        bits >>= n
        return value
    _, partition, rotation, which, colour, alpha, each, shared, first, second = MODES[mode]
    partition, rotation, which = take(partition), take(rotation), take(which)
    ends = [[take(colour) for _ in range(2 * subsets)] for _ in range(3)]
    if alpha: ends.append([take(alpha) for _ in range(2 * subsets)])
    p = [take(1) for _ in range(2 * subsets)] if each else [x for x in [take(1) for _ in range(subsets)] for _ in '12'] if shared else None
    for c, row in enumerate(ends):
        n = alpha if c == 3 else colour
        if p: row[:], n = [x << 1 | y for x, y in zip(row, p)], n + 1
        row[:] = [x << 8 - n | x >> 2 * n - 8 for x in row]
    if not alpha: ends.append([255] * (2 * subsets))
    if subsets == 1: of, short = [0] * 16, (0,)
    elif subsets == 2: of, short = [PARTS2[partition] >> i & 1 for i in range(16)], (0, LAST2[partition])
    else: of, short = [PARTS3[partition] >> 2 * i & 3 for i in range(16)], (0, LAST3[partition] >> 4, LAST3[partition] & 15)
    one = [WEIGHTS[first][take(first - (i in short))] for i in range(16)]
    two = [WEIGHTS[second][take(second - (i == 0))] for i in range(16)] if second else one
    if which: one, two = two, one
    out = []
    for i in range(16):
        a, b, w, v = 2 * of[i], 2 * of[i] + 1, one[i], two[i]
        texel = [(ends[c][a] * (64 - w) + ends[c][b] * w + 32) >> 6 for c in range(3)] + [(ends[3][a] * (64 - v) + ends[3][b] * v + 32) >> 6]
        if rotation: texel[3], texel[rotation - 1] = texel[rotation - 1], texel[3]
        out.append(tuple(texel))
    return out


def picture(game, blob, corner=0):
    """The largest size of a picture of the game, from `corner` to its end in both directions: its four channels, each a list of rows."""
    if len(blob) < 64 or blob[4:8] != b'\2\2\2\1' or blob[41] != 0x19: raise Wrong('a picture of the game is of another kind')
    at, best = 44, None
    while at + 20 <= len(blob):
        n, w, h = struct.unpack_from('<IHH', blob, at)
        if n < 20 or at + n > len(blob): raise Wrong('a picture of the game is damaged')
        if not best or w > best[0]: best = w, h, blob[at + 16:at + n]
        at += n
    w, h, data = best
    data = data[4:] if data[:4] == b'NNNN' else game.plain(data)
    if w != h or len(data) != w * h: raise Wrong('a picture of the game has another size than it says')
    first, out = corner // 4, [[] for _ in range(4)]
    for y in range(first, h // 4):
        blocks = [texels(data[i:i + 16]) for i in range((y * (w // 4) + first) * 16, (y + 1) * (w // 4) * 16, 16)]
        for line in range(4):
            row = list(zip(*(t for b in blocks for t in b[line * 4:line * 4 + 4])))
            for c in range(4): out[c].append(row[c][corner % 4:])
    return [rows[corner % 4:] for rows in out]


def cubic(x):
    x = abs(x)
    return (1.5 * x - 2.5) * x * x + 1 if x < 1 else ((-.5 * x + 2.5) * x - 4) * x + 2 if x < 2 else 0.0


def lanczos(x): return 1.0 if x == 0 else 3 * math.sin(math.pi * x) * math.sin(math.pi * x / 3) / (math.pi * x) ** 2 if -3 < x < 3 else 0.0


def larger(rows, size, kind, reach, around):
    """A channel made larger to size x size. `around`: it repeats, so that its edges have to fit."""
    for _ in '12':
        rows = list(zip(*rows))  # the columns become the rows, and the second time it is turned back
        n, out = len(rows), []
        if n != size:
            for i in range(size):
                centre = (i + .5) * n / size - .5
                near = range(math.ceil(centre - reach), math.floor(centre + reach) + 1)
                if not around: near = [k for k in near if 0 <= k < n]
                weights = [kind(k - centre) for k in near]
                total = sum(weights)
                weights = [round(x / total * (1 << 22)) for x in weights]
                lines = [rows[k % n] for k in near]
                sums = [0] * len(lines[0])
                for line, x in zip(lines, weights): sums = [s + a * x for s, a in zip(sums, line)]
                out.append([min(255, max(0, (s + (1 << 21)) >> 22)) for s in sums])
            rows = out
    return rows


def on_black(rows, alpha): return [[(c * x + 127) // 255 for c, x in zip(*lines)] for lines in zip(rows, alpha)]


def grey(channels):
    """How light it is on black."""
    r, g, b = (on_black(rows, channels[3]) for rows in channels[:3])
    return [[(i * 19595 + j * 38470 + k * 7471 + 32768) >> 16 for i, j, k in zip(*lines)] for lines in zip(r, g, b)]


def join(channels):
    """Four channels as the bytes of a picture."""
    out = bytearray(PICTURE)
    for c, rows in enumerate(channels): out[c::4] = b''.join(map(bytes, rows))
    return bytes(out)


def void(game, found):
    """void.pic (docs/antonio.md), of six pictures of the game's own Void: fibres, tendrils, dust and veins; then the flames, the smoke and where the flames are."""
    tile = lambda name: larger(grey(picture(game, found[name])), SIDE, cubic, 2, True)
    _, _, blue, alpha = picture(game, found[FLAMES])
    light, where = (larger(rows, SIDE, cubic, 2, False) for rows in (on_black(blue, alpha), alpha))
    return join([tile(n) for n in (FIBRES, TENDRILS, DUST, VEINS)]) + join([light, tile(SMOKE), [bytes(SIDE)] * SIDE, where])


def glove_pictures(game, found):
    part = lambda rows: larger(rows, SIDE, lanczos, 3, False)
    colour, mixed, normal = (picture(game, found[n], CORNER) for n in (COLOUR, MIXED, NORMAL))
    return join([part(rows) for rows in colour[:3]] + [[b'\xff' * SIDE] * SIDE]), \
        join([part(normal[0]), part(normal[1]), [[255 - x for x in row] for row in part(mixed[0])], part(mixed[1])])


# ---- the gloves ----
def bones(blob):
    """{bone: three columns of what turns from the model to it, and its place}"""
    count, at, out = *struct.unpack_from('<H', blob, 18), 20, {}
    for _ in range(count):
        n = blob[at]
        m = struct.unpack_from('<12f', blob, at + 1)
        out[blob[at + 49:at + 49 + n].decode('ascii')] = [m[i:i + 3] for i in range(0, 12, 3)]
        at += 49 + n
    return out


def gloves(mesh, skin):
    """(vertices, indices) of the two gloves, as in a body, the picture still 0. What is a glove follows from where it is in the picture and from its bones."""
    layout = b'P3F_N4B_T2F\7\0T4H_B4H\7\0W4B_I4B'
    count, indices = struct.unpack_from('<II', mesh, 20)
    if layout not in mesh[:80] or 121 + 2 * indices + 48 * count > len(mesh): raise Wrong('the gloves are kept in another way')
    index = struct.unpack_from(f'<{indices}H', mesh, 121)
    at = 121 + 2 * indices
    shape = list(struct.iter_unpack('<3f4x2f', mesh[at:at + 24 * count]))
    weights = list(struct.iter_unpack('<4B4B', mesh[at + 40 * count:at + 48 * count]))
    names = list(bones(skin))
    hand = {i for i, name in enumerate(names) if any(x in name for x in HAND)}
    ours = [u > .735 and v > .70 and sum(w / 255 for w, j in zip(x[:4], x[4:]) if j in hand) > .02 for (*_, u, v), x in zip(shape, weights)]
    faces = [index[i:i + 3] for i in range(0, indices, 3)]
    faces = [f for f in faces if all(ours[i] for i in f)]
    use = sorted({i for f in faces for i in f})
    place = {i: n for n, i in enumerate(use)}
    # the normals come from the shape, and are the same on both sides of a seam of the picture
    spot = {i: tuple(round(x * 1e5) for x in shape[i][:3]) for i in use}
    sums = {}
    for f in faces:
        a, b, c = (shape[i] for i in f)
        u, v = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
        n = u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]
        for i in f: sums[spot[i]] = [x + y for x, y in zip(sums.get(spot[i], (0, 0, 0)), n)]
    out = bytearray()
    for i in use:
        x, y, z, u, v = shape[i]
        n, w, j = sums[spot[i]], weights[i][:4], weights[i][4:]
        size = math.hypot(*n) or 1
        try: j = [SLOTS[names[b].replace('wrist_twist_fixup', 'forearm')] if a else 0 for a, b in zip(w, j)]
        except KeyError as e: raise Wrong(f'the gloves hang on another bone, {e}') from e
        out += VERTEX.pack(x, y, z, *(FLIP * k / size for k in n), (u * SIDE - CORNER) / (SIDE - CORNER), (v * SIDE - CORNER) / (SIDE - CORNER), *j, *w, 0)
    return bytes(out), [place[i] for f in faces for i in (f[0], f[2], f[1])]


# ---- the blows ----
def times(a, b): return [[sum(x * y for x, y in zip(row, column)) for column in zip(*b)] for row in a]
def apply(a, v): return [sum(x * y for x, y in zip(row, v)) for row in a]


def matrix(q):
    x, y, z, w = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def straight(m):
    """The turn that is nearest to this, a mean of two turns."""
    for _ in range(12):
        (a, b, c), (d, e, f), (g, h, i) = m
        other = (e * i - f * h, f * g - d * i, d * h - e * g), (c * h - b * i, a * i - c * g, b * g - a * h), (b * f - c * e, c * d - a * f, a * e - b * d)
        size = a * other[0][0] + b * other[0][1] + c * other[0][2]
        m = [[(x + y / size) / 2 for x, y in zip(*rows)] for rows in zip(m, other)]
    return m


def moment(poses, rate, second):
    """The pose at that second, between two samples."""
    at = min(max(second * rate, 0), len(poses) - 1)
    i = min(int(at), len(poses) - 2)
    k, out = at - i, []
    for (p, a), (q, b) in zip(poses[i], poses[i + 1]):
        if sum(x * y for x, y in zip(p, q)) < 0: q = [-x for x in q]
        t = [x + (y - x) * k for x, y in zip(p, q)]
        n = math.hypot(*t)
        out.append(([x / n for x in t], [x + (y - x) * k for x, y in zip(a, b)]))
    return out


def blows(game, head):
    """{name: clip} as own_clip.c reads them. `head`: a clip of his own, for where his joints are."""
    joints = [struct.unpack_from('<3f', head, 12 + 12 * i) for i in range(BONES)]
    clips, rest = game.named([b[0] for b in BLOWS]), bones(game.plain(game.files([REST])[REST]))
    slots = SLOTS | LEGS
    if missing := set(slots) - set(rest): raise Wrong(f'the body of Wolf has no {min(missing)}')
    hand, still = slots['b_r_hand'], ((1., 0., 0., 0.), (0., 1., 0., 0.), (0., 0., 1., 0.))
    fingers = [[slots[f'b_r_{name}_{k}'] for k in (1, 2, 3)] for name in ('index', 'middle', 'pinky', 'ring', 'thumb')]
    out = {}
    for number, (name, (high, more), pace) in enumerate(BLOWS, 1):
        names, rate, poses = animations.read(clips[name])
        where, last, pictures = {bone: i for i, (bone, _) in enumerate(names)}, pace[-1][0], []
        if missing := (set(slots) | {'motion_node'}) - set(where): raise Wrong(f'the clip {name} has no {min(missing)}')
        for picture in range(last + 1):
            (a, s), (b, t) = next(x for x in zip(pace, pace[1:]) if picture <= x[1][0])
            world = []
            for (_, parent), (turn, place) in zip(names, moment(poses, rate, s + (t - s) * (picture - a) / (b - a))):
                turn = matrix(turn)
                if parent >= 0:
                    up, origin = world[parent]
                    turn, place = times(up, turn), [x + y for x, y in zip(apply(up, place), origin)]
                world.append((turn, place))
            step, hips = world[where['motion_node']][1], world[where['b_pelvis']][1]
            middle = (hips[0] - step[0]) * SMALL, (hips[1] - step[1]) * high + more, (hips[2] - step[2]) * SMALL
            turns, places, above = {}, {slots['b_pelvis']: middle}, {}
            for bone, (_, parent) in enumerate(names):  # a bone comes after the one that it hangs on
                n = slots.get(names[bone][0])
                above[bone] = above.get(parent) if n is None else n
                if n is None: continue
                turns[n] = times(world[bone][0], list(zip(*rest[names[bone][0]][:3])))
                if n in places: continue
                before = above[parent]
                places[n] = [x + y * SMALL for x, y in zip(places[before], apply(turns[before], [x - y for x, y in zip(joints[n], joints[before])]))]
            for finger in fingers:  # the grip of the sword opens, to a hand that claws
                before, turned, spot = hand, turns[hand], places[hand]
                for n in finger:
                    spot = [x + y for x, y in zip(spot, apply(turned, [x - y for x, y in zip(joints[n], joints[before])]))]
                    turns[n] = turned = straight([[x * (1 - OPEN) + y * OPEN for x, y in zip(*rows)] for rows in zip(turns[n], turns[hand])])
                    places[n], before = spot, n
            rows = [still] * BONES
            for n, turn in turns.items():
                moved = [x - y for x, y in zip(places[n], apply(turn, joints[n]))]
                rows[n] = [[*(x * way for x in row), m * way] for row, m, way in zip(turn, moved, (-1, 1, -1))]  # a clip looks to -Z
            pictures.append(struct.pack(f'<{BONES * 12}f', *(x for bone in rows for row in bone for x in row)))
        out[f'super-blow-{number}.dat'] = struct.pack('<3I', 0x3143574F, len(pictures), 60) + head[12:12 + 12 * BONES] + b''.join(pictures)
    return out


# ---- a body ----
class Body:
    """A body of docs/osiris.md, in its parts: vertices and indices as bytes."""
    def __init__(self, blob):
        if len(blob) < HEAD.size: raise Wrong('a body in the mod is damaged', 4)
        self.head = HEAD.unpack_from(blob)
        _, _, count, indices, _, stride, pictures, side = self.head
        if self.head[:2] != (0x314D534F, 2) or stride != VERTEX.size or side != SIDE or len(blob) != HEAD.size + count * stride + indices * 4 + pictures * PICTURE:
            raise Wrong('a body in the mod is damaged', 4)
        at, end = HEAD.size + count * stride, HEAD.size + count * stride + indices * 4
        self.vertices, self.indices = blob[HEAD.size:at], array.array('I', blob[at:end])
        self.pictures = [blob[i:i + PICTURE] for i in range(end, len(blob), PICTURE)]

    def write(self, f):
        magic, version, _, _, bones_, stride, _, side = self.head
        f.write(HEAD.pack(magic, version, len(self.vertices) // stride, len(self.indices), bones_, stride, len(self.pictures), side))
        f.write(self.vertices)
        f.write(self.indices.tobytes())
        for picture_ in self.pictures: f.write(picture_)

    def pieces(self): return array.array('I', self.vertices)[10::11]

    def without_gloves(self, piece):
        """Takes out what has the picture `piece`; returns where it was."""
        have = [i for i, t in enumerate(self.pieces()) if t & 1023 == piece]
        first, count = have[0], len(have)
        if have != list(range(first, first + count)): raise Wrong('the gloves are not in one piece')
        inside = [i for i, v in enumerate(self.indices) if first <= v < first + count]
        begin, n = inside[0], len(inside)
        if inside != list(range(begin, begin + n)): raise Wrong('the gloves are not in one piece')
        words = array.array('I', self.vertices[:first * 44] + self.vertices[(first + count) * 44:])
        for i in range(10, len(words), 11): words[i] -= words[i] & 1023 > piece
        self.vertices = words.tobytes()
        self.indices = array.array('I', [v - count if v >= first else v for v in self.indices[:begin] + self.indices[begin + n:]])
        del self.pictures[2 * piece:2 * piece + 2]
        return {'piece': piece, 'vertex': first, 'index': begin}

    def with_gloves(self, where, made, pictures):
        piece, first, begin = where['piece'], where['vertex'], where['index']
        vertices, indices = made
        count, words, new = len(vertices) // 44, array.array('I', self.vertices), array.array('I', vertices)
        if not (0 <= first <= len(words) // 11 and 0 <= begin <= len(self.indices) and 0 <= piece <= len(self.pictures) // 2): raise Wrong('the mod is damaged', 4)
        for i in range(10, len(words), 11): words[i] += words[i] & 1023 >= piece
        for i in range(10, len(new), 11): new[i] = piece
        self.vertices = (words[:first * 11] + new + words[first * 11:]).tobytes()
        old = array.array('I', [v + count if v >= first else v for v in self.indices])
        self.indices = old[:begin] + array.array('I', [v + first for v in indices]) + old[begin:]
        self.pictures[2 * piece:2 * piece] = pictures


# ---- the zip ----
def pack(folder, path):
    where = {}
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr(ABOUT, json.dumps({'format': FORMAT, 'id': 'antonio', 'name': 'Antonio'}))
        for name in FILES: z.write(os.path.join(folder, name), f'{ROLE}/{name}')
        for name in BODIES:
            with open(os.path.join(folder, f'{name}.osm'), 'rb') as f: body = Body(f.read())
            where[name] = body.without_gloves(PIECES[name])
            with z.open(f'{ROLE}/{name}.osm', 'w', force_zip64=True) as f: body.write(f)
        z.writestr(f'{ROLE}/{GLOVES}', json.dumps(where))


def take(z, name, most):
    try: info = z.getinfo(name)
    except KeyError: raise Wrong(f'the mod has no {name}', 4) from None
    if info.file_size > most: raise Wrong(f'{name} is too large', 4)
    try: return z.read(info)
    except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError) as e: raise Wrong(f'{name} is damaged ({e})', 4) from e


def own(folder):
    """Whether this tool has made the folder: only then it may be deleted."""
    return os.path.isfile(os.path.join(folder, ABOUT))


def aside(folder):
    """Takes the folder away. What the player has made by hand only gets another place, where the server does not look for characters."""
    if not os.path.isdir(folder): return
    if own(folder): return shutil.rmtree(folder)
    n, other = 1, os.path.join(os.path.dirname(os.path.dirname(folder)), ROLE)
    while os.path.exists(f'{other}.old{n}'): n += 1
    os.rename(folder, f'{other}.old{n}')


def add(path, dump, runtime):
    try: z = zipfile.ZipFile(path)
    except zipfile.BadZipFile as e: raise Wrong('this is no zip', 2) from e
    with z:
        if ABOUT not in z.namelist(): raise Wrong('this is no mod', 2)
        try: about = json.loads(take(z, ABOUT, 1 << 16))
        except ValueError as e: raise Wrong('this is no mod', 2) from e
        if not isinstance(about, dict) or (about.get('format'), about.get('id')) != (FORMAT, 'antonio'): raise Wrong('this is another mod', 3)
        characters = os.path.join(runtime, 'characters')
        new, there = os.path.join(characters, f'{ROLE}.new'), os.path.join(characters, ROLE)  # only this tool makes the first, and an earlier try may have left it
        shutil.rmtree(new, ignore_errors=True)
        os.makedirs(new)
        try:
            def keep(name, data):
                with open(os.path.join(new, name), 'wb') as f: f.write(data)
            for name, most in FILES.items():
                data = take(z, f'{ROLE}/{name}', most)
                if name.endswith('.json'):
                    try: json.loads(data)
                    except ValueError as e: raise Wrong(f'{name} is damaged', 4) from e
                keep(name, data)
                if name == 'super-hold.dat': head = data
            if len(head) < 12 + 12 * BONES: raise Wrong('super-hold.dat is damaged', 4)
            try: where = {name: {k: int(json.loads(take(z, f'{ROLE}/{GLOVES}', 1 << 12))[name][k]) for k in ('piece', 'vertex', 'index')} for name in BODIES}
            except (ValueError, KeyError, TypeError) as e: raise Wrong(f'{GLOVES} is damaged', 4) from e
            game = Game(dump)
            found = game.files([MESH, SKIN, COLOUR, MIXED, NORMAL, FIBRES, TENDRILS, DUST, VEINS, FLAMES, SMOKE])
            keep('void.pic', void(game, found))
            for name, data in blows(game, head).items(): keep(name, data)
            made, pictures = gloves(game.plain(found[MESH]), game.plain(found[SKIN])), glove_pictures(game, found)
            for name in BODIES:
                body = Body(take(z, f'{ROLE}/{name}.osm', 1 << 29))
                body.with_gloves(where[name], made, pictures)
                with open(os.path.join(new, f'{name}.osm'), 'wb') as f: body.write(f)
            keep(ABOUT, json.dumps(about).encode())
            aside(there)
            os.rename(new, there)
        finally: shutil.rmtree(new, ignore_errors=True)


def main():
    ask = argparse.ArgumentParser()
    do = ask.add_subparsers(dest='do', required=True)
    one = do.add_parser('add')
    one.add_argument('zip')
    one.add_argument('--dump', required=True)
    one.add_argument('--runtime', required=True)
    one = do.add_parser('pack')
    one.add_argument('folder')
    one.add_argument('zip')
    want = ask.parse_args()
    try:
        if want.do == 'add': add(want.zip, want.dump, want.runtime)
        else: pack(want.folder, want.zip)
    except Wrong as e:
        print(e, file=sys.stderr)
        return e.code
    except (gamefiles.Unreadable, animations.Unreadable, struct.error, IndexError) as e:
        print(f'this copy of the game could not be read: {e}', file=sys.stderr)
        return 5
    except OSError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__': sys.exit(main())
