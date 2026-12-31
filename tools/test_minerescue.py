"""The ride at the beginning of Mine Rescue (server/minerescue.py), without the game: python -I tools/test_minerescue.py. Needs your own runtime/tables and
the level script story_m7saladin; without them it says so and ends."""
import math
import os
import sys
import unittest

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
import simfight  # noqa: E402, F401
import minerescue  # noqa: E402
import missions  # noqa: E402

STORY = missions.plan(minerescue.MISSION)


@unittest.skipUnless(STORY, "the level script story_m7saladin is missing")
class Ride(unittest.TestCase):
    def setUp(self):
        self.ride = [step for step in STORY if step.get("range") == minerescue.RIDING]

    def test_it_begins_where_the_level_says(self):
        born, = (missions.place(thing) for thing in missions.script(minerescue.MISSION).values() if thing["Type"] == missions.BORN)
        self.assertEqual(tuple(missions.begin(minerescue.MISSION)[0]), tuple(born))
        self.assertLess(math.dist(born, self.ride[0]["at"]), 200)  # it was 860 metres when he began at the mine

    def test_every_place_is_further_on_the_way(self):
        mine = STORY[STORY.index(self.ride[-1]) + 1]["at"]
        away = [math.dist(place, mine) for place in (missions.begin(minerescue.MISSION)[0], *(step["at"] for step in self.ride))]
        self.assertEqual(len(self.ride), 4)
        self.assertEqual(away[1:], sorted(away[1:], reverse=True))

    def test_the_first_place_counts_from_the_ground_below_it(self):
        x, y, z = self.ride[0]["at"]
        self.assertLess(math.dist((x + 20, y - 17, z), self.ride[0]["at"]), self.ride[0]["range"])

    def test_who_dies_on_the_way_does_not_begin_again(self):
        for step in self.ride[1:]:
            self.assertLess(math.dist(step["back"][0], step["at"]), 310)
        self.assertNotEqual(self.ride[3]["back"], self.ride[0]["back"])


if __name__ == "__main__":
    unittest.main()
