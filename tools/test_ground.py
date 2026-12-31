"""Ground map behavior without game data: server/ground.py."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'server'))
import ground  # noqa: E402


class GroundTest(unittest.TestCase):
    def test_level_rejects_ledges_and_accepts_slopes(self):
        self.assertTrue(ground.level((0.0, 1.0, 0.0), (10.0, 2.0, 0.0)))
        self.assertFalse(ground.level((0.0, 1.0, 0.0), (10.0, 4.0, 0.0)))

    def test_learn_and_knows_flat_ground(self):
        earth = ground.Ground()
        earth.learn((0.0, 1.0, 0.0), (4.0, 1.0, 0.0))
        self.assertTrue(earth.knows((0.0, 1.0, 0.0), (4.0, 1.0, 0.0)))

    def test_learn_beside_does_not_overwrite_existing_height(self):
        earth = ground.Ground()
        earth.heights[(0, 0)] = 7.0
        earth.learn((0.0, 1.0, 0.0), (2.0, 1.0, 0.0), beside=1)
        self.assertEqual(earth.heights[(0, 0)], 7.0)

    def test_near_and_way(self):
        earth = ground.Ground()
        earth.learn((0.0, 0.0, 0.0), (4.0, 0.0, 0.0), beside=1)
        earth.learn((4.0, 0.0, 0.0), (4.0, 0.0, 4.0), beside=1)
        self.assertIsNotNone(earth.near((1.0, 0.0, 1.0)))
        way = earth.way((0.0, 0.0, 0.0), (4.0, 0.0, 4.0))
        self.assertIsNotNone(way)
        self.assertEqual(way[-1], [4.0, 0.0, 4.0])

    def test_lanes_deduplicates_spots_and_limits_neighbors(self):
        spots = [(0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 0.0, 0.0)]
        lanes = ground.lanes(spots, most=1, far=5.0)
        self.assertIn(((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)), lanes)
        self.assertLessEqual(len(lanes), 4)


if __name__ == '__main__':
    unittest.main()
