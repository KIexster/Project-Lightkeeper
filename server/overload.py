"""Motraks-2, the great eye of the operation "The Walls Have Eyes" (dungeon 210601, monitor.py): its charging base, its heat, and the emissions.
From a video (https://www.youtube.com/watch?v=Hn5_1Ii0Gy8, one picture every 5.1 seconds): one fights it above until it has 85 % of its health, then below,
where it charges in its base. Containers that the combatants in the three rooms leave go into the base, twelve for a team of six; then everybody has to
be back in the middle, and it can be hurt again, until 60 %. Then the same once more, and then to the end. While it can be hurt it goes round, in
about 55 seconds: it captures, it gives off heat (what one hits but the vents is "IMMUNE"), and when the vents are broken it is weakened. Only then
its health went down.
From the client: the objectives (TID_ETS_Primary1_Prison_Key), the messages (MessageData gp06001 to gp06007), the nine vents and how much each takes
(MonsterWeakSpotData: 0.21 % of its health), what its shield lets through (-0.6), that Servitors and Heavy Shanks leave the containers (summonPrefabIDs: GPMissible),
how one carries them (SkillLiteTransformData 10015), what flies (BulletData 586), and the fire in the rooms.
Ours: the seconds within a round, how many vents are enough, how many containers a small team needs, when the next Servitor comes, and what the fire costs.
Missing: that it catches somebody in a bubble, the doors that close, and that it is seen in its base while it charges."""
import math
import time

import combat
import deathsingers
import orbs
import strikes
import walker

NOD = "TID_ETS_Primary1_Prison_Key.Mission_NOD.{}.Data.bbList.{}.nodeDesc".format
CAPTURES, HEATS, WEAKENED, RECOVERED, VALVE = (f"gp0600{number}" for number in (1, 2, 4, 5, 7))
CORE, VENT = "Gp_Key_BigWeakSpot", "Gp_Key_Thermovent"
CAPTURE, HEAT, WEAK = 14.0, 15.0, 26.0  # seconds of a round
THROUGH = 0.4  # what the shield lets through
KINDS = ("Common_Fallen_Servitor_Default_Elite", "Common_Fallen_HeavyShank_Turret_Elite")  # who leaves a container
MOST, COMES = 12, 9.0  # containers; seconds from the death of one who had one to the next
BULLET = 586  # BulletData, "GPKey关砸球"
PUT = 4.0  # metres: the shape of the base (砸球引擎)
TAKE, BRING = NOD("2keagp5zCtcPAvnMjbTQNo", 1), NOD("2keagp5zCtcPAvnMjbTQNo", 0)
LEFT, EVERY, BURNS = 15.0, 0.5, 90.0  # seconds to get out of the rooms, and between two looks; what the fire costs every time
BURNING, MIDDLE = 4.0, 27.0  # seconds that it burns; metres around the base where it does not


class Container(orbs.Orb):
    """What a Servitor leaves. Where it lies it stays."""
    form, kind = "10015", "InteractMissileEntity"

    def __init__(self, owner, spot):
        self.owner = owner
        super().__init__(owner.session, 0, spot, lambda enemy: False)

    def props(self, away):
        return {"charid": "s3127", "sunshinePrefabID": "GPMissible", "MissileEntity_trueBulletID": BULLET, "MissileEntity_lockAndHit": True,
                "MissileEntity_filterEntityTypeList": ["Destructible"], "GuideUI_visible": 1, **strikes.usable(
                    10007, 0, None, pickUpLiteTransformID=int(self.form))}

    def fly(self, spot):
        super().fly(spot)
        if self.flies and self.owner.at_goal(spot):
            self.owner.placed(self)

    def land(self, spot=None, enemy=None):
        if spot and self.owner.at_goal(spot):
            self.owner.placed(self)
        else:
            self.lie((spot[0], spot[1] - orbs.HIGHER, spot[2]) if spot else self.home)


class Base(deathsingers.Told):
    """It charges, and they overload the base. In the place of a simulation (courses.Acts): the containers are like its Eyes.
    what: "engine" (place of the base), "from" [places where somebody with a container comes], "shows" [keys: what is seen meanwhile]."""
    NODE, TITLE = "overload", "The Walls Have Eyes"

    def __init__(self, acts, what):
        self.acts, self.session, self.what = acts, acts.session, what
        self.count, self.came, self.eyes, self.marked = 0, 0, [], set()
        self.goal = tuple(what["engine"])

    @property
    def need(self):
        """Twelve for five or six, as in the video."""
        return min(MOST, 2 + 2 * len(self.session.crew.members()))

    def begin(self):
        """acts.simulation is this by now."""
        session = self.session
        for key in self.what.get("shows", ()):
            self.acts.set(key, None)
        self.watch()
        for _ in range(min(len(self.what["from"]), 2 + len(session.crew.members()))):
            self.comes()
        self.look()

    def watch(self):
        if self.acts.simulation is self and self.count < self.need:
            super().watch()

    def next(self, player):
        return BRING if self.eyes else TAKE, self.count, self.need

    def at_goal(self, spot):
        x, y, z = self.goal
        return self.count < self.need and math.hypot(spot[0] - x, spot[2] - z) < PUT and abs(spot[1] - y) < 2 * PUT

    def comes(self):
        """The next one who has a container, in turn in each of the rooms."""
        session, spots = self.session, self.what["from"]
        if self.acts.simulation is self and self.count < self.need:
            before = set(session.helpers)
            session.reinforce([(KINDS[self.came % 3 == 2], tuple(spots[self.came % len(spots)]), 0.0)])
            self.came += 1
            self.marked |= set(session.helpers) - before

    def gone(self, enemy):
        """One of them is dead."""
        if enemy.eid not in self.marked:
            return
        self.marked.discard(enemy.eid)
        if self.count < self.need:
            self.eyes.append(Container(self, tuple(enemy.pos)))
            self.acts.slag.append(self.eyes[-1])
            self.session.later(COMES, self.session.step, self.comes)

    def drop(self, one):
        self.eyes.remove(one)
        if one in self.acts.slag:
            self.acts.slag.remove(one)
        one.remove()

    def placed(self, one):
        if one not in self.eyes:
            return
        self.drop(one)
        self.count += 1
        if self.count >= self.need:
            for other in list(self.eyes):
                self.drop(other)
            self.quiet()
            self.session.later(1.5, self.session.step, self.session.held)

    def look(self):
        """Five times a second: whoever carries one to the base need not throw it."""
        if self.acts.simulation is not self:
            return
        for one in list(self.eyes):
            if one in self.eyes:
                one.tick(time.monotonic())
                if one.own and one.holder.position and self.at_goal(one.holder.position):
                    self.placed(one)
        self.session.later(0.2, self.session.step, self.look)

    def leave(self):
        """The step is over."""
        self.quiet()
        for one in list(self.eyes):
            self.drop(one)
        for key in self.what.get("shows", ()):
            self.acts.set(key, -1)
        self.marked = set()

    def quiet(self):
        if self.told is not None:
            super().quiet()


