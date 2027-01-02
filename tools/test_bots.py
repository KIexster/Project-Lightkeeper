"""Bots for the empty places of a team (server/bots.py) without the game: python -I tools/test_bots.py. Needs your own runtime/tables, see simfight.py."""
import math
import os
import sys
import time
import types
import unittest
from unittest.mock import patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
import test_crew  # noqa: E402
import botposes  # noqa: E402
import bots  # noqa: E402
import botthrows  # noqa: E402
import characters  # noqa: E402
import combat  # noqa: E402
import enemies  # noqa: E402
import gate  # noqa: E402
import revive  # noqa: E402
import roster  # noqa: E402

TICK = 0.1


def shape(body):
    """The parameters of the nodes and the variables in what is said of his body."""
    found = []
    for packed, in map(gate.pb_parse(body).get, (1, 2)):
        numbers = [0]
        for index, byte in enumerate(packed):
            shift = 0 if not index or packed[index - 1] < 128 else shift + 7
            numbers += [0] if not shift else []
            numbers[-1] |= (byte & 127) << shift
        found.append([gate.unzigzag(one) for one in numbers[1:]])
    return found


class Walkers(test_crew.Players):
    """a is the host, b his guest, c somebody else."""
    def setUp(self):
        super().setUp()
        self.arrive()
        self.now = time.monotonic()
        for one in (self.a, self.b, self.c):
            one.settled, one.others.public, one.last_seen, one.landed = True, {"name": "x"}, self.now + 1e6, True
        self.a.position, self.b.position = test_crew.SPOT, test_crew.SPOT
        self.bots = self.a.crew.bots
        self.bots.asked = True

    def tick(self, times=1):
        for _ in range(times):
            self.now += TICK
            for one in (self.a, self.b, self.c):
                one.others.tick(self.now)

    def goes(self, *spots, times=1):
        for spot in spots:
            self.a.position = spot
            self.tick(times)

    @staticmethod
    def created(one):
        return [gate.pb_parse(body)[1][0] for method, body in one.heard if method == "area_create_entity"]


