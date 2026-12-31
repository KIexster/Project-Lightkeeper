"""Orb behavior without game data: server/orbs.py."""
import os
import sys
import types
import unittest
import importlib.util
from pathlib import Path
from unittest.mock import patch

strikes = types.ModuleType('strikes')
strikes.usable = lambda *args, **kwargs: {}
strikes.arm = lambda *args, **kwargs: 'weapon-slot'
strikes.disarm = lambda *args, **kwargs: None
sys.modules['strikes'] = strikes

path = Path(__file__).resolve().parent.parent / 'server' / 'orbs.py'
spec = importlib.util.spec_from_file_location('orbs', path)
orbs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(orbs)


class OrbTest(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.clock = patch.object(orbs.time, 'monotonic', side_effect=lambda: self.now)
        self.clock.start()
        self.addCleanup(self.clock.stop)
        self.created = []
        self.removed = []
        self.props = {}
        self.session = types.SimpleNamespace(
            create_in_space=lambda kind, props, spot: self.created.append((kind, props, spot)) or 'orb-eid',
            remove_entity=lambda eid: self.removed.append(eid),
            set_props=lambda eid, props: self.props.update(props),
        )

    def test_lie_take_fly_and_land(self):
        with patch.object(strikes, 'arm', return_value='weapon-slot'), \
             patch.object(strikes, 'disarm') as disarm:
            orb = orbs.Orb(self.session, 1, (0.0, 0.0, 0.0), lambda enemy: True)
            self.assertEqual(orb.until, float('inf'))
            orb.take()
            self.assertEqual(orb.holder, self.session)
            self.assertEqual(orb.own, 'weapon-slot')
            orb.fly((1.0, 1.0, 1.0))
            self.assertTrue(orb.flies)
            disarm.assert_called_once()
            orb.land((2.0, 1.0, 2.0), enemy='enemy')
            self.assertIn('orb-eid', self.removed)

    def test_thrown_orb_expires_back_to_home(self):
        orb = orbs.Orb(self.session, 2, (3.0, 4.0, 5.0), lambda enemy: False)
        orb.take()
        orb.fly((3.0, 4.0, 5.0))
        self.assertGreater(orb.until, self.now)
        self.now = orb.until + 1.0
        orb.tick(self.now)
        self.assertEqual(orb.eid, 'orb-eid')
        self.assertFalse(orb.flies)

    def test_slag_hits_near_shield_core_and_removes_it(self):
        slag = orbs.Slag(self.session, 3, (0.0, 0.0, 0.0), lambda thing: True)
        slag.spots = {'core': (1.0, 0.0, 1.0)}
        slag.take()
        slag.fly((1.0, 0.0, 1.0))
        self.assertIn('orb-eid', self.removed)

    def test_slag_away_from_core_remains(self):
        slag = orbs.Slag(self.session, 3, (0.0, 0.0, 0.0), lambda thing: True)
        slag.spots = {'core': (10.0, 0.0, 10.0)}
        slag.take()
        slag.fly((1.0, 0.0, 1.0))
        self.assertTrue(slag.flies)
        self.assertNotIn('orb-eid', self.removed)


if __name__ == '__main__':
    unittest.main()
