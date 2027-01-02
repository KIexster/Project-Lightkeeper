"""Ginunaga, the first part of Elivagar (server/ginunaga.py), without the game: one player alone, two and six."""
import os
import sys
import threading
from types import SimpleNamespace

limit = threading.Timer(90, lambda: (print("FAIL it takes too long", flush=True), os._exit(1)))  # a loop without an end must not fill the memory
limit.daemon = True
limit.start()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402  (it loads the server's modules in the right order)
import combat  # noqa: E402
import ginunaga  # noqa: E402
import missions  # noqa: E402
import orbs  # noqa: E402
import zauul  # noqa: E402


def check(name, got, want=True):
    simfight.check(name, float(got), float(want))


if not missions.script(200501):
    print("the level script is missing: nothing to test")
    sys.exit(0)
for dungeon in (200501, 200504):
    plan = missions.plan(dungeon)
    check(f"{dungeon}: one thing in place of two hundred steps", [list(step)[0] for step in plan] == ["go", "go", "quest"])
    check("enemies at every candelabrum and gate", min(len(group) for (_, number), group in plan[2]["ginunaga"]["crews"].items() if number != 1) > 0)
plan = missions.plan(200501)
known = combat.table("BasePrefab/MonsterPrefab")
check("the client knows every enemy", all(kind in known for kind in (ginunaga.GUARDIAN, ginunaga.DROWNER, ginunaga.PIERCING, ginunaga.SPREAD, *ginunaga.NAMED.values(),
                                                                    *(enemy[0] for group in plan[2]["ginunaga"]["crews"].values() for enemy in group))))


class Clock:
    now = 1000.0
    monotonic = staticmethod(lambda: Clock.now)
    time = staticmethod(lambda: Clock.now)


ginunaga.time = zauul.time = orbs.time = Clock
orbs.strikes = SimpleNamespace(arm=lambda who, *rest: "kinetic", disarm=lambda *rest: None, usable=zauul.strikes.usable)


class Player(SimpleNamespace):
    __hash__ = object.__hash__


class World:
    """The fight with so many players."""
    def __init__(self, players, dungeon=200501):
        self.s = s = simfight.session()
        s.dungeon, s.step, self.waits, self.made, self.props, self.told, self.foes, self.ended = dungeon, 2, [], 0, {}, [], {}, 0
        s.create_in_space, s.remove_entity = self.create, self.remove
        s.set_props = lambda eid, props: self.props.setdefault(eid, {}).update(props)
        s.later = lambda seconds, step, what: self.waits.append((Clock.now + seconds, what))
        s.entity_call = lambda name, *args, eid=None: self.told.append((name, *args[:1]))
        s.strikes.data = b"data"
        s.reinforce = lambda enemies: s.helpers.extend([self.comes(*enemy[:2]) for enemy in enemies])
        s.held = lambda: setattr(self, "ended", self.ended + 1)
        self.team = [s, *(Player(avatar_id=f"friend{i}".encode(), entity_call=s.entity_call, set_attr=lambda *args: None, crew=SimpleNamespace(
            later=lambda what, *args: what(*args))) for i in range(1, players))]
        for one in self.team:
            one.last_seen = float("inf")  # his client is there all the time (orbs.SILENT)
            one.position, one.teleport = (-50.0, 4.0, -840.0), lambda spot, yaw=0.0, one=one: setattr(one, "position", tuple(spot))
            one.buffs = {}
            one.leviathan = SimpleNamespace(buff=lambda eid, number, count=1, *rest, one=one: one.buffs.update({number: count}))
            one.combat = SimpleNamespace(dead=False, back=None, full={"hp": 1000.0}, hurt=0.0)
            one.combat.wound = lambda enemy, amount, skill, one=one: setattr(one.combat, "hurt", one.combat.hurt + amount)
            one.combat.fall = lambda spot, yaw, one=one: self.fall(one, spot, yaw)
        s.crew = SimpleNamespace(members=lambda: self.team, standing=lambda: [one for one in self.team if not one.combat.dead], later=lambda what, *args: what(*args))
        s.fight, s.helpers, s.acts.duel, s.acts.slag = [], [], None, []
        s.acts.move = lambda key: self.told.append(("moves", key))
        s.acts.duel = self.fight = ginunaga.Ginunaga(s, **missions.plan(dungeon)[2]["ginunaga"])
        self.fight.nodes, self.fight.told = {}, {}

    def create(self, kind, props, spot, *more):
        self.made += 1
        eid = f"{kind}{self.made}".encode()
        self.s.guids[eid], self.props[eid] = self.made, dict(props)
        return eid

    def remove(self, eid):
        self.s.guids.pop(eid, None)
        self.s.monsters.pop(eid, None)

    def comes(self, kind, spot):
        eid = self.create("enemy", {}, spot)
        self.foes[eid] = SimpleNamespace(eid=eid, prefab_id=kind, pos=list(spot))
        self.s.monsters[eid] = 100.0
        return eid

    def fall(self, one, spot, yaw):
        one.combat.dead, one.combat.back = True, (spot, yaw)
        self.fight.dead(one)

    def rise(self):
        for one in self.team:
            if one.combat.dead:
                one.combat.dead, one.position = False, tuple(one.combat.back[0])

    def run(self, seconds):
        for _ in range(int(seconds * 4)):
            Clock.now += 0.25
            due = [wait for wait in self.waits if wait[0] <= Clock.now]
            self.waits = [wait for wait in self.waits if wait[0] > Clock.now]
            for _, what in due:
                what()

    def kill(self, eid):
        if self.s.monsters.get(eid, 0) > 0:
            self.s.monsters[eid] = 0
            self.fight.gone(self.foes[eid])

    def said(self, message):
        return ("ShowTipsByMessageID", message) in self.told

    def trench(self, who):
        """Up to the runes on the gate."""
        fight = self.fight
        for _ in range(fight.count() - 1):
            self.kill(fight.target)
            fight.orb.take(who)
            who.position = fight.places[fight.gate, fight.opened]
            self.run(0.5)
        for eid in list(fight.left):
            self.kill(eid)
        self.run(1.5)
        return fight.close

    def throw(self, who, right=True):
        """At one of the runes."""
        fight = self.fight
        fight.orb.take(who)
        fight.orb.fly(tuple(who.position))
        thing = next(eid for eid, rune in fight.runes.items() if (rune == fight.rune) == right)
        fight.orb.land(tuple(who.position), thing)

    def door(self):
        return tuple(missions.place(self.fight.script[self.fight.keys[f"外场大门{self.fight.gate}"]]))

    def wish(self, who):
        """He kills the marked one and brings what he leaves to the brazier."""
        for _ in range(60):
            if self.fight.drowner:
                break
            self.run(0.5)
        self.kill(self.fight.drowner)
        self.fight.wishes[-1].take(who)
        who.position = self.fight.brazier
        self.run(0.5)


def last(world, away=None):
    """The palace, from the moment when everybody is in the mirage. Says whether it came to an end. Somebody can be away from the platform."""
    fight = world.fight
    for phase in ("palace", "hall"):
        if fight.phase != phase:
            return False
        for eid in list(fight.left):
            world.kill(eid)
        world.run(1.5)
    for one in world.team:
        one.position = (223.0, 1.0, 753.0) if one is not away else (223.0, 1.0, 783.0)
    if away:
        world.run(50)
        if fight.phase != "hall":
            return False
        world.run(12)
    world.run(17)
    return world.ended == 1


one = World(1)
fight, me = one.fight, one.s
one.run(3)
check("the Eye is in the first candelabrum, and the next one is locked", fight.at == 1 and fight.opened is None and bool(fight.target))
fight.orb.take(me)
me.position = fight.places[1, 2]
one.run(1)
check("a locked one does not take it", fight.at, 1)
one.run(15)
check("after 15 seconds it is back", not fight.orb.own and fight.orb.home == fight.above(1) and one.said(zauul.RETURNS))
check("the guardian and the Cabal at the gate: then there are three runes", one.trench(me) and sorted(fight.runes.values()) == [1, 2, 3])
cave = one.props[me.acts.scene[fight.keys["教学显示图案灯柱火盆"]]]
check("the right one is in the cave", cave["runeIndex"] == fight.rune and cave["Status_state"] == ginunaga.SHOWS)
me.position = one.door()
one.throw(me, right=False)
check("a wrong one hurts who stands there, and the gate stays shut", me.combat.hurt == 400 and fight.phase == "trench")
one.run(16)
me.position = (0.0, 4.0, -700.0)
one.throw(me)
one.run(1)
check("the right one opens it", fight.phase == "open" and fight.orb is None and not me.acts.slag)
one.run(5)
check("nothing more happens before he goes through", fight.phase == "open" and not fight.inside)
me.position = one.door()
one.run(0.5)
check("then he is in the mirage, beside the brazier", fight.phase == "mirage" and fight.inside == [me] and me.position[2] > 0 and fight.lamp, 1)
one.run(20)
check("in the light nothing happens to him", me.buffs.get(ginunaga.LAYER, 0), 0)
me.position = (200.0, 4.0, 820.0)
one.run(13)
check("outside of it he has a layer every four seconds", fight.layers[me], 3)
me.position = next(iter(fight.purple.values()))
one.run(0.5)
check("a purple orb takes them away", me.buffs[ginunaga.LAYER] == 0 and len(fight.grows) == 1)
me.position = fight.brazier
one.run(21)
check("and is there again after some time", len(fight.grows), 0)
one.wish(me)
check("with one orb in the brazier he sees the rune", fight.shown and not fight.burning and bool(one.props[me.acts.scene[fight.keys[fight.lamp_name]]]["Status_state"] & ginunaga.SHOWS))
rune = fight.rune
one.run(7)
check("and then he is in the trench again, at the next gate", fight.phase == "trench" and not fight.inside and me.position[2] < 0 and fight.gate, 2)
check("with the same rune, which he is told at the gate", one.trench(me) and fight.rune == rune and "It is" in fight.next(me)[0])
for gate in (2, 3):
    one.throw(me)
    me.position = one.door()
    one.run(1)
    one.wish(me)
    one.run(7)
    check("so on", one.trench(me) and fight.gate == gate + 1)
one.throw(me)
one.run(4)
check("after the fourth gate he is in the mirage for good", fight.phase == "palace" and me.position[2] > 0)
check("the palace, the platform, and the end", last(one))

one = World(1)
one.trench(one.s)
one.throw(one.s)
one.s.position = one.door()
one.run(1)
one.s.position = (400.0, 0.0, 500.0)
one.run(41)
check("ten layers kill him", one.s.combat.dead)
one.rise()
check("he comes back beside the brazier", zauul.math.dist(one.s.position, one.fight.brazier) < 10)
one.run(150)
check("nobody feeds it: it goes out, and everybody dies", one.said(ginunaga.LOW) and one.said(ginunaga.STARVED))
one.rise()
one.run(5)
check("then it burns again, and he is still there", one.fight.fuel > 90 and one.fight.phase == "mirage")

two = World(2)
a, b = two.team
two.trench(a)
two.throw(a)
b.position = two.door()
a.position = (0.0, 4.0, -700.0)
two.run(1)
check("two players: one goes, the other stays", two.fight.inside == [b] and two.fight.phase == "trench" and two.fight.gate == 2 and a.position[2] < 0)
two.trench(a)
check("only the one in the mirage sees the rune", two.fight.shown and "It is" in two.fight.next(b)[0] and "It is" not in two.fight.next(a)[0])
two.throw(a)
lamp = two.fight.lamp
check("the next brazier is beside the first one", lamp in (2, 5))
a.position = two.door()
two.run(1)
check("the last one is not taken out of the trench", two.fight.inside == [b] and two.fight.gate == 3)
two.team.remove(a)
two.run(1)
check("if he leaves the game, the other one is put in the trench", not two.fight.inside and b.position[2] < 0)

hard = World(3, 200504)
check("the harder form gets to its first gate", hard.trench(hard.s))
six = World(6)
for gate in (1, 2, 3):
    who = next(one for one in six.team if one not in six.fight.inside)
    check("six players get to the gate", six.trench(who))
    six.throw(who)
    who.position = six.door()
    six.run(1)
    check("one more is in the mirage", len(six.fight.inside), gate)
    six.wish(six.fight.inside[0])
    for one in six.fight.inside:
        one.position = six.fight.brazier
who = next(one for one in six.team if one not in six.fight.inside)
six.trench(who)
six.team[0].position = (0.0, -60.0, 0.0) if six.team[0] not in six.fight.inside else six.team[0].position
six.run(0.5)
check("who falls is put back", all(one.position[1] > ginunaga.DEEP for one in six.team))
six.throw(who)
six.run(4)
check("after the last gate all six are there", len(six.fight.inside) == 6 and all(one.position[2] > 0 for one in six.team))
check("one who is away from the platform does not hold them up for ever", last(six, six.team[-1]))
six.fight.leave()
six.s.acts.duel = None
count = len(six.waits)
six.run(8)
check("after it nothing of it goes on", len(six.waits), 0)
simfight.done()
