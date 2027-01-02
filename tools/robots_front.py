"""Robots fight on the Front Lines (server/frontlines.py, fronttasks.py), to find faults before a player does: one to four players who come late, leave in the
middle of it, go far away and come back, die, hold the places, destroy what is to be destroyed, use the terminals, shoot mines, carry batteries, throw bombs, take cannons and set off devices. No game, no network, nothing is saved; docs/robots.md.

    python -I tools/robots_front.py                 a minute, always the same fights (seed 1)
    python -I tools/robots_front.py --seed 7 --only 10030104

After a time nobody comes or goes any more, and those who are left fight on: then the fight has to end. In between, the screen of each has to show what the
server knows: the same things to destroy and lasers, the same place with the same players in it, one task at most. The exit code is 1 if something was wrong."""
import argparse
import collections
import contextlib
import io
import math
import os
import random
import sys
import time
import traceback

options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
options.add_argument("--tables", help="another folder with the tables of your copy")
options.add_argument("--seconds", type=float, default=50)
options.add_argument("--seed", type=int, default=1)
options.add_argument("--only", default="", help="numbers of fights")
wanted = options.parse_args()
sys.argv[1:] = [wanted.tables] if wanted.tables else []  # simfight reads it, too
sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import test_frontlines  # noqa: E402
import contracts  # noqa: E402
import frontbatteries  # noqa: E402
import frontbombs  # noqa: E402
import frontboss  # noqa: E402
import frontcannons  # noqa: E402
import frontfuses  # noqa: E402
import frontcharges  # noqa: E402
import frontlines  # noqa: E402
import frontmines  # noqa: E402
import fronttasks  # noqa: E402
import strikes  # noqa: E402

CHAOS, END = 500, 900  # ticks: how long they come and go, and when the fight must be over at the latest
MOST, EVER = 4, 7  # players at the same time, and one after the other
FAR = 9000.0, 0.0, 0.0
faults, first = collections.Counter(), {}


def fights():
    """[(number, place)] of all fights."""
    found = {}
    for space, area in frontlines.bubbles().items():
        for group in area["normalEventGroups"]:
            for number in group:
                found[number] = space
        for number in [*area["advancedEventIDs"], *(frontlines.BLOOMING.get(space) or ())[-1:]]:  # the bosses
            found[number] = space
    return sorted(found.items())


