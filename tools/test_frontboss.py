"""The bosses of the Front Lines whom others protect (server/frontboss.py), and the beams (server/frontbeams.py): python -I tools/test_frontboss.py
It needs the tables and the level scripts of your copy."""
import math
import os
import sys
import unittest
from unittest.mock import patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import test_frontlines  # noqa: E402
import fights  # noqa: E402
import combat  # noqa: E402
import frontboss  # noqa: E402
import frontcharges  # noqa: E402
import frontlines  # noqa: E402
import orbs  # noqa: E402
import prologue  # noqa: E402
import steps  # noqa: E402
import strikes  # noqa: E402

SERVITOR = "Common_Fallen_Servitor_Default_Elite"


@unittest.skipUnless(all(map(steps.level, frontboss.BOSSES)), "their level scripts are missing: run Prepare again")
class Boss(test_frontlines.Players):
    NUMBER, PLACE = None, None

    def setUp(self):
        super().setUp()
        silent = patch.object(orbs, "SILENT", float("inf"))  # the players here have the clock of simfight, the bombs the real one
        silent.start()
        self.addCleanup(silent.stop)
        self.ana = self.player("1")
        self.made, self.spots = [], {}
        self.watch(self.ana)
        self.ana.frontlines.open(self.NUMBER)
        self.ana.position = tuple(frontlines.event(self.NUMBER)["position"])
        self.script = frontlines.event(self.NUMBER)["etsName"]
        self.wait()

    def watch(self, one):
        create = one.create_in_space

        def made(kind, props, *args, **others):
            eid = create(kind, props, *args, **others)
            self.made.append((one, kind, dict(props), eid))
            self.spots[eid] = args[0] if args else None
            return eid
        one.create_in_space = made

    def there(self, kind, one=None):
        """What the client of a player has of this kind."""
        return [eid for who, what, _, eid in self.made if who is (one or self.ana) and what == kind and eid in who.guids]

    def wait(self, ticks=3):
        for _ in range(ticks):
            self.tick()

    @property
    def task(self):
        return self.ana.frontlines.front.task

    def boss(self):
        prefab = frontboss.BOSSES[self.script][0]
        boss, = [enemy for enemy in self.ana.frontlines.alive() if enemy.prefab_id == prefab]
        return boss

    def part(self):
        return self.ana.monsters[self.boss().eid] / self.ana.full[self.boss().eid]

    def strike(self):
        self.ana.damage(self.boss().eid, {}, 1e9)
        self.wait()

    def everybody_comes_once(self, *later):
        parts = frontboss.BOSSES[self.script][1]
        for name in [fights.name(thing) for thing in steps.level(self.script).values() if thing["Type"] in ("Monster", "BatchSpawn")]:
            used = [pattern for pattern in (*(pattern for part in parts for pattern in (*part.step.foes, part.guards, part.bomb, part.cell, part.cranium, part.charges)), *later) if
                    pattern and frontboss.re.fullmatch(pattern, name)]
            self.assertEqual(len(used), 1, name)
        for name in [name for part in parts for name in part.to]:
            self.assertEqual(len(self.task.point(name)), 3)


class Devil(Boss):
    NUMBER, PLACE = 10020207, 100202

    def servitors(self):
        return [enemy for enemy in self.ana.frontlines.alive() if enemy.prefab_id == SERVITOR]

    def beams(self, one=None):
        return self.there("LinkEffectMgrEntity", one)

    def test_everybody_comes_once(self):
        self.everybody_comes_once()

    def test_twice_his_servitors_protect_him(self):
        self.assertEqual((self.part(), self.servitors(), self.boss().immune), (1.0, [], False))
        for least in (frontboss.FIRST, frontboss.SECOND):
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
        links = [link["Property"] for thing in steps.level(self.script).values() if thing["Type"] == "LinkEffectMgrEntity" and fights.name(thing) in ("连线特效1", "连线特效2", "连线特效3")
                 for link in thing["Property"]["linkEffectDataList"]]
        ends = {link[end] for link in links for end in ("selectStartEntityKey", "selectEndEntityKey")}
        for one in (self.ana, ben):
            there = {props.get("entityKey") for eid, (_, props, _) in one.camps.notes.items() if one.monsters.get(eid, 0) > 0}
            self.assertLessEqual(ends, there)
        self.go_away(self.ana)
        self.ana = ben
        self.wait()
        self.assertEqual((len(self.servitors()), self.boss().immune), (3, True))
        self.assertAlmostEqual(self.part(), frontboss.FIRST)


