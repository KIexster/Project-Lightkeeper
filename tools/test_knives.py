"""python -I tools/test_knives.py: the knives of a new character (server/knives.py): who throws, where to, what the loader is told, and picking them up again."""
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server"))
import gate  # noqa: E402, F401  (before the others: they need each other)
import abilities  # noqa: E402
import knives  # noqa: E402
import roster  # noqa: E402

ns = types.SimpleNamespace
PICKUP = {"seconds": 10.0, "share": 1 / 6, "radius": 2.0, "look": "e1"}


class Knives(unittest.TestCase):
    def setUp(self):
        self.enemies = [ns(eid=b"a", pos=(1.0, 2.0, 3.0)), ns(eid=b"b", pos=(4.0, 5.0, 6.0))]
        self.flashes, self.back, self.time = [], [], 100.0
        self.session = ns(avatar_id=b"me", characters=ns(role="h903"), enemies=ns(near=lambda: [ns(members=self.enemies)]), position=(1.0, 2.0, -9.0), spaceno=1,
                          places={one.eid: one.pos for one in self.enemies}, combat=ns(dead=False),
                          traits=ns(scenery=ns(flash=lambda look, spot: self.flashes.append(look))))
        self.first = {"release": 0.2, "pickup": None}
        for patch in (mock.patch.object(knives.roster, "everybody", lambda: {"h903": {"parts": {"first": self.first}}, "h904": {"parts": {"first": {"release": None}}}}),
                      mock.patch.dict(knives.thrown_by, clear=True), mock.patch.object(knives.time, "monotonic", lambda: self.time)):
            patch.start()
            self.addCleanup(patch.stop)

    def said(self):
        return [line.split() for line in knives.now(self.session).split("\n")]

    def after(self, seconds):
        self.time += seconds
        knives.tick(self.session, self.time, self.back.append)
        return len(self.said()) - 1

    def test_single(self):
        self.first = roster.ability({"release": 0.2, "singleKnife": True, "pickup": {}}, "first", "h303")
        knives.thrown(self.session, [b"a", b"b"], {})
        self.assertEqual(len(self.said()), 2)
        self.assertEqual(self.said()[1][3:6], ["1.000", "3.100", "3.000"])
        self.assertEqual(self.said()[1][6:9], ["1.000", "2.000", "2.200"])  # between him and the enemy
        self.session.position = self.enemies[0].pos
        self.assertEqual(self.after(2), 0)
        self.after(1)
        self.assertEqual(self.back, [1.0])
        for bad in ({"singleKnife": True}, {"release": 0.2, "singleKnife": 1}):
            with self.assertRaises(ValueError):
                roster.ability(bad, "first", "h303")

    def test_whom_the_bullet_is_for(self):
        self.first["singleKnife"], self.session.monsters = True, {b"a": 1, b"b": 1}
        self.session.exotics = mock.Mock()
        start = (1.0, 3.1, -9.0)
        for way, whom in (((0.0, 0.0, 1.0), [b"a"]), ((0.196, 0.196, 0.961), [b"b"]), ((0.0, 0.0, -1.0), [b"b"]), (None, [b"b"])):  # behind him is nobody: as marked
            a = abilities.Abilities.__new__(abilities.Abilities)
            vars(a).update(session=self.session, uses={}, spells={}, skills={7: abilities.VOWS}, began={}, unshot=True, given=False, knife_effect=None)
            a.mark = lambda: [b"b", b"a"]
            with mock.patch.object(abilities, "info", return_value={"FireType": 50}):
                a.spell({abilities.KEY_ID: 9, abilities.KEY_PARENT: 7, abilities.KEY_SPELL: abilities.VOW, knives.KEY_FROM: start, knives.KEY_WAY: way})
            self.assertEqual((a.marked, a.knife_effect, a.unshot), (whom, 9, False))
        self.session.monsters[b"a"] = 0
        self.assertEqual(knives.aimed(self.session, {knives.KEY_FROM: start, knives.KEY_WAY: (0.0, 0.0, 1.0)}), [b"b"])  # the other one is dead

    def test_one_damage_event(self):
        self.first["singleKnife"] = True
        a = abilities.Abilities.__new__(abilities.Abilities)
        a.session = self.session
        a.uses, a.waiting, a.spells = {}, {}, dict(enumerate(knives.BULLETS, 1))
        a.skills = dict.fromkeys(a.spells, abilities.VOWS)
        a.knife_effect = 1
        a.number = lambda name: 268
        a.place = lambda skill: 1
        self.session.perks, self.session.monsters = ns(), {b"a": 1}
        self.session.combat.skilled = lambda place: 1
        self.session.traits.skill = lambda *args: 1
        self.session.traits.landed = mock.Mock()
        self.session.damage = mock.Mock()
        with mock.patch.object(abilities, "info", return_value={}):
            for effect in (2, 1, 1, 3, 4, 5, 6):
                self.assertEqual(a.hit(effect, b"a", {}), 0.0)
        self.session.damage.assert_called_once_with(b"a", {}, 1206.0, how=abilities.VOWS)
        self.session.traits.landed.assert_called_once()

    def test_in_turn(self):
        knives.thrown(self.session, [b"a", b"b", b"gone"], {})
        first, *lines = self.said()
        self.assertEqual(first, ["h903", "0.200"])
        self.assertEqual([int(line[1]) for line in lines], list(range(6)))
        self.assertEqual([line[3:] for line in lines[:3]], [["1.000", "3.100", "3.000"], ["4.000", "6.100", "6.000"], ["1.000", "3.100", "3.000"]])
        self.assertEqual(len({line[0] for line in lines}), 6)
        self.assertAlmostEqual(float(lines[4][2]) - float(lines[0][2]), 0.4, places=1)  # as far, but the fifth bullet
        knives.hit(self.session, 1622, b"b", {knives.KEY_POS: [7.0, 8.0, 9.0]})
        knives.hit(self.session, 1623, b"b", {knives.KEY_POS: [7.0, float("nan"), 9.0]})
        knives.hit(self.session, 5, b"b", {knives.KEY_POS: [0.0, 0.0, 0.0]})
        after = self.said()[1:]
        self.assertEqual(after[1][3:], ["7.000", "8.000", "9.000"])
        self.assertEqual([line for n, line in enumerate(after) if n != 1], [line for n, line in enumerate(lines) if n != 1])
        self.assertEqual(self.after(2), 6)
        self.assertEqual(self.after(2), 0)  # without "pickup" none stays

    def test_farther_takes_longer(self):
        for away in 6.0, 60.0:
            knives.thrown(self.session, [b"a"], {knives.KEY_FROM: (1.0, 3.1, 3.0 - away)})
        lines = self.said()[1:]
        self.assertAlmostEqual(float(lines[0][2]), 6 / knives.SPEED - knives.HEARD, delta=0.006)
        self.assertAlmostEqual(float(lines[6][2]), 60 / knives.SPEED - knives.HEARD, delta=0.006)

    def test_nobody_marked(self):
        self.first["pickup"] = PICKUP
        knives.thrown(self.session, [], {knives.KEY_FROM: (0.0, 1.0, 0.0), knives.KEY_WAY: (0.0, 0.0, 1.0)})
        self.assertEqual({tuple(line[3:]) for line in self.said()[1:]}, {("0.000", "1.000", "25.000")})  # and none lies there
        knives.thrown_by.clear()
        knives.thrown(self.session, [], {})
        self.assertEqual(self.said(), [["h903", "0.200"]])

    def test_others(self):
        self.session.characters.role = "h904"
        knives.thrown(self.session, [b"a"], {})
        self.assertEqual((knives.now(self.session), knives.now(None), knives.thrown_by), ("", "", {}))

    def test_picked_up(self):
        self.first["pickup"] = PICKUP
        knives.thrown(self.session, [b"a"], {})
        self.assertTrue(all(len(line) == 10 and line[7] == "2.000" for line in self.said()[1:]))  # at his feet
        self.assertEqual(self.after(5), 6)  # he is too far away
        self.session.position = 1.0, 9.0, 3.0
        self.assertEqual(self.after(0.1), 6)  # on another floor
        self.session.position = 1.0, 2.0, 3.0
        self.assertEqual(self.after(0.1), 0)  # all of them in one walk
        self.assertEqual((len(self.back), self.flashes), (6, ["e1"] * 6))
        self.assertAlmostEqual(sum(self.back), 1.0)
        self.assertEqual(knives.thrown_by, {})

    def test_not_at_once_and_not_forever(self):
        self.first["pickup"] = {**PICKUP, "share": 0.5, "look": None}
        self.session.position = 1.0, 2.0, 3.0
        knives.thrown(self.session, [b"a"], {})
        self.assertEqual(self.after(1.0), 6)
        self.assertEqual(self.after(2.0), 0)
        self.assertEqual((sum(self.back), self.flashes), (1.0, []))  # never more than one use for one throw
        self.session.position = 1.0, 2.0, -9.0
        knives.thrown(self.session, [b"a"], {})
        self.assertEqual(self.after(9.0), 6)
        self.assertEqual(self.after(3.0), 0)
        self.assertEqual(sum(self.back), 1.0)

    def test_where_it_hit(self):
        self.first["pickup"] = PICKUP
        knives.thrown(self.session, [b"a"], {})
        self.session.places[b"a"] = 20.0, 1.0, 3.0  # he has walked there
        knives.hit(self.session, 1475, b"a", {knives.KEY_POS: [20.0, 2.0, 3.0]})
        line = self.said()[1]
        self.assertLess(abs(float(line[6]) - 20), 1.3)
        self.assertEqual(line[7], "1.000")

    def test_gone_with_him(self):
        self.first["pickup"] = PICKUP
        for change in (lambda: setattr(self.session, "spaceno", 2), lambda: setattr(self.session.combat, "dead", True), lambda: setattr(self.session.characters, "role", "h904")):
            knives.thrown(self.session, [b"a"], {})
            change()
            knives.tick(self.session, self.time, self.back.append)
            self.assertEqual((knives.thrown_by, self.back), ({}, []))
            self.session.combat.dead = False

    def test_most(self):
        self.first["pickup"] = PICKUP
        for _ in range(4):
            self.time += 0.5
            knives.thrown(self.session, [b"a"], {})
        self.assertEqual(len(self.said()) - 1, knives.MOST)
        self.assertLess(len(knives.now(self.session)), 1900)  # the loader has room for 2047

    def test_character(self):
        made = roster.ability({"release": 0.2, "pickup": {"seconds": 5}}, "first", "h303")
        self.assertEqual(made["pickup"], {"seconds": 5.0, "share": 1 / 6, "radius": 2.0, "look": None})
        self.assertIsNone(roster.ability({"release": 0.2}, "first", "h303")["pickup"])
        for bad in ({"pickup": {}}, {"release": 0.2, "pickup": {"share": 2}}, {"release": 0.2, "pickup": {"more": 1}}, {"release": 0.2, "pickup": True}, {"release": 0.2, "pickup": {"seconds": True}}):
            with self.assertRaises(ValueError):
                roster.ability(bad, "first", "h303")


if __name__ == "__main__":
    unittest.main()
