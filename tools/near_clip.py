"""python -I tools/near_clip.py CLIP.npz body.glb GRIPS.json NAME OUT.dat [--gun BONE] [--fps N] [--slow FRAME,RATE] [--until SECONDS]: a movement of the arms
and the gun in first person, for a Super with "shots" or for the first ability (docs/new-characters.md).

The clip is as for clip.py, of a skeleton that has the bones of the body and that of a gun as well (--gun: its number, 8 hex digits). The arms go just where the clip has
them, so that they fit to the gun. From FRAME on it can be slower, and its last pose can stay until SECONDS, for as long as the game's own ability lasts. The gun is one more bone (GUN) for gun.osm as super_gun.py has made it with the same GRIPS.json and NAME. The file is like emote.dat.
Movements taken out of a game stay on the PC of the player: never in the repository."""
import argparse
import json
import os
import sys

import numpy as np

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # behind the others: dis.py is there
import clip  # noqa: E402

GUN = 6  # a bone that a body does not use (own_clip.h)
AXES = np.array([[0., 0, 1], [1, 0, 0], [0, 1, 0]])  # the gun in its file (+Z ahead, +Y up) -> its bone (+X ahead, +Z up)


def near(z, ours, rest, bone):
    m, _ = clip.retarget(z, ours)
    names = [str(n) for n in z["names"]]
    places, turns = z["P"].astype(float) @ clip.FACE, clip.rotations(z["Q"].astype(float))
    for b, slot in clip.SLOTS.items():  # where the clip has the joint, and not where the lengths of our body would bring it
        m[:, slot, :, 3] = places[:, names.index("%X" % clip.fnv(b))] - m[:, slot, :, :3] @ ours[b]
    g = names.index(bone)
    held = np.tile(np.eye(4), (len(m), 1, 1))
    held[:, :3, :3], held[:, :3, 3] = clip.FACE @ turns[:, g] @ AXES, places[:, g]
    m[:, GUN] = (held @ np.linalg.inv(rest))[:, :3]
    return m


def slower(m, frame, rate):
    at = np.r_[np.arange(frame), np.arange(frame, len(m) - 1, rate), len(m) - 1.]
    a = np.minimum(at.astype(int), len(m) - 2)
    part = (at - a)[:, None, None, None]
    return m[a] * (1 - part) + m[a + 1] * part  # the frames are close enough together for that


def main():
    a = argparse.ArgumentParser()
    for name in ("clip", "glb", "grips", "name", "out"):
        a.add_argument(name)
    a.add_argument("--gun", default="C410084A")
    a.add_argument("--fps", type=int, default=30)
    a.add_argument("--slow", type=lambda s: s.split(","))
    a.add_argument("--until", type=float, default=0)
    a = a.parse_args()
    ours = clip.joints(a.glb)
    with open(a.grips, encoding="utf-8") as file:
        rest = np.array(json.load(file)[a.name]["to_body_rest"], float)
    m = near(np.load(a.clip, allow_pickle=False), ours, rest, a.gun)
    if a.slow:
        m = slower(m, int(a.slow[0]), float(a.slow[1]))
    m = np.concatenate([m, np.repeat(m[-1:], max(0, round(a.until * a.fps) + 1 - len(m)), 0)])
    clip.SLOTS["gun"] = GUN  # from here on it is a bone like the others
    ours["gun"] = rest[:3, 3]
    clip.write_emote(a.out, m, a.fps, ours)
    print(f"{a.out}: {len(m)} frames")


if __name__ == "__main__":
    main()
