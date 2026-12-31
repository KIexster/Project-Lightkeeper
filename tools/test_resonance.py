"""Exotic Resonance state without game data: server/resonance.py."""
import collections
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

combat = types.ModuleType("combat")
combat.table = lambda name: {}
gate = types.ModuleType("gate")
gate.PROP_AMAP, gate.PROP_INT = 1, 2
gate.DB = types.SimpleNamespace(save=lambda: None)
relics = types.ModuleType("relics")
relics.price = lambda item: collections.Counter()
rewards = types.ModuleType("rewards")
rewards.numbers = lambda data: data
weaponry = types.ModuleType("weaponry")
weaponry.FAR, weaponry.CLOSE = "far", "close"
for name, module in (("combat", combat), ("gate", gate), ("relics", relics), ("rewards", rewards), ("weaponry", weaponry)):
    sys.modules[name] = module

path = Path(__file__).resolve().parent.parent / "server" / "resonance.py"
spec = importlib.util.spec_from_file_location("resonance", path)
resonance = importlib.util.module_from_spec(spec)
spec.loader.exec_module(resonance)


class ResonanceTest(unittest.TestCase):
    def setUp(self):
        self.session = types.SimpleNamespace(
            avatar={"resonance": {"slots": {}, "wash": {}, "tries": {}}},
            avatar_id=b"avatar",
            weapons={"uid": {"weaponID": "weapon", "level": 100}},
            relics=types.SimpleNamespace(measure=lambda: None),
            season=types.SimpleNamespace(check=lambda: None),
            set_attr=lambda *args, **kwargs: None,
            empty_list=lambda *args, **kwargs: None,
            log=lambda *args, **kwargs: None,
            rewards=types.SimpleNamespace(spend=lambda cost: True),
        )
        self.resonance = resonance.Resonance(self.session)

    def test_tier_unlock_is_rejected_when_slot_is_unknown(self):
        with patch.object(resonance, "weapon_row", return_value={"WeaponType": 1}):
            self.resonance.unlock("weapon", 99)
        self.assertEqual(self.resonance.state["slots"], {})

    def test_upgrade_does_not_cross_tier_cap(self):
        weapon = "weapon"
        self.resonance.state["slots"][weapon] = {
            "1": {"isUnlocked": True, "starLevel": 3, "fixedAffix": {}, "randomAffixList": []}
        }
        spent = []
        self.session.rewards.spend = lambda cost: spent.append(cost) or True
        self.resonance.upgrade(weapon, resonance.HARMONIC)
        self.assertEqual(spent, [])

    def test_keep_stores_attribute_and_persists(self):
        weapon = "weapon"
        one = {"isUnlocked": True, "starLevel": 1, "fixedAffix": {}, "randomAffixList": []}
        self.resonance.keep(weapon, resonance.HARMONIC, one)
        self.assertEqual(self.resonance.slot(weapon, resonance.HARMONIC), one)

    def test_only_attributes_that_are_there_can_be_locked(self):
        weapon, spent = "weapon", []
        have = [{"affixId": 1, "value": 1}, {"affixId": 2, "value": 2}]
        self.resonance.state["slots"][weapon] = {"1": {"isUnlocked": True, "starLevel": 1, "fixedAffix": {}, "randomAffixList": have}}
        self.session.rewards.spend = lambda cost: spent.append(cost[resonance.ANCHOR])  # and he does not have it
        with patch.object(resonance.relics, "price", return_value=resonance.collections.Counter(), create=True):
            for locked in [-1], [5], ["0"], [True], [0]:
                self.resonance.wash(weapon, 1, locked)
        self.assertEqual(spent, [resonance.ANCHORS[0]] * 4 + [resonance.ANCHORS[1]])

    def test_take_applies_pending_wash(self):
        weapon = "weapon"
        original = {"isUnlocked": True, "starLevel": 1, "fixedAffix": {}, "randomAffixList": [{"affixId": 1, "value": 1}]}
        rolled = [{"affixId": 2, "value": 2}]
        self.resonance.state["slots"][weapon] = {str(resonance.HARMONIC): original}
        self.resonance.state["wash"][weapon] = {str(resonance.HARMONIC): rolled}
        self.resonance.take(weapon, resonance.HARMONIC)
        self.assertEqual(self.resonance.slot(weapon, resonance.HARMONIC)["randomAffixList"], rolled)


if __name__ == "__main__":
    unittest.main()