class Following(Walkers):
    def test_before_the_first_place(self):
        del self.c.dungeon
        self.c.avatar_id, self.c.settled = None, False
        self.c.others.tick(self.now)
        self.assertEqual(self.c.crew.bots.here, [])

    def test_only_empty_places(self):
        self.bots.fill(5)
        self.assertEqual((len(self.bots.here), self.bots.empty()), (1, 0))
        self.bots.fill(5)
        self.assertEqual(len(self.bots.here), 1)

    def test_nobody_comes_by_itself(self):
        self.bots.asked = False
        self.a.strikes.gameplay = test_crew.PLAY
        self.tick(20)
        self.assertEqual(self.bots.here, [])
        self.bots.asked = False
        with patch.dict(os.environ, DRGATE_BOTS="2"):
            self.tick(20)
        self.assertEqual(len(self.bots.here), 1)

    def test_he_does_not_stay_in_the_air(self):
        """After a teleport the player falls the last metre or two."""
        self.bots.fill(1)
        self.goes((500.0, 9.0, 500.0), (500.0, 7.0, 500.0))
        bot, = self.bots.here
        self.assertEqual(bot.position[1], 7.0)
        self.goes(*[(500.0, 7.0 + step * 0.1, 500.0 + step) for step in range(8)])
        self.assertLess(bot.position[1], self.a.position[1])  # from now on he has the heights of the way

    def test_the_player_falls_in_steps(self):
        """As in the game: 2.3 metres down in several messages, a little to the side. The first bot went to a place in the air."""
        self.bots.fill(1)
        self.goes(*[(500.0 + step * 0.05, 9.0 - step * 0.6, 500.0) for step in range(5)], (500.2, 6.6, 500.0))
        self.assertEqual([round(bot.position[1], 3) for bot in self.bots.here], [6.6])
        self.goes(*[(500.2, 6.6, 500.0 + step) for step in range(12)])
        self.assertEqual([round(bot.position[1], 3) for bot in self.bots.here], [6.6])

    def test_he_moves_by_himself(self):
        """Whatever the player does: the bots used to copy it, also his aiming, his jumps and how he changes weapons."""
        self.bots.fill(1)
        bot, = self.bots.here
        with patch.object(self.b.others, "body", b""):
            self.b.others.moved(0.0, b"anything")
            self.assertEqual(self.b.others.body, b"anything")
        self.a.position = (test_crew.SPOT[0] + 3, *test_crew.SPOT[1:])
        self.tick(30)
        self.assertEqual(bot.others.body, botposes.stands(bot.role, bot.gun))
        seen = []
        for step in range(1, 40):
            self.goes((test_crew.SPOT[0] + 3 + step * 0.7, *test_crew.SPOT[1:]))
            seen.append(shape(bot.others.body)[1])
        self.assertEqual({(one[2], one[11]) for one in seen[-10:]}, {(36000, 1)})  # he sprints as fast as the player
        self.tick(40)
        self.assertEqual(bot.others.body, botposes.stands(bot.role, bot.gun))

    def test_all_see_the_same_one_once(self):
        self.bots.fill(1)
        self.tick(25)
        bot, = self.bots.here
        for one in (self.a, self.b):
            self.assertIs(one.others.shown[bot.avatar_id], bot)
            self.assertEqual(self.created(one).count(b"Avatar"), 1 + 1)  # the other player and the bot
            self.assertNotIn(b"Robot", self.created(one))
        self.assertNotIn(bot.avatar_id, self.c.others.shown)
        self.assertTrue(self.a.others.again(bot.avatar_id))
        self.assertIn(bot.avatar_id, self.a.others.shown)

    def test_he_walks_where_the_player_has_walked(self):
        self.bots.fill(1)
        self.tick(12)
        bot, = self.bots.here
        x, y, z = test_crew.SPOT
        path = [(x, y, z + i * 0.6) for i in range(1, 20)] + [(x + i * 0.6, y, z + 11.4) for i in range(1, 20)]
        seen = []
        for spot in path:
            self.goes(spot)
            seen.append(bot.position)
        self.tick(30)
        seen.append(bot.position)
        on = [spot for spot in seen if spot[0] - x > 0.01 and z + 1.3 < spot[2] < z + 11.3 and abs(spot[0] - x) > crew_width]
        self.assertEqual(on, [])  # round the corner, not across it
        self.assertAlmostEqual(bot.behind(), bots.GAP, places=2)
        self.assertEqual(bot.speed, 0.0)
        self.assertAlmostEqual(bot.yaw, math.pi / 2, places=2)

    def test_not_faster_than_he_can(self):
        self.bots.fill(1)
        self.tick(12)
        bot, = self.bots.here
        x, y, z = bot.position
        for i in range(1, 30):
            before = bot.position
            self.goes((x, y, z + i * 0.9))
            self.assertLessEqual(math.dist(before, bot.position), bots.HURRY * TICK + 1e-6)

    def test_he_waits_for_a_jump_to_end(self):
        self.bots.fill(1)
        self.tick(12)
        x, y, z = test_crew.SPOT
        self.a.landed = False
        self.goes((x, y + 3, z + 3))
        self.assertEqual(len(self.bots.here[0].way), 0)
        self.a.landed = True
        self.goes((x, y, z + 6))
        self.assertEqual([*self.bots.here[0].way], [(x, y, z + 6)])

    def test_taken_somewhere_they_come_along(self):
        self.bots.fill(1)
        self.tick(12)
        self.goes((500.0, 5.0, 500.0))
        self.assertLess(math.dist(self.bots.here[0].position, (500.0, 5.0, 500.0)), 4)

    def test_too_far_behind(self):
        self.bots.fill(1)
        self.tick(12)
        bot, = self.bots.here
        bot.way.append((bot.position[0], bot.position[1], bot.position[2] + bots.LOST + 5))
        self.tick()
        self.assertLess(math.dist(bot.position, self.a.position), 4)

    def test_he_follows_who_is_on_his_feet(self):
        self.bots.fill(1)
        self.tick(12)
        self.assertIs(self.bots.leader, self.a)
        self.a.combat.dead = True
        self.tick()
        self.assertIs(self.bots.leader, self.b)

    def test_he_makes_room_for_a_player(self):
        self.bots.fill(1)
        self.tick(12)
        bot, = self.bots.here
        self.a.crew.guests.append(self.c)
        self.tick(12)
        self.assertEqual(self.bots.here, [])
        for one in (self.a, self.b):
            self.assertNotIn(bot.avatar_id, one.others.shown)

    def test_without_the_player_of_the_host_he_stays(self):
        self.bots.fill(1)
        self.tick(12)
        self.a.crew.abandon()
        self.tick(12)
        bot, = self.bots.here
        self.assertIs(self.b.others.shown[bot.avatar_id], bot)
        self.assertIs(self.bots.leader, self.b)
        self.assertNotIn(bot, self.b.crew.members())

    def test_the_end_of_the_mission(self):
        self.bots.fill(1)
        self.tick(12)
        self.a.enter_space(test_crew.HAVEN, test_crew.SPOT, 0.0)
        self.assertEqual(self.bots.here, [])

    def test_helping_somebody_who_stands(self):
        self.bots.fill(1)
        self.tick(12)
        self.a.others.revive.begin(self.bots.here[0].avatar_id.decode())
        self.tick(12)
        self.assertIsNone(self.a.others.revive.who)


