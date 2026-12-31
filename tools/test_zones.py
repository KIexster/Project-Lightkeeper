"""Realm-of-the-Nine zone rules without game data: server/zones.py."""
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'server'))
import zones  # noqa: E402


class ZoneTest(unittest.TestCase):
    def test_name_prefers_edit_name(self):
        self.assertEqual(zones.name({"Edit": {"editName": "point"}}), "point")
        self.assertEqual(zones.name({"Edit": {}}), "")

    def test_points_are_sorted_by_numeric_name(self):
        script = {
            "p20": {"Type": zones.POINT, "Edit": {"editName": "Point 20"}},
            "other": {"Type": "BatchSpawn", "Edit": {"editName": "3"}},
            "p3": {"Type": zones.POINT, "Edit": {"editName": "Point 3"}},
        }
        with patch.object(zones.missions, "script", return_value=script):
            self.assertEqual(zones.points(1), ["p3", "p20"])

    def test_the_counter_names_its_target(self):
        """The client changes its "0/3" only if it gets both numbers (seen in the game)."""
        sent, zone = {}, zones.Zone.__new__(zones.Zone)
        zone.node, zone.number = "zone00", 3
        zone.session = types.SimpleNamespace(avatar_id=b"me", set_attr=lambda eid, path, value: sent.update({path[-1]: value}))
        zone.count(1)
        self.assertEqual(sent, {"bbValueList": [1.0], "targetValueList": [3], "finishList": [0]})
        zone.count(3)
        self.assertEqual(sent, {"bbValueList": [3.0], "targetValueList": [3], "finishList": [1]})

    def test_elite_name_pattern(self):
        self.assertIsNotNone(zones.ELITES.search("Fallen_Vandal_Elite"))
        self.assertIsNotNone(zones.ELITES.search("Fallen_Knight_Boss"))
        self.assertIsNone(zones.ELITES.search("Fallen_Vandal_Normal"))

    def test_several_zone_speed_and_single_zone_speed(self):
        self.assertEqual(zones.SPEED.get(500405, zones.ONE), 1.5)
        self.assertEqual(zones.SPEED.get(500438, zones.ONE), 1.7)
        self.assertEqual(zones.SPEED.get(999999, zones.ONE), zones.ONE)

    def test_due_omits_second_phase_while_stopped(self):
        nine = Mock()
        session = Mock()
        zone = object.__new__(zones.Zone)
        zone.nine = nine
        zone.session = session
        zone.keys = ["one"]
        zone.left = [[(2.0, "first", (0.0, 0.0, 0.0), 0.0)],
                     [(60.0, "elite", (0.0, 0.0, 0.0), 0.0)]]
        zone.status = zones.STOPPED
        self.assertEqual([one for _, one in zone.due(zones.HALF)], [(2.0, "first", (0.0, 0.0, 0.0), 0.0)])

    def test_inside_requires_room_position_and_not_down(self):
        zone = object.__new__(zones.Zone)
        zone.session = types.SimpleNamespace(position=(1.0, 5.0, 1.0), crew=types.SimpleNamespace(down=False))
        zone.nine = types.SimpleNamespace()
        zone.room = 123
        zone.keys = ["point"]
        zone.at = 0
        script = {"point": {"Property": {"effectRadius": 5.0}}}
        with patch.object(zones.missions, "script", return_value=script), \
             patch.object(zones.missions, "place", return_value=(0.0, 5.0, 0.0)):
            self.assertTrue(zone.inside)
            zone.session.position = (100.0, 5.0, 100.0)
            self.assertFalse(zone.inside)
            zone.session.crew.down = True
            zone.session.position = (1.0, 5.0, 1.0)
            self.assertFalse(zone.inside)


if __name__ == '__main__':
    unittest.main()