class Screen:
    """What the client of a player has been told."""
    def __init__(self, fight, one):
        self.fight, self.places, self.aims, self.scenery, self.tasks, self.behind = fight, {}, {}, set(), set(), 0
        self.rays, self.panels, self.dark = {}, {}, 0
        self.areas, self.odd = set(), 0  # the explosions he sees, and for how long the bombs and devices have been others than there should be
        self.guns, self.few = {}, 0  # the Scorch Cannons he sees, and for how long they have been others than there should be
        self.bombs, self.short = set(), 0  # the bombs he sees, and for how long there has been none or more than one
        self.mines, self.unlike = {}, 0  # those that are whole, and for how long they have been others than there are
        self.links, self.wait = set(), 0  # beams between two things, and for how long they have been wrong
        self.batteries, self.doors, self.sockets, self.wrong = {}, {}, {}, 0  # what the client knows of each
        self.barrier = ("InteractWeaponEntity", self.batteries), ("EffectDoor", self.doors), ("InteractSubmitorEntity", self.sockets)
        create, tell, remove, append, pop, attr = one.create_in_space, one.set_props, one.remove_entity, one.list_append, one.list_pop, one.set_attr

        def create_in_space(kind, props, *args, **others):
            eid = create(kind, props, *args, **others)
            if kind == "OccupyPointPVE":
                self.places[eid] = {**props, "entityIDList": list(props["entityIDList"])}
            elif kind == "Destructible":
                self.aims[eid] = props["entityKey"]
            elif kind == "SceneModelEffect":
                self.scenery.add(eid)
            elif kind == "GroupingRayTrap":
                self.rays[eid] = props["entityKey"]
            elif kind == "InteractMissileEntity":
                self.bombs.add(eid)
            elif kind == "LinkEffectMgrEntity":
                self.links.add(eid)
            elif kind == "ExplodeArea":
                self.areas.add(eid)
            elif kind == "InteractEntity":
                self.panels[eid] = args[0]
            elif kind in frontmines.LOOKS:
                self.mines[eid] = props["entityKey"]
            for name, there in self.barrier:
                if kind == name:
                    there[eid] = dict(props)
            if props.get("sunshinePrefabID") in (frontcannons.SCORCH.looks, frontcannons.CRANIUM.looks, frontcannons.SWORD.looks):
                self.guns[eid] = {"visible": True, **self.batteries.pop(eid)}
            return eid

        def set_props(eid, props, *more, **others):
            self.places.get(eid, {}).update(props)
            if props.get("Status_state") == frontmines.BROKEN:
                self.mines.pop(eid, None)
            if eid == one.avatar_id and "InteractAvatar_carryEntityID" in props:
                self.fight.hands[one] = props["InteractAvatar_carryEntityID"]
            for _, there in (*self.barrier, (None, self.guns)):
                there.get(eid, {}).update(props)
            return tell(eid, props, *more, **others)

        def remove_entity(eid, *more):
            self.places.pop(eid, None)
            self.aims.pop(eid, None)
            self.scenery.discard(eid)
            self.links.discard(eid)
            self.bombs.discard(eid)
            self.guns.pop(eid, None)
            self.areas.discard(eid)
            self.rays.pop(eid, None)
            self.panels.pop(eid, None)
            self.mines.pop(eid, None)
            for _, there in self.barrier:
                there.pop(eid, None)
            return remove(eid, *more)

        def list_append(eid, name, value):
            if eid in self.places:
                self.places[eid][name].append(value)
            return append(eid, name, value)

        def list_pop(eid, name, index):
            if eid in self.places:
                if index < len(self.places[eid][name]):
                    del self.places[eid][name][index]
                else:
                    self.fight.fault("takes somebody out of a list who is not in it")
            return pop(eid, name, index)

        def set_attr(eid, path, value, *more, **others):
            if path[0] == "Task_taskUIControlNodes" and len(path) == 2:
                (self.tasks.discard if value is None else self.tasks.add)(path[1])
            return attr(eid, path, value, *more, **others)

        one.create_in_space, one.set_props, one.remove_entity = create_in_space, set_props, remove_entity
        one.list_append, one.list_pop, one.set_attr = list_append, list_pop, set_attr