crew_width = 1.3  # he begins next to the player, not behind him
del test_crew.Players  # its own tests are those of test_crew.py

class Foes(Walkers):
    """The enemies stand still, and only what a bot asks of them is here."""
    def setUp(self):
        super().setUp()
        self.bots.fill(1)
        self.tick(2)
        self.bot, = self.bots.here
        self.group = types.SimpleNamespace(alert=True, members=[])
        self.near, self.far = self.enemy(b"n" * 16, 10.0), self.enemy(b"f" * 16, 20.0)
        self.felled = []
        for name, value in {"near": lambda: [self.group]}.items():
            change = patch.object(self.a.enemies, name, value)
            change.start()
            self.addCleanup(change.stop)
        self.a.enemy_dies = lambda monster, enemy, by: self.felled.append((enemy, by))

    def enemy(self, eid, away):
        x, y, z = self.bot.position
        one = types.SimpleNamespace(eid=eid, prefab_id="x", pos=[x + away, y, z], eyes={None: enemies.IN_SIGHT}, immune=False, arrival=None, walker=None,
                                    whom=None, group=None, parts=[], strike=[], led=False, bait=None, picks=0.0, in_sight=True)
        self.group.members.append(one)
        self.a.monsters[eid] = self.a.full[eid] = 1000.0
        self.a.guids[eid] = 77
        return one

    def lost(self, one):
        return 1000.0 - self.a.monsters.get(one.eid, 0.0)