class Valve:
    """The base is overloaded: soon it burns in the rooms. what: "engine" (the middle), "fires" [keys], "smoke" [keys]. For the step's `hold`."""
    def __init__(self, acts, what):
        self.acts, self.session, self.what, self.since = acts, acts.session, what, time.monotonic()
        self.burns = False

    def begin(self):
        deathsingers.tell(self.session, VALVE)
        for key in self.what["smoke"]:
            self.acts.set(key, None)
        self.look()

    def look(self):
        if self.acts.motraks is not self:
            return
        if time.monotonic() >= self.since + LEFT:
            if not self.burns:
                self.burns = True
                for key in self.what["fires"]:
                    self.acts.set(key, None)
            for one in self.session.crew.standing():
                if one.position and math.dist(one.position[::2], self.what["engine"][::2]) > MIDDLE:
                    one.combat.wound(None, BURNS, None)
        self.session.later(EVERY, self.session.step, self.look)

    def struck(self, monster, enemy, hit, amount):
        return amount

    def closed(self, monster):
        return None

    def leave(self):
        for key in (*self.what["smoke"], *self.what["fires"]):
            self.acts.set(key, -1)


class Eye:
    """It can be hurt: it captures, gives off heat, and is weakened if they break its vents in time."""
    def __init__(self, acts):
        self.acts, self.session = acts, acts.session
        self.part, self.vents, self.until = "captures", {}, 0.0  # vents: those that are open, and what each still takes
        self.broken = 0

    def begin(self):
        self.go("captures")
        self.look()

    @property
    def boss(self):
        return next(iter(self.session.fight), None)

    @property
    def enough(self):
        """How many vents have to break."""
        return min(9, 2 + len(self.session.crew.members()))

    def spot(self, name, state):
        if self.boss in self.session.guids:
            self.session.set_attr(self.boss, ["WeakSpot_weakSpotData", name, "state"], state)

    def go(self, part):
        now, enemy = time.monotonic(), self.session.enemies.find(self.boss)
        if self.part == "weak":
            self.spot(CORE, walker.SHUT)
        for name in self.vents:
            self.spot(name, walker.SHUT)
        self.part, self.vents, self.broken = part, {}, 0
        self.until = now + {"captures": CAPTURE, "heat": HEAT, "weak": WEAK}[part]
        if not enemy:
            return
        if part == "heat":
            spots, full = combat.weak_spots(enemy.prefab_id), self.session.full[self.boss]
            self.vents = {name: spot["healthRate"] * full for name, spot in spots.items() if name.startswith(VENT)}
            for name in self.vents:
                self.spot(name, walker.OPEN)
        elif part == "weak":
            self.spot(CORE, walker.OPEN)
        deathsingers.tell(self.session, {"captures": CAPTURES, "heat": HEATS, "weak": WEAKENED}[part])

    def look(self):
        if self.acts.motraks is not self:
            return
        if time.monotonic() >= self.until and self.session.monsters.get(self.boss, 0) > 0:
            if self.part == "heat":
                deathsingers.tell(self.session, RECOVERED)
            self.go("heat" if self.part == "captures" else "captures")
        self.session.later(EVERY, self.session.step, self.look)

    def struck(self, monster, enemy, hit, amount):
        """What a hit costs it. Without a hit it is something that kills it in any case."""
        if monster != self.boss or not hit:
            return amount
        if self.part == "weak":
            return amount
        if self.part == "captures":
            return amount * THROUGH
        name = combat.spot(enemy.prefab_id, hit.get(combat.KEY_HIT_PART))
        if name in self.vents:
            self.vents[name] -= amount
            if self.vents[name] <= 0:
                del self.vents[name]
                self.spot(name, walker.BROKEN)
                self.broken += 1
                if self.broken >= self.enough:
                    self.go("weak")
        return 0.0

    def closed(self, monster):
        """Its weak spots that are none now, or None if this is about somebody else."""
        if monster != self.boss:
            return None
        enemy = self.session.enemies.find(monster)
        return combat.weak_spots(enemy.prefab_id).keys() - ({CORE} if self.part == "weak" else self.vents.keys())

    def leave(self):
        pass