class Gurom(Boss):
    NUMBER, PLACE = 10030261, 100302

    def bearers(self):
        return list(self.task.living(self.ana.frontlines.alive())[0].values())

    def take(self, one):
        bomb = self.task.bombs.of(one)
        one.position = bomb.spot
        one.frontlines.use(bomb.eid)
        return bomb

    def generator(self, one):
        eid, = self.task.targets[one][1]
        return eid

    def test_everybody_comes_once(self):
        self.everybody_comes_once()

    def test_a_bomb_breaks_each_generator(self):
        ben = self.player("2")
        self.watch(ben)
        ben.position = self.ana.position
        self.wait()
        for least, thrower, other in ((frontboss.FIRST, self.ana, ben), (frontboss.SECOND, ben, self.ana)):
            self.strike()
            self.assertAlmostEqual(self.part(), least)
            self.assertEqual((self.boss().immune, len(self.bearers()), self.task.bombs), (True, 2, None))
            self.assertTrue(thrower.frontlines.hit(self.generator(thrower)))  # shots do nothing to it
            self.wait()
            self.assertTrue(self.boss().immune)
            fallen = self.bearers()[0]
            self.ana.damage(fallen.eid, {}, 1e9)
            self.wait()
            self.assertEqual(self.task.bombs.spot, tuple(fallen.pos))
            self.assertEqual([len(self.there("InteractMissileEntity", one)) for one in (self.ana, ben)], [1, 1])  # each has his own
            bomb = self.take(thrower)
            self.assertTrue(bomb.own)
            self.assertIs(thrower.thrown(bomb.eid), bomb)
            self.assertIsNone(other.thrown(bomb.eid))
            bomb.fly((0.0, 0.0, 0.0))
            x, y, z = bomb.home
            bomb.land((x + 3, y + 1, z))  # it hits nothing
            self.assertTrue(self.boss().immune)
            self.assertEqual(bomb.spot, (x + 3, y, z))
            held = self.take(other)
            self.take(thrower)
            bomb.fly((0.0, 0.0, 0.0))
            bomb.land((0.0, 0.0, 0.0), self.generator(thrower))
            self.wait()
            self.assertEqual((self.boss().immune, self.task.bombs, held.own, bomb.own), (False, None, None, None))
            self.assertEqual([self.there(kind, one) for one in (self.ana, ben) for kind in ("InteractMissileEntity", "Destructible")], [[]] * 4)
        self.strike()
        self.assertIsNone(self.ana.frontlines.front.task)
        self.assertEqual(self.ana.frontlines.alive(), [])

    def test_who_has_the_bomb_dies_or_goes(self):
        self.strike()
        self.ana.damage(self.bearers()[0].eid, {}, 1e9)
        self.wait()
        bomb = self.take(self.ana)
        self.ana.combat.dead = True
        self.wait(1)
        self.assertEqual((bomb.own, bomb.spot), (None, self.task.bombs.spot))
        self.ana.combat.dead = False
        late = self.player("2")
        late.position = self.ana.position
        self.wait()
        self.take(self.ana)
        self.take(late)
        self.go_away(self.ana)
        self.assertIsNone(bomb.own)
        self.ana = late
        self.wait()
        bomb = self.task.bombs.of(late)
        self.assertTrue(bomb.own)
        bomb.land((0.0, 0.0, 0.0), self.generator(late))
        self.wait()
        self.assertFalse(self.boss().immune)


class Lent(Boss):
    """A fight that lends a weapon."""
    def take(self, one, kind="InteractWeaponEntity", number=0):
        eid = self.there(kind, one)[number]
        one.position = tuple(self.spots[eid])
        one.frontlines.use(eid)
        return eid