class Shooting(Foes):
    def shoots(self, seconds=6):
        with patch.object(bots, "HITS", 1.0):
            self.tick(round(seconds / TICK))

    def test_the_nearest_one_first(self):
        kills, ammo = self.a.strikes.kills, repr(self.a.ammo)
        self.shoots(1)
        self.assertGreater(self.lost(self.near), 0)
        self.assertEqual(self.lost(self.far), 0)
        self.assertAlmostEqual(self.bot.yaw, math.pi / 2, delta=0.2)  # he looks at him
        self.shoots(40)
        self.assertEqual([(one, by) for one, by in self.felled], [(self.near, self.bot.avatar_id), (self.far, self.bot.avatar_id)])
        self.assertEqual((self.a.strikes.kills, repr(self.a.ammo)), (kills, ammo))  # nothing of it is the player's

    def test_he_fires_in_bursts(self):
        shots = []
        with patch.object(self.bots, "hit", lambda *args: shots.append(self.now)), patch.object(bots, "HITS", 1.0):
            self.tick(200)
        rests = [b - a for a, b in zip(shots, shots[1:]) if b - a > bots.REST[0] - TICK]
        self.assertGreater(len(rests), 4)
        self.assertLess(len(shots), 20 / TICK / 2)

    def test_all_see_his_shots(self):
        heard = {one: [] for one in (self.a, self.b, self.c)}
        for one, calls in heard.items():
            one.entity_call = lambda name, *args, eid=None, calls=calls: calls.append((name, args, eid))
        self.shoots(15)
        for one in self.a, self.b:
            calls = [(name, args) for name, args, eid in heard[one] if eid == self.bot.avatar_id]
            begun = [args for name, args in calls if name == "State.HandleFromRPC" and args[0] == bots.FIRE]
            ended = [args for name, args in calls if name == "State.HandleFromRPC" and args[0] == bots.FIRED]
            self.assertGreater(len(begun), 4)
            self.assertLessEqual(len(begun) - len(ended), 1)
            shots = [args[0][0][2][1] for name, args in calls if name.startswith("SkillLite.HandleTotal") and args[0][0][1] == 1]
            self.assertEqual(shots, sorted({*shots}))  # each has a number of its own
        self.assertEqual(heard[self.c], [])

    def throws(self, role, seconds, right=1.0):
        """What each of the two enemies has lost by one throw at the nearer one, and nothing else."""
        self.bot.characters.role, self.bot.charged, self.bot.again, self.bot.shots = role, 0.0, 0.0, 0
        self.bot.whom = self.near  # he has seen it already
        with patch.object(botthrows, "AIMS", right), patch.object(self.bots, "shows", lambda *args: None), patch.object(bots, "HITS", 0.0):
            self.tick(round(seconds / TICK))
        self.bot.again = math.inf  # no shots after it
        return self.lost(self.near), self.lost(self.far)

    def test_ikora_throws(self):
        self.assertEqual(self.throws("h102", 0.6), (0, 0))  # in the air, both well aimed
        self.near.pos[2] += 5.0  # they follow it
        self.tick(20)
        self.assertEqual((self.lost(self.near), self.lost(self.far)), (1000.0, 0))

    def test_wolf_throws_and_it_burns(self):
        grown = self.bots.grown()
        self.assertAlmostEqual(self.throws("h308", 1.2)[0], 1.5 * 230.0 * grown, delta=1)
        self.assertGreater(self.bot.charged, self.now + 11)  # 13 seconds, and not the 26 against players
        self.tick(100)
        self.assertAlmostEqual(self.lost(self.near), (1.5 * 230.0 + 8 * 18.0) * grown, delta=1)
        self.assertEqual((self.lost(self.far), self.bots.throws.later), (0, []))

    def test_a_throw_goes_past(self):
        self.assertEqual(self.throws("h102", 3, right=0.0)[0], 0)  # it may well hit the other one

    def test_a_throw_kills_only_once(self):
        self.a.monsters[self.near.eid] = 10.0
        self.throws("h102", 3)
        self.assertEqual(self.felled, [(self.near, self.bot.avatar_id)])

    def test_whom_a_throw_leaves_alone(self):
        self.throws("h308", 0.3)
        self.near.immune = True
        self.tick(20)
        self.assertEqual(self.lost(self.near), 0)

    def test_one_falls_and_takes_another_along(self):
        self.far.pos[:] = self.near.pos
        self.a.monsters[self.near.eid] = self.a.monsters[self.far.eid] = 10.0

        def dies(monster, enemy, by):
            self.felled.append(enemy)
            self.a.monsters.clear()
        self.a.enemy_dies = dies
        self.throws("h308", 3)
        self.assertEqual(len(self.felled), 1)

    def test_he_stands_while_he_throws_and_then_comes_along(self):
        self.throws("h308", 0.1)
        self.assertGreater(self.bot.throwing, self.now)
        before = self.bot.position
        x, y, z = self.a.position
        self.goes(*((x, y, z + step) for step in range(1, 6)))
        self.assertLess(self.now, self.bot.throwing)
        self.assertEqual(self.bot.position, before)
        self.a.monsters.clear()
        self.tick(40)
        self.assertGreater(math.dist(self.bot.position, before), 1.0)

    def test_the_mission_ends_while_he_throws(self):
        self.throws("h308", 0.3)
        self.bots.leave()
        self.tick(20)
        self.assertEqual((self.lost(self.near), self.bots.throws.later), (0, []))

    def test_he_aims_while_he_shoots(self):
        self.shoots(3)
        variables = shape(self.bot.others.body)[1]
        self.assertEqual((variables[2], variables[14]), (0, 5000))
        self.near.pos[1] += 3.0  # up there
        self.shoots(3)
        self.assertLess(shape(self.bot.others.body)[1][12], variables[12])
        self.group.members.clear()
        self.shoots(3)
        self.tick(round(bots.LOWERS / TICK) + 1)
        self.assertEqual(self.bot.others.body, botposes.stands(self.bot.role, self.bot.gun))

    def test_he_stops_to_shoot(self):
        """And looks at whom he shoots at. Who has to catch up runs, and does not shoot."""
        x, y, z = self.a.position
        shot = []

        def shows(bot, spot, eid=None):
            shot.append((bot.speed, bot.behind()))
            wanted = math.atan2(spot[0] - bot.position[0], spot[2] - bot.position[2])
            self.assertAlmostEqual(bot.yaw, wanted)
        with patch.object(self.bots, "shows", shows):
            for step in range(1, 60):
                self.a.position = (x, y, z + step * 0.6)
                for enemy in self.near, self.far:
                    enemy.pos[2] = self.a.position[2]
                self.tick()
            ran = len(shot)
            self.tick(60)
        self.assertGreater(ran, 0)
        self.assertGreater(len(shot), ran)
        self.assertEqual({speed for speed, _ in shot}, {0.0})
        self.assertLessEqual(max(behind for _, behind in shot), bots.BEHIND)
        self.assertLess(self.bot.behind(), bots.BEHIND)

    def test_a_burst_begins_and_ends_once(self):
        """Else the flash and the sound begin anew with each shot."""
        told, self.bot.charged = [], math.inf
        with patch.object(self.bots, "tells", lambda bot, name, *args: told.append((name, *args))), patch.object(bots, "HITS", 1.0):
            self.tick(100)
        states = [args[0] for name, *args in told if name == "State.HandleFromRPC"]
        self.assertEqual(states, ([bots.FIRE, bots.FIRED] * 99)[:len(states)])
        events = [event for name, *args in told if name.startswith("SkillLite.HandleTotal") for event in args[0]]
        shots = [event[2] for event in events if event[1] == 5 and event[2][57] == 3]
        self.assertGreater(len(shots), 3 * len(states) / 2)
        self.assertEqual([shot[210] for shot in shots], list(range(1, len(shots) + 1)))
        flown = [args for name, *args in told if name.endswith("SPCreate")]
        hit = [args for name, *args in told if name.endswith("HIT")]
        self.assertEqual([one[0] for one in flown], [one[0] for one in hit])
        self.assertEqual({(len(one[1])) for one in flown}, {11})  # the client takes them apart by their number
        self.assertEqual({(len(one[1])) for one in hit}, {9})
        for _, (_, muzzle, _, way, *_) in flown:
            self.assertLess(math.dist(muzzle, self.bot.position), 1.8)
            self.assertAlmostEqual(math.hypot(*way), 1.0)

    def test_whom_he_leaves_alone(self):
        self.group.members.remove(self.far)
        for one, name, value in ((self.group, "alert", False), (self.near, "eyes", {None: 0}), (self.near, "immune", True), (self.near, "arrival", "door"),
                                 (self.near, "pos", [bots.RANGE + self.bot.position[0] + 1, *self.bot.position[1:]]), (self.bot.combat, "dead", True)):
            with self.subTest(name), patch.object(one, name, value):
                self.shoots()
                self.assertEqual(self.lost(self.near), 0)
        with patch.object(self.a, "guarded", lambda eid: True):
            self.shoots()
        self.assertEqual(self.lost(self.near), 0)

    def test_a_shield_comes_first(self):
        shield = types.SimpleNamespace(now=100.0, full=100.0, element=2, hit=0.0)
        self.a.shields.on[self.near.eid] = shield
        self.bots.hit(self.bot, self.near, 30.0)
        self.assertLess(shield.now, 100.0)
        self.assertEqual(self.lost(self.near), 0)
        for _ in range(60):
            self.bots.hit(self.bot, self.near, 5.0)
        self.assertEqual(shield.now, 0)
        self.assertGreater(self.lost(self.near), 0)


