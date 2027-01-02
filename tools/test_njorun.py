"""Njorun, the last part of Elivagar (server/njorun.py), without the game: one player alone, two, three and six."""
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
import njorun  # noqa: E402
import orbs  # noqa: E402

BOSS, FULL = b"boss", 1e6


def check(name, got, want=True):
    simfight.check(name, float(got), float(want))


if not missions.script(200503):
    print("the level script is missing: nothing to test")
    sys.exit(0)
for dungeon in (200503, 200506):
    plan = missions.plan(dungeon)
    check(f"{dungeon}: one fight in place of the general plan", [next(iter(step)) for step in plan][:2] == ["go", "go"] and len(plan) == 3 and "njorun" in plan[2])
    check("with her, and nobody else", [enemy[0] for enemy in plan[2]["enemies"]] == [njorun.BOSS])
known = combat.table("BasePrefab/MonsterPrefab")
check("the client knows every enemy", all(kind in known for kind in (
    njorun.BOSS, njorun.PAIR, njorun.FLOWER, njorun.SOLDIER, njorun.SNIPER, njorun.PIERCING, njorun.RAPID, njorun.BEAST, njorun.CENTURION)))


class Clock:
    now = 1000.0
    monotonic = staticmethod(lambda: Clock.now)
    time = staticmethod(lambda: Clock.now)


njorun.time = ginunaga.time = orbs.time = Clock
orbs.strikes = SimpleNamespace(arm=lambda who, *rest: "kinetic", disarm=lambda *rest: None, usable=njorun.strikes.usable)


class Player(SimpleNamespace):
    __hash__ = object.__hash__


class World:
    """The fight with so many players."""
    def __init__(self, players, dungeon=200503):
        self.s = s = simfight.session()
        s.dungeon, s.step, self.waits, self.made, self.props, self.told, self.foes = dungeon, 2, [], 0, {}, [], {}
        s.create_in_space, s.remove_entity = self.create, self.remove
        s.set_props = lambda eid, props: self.props.setdefault(eid, {}).update(props)
        s.set_attr = lambda eid, path, value, *more: self.props.setdefault(eid, {}).update({tuple(path): value})
        s.later = lambda seconds, step, what: self.waits.append((Clock.now + seconds, what))
        s.entity_call = lambda name, *args, eid=None: self.told.append((name, *args[:1]))
        s.strikes.data, s.strikes.protect = b"data", lambda enemy, on: setattr(enemy, "immune", on)
        s.reinforce = lambda enemies: s.helpers.extend([self.comes(*enemy[:2]) for enemy in enemies])
        s.enemies.find = self.foes.get
        s.enemies.stop = lambda enemy, *more: None
        s.enemies.put = lambda enemy, spot: setattr(enemy, "pos", list(spot))
        self.team = [s, *(Player(avatar_id=f"friend{i}".encode(), entity_call=s.entity_call, set_attr=lambda *args: None, crew=SimpleNamespace(
            later=lambda what, *args: what(*args))) for i in range(1, players))]
        for one in self.team:
            one.last_seen = float("inf")  # his client is there all the time (orbs.SILENT)
            one.position, one.teleport = (-65.0, 4.0, -1.0), lambda spot, yaw=0.0, one=one: setattr(one, "position", tuple(spot))
            one.buffs = {}
            one.leviathan = SimpleNamespace(buff=lambda eid, number, count=1, *rest, one=one: one.buffs.update({number: count}))
            one.combat = SimpleNamespace(dead=False, back=None, full={"hp": 1000.0}, hurt=0.0)
            one.combat.wound = lambda enemy, amount, skill, one=one: setattr(one.combat, "hurt", one.combat.hurt + amount)
            one.combat.fall = lambda spot, yaw, one=one: self.fall(one, spot, yaw)
        s.crew = SimpleNamespace(members=lambda: self.team, standing=lambda: [one for one in self.team if not one.combat.dead], later=lambda what, *args: what(*args))
        s.fight, s.helpers, s.acts.duel, s.acts.slag = [BOSS], [], None, []
        self.comes(njorun.BOSS, (0.0, 3.6, 0.0), BOSS, FULL)
        self.boss = self.foes[BOSS]
        s.acts.duel = self.fight = njorun.Njorun(s)
        self.fight.nodes, self.fight.told = {}, {}

    def create(self, kind, props, spot, *more):
        self.made += 1
        eid = f"{kind}{self.made}".encode()
        self.s.guids[eid], self.props[eid] = self.made, dict(props)
        return eid

    def remove(self, eid):
        self.s.guids.pop(eid, None)
        self.s.monsters.pop(eid, None)

    def comes(self, kind, spot, eid=None, health=10000.0):
        eid = eid or self.create("enemy", {}, spot)
        self.foes[eid] = SimpleNamespace(eid=eid, prefab_id=kind, pos=list(spot), led=False, marches=False, immune=False)
        self.s.guids[eid], self.s.full[eid], self.s.monsters[eid], self.s.places[eid] = 1, health, health, spot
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

    def scene(self, name):
        return self.props.get(self.s.acts.scene.get(self.fight.keys[name]))

    def gather(self):
        """Each on a plate, the first half of the six on the one side."""
        for one, key in zip(self.team, self.fight.plates):
            one.position = tuple(missions.place(self.fight.script[key]))
        self.run(4)

    def reveal(self):
        """Up to the rune above the brazier."""
        fight = self.fight
        who = fight.on_side(fight.reveals)[0]
        self.run(5)
        if fight.reveals in fight.limbs:
            self.sever(fight.limbs[fight.reveals])
        fight.wishes[0].take(who)
        who.position = fight.brazier
        self.run(0.5)
        return who

    def go(self, key, who):
        """With the Eye to a candelabrum."""
        if not self.fight.eye.own:
            self.fight.eye.take(who)
        who.position = self.fight.search_room.places[key]
        self.run(0.5)

    def solve(self, who):
        fight = self.fight
        for key in [key for key, rune in fight.runes.items() if rune == fight.rune and key not in fight.lit]:
            self.go(key, who)
            fight.use(self.s.acts.scene[key], who)

    def half(self):
        """One half, by the whole team."""
        fight = self.fight
        self.reveal()
        if len(self.team) == 1:
            self.run(7)
        self.kill(fight.champion)
        out = fight.on_side(1 - fight.reveals)
        if len(out) > 1:
            fight.use(fight.ball, out[0])
        self.solve(out[-1])
        self.run(4)

    def down(self):
        """The slide."""
        for one in self.team:
            one.position = (-40.0, 3.3, 0.0)
        self.run(0.5)

    def shoot(self, eid, kind, number, amount=1e6, who=None):
        return self.fight.cost(eid, {combat.KEY_HIT_PART: f"{kind}{number}"}, amount, who or self.s)

    def sever(self, limbs):
        for _ in range(9):
            if limbs.blue:
                self.shoot(limbs.eid, njorun.BLUE, min(limbs.blue))
        return not limbs.eyes

    def flower(self):
        """From the hall until she can be hurt."""
        self.run(42)
        limbs = self.fight.limbs[None]
        self.sever(limbs)
        self.run(6)
        return self.fight.phase == "weak"