class Fight(test_frontlines.Players):
    def runTest(self):
        """unittest wants one."""

    def play(self, number, space, dice):
        self.number, self.PLACE, self.dice, self.turn = number, space, dice, 0
        self.there, self.screens, self.hands = [], {}, {}  # hands: the battery that each of them carries
        self.chased, self.best, self.healed = None, 1.0, 0  # the one who flees, the health he had last, and for how long he has had more
        self.setUp()
        try:
            self.join()
            self.there[0].frontlines.open(number)
            self.middle = frontlines.event(number)["position"]
            for self.turn in range(END):
                self.chaos() if self.turn < CHAOS else self.calm()
                self.tick(dice.choice((0.1, 0.1, 0.5, 2.0)))
                if self.there[0].frontlines.number != number:
                    return
                self.look()
            lines = self.there[0].frontlines
            self.fault(f"never ends: {len(lines.alive())} enemies, {len(lines.waiting)} waves, step {getattr(lines.task, 'number', None)}")
        except Exception:
            self.fault(traceback.format_exc().strip())
        finally:
            self.doCleanups()

    def fault(self, what):
        kind = what.split("\n")[-1].split(":")[0]
        faults[kind] += 1
        first.setdefault(kind, f"{self.number}, turn {self.turn}, {len(self.there)} players: {what}")

    def join(self):
        create = self.player

        def player(aid):  # the first things come when he arrives, so the screen has to be there before
            arrive = frontlines.FrontLines.arrive

            def arriving(lines):
                self.screens[lines.session] = Screen(self, lines.session)
                arrive(lines)
            with test_frontlines.patch.object(frontlines.FrontLines, "arrive", arriving):
                return create(aid)
        one = player(str(len(self.screens) + 1))
        if self.there and one.frontlines.front is not self.there[0].frontlines.front:
            self.fault("has a fight of his own")
        self.there.append(one)

    def chaos(self):
        dice, x = self.dice, self.dice.random()
        if x < 0.01 and len(self.there) < MOST and len(self.screens) < EVER:
            self.join()
        elif x < 0.015 and len(self.there) > 1:
            gone = self.there.pop(dice.randrange(len(self.there)))
            self.go_away(gone)
            del self.screens[gone]
            self.screens[object()] = None  # his number is taken
        for one in self.there:
            x, task = dice.random(), one.frontlines.task
            if x < 0.03:
                one.position = tuple(task.place.spot if task and task.place else getattr(task, "goal", None) or self.middle)
            elif x < 0.05:
                one.position = self.middle[0] + 18, *self.middle[1:]
            elif x < 0.052:
                one.position = FAR
            elif x < 0.06:
                one.combat.dead = not one.combat.dead
            elif x < 0.12 and (aims := self.screens[one].aims):
                counts = one.frontlines.joined and not one.combat.dead
                if one.frontlines.hit(dice.choice([*aims])) != counts:
                    self.fault("a hit is lost" if counts else "a hit counts though he is not in the fight")
            self.works(one, 0.05)
            self.carries(one, 0.1)
            self.throws(one, 0.1)
            self.cannon(one, 0.1)
            self.charge(one, 0.1)
            self.shoot(one, 0.2)

    def calm(self):
        for one in self.there:
            task = one.frontlines.task
            one.combat.dead, one.position = False, tuple(task.place.spot if task and task.place else getattr(task, "goal", None) or self.middle)
            if (aims := self.screens[one].aims) and self.dice.random() < 0.5:
                one.frontlines.hit(self.dice.choice([*aims]))
            self.works(one, 0.5)
            self.carries(one, 0.7)
            self.throws(one, 0.7)
            self.cannon(one, 0.7)
            self.charge(one, 0.7)
            self.shoot(one, 0.6)

    def works(self, one, often):
        """He goes to a terminal and uses it, or gets into a laser."""
        screen = self.screens[one]
        if screen.panels and self.dice.random() < often:
            eid, spot = self.dice.choice([*screen.panels.items()])
            stood, one.position = one.position, tuple(spot) if self.dice.random() < 0.8 else one.position
            task, near = one.frontlines.task, math.dist(one.position, spot) < fronttasks.NEAR
            counts, before = near and one.frontlines.joined and not one.combat.dead, task.used
            one.frontlines.use(eid)
            if task.used != (before or counts):
                self.fault("a terminal does nothing" if counts else "a terminal counts though he can't use it")
            one.position = stood
        if screen.mines and self.dice.random() < often:
            eid = self.dice.choice([*screen.mines])
            counts = one.frontlines.joined and not one.combat.dead
            if one.frontlines.hit(eid) != counts or (eid in screen.mines) == counts:
                self.fault("a shot at a mine is lost" if counts else "a shot at a mine counts though he is not in the fight")
        if screen.rays and self.dice.random() < often:
            one.frontlines.touched(self.dice.choice([*screen.rays]))

    def carries(self, one, often):
        """He takes the battery, or brings it to the barrier."""
        screen, things = self.screens[one], getattr(one.frontlines.task, "batteries", None)
        if not things or self.dice.random() >= often:
            return
        able, stood = one.frontlines.joined and not one.combat.dead, one.position
        goal = things.socket and things.place(things.socket)  # the explosives of frontfuses.py have another one in each step
        for there, spot in ((screen.batteries, things.spot), (screen.sockets, goal)):
            if not there or not spot:
                continue
            one.position = tuple(spot) if self.dice.random() < 0.8 else one.position
            near, before, left = math.dist(one.position, spot) < frontbatteries.NEAR, things.holder, (things.left, getattr(things, "placed", False))
            one.frontlines.use(next(iter(there)))
            if there is screen.batteries:
                if things.holder is not (one if able and near and not before else before):
                    self.fault("somebody else has the battery than should")
            elif ((things.left, getattr(things, "placed", False)) != left) != bool(able and near and before is one):
                self.fault("the barrier has another number of batteries than it should")
            if self.dice.random() < 0.5:  # the other one comes later
                break
        one.position = stood

    def charge(self, one, often):
        """He takes a bomb, carries it into a container, or puts it down."""
        charges = getattr(one.frontlines.task, "charges", None)
        if not charges or self.dice.random() >= often:
            return
        able, stood = one.frontlines.joined and not one.combat.dead, one.position
        _, bombs, containers = charges.there.get(one, (None, {}, {}))
        if one not in charges.held and bombs:
            eid = self.dice.choice([*bombs])
            one.position = charges.spots[bombs[eid]] if self.dice.random() < 0.8 else one.position
            near = math.dist(one.position, charges.spots[bombs[eid]]) <= frontcharges.NEAR
            one.frontlines.use(eid)
            if (one in charges.held) != bool(able and near):
                self.fault("he has a bomb that he should not have, or none")
        elif containers:
            eid = self.dice.choice([*containers])
            number, held, lit = containers[eid], one in charges.held, set(charges.lit)
            one.position = tuple(charges.spot(number))
            one.frontlines.use(eid)
            if (set(charges.lit) != lit) != (able and held and number not in lit):
                self.fault("a device is lit without a bomb, or not with one")
        one.position = stood
        if self.dice.random() < 0.1:
            one.frontlines.puts_down()

    def cannon(self, one, often):
        """He takes a Scorch Cannon, shoots at the boss with it or with his own weapon, or puts it down."""
        task = one.frontlines.task
        cannons = getattr(task, "cannons", None)
        if not cannons or self.dice.random() >= often:
            return
        able, stood, guns = one.frontlines.joined and not one.combat.dead, one.position, self.screens[one].guns
        if guns and one not in cannons.held:
            eid = self.dice.choice([*guns])
            spot = cannons.spot(cannons.there[one][1][eid])
            one.position = tuple(spot) if self.dice.random() < 0.8 else one.position
            near = math.dist(one.position, spot) < frontcannons.NEAR
            one.frontlines.use(eid)
            one.position = stood
            if (one in cannons.held) != bool(able and near):
                self.fault("he has a cannon that he should not have, or none")
        aims = self.screens[one].aims
        if able and aims and self.dice.random() < 0.7:
            eid, often = self.dice.choice([*aims]), self.dice.choice((3, frontboss.RAYS))
            for _ in range(often):
                if eid in aims:
                    one.frontlines.hit(eid)
            if eid in aims and one in cannons.held and often == frontboss.RAYS or eid not in aims and one not in cannons.held:
                self.fault("the ray does not break a node, or something else does")
        if able and cannons.kind in (frontcannons.SCORCH, frontcannons.SWORD) and task.captain.enemy and not task.struck and self.dice.random() < 0.7:
            one.frontlines.hit(task.captain.eid)
            if task.struck != (one in cannons.held):
                self.fault("his shield breaks without a cannon, or not with one")
        if self.dice.random() < 0.2:
            one.frontlines.puts_down()

    def throws(self, one, often):
        """He takes his bomb and throws it: at what protects the boss, or at nothing. Sometimes he keeps it for a while."""
        bombs = getattr(one.frontlines.front.task, "bombs", None)
        bomb = bombs and bombs.of(one)
        if not bomb or self.dice.random() > often:
            return
        stood, able = one.position, one.frontlines.joined and not one.combat.dead
        if not bomb.own and not bomb.flies:
            one.position = tuple(bomb.spot) if self.dice.random() < 0.8 else one.position
            near = math.dist(one.position, bomb.spot) < frontbombs.NEAR
            one.frontlines.use(bomb.eid)
            one.position = stood
            if bool(bomb.own) != bool(able and near):
                self.fault("he has a bomb that he should not have, or none")
        if bomb.own and self.dice.random() < 0.7:
            aims = self.screens[one].aims
            aim = self.dice.choice([*aims]) if aims and self.dice.random() < 0.6 else None
            if one.thrown(bomb.eid) is not bomb:
                self.fault("the server does not know his bomb")
            bomb.fly((0.0, 0.0, 0.0))
            bomb.land(tuple(bombs.spot), aim)
            if bomb.own or bool(bomb.eid) == bool(aim) or aim in aims:
                self.fault("a bomb that hit is still there, or what it hit")

    def shoot(self, one, often):
        """An enemy is defeated, or has gone to the place that they hold."""
        if (foes := one.frontlines.alive()) and self.dice.random() < often:
            enemy, task = self.dice.choice(foes), one.frontlines.task
            if task and task.place and self.dice.random() < 0.1:
                enemy.pos = tuple(task.place.spot)
            for other in self.there if not enemy.immune else ():
                if enemy.eid in other.monsters:
                    other.monsters[enemy.eid] = enemy.least

    def flees(self, captain):
        """Whoever flees does not heal on his way, and is there only once."""
        if captain is not self.chased:
            self.chased, self.best, self.healed = captain, 1.0, 0
        if not captain:
            return
        found = [(group, enemy) for group in self.there[0].frontlines.crowds for enemy in group.members
                 if enemy.prefab_id == captain.prefab and group.owner.monsters.get(enemy.eid, 0) > 0]
        if len(found) > 1:
            self.fault("the one who flees is there twice")
        for group, enemy in found:
            health = {one.monsters[enemy.eid] / group.owner.full[enemy.eid] for one in self.there if enemy.eid in one.monsters}
            # One who comes once more gets it with the next tick
            self.healed = self.healed + 1 if max(health) > self.best + 0.001 else 0
            if self.healed == 3:
                self.fault("the one who flees is healthier than before")
            if not self.healed:
                self.best = max(health)

    def look(self):
        """Whether the screens are right."""
        task = self.there[0].frontlines.front.task
        plan = task if isinstance(task, fronttasks.Plan) and not task.full else None
        left = sorted(key for key in plan.row or () if key not in plan.broken) if plan else []
        place = task.place if task and task.place and not (plan.taken if plan else task.state == fronttasks.DONE) else None
        self.flees(getattr(task, "captain", None))
        bombs, cannons = getattr(task, "bombs", None), getattr(task, "cannons", None)
        charges = getattr(task, "charges", None)
        for one in self.there:
            screen = self.screens[one]
            held = bool(cannons) and one in cannons.held
            wrong = sorted(gun["visible"] for gun in screen.guns.values()) != ([False] * held + [True] * (len(cannons.keys) - held) if cannons else [])
            screen.few = screen.few + 1 if wrong else 0
            if screen.few == 3:
                self.fault(f"{len(screen.guns)} cannons on the screen, {held} in his hands")
            if held and one.combat.dead:
                self.fault("a dead player has a cannon")
            if held and not one.frontlines.joined:
                self.fault("a player who is not in the fight has a cannon")
            if len(screen.tasks) > 1 or len(screen.places) > 1:
                self.fault("two tasks or places at once")
            if not task and (screen.places or screen.aims or screen.scenery or screen.tasks or screen.rays or screen.links or screen.bombs or screen.panels or screen.batteries or screen.doors or screen.sockets or screen.mines or screen.areas):
                self.fault("something stays when the fight is over")
            # What a new step brings comes with the next tick
            screen.behind = screen.behind + 1 if sorted(screen.aims.values()) != left else 0
            if screen.behind == 3:
                self.fault(f"other things to destroy: {len(screen.aims)} on the screen, {len(left)} left")
            if task and sorted(screen.rays.values()) != sorted(getattr(task, "rays", ())):
                screen.dark += 1
                if screen.dark == 3:
                    self.fault(f"other lasers: {len(screen.rays)} on the screen, {len(task.rays)} on")
            else:
                screen.dark = 0
            if field := getattr(task, "mines", None):
                screen.unlike = screen.unlike + 1 if sorted(screen.mines.values()) != sorted(field.live) else 0
                if screen.unlike == 3:
                    self.fault(f"other mines: {len(screen.mines)} on the screen, {len(field.live)} there")
            if things := getattr(task, "batteries", None):
                want = ([things.holder is None] if things.spot else [], [strikes.SHUT if things.left else strikes.OPEN])
                seen = [battery["visible"] for battery in screen.batteries.values()], [door["Status_state"] for door in screen.doors.values()]
                if isinstance(things, frontcannons.Cell):  # a dome, which is gone when it is open
                    want, seen = (want[0], bool(things.left)), (seen[0], bool(screen.scenery))
                elif isinstance(things, frontfuses.Fuses):  # no barrier, but a container as long as one is to come
                    want, seen = (want[0], bool(things.home and not things.placed)), (seen[0], bool(screen.sockets))
                # One who came when the barrier was open has none
                screen.wrong = screen.wrong + 1 if seen != want and not (not things.left and seen == ([], [])) else 0
                if screen.wrong == 3:
                    self.fault(f"another battery or barrier: {seen} on the screen, {want} there")
                if things.holder and things.holder.combat.dead:  # the leader has looked since he died
                    self.fault("a dead player has the battery")
                for other in self.there:
                    carries = bool(self.hands.get(other))
                    if carries != (things.holder is other or bool(cannons) and other in cannons.held):
                        self.fault("another one has it in his hands")
            elif bombs:
                for other in self.there:
                    his = bombs.of(other)
                    if his and his.own and other.combat.dead:
                        self.fault("a dead player has a bomb")
                    if bool(self.hands.get(other)) != bool(his and his.own):
                        self.fault("another one has a bomb in his hands")
            elif cannons:
                if any(bool(self.hands.get(other)) != (other in cannons.held) for other in self.there):
                    self.fault("another one has the weapon in his hands")
            elif charges:
                if any(bool(self.hands.get(other)) != (other in charges.held) for other in self.there):
                    self.fault("another one has the bomb in his hands")
                if any(other.combat.dead for other in charges.held):
                    self.fault("a dead player has a bomb")
                seen = sorted(bomb["visible"] for bomb in ({"visible": True, **bomb} for bomb in screen.batteries.values())), len(screen.sockets), len(screen.areas)
                hidden = one in charges.held
                want = [False] * hidden + [True] * (len(charges.spots) - hidden), 4, len([areas for areas in (*(areas for _, areas in charges.lit.values()), *(areas for _, areas in charges.smoke)) if areas.get(one, (None,))[0] == one.space_id])
                screen.odd = screen.odd + 1 if seen != want else 0
                if screen.odd == 3:
                    self.fault(f"other bombs, containers or explosions: {seen} on the screen, {want} there")
            elif any(self.hands.values()):
                self.fault("still has a battery or a bomb in his hands")
            if bombs:
                screen.short = screen.short + 1 if len(screen.bombs) != 1 and plan.row is not None else 0
                if screen.short == 3:
                    self.fault(f"{len(screen.bombs)} bombs on the screen instead of one")
            elif screen.bombs:
                self.fault("a bomb stays though the generator is broken")
            beams = len(plan.links.links(plan.steps[plan.number].beam)) if plan else 0
            screen.wait = screen.wait + 1 if len(screen.links) != beams else 0
            if screen.wait == 3:
                self.fault(f"{len(screen.links)} beams on the screen instead of {beams}")
            if len(screen.panels) > 1:
                self.fault("two terminals at once")
            for props in screen.places.values() if place else ():
                status = fronttasks.CONTEST if place.blocked else contracts.NOBODY if place.since is None else contracts.OCCUPYING
                if props["statusCode"] != status:
                    self.fault("another state of the place")
                if sorted(props["entityIDList"]) != sorted(other.avatar_id.decode() for other in place.listed):
                    self.fault("other players in the place")


def main():
    everything, only = fights(), {int(number) for number in wanted.only.split(",") if number}
    chosen = [(number, space) for number, space in everything if not only or number in only]
    if not chosen:
        sys.exit("no such fight, or its level scripts are missing: run Prepare again")
    begun, played = time.time(), 0
    while time.time() < begun + wanted.seconds:
        number, space = chosen[played % len(chosen)]
        played += 1
        random.seed(f"{wanted.seed} {played}")
        with contextlib.redirect_stdout(io.StringIO()):
            Fight().play(number, space, random.Random(f"{played} {wanted.seed}"))
    print(f"{played} times one of {len(chosen)} fights in {time.time() - begun:.0f} s, {sum(faults.values())} faults")
    for kind, count in faults.most_common():
        print(f"FAULT {count}x {first[kind]}")
    sys.exit(bool(faults))


if __name__ == "__main__":
    main()