class Suffering(Foes):
    """Enemies go for the bots, too."""
    clock = 5000.0

    def setUp(self):
        super().setUp()
        self.group.members.remove(self.far)
        del self.a.monsters[self.far.eid]
        self.heard = []
        self.a.entity_call = lambda name, *args, eid=None: self.heard.append((name, args, eid))
        self.now = self.bots.then = self.clock  # the server asks the clock itself here and there
        self.bot.again = 0.0
        for change in (patch.object(bots.time, "monotonic", lambda: self.clock),
                       patch.object(revive, "time", types.SimpleNamespace(monotonic=lambda: self.clock, time=time.time)), patch.object(bots, "HITS", 0.0), patch.object(self.a.combat, "harder", lambda enemy: 1.0)):
            change.start()
            self.addCleanup(change.stop)

    def tick(self, times=1):
        for _ in range(times):
            self.clock += TICK
            super().tick()

    def said(self, command):
        return [args[1] for name, args, eid in self.heard if name == "State.HandleFromRPC" and args[0] == command and eid == self.bot.avatar_id]

    def dies(self):
        self.bot.combat.hurt = 0.0
        self.bot.combat.wound(self.near, 1e6)

    def test_he_is_one_of_those_they_go_for(self):
        chosen = set()
        for _ in range(60):
            self.near.picks = 0.0
            self.bots.lure(self.near, self.now)
            chosen.add(self.a.enemies.target(self.near))
        self.assertEqual(chosen, {self.a, self.bot})
        self.near.in_sight = False
        self.near.picks = 0.0
        self.bots.lure(self.near, self.now)
        self.assertIs(self.a.enemies.target(self.near), self.a)

    def test_only_who_is_there(self):
        self.near.bait = self.bot
        self.assertIs(self.a.enemies.target(self.near), self.bot)
        self.dies()
        self.assertIs(self.a.enemies.target(self.near), self.a)
        self.bots.lure(self.near, self.now)
        self.assertIsNone(self.near.bait)
        self.near.bait = self.bot
        self.bots.leave()
        self.assertIs(self.a.enemies.target(self.near), self.a)

    def test_the_shield_first(self):
        body = self.bot.combat
        body.wound(self.near, 100.0)
        self.assertEqual((body.life["shield"], body.life["hp"]), (400.0, 250.0))
        body.hurt = 0.0
        body.wound(self.near, 500.0)
        self.assertEqual((body.life["shield"], body.life["hp"]), (0.0, 200.0))
        with patch.object(self.bots, "lure"), patch.object(self.bots, "fight"):
            self.tick(100)
        self.assertEqual(body.life, body.full)

    def test_a_shot_needs_its_time(self):
        self.near.bait, self.near.picks = self.bot, self.now + 1e6
        with patch.object(bots, "AT_HIM", 1.0):
            self.bots.shot_at(self.near, 50.0)
        self.assertEqual(self.bot.combat.life["shield"], 500.0)
        self.tick(10)
        self.assertEqual(self.bot.combat.life["shield"], 450.0)
        self.near.bait = None
        with patch.object(bots, "AT_HIM", 1.0):
            self.bots.shot_at(self.near, 50.0)
        self.assertEqual(self.bots.flying, [])

    def test_he_falls_and_gets_up_by_himself(self):
        self.dies()
        self.tick(3)
        died, = self.said(bots.combat.STATE_DIE)  # once, also if it goes on
        self.assertEqual(died["fromEntityID"], self.near.eid.decode())
        self.assertEqual(self.bot.shots, 0)
        spot = self.bot.position
        self.goes(*[(self.a.position[0] + step, *self.a.position[1:]) for step in range(5)])
        self.assertEqual(self.bot.position, spot)
        self.tick(round(bots.RISES / TICK) + 2)
        self.assertFalse(self.bot.combat.dead)
        self.assertEqual(len(self.said(bots.combat.STATE_REBORN)), 1)
        self.assertLess(math.dist(self.bot.position, self.a.position), 5.0)
        self.assertEqual(self.bot.combat.life, self.bot.combat.full)

    def test_a_player_helps_him(self):
        self.a.others.shown[self.bot.avatar_id] = self.bot
        self.dies()
        self.a.position = self.bot.position
        helper = self.a.others.revive
        helper.begin(self.bot.avatar_id.decode())
        self.assertIs(self.bot.others.revive.by, self.a)
        for _ in range(30):
            self.a.snd_buf.clear()  # his client has acknowledged it
            self.tick()
        self.assertFalse(self.bot.combat.dead)
        self.assertIsNone(self.bot.others.revive.by)


