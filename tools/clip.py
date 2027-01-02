"""Puts a movement of a Bungie skeleton (Marathon, Destiny) on a new character: emote.dat for the world, preview.dat for the character screen
(docs/new-characters.md). The clip is a .npz with P (places), Q (turns, xyzw), bind (4x4 at rest) and names (FNV-1 of the bones), a frame each
thirtieth of a second, +Y up and +Z forward. body.glb has the skeleton at rest that body.osm was made with, +X forward. Needs numpy.

python -I tools/clip.py clip.npz body.glb body.osm --emote emote.dat [--preview preview.dat]

Movements taken out of a game stay on the PC of the player: never in the repository."""
import argparse, json, struct
import numpy as np

SLOTS = {"b_pelvis": 48, "b_spine_1": 4, "b_spine_2": 28, "b_spine_3": 42, "b_neck_1": 66, "b_neck_2": 13, "b_head": 12}  # own_body.c, osiris_preview.py
for side, arm, leg, finger in (("l", (63, 49, 52, 27), (65, 39, 20, 60), (16, 0, 10, 24, 3, 26, 14, 46, 36, 40, 62, 58, 17, 18, 64)),
                               ("r", (59, 22, 21, 25), (5, 11, 33, 41), (55, 2, 23, 7, 51, 47, 19, 50, 31, 9, 43, 1, 15, 34, 54))):
    SLOTS |= {f"b_{side}_{l}": s for l, s in zip(("clav", "upperarm", "forearm", "hand", "thigh", "calf", "foot", "toe"), arm + leg)}
    SLOTS |= {f"b_{side}_{n}_{1 + k}": finger[3 * i + k] for i, n in enumerate(("index", "middle", "pinky", "ring", "thumb")) for k in range(3)}
PARENT = {"b_spine_1": "b_pelvis", "b_spine_2": "b_spine_1", "b_spine_3": "b_spine_2", "b_neck_1": "b_spine_3", "b_neck_2": "b_neck_1", "b_head": "b_neck_2"}
NEXT = {}
for s in "lr":
    chain = [f"b_{s}_{x}" for x in ("clav", "upperarm", "forearm", "hand")]
    PARENT |= dict(zip(chain, ["b_spine_3"] + chain))
    legs = [f"b_{s}_{x}" for x in ("thigh", "calf", "foot", "toe")]
    PARENT |= dict(zip(legs, ["b_pelvis"] + legs))
    NEXT |= dict(zip(chain[1:], chain[2:])) | {chain[3]: f"b_{s}_middle_1"}
    for f in ("index", "middle", "pinky", "ring", "thumb"):
        PARENT |= {f"b_{s}_{f}_1": chain[3], f"b_{s}_{f}_2": f"b_{s}_{f}_1", f"b_{s}_{f}_3": f"b_{s}_{f}_2"}
        NEXT |= {f"b_{s}_{f}_1": f"b_{s}_{f}_2", f"b_{s}_{f}_2": f"b_{s}_{f}_3"}
ORDER = ["b_pelvis"]
while len(ORDER) < len(SLOTS): ORDER += [b for b in SLOTS if b not in ORDER and PARENT.get(b) in ORDER]
FACE = np.diag([-1., 1, -1])                       # clip: +Z forward -> ours: -Z forward
GLB = np.array([[0, 0, 1.], [0, 1, 0], [-1, 0, 0]])  # glb: +X forward -> ours


def fnv(s):
    h = 0x811c9dc5
    for c in s.encode(): h = (h * 16777619 & 0xffffffff) ^ c
    return h


def rotations(q):
    x, y, z, w = np.moveaxis(q / np.linalg.norm(q, axis=-1, keepdims=True), -1, 0)
    return np.stack([1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w), 2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w), 2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)], -1).reshape(*x.shape, 3, 3)


def swing(a, b):
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v, c = np.cross(a, b), a @ b
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


