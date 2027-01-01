"""The bosses of the Front Lines whom others protect (server/frontboss.py), and the beams (server/frontbeams.py): python -I tools/test_frontboss.py
It needs the tables and the level scripts of your copy."""
import os
import sys
import unittest

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import test_frontlines  # noqa: E402
import fights  # noqa: E402
import frontboss  # noqa: E402
import frontlines  # noqa: E402
import steps  # noqa: E402

DEVIL, PLACE = 10020207, 100202
SCRIPT, SERVITOR = "JSM_Frontline_station_Boss_01", "Common_Fallen_Servitor_Default_Elite"


@unittest.skipUnless(steps.level(SCRIPT), "its level script is missing: run Prepare again")
class Devil(test_frontlines.Players):
    PLACE = PLACE

    def setUp(self):
        super().setUp()
        self.ana = self.player("1")
        self.made = []
        self.watch(self.ana)
        self.ana.frontlines.open(DEVIL)
        self.ana.position = tuple(frontlines.event(DEVIL)["position"])
        self.wait()

    def watch(self, one):
        create = one.create_in_space

        def made(kind, props, *args, **others):
            eid = create(kind, props, *args, **others)
            self.made.append((one, kind, dict(props), eid))
            return eid
        one.create_in_space = made

    def wait(self, ticks=3):
        for _ in range(ticks):
            self.tick()

    @property
    def task(self):
        return self.ana.frontlines.front.task

    def boss(self):
        prefab = frontboss.BOSSES[SCRIPT][0]
        boss, = [enemy for enemy in self.ana.frontlines.alive() if enemy.prefab_id == prefab]
        return boss

    def servitors(self):
        return [enemy for enemy in self.ana.frontlines.alive() if enemy.prefab_id == SERVITOR]

    def part(self):
        return self.ana.monsters[self.boss().eid] / self.ana.full[self.boss().eid]

    def beams(self, one=None):
        return [eid for who, kind, _, eid in self.made if who is (one or self.ana) and kind == "LinkEffectMgrEntity" and eid in who.guids]

    def strike(self):
        self.ana.damage(self.boss().eid, {}, 1e9)
        self.wait()

    def test_everybody_comes_once(self):
        things = steps.level(SCRIPT)
        names = [fights.name(thing) for thing in things.values() if thing["Type"] in ("Monster", "BatchSpawn")]
        for name in names:
            used = [pattern for part in frontboss.BOSSES[SCRIPT][1] for pattern in (*part.step.foes, part.guards) if pattern and frontboss.re.fullmatch(pattern, name)]
            self.assertEqual(len(used), 1, name)
        for part in frontboss.BOSSES[SCRIPT][1]:
            if part.to:
                self.assertEqual(len(self.task.point(part.to)), 3)

    def test_twice_his_servitors_protect_him(self):
        self.assertEqual((self.part(), self.servitors(), self.boss().immune), (1.0, [], False))
        for least in (0.7, 0.35):
            self.strike()
            self.assertAlmostEqual(self.part(), least)
            self.assertEqual((len(self.servitors()), len(self.beams()), self.boss().immune), (3, 3, True))
            self.strike()
            self.assertAlmostEqual(self.part(), least)
            for left in (2, 1, 0):
                self.ana.damage(self.servitors()[0].eid, {}, 1e9)
                self.assertTrue(self.boss().immune)
                self.assertEqual(len(self.servitors()), left)
            self.wait()
            self.assertEqual((self.boss().immune, self.beams()), (False, []))
        self.strike()
        self.assertIsNone(self.ana.frontlines.front.task)
        self.assertEqual((self.ana.frontlines.alive(), self.ana.frontlines.front.turn), ([], 1))

    def test_who_comes_late(self):
        """He sees the beams, and the client knows both ends of each."""
        self.strike()
        ben = self.player("2")
        self.watch(ben)
        ben.position = self.ana.position
        self.wait()
        self.assertEqual(len(self.beams(ben)), 3)
        links = [link["Property"] for thing in steps.level(SCRIPT).values() if thing["Type"] == "LinkEffectMgrEntity" and fights.name(thing) in ("连线特效1", "连线特效2", "连线特效3")
                 for link in thing["Property"]["linkEffectDataList"]]
        ends = {link[end] for link in links for end in ("selectStartEntityKey", "selectEndEntityKey")}
        for one in (self.ana, ben):
            there = {props.get("entityKey") for eid, (_, props, _) in one.camps.notes.items() if one.monsters.get(eid, 0) > 0}
            self.assertLessEqual(ends, there)
        self.go_away(self.ana)
        self.ana = ben
        self.wait()
        self.assertEqual((len(self.servitors()), self.boss().immune), (3, True))
        self.assertAlmostEqual(self.part(), 0.7)


if __name__ == "__main__":
    unittest.main()
