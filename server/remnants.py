"""The remnants of the operation "Legion Vault" (dungeon 210701, collapse.py): blue orbs that one drives along their way until they light a brazier.
From the level script: where each of them is, over which points it flies, how long the whole way takes, and three sets of four for each arena.
From two videos (https://www.youtube.com/watch?v=1jeGnc8ymRY, https://www.youtube.com/watch?v=zHTdmF0fnEw, whose author writes "chase the 4 blue orbs"
and "the boss is currently immune"): that an orb waits until somebody is there, that Ogrom can be hurt only when all four have lit the brazier in the
middle, and that the floor of his arena breaks.
Ours: how near one has to be, how long the brazier burns, that the first two rounds break a part of the floor each, and how much stronger one is beside it."""
import asyncio
import math
import time

import enemies
import gate
import missions

WIDE, HIGH = 3.5, 5.5  # metres between a player and an orb: then it flies on. Those of the second arena float four metres above the floor
OFTEN = 0.1  # seconds between two places that the client hears of
BURNS = 90.0  # seconds: in both videos Ogrom died within 80 of them, so nobody has seen it go out
FORCE, FIRESIDE = 1.25, 10.0  # the buff "Rational Criticism" of those who stand so near the brazier
BUFF = 2775  # of the level script (BuffAreaMachine)
WHOLE, BROKEN = 2, 3  # Status_state of the floor (UConst.SceneEntityStatus)
GONE = -1


class Orb:
    """One of them. stops: the numbers of the points at which it waits; 0 is where the script has it."""
    def __init__(self, owner, key, stops):
        thing = missions.script(owner.session.dungeon)[key]
        self.owner, self.key, self.stops = owner, key, stops
        self.points = [tuple(missions.place(thing)), *(tuple(stop["Property"]["pos"]) for stop in thing["MovingEnt"]["destPositions"])]
        self.speed = sum(map(math.dist, self.points, self.points[1:])) / max(thing["MovingEnt"]["moveTotalTime"], OFTEN)
        self.at, self.flies, self.yaw = 0, False, 0.0
        self.eid = owner.acts.set(key, None, GuideUI_visible=1, MovingEnt_curRot=[0.0, 0.0, 0.0], MovingEnt_speed=self.speed, MovingEnt_needSyncRotate=0)
        if 0 not in stops:
            self.go()

    @property
    def spot(self):
        return self.points[self.at]

    def go(self):
        """To the next point at which it waits, over those between."""
        self.flies, goal = True, next((stop for stop in self.stops if stop > self.at), len(self.points) - 1)
        session, acts, begin = self.owner.session, self.owner.acts, time.monotonic()
        way = self.points[self.at:goal + 1]
        session.set_props(self.eid, {"MovingEnt_state": 1, "MovingEnt_curMovingDestPos": list(way[-1])})

        def fly():
            if acts.remnants is not self.owner or self.eid not in session.guids:
                return
            far, number = (time.monotonic() - begin) * self.speed, 0
            while number < len(way) - 1 and far >= (piece := math.dist(way[number], way[number + 1])):
                far, number = far - piece, number + 1
            there = number == len(way) - 1
            spot = way[-1]
            if not there:
                a, b = way[number:number + 2]
                spot, self.yaw = tuple(p + (q - p) * far / piece for p, q in zip(a, b)), math.atan2(b[0] - a[0], b[2] - a[2])
            session.call("update_aoi_info", gate.pb_field(1, enemies.position_info(
                session.guids[self.eid], spot, self.yaw, 0.0 if there else self.speed)), quiet=True)
            if not there:
                asyncio.get_running_loop().call_later(OFTEN, fly)
                return
            self.at, self.flies = goal, False
            session.set_props(self.eid, {"MovingEnt_curMovingDestPos": [], "MovingEnt_state": 0})
            if goal == len(self.points) - 1:
                self.owner.arrived(self)

        fly()


