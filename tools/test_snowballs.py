"""Snowball Showdown as a match (server/snowball.py) without the game: python -I tools/test_snowballs.py. Needs your own runtime/tables and runtime/levels."""
import math
import os
import sys
import types
import unittest
from unittest.mock import patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
import test_pvpbots  # noqa: E402
import combat  # noqa: E402
import gate  # noqa: E402
import ironbar  # noqa: E402
import medley  # noqa: E402
import missions  # noqa: E402
import prologue  # noqa: E402
import snowball  # noqa: E402
import strikes  # noqa: E402

PLACE, ACTIVITY = 360001, 1110101


@unittest.skipUnless(missions.script(PLACE), "needs the level script of Snowball Showdown")
class Snow(test_pvpbots.Match):
    def setUp(self):
        super().setUp()
        change = patch.object(snowball, "time", types.SimpleNamespace(monotonic=lambda: self.now, time=lambda: self.now))
        change.start()
        self.addCleanup(change.stop)
        change = patch.object(prologue.asyncio, "get_running_loop", lambda: types.SimpleNamespace(call_later=lambda *args: None, time=lambda: self.now))
        change.start()
        self.addCleanup(change.stop)
        self.a.guids = {}
        self.a.equipped = {"kinetic": ("gun", "aw16t01")}

    def begin(self):
        self.start(ACTIVITY, PLACE)
        self.rules = self.match.rules
        self.camp = self.match.side(self.a)
        self.foe = next(camp for camp in self.match.camps if camp != self.camp)

    def calls(self, name):
        return [call[1:] for call in self.a.calls if call[0] == name]

    def test_teams_and_bases(self):
        self.begin()
        self.assertIsInstance(self.rules, snowball.Snow)
        self.assertEqual(medley.kind(PLACE), medley.SNOW)
        self.assertEqual(sorted(self.match.side(one) for one in self.match.everybody()), [101] * 6 + [102] * 6)
        ends = ironbar.ends(PLACE)
        self.assertGreater(math.dist(ends[0][0], ends[1][0]), 100)
        for one in self.match.everybody():
            spot = self.rules.birth(one)[0]
            side = self.match.camps.index(self.match.side(one))
            own, other = ends[side][0], ends[1 - side][0]
            self.assertLess(math.dist(spot, own), math.dist(spot, other))

    def test_hands(self):
        self.begin()
        self.assertEqual(self.a.ammo[snowball.SLOT][1:3], [snowball.SNOWBALL, 99])
        self.assertTrue(self.rules.loads(self.a))
        self.assertEqual((self.a.slot, self.a.ammo[snowball.GOLD][2]), (snowball.GOLD, 3))
        self.assertFalse(self.rules.loads(self.a))
        self.a.ammo[snowball.GOLD][2] = 0
        self.go(1)
        self.assertNotIn(snowball.GOLD, self.a.ammo)
        self.assertEqual(self.a.slot, snowball.SLOT)
        self.rules.clear(self.a)
        self.assertEqual((self.a.slot, list(self.a.ammo)), ("kinetic", ["kinetic"]))

    def test_welcome_twice(self):
        """He gets his own weapons back all the same, also if he had the cannon."""
        self.begin()
        self.rules.cannons()
        gun, (_, spot) = next(iter(self.rules.guns.items()))
        self.a.arrived, self.a.position = True, spot
        self.assertTrue(self.rules.take(self.a, gun))
        self.rules.joined(self.a)
        self.assertEqual((self.a.slot, list(self.a.ammo)), (snowball.SLOT, [snowball.SLOT]))
        self.rules.clear(self.a)
        self.assertEqual((self.a.slot, list(self.a.ammo)), ("kinetic", ["kinetic"]))

    def test_points(self):
        self.begin()
        before = dict(self.match.game.points)
        bot = self.squad.opponents(self.a)[0]
        self.match.killed(bot, self.a, snowball.SNOWBALL, False, None)
        self.assertEqual(self.match.game.points[self.camp] - before[self.camp], 12)
        table = combat.table("BasePrefab/MonsterPrefab")
        for rank, points in (("Normal", 1), ("Elite", 3), ("Head", 6)):
            kind = next(kind for _, _, *groups in snowball.COMES for kinds in groups for kind in kinds if kind.endswith("_" + rank))
            self.assertEqual(snowball.RANKS[table[kind].get("numericTier", 1)], (rank, points))
            before = self.match.game.points[self.camp]
            for _ in range(2):  # an enemy is dead once
                self.rules.slain(rank, types.SimpleNamespace(prefab_id=kind), self.a.avatar_id)
            self.assertEqual(self.match.game.points[self.camp] - before, points)
        self.assertEqual(self.calls("SnowBallFight.SyncKillMonster"), [("Normal", 1), ("Elite", 3), ("Head", 6)])

    def test_the_snowman_grows(self):
        self.begin()
        self.assertEqual(snowball.levels(), snowball.LEVELS)
        self.match.game.points[self.camp] = 180
        self.go(0.2)
        self.assertEqual(self.rules.grown[self.camp], 3)
        self.assertEqual({level for camp, level, *_ in self.rules.boxes.values() if camp == self.camp}, {3})
        eid, (_, _, spot, *_) = next((eid, box) for eid, box in self.rules.boxes.items() if box[0] == self.camp)
        self.a.position = spot
        self.assertTrue(self.rules.take(self.a, eid))
        self.assertFalse(self.rules.take(self.a, eid))
        self.assertTrue(self.rules.falls(self.a))  # the gift of the third level: he is not even a snowman
        self.assertNotIn(self.a, self.rules.near)

    def test_near_death(self):
        self.begin()
        bot = self.squad.opponents(self.a)[0]
        for mate in self.match.everybody():
            mate.position = (500.0, 0.0, 500.0) if mate is not self.a else (0.0, 0.0, 0.0)
        before = self.match.game.points[self.foe]
        self.assertTrue(self.rules.falls(self.a, (bot, snowball.SNOWBALL, False, None)))
        self.assertFalse(self.a.combat.dead)
        self.assertEqual(self.rules.force(self.a), 0.0)
        self.assertIn(self.a.props[self.a.avatar_id]["SnowBallFight_snowmanCharID"], snowball.SMALL)
        for _ in range(round(snowball.MELTS * 10) + 10):
            self.now += 0.1
            self.rules.melt(self.now)
        self.assertTrue(self.a.combat.dead)
        self.assertEqual(self.match.game.points[self.foe] - before, 12)
        self.assertEqual(self.a.props[self.a.avatar_id]["SnowBallFight_snowmanCharID"], "")

    def test_a_bot_helps(self):
        self.begin()
        mate = next(bot for bot in self.squad.here if self.match.side(bot) == self.camp)
        self.rules.falls(self.a)
        mate.position = self.a.position
        for _ in range(25):
            self.now += 0.1
            self.rules.melt(self.now)
        self.assertNotIn(self.a, self.rules.near)
        self.assertEqual(self.a.combat.life, self.a.combat.full)

    def test_what_lies_there(self):
        """Who walks over a Powerful Snowball has it, and it does not come back; the cannon is for one, and his hands are as before when it is empty."""
        self.begin()
        self.assertEqual({thing["Property"]["charid"] for _, thing, _ in self.rules.piles.values()}, {"s5147"})  # live has no others
        eid, (key, thing, spot) = next(iter(self.rules.piles.items()))
        self.a.arrived, self.a.position = True, spot
        self.rules.lights(self.now)
        self.assertEqual(self.a.ammo[snowball.GOLD][2], 3)
        self.assertNotIn(eid, self.rules.piles)
        self.a.position = (900.0, 0.0, 900.0)
        self.go(60)
        self.assertNotIn(key, [one[0] for one in self.rules.piles.values()])
        self.a.ammo[snowball.GOLD][2] = 0
        self.go(1)
        self.rules.cannons()
        gun, (_, spot) = next(iter(self.rules.guns.items()))
        self.assertFalse(self.rules.take(self.a, gun))  # too far away
        self.a.position = spot
        self.assertTrue(self.rules.take(self.a, gun))
        self.assertEqual(self.a.ammo[strikes.HAND][2], 5)
        self.a.ammo[strikes.HAND][2] = 0
        self.go(1.5)
        self.assertNotIn(strikes.HAND, self.a.ammo)
        self.assertEqual(self.a.slot, snowball.SLOT)

    def test_no_practice_in_a_match(self):
        """The map has a practice as well: only without a match."""
        for gameplay, mission in ((ACTIVITY, None), (None, PLACE)):
            self.a.strikes.gameplay = gameplay
            self.a.begin_mission(PLACE)
            self.assertEqual(self.a.mission, mission)

    def test_damage(self):
        self.begin()
        self.assertEqual([self.rules.against(self.a, snowball.SNOWBALL, blast) for blast in (False, True)], [147, 245])
        self.rules.gifts[self.a] = {snowball.FORCE_4: math.inf}
        self.assertEqual(self.rules.against(self.a, snowball.SNOWBALL, False), 147 * snowball.FORCE)

    def test_a_whole_match(self):
        self.begin()
        crowd, guns, bosses = 0, 0, set()
        for _ in range(300):
            if self.match.over:
                break
            self.go(1)
            crowd, guns = max(crowd, self.rules.alive()), max(guns, len(self.rules.guns))
            bosses |= {one.prefab_id for group in self.a.enemies.groups for one in group.members if one.prefab_id.endswith("MiniBoss")}
        self.assertTrue(self.match.over)
        self.assertEqual((guns, len(bosses)), (2, 2))
        self.assertTrue(0 < crowd <= snowball.MOST + 12)
        self.assertGreater(min(self.match.game.points.values()), 50)
        print("points", self.match.game.points, "at", round(self.now - self.rules.start), "most enemies", crowd, "melted", self.rules.felled)

    def test_who_comes_when(self):
        """As in the recording of a live match."""
        self.begin()
        known = combat.table("BasePrefab/MonsterPrefab")
        for _, where, *groups in snowball.COMES:
            spots = [thing for thing, _ in snowball.named(PLACE, "BatchSpawn", where).values() if snowball.name(thing) == where]
            self.assertEqual(len(spots), len(groups), where)
            self.assertEqual([kind for kinds in groups for kind in kinds if kind not in known], [])
        self.go(4)
        here = [one for group in self.a.enemies.groups for one in group.members]
        self.assertEqual(len(here), 34)
        self.assertTrue(all(one.pos[0] < -60 for one in here if one.prefab_id == snowball.CAPTAIN))  # blue is in the west

    def test_a_snowman_is_slow(self):
        self.begin()
        self.rules.falls(self.a)
        self.assertEqual(self.a.traits.favors["melting"][1], {"pace": -0.5})
        self.rules.saved(self.a)
        self.assertNotIn("melting", self.a.traits.favors)


del test_pvpbots.Match  # its own tests run in test_pvpbots.py

if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0], *(f"Snow.{name}" for name in vars(Snow) if name.startswith("test_"))] if len(sys.argv) < 2 else sys.argv)
