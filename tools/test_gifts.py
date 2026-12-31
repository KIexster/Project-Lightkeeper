"""Realm of the Nine gift behavior without game data: server/gifts.py."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path

combat = types.ModuleType("combat")
combat.table = lambda name: {}
prologue = types.ModuleType("prologue")
prologue.KEY_HIT_POS = "hit"
sys.modules["combat"] = combat
sys.modules["prologue"] = prologue

path = Path(__file__).resolve().parent.parent / "server" / "gifts.py"
spec = importlib.util.spec_from_file_location("gifts", path)
gifts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gifts)


class GiftsTest(unittest.TestCase):
    def setUp(self):
        self.session = types.SimpleNamespace(
            nine=types.SimpleNamespace(perks={}),
            equipped={},
            slot=None,
            weapons={},
            characters=types.SimpleNamespace(role="h104"),
            position=(0.0, 0.0, 0.0),
            places={"enemy": (1.0, 0.0, 0.0)},
            monsters={"enemy": 100},
            full={"enemy": 100},
            combat=types.SimpleNamespace(
                life={"hp": 100, "shield": 50},
                full={"hp": 100, "shield": 50},
                dead=False,
            ),
            abilities=types.SimpleNamespace(place=lambda how: ""),
        )
        self.gifts = gifts.Gifts(self.session)

    def test_poison_mark_stacks_are_capped(self):
        mark = self.gifts.mark("enemy", gifts.POISON, 5.0, stacks=20)
        self.assertEqual(mark.stacks, gifts.MOST)

    def test_mark_expires_when_time_passes(self):
        now = 10.0
        mark = self.gifts.mark("enemy", gifts.BURN, 2.0)
        mark.until = now
        self.assertIsNone(self.gifts.has("enemy", gifts.BURN, now + 0.1))

    def test_guard_and_rested_defaults_without_gifts(self):
        self.assertEqual(self.gifts.guard, 1.0)
        self.assertEqual(self.gifts.rested, 1.0)

    def test_no_gifts_do_not_change_damage_multiplier(self):
        enemy = types.SimpleNamespace(pos=(1.0, 0.0, 0.0))
        self.assertEqual(self.gifts.stronger("enemy", enemy, False, None), 1.0)


if __name__ == "__main__":
    unittest.main()
