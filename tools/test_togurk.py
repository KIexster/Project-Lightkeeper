"""python -I tools/test_togurk.py: the hot ground in the room of Tog'urk (The Foundry, server/foundry.py). Needs the prepared level scripts."""
import math
import os
import sys
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import gate  # noqa: E402,F401
import courses  # noqa: E402
import missions  # noqa: E402


class HotGround(unittest.TestCase):
    def heat(self, dungeon):
        """All three Stabilizers have burst. Returns the step, and the spots that are hot."""
        step = next(step for step in missions.plan(dungeon) if "bursts" in step)
        acts = types.SimpleNamespace(hot=[], set=lambda *args: None, scorch=lambda: self.scorched.append(1))
        acts.session, self.scorched = types.SimpleNamespace(acts=acts, dungeon=dungeon), []
        for shows in step["bursts"].values():
            courses.Acts.heat(acts, *shows)
        self.assertEqual(self.scorched, [1])  # one clock for all of them
        return step, acts

    def burns(self, acts, spot):
        """Whether it hurts somebody who stands there."""
        hurt, one = [], types.SimpleNamespace(position=spot)
        one.combat = types.SimpleNamespace(wound=lambda *args: hurt.append(args))
        acts.session.crew = types.SimpleNamespace(guests=[one], empty=True, standing=lambda: [one])
        with patch.object(courses.asyncio, "get_running_loop", lambda: types.SimpleNamespace(call_later=lambda *args: None)):
            courses.Acts.scorch(acts)
        return bool(hurt)

    def test_where(self):
        for dungeon in 300601, 300602:
            step, acts = self.heat(dungeon)
            self.assertEqual(len(acts.hot), 15)
            things = missions.script(dungeon)
            for _, shows, *_ in step["bursts"].values():
                self.assertTrue(self.burns(acts, missions.place(things[shows])), shows)  # where one sees it
            for step in missions.plan(dungeon)[-4:]:
                acts.step, (x, y, z) = step, step["back"][0]  # where he comes back, and two who come back side by side
                for spot in (x, y, z), (x + 2, y, z), (x - 2, y, z), (x, y, z + 2), (x, y, z - 2):
                    self.assertFalse(self.burns(acts, spot), spot)

    def test_the_boss_can_be_reached(self):
        for dungeon in 300601, 300602:
            _, acts = self.heat(dungeon)
            (x, y, z), _ = missions.plan(dungeon)[-1]["back"]
            (u, v, w) = missions.plan(dungeon)[-1]["enemies"][0][1]
            steps = int(math.hypot(u - x, w - z))
            self.assertFalse([n for n in range(steps + 1) if self.burns(acts, (x + (u - x) * n / steps, y + (v - y) * n / steps, z + (w - z) * n / steps))])


if __name__ == "__main__":
    unittest.main()
