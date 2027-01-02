"""Zau'ul, the second part of the raid Elivagar, "Gladsheim" (dungeon 200502; 200505 is the harder form). docs/elivagar.md

Zau'ul walks to the candelabrum that holds the Eye of Njorun. Some stop him, the others unlock the next candelabrum and carry the Eye there. After three
times they throw it at him, he falls into the baths, and there he can be hurt for some time.

From two guides and a whole fight (https://www.youtube.com/watch?v=4FTX_r0pMEQ 6:50, https://www.youtube.com/watch?v=xDHfDMYw6LA 6:00,
https://www.youtube.com/watch?v=YmW9l3qa5gg): all of that. From the level script: the places, who comes where, and the things. Ours is marked below, above all
what one player alone needs, because live always had six."""
import math
import re
import time

import combat
import crota
import deathsingers
import missions
import orbs
import shields
import strikes
import walker
from ground import Ground

BOSS, GUARDIAN = "GH2_Cabal_AngryBull_Neo", "GH2_Cabal_Incendior_MagmaThrower_Head"
RAPID, IMPACT = "Common_Cabal_Colossus_HeavySlugThrower_Shinka_ROF", "Common_Cabal_Colossus_SlugLauncher_Shinka_IMP"
STAND, EYE, BASIN, SHIELD, DITCH = (
    "RaidSeductionCandlelabrum", "RaidSeductionFragment", "RaidSeductionWaterBasin", "RaidSeductionCoreShield", "RaidSeductionWaterDitch")
LOCKED, LIT, BROKEN, UNLOCKED = 1, 2, 3, 4  # Status_state (UConst.SceneEntityStatus)
RED = ("AngryBullChestS", "AngryBullShoulderL", "AngryBullShoulderR", "AngryBullJetS")  # the spots that stop him: MonsterWeakSpotData, AngryBullWeakSpotNeo
JET = "AngryBullJet"  # and the one that counts in the baths
ROUND = (1, 2, 3, 1)  # the candelabra by their `index`: the Eye begins in the middle (0), and then goes round
# MessageData
ABOUT, NEXT, PLACED, PULSES, WEAK, REGAINS, RETURNS, SEIZED = "gt02036", "gt02006", "gt02013", "gt02014", "gt02011", "gt02015", "gt02024", "fr01012"

FAR = 65.0  # metres: how far it can be aimed at somebody, as the level script has it here; that of Ginunaga says nothing
HOLDS = 15.0  # seconds from taking the Eye until it is back (the second guide, 10:40)
CLOCK = 5.0  # seconds from when he is there until everybody dies. Ours: on live nobody says how long it takes
STANDS_STILL = 10.0  # seconds that he stands when the red spots are gone. Ours
AT_IT, PUT, CATCH = 4.0, 3.5, 2.5  # metres: he is at the candelabrum; the Eye is in it; a player catches it. Ours
RESTS = 20.0  # seconds until those who are still up there are put into the baths. Ours
OFTEN = 0.25
# For (one, two or three, more) players. All ours: his pace; how much longer he stands; the seconds in the baths; how often he gets faster; groups at once
PACE, LONGER, WINDOW, FASTER, GROUPS = (0.4, 0.6, 1.0), (2.0, 1.5, 1.0), (150.0, 90.0, 60.0), (0, 2, 99), (1, 2, 4)
MORE = 0.2  # so much faster each time. Ours
AROUND = 4  # of the enemies that come to him while he stands, no more than that at a time. Ours
# Where he walks: the level script has no way for him. Each is a line between two places where its groups of enemies stand
LANES = ()


def size(session):
    team = len(session.crew.members())
    return 0 if team < 2 else 1 if team < 4 else 2


