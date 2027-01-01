"""The Front Lines fight "Stop the Transport" (server/fronttransport.py): python -I tools/test_fronttransport.py
It needs the tables and the level scripts of your copy."""
import math
import os
import sys
import unittest

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import test_frontlines  # noqa: E402
import fights  # noqa: E402
import frontlines  # noqa: E402
import fronttransport as transport  # noqa: E402
import steps  # noqa: E402

NUMBER, PLACE = 10020303, 100203


@unittest.skipUnless(steps.level(transport.SCRIPT), "its level script is missing: run Prepare again")
class Transport(test_frontlines.Players):
    PLACE = PLACE

    def setUp(self):
        super().setUp()
        self.ana = self.player("1")
        self.ana.frontlines.open(NUMBER)
        self.ana.position = tuple(frontlines.event(NUMBER)["position"])
        self.wait()

    def wait(self, ticks=3):
        for _ in range(ticks):
            self.tick()

    @property
    def task(self):
        return self.ana.frontlines.front.task

    def captain(self, one=None):
        found = [enemy for enemy in (one or self.ana).frontlines.alive() if enemy.prefab_id == transport.CAPTAIN]
        self.assertEqual(len(found), 1)
        return found[0]

    def hit(self, enemy, amount, one=None):
        (one or self.ana).damage(enemy.eid, {}, amount)

    def part(self, enemy):
        return self.ana.monsters[enemy.eid] / self.ana.full[enemy.eid]

    def kill(self, prefab=None):
        for enemy in self.ana.frontlines.alive():
            if enemy.prefab_id == prefab or prefab is None and enemy.prefab_id != transport.CAPTAIN:
                self.hit(enemy, 1e9)

    def flees(self):
        self.hit(self.captain(), 1e9)
        self.wait()

    def arrives(self):
        """He runs to the middle. Nobody is near."""
        self.ana.position = tuple(frontlines.event(NUMBER)["position"])
        for _ in range(400):
            self.tick()
            if self.task.at:
                return
        self.fail("he never gets there")

    def ends(self):
        self.ana.position = self.task.goal
        self.wait()
        self.assertEqual(self.task.at, transport.END)
        self.ana.position = self.task.goal
        self.wait(6)

    def test_everybody_comes_once(self):
        things = steps.level(transport.SCRIPT)
        used = [place for step in transport.STEPS for pattern in step.foes for _, place in frontlines.groups(transport.SCRIPT, "Fallen", pattern)]
        self.assertEqual(len(used), sum(thing["Type"] in ("Monster", "BatchSpawn") for thing in things.values()))
        self.assertEqual(sum(fights.name(thing) in (*transport.BLINKS, *transport.BLINKS.values(), transport.UP) for thing in things.values()), 5)

    def test_from_the_device_to_the_end(self):
        told, real = [text for _, text in self.task.told.values()], self.task.tell

        def tell(key):
            if key not in told:
                told.append(key)
            real(key)
        self.task.tell = tell
        captain = self.captain()
        self.assertFalse(captain.immune)
        self.hit(captain, 1e9)  # however strong a hit is, he flees
        self.assertAlmostEqual(self.part(captain), transport.FLEES)
        self.wait()
        self.assertTrue(captain.immune and captain.way)
        self.hit(captain, 1e9)
        self.assertAlmostEqual(self.part(captain), transport.FLEES)
        self.arrives()
        self.assertLess(math.dist(captain.pos, self.task.points(transport.MIDDLE)[0]), 1.0)
        self.wait(30)
        self.assertEqual(self.task.at, transport.MIDDLE)  # he waits for them
        self.ends()
        again = self.captain()
        self.assertNotEqual(again.eid, captain.eid)
        self.assertNotIn(captain.eid, self.ana.guids)
        self.assertLess(math.dist(again.pos, self.task.points(transport.END)[0]), 1.0)
        self.assertAlmostEqual(self.part(again), transport.FLEES)
        self.assertEqual(self.task.number, transport.SHANKS)
        self.assertTrue(again.immune)
        for _ in range(40):  # only the two Heavy Shanks count
            self.wait(1)
            self.kill(transport.SHANK)
        self.assertEqual(self.task.number, transport.LAST)
        self.assertFalse(again.immune)
        self.hit(again, 1e9)
        self.wait()
        self.assertIsNone(self.ana.frontlines.front.task)  # the others flee
        self.assertEqual((self.ana.frontlines.alive(), self.ana.frontlines.number), ([], None))
        self.assertEqual(told, [step.text for step in transport.STEPS])

    def test_who_comes_near_him_makes_him_go_on(self):
        self.flees()
        self.arrives()
        x, y, z = self.captain().pos
        spot = self.task.spot(transport.BLINKS[transport.MIDDLE])
        self.ana.position = (x, y, z + 12)
        self.assertGreater(math.dist(self.ana.position, spot), transport.NEAR)
        self.wait()
        self.assertEqual(self.task.at, transport.MIDDLE)
        self.ana.position = (x, y, z + 9)
        self.assertGreater(math.dist(self.ana.position, spot), transport.NEAR)
        self.wait(1)
        self.assertEqual(self.task.at, transport.END)

    def test_his_escort_does_not_hold_up_the_shanks(self):
        self.flees()
        self.arrives()
        self.ends()
        self.assertEqual(sum(enemy.prefab_id == transport.SHANK for enemy in self.ana.frontlines.alive()), 2)
        self.assertLessEqual(len(self.ana.frontlines.alive()), frontlines.MOST + 2)

    def test_two_players(self):
        ben = self.player("2")
        ben.position = self.ana.position
        self.wait()
        self.hit(self.captain(ben), 1e9, ben)
        self.wait()
        for one in (self.ana, ben):
            self.assertAlmostEqual(one.monsters[self.captain().eid], transport.FLEES * self.ana.full[self.captain().eid])
        self.wait(20)
        before = self.captain()
        self.go_away(self.ana)  # the one who has him goes away while he runs
        self.ana = ben
        self.arrives()
        self.assertEqual(before.eid, self.captain().eid)
        self.ends()
        self.assertAlmostEqual(self.part(self.captain()), transport.FLEES)
        late = self.player("3")
        late.position = ben.position
        self.wait(4)
        captain = self.captain(late)
        self.assertAlmostEqual(late.monsters[captain.eid], ben.monsters[captain.eid])
        for _ in range(40):
            self.wait(1)
            self.kill(transport.SHANK)
        self.hit(captain, 1e9, late)
        self.wait()
        self.assertIsNone(ben.frontlines.front.task)
        self.assertEqual(late.frontlines.alive(), [])

    def test_he_is_not_whole_again_when_all_are_away_for_a_moment(self):
        """pass_on: if nobody is there to take him over, he comes once more."""
        self.flees()
        self.task.captain.eid = None
        self.ana.monsters[self.captain().eid] = self.ana.full[self.captain().eid]
        self.wait()
        self.assertAlmostEqual(self.part(self.captain()), transport.FLEES)

    def test_a_new_fight_begins_at_the_device(self):
        self.flees()
        self.ana.position = (9000.0, 0.0, 0.0)
        self.wait()
        self.assertIsNone(self.task)
        self.ana.position = tuple(frontlines.event(NUMBER)["position"])
        self.wait()
        self.assertEqual((self.task.number, self.part(self.captain()), self.captain().immune), (transport.DEVICE, 1.0, False))


if __name__ == "__main__":
    unittest.main()