one = World(1)
fight, me = one.fight, one.s
check("she is not there at first", one.boss.immune and one.boss.pos[1] < -50)
one.run(6)
check("nothing begins without the plates", fight.phase == "plates")
one.gather()
check("one alone is in the room with the brazier", fight.phase == "rooms" and fight.sides[me] == fight.reveals and me.position[1] > 600)
check("three of the six are right", list(fight.runes.values()).count(fight.rune), 3)
check("there is no orb yet", not fight.wishes)
one.run(10)
check("the two tentacles are there, one with a blue eye", len(fight.limbs) == 1 and len(fight.limbs[fight.reveals].blue) == 1)
limbs = fight.limbs[fight.reveals]
blue, red = min(limbs.blue), next(number for number in limbs.eyes if number not in limbs.blue)
check("a shot costs the tentacle itself nothing", one.shoot(limbs.eid, njorun.BLUE, blue, 1.0), 0)
check("and its eye lives on", blue in limbs.eyes)
one.shoot(limbs.eid, njorun.RED, red)
check("who shoots the red eye dies", me.combat.dead)
one.rise()
one.shoot(limbs.eid, njorun.BLUE, blue)
check("without the blue one the red one turns blue", limbs.blue == {red})
one.shoot(limbs.eid, njorun.BLUE, red)
check("then both are gone, and there is an orb", not fight.limbs and limbs.eid not in me.monsters and len(fight.wishes) == 1)
me.position = (-60.0, 650.0, 30.0)
one.run(9)
check("outside of the light there are layers", fight.layers[me], 2)
one.reveal()
check("an orb in the brazier shows the rune", fight.shown and bool(one.props[me.acts.scene[fight.light_room.lamp]]["Status_state"] & njorun.SHOWS))
one.run(7)
check("and then he is in the other room, with the champion", fight.sides[me] == 1 - fight.reveals and bool(fight.champion) and "You need" in fight.next(me)[0])
fuel = fight.fuel
check("the brazier is full again", fuel > 98)
one.run(30)
check("the fire waits for him", fight.fuel, fuel)
one.kill(fight.champion)
check("he needs no illusion", fight.ball is None and bool(fight.eye))
wrong = next(key for key, rune in fight.runes.items() if rune != fight.rune)
one.go(wrong, me)
check("he reads which rune it is", "This candelabrum has" in fight.next(me)[0])
was = fight.rune
fight.use(me.acts.scene[wrong], me)
check("a wrong one kills him, and there is another rune", me.combat.dead and not fight.lit and fight.rune != was and list(fight.runes.values()).count(fight.rune) == 3)
one.rise()
one.solve(me)
one.run(4)
check("after one half comes the slide", fight.phase == "slide" and me.position[1] > 300)
fight.touched(me.acts.scene[fight.keys["GH2第三关造成伤害触手2"]], me)
fight.touched(me.acts.scene[fight.keys["GH2第三关造成伤害触手2"]], me)
check("a tentacle there costs 70 %, and only once", me.combat.hurt, 700)
me.combat.hurt = 0.0
one.run(2.25)
fight.touched(me.acts.scene[fight.keys["GH2第三关造成伤害触手3"]], me)
check("a later one counts again", me.combat.hurt, 700)
fight.touched(b"something else", me)
check("and nothing else does", me.combat.hurt, 700)
one.run(62)
check("who does not get down is put there, and she comes", fight.phase == "hunt" and me.position[1] < 10 and not one.boss.immune and one.boss.pos[1] > 0)
check("one can hurt her already", fight.cost(BOSS, {combat.KEY_HIT_PART: "x"}, 1000.0, me) is None)
check("but not kill her", fight.cost(BOSS, {combat.KEY_HIT_PART: "x"}, 2 * FULL, me), 0.9 * FULL)
me.position = (0.0, 4.0, 12.0)
one.run(9)
check("between the domes there are layers", fight.layers.get(me, 0) > 0)
wave = World(3)
fight, (who, near, far) = wave.fight, wave.team
who.position, near.position, far.position = (10.0, 4.0, 0.0), (12.0, 4.0, 0.0), (-40.0, 4.0, 0.0)
fight.hunt()
wave.run(7.5)
check("she dives", wave.boss.immune and wave.boss.pos[1] < 0 and fight.dives == 0)
near.position = (40.0, 4.0, 0.0)
wave.run(3)
check("and comes up where most of them were", not wave.boss.immune and wave.boss.pos[0] in (10.0, 12.0) and wave.boss.pos[1] > 0)
wave.run(1.5)
check("the wave hurts only who is still there", [player.combat.hurt for player in wave.team] == [500.0, 0.0, 0.0])
who.position = (-40.0, 4.0, 0.0)
wave.run(27)
check("three times", fight.dives == 3 and fight.phase == "hunt")
wave.run(5)
check("and then her tentacles", fight.phase == "tail")
fight = one.fight
me.position = tuple(missions.place(fight.script[fight.domes[0]]))
one.run(30)
check("in a dome they go", fight.layers.get(me, 0), 0)
one.run(5)
check("then the nine tentacles, four of them blue, and she is away", fight.phase == "tail" and len(fight.limbs[None].eyes) == 9 and len(fight.limbs[None].blue) == 4 and one.boss.immune)
check("all of them go", one.sever(fight.limbs[None]) and fight.phase == "pull")
me.position, me.combat.hurt = (5.0, 4.0, 5.0), 0.0
one.run(6)
check("who is near the middle is pulled and thrown out", me.combat.hurt == 300 and njorun.math.hypot(me.position[0], me.position[2]) > 30)
check("now she can be hurt", fight.phase == "weak" and not one.boss.immune and one.props[BOSS]["WeakSpot_weakSpotData", njorun.HEAD, "state"] == njorun.walker.OPEN)
me.monsters[BOSS] = 0.5 * FULL
one.run(152)
check("after the time it begins in the rooms again", fight.phase == "rooms" and one.boss.immune and fight.half == 0)
check("she keeps what she has lost", me.monsters[BOSS], 0.5 * FULL)
one.half()
one.down()
check("the second time", one.flower())
check("nearly dead she screams", fight.cost(BOSS, {combat.KEY_HIT_PART: "x"}, FULL, me), 0.4 * FULL)
me.monsters[BOSS] = 0.1 * FULL
one.run(1)
check("and nothing hurts her", one.boss.immune)
one.run(200)
check("only for a moment, and she stays until the end", not one.boss.immune and fight.phase == "weak" and fight.cost(BOSS, {combat.KEY_HIT_PART: "x"}, FULL, me) is None)
one.kill(BOSS)
one.run(2)
check("then nothing of it is left", not one.s.helpers and len(one.waits) < 3)