class Urusius(Lent):
    NUMBER, PLACE = 10030161, 100301

    def minotaurs(self):
        return list(self.task.living(self.ana.frontlines.alive())[0].values())

    def nodes(self, one):
        return self.there("Destructible", one)

    def test_everybody_comes_once(self):
        self.everybody_comes_once("刷怪笼boss")

    def test_the_cranium_breaks_his_nodes(self):
        ben = self.player("2")
        self.watch(ben)
        ben.position = self.ana.position
        self.wait()
        for least, nodes, beams in (frontboss.FIRST, 3, 0), (frontboss.SECOND, 5, 1):
            self.strike()
            self.assertAlmostEqual(self.part(), least)
            self.assertEqual((self.boss().immune, len(self.minotaurs())), (True, 2))
            self.assertEqual([(len(self.nodes(one)), len(self.there("LinkEffectMgrEntity", one))) for one in (self.ana, ben)], [(nodes, beams)] * 2)
            for _ in range(20):
                self.assertTrue(ben.frontlines.hit(self.nodes(ben)[0]))  # no other weapon does anything
            self.assertEqual((len(self.nodes(ben)), self.there("InteractWeaponEntity", ben)), (nodes, []))
            fallen = self.minotaurs()[0]
            came, fallen.pos = tuple(fallen.pos), [fallen.pos[0] + 9, fallen.pos[1], fallen.pos[2]]  # he walks, maybe to where nobody can follow
            self.wait()
            self.ana.damage(fallen.eid, {}, 1e9)
            self.wait()
            self.assertEqual([len(self.there("InteractWeaponEntity", one)) for one in (self.ana, ben)], [1, 1])
            eid = self.take(ben)
            self.assertEqual(tuple(self.spots[eid]), came)
            self.assertEqual(ben.ammo[ben.slot][1], "o1031")
            ben.ammo[ben.slot][2:] = 0, 0  # empty: it lies there again, and is full
            self.wait()
            self.assertEqual(self.task.cannons.held, {})
            self.take(ben)
            self.assertEqual(ben.ammo[ben.slot][2], 100)
            for left in range(nodes, 0, -1):
                self.assertEqual([len(self.nodes(one)) for one in (self.ana, ben)], [left, left])
                target = self.nodes(ben)[0]
                for _ in range(frontboss.RAYS):
                    self.assertTrue(ben.frontlines.hit(target))
            self.wait()
            self.assertEqual((self.boss().immune, self.task.cannons), (False, None))
            self.assertNotIn("o1031", str(ben.ammo))
            self.assertEqual([self.there(kind, one) for one in (self.ana, ben) for kind in ("InteractWeaponEntity", "Destructible", "LinkEffectMgrEntity")], [[]] * 6)
        self.strike()
        self.assertIsNone(self.ana.frontlines.front.task)


    def test_a_cranium_is_reloaded(self):
        """Only the magazine is empty. It stays in his hands until there is nothing in reserve, either."""
        self.strike()
        self.ana.damage(self.minotaurs()[0].eid, {}, 1e9)
        self.wait()
        self.take(self.ana)
        self.ana.ammo[strikes.HAND][2] = 0
        self.wait()
        self.assertIn(self.ana, self.task.cannons.held)
        self.ana.cs_Weapon__OnReloadEnd(self.ana.avatar_id, strikes.HAND)
        self.assertEqual(self.ana.ammo[strikes.HAND][2:], [100, 100])
        self.ana.ammo[strikes.HAND][2:] = 0, 0
        self.wait()
        self.assertEqual(self.task.cannons.held, {})

    def test_his_minotaurs_come_once_more(self):
        """Whoever has the enemies leaves while the other one is still loading. All four Minotaurs are alike, and two and two come at one place: each stays who he is."""
        ben = self.player("2")
        self.watch(ben)
        ben.position = self.ana.position
        self.wait()
        space, ben.filled = ben.filled, None
        self.strike()
        first = list(self.task.guards)
        self.assertEqual({fights.name(steps.level(self.script)[key]) for key in first}, {"米诺陶1", "米诺陶2"})
        self.ana.damage(self.task.living(self.ana.frontlines.alive())[0][first[0]].eid, {}, 1e9)  # the first of them is dead, the other one comes again
        self.wait()
        self.go_away(self.ana)
        ben.filled, self.ana = space, ben
        self.wait(12)
        self.assertEqual(list(self.task.living(ben.frontlines.alive())[0]), first[1:])
        self.take(ben)
        for target in self.nodes(ben):
            for _ in range(frontboss.RAYS):
                ben.frontlines.hit(target)
        self.wait()
        cleo = self.player("3")
        cleo.position = ben.position
        self.wait()
        space, cleo.filled = cleo.filled, None
        self.strike()
        later = set(self.task.guards)
        self.assertEqual({fights.name(steps.level(self.script)[key]) for key in later}, {"米诺陶3", "米诺陶4"})
        self.go_away(ben)
        cleo.filled, self.ana = space, cleo
        self.wait(12)
        self.assertEqual(set(self.task.living(cleo.frontlines.alive())[0]), later)  # both again
        self.assertIsNone(self.task.cannons)