def joints(path):
    d = open(path, "rb").read()
    n, = struct.unpack_from("<I", d, 12)
    g, raw = json.loads(d[20:20 + n]), d[28 + n:]
    skin = g["skins"][0]
    a = g["accessors"][skin["inverseBindMatrices"]]
    m = np.frombuffer(raw, "<f4", 16 * a["count"], g["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, 4, 4).transpose(0, 2, 1)
    at = {g["nodes"][j]["name"]: GLB @ np.linalg.inv(i)[:3, 3] for j, i in zip(skin["joints"], m)}
    return {b: at[struct.pack("<I", fnv(b)).hex().upper()] for b in SLOTS}


def retarget(z, ours):
    names = [str(n) for n in z["names"]]
    ix = {b: names.index("%X" % fnv(b)) for b in SLOTS}
    bind = z["bind"]
    theirs = {b: FACE @ bind[i][:3, 3] for b, i in ix.items()}
    R0 = {b: bind[i][:3, :3] / np.cbrt(np.linalg.det(bind[i][:3, :3])) for b, i in ix.items()}
    Q, P = rotations(z["Q"].astype(float)), z["P"].astype(float) @ FACE
    fix, R, T = {}, {}, {}
    for b in ORDER:
        fix[b] = swing(ours[NEXT[b]] - ours[b], theirs[NEXT[b]] - theirs[b]) if b in NEXT else fix[PARENT[b]] if b[-2:] == "_3" and b[2] in "lr" and b[3] == "_" else np.eye(3)
        R[b] = FACE @ (Q[:, ix[b]] @ R0[b].T) @ FACE @ fix[b]
        p = PARENT.get(b)
        T[b] = P[:, ix[b]] + ours[b] - theirs[b] if not p else T[p] + R[p] @ (ours[b] - ours[p])
    m = np.tile(np.eye(4)[:3], (len(P), 68, 1, 1))
    for b, s in SLOTS.items():
        m[:, s, :, :3], m[:, s, :, 3] = R[b], T[b] - R[b] @ ours[b]
    off = {b: float(np.linalg.norm(T[b] - P[:, ix[b]], axis=-1).max()) for b in ("b_head", "b_l_hand", "b_r_hand", "b_l_foot", "b_r_foot")}
    return m, off


def covered(body):
    """The bones that move a vertex of the body have to be in the clip."""
    with open(body, "rb") as f:
        head = np.frombuffer(f.read(32), "<u4")
        v = np.frombuffer(f.read(int(head[2]) * 44), np.uint8).reshape(-1, 44)
    if missing := set(v[:, 32:36][v[:, 36:40] > 0].tolist()) - set(SLOTS.values()):
        raise SystemExit(f"{body} uses bones that a clip does not move: {sorted(missing)}")


def check(m, fps, most):
    if not (2 <= len(m) <= most and 1 <= fps <= 60 and np.isfinite(m).all() and abs(m).max() <= 10):
        raise SystemExit(f"the loader would refuse this clip: {len(m)} frames (at most {most}), {fps} FPS, largest number {abs(m).max():.1f}")


def write_emote(path, m, fps, ours):  # read_clip() of own_clip.c
    check(m, fps, 1800)
    rest = np.zeros((68, 3), "<f4")
    for bone, slot in SLOTS.items():
        rest[slot] = ours[bone]
    with open(path, "wb") as f:
        f.write(struct.pack("<3I", 0x3143574F, len(m), fps) + rest.tobytes() + m.astype("<f4").tobytes())


def write_preview(path, m, fps):  # read_preview() of own_body.c
    check(m, fps, 600)
    with open(path, "wb") as f:
        f.write(struct.pack("<5I", 0x3157504F, len(m), fps, 3, 3) + m.astype("<f4").tobytes())
        f.write(struct.pack("<8f8BI", 0, 0, 0, 0, 1, 0, 0, 0, 25, 0, 0, 0, 255, 0, 0, 0, 0) * 3 + struct.pack("<3I", 0, 1, 2))  # nothing in the hand


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    for n in ("clip", "glb", "body"): a.add_argument(n)
    a.add_argument("--fps", type=int, default=30); a.add_argument("--emote"); a.add_argument("--preview")
    a = a.parse_args()
    covered(a.body)
    ours = joints(a.glb)
    m, off = retarget(np.load(a.clip, allow_pickle=False), ours)
    if a.emote: write_emote(a.emote, m, a.fps, ours)
    if a.preview: write_preview(a.preview, m, a.fps)
    print(f"{len(m)} frames, {len(m) / a.fps:.1f} s. Farthest from the clip, in cm:", {k: round(100 * v, 1) for k, v in off.items()})