class Eye(orbs.Orb):
    """The Eye of Njorun. It is gone some time after somebody has taken it, whoever has it then, and back where it was."""
    def __init__(self, fight, home):
        self.fight, self.stand, self.ends = fight, None, math.inf
        super().__init__(fight.session, 3, home, fight.hits)

    def props(self, away):
        thing = self.fight.script[self.fight.eye]
        return {**super().props(away), **missions.ids(self.fight.script, self.fight.eye), "MissileEntity_maxLockDistance": thing.get("MissileEntity", {}).get("maxLockDistance", FAR),
                "refreshCountdown": self.stamp(), **({"candlelabrumID": self.stand.decode()} if self.stand and not away else {})}

    def stamp(self):
        """When it is back, for the client's clock."""
        return 0.0 if self.ends == math.inf else time.time() + self.ends - time.monotonic()

    def lie(self, spot):
        if spot == self.home:
            self.ends = math.inf
        super().lie(spot)
        self.until = self.ends

    def rest(self, home, stand):
        """It is in a candelabrum from now on."""
        self.home, self.stand = home, stand
        self.lie(home)

    @property
    def away(self):
        return bool(self.own or self.flies or self.ends != math.inf)

    def take(self, who=None):
        if self.own or self.flies or self.fight.phase == "baths":
            return
        if self.ends == math.inf:
            self.ends = time.monotonic() + HOLDS
        super().take(who)
        self.until = self.ends
        self.session.set_props(self.eid, {"refreshCountdown": self.stamp()})

    def fly(self, spot):
        super().fly(spot)
        self.until = self.ends
        if self.flies and not self.fight.passes(spot):
            far = [who for who in self.session.crew.standing() if who is not self.holder and who.position
                   and math.dist(spot, (who.position[0], who.position[1] + orbs.HIGHER, who.position[2])) < CATCH]
            if far:
                self.lie(tuple(far[0].position))
                self.take(far[0])

    def land(self, spot=None, enemy=None):
        if spot and self.fight.passes(spot):
            return
        super().land(spot, enemy)

    def tick(self, now):
        if now > self.until:
            self.lie(self.home)
            deathsingers.tell(self.session, RETURNS)


def named(things, pattern):
    """{match: key} of the things of the level script with such a name."""
    return {found: key for key, thing in things.items() if (found := re.fullmatch(pattern, crota.name(thing)))}


def crews(plan, things):
    """Who comes at each candelabrum, in the order of their distance from where the Eye is: {1: [[enemy, ...], ...], 2: ..., 3: ...}, and the enemies that
    come to him. The general plan (missions.plan) knows who stands at each place, the level script has the names of the places."""
    everybody = [enemy for step in plan for enemy in [*step.get("enemies", ()), *(one for _, more, *_ in step.get("help", ()) for one in more)]
                 if enemy[0] not in (BOSS, GUARDIAN, RAPID) and "Scorpius" not in enemy[0] and "Sacrifice" not in enemy[0]]
    legs, around = {}, {}
    for leg in (1, 2, 3):
        spots = [(found[1], tuple(missions.place(things[key]))) for found, key in named(things, rf"烛台{leg}(..近点|守点.|..远点|高台.)").items()]
        groups = []
        for kind in ("近点", "远点", "守点", "高台"):
            for name, spot in sorted(spots):
                group = [enemy for enemy in everybody if math.dist(enemy[1], spot) < 4.5] if kind in name else []
                if group:
                    groups.append(group[:4])
        legs[leg] = groups
        around[leg] = [enemy for key in named(things, rf"阶段{leg}护卫队.").values()
                       for enemy in everybody if math.dist(enemy[1], missions.place(things[key])) < 4.5]
    return legs, around


