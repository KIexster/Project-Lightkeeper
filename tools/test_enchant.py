"""Relic Enchantment behavior without game data: server/enchant.py."""
import os
import sys
import types
import unittest
import importlib.util
from pathlib import Path
from unittest.mock import patch

combat = types.ModuleType('combat')
combat.table = lambda name: {}
gate = types.ModuleType('gate')
gate.PROP_AMAP = 1
gate.DB = types.SimpleNamespace(save=lambda: None)
gate.game_table = lambda name: {}
relics = types.ModuleType('relics')
relics.price = lambda name: 0
rewards = types.ModuleType('rewards')
rewards.STONE = 'stone'
for name, module in (('combat', combat), ('gate', gate), ('relics', relics), ('rewards', rewards)):
    sys.modules[name] = module

path = Path(__file__).resolve().parent.parent / 'server' / 'enchant.py'
spec = importlib.util.spec_from_file_location('enchant', path)
enchant = importlib.util.module_from_spec(spec)
spec.loader.exec_module(enchant)


class EnchantTest(unittest.TestCase):
    def setUp(self):
        self.session = types.SimpleNamespace(
            avatar={'teamLevel': 100},
            avatar_id=b'avatar',
            characters=types.SimpleNamespace(role='h104'),
            set_attr=lambda *args, **kwargs: None,
            entity_call=lambda *args, **kwargs: None,
            log=lambda *args, **kwargs: None,
        )
        self.enchant = enchant.Enchant(self.session)

    def test_initial_state_has_three_elements_and_four_places_per_slot(self):
        state = self.enchant.state
        self.assertEqual(set(state['data']), {'1', '2', '3'})
        for slots in state['data'].values():
            self.assertEqual(set(slots), {'1', '21', '22'})
            for places in slots.values():
                self.assertEqual(len(places), 4)

    def test_locked_below_team_level(self):
        self.session.avatar['teamLevel'] = 99
        self.assertFalse(self.enchant.open)

    def test_factor_is_one_without_shards(self):
        with patch.object(self.enchant, 'slot', return_value=[]):
            self.assertEqual(self.enchant.factor('superAbility'), 1.0)

    def test_factor_always_and_alike_apply(self):
        with patch.object(self.enchant, 'slot', return_value=[
            {'quality': 3, 'modules': [2811]},
            {'quality': 3, 'modules': [2811]},
        ]), patch.object(enchant, 'shards', return_value={
            2811: {'element': 1, 'skillID': '2811', 'value': [0.25]},
        }), patch.object(self.enchant, 'element', return_value=1):
            self.enchant.role = 'h104'
            self.assertAlmostEqual(self.enchant.factor('superAbility'), 1.01 + 0.50)

    def test_power_sums_scores_and_quality_scores(self):
        state = self.enchant.state
        state['data']['1']['1'] = [
            {'quality': 3, 'modules': [2811]},
            {'quality': 4, 'modules': [2811]},
            {'quality': 3, 'modules': [2811]},
            {'quality': 3, 'modules': [2811]},
        ]
        with patch.object(self.enchant, 'element', return_value=1), patch.object(
            enchant, 'shards', return_value={2811: {'baseScore': 10}}
        ):
            self.assertEqual(self.enchant.power('h104'), 340)


if __name__ == '__main__':
    unittest.main()
