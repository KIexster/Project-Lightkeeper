"""Shared public-event carried weapons without game data: server/carried.py."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path

combat = types.ModuleType("combat")
combat.weak_spots = lambda prefab: ()
strikes = types.ModuleType("strikes")
strikes.HAND = "kinetic"
strikes.arm = lambda *args, **kwargs: "weapon-slot"
strikes.disarm = lambda *args, **kwargs: None
strikes.usable = lambda *args, **kwargs: {}
for name, module in (("combat", combat), ("strikes", strikes)):
    sys.modules[name] = module

path = Path(__file__).resolve().parent.parent / "server" / "carried.py"
spec = importlib.util.spec_from_file_location("carried", path)
carried = importlib.util.module_from_spec(spec)
spec.loader.exec_module(carried)


class CarriedTest(unittest.TestCase):
    class One:
        pass

    def setUp(self):
        self.session = types.SimpleNamespace(
            combat=types.SimpleNamespace(dead=False),
            ammo={"kinetic": ["gun", "weapon", 30, 30]},
            position=(0.0, 0.0, 0.0),
            set_props=lambda *args, **kwargs: None,
            remove_entity=lambda eid: None,
            create_in_space=lambda *args, **kwargs: "item-eid",
        )
        self.one = self.One()
        self.one.session = self.session
        self.front = types.SimpleNamespace(crowds=[], weapon=None)
        self.carried = carried.Carried(self.front)
        self.carried.FORM = "10016"
        self.carried.SCRIPT = "script"
        self.carried.LOOKS = "looks"
        self.carried.PICK_UP = 186

    def test_drop_is_visible_and_used_at_reach(self):
        now = 100.0
        self.session.ammo = {}
        self.carried.drop((0.0, 0.0, 0.0), now)
        thing = self.carried.lying[0]
        eid = "item-eid"
        thing.things[self.one] = eid
        self.one.takes_part = lambda: True
        self.one.session.position = (1.0, 0.0, 0.0)
        self.assertTrue(self.carried.used(self.one, eid))
        self.assertIn(self.one, self.carried.held)

    def test_dead_player_cannot_take(self):
        self.carried.drop((0.0, 0.0, 0.0), 100.0)
        thing = self.carried.lying[0]
        eid = "item-eid"
        thing.things[self.one] = eid
        self.one.takes_part = lambda: True
        self.session.combat.dead = True
        self.assertTrue(self.carried.used(self.one, eid))
        self.assertNotIn(self.one, self.carried.held)

    def test_unrelated_entity_is_not_taken(self):
        self.one.takes_part = lambda: True
        self.assertFalse(self.carried.used(self.one, "not-a-dropped-item"))

    def test_timeout_removes_dropped_item(self):
        self.carried.drop((0.0, 0.0, 0.0), 100.0)
        self.carried.rot(146.0)
        self.assertEqual(self.carried.lying, [])


if __name__ == "__main__":
    unittest.main()
