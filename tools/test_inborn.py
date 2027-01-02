"""Passive skill loadout behavior without game data: server/inborn.py."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path

abilities = types.ModuleType("abilities")
abilities.info = lambda skill: {"maxEnergy": 100, "useEnergy": 10} if skill == 123 else None
abilities.number = lambda value: float(value)
for name in ("cn_tarik", "combat", "corruption", "kits", "osiris", "relics", "roster"):
    sys.modules[name] = types.ModuleType(name)
sys.modules["abilities"] = abilities
sys.modules["cn_tarik"].ROLE = "cn"
sys.modules["combat"].table = lambda name: {}
sys.modules["corruption"].PASSIVE = 999
sys.modules["osiris"].ROLE = "osiris"
sys.modules["roster"].of = lambda role: role
sys.modules["roster"].ascends = lambda role: False
sys.modules["roster"].own_talents = types.SimpleNamespace(skills=lambda role: set())
sys.modules["kits"].ENERGIES = {"h104": {123: ("kinetic", 20)}}
sys.modules["relics"].AT_FIRST = ()
sys.modules["relics"].PASSIVE = "passive"
sys.modules["relics"].MASTERY = ()
sys.modules["relics"].TRAITS = ()
sys.modules["relics"].TALENTS = ()
sys.modules["relics"].HALO = ()
sys.modules["relics"].abilities = lambda role, place: (123,)
sys.modules["relics"].saved = lambda role: {}

path = Path(__file__).resolve().parent.parent / "server" / "inborn.py"
spec = importlib.util.spec_from_file_location("inborn", path)
inborn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inborn)


class InbornTest(unittest.TestCase):
    def setUp(self):
        kit = types.SimpleNamespace(role="h104", amounts={123: 20}, arrange=lambda made: None)
        session = types.SimpleNamespace(
            beginner=False,
            characters=types.SimpleNamespace(role="h104"),
            bulwark=types.SimpleNamespace(data=None),
            relics=types.SimpleNamespace(saved=lambda role: {}, levels={"h104": {"passive": 1}},
                                        MASTERY=(), TRAITS=(), TALENTS=(), HALO=()),
            traits=types.SimpleNamespace(kit=kit),
        )
        self.system = inborn.Inborn(session)
        self.system.session.relics.saved = lambda role: {"reliquaryData": {"levelData": {1: 1}}}

    def test_as_list_accepts_only_one_or_list(self):
        self.assertEqual(inborn.as_list(123), [123])
        self.assertEqual(inborn.as_list([123, 124]), [123, 124])
        self.assertEqual(inborn.as_list(None), [])

    def test_reset_clears_active_cids(self):
        self.system.cids[123] = 10900000
        self.system.reset()
        self.assertEqual(self.system.cids, {})

    def test_energies_only_add_wanted_passives(self):
        slots = {}
        self.system.energies(slots)
        self.assertEqual(slots["kinetic"]["skillID"], 123)
        self.assertEqual(slots["kinetic"]["curEnergy"], 20)


if __name__ == "__main__":
    unittest.main()