one = World(1)
one.gather()
one.run(243)
check("if nobody feeds the brazier, everybody dies", one.said(njorun.LOW) and one.said(njorun.STARVED) and one.s.combat.dead)
one.rise()
one.run(1)
check("and it begins anew", one.fight.fuel > 95 and one.fight.phase == "rooms" and not one.s.combat.dead)

two = World(2)
two.gather()
check("two players: one in each room", sorted(two.fight.sides.values()) == [0, 1])
first = two.fight.reveals
two.half()
check("then the rooms change their parts", two.fight.half == 1 and two.fight.phase == "rooms" and two.fight.reveals == 1 - first)
was = two.fight.reveals
two.reveal()
check("the one with the candelabra is not told the rune", "You need" not in two.fight.next(two.fight.on_side(1 - was)[0])[0])
gone = two.fight.on_side(was)[0]
two.team.remove(gone)
two.run(1)
stays = two.team[0]
check("if the other one leaves the game he can go on", "You need" in two.fight.next(stays)[0] and two.fight.sides[stays] == 1 - was)

three = World(3)
three.gather()
fight = three.fight
if len(fight.on_side(1 - fight.reveals)) < 2:  # the one room has two of them: let it be this one
    fight.reveals = 1 - fight.reveals
    fight.begin()