class Kiiros(Lent):
    NUMBER, PLACE = 10020307, 100203
    LATER = "侦察机掉球[24]", "侦察机掉球补充", "球补充"  # docs/frontlines.md

    def shanks(self):
        return list(self.task.living(self.ana.frontlines.alive())[0].values())

    def opens(self, one):
        """The cell falls, and he carries it to the dome."""
        self.ana.damage(self.shanks()[0].eid, {}, 1e9)
        self.wait()
        self.take(one)
        self.take(one, "InteractSubmitorEntity")
        self.wait()

    def test_everybody_comes_once(self):
        self.everybody_comes_once(*self.LATER)

    def test_cell_cannon_and_the_end(self):
        ben = self.player("2")
        self.watch(ben)
        ben.position = self.ana.position
        self.wait()
        both = self.ana, ben
        self.strike()
        self.assertEqual((self.part(), self.boss().immune, len(self.shanks())), (1.0, True, 2))
        self.assertEqual([len(self.there("SceneModelEffect", one)) for one in both], [1, 1])
        self.assertEqual([self.there("InteractWeaponEntity", one) for one in both], [[], []])
        fallen = self.shanks()[0]
        self.ana.damage(fallen.eid, {}, 1e9)
        self.wait()
        self.assertEqual([len(self.there("InteractWeaponEntity", one)) for one in both], [1, 1])
        self.take(ben)
        self.assertIs(self.task.batteries.holder, ben)
        self.take(self.ana)  # another one has it already
        self.take(self.ana, "InteractSubmitorEntity")
        self.wait()
        self.assertEqual((self.task.number, self.task.batteries.holder), (0, ben))
        self.take(ben, "InteractSubmitorEntity")
        self.wait()
        self.assertEqual((self.task.number, self.boss().immune), (1, True))
        self.assertEqual([self.there("SceneModelEffect", one) for one in both], [[], []])
        self.assertEqual([len(self.there("InteractWeaponEntity", one)) for one in both], [3, 3])
        self.assertFalse(self.ana.frontlines.hit(self.boss().eid))  # with his own weapon
        self.wait()
        self.assertTrue(self.boss().immune)
        one = self.take(self.ana)
        self.take(self.ana, number=1)  # only one
        self.assertEqual(self.task.cannons.held[self.ana][1], one)
        self.assertEqual(self.ana.ammo[self.ana.slot][1], "o1027")
        self.assertFalse(self.ana.frontlines.hit(self.shanks()[0].eid if self.shanks() else b"x"))
        self.assertFalse(self.task.struck)
        self.assertFalse(self.ana.frontlines.hit(self.boss().eid))  # the shot goes on, to hurt whom it can
        self.wait()
        self.assertEqual((self.task.number, self.boss().immune), (2, False))
        self.assertTrue(self.task.cannons.fires(self.ana))  # he keeps it
        self.ana.frontlines.puts_down()
        self.assertEqual((self.task.cannons.held, "o1027" in str(self.ana.ammo)), ({}, False))
        self.take(ben)
        self.strike()
        self.assertIsNone(self.ana.frontlines.front.task)
        self.assertEqual([self.there(kind, one) for one in both for kind in ("InteractWeaponEntity", "InteractSubmitorEntity", "SceneModelEffect")], [[]] * 6)
        self.assertNotEqual(ben.slot, "hand")

    def test_a_punch_does_not_break_the_shield(self):
        """Nor any other ability, though he has a cannon in his hands. An empty cannon lies where it was, and is full again."""
        self.opens(self.ana)
        self.take(self.ana)
        self.ana.abilities.spells["5"] = 1

        def hits(number):
            self.ana.cs_SkillLite__HandleTotalSkillLiteEventFromRPC(self.ana.avatar_id, [[self.ana.avatar_id.decode(), prologue.CMD_HIT, {
                combat.KEY_ID: number, 0: [{prologue.KEY_TARGET_ID: self.boss().eid.decode(), combat.KEY_HIT_POS: list(self.boss().pos)}]}]])
        hits("5")
        self.assertFalse(self.task.struck)
        self.ana.ammo[self.ana.slot][2] = 0
        self.wait()
        self.assertEqual(self.task.cannons.held, {})
        self.take(self.ana)
        self.assertEqual(self.ana.ammo[self.ana.slot][2], 99)
        hits("6")
        self.assertTrue(self.task.struck)

    def test_a_cannon_is_as_good_as_his_own_weapons(self):
        self.opens(self.ana)
        self.take(self.ana)
        self.ana.frontlines.hit(self.boss().eid)
        self.wait()
        self.ana.weapons["own"], self.ana.equipped = {"weaponID": "aw03a04", "level": 1}, {"kinetic": ("own", "aw03a04")}
        lost = []
        for self.ana.weapons["own"]["level"] in 1, 80:
            before, boss = self.ana.monsters[self.boss().eid], self.boss()
            self.ana.cs_SkillLite__HandleTotalSkillLiteEventFromRPC(self.ana.avatar_id, [[self.ana.avatar_id.decode(), prologue.CMD_HIT, {
                combat.KEY_ID: str(len(lost)), 0: [{prologue.KEY_TARGET_ID: boss.eid.decode(), combat.KEY_HIT_POS: list(boss.pos)}]}]])
            lost.append(before - self.ana.monsters[boss.eid])
        self.assertAlmostEqual(lost[1] / lost[0], combat.better({"weaponID": "o1027", "level": 80}))
        self.assertGreater(lost[1], 5 * lost[0])

    def test_who_has_it_dies_or_goes(self):
        ben = self.player("2")
        self.watch(ben)
        ben.position = self.ana.position
        self.wait()
        self.ana.damage(self.shanks()[0].eid, {}, 1e9)
        self.wait()
        self.take(self.ana)
        self.ana.combat.dead = True
        self.wait()
        self.assertIsNone(self.task.batteries.holder)
        self.ana.combat.dead = False
        self.take(ben)
        self.take(ben, "InteractSubmitorEntity")
        self.wait()
        self.take(self.ana)
        self.ana.combat.dead = True
        self.wait()
        self.assertEqual(self.task.cannons.held, {})
        self.ana.combat.dead = False
        self.take(self.ana)
        self.go_away(self.ana)
        self.ana = ben
        self.wait()
        self.assertEqual((self.task.cannons.held, self.task.number, self.boss().immune), ({}, 1, True))
        self.take(ben)
        ben.frontlines.hit(self.boss().eid)
        self.wait()
        self.assertFalse(self.boss().immune)

    def test_those_with_a_cell_come_once_more(self):
        """Whoever has the enemies leaves. They are still those with a cell, and it does not fall."""
        ben = self.player("2")
        self.watch(ben)
        ben.position = self.ana.position
        self.wait()
        keys = set(self.task.guards)
        for enemy in self.shanks():
            enemy.pos = [enemy.pos[0] + 5, *enemy.pos[1:]]
        self.go_away(self.ana)
        self.ana = ben
        for _ in range(30):
            self.wait(1)
            self.assertIsNone(self.task.batteries.spot)
        self.assertEqual(set(self.task.living(ben.frontlines.alive())[0]), keys)