class Remnants:
    """Those of one step. They belong to the team, as everything in courses.Acts.
    what: "ways": {key of an orb: (the points at which it waits, what it lights)}, and "backs": {number of the stop: where one comes back};
    or for an arena "rounds": [[key of an orb]], "fire", "area" and "floors"."""
    def __init__(self, acts, what, text=None):
        self.acts, self.session, self.what, self.text = acts, acts.session, what, text
        self.orbs, self.round, self.burning, self.reached = [], -1, False, 0

    def begin(self):
        """acts.remnants is this by now."""
        if "rounds" in self.what:
            self.scatter()
        else:
            self.orbs = [Orb(self, key, stops) for key, (stops, _) in self.what["ways"].items()]
        self.watch()

    def waiting(self):
        """The orbs that somebody has to drive on."""
        return [orb for orb in self.orbs if not orb.flies]

    def watch(self):
        """Whether somebody is at one of them is asked five times a second."""
        session = self.session
        if self.acts.remnants is not self:
            return
        for orb in self.waiting():
            if any(one.position and math.dist(one.position[::2], orb.spot[::2]) < WIDE and abs(one.position[1] - orb.spot[1]) < HIGH
                   for one in session.crew.standing()):
                self.come_back(orb)
                orb.go()
        session.later(0.2, session.step, self.watch)

    def come_back(self, orb):
        """Who falls from now on comes back beside this stop."""
        number = orb.stops.index(orb.at)
        if "backs" in self.what and number >= self.reached:
            self.reached, self.session.back = number, self.what["backs"][number]

    def arrived(self, orb):
        """It is in the brazier."""
        self.orbs.remove(orb)
        self.acts.set(orb.key, GONE)
        if "ways" in self.what and (flame := self.what["ways"][orb.key][1]):
            self.acts.set(flame, None)
        if self.orbs:
            return
        if "rounds" in self.what:
            self.light()
        elif not self.what.get("alone"):
            self.session.later(1.0, self.session.step, self.session.held)

    # ---- the fight with Ogrom ----
    def boss(self, immune):
        for eid in self.session.fight[:1]:
            if self.session.monsters.get(eid, 0) > 0:
                self.session.strikes.protect(self.session.enemies.find(eid), immune)

    def scatter(self):
        """The orbs leave the brazier, and he cannot be hurt until they are back."""
        self.round, self.burning = self.round + 1, False
        for key in (self.what["fire"], self.what["area"]):
            self.acts.set(key, GONE)
        if self.round < len(self.what["floors"]) - 1:  # the last one stays: nobody has seen what is left without it, and one has to stand somewhere
            self.acts.set(self.what["floors"][self.round], BROKEN)
        self.warm()
        self.boss(True)
        rounds = self.what["rounds"]
        self.orbs = [Orb(self, key, (1, 2, 3)) for key in rounds[self.round % len(rounds)]]

    def light(self):
        """All four are back."""
        self.burning = True
        for key in (self.what["fire"], self.what["area"]):
            self.acts.set(key, None)
        self.boss(False)
        self.session.show_fight(self.text)
        self.warm()
        self.session.later(BURNS, self.session.step, self.goes_out)

    def goes_out(self):
        if self.acts.remnants is self and any(self.session.monsters.get(eid, 0) > 0 for eid in self.session.fight[:1]):
            self.scatter()
            self.session.show_fight(self.acts.step["fight"])

    def beside(self, who):
        """Whether he stands at the burning brazier."""
        return bool(self.burning and who.position and not who.combat.dead
                    and math.dist(who.position, missions.place(missions.script(self.session.dungeon)[self.what["fire"]])) < FIRESIDE)

    def warm(self):
        """Who stands there sees it."""
        for one in self.session.crew.members():
            if self.beside(one) != (one in getattr(self, "warmed", set())):
                one.leviathan.buff(one.avatar_id, BUFF, int(self.beside(one)))
        self.warmed = {one for one in self.session.crew.members() if self.beside(one)}
        if self.burning and self.acts.remnants is self:
            self.session.later(0.5, self.session.step, self.warm)

    def force(self, who):
        return FORCE if self.beside(who) else 1.0

    def leave(self):
        """The step is over."""
        self.burning = False
        self.warm()
        for orb in self.orbs:
            self.acts.set(orb.key, GONE)
        self.orbs = []