three.kill(fight.champion)
first, second = fight.on_side(1 - fight.reveals)
fight.use(fight.ball, first)
check("the orb of the illusion is small until the rune is there", bool(fight.ball) and fight.inside is None and "condense" in fight.next(first)[0])
three.reveal()
fight.use(fight.ball, first)
check("with two in the room one goes into the illusion", fight.inside is first and 530 < first.position[1] < 560 and bool(fight.eye))
three.go(fight.search_room.stands[2], second)
check("there he sees the rune of the one where the other one stands", three.scene("GH2第三关定制内场符文")["runeIndex"] == fight.runes[fight.search_room.stands[2]])
check("and the other one does not", "This candelabrum" not in fight.next(second)[0])
three.go(next(key for key, rune in fight.runes.items() if rune == fight.rune), second)
fight.use(three.s.acts.scene[fight.stand], second)
three.go(next(key for key, rune in fight.runes.items() if rune != fight.rune and key not in fight.lit), second)
fight.use(three.s.acts.scene[fight.stand], second)
check("a wrong one kills the one who reads, and the burning one stays", first.combat.dead and not second.combat.dead and len(fight.lit) == 1
      and [rune for key, rune in fight.runes.items() if key not in fight.lit].count(fight.rune) == 2)
three.rise()
three.run(1)
fight.use(fight.ball, first)
check("he can go in again", fight.inside is first)
three.s.dungeon, first.position = 200506, (17.0, 546.0, -700.0)
three.go(fight.search_room.stands[5], second)
check("the harder form: in the dark he sees nothing", fight.stand is None)
first.position = fight.at(f"内场区域buff{1 + int(Clock.now / njorun.MOVES) % 3}")
three.run(0.25)
check("and in the light he does", fight.stand == fight.search_room.stands[5])
three.kill(fight.piercing)
check("the death of the Piercing champion leaves the next orb", len(fight.wishes), 1)
first.combat.fall((0, 0, 0), 0)
check("if he dies the big orb is there again", fight.inside is None and bool(fight.ball))

six = World(6, 200506)
six.gather()
check("six players: three in each room", sorted(six.fight.sides.values()) == [0, 0, 0, 1, 1, 1])
six.half()
six.half()
check("two halves, then the slide", six.fight.phase == "slide")
six.down()
check("and the hall", six.fight.phase == "hunt" and six.flower())
six.fight.leave()
six.s.acts.duel = None
six.run(70)
check("after it nothing of it goes on", len(six.waits), 0)
simfight.done()
