"""The game's animations (*.anim, "CHAR::ANIM"), read from the player's own copy. Needs nothing but Python. The poses in them are packed with ACL 2.0
(github.com/nfrechette/acl, MIT); this was written from its description of the format, and reads what the game uses of it: no scale in tracks,
no database, rotations without w.

  16 bytes, "CHAR::ANIM", u16 version, u32 bones, u32 milliseconds, some flags, u32, u16 bones, then each bone: u8 length, name, i16 parent; then ACL's buffer"""
import math, struct

NAME = b'CHAR::ANIM\4\0'
TAG = struct.pack('<IHBB', 0xAC11AC11, 7, 0, 12)  # transforms, ACL 2.0


class Unreadable(Exception): pass


def bones(blob):
    """([(name, parent)], the place after them)"""
    start = blob.find(NAME, 0, 64)
    first = blob.find(b'\x08RootNode\xff\xff', 0, 128)
    if start < 0 or first < 0: raise Unreadable('this is no animation of a kind that is known')
    count, = struct.unpack_from('<I', blob, start + len(NAME))
    out, at = [], first
    for _ in range(count):
        n = blob[at]
        out.append((blob[at + 1:at + 1 + n].decode('ascii'), struct.unpack_from('<h', blob, at + 1 + n)[0]))
        at += 3 + n
    return out, at


def read(blob):
    """(bones, samples in a second, poses): of each pose and bone its turn (x, y, z, w) and its place, both from its parent."""
    names, at = bones(blob)
    at = blob.find(TAG, at, at + 64)
    if at < 0: raise Unreadable('the poses are packed in another way')
    tracks, samples, rate, packed = struct.unpack_from('<IIfI', blob, at + 8)
    if tracks != len(names) or packed & 1 or packed >> 3 & 1 != 1 or packed >> 4 & 15 != 3 or packed >> 8 & 1: raise Unreadable('the poses are packed in another way')
    h = at + 24  # all places are from here
    segments, variable, turns, places, _, fixed_turns, fixed_places, _, _, heads, kinds, fixed, ranges = struct.unpack_from('<13I', blob, h)
    words = (tracks + 15) // 16
    kind = [[struct.unpack_from('<I', blob, h + kinds + 4 * (k * words + i // 16))[0] >> 30 - 2 * (i % 16) & 3 for i in range(tracks)] for k in range(2)]
    if [(k.count(1), k.count(2)) for k in kind] != [(fixed_turns, turns), (fixed_places, places)]: raise Unreadable('an animation is damaged')

    def whole(x, y, z): return x, y, z, math.sqrt(abs(1 - x * x - y * y - z * z))

    def fours(place, count, form, size):
        """Rows of `size` numbers, four at a time: all the first numbers, then all the second. The last group is as short as what is left."""
        out = []
        for i in range(0, count, 4):
            n = min(4, count - i)
            row = struct.unpack_from(f'<{n * size}{form}', blob, place + i * size * 4)
            out += [row[k::n] for k in range(n)]
        return out
    still = [whole(*x) for x in fours(h + fixed, fixed_turns, 'f', 3)]
    stays = [struct.unpack_from('<3f', blob, h + fixed + 12 * (fixed_turns + i)) for i in range(fixed_places)]
    clip = fours(h + ranges, turns, 'f', 6) + [struct.unpack_from('<6f', blob, h + ranges + 24 * (turns + i)) for i in range(places)]
    begins = list(struct.unpack_from(f'<{segments}I', blob, h + 52)) if segments > 1 else [0]
    poses, padded = [], (turns + 3) // 4 * 4
    for s in range(segments):
        bits_of_pose, turn_bits, _, data = struct.unpack_from('<4I', blob, h + heads + 16 * s)
        sizes = blob[h + data:h + data + variable]
        near = h + data + variable
        near += near - h & 1
        moving = near + (6 * variable if segments > 1 else 0)
        moving += -(moving - h) % 4
        part = [blob[near + i // 4 * 24 + i % 4:near + i // 4 * 24 + 24:4] for i in range(turns)] if segments > 1 else []
        if segments > 1: part += [blob[near + 6 * (padded + i):near + 6 * (padded + i) + 6] for i in range(places)]
        size = [sizes[i] for i in range(turns)] + [sizes[padded + i] for i in range(places)]
        count = (begins[s + 1] if s + 1 < segments else samples) - begins[s]
        if count > samples: raise Unreadable('an animation is damaged')
        for pose in range(count):
            bit, values = moving * 8 + pose * bits_of_pose, []
            for i, n in enumerate(size):
                if n == 0:
                    p = part[i]
                    v = [(p[0] << 8 | p[1]) / 65535, (p[2] << 8 | p[3]) / 65535, (p[4] << 8 | p[5]) / 65535] if i < turns else [x / 65535 for x in struct.unpack('<3H', p)]
                else:
                    end = bit + 3 * n
                    raw = int.from_bytes(blob[bit >> 3:end + 7 >> 3], 'big') >> -end % 8
                    v = [raw >> k * n & (1 << n) - 1 for k in (2, 1, 0)]
                    bit = end
                    if n == 32: v = struct.unpack('<3f', struct.pack('<3I', *v))
                    else:
                        v = [x / ((1 << n) - 1) for x in v]
                        if segments > 1: v = [x * part[i][k + 3] / 255 + part[i][k] / 255 for k, x in enumerate(v)]
                if n != 32: v = [x * clip[i][k + 3] + clip[i][k] for k, x in enumerate(v)]
                values.append(v)
            mine, here = iter([whole(*v) for v in values[:turns]]), iter(values[turns:])
            quiet, same = iter(still), iter(stays)
            poses.append([(next(quiet) if a == 1 else next(mine) if a == 2 else (0., 0., 0., 1.), next(same) if b == 1 else next(here) if b == 2 else (0., 0., 0.))
                          for a, b in zip(*kind)])
    if len(poses) != samples: raise Unreadable('an animation is damaged')
    return names, rate, poses
