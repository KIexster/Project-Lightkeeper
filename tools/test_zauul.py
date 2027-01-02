"""Zau'ul, the second part of Elivagar (server/zauul.py), without the game: one player alone, two and six."""
import os
import sys
import threading
from types import SimpleNamespace

limit = threading.Timer(60, lambda: (print("FAIL it takes too long", flush=True), os._exit(1)))  # a loop without an end must not fill the memory
limit.daemon = True
limit.start()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402  (it loads the server's modules in the right order)
import combat  # noqa: E402
import missions  # noqa: E402
import orbs  # noqa: E402
import strikes  # noqa: E402
import zauul  # noqa: E402

BOSS = b"boss"


def check(name, got, want):
    simfight.check(name, float(got), float(want))


things = missions.script(200502)
if not things:
    print("the level script is missing: nothing to test")
    sys.exit(0)
for dungeon in (200502, 200505):
    plan = missions.plan(dungeon)
    check("one fight in place of thirty", [list(step)[0] for step in plan] == ["go", "go", "fight"], True)
groups, around = plan[2]["gladsheim"]["crews"]
check("each of the three ways has its enemies", all(len(groups[leg]) > 7 and len(around[leg]) > 3 for leg in (1, 2, 3)), True)


class Clock:
    now = 1000.0
    monotonic = staticmethod(lambda: Clock.now)
    time = staticmethod(lambda: Clock.now)


zauul.time = orbs.time = Clock
arms = []
orbs.strikes = SimpleNamespace(arm=lambda who, *rest: arms.append(who) or "kinetic", disarm=lambda *rest: arms.clear(), usable=zauul.strikes.usable)


class Friend(SimpleNamespace):
    """Another player of the team."""
    __hash__ = object.__hash__


class World:
    """A fight with so many players, in which the enemies only walk."""
    def __init__(self, players):
        self.s = s = simfight.session()
        s.dungeon, s.step, self.waits, self.made, self.props, self.told, self.foes = 200502, 2, [], 0, {}, [], {}
        s.create_in_space = self.create
        s.remove_entity = self.remove
        s.set_props = lambda eid, props: self.props.setdefault(eid, {}).update(props)
        s.set_attr = lambda eid, path, value, *more: self.props.setdefault(eid, {}).update({tuple(path): value})
        s.later = lambda seconds, step, what: self.waits.append((Clock.now + seconds, what))
        s.entity_call = lambda name, *args, eid=None: self.told.append((name, *args[:1]))
        s.strikes.data, s.strikes.protect = b"data", lambda enemy, on: setattr(enemy, "immune", on)
        s.reinforce = lambda enemies: s.helpers.extend([self.comes(*enemy[:2]) for enemy in enemies])
        self.team = [s, *(Friend(avatar_id=f"friend{i}".encode(), combat=SimpleNamespace(dead=False, back=None), entity_call=s.entity_call, position=None,
                                set_attr=s.set_attr, crew=SimpleNamespace(later=lambda what, *args: what(*args))) for i in range(1, players))]
        for one in self.team:
            one.position, one.teleport = (175.8, 19.9, -103.0), lambda spot, yaw=0.0, one=one: setattr(one, "position", tuple(spot))
        s.combat.dead = False
        s.crew.members = lambda: self.team
        s.crew.standing = lambda: [one for one in self.team if not one.combat.dead]
        s.crew.wipe = lambda: [setattr(one.combat, "dead", True) for one in self.team]
        s.enemies.find = self.foes.get
        s.enemies.walk = lambda enemy, way, *more: (setattr(enemy, "way", list(way)), setattr(enemy, "speed", 2.38))
        s.enemies.stop = lambda enemy, *more: setattr(enemy, "way", [])
        s.enemies.put = lambda enemy, spot: setattr(enemy, "pos", list(spot))
        self.comes(zauul.BOSS, plan[2]["enemies"][0][1], BOSS, 3e6)
        s.fight, s.helpers, s.acts.duel = [BOSS], [], None
        s.acts.duel = self.fight = zauul.Gladsheim(s, **plan[2]["gladsheim"])
        self.fight.nodes, self.fight.told = {}, {}
        self.boss = self.foes[BOSS]

    def create(self, kind, props, spot, *more):
        self.made += 1
        eid = f"{kind}{self.made}".encode()
        self.s.guids[eid] = self.made
        self.props[eid] = dict(props)
        return eid

    def remove(self, eid):
        self.s.guids.pop(eid, None)
        self.s.monsters.pop(eid, None)

    def comes(self, kind, spot, eid=None, health=100.0):
        eid = eid or self.create("enemy", {}, spot)
        self.foes[eid] = SimpleNamespace(eid=eid, prefab_id=kind, pos=list(spot), way=[], speed=0.0, led=False, marches=False, dazed=0.0, immune=False)
        self.s.guids[eid], self.s.full[eid], self.s.monsters[eid], self.s.places[eid] = 1, health, health, spot
        return eid

    def run(self, seconds):
        """Time passes: he walks, and what was to come comes."""
        for _ in range(int(seconds * 4)):
            Clock.now += 0.25
            left = self.boss.speed * 0.25
            while self.boss.way and left > 0:
                away = zauul.math.dist(self.boss.pos, self.boss.way[0])
                if away <= left:
                    self.boss.pos = list(self.boss.way.pop(0))
                else:
                    self.boss.pos = [a + (b - a) * left / away for a, b in zip(self.boss.pos, self.boss.way[0])]
                left -= away
            due = [wait for wait in self.waits if wait[0] <= Clock.now]
            self.waits = [wait for wait in self.waits if wait[0] > Clock.now]
            for _, what in due:
                what()

    def kill(self, eid):
        self.s.monsters[eid] = 0
        self.fight.gone(self.foes[eid])

    def clear(self):
        """All that come on the way, and the guardian."""
        for _ in range(8):
            for eid in [one for one in self.s.helpers if self.s.monsters.get(one, 0) > 0]:
                self.kill(eid)
            self.run(1.5)
            if self.fight.opened is not None:
                return True
        return False

    def carry(self, who=None):
        """He takes the Eye, and goes to the candelabrum that is open."""
        who = who or self.s
        self.fight.orb.take(who)
        who.position = self.fight.places[self.fight.opened]
        self.run(0.5)

    def hit(self, part, amount):
        return self.fight.cost(BOSS, {combat.KEY_HIT_PART: part}, amount)

    def said(self, message):
        return ("ShowTipsByMessageID", message) in self.told


def rounds(world):
    """Everything up to the throw."""
    world.carry()
    for _ in range(3):
        if not world.clear():
            return False
        world.carry()
    return world.fight.phase == "throw"


one = World(1)
fight = one.fight
one.run(5)
check("nothing happens before somebody takes the Eye", fight.leg == -1 and not one.boss.way, True)
fight.orb.take(one.s)
check("it is gone after 15 seconds", fight.orb.ends - Clock.now, 15.0)
one.run(16)
check("then it is back in the middle, and nobody has it", not fight.orb.own and fight.orb.home == fight.above(0) and one.said(zauul.RETURNS), True)
one.carry()
check("in the first candelabrum he sets off", fight.leg == 0 and bool(one.boss.way), True)
whole, goal = one.fight.path(one.fight.places[1]), one.fight.places[1]
check("the red bar: the client gets his way, from him to the candelabrum", tuple(whole[0]) == tuple(one.boss.pos) and zauul.math.dist(whole[-1], goal) < 8, True)
check("but no way to another place", one.fight.path(one.fight.places[2]) is None, True)
asked = []
him = SimpleNamespace(crew=SimpleNamespace(lead=SimpleNamespace(acts=SimpleNamespace(duel=one.fight))), entity_call=lambda *args, eid=None: asked.append((*args, eid)))
strikes.Handlers.cs_Navigate__RequestNavPath(him, b"me", 7, [[0.0, 0.0, 0.0], list(goal)])
check("the answer has the number of the question", asked == [("Navigate.OnRequestNavPath", 7, [whole], b"me")], True)
strikes.Handlers.cs_Navigate__RequestNavPath(him, b"me", 8, [[0.0, 0.0, 0.0], [1.0, 2.0, 3.0]])
check("another question has none", len(asked), 1)
check("for one player alone at 40 % of his pace", one.boss.speed, 2.38 * 0.4)
check("on his way his body cannot be hurt", one.hit("body", 1e6), 0.0)
full = one.s.full[BOSS]
for spot in zauul.RED:
    one.hit(spot, full)
check("without the red spots he stands, for one player alone 20 seconds", fight.stopped - Clock.now, 20.0)
where = list(one.boss.pos)
one.run(19)
check("and does not move", one.boss.pos == where, True)
one.run(4)
check("then he goes on, and the spots are there again", one.boss.pos != where and len(fight.open) == 4, True)

one.run(400)
check("if nobody does anything, he gets there and everybody dies", one.s.combat.dead and one.said(zauul.SEIZED), True)
check("before that one was told", one.said(zauul.ABOUT), True)
check("it goes on with the same candelabrum", fight.leg == 0 and fight.at == 1, True)
one.s.combat.dead = False

one = World(1)
fight = one.fight
one.carry()
check("the guardian opens the next one", one.clear() and fight.opened, 2)
while one.boss.way:
    one.run(1)
one.run(1)
fight.orb.take(one.s)
one.run(12)
check("he is there, but the Eye is not: nobody dies", not one.s.combat.dead and fight.since is None, True)
one.run(4)
check("it comes back, and the clock begins anew", fight.since is not None and Clock.now - fight.since < 4.0 and not one.s.combat.dead, True)
one.carry()
check("with the Eye in the next candelabrum he goes on", fight.leg == 1 and bool(one.boss.way) and not one.s.combat.dead, True)

one = World(1)
check("three rounds, then it can be thrown at him", rounds(one), True)
one.run(3)
one.fight.orb.take(one.s)
one.fight.orb.fly((one.fight.over[0], one.fight.over[1], one.fight.over[2] - 30))
one.fight.orb.land((170.0, 20.0, -80.0))
one.run(16)
check("who misses gets it back", one.fight.phase == "throw" and one.fight.orb.home == one.fight.above(1), True)
one.fight.orb.take(one.s)
one.fight.orb.land(tuple(one.boss.pos), BOSS)
check("the hit drains the baths", one.fight.phase == "baths" and one.boss.pos[1] < 14 and one.said(zauul.WEAK), True)
check("now he can be hurt, on his back four times as much", (one.hit("body", 100), one.hit("AngryBullJet", 100)) == (100, 400), True)
one.run(21)
check("who is still up there is put in", one.fight.inside(one.s), True)
one.s.monsters[BOSS] = 1e6
one.run(127)
check("one player alone has 150 seconds", one.fight.phase == "baths", True)
one.run(3)
check("then everybody is out again", not one.fight.inside(one.s) and one.fight.phase == "walk" and one.said(zauul.REGAINS), True)
check("what he has lost stays lost", one.s.monsters[BOSS], 1e6)
one.carry()
check("for one player alone he does not get faster", one.boss.speed, 2.38 * 0.4)

two = World(2)
friend = two.team[1]
two.fight.orb.take(two.s)
two.s.position, two.s.combat.dead = (180.0, 20.0, -80.0), True
two.fight.dead(two.s)
check("who carried it dies: it lies there", two.fight.orb.own is None and two.fight.orb.home != (180.0, 20.0, -80.0) and two.fight.orb.ends > Clock.now, True)
ends = two.fight.orb.ends
two.fight.orb.take(friend)
check("the other takes it, for the rest of the time", two.fight.orb.holder is friend and two.fight.orb.ends == ends, True)
two.s.combat.dead = False
two.carry(friend)
check("and brings it there: two have him at 60 %", two.boss.speed, 2.38 * 0.6)
two.clear()
two.fight.orb.take(two.s)
friend.position = (150.0, 18.0, -50.0)
two.fight.orb.fly((150.0, 19.0, -50.5))
check("thrown to a teammate, he has it", two.fight.orb.holder is friend and bool(two.fight.orb.own), True)
two.fight.orb.fly((0.0, 0.0, 0.0))
two.run(16)

six = World(6)
check("six players get through", rounds(six), True)
six.team[3].combat.dead = True
six.fight.orb.take(six.s)
six.fight.orb.land(tuple(six.boss.pos), BOSS)
check("who is down when it begins comes back in the baths", six.team[3].combat.back[0] == six.fight.baths, True)
six.run(61)
check("six players have 60 seconds", six.fight.phase == "walk", True)
check("and who is down comes back outside", six.team[3].combat.back[0][1] > 20, True)
six.carry()
check("the second time he is a fifth faster", six.boss.speed, 2.38 * 1.2)
before = len(six.waits)
six.fight.leave()
six.s.acts.duel = None
six.run(2)
check("after the fight nothing of it goes on", len([one for one in six.waits if one[0] < Clock.now + 1]), 0)
simfight.done()
