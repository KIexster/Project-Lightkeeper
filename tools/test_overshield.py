"""Overshield behavior without game data: server/overshield.py."""
import os
import sys
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'server'))
import overshield  # noqa: E402


class Feats:
    def __init__(self):
        self.shield_calls = 0

    def number(self, *args):
        return 0.0

    def shielded(self):
        self.shield_calls += 1


class OvershieldTest(unittest.TestCase):
    def setUp(self):
        self.now = 1000.0
        self.clock = patch.object(overshield.time, 'monotonic', side_effect=lambda: self.now)
        self.clock.start()
        self.addCleanup(self.clock.stop)

        self.props = {}
        self.session = types.SimpleNamespace(
            avatar_id=b'avatar',
            combat=types.SimpleNamespace(dead=False, full={'health': 100.0, 'shield': 100.0}),
            feats=Feats(),
            set_props=lambda eid, props: self.props.update(props),
        )
        self.over = overshield.Overshield(self.session)

    def test_add_catches_damage_and_reported_damage_passes_through(self):
        self.over.add(60.0, 5.0)
        self.assertEqual(self.over.now, 60.0)
        self.assertEqual(self.props, {
            'maxTemporaryShield': 100.0,
            'temporaryShield': 60.0,
        })
        self.assertEqual(self.over.catch(25.0), 0.0)
        self.assertEqual(self.over.now, 35.0)
        self.assertEqual(self.over.catch(50.0), 15.0)
        self.assertEqual(self.over.now, 0.0)

    def test_parts_expire_independently(self):
        self.over.add(40.0, 3.0)
        self.now += 1.0
        self.over.add(20.0, 5.0)
        self.assertEqual(self.over.now, 60.0)

        self.over.tick(1003.0)
        self.assertEqual(self.over.now, 20.0)
        self.over.tick(1006.0)
        self.assertEqual(self.over.now, 0.0)

    def test_parts_do_not_exceed_maximum(self):
        self.over.add(70.0, 5.0)
        self.over.add(60.0, 5.0)
        self.assertEqual(self.over.now, 100.0)
        self.over.clear()
        self.assertEqual(self.over.now, 0.0)
        self.over.share(0.5, 5.0)
        self.assertEqual(self.over.now, 100.0)

    def test_dead_player_cannot_gain_shield(self):
        self.session.combat.dead = True
        self.over.add(50.0, 5.0)
        self.over.share(0.5, 5.0)
        self.assertEqual(self.over.now, 0.0)
        self.assertEqual(self.props, {})

    def test_expiration_uses_monotonic_clock(self):
        self.over.add(30.0, 2.0)
        self.over.tick(1001.999)
        self.assertEqual(self.over.now, 30.0)
        self.over.tick(1002.0)
        self.assertEqual(self.over.now, 0.0)


if __name__ == '__main__':
    unittest.main()