class Vathaal(Lent):
    NUMBER, PLACE = 10020161, 100201

    def stands(self, name):
        """He stands at the place until it is his. Nobody else is there."""
        for enemy in self.ana.frontlines.alive():
            if enemy is not self.boss():
                self.ana.damage(enemy.eid, {}, 1e9)
        self.ana.position = tuple(frontlines.spot(self.script, next(thing for thing in steps.level(self.script).values() if fights.name(thing) == name)))
        number = self.task.number
        self.assertEqual(self.task.goal, self.ana.position)
        for _ in range(400):
            if self.task.number != number:
                return
            self.wait(1)
            for enemy in self.ana.frontlines.alive():
                if enemy is not self.boss():
                    self.ana.damage(enemy.eid, {}, 1e9)
        self.fail("the place is never his")

    def test_everybody_comes_once(self):
        self.everybody_comes_once()

    def test_rifts_ritual_and_swords(self):
        ben = self.player("2")
        self.watch(ben)
        ben.position = self.ana.position
        self.wait()
        self.strike()
        self.assertAlmostEqual(self.part(), 0.6)
        for side in "左右中":
            self.assertTrue(self.boss().immune)
            self.assertEqual(self.there("Destructible"), [])
            self.boss().pos = list(frontlines.spot(self.script, next(thing for thing in steps.level(self.script).values() if fights.name(thing) == f"邪魔族占领点{side}")))  # he is in the way
            self.stands(f"邪魔族占领点{side}")
            self.wait()
            self.assertEqual([len(self.there("Destructible", one)) for one in (self.ana, ben)], [3, 3])
            self.assertTrue(self.boss().immune)
            for eid in self.there("Destructible", ben):
                self.assertTrue(ben.frontlines.hit(eid))
            self.wait()
        self.assertEqual([len(self.there("SceneModelEffect", one)) for one in (self.ana, ben)], [7, 7])
        self.stands("邪魔族占领点空中")
        self.wait()
        self.assertEqual([len(self.there("InteractWeaponEntity", one)) for one in (self.ana, ben)], [9, 9])
        self.assertTrue(self.boss().immune)
        self.take(ben)
        self.assertEqual(ben.ammo[ben.slot][1], "o1028")
        ben.frontlines.hit(self.boss().eid, False, 103001)
        self.assertFalse(self.task.struck)
        ben.frontlines.hit(self.boss().eid, False, 210013)
        self.assertTrue(self.task.struck)
        self.wait()
        self.assertFalse(self.boss().immune)
        self.strike()
        self.assertIsNone(self.ana.frontlines.front.task)
        self.assertEqual([self.there(kind, one) for one in (self.ana, ben) for kind in ("InteractWeaponEntity", "Destructible", "SceneModelEffect", "OccupyPointPVE")], [[]] * 8)
        self.assertNotIn("o1028", str(ben.ammo))


