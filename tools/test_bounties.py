"""Bounty condition and day rules without game data: server/bounties.py."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

combat = types.ModuleType("combat")
combat.table = lambda name: {}
enemies = types.ModuleType("enemies")
enemies.RACES = {"Fallen": 1}
gate = types.ModuleType("gate")
gate.SEASON = 1
gate.DB = types.SimpleNamespace(save=lambda: None)
rewards = types.ModuleType("rewards")
rewards.today = lambda: 100
rewards.weighted = lambda choices, field: choices[0]
sys.modules["combat"] = combat
sys.modules["enemies"] = enemies
sys.modules["gate"] = gate
sys.modules["rewards"] = rewards

path = Path(__file__).resolve().parent.parent / "server" / "bounties.py"
spec = importlib.util.spec_from_file_location("bounties", path)
bounties = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bounties)


class BountiesTest(unittest.TestCase):
    def test_holds_distance_means_at_least_wanted(self):
        self.assertTrue(bounties.holds("distance", 10.0, 12.0))
        self.assertFalse(bounties.holds("distance", 10.0, 9.0))

    def test_holds_near_means_within_wanted_monster_distance(self):
        want = {"Monster": 5.0}
        self.assertTrue(bounties.holds("inEntityNear", want, 4.0))
        self.assertFalse(bounties.holds("inEntityNear", want, 6.0))

    def test_equal_and_special_fields(self):
        self.assertTrue(bounties.holds("elementType", 2, 2))
        self.assertFalse(bounties.holds("elementType", 2, 3))
        self.assertTrue(bounties.holds("killNum", 99, 1))

    def test_level_starts_at_zero_without_thresholds(self):
        session = types.SimpleNamespace(avatar={"bounties": {"xp": 0}})
        system = bounties.Bounties(session)
        with patch.object(bounties, "table", return_value={}):
            level, levels = system.level()
        self.assertEqual(level, 0)
        self.assertEqual(levels, {})


if __name__ == "__main__":
    unittest.main()
