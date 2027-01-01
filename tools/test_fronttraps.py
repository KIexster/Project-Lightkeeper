"""The Front Lines fight "Trap Removal" (server/fronttraps.py): python -I tools/test_fronttraps.py
It needs the tables and the level scripts of your copy. The mines themselves are in test_frontlines.py."""
import math
import os
import sys
import unittest

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import test_frontlines  # noqa: E402
import fights  # noqa: E402
import frontlines  # noqa: E402
import frontmines  # noqa: E402
import fronttraps as traps  # noqa: E402
import steps  # noqa: E402

NUMBER = 10020201


@unittest.skipUnless(steps.level(traps.SCRIPT), "its level script is missing: run Prepare again")
class Traps(test_frontlines.Players):
    PLACE = 100202

    def setUp(self):
        super().setUp()
        self.made, self.gone, self.hurt = {}, set(), []
        self.ana = self.comes("1")
        self.ana.frontlines.open(NUMBER)
        self.ana.position = tuple(frontlines.event(NUMBER)["position"])
        self.wait()

    def comes(self, number):
        one = self.player(number)
        create, remove = one.create_in_space, one.remove_entity

        def create_in_space(kind, props, place, *more):
            eid = create(kind, props, place, *more)
            self.made[one, eid] = kind, props, place
            return eid

        def remove_entity(eid, *more):
            self.gone.add((one, eid))
            return remove(eid, *more)
        one.create_in_space, one.remove_entity = create_in_space, remove_entity
        one.combat.wound = lambda who, amount, *rest: self.hurt.append((one, amount))
        return one

    def has(self, one, *kinds):
        return [eid for (who, eid), made in self.made.items() if who is one and made[0] in kinds and (who, eid) not in self.gone]

    def wait(self, ticks=3):
        for _ in range(ticks):
            self.tick()

    @property
    def task(self):
        return self.ana.frontlines.front.task

    def captain(self):
        found = [enemy for enemy in self.ana.frontlines.alive() if enemy.prefab_id == traps.CAPTAIN]
        self.assertEqual(len(found), 1)
        return found[0]

    def part(self):
        return self.ana.monsters[self.captain().eid] / self.ana.full[self.captain().eid]

    def flees(self):
        self.ana.damage(self.captain().eid, {}, 1e9)
        self.wait()

    def arrives(self):
        for _ in range(600):
            self.tick()
            if self.task.at:
                return
        self.fail("he never gets there")

    def test_all_of_the_script_is_used_once(self):
        things = steps.level(traps.SCRIPT)
        used = [place for step in traps.STEPS for pattern in step.foes for _, place in frontlines.groups(traps.SCRIPT, "Fallen", pattern)]
        self.assertEqual(len(used), sum(thing["Type"] in ("Monster", "BatchSpawn") for thing in things.values()))
        field = frontmines.Mines(self.ana.frontlines.front, traps.SCRIPT)
        for group in traps.TRAPS.values():
            field.lay(*group)
        self.assertEqual(len(field.live), sum(thing["Type"] in frontmines.LOOKS for thing in things.values()))
        for kind, place, end in field.live.values():
            self.assertTrue(end is None or 1.0 <= math.dist(place, end) <= frontmines.LONGEST, (place, end))
        self.assertEqual(len(self.task.rays), sum(thing["Type"] == "GroupingRayTrap" for thing in things.values()))
        self.assertTrue({*traps.WAY, *traps.RADARS, *traps.RADARS.values(), traps.ROOM} <= {fights.name(thing) for thing in things.values()})

    def test_the_whole_chase(self):
        told, real = [text for _, text in self.task.told.values()], self.task.tell

        def tell(key):
            if key not in told:
                told.append(key)
            real(key)
        self.task.tell = tell
        self.assertEqual(len(self.has(self.ana, "GroupingRayTrap")), 3)
        self.flees()
        self.assertEqual((self.task.number, round(self.part(), 3), self.captain().immune), (traps.CHASE, traps.FLEES, True))
        self.assertEqual(len(self.has(self.ana, "GroupingRayTrap")), 1)
        self.arrives()
        self.assertLess(math.dist(self.captain().pos, self.task.points(traps.PLATFORM)[0]), 1.0)
        self.wait(30)
        self.assertEqual(self.task.at, traps.PLATFORM)  # he waits for them
        self.ana.position = self.task.goal
        self.wait()
        self.assertEqual(self.task.at, traps.SECOND)
        self.assertEqual(round(self.part(), 3), traps.FLEES)
        self.assertFalse(self.has(self.ana, "InteractEntity"))
        self.ana.position = self.task.goal
        self.wait()
        self.assertEqual((self.task.number, self.captain().immune, round(self.part(), 3)), (traps.LAST, False, traps.FLEES))
        self.assertLess(math.dist(self.captain().pos, self.task.points(traps.ROOM)[0]), 15.0)
        panel, = self.has(self.ana, "InteractEntity")
        self.ana.position = self.made[self.ana, panel][2]
        self.ana.frontlines.use(panel)
        self.assertEqual(self.has(self.ana, "GroupingRayTrap"), [])
        self.ana.damage(self.captain().eid, {}, 1e9)
        self.wait()
        self.assertIsNone(self.ana.frontlines.front.task)
        self.assertEqual(self.ana.frontlines.alive(), [])
        self.assertEqual(told, [step.text for step in traps.STEPS])
        self.assertEqual(self.has(self.ana, "GroupingRayTrap", "InteractEntity", "SceneModelEffect", *frontmines.LOOKS), [])

    def test_two_players_and_the_mines(self):
        ben = self.comes("2")
        ben.position = self.ana.position
        self.wait()
        for one in (self.ana, ben):
            self.assertEqual(len(self.has(one, *frontmines.LOOKS)), len(self.task.mines.live))
        self.ana.position = ben.position = (-380.0, 20.0, 260.0)  # far from all of them
        self.wait(20)
        self.hurt.clear()
        eid = self.has(self.ana, frontmines.WIRE)[0]
        self.assertTrue(self.ana.frontlines.hit(eid))
        self.assertFalse(ben.frontlines.hit(eid))
        self.wait(15)
        self.assertEqual((self.hurt, len(self.has(self.ana, *frontmines.LOOKS))), ([], len(self.task.mines.live)))
        self.go_away(self.ana)
        self.ana = ben
        self.flees()
        self.arrives()
        late = self.comes("3")
        late.position = ben.position
        self.wait()
        self.assertEqual(len(self.has(late, *frontmines.LOOKS)), len(self.task.mines.live))
        self.assertEqual(len(self.has(late, "GroupingRayTrap")), 1)


if __name__ == "__main__":
    unittest.main()