class Gladsheim(deathsingers.Told):
    """The whole fight. It is in the place of crota.Duel (courses.Acts.duel) and answers the same questions; everything of it belongs to the team of the
    host and not to a player, so it goes on when somebody leaves or comes."""
    TITLE = "Gladsheim"
    cup = None

    def __init__(self, session, crews, begins):
        self.session, self.script, (self.groups, self.around) = session, missions.script(session.dungeon), crews
        self.begins = begins  # where he stands at first, and his direction
        self.boss = session.fight[0]
        keys = {self.script[key]["Property"]["index"]: key for key, thing in self.script.items() if thing["Type"] == STAND}
        self.stands = {index: keys[index] for index in sorted(keys)}
        self.places = {index: tuple(missions.place(self.script[key])) for index, key in keys.items()}
        self.eye = next(key for key, thing in self.script.items() if thing["Type"] == EYE)
        self.middle = tuple(missions.place(self.script[next(key for key, thing in self.script.items() if thing["Type"] == SHIELD)]))
        self.baths = tuple(missions.place(self.script[next(iter(named(self.script, r"复活点.*斗兽场").values()))]))
        self.basin = next(key for key, thing in self.script.items() if thing["Type"] == BASIN)
        self.ground = Ground()
        for a, b in LANES:
            self.ground.learn(a, b, 1)
        self.turn, self.faster = 0, 0  # an old timer does nothing; how often he has come out of the baths
        self.orb = None
        for index, key in self.stands.items():
            session.acts.set(key, {"Status_state": LOCKED})
        for key, thing in self.script.items():
            if thing["Type"] in (SHIELD, DITCH):
                session.acts.set(key, {"Status_state": LIT if thing["Type"] == SHIELD else LOCKED})
        session.acts.set(self.basin, {"active": False})
        session.set_props(session.strikes.data, {"bossEntityID": self.boss.decode()})
        self.begin()
        session.later(OFTEN, session.step, self.tick)
        session.later(OFTEN, session.step, self.watch)

    # ---- what happens when ----
    def begin(self):
        """From the start: the Eye is in the middle."""
        self.turn += 1
        self.phase, self.leg = "walk", -1  # leg: how often the Eye has been placed, without the first time
        self.stopped = self.since = None  # until when he stands; since when he is at the Eye
        self.left, self.target, self.waves, self.told_about = set(), None, [], False
        self.open = False
        boss = self.enemy
        boss.led, boss.marches, boss.dazed = True, True, 0.0
        self.session.enemies.stop(boss)
        self.session.enemies.put(boss, self.begins[0])
        self.route = []
        if self.orb:
            self.orb.remove()
        self.orb = Eye(self, self.above(0))
        self.session.acts.slag = [self.orb]  # so the client's messages about it come here (gate.thrown, courses.Acts.use)
        self.set_stands(holds=0, opened=ROUND[0])

    def set_stands(self, holds=None, opened=None):
        """Which of them has the Eye, and which one can have it."""
        acts = self.session.acts
        for index, key in self.stands.items():
            acts.set(key, {"Status_state": LIT if index == holds else UNLOCKED if index == opened else LOCKED,
                           "fragmentID": self.orb.eid.decode() if index == holds else ""})
        self.at, self.opened = holds, opened
        if holds is not None:
            eid = acts.scene[self.stands[holds]]
            self.orb.rest(self.above(holds), eid)
            self.session.set_props(eid, {"fragmentID": self.orb.eid.decode()})
            self.session.set_props(self.session.strikes.data, {"candlelabrumID": eid.decode()})

    def above(self, index):
        x, y, z = self.places[index]
        return x, y + 1.0, z

    @property
    def enemy(self):
        return self.session.enemies.find(self.boss)

    def placed(self):
        """The Eye is in the next candelabrum."""
        self.leg += 1
        self.since, self.told_about = None, False
        self.set_stands(holds=self.opened)
        if self.leg == len(ROUND) - 1:
            return self.ready()
        deathsingers.tell(self.session, PLACED)
        self.head()
        if self.leg:
            spots = named(self.script, r"斗牛组第[一二]轮勇士")
            place = missions.place(self.script[spots[sorted(spots, key=lambda found: found[0])[self.leg - 1]]])
            self.session.reinforce([(IMPACT, tuple(place), 0.0)])
        groups, many = self.groups[self.leg + 1], GROUPS[size(self.session)]
        near, far = groups[:len(groups) // 2], groups[len(groups) // 2:]
        rapid = tuple(missions.place(self.script[next(iter(named(self.script, rf"烛台{self.leg + 1}速射勇士").values()))]))
        self.waves = [[enemy for group in near[:many] for enemy in group],
                      [(RAPID, rapid, 0.0), *(enemy for group in far[:many - 1] for enemy in group)], None]
        self.wave()

    def wave(self):
        """Enemies, then the champion, then the guardian with his."""
        session, wave = self.session, self.waves.pop(0)
        if wave is None:
            key = next(iter(named(self.script, rf"烛台{self.leg + 1}目标怪物").values()))
            place = tuple(missions.place(self.script[key]))
            self.target = self.bring((GUARDIAN, place, 0.0))
            session.later(1.0, session.step, lambda one=self.target: one in session.guids and session.set_props(one, deathsingers.MARK))
            for player in session.crew.members():
                player.entity_call("ShowTipsByMessageID", "gt02039", eid=player.avatar_id)
        else:
            before = set(session.helpers)
            session.reinforce(wave)
            self.left = set(session.helpers) - before

    bring = deathsingers.Sword.bring

    def ready(self):
        """The third time: it can be thrown at him."""
        self.phase = "throw"
        self.route, boss = [], self.enemy
        self.shut()
        self.session.enemies.stop(boss)
        self.session.enemies.put(boss, self.over)
        deathsingers.tell(self.session, PULSES)

    @property
    def over(self):
        """Above the baths, where he waits for the Eye."""
        return self.middle[0], self.places[0][1], self.middle[2]

    def hits(self, monster):
        """The Eye has hit an enemy. Says whether it is used up."""
        if monster != self.boss or self.phase != "throw":
            return False
        self.fall()
        return True

    def passes(self, spot):
        """The Eye is there: in a candelabrum, or at him. Says whether that was the end of its flight."""
        if self.phase == "walk" and self.opened is not None and math.dist(spot, self.above(self.opened)) < PUT:
            self.placed()
            return True
        if self.phase == "throw" and math.dist(spot, self.over) < 2 * AT_IT:
            self.orb.remove()
            self.fall()
            return True
        return False

    def fall(self):
        """The water is gone, and he falls."""
        session, boss, acts = self.session, self.enemy, self.session.acts
        self.phase, self.turn = "baths", self.turn + 1
        self.set_stands()
        self.water(False)
        session.enemies.put(boss, (self.middle[0], self.baths[1], self.middle[2]))
        boss.led = boss.marches = False
        session.strikes.protect(boss, False)
        acts.unlock(self.boss, (JET,))
        self.clear()
        deathsingers.tell(session, WEAK)
        session.back = self.baths, 0.0
        for player in session.crew.members():
            if player.combat.dead:  # who is down comes back where the others are
                player.combat.back = session.back
        self.ends, turn = time.monotonic() + WINDOW[size(session)], self.turn
        session.later(RESTS, session.step, lambda: self.turn == turn and self.gather())
        session.later(WINDOW[size(session)], session.step, lambda: self.turn == turn and self.rise())

    def water(self, there):
        """The baths fill, or drain. The client moves the water by itself."""
        acts = self.session.acts
        acts.set(self.basin, {"active": not there, "changeTime": crota.NOW, "lastMoveRemainTime": 0.0})
        for key, thing in self.script.items():
            if thing["Type"] in (SHIELD, DITCH):
                acts.set(key, {"Status_state": (LIT if there else BROKEN) if thing["Type"] == SHIELD else LOCKED if there else LIT})

    def inside(self, who):
        return bool(who.position and who.position[1] < self.baths[1] + 4.0 and math.hypot(who.position[0] - self.middle[0], who.position[2] - self.middle[2]) < 24.0)

    def gather(self):
        for player in self.session.crew.standing():
            if not self.inside(player):
                player.teleport(*self.session.back)

    def wet(self, who):
        """The client says that he is in the water."""
        if self.phase != "baths":
            who.teleport(tuple(self.script[self.basin]["Property"]["teleportPos"]), math.pi)

    def rise(self):
        """The time is over, and he lives: everybody out, and from the start. What he has lost stays lost."""
        if self.session.monsters.get(self.boss, 0) <= 0:
            return
        session = self.session
        home = self.script[self.basin]["Property"]["teleportPos"]
        session.back = tuple(home), math.pi
        deathsingers.tell(session, REGAINS)
        for player in session.crew.members():
            if player.combat.dead:
                player.combat.back = session.back
            elif self.inside(player):
                player.teleport(*session.back)
        self.water(True)
        session.set_attr(self.boss, ["WeakSpot_weakSpotData", JET, "state"], walker.BROKEN)
        self.faster += 1
        self.begin()

    # ---- him ----
    def pace(self):
        kind = size(self.session)
        return PACE[kind] * (1 + MORE * min(self.faster, FASTER[kind]))

    def head(self):
        """He goes to the Eye."""
        boss = self.enemy
        goal = self.places[self.at]
        away = math.dist(boss.pos, goal)
        part = max(0.0, away - AT_IT + 1.0) / max(away, 0.1)
        end = [a + (b - a) * part for a, b in zip(boss.pos, goal)]
        self.route = self.ground.way(boss.pos, goal) or [end]
        self.whole = self.length()
        self.reveal()
        self.walk()

    def walk(self):
        boss = self.enemy
        if self.route:
            self.session.enemies.walk(boss, [list(point) for point in self.route])
            boss.speed *= self.pace()

    def path(self, goal):
        """For the red bar at the top: what is left of his way. The client asks for it again and again (RaidSeductionDataEntity._OnBossPosTimerTick), takes
        its first answer for the whole way, and shows how much of that he has done. None: it asks for something else."""
        if self.phase != "walk" or self.at is None or math.dist(goal, self.places[self.at]) > PUT:
            return None
        return [list(point) for point in (self.enemy.pos, *(self.route or [self.enemy.pos]))]

    def length(self):
        points = [self.enemy.pos, *self.route]
        return sum(math.dist(a, b) for a, b in zip(points, points[1:]))

    def reveal(self):
        """The red spots are there."""
        if self.open is False:
            full, spots = self.session.full[self.boss], combat.weak_spots(BOSS)
            self.open = {spot: spots[spot]["healthRate"] * full for spot in RED}
            self.session.acts.unlock(self.boss, RED)

    def shut(self):
        for spot in self.open or ():
            self.session.set_attr(self.boss, ["WeakSpot_weakSpotData", spot, "state"], walker.BROKEN)
        self.open = False

    def cost(self, monster, hit, amount, who=None):
        """What a hit costs him, or None if it is somebody else. On his way only his red spots can be hit, and they cost him nothing."""
        if monster != self.boss:
            return None
        spot = combat.spot(BOSS, hit.get(combat.KEY_HIT_PART)) if hit else None
        if self.phase == "baths":
            return amount * (1 + combat.weak_spots(BOSS)[JET]["hitRatio"]) if spot == JET else amount
        if self.open and spot in self.open and self.stopped is None:
            self.open[spot] -= amount
            if self.open[spot] <= 0:
                del self.open[spot]
                self.session.set_attr(self.boss, ["WeakSpot_weakSpotData", spot, "state"], walker.BROKEN)
                if not self.open:
                    self.stop()
        return 0.0

    def stop(self):
        """All of them are gone: he stands for a while, and others come to him."""
        boss, session = self.enemy, self.session
        self.open = False
        seconds = STANDS_STILL * LONGER[size(session)]
        self.route = [list(point) for point in boss.way] or self.route
        session.enemies.stop(boss)
        self.stopped, self.since = time.monotonic() + seconds, None
        boss.dazed = self.stopped
        session.entity_call("State.HandleFromRPC", shields.DAZED, {}, eid=self.boss)
        here = [one for one in session.helpers if session.monsters.get(one, 0) > 0 and math.dist(session.places[one], boss.pos) < 25.0]
        come = self.around[max(1, self.leg + 1)][:max(0, min(AROUND, len(session.crew.members())) - len(here))]
        session.reinforce([(prefab, (boss.pos[0] + 4 * math.cos(i * 1.6), boss.pos[1], boss.pos[2] + 4 * math.sin(i * 1.6)), yaw)
                           for i, (prefab, _, yaw, *_) in enumerate(come)])

    def wakes(self):
        self.stopped, self.enemy.dazed = None, 0.0
        self.session.entity_call("State.HandleFromRPC", shields.AWAKE, {}, eid=self.boss)
        self.reveal()
        self.walk()

    def tick(self):
        """Four times a second."""
        session, now = self.session, time.monotonic()
        if session.acts.duel is not self or session.monsters.get(self.boss, 0) <= 0:
            return
        if self.orb and self.phase != "baths":
            self.orb.tick(now)
            who = self.orb.holder
            if self.orb.own and self.phase == "walk" and self.opened is not None and who.position and math.dist(who.position, self.places[self.opened]) < PUT:
                self.placed()  # `immediatelySubmit`: it is enough to get there
        if self.phase == "walk" and self.leg >= 0:
            if self.stopped is not None:
                if now > self.stopped:
                    self.wakes()
            else:
                self.comes(now)
        session.later(OFTEN, session.step, self.tick)

    def comes(self, now):
        """He is on his way, or there."""
        boss = self.enemy
        self.route = [list(point) for point in boss.way]
        if boss.way:
            if not self.told_about and self.length() < self.whole / 4:
                self.told_about = True
                deathsingers.tell(self.session, ABOUT)
            self.since = None
        elif self.orb.away:
            self.since = None  # he waits. If it comes back, the clock begins anew
        elif self.since is None:
            self.since = now
        elif now - self.since > CLOCK:
            self.seize()

    def seize(self):
        """Everybody dies, and it goes on with the candelabrum where they were."""
        session, boss = self.session, self.enemy
        self.since, self.told_about = None, False
        deathsingers.tell(session, SEIZED)
        place = self.places[ROUND[0]]
        session.back = (place[0], place[1] + 0.3, place[2] - 7.0), 0.0
        session.crew.wipe()
        start = self.begins[0] if self.leg < 1 else self.beside(ROUND[self.leg - 1])
        session.enemies.stop(boss)
        session.enemies.put(boss, start)
        self.head()

    def beside(self, index):
        """A place in front of a candelabrum, towards the baths."""
        x, y, z = self.places[index]
        away = math.hypot(self.middle[0] - x, self.middle[2] - z)
        return x + (self.middle[0] - x) * AT_IT / away, y, z + (self.middle[2] - z) * AT_IT / away

    # ---- what stands on the left ----
    def watch(self):
        if self.session.acts.duel is self:  # the same step can begin again, with another one of these
            super().watch()

    def next(self, player):
        if self.phase == "baths":
            return "Defeat Zau'ul." if self.inside(player) else "Enter the bottom of the baths and defeat Zau'ul.", 0, 1
        if self.phase == "throw":
            return "Throw the Eye of Njorun at Zau'ul to unleash chaotic power." if self.orb.away else "Seize the Eye of Njorun.", 0, 1
        done = max(0, self.leg)
        if self.since is not None:
            return "Zau'ul is at the Eye of Njorun. Take it away!", done, 3
        if self.orb.own and self.opened is not None:
            return "Place the Eye of Njorun into the candelabrum to activate it." if self.orb.holder is player else "Protect the bearer of the Eye, or catch it.", done, 3
        if self.opened is not None:
            return "Seize the Eye of Njorun.", done, 3
        return "Defeat the Dream-drowned Incendior to infuse energy into the Eye of Njorun.", done, 3

    # ---- what courses.Acts asks ----
    def use(self, eid, who):
        if who.combat.dead:
            return
        if self.orb.own and self.orb.holder is who and self.opened is not None and eid == self.session.acts.scene.get(self.stands[self.opened]):
            self.placed()

    def strike(self, monster, hit, skill, who):
        """There is no sword here."""

    win = lose = strike

    def gone(self, enemy):
        if enemy.eid == self.target:
            self.target = None
            deathsingers.tell(self.session, NEXT)
            self.set_open(ROUND[self.leg + 1])
        elif enemy.eid in self.left:
            self.left.discard(enemy.eid)
            if not self.left and self.waves and self.phase == "walk":
                turn = self.turn
                self.session.later(1.0, self.session.step, lambda: self.turn == turn and self.waves and self.wave())
        if enemy.eid == self.boss:
            self.clear()

    def set_open(self, index):
        """This one can have the Eye now."""
        self.opened = index
        self.session.acts.set(self.stands[index], {"Status_state": UNLOCKED})

    def clear(self):
        """Nobody else is left."""
        self.left, self.waves, self.target = set(), [], None
        for monster in list(self.session.helpers):
            if self.session.monsters.get(monster, 0) > 0:
                self.session.remove_entity(monster)
        self.session.helpers = []

    def dead(self, who):
        """Who carried it has died, or left: it lies there for the rest of its time."""
        if self.orb and self.orb.own and self.orb.holder is who:
            self.orb.lie(tuple(who.position or self.orb.home))

    def leave(self):
        if self.orb:
            self.orb.remove()
            self.session.acts.slag = []
        self.quiet()


def story(plan, things):
    """One fight in place of the thirty of the general plan."""
    start = plan[0]
    boss = next(step for step in plan if any(enemy[0] == BOSS for enemy in step.get("enemies", ())))
    him = next(enemy for enemy in boss["enemies"] if enemy[0] == BOSS)
    at = next(tuple(missions.place(things[key])) for key in named(things, "复活点").values())
    return [start, {**start, "go": missions.GO, "at": at, "range": 8.0, "back": (at, 0.0), "floor": -40.0},
            {**{key: value for key, value in boss.items() if key != "help"}, "enemies": [him], "back": (at, 0.0), "floor": -40.0,
             "gladsheim": {"crews": crews(plan, things), "begins": (him[1], him[2])}},
            *plan[plan.index(boss) + 1:]]
