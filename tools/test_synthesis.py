"""Synthesis limits and escalating prices without game data: server/synthesis.py."""
import collections
import importlib.util
import sys
import types
import unittest
from pathlib import Path

combat = types.ModuleType("combat")
combat.table = lambda name: {}
gate = types.ModuleType("gate")
gate.DB = types.SimpleNamespace(save=lambda: None)
rewards = types.ModuleType("rewards")
rewards.fits = lambda item: True
rewards.STONE = "stone"
shops = types.ModuleType("shops")
shops.LIFE, shops.MONTH, shops.WEEK = 1, 2, 3
shops.period = lambda span: span
for name, module in (("combat", combat), ("gate", gate), ("rewards", rewards), ("shops", shops)):
    sys.modules[name] = module

path = Path(__file__).resolve().parent.parent / "server" / "synthesis.py"
spec = importlib.util.spec_from_file_location("synthesis", path)
synthesis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(synthesis)


class SynthesisTest(unittest.TestCase):
    def setUp(self):
        synthesis.combat.table = lambda name: {
            "ItemComposeData": {
                "7": {"composeItemID": 123, "cost1": 1001, "costNum1": 2,
                      "costCurrency": 2001, "costCurrencyNum": 10,
                      "countType": 3, "resetType": 3, "limitNum": 5},
            },
            "ComposeMaterialData": {
                "7": {"2": {"costNum1": 4}},
            },
        }.get(name, {})

    def test_recipe_price_rises_at_material_step(self):
        synthesis.combat.table = lambda name: {
            "ItemComposeData": {
                "7": {"composeItemID": 123, "cost1": 1001, "costNum1": 2,
                      "costCurrency": 2001, "costCurrencyNum": 10},
            },
            "ComposeMaterialData": {
                "7": {"2": {"costNum1": 4}},
            },
        }.get(name, {})
        self.assertEqual(synthesis.price(7, 1), collections.Counter({1001: 2, 2001: 10}))
        self.assertEqual(synthesis.price(7, 2), collections.Counter({1001: 4, 2001: 10}))

    def test_made_is_zero_after_period_changes(self):
        session = types.SimpleNamespace(avatar={"made": {"7": {"week": [3, 4]}}})
        synthesis.shops.period = lambda span: 5 if span == 3 else span
        system = synthesis.Synthesis(session)
        self.assertEqual(system.made(7, 3), 0)
        synthesis.shops.period = lambda span: 4 if span == 3 else span
        self.assertEqual(system.made(7, 3), 3)

    def test_make_rejects_over_weekly_limit(self):
        spent = []
        session = types.SimpleNamespace(
            avatar={"made": {"7": {"week": [4, 3]}}},
            conditions=types.SimpleNamespace(unlocked=lambda cond: True),
            rewards=types.SimpleNamespace(
                spend=lambda cost: spent.append(cost) or True,
                give=lambda **kwargs: None,
            ),
            avatar_id=b"avatar",
            set_attr=lambda *args, **kwargs: None,
            log=lambda *args, **kwargs: None,
        )
        synthesis.shops.period = lambda span: 3
        system = synthesis.Synthesis(session)
        system.make(7, 2)
        self.assertEqual(spent, [])
        self.assertEqual(session.avatar["made"]["7"]["week"], [4, 3])


if __name__ == "__main__":
    unittest.main()