class Moving(unittest.TestCase):
    """How a bot moves his body (botposes.py)."""
    @staticmethod
    def nodes(body):
        """[(node, its numbers)]. Of a node of a weapon only its place in the page: the client takes the pages in turn."""
        numbers, found, last = shape(body)[0], [], 0
        while numbers:
            many = numbers[0] // 2
            last += numbers[1]
            found.append((last % 4096 if last > 4096 else last, *numbers[2:2 + many]))
            numbers = numbers[2 + many:]
        return found

    def test_as_in_the_recording(self):
        """The nodes of frames that the client of a player has sent, as each character with a weapon of each kind."""
        for role, gun, low, up, jog, sprint in (
                ("h104", "aw08c01", [173, 1492, 1095, 732, 1115, 1118, 1160], [171, 172, 1492, 1095, 732, 1115, 1118, 1159],
                 [294, 212, 1492, 1095, 1481, 231, 1115, 1118, 1160, 1093], [294, 216, 1492, 1095, 1481, 235, 1118, 1160, 1093]),
                ("h108", "aw06c01", [391, 182, 1492, 1095, 732, 1115, 1116, 1155], [391, 179, 181, 1492, 1095, 732, 1115, 1116, 1154],
                 [391, 323, 224, 1492, 1095, 1481, 191, 1115, 1116, 1155, 1093], [391, 323, 228, 1492, 1095, 1481, 195, 1116, 1155, 1093]),
                ("h109", "aw11c01", [190, 1492, 1095, 732, 1115, 1164], [288, 98, 191, 1492, 1095, 735, 1115, 1167],
                 [301, 208, 213, 214, 1492, 1095, 1481, 269, 1115, 1164, 1093], [301, 212, 1492, 1095, 1481, 273, 1164, 1093]),
                ("h115", "aw14c01", None, [72, 176, 177, 1492, 1095, 732, 1115, 1120, 1162],
                 [72, 295, 218, 1492, 1095, 1481, 248, 1115, 1120, 1163, 1093], [72, 295, 222, 1492, 1095, 1481, 252, 1120, 1163, 1093]),
                ("h104", "aw03c01", [172, 1492, 1095, 732, 1115, 1116, 1155], [169, 171, 1492, 1095, 732, 1115, 1116, 1154],
                 [305, 212, 1492, 1095, 1481, 191, 1115, 1116, 1155, 1093], [305, 217, 1492, 1095, 1481, 198, 1116, 1155, 1093])):  # a sprint of his own
            for body, recorded in ((botposes.stands(role, gun), low), (botposes.aims(1.0, 0.0, role, gun), up), (botposes.JOG.body(0.5, role, gun), jog),
                                   (botposes.run(True, role, gun).body(0.5, role, gun), sprint)):
                if recorded:
                    self.assertEqual([node for node, *_ in self.nodes(body)], recorded, (role, gun))

    def test_everybody_with_what_he_can_carry(self):
        """Nobody gets the numbers of somebody else for a weapon that he can have, or for the rifle of the bots."""
        roles, guns = combat.table("RoleData"), combat.table("WeaponData")
        for role in characters.everybody():
            if not roster.ROLE.fullmatch(role):  # the player's own ones were never recorded: they stand as Wolf does
                self.assertEqual({*roles[role]["primarySlotGunType"], botposes.RIFLE} - {*botposes.PLACES[role]}, set(), role)
        for gun, kind in (("aw01c02", 1), ("aw03s02", 1), ("aw02s02", 3), ("aw13c02", 1), (None, 1)):  # by the graph of the weapon; no such Primary: a rifle
            self.assertIs(botposes.holds("h104", gun)[0], botposes.ARMS[kind], (gun, guns.get(gun, {}).get("graphID")))

    def test_the_hands(self):
        """Both hands on the weapon, but not with two pistols; and a bow that is drawn."""
        self.assertEqual([shape(botposes.aims(0.0, 0.0, role, gun))[1][place] for role, gun in (("h103", "aw07c01"), ("h109", "aw11c01")) for place in (0, 15)], [0, 0, 1, 5000])
        self.assertEqual([shape(botposes.stands(role, gun))[1][place] for role, gun in (("h103", "aw07c01"), ("h109", "aw11c01")) for place in (0, 15)], [0, 0, 1, 0])
    def test_the_seam_of_his_steps(self):
        bot = types.SimpleNamespace(role="h308", gun="aw01c02", speed=7.2, stepped=-9.0, posed=0.0, pace=0.0, sprints=False, steps=0.0, others=types.SimpleNamespace())
        at = []
        for step in range(1, 60):
            bots.Bot.pose(bot, 100.0 + step * TICK)
            at.append(shape(bot.others.body)[0][5])
        steps = [(b - a) % botposes.SPRINT.length for a, b in zip(at, at[1:])]
        self.assertLessEqual(max(steps) - min(steps), 2)

    def test_he_does_not_change_his_gait_all_the_time(self):
        bot = types.SimpleNamespace(role="h308", gun="aw01c02", speed=0, stepped=-9.0, posed=0.0, pace=0.0, sprints=False, steps=0.0, others=types.SimpleNamespace())
        seen = []
        for step, bot.speed in enumerate((4.0, 5.5, 6.5, 5.5, 5.2, 4.9, 5.5)):
            bots.Bot.pose(bot, 100.0 + step * TICK)
            seen.append(bot.sprints)
        self.assertEqual(seen, [False, False, True, True, True, False, False])

    def test_he_looks_up_and_down(self):
        nodes, variables = shape(botposes.aims(0.0, -0.1376))
        self.assertEqual((nodes[-2], variables[12]), (-31, -688))  # recorded
        self.assertEqual(shape(botposes.aims(0.0, 3.0))[0][-2], 100)


if __name__ == "__main__":
    unittest.main()