class Bracus(Lent):
    NUMBER, PLACE = 10030307, 100303

    def begin_traps(self):
        """Until the Decurions are there."""
        self.ben = self.player("2")
        self.watch(self.ben)
        self.ben.position = self.ana.position
        self.wait()
        self.assertNotIn(frontboss.BOSSES[self.script][0], [enemy.prefab_id for enemy in self.ana.frontlines.alive()])  # he is still to come
        for enemy in self.ana.frontlines.alive():  # and it is not over when those at the device are dead
            self.ana.damage(enemy.eid, {}, 1e9)
        self.wait()
        self.assertIsNotNone(self.task)
        keg = [self.there("Destructible", one) for one in (self.ana, self.ben)]
        self.assertEqual([len(one) for one in keg], [1, 1])
        self.assertTrue(self.ana.frontlines.hit(keg[0][0]))
        self.wait()
        self.assertEqual([self.there("Destructible", one) for one in (self.ana, self.ben)], [[], []])
        self.assertEqual((self.part(), self.boss().immune), (1.0, False))
        self.assertIn(self.boss(), self.ana.frontlines.crowds[0].members)
        self.strike()
        self.assertAlmostEqual(self.part(), frontboss.HALF)
        self.assertTrue(self.boss().immune)
        self.assertEqual(len(self.task.living(self.ana.frontlines.alive())[0]), 4)
        self.assertEqual([len(self.there("InteractSubmitorEntity", one)) for one in (self.ana, self.ben)], [4, 4])
        self.assertEqual(self.there("InteractWeaponEntity"), [])

    def fall(self):
        """One of the Decurions."""
        self.ana.damage(next(iter(self.task.living(self.ana.frontlines.alive())[0].values())).eid, {}, 1e9)
        self.wait()

    def take_bomb(self, who):
        bomb = self.there("InteractWeaponEntity", who)[0]
        who.position = tuple(next(iter(self.task.charges.spots.values())))
        who.frontlines.use(bomb)
        self.assertIn(who, self.task.charges.held)

    def passes(self, seconds):
        """The boss stays where he is meanwhile."""
        end, spot = self.task.now + seconds, self.boss().pos
        while self.task.now < end and not self.task.struck:
            self.wait(1)
            self.boss().pos = list(spot)

    def put(self, who, number):
        """His bomb into a container."""
        who.position = tuple(self.task.charges.spot(number))
        who.frontlines.use(next(eid for eid, one in self.task.charges.there[who][2].items() if one == number))

    def test_everybody_comes_once(self):
        self.everybody_comes_once()

    def test_the_right_moment(self):
        self.begin_traps()
        self.put(self.ana, 0)
        self.assertEqual(self.task.charges.lit, {})  # without a bomb
        self.fall()
        self.assertEqual([len(self.there("InteractWeaponEntity", one)) for one in (self.ana, self.ben)], [1, 1])
        self.take_bomb(self.ana)
        self.take_bomb(self.ben)  # everybody has his own
        self.boss().pos = list(self.task.charges.spot(0))
        self.put(self.ana, 2)  # the wrong one
        self.assertNotIn(self.ana, self.task.charges.held)
        self.put(self.ben, 2)
        self.assertIn(self.ben, self.task.charges.held)  # somebody was faster: he keeps his
        self.assertEqual([len(self.there("ExplodeArea", one)) for one in (self.ana, self.ben)], [1, 1])
        self.passes(frontcharges.DELAY + 1)
        self.assertFalse(self.task.struck)
        self.passes(frontcharges.SHOWN + 1)
        self.assertEqual(self.there("ExplodeArea"), [])
        self.boss().pos = list(self.task.charges.spot(0))
        self.put(self.ben, 0)
        self.wait(1)
        self.assertFalse(self.task.struck)  # first the warning
        self.boss().pos = list(self.task.charges.spot(0))
        self.passes(frontcharges.DELAY)
        self.assertTrue(self.task.struck)
        self.wait()
        self.assertFalse(self.boss().immune)
        self.assertEqual([self.there(kind, one) for one in (self.ana, self.ben) for kind in ("InteractWeaponEntity", "InteractSubmitorEntity", "SceneModelEffect")], [[]] * 6)
        self.assertEqual([len(self.there("ExplodeArea", one)) for one in (self.ana, self.ben)], [1, 1])  # they still see it
        self.strike()
        self.assertIsNone(self.ana.frontlines.front.task)
        self.assertEqual([self.there("ExplodeArea", one) for one in (self.ana, self.ben)], [[], []])

    def test_a_bomb_is_not_lost(self):
        """He dies with it, puts it down or goes: there is one again."""
        self.begin_traps()
        self.fall()
        for loses in (lambda: setattr(self.ana.combat, "dead", True), lambda: self.ana.frontlines.puts_down()):
            self.take_bomb(self.ana)
            loses()
            self.wait()
            self.assertEqual(self.task.charges.held, {})
            self.assertNotIn(strikes.HAND, self.ana.ammo)
            self.ana.combat.dead = False
        self.take_bomb(self.ana)
        self.go_away(self.ana)
        self.ana = self.ben
        self.assertEqual(self.task.charges.held, {})
        self.wait()
        self.take_bomb(self.ben)

    def test_who_had_everybody_leaves_before_he_comes(self):
        """The others go on with the device, and he comes to them."""
        self.ben = self.player("2")
        self.watch(self.ben)
        self.ben.position = self.ana.position
        self.go_away(self.ana)
        self.ana = self.ben
        self.wait()
        self.assertEqual((self.ana.frontlines.joined, self.task.later), (True, True))
        self.ana.frontlines.hit(self.there("Destructible")[0])
        self.wait()
        self.assertEqual(self.part(), 1.0)

    def test_he_goes_from_one_to_the_next(self):
        """So the right moment comes for each of them."""
        self.begin_traps()
        seen = set()
        for _ in range(600):
            if (way := self.boss().way):
                self.boss().pos, self.boss().way = list(self.boss().post), None
            self.wait(1)
            seen |= {number for number in range(4) if math.dist(self.boss().pos, self.task.charges.spot(number)) <= frontcharges.REACH}
        self.assertEqual(seen, {0, 1, 2, 3})


if __name__ == "__main__":
    unittest.main()
