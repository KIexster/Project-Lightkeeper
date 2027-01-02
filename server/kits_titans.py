"""The kits (kits.py) of both Kabrs, Jolder, Xuan Wei, Maru, Finnala and Cassian."""
import math

import abilities
import buffs
import combat
import gifts
import scenery
import weaponry
from kits import (AUTO, BLADE, GRENADES, LIGHT_GRENADES, LINEAR, NEVER, ONE, PASS, RIFT, SCOUT, SIGNATURES, SMG, SUPER, TWO, Kit, kind_of, kit)


class Walls(Kit):
    """Somebody with barriers of his own."""
    def begin(self):
        self.walls = []  # [where, until when, Drifting Energy, when a shot takes some again, its key in scenery.py], the oldest first
        self.built = 0

    def wall(self, skill, metres, seconds, most=1, energy=0, shield=None, life=math.inf, end=None, wait=2.5):
        """A new one takes the place of the oldest. shield, life, end: see Kit.barrier. wait: see Kit.put_up."""
        self.built += 1
        self.walls = [*self.walls, [self.before(metres), self.now + seconds, energy, NEVER, ("wall", self.built)]][-most:]
        self.scenery.only("wall", [wall[4] for wall in self.walls])
        wall = self.walls[-1]

        def show(spot, yaw):
            wall[0] = spot or wall[0]
            if wall in self.walls:
                self.look(wall, shield, life, end, yaw)
        self.put_up(skill, show, wait)

    def look(self, wall, shield, life, end, yaw):
        self.barrier(wall[4], shield, wall[0], wall[1] - self.now, life, end, yaw)

    def blocked(self, key, enemy, damage, skill, session):
        if self.scenery.all[key].life <= 0:
            self.walls = [wall for wall in self.walls if wall[4] != key]

    def through(self):
        """The barriers that a shot of his goes through. OURS: those near him."""
        return [wall for wall in self.walls if math.dist(wall[0], self.session.position) <= PASS]

    def touching(self, reach=RIFT):
        """The enemies at one of them."""
        return {monster for wall in self.walls for monster in self.near(wall[0], reach)}

    def tick(self, now):
        self.walls = [wall for wall in self.walls if wall[1] > now]
        super().tick(now)

    def recover(self):
        """Recovery: his health and shield begin to come back at once."""
        if self.cooled("recovery", 1.0):
            self.fight.hurt = min(self.fight.hurt, self.now - 60.0)
            self.stack("recovery", self.skills.number("@202_b1_01"))  # both texts take this one

    def steady(self):
        return self.many("recovery") > 0


@kit("h202")
class Kabr(Walls):
    BARRIER, SHIELD, BEAM, CHAIN = 1774, 1779, 1788, 1805
    BLINDS = {1103: "a2_04", 1135: "s1_04", 1405: "s1_04"}
    broken = None  # the last barrier that they have shot to pieces

    def cast(self, skill, place):
        if skill == self.BARRIER:
            self.wall(skill, 2.0, self.n("p3_01" if self.trait(3) else "a1_03"), shield=48, end="e202a1_shield_end",
                      life=self.n("a1_02") * (1 + self.n("t3_11") * self.talent(3)), wait=0.0)  # the client never says where
            self.every(self.n("a1_05"), self.n("p3_01" if self.trait(3) else "a1_03"), self.touch)
            if self.talent(6):  # the flash, and once more when it is over
                wall = self.walls[-1]
                self.flash(wall)
                self.later(self.n("p3_01" if self.trait(3) else "a1_03"), lambda: self.flash(wall) if wall[4] != self.broken else None)

    def flash(self, wall):
        """OURS: whoever is within half the length of the square is in it."""
        near = self.near(wall[0], self.n("t3_01") / 2)
        self.scenery.spell(1103, wall[0])
        for monster in self.near(wall[0], self.n("t3_03")):
            self.blind(monster, self.n("t3_02" if monster in near else "t3_04"))

    def blocked(self, key, enemy, damage, skill, session):
        for wall in self.walls:
            if wall[4] == key and self.scenery.all[key].life <= 0 and self.talent(6):  # they have shot it to pieces
                self.broken = key
                self.flash(wall)
        super().blocked(key, enemy, damage, skill, session)

    def blind(self, monster, seconds):
        self.stack("blind", seconds, who=monster)
        self.session.feats.blinded(monster)
        self.hold(monster, seconds)
        self.recover()

    def touch(self):
        for monster in self.touching():
            self.strike(monster, self.n("a1_04"), self.BARRIER, self.BARRIER)
            if self.trait(1):
                self.blind(monster, self.n("p1_01"))

    def landed(self, monster, skill, spell, base):
        if spell in self.BLINDS:
            self.blind(monster, self.n(self.BLINDS[spell]))
        if self.place(skill) == SUPER and self.trait(2) and base and self.spot(monster) and self.cooled("zone", 0.1):
            center = tuple(self.spot(monster))

            def zone():
                for one in self.blast(center, self.n("p2_05"), self.n("p2_03"), self.BEAM, self.BEAM):
                    self.blind(one, self.n("p2_04"))
            self.every(self.n("p2_02"), self.n("p2_01"), zone)
            self.zones = getattr(self, "zones", 0) + 1
            self.scenery.field(("zone", self.zones), 1315, center, self.n("p2_01"))

    def struck(self, monster, weapon, weak, amount, pellets):
        if self.step and self.through() and self.cooled("chain", self.steps("g1_07", "g1_03", "g1_04", "g1_04", "g1_05")):
            reached = [monster, *self.near(self.spot(monster), 10.0, (monster,), int(self.n("g1_02")) - 1)]
            self.scenery.link(reached, "e202a1_arc_beam")
            for one in reached:
                more = self.n("g1_06") * (self.step >= 4 and self.many("blind", one) > 0)
                self.deal(one, amount * (self.n("g1_01") + more), self.CHAIN)


@kit("h204")
class Jolder(Kit):
    """Rage and Retribution."""
    SLAM, THROW, BUBBLE, RAGE, RETRIBUTION = 1811, 228, 229, 226, 2895
    RECALL, CAUGHT = 502, 259  # the second press; the SkillEvent with which the client says that the shield has come back
    FLIGHT, SPEED, FAR = 214, 80.0, 200.0  # SkillSpell: the shield on its way, how many metres in a second, and how many at most
    DOME = 4.5  # metres from the middle of the Barrier of Starlight to its edge
    HIT = 4.0  # OURS: Rage for each hit; the text only says that it is 6 from somebody whom she has taunted

    def begin(self):
        self.starlight, self.thrown, self.away = 0, 0, False  # its stacks; the number of the throw; whether her shield is on its way
        self.bubble = [None, NEVER, 0.0]  # where the Barrier of Starlight is, until when, what it still catches
        self.hits = 0
        self.path, self.touched = None, False  # where the shield was last, as far as we know; whether this throw has met the Barrier of Starlight
        self.strength = True  # whether the next throw can get Starlight's Strength
        self.attacked = NEVER

    def empowers(self):
        enough = self.share() > self.n("t3_01") if self.talent(1) else self.energy >= self.full()  # Indomitable: the mark on the bar
        return (self.SLAM,) if enough else ()

    @property
    def most(self):
        return int(self.steps("g1_02", "g1_06", "g1_07", "g1_07", "g1_08") + self.n("t3_12") * self.talent(4))

    @property
    def inside(self):
        return self.bubble[1] > self.now and math.dist(self.bubble[0], self.session.position) <= self.DOME

    def cast(self, skill, place):
        if skill == self.SLAM:
            self.back(self.thrown, True)  # she needs her shield for it: that is a Recall, too
            share, seconds = self.share(), self.n("a2_04")
            each = (self.n("p1_02") + self.n("p1_03") * share) * (1 + self.n("t5_11") * self.talent(3))
            self.amounts[self.RAGE] = 0.0

            def mend():
                spare = self.heal(each)
                if self.session.overshield.now:
                    self.session.overshield.add(spare, self.n("a1_09"))
            self.every(1.0, seconds, mend)
            self.stack("bloom", seconds)
            if self.trait(3):  # nothing here holds a player or keeps him from using an ability: all there is of it is that the client says so
                self.session.buffs.show(self.session.avatar_id, buffs.IMMUNE, self.n("p3_01"))
            if self.trait(1):
                for one in (self.THROW, self.SLAM):
                    self.skills.refund(one, self.n("p1_04") * share)
            if self.talent(1) and share > self.n("t3_01"):  # Indomitable
                self.stack("indomitable", self.n("t3_02"))
                if self.step:
                    self.stack("retribution", self.n("g1_01"), self.most, more=self.most)
                slots = [slot for slot, held in self.session.ammo.items() if kind_of(held[1]) == SMG and slot == self.session.slot]
                self.refill(slots=slots) if slots else None
        elif skill == self.THROW:
            self.starlight, self.thrown, self.away = 0, self.casts[skill], True
            self.path, self.touched = None, False
            self.later(self.n("a1_05"), lambda number=self.thrown: self.back(number))
        elif place == SUPER:
            self.bubble = [tuple(self.session.position), self.now + self.n("s1_03"), self.n("s1_02")]

            def dome(spot, yaw):
                self.bubble[0] = spot or self.bubble[0]
                if self.inside or spot:
                    self.barrier("bubble", 1, self.bubble[0], self.bubble[1] - self.now, self.bubble[2], "e07327", yaw)
            self.put_up(skill, dome, 1.5)
            for one in self.allies(4.5):
                one.shield(one.session.overshield.most, self.n("s1_03"))

    def has(self):
        return [("starlight", None, self.starlight, math.inf)]

    # ---- the shield and the Barrier of Starlight: the client does not say that they meet, so it is worked out from where both are ----
    def meets(self, start, end):
        """After how many metres a straight way comes into the barrier from outside, or None. OURS: from inside it goes out freely."""
        if self.bubble[1] <= self.now or (length := math.dist(start, end)) < 0.01:
            return None
        way = [(b - a) / length for a, b in zip(start, end)]
        out = [a - b for a, b in zip(start, self.bubble[0])]
        along, rest = sum(a * b for a, b in zip(out, way)), sum(a * a for a in out) - self.DOME ** 2
        if rest <= 0 or along >= 0 or along * along < rest:
            return None
        away = -along - math.sqrt(along * along - rest)
        return away if away <= length else None

    def touch(self):
        """OURS: once for each throw, and not on the way back to her."""
        if self.away and not self.touched:
            self.touched = True
            self.starlight += int(self.n("a1_15"))

    def flies(self, spell, start, way):
        if spell != self.FLIGHT or not self.away or self.path:
            return
        self.path, number = start, self.thrown
        away = self.meets(start, tuple(a + b * self.FAR for a, b in zip(start, way)))
        if away is not None:  # unless somebody is in its way first. OURS: nobody here knows of walls
            self.later(away / self.SPEED, lambda: self.touch() if number == self.thrown and self.path == start else None)

    def event(self, number):
        if number == self.CAUGHT:
            self.back(self.thrown, True)

    def back(self, number, recalled=False):
        """The shield is with her again, or its time is over: then there is only the Overshield."""
        if number != self.thrown or not self.away:
            return
        self.away = False
        if recalled:
            self.stack("runs", self.n("a1_10"))
        if recalled and self.talent(2):
            self.skills.refund(self.THROW, self.n("t5_02"))
        if recalled and self.starlight and self.talent(2):
            for one in self.allies(self.n("t5_01")):
                one.shield(self.starlight * self.n("a1_06") * self.n("t2_01"), self.n("a1_09"))
                self.scenery.on(one.session.avatar_id, "e204a1_shield")
        if self.starlight:
            self.scenery.on(self.session.avatar_id, "e204a1_shield")
            self.session.overshield.add(self.starlight * self.n("a1_06"), self.n("a1_09"))
            self.gain(self.starlight * self.n("a1_07") * 100 * recalled)
            if recalled and self.talent(6) and self.starlight >= self.n("a1_03") and self.strength:
                self.skills.refund(self.THROW, 1.0)
                self.strength = False
            else:
                self.strength = True
        self.starlight = 0

    def ability(self, monster, skill, spell):
        if skill != self.THROW:
            return 1.0
        if spot := self.spot(monster):  # from one enemy to the next it may have met her barrier
            spot = spot[0], spot[1] + scenery.CHEST, spot[2]
            if self.path and self.meets(self.path, spot) is not None:
                self.touch()
            self.path = spot
        return 1 + self.starlight * self.n("a1_04")

    def landed(self, monster, skill, spell, base):
        if skill == self.THROW and base:
            tier = self.tier(monster)
            self.starlight += int(self.n("a1_12" if tier < weaponry.ELITE else "a1_13" if tier == weaponry.ELITE else "a1_14"))
            self.hold(monster, 1.0)
        elif skill == self.SLAM:
            self.stack("suppressed", self.n("p1_01"), who=monster)  # that is for how long he is taunted, too
            self.suppress(monster, self.n("p1_01"))

    def struck(self, monster, weapon, weak, amount, pellets):
        if self.many("retribution"):
            self.hits += (0.5 if self.many("indomitable") else 1.0) / (self.n("g1_04") if kind_of(weapon) == BLADE else self.n("g1_05"))
            if self.hits >= 1:
                self.hits -= 1
                self.take("retribution")
        if self.inside and kind_of(weapon) == SMG:
            self.refill()

    def shot(self, monster, weapon, weak):
        return self.many("retribution") * self.n("g1_03") if self.step else 0.0

    def always(self, monster):
        return self.n("s1_07") if self.inside or self.many("lit") else 0.0

    def attack(self, monster):
        """An enemy attacks her or her barrier."""
        self.attacked = self.now
        taunted = self.many("suppressed", monster)
        friends = min(self.n("p2_03"), len(self.allies(math.inf)) * self.n("p2_02")) if self.trait(2) else 0.0
        self.gain((self.n("a2_05") if taunted else self.HIT) * (1 + friends))
        if self.step:
            self.stack("retribution", self.n("g1_01"), self.most, more=int(self.n("g1_09")) if taunted and self.step >= 4 else 1)

    def absorb(self, damage):
        if self.inside and self.bubble[2] > 0:
            caught = min(damage, self.bubble[2])
            self.bubble[2] -= caught
            if "bubble" in self.scenery.all:
                self.scenery.wear("bubble", self.bubble[2])
            self.burst()
            return damage - caught
        return damage

    def blocked(self, key, enemy, damage, skill, session):
        self.attack(enemy.eid)
        self.bubble[2] = self.scenery.all[key].life
        self.burst()

    def burst(self):
        """The Barrier of Starlight is gone when it cannot catch anything more."""
        if self.bubble[2] <= 0:
            self.bubble[1] = self.now

    def wounded(self, monster, share):
        self.attack(monster)

    @property
    def pace(self):
        return self.n("a1_11") * self.many("runs")

    def swing(self, weapon):
        return self.n("t4_01") * (kind_of(weapon) == BLADE and self.many("lit"))

    def second(self):
        if self.inside and self.now - self.attacked >= 2.0:
            self.session.overshield.add(self.n("s1_04"), self.n("s1_05"))
        if self.bubble[1] > self.now:
            for one in self.allies(4.5, self.bubble[0]):
                if self.now - one.session.combat.hurt >= 2.0:
                    one.shield(self.n("s1_04"), self.n("s1_05"))
        if not self.fighting:
            self.gain(-10.0)  # OURS: how fast it fades

    def tick(self, now):
        if self.many("indomitable") and self.many("retribution"):  # its time stands still
            self.prolong("retribution", 0.1, most=self.n("g1_01"))
        if self.inside:
            self.stack("lit", self.n("s1_05"))
        super().tick(now)


@kit("h205")
class Xuan(Kit):
    """Aftermath and Mighty Instinct."""
    TETHER, FIST, SUPERS, AFTERMATH, INSTINCT = 2525, 2522, 2540, 2979, 2568
    CLAWS, NEXT = 1729, 0.2  # the blows of his Super; OURS: so many seconds later it is another one, and not one more enemy
    BURSTS, FALLS = 1727, 1.0  # the Arc explosion, which the client knows but never begins; OURS: so long after the punch an enemy has come down

    def begin(self):
        self.instincts = []  # [until when, what he has dealt since it began], one after the other
        self.claw, self.clawed, self.row = 0, NEVER, None  # which blow of the three it is, when, and since when they go on
        self.infused = {}  # enemy with the Arc energy of the punch -> since when

    def has(self):
        return [("instinct", None, len(self.instincts), self.instincts[-1][0])] if self.instincts else ()

    def after(self, monster, stacks):
        """An Aftermath Explosion."""
        found = self.near(self.spot(monster), self.n("b1_06"))
        if self.spot(monster):
            self.scenery.spell((2271, 2272, 2273)[min(3, stacks) - 1], self.spot(monster))
        more = 1 + min(self.n("p3_02"), len(found) * self.n("p3_01")) * (self.step >= 4)
        for one in found:
            self.strike(one, self.n(("b1_03", "b1_04", "b1_05")[min(3, stacks) - 1]) * more, self.AFTERMATH)

    def cast(self, skill, place):
        if self.trait(1) and (place in SIGNATURES or place == SUPER) and len(self.instincts) < self.n("p2_03"):
            begins = max([self.now, *[one[0] for one in self.instincts]])
            self.instincts.append([begins + self.n("p2_01"), 0.0])
        if skill == self.FIST and self.talent(6):
            self.stack("momentum", 60.0)

    def blow(self, skill):
        if self.talent(4):
            self.sparing(self.n("t4_01"))

    def ability(self, monster, skill, spell):
        if spell != self.CLAWS:
            return 1.0
        # Held down, the button makes one effect that strikes again and again: after 0.43, 0.85 and 0.75 seconds. Seen in the game.
        if (began := self.skills.began.get(spell, NEVER)) != self.row:
            self.claw, self.row, self.clawed = 1, began, self.now
        elif self.now - self.clawed > self.NEXT:
            self.claw, self.clawed = self.claw % 3 + 1, self.now
        return self.n("s1_04") / self.n("s1_03") if self.claw == 3 else 1.0

    def discharge(self, monster, begun=None):
        """An enemy with the Arc energy of the punch has come down or is hit again."""
        since, spot = self.infused.get(monster, NEVER), self.spot(monster)
        if monster in self.infused and begun in (None, since):
            del self.infused[monster]
            self.take("infused", monster)
            if spot:
                self.scenery.spell(self.BURSTS, spot)
                self.blast(spot, self.n("a1_03"), self.n("a1_02"), self.FIST, self.FIST)

    def landed(self, monster, skill, spell, base):
        if skill == self.FIST and base and monster not in self.infused and len(self.infused) < self.n("a1_04"):
            self.infused[monster] = begun = self.now
            self.stack("infused", self.FALLS, who=monster)
            falls = 0.1 if self.tier(monster) > weaponry.ELITE else self.FALLS  # whom nothing knocks back
            self.later(falls, lambda: self.discharge(monster, begun))
        if self.place(skill) and self.cooled(("mark", monster, skill), 0.3):
            fixed = skill == self.TETHER and self.tier(monster) > weaponry.ELITE
            self.stack("aftermath", self.n("b1_01"), int(self.n("b1_02")), monster, int(self.n("a2_06")) if fixed else 1)
            if fixed:
                for n in range(int(self.n("a2_06"))):
                    self.later(0.2 * n, lambda: self.strike(monster, self.n("a2_05"), skill, skill))
        if skill == self.TETHER:
            for one in [monster, *(self.near(self.spot(monster), self.n("a2_03"), (monster,), int(self.n("a2_04"))) if self.trait(2) else [])]:
                self.hold(one, self.n("a2_02"))
                self.draw(self.session.position, only=[one], gap=3.0)

    def struck(self, monster, weapon, weak, amount, pellets):
        if self.take("momentum"):
            self.scenery.spell(1727, self.spot(monster))
            self.blast(self.spot(monster), self.n("t6_02"), self.n("a1_02"), self.FIST, self.FIST)
        if self.step and (stacks := self.many("aftermath", monster)) and self.cooled("aftermath", self.n("g1_05")):
            self.take("aftermath", monster)
            self.deal(monster, amount * self.steps("g1_01", "g1_02", "g1_03", "g1_03", "g1_04"), self.AFTERMATH)
            self.after(monster, stacks)
            self.reveals()

    def killed(self, monster, how):
        if stacks := self.take("aftermath", monster, 9):
            if self.trait(3):
                self.skills.refund(self.TETHER, self.n("p3_03") / max(1.0, self.n("a2_99")))
            self.after(monster, stacks)
            if self.step and not isinstance(how, int):
                self.reveals()

    def reveals(self):
        """Thunderous Reveal, which is his Weapon Mastery, has set off an Aftermath Explosion: the second talent."""
        if self.talent(2):
            self.heal(self.n("t2_02"))

    def dealt(self, monster, amount, how):
        if self.instincts:
            self.instincts[0][1] += amount
        if self.now - self.infused.get(monster, math.inf) > 0.2:  # not by the punch itself
            self.discharge(monster)

    @property
    def guard(self):
        return self.n("p2_02") * bool(self.instincts)

    def tick(self, now):
        while self.instincts and self.instincts[0][0] <= now:
            self.heal(self.instincts.pop(0)[1] * self.n("p1_01"))
        super().tick(now)


@kit("h206")
class Maru(Kit):
    """Resonance."""
    ENGULF, CANNON, VOLLEY, RESONANCE, SPLIT = 1638, 1632, 1640, 1643, 1644
    HIT, LOST = 6.0, 60.0  # OURS: Resonance for a hit with an ability; what a hit costs that takes everything
    HOLDS = 8.0  # so long the client holds a full Abyss Engulf (AvatarProtectCancelTime of SkillInfo)

    def begin(self):
        self.engulfs, self.large = NEVER, False  # until when the barrier is there, and whether it is the larger one

    def has(self):
        return [("engulfs", None, 1, self.engulfs), ("split", None, int(self.splits), math.inf)]

    def empowers(self):
        return (self.ENGULF, self.CANNON) if self.share() >= 0.5 else ()

    @property
    def splits(self):
        """Whether her shots split: with Weapon Mastery, from half of her Resonance on."""
        return self.step and self.share() >= 0.5

    def cast(self, skill, place):
        if skill == self.ENGULF:
            lasts = self.HOLDS * self.skills.energy(abilities.info(skill)["FireType"]) / 100.0
            self.engulfs = self.now + lasts
            self.skills.drain(skill, self.HOLDS)
            self.every(0.5, lasts, self.touch)
            self.vortex()

    def vortex(self):
        """How the barrier looks: a larger one from half of her Resonance on."""
        self.large = self.share() >= 0.5
        self.barrier("engulf", 3 if self.large else 2, self.session.position, self.engulfs - self.now, math.inf)

    def let_go(self, skill):
        """She has let it go, or its energy is gone."""
        if skill == self.ENGULF and self.engulfs > NEVER:
            self.engulfs = NEVER
            self.scenery.gone("engulf")
            self.skills.drain(skill, 0)

    def tick(self, now):
        if NEVER < self.engulfs <= now:
            self.let_go(self.ENGULF)
        elif self.engulfs > now and self.large != (self.share() >= 0.5):
            self.vortex()
        super().tick(now)

    def touch(self):
        if self.engulfs > self.now:
            for monster in self.near(self.before(1.5), RIFT):
                self.strike(monster, self.n("a1_05"), self.ENGULF, self.ENGULF)

    def ability(self, monster, skill, spell):
        if self.place(skill) == SUPER:
            return 1 + self.share() * self.n("t4_01" if self.talent(4) else "s1_04")
        return 1 + self.share() * self.n("a2_04") if skill == self.CANNON else 1.0

    def landed(self, monster, skill, spell, base):
        if self.place(skill) and base:
            self.gain(self.HIT)
            if skill == self.CANNON:
                self.suppress(monster, self.n("a2_08"))

    def struck(self, monster, weapon, weak, amount, pellets):
        if self.talent(2) and self.cooled("engulf", 0.1):
            self.skills.refund(self.ENGULF, self.n("t3_01" if kind_of(weapon) == LIGHT_GRENADES else "t3_02"))
        if self.splits and self.cooled("split", 0.1):
            more = 1 + self.steps("", "g1_02", "g1_03", "g1_03", "g1_04")
            self.scenery.spell({gifts.ARC: 1151, gifts.SOLAR: 1153}.get(gifts.element(self.session, weapon), 1139), self.spot(monster))
            for one in self.near(self.spot(monster), self.n("g1_08")):
                row = self.many("row", one) if self.step >= 4 else 0
                self.strike(one, 3 * self.n("g1_01") * (more + min(self.n("g1_06"), row * self.n("g1_05"))), self.SPLIT)
                self.stack("row", self.n("g1_07"), 9, one)

    def blocked(self, key, enemy, damage, skill, session):
        self.absorb(damage)

    @property
    def pace(self):
        return self.n("t1_01") * (self.engulfs > self.now)

    def absorb(self, damage):
        if self.engulfs <= self.now:
            return damage
        better = 1 + self.n("t6_01") * (self.talent(6) and self.energy >= self.full())
        self.session.overshield.add(damage * self.n("a1_02") * better, self.n("a1_03") + (self.n("a1_04") - self.n("a1_03")) * self.share())
        self.gain(self.HIT)
        if self.trait(1):  # OURS: a hit as hard as her whole health fills it
            self.skills.refund(self.CANNON, self.n("p1_01") * better * damage / max(1.0, sum(self.fight.full.values())))
        return 0.0

    def wounded(self, monster, share):
        self.gain(-(self.LOST * share + 2.0) * (0.5 + self.share()))


@kit("h207")
class Finnala(Walls):
    """Scorched, Firesprites and Ember."""
    WALL, SLASH, SPIN, SPRITE, SCORCHED = 2133, 2147, 2151, 2130, 286
    CHARGES = 2.0  # seconds until Fiery Rampage has all that charging gives (the client's SkillEvent1629)

    def begin(self):
        super().begin()
        self.sprites, self.born = [], 0  # [where, until when, its key in scenery.py]; how many there were
        self.burning = {}  # enemy -> [stacks, until when, when it hurts again]
        self.ember = []  # [until when each stack is there, when it heals again]
        self.charge = 0.0  # how far this Fiery Rampage was charged: 0 to 1

    def has(self):
        return [("scorched", who, count, until) for who, (count, until, _) in self.burning.items()] + (
            [("ember", None, len(self.ember), max(self.ember))] if self.ember else [])

    @property
    def each(self):
        return self.n("b1_01") * (self.steps("", "g2_01", "g3_01", "g3_01", "g5_01") or 1.0)

    def scorch(self, monster, stacks=1, shot=False):
        most = int(self.n("t4_04" if self.talent(4) else "b1_04"))
        had = self.burning.get(monster, [0, 0.0, self.now + self.n("b1_02")])
        now = self.burning[monster] = [min(most, had[0] + stacks), self.now + self.n("b1_03"), had[2]]
        if self.trait(2):
            self.suppress(monster, self.n("b1_03"))
        if shot and self.talent(6) and now[0] >= most and self.cooled("pyre", 0.7):
            rest = self.ends(monster)
            self.scenery.spell(167, self.spot(monster))
            self.blast(self.spot(monster), 4.0, rest * self.n("t6_05"), self.SCORCHED)

    def ends(self, monster):
        """What it would still have cost comes at once."""
        stacks, until, again = self.burning.pop(monster, (0, 0.0, 0.0))
        rest = stacks * self.each * max(0, math.floor((until - again) / self.n("b1_02")) + 1) if stacks else 0.0
        self.strike(monster, rest, self.SCORCHED)
        return rest

    def cast(self, skill, place):
        if skill == self.WALL:
            self.wall(skill, 0.0, self.n("a1_02"), shield=103 if self.skills.form else 49, end="e207a1_shield_end")
            self.repeat(skill, self.retract)
        if place == SUPER:
            self.stack("spin", 20.0)

    def pressed(self, skill):
        if skill == self.SLASH:
            self.charge = 0.0

    def charged(self, skill, seconds):
        if skill == self.SLASH:
            self.charge = min(1.0, seconds / self.CHARGES)

    def retract(self):
        """She takes her barrier back, and gets energy for the time that it still had."""
        left = sum(max(0.0, wall[1] - self.now) for wall in self.walls) / self.n("a1_02")
        self.walls = []
        self.scenery.only("wall", ())
        self.skills.refund(self.WALL, left * self.n("t1_01"))

    @property
    def larger(self):
        """Her Super makes Funerary Flames and Blazing Barrier greater. OURS: of the barrier only how far it reaches, as it hurts by Scorched alone."""
        return 1 + self.n("s1_08") * bool(self.skills.form)

    def ability(self, monster, skill, spell):
        return self.larger * (1 + self.n("a2_08") * self.charge) if skill == self.SLASH else 1.0

    def landed(self, monster, skill, spell, base):
        if self.place(skill) == SUPER and base:
            self.scorch(monster, int(self.n("s1_07")))
        elif skill == self.SLASH and base:
            self.draw(self.session.position, only=[monster], gap=2.0)
            if monster in self.burning and self.talent(1) and self.stack(("feast", self.casts[skill]), 10.0, 9) <= self.n("t5_03"):
                self.heal(self.n("t5_01"))
                self.sprite(monster, int(self.n("t5_02")))
            if monster in self.burning:
                self.ends(monster)
            if self.talent(2):
                self.scorch(monster, int(self.n("t2_02")))

    def blocked(self, key, enemy, damage, skill, session):
        """It only stops a part of a bullet; for herself that is in guard."""
        session.combat.wound(enemy, damage / session.combat.harder(enemy) * (1.0 if session is self.session else 1 - self.n("a1_03")), skill)

    def struck(self, monster, weapon, weak, amount, pellets):
        if not self.walls or not self.step:
            return
        self.scorch(monster, int(self.n("b1_09")), True)
        kind = kind_of(weapon)
        if self.step >= 4 and (kind == AUTO and self.cooled("auto", self.n("p2_02")) or kind == BLADE):
            center = self.spot(monster) if kind == AUTO else self.session.position
            self.scenery.spell(167 if kind == AUTO else 2165, center, self.spot(monster))
            for one in self.blast(center, self.n("p2_04" if kind == AUTO else "p2_06"), self.n("p2_01"), self.SCORCHED):
                if self.session.monsters.get(one, 0) > 0:
                    self.scorch(one, int(self.n("p2_05")), True)

    def sprite(self, monster, count=1):
        if spot := self.spot(monster):
            for n in range(count):
                self.born += 1
                self.sprites = [*self.sprites, [tuple(spot), self.now + 15.0, ("sprite", self.born)]][-12:]
                self.scenery.effect(self.sprites[-1][2], "e207_huojing_idle", (spot[0] + 0.7 * n, spot[1] + 0.8, spot[2]), 15.0)
            self.scenery.only("sprite", [one[2] for one in self.sprites])

    def killed(self, monster, how):
        if self.burning.pop(monster, None):
            self.sprite(monster, int(self.n("g1_02")))

    @property
    def guard(self):
        behind = any(math.dist(wall[0], self.session.position) <= self.n("a1_04") * self.larger for wall in self.walls)
        return self.n("p3_01") * len(self.ember) * self.trait(3) + self.n("a1_03") * behind

    def tick(self, now):
        if not self.walls:
            self.settle(self.WALL)
        for monster, one in list(self.burning.items()):
            while one[2] <= min(now, one[1]) and monster in self.burning:
                one[2] += self.n("b1_02")
                self.strike(monster, one[0] * self.each, self.SCORCHED)
            if now >= one[1] and self.burning.get(monster) is one:
                del self.burning[monster]
        for monster in self.touching(self.n("a1_04") * self.larger + 0.5) if self.walls else ():
            if self.cooled(("wall", monster), 2.0):
                self.scorch(monster, 2)
        here = [one for one in self.sprites if math.dist(one[0], self.session.position) <= PASS]
        for friend in self.allies(math.inf) if self.sprites else ():  # they go to whoever is near
            for one in [one for one in self.sprites if one not in here and math.dist(one[0], friend.session.position) <= PASS]:
                friend.favor(("ember", one[2][1] % int(self.n("b1_08"))), self.n("b1_07"), mend=self.n("b1_05") / self.n("b1_06"), by=self.session)
                one[1] = now
        self.sprites = [one for one in self.sprites if one not in here and one[1] > now]
        self.scenery.only("sprite", [one[2] for one in self.sprites])
        for _ in here:
            seconds = self.n("t5_06" if self.talent(5) else "b1_07")
            self.ember = [now + seconds] * min(int(self.n("b1_08")), len(self.ember) + 1)
        self.ember = [until for until in self.ember if until > now]
        if self.ember and self.cooled("ember", self.n("b1_06")):
            self.heal(len(self.ember) * self.n("b1_05"))
        super().tick(now)


@kit("h210")
class Cassian(Walls):
    """Sacred Flames, Judgment and Silver Bullets."""
    WALL, PURIFY, VERDICT, FLAME, SILVER = 1146, 1147, 1148, 1131, 1132
    AGAIN, LASTS = 1161, 6.0  # another Solar Wall for a Sacred Flame
    SQUARE, HALF, EDGE = 51, 5.0, 0.8  # its row of SkillShieldInfo: ten metres from side to side; OURS: how near an edge somebody is in it
    NEAR, FULL = 10.0, 15
    VERDICT_ENERGY, TOUCHED, STAYS, FREE = 200.0, 16.0, 10.0, 6.0  # the bar of the Super (its form's maxEnergy); by the text of the second and third trait
    HAMMER = 664

    def begin(self):
        super().begin()
        self.flames, self.lit = [], 0  # [where, until when, whether Solar Purify has touched it, its key in scenery.py]; how many there were
        self.stigmas = {}  # who has a Stigmata: the traits of another player -> until when
        self.judged = {}  # enemy -> [stages, until when]
        self.bullets = 3.0
        self.touched, self.corner = set(), 0.0
        self.felt = set()  # keys of the flames that have given his Super their energy

    @property
    def bright(self):
        """Whether he is near one."""
        return any(math.dist(one[0], self.session.position) <= self.NEAR for one in self.flames)

    @property
    def marks(self):
        """How many others with a Stigmata make his Silver Bullets stronger: the fourth step."""
        return min(2, sum(until > self.now for until in self.stigmas.values())) if self.step >= 4 else 0

    @property
    def rate(self):
        return 0.1 * self.around(self.session)

    def around(self, session):
        """How many flames are near somebody."""
        return sum(math.dist(one[0], session.position) <= self.NEAR for one in self.flames)

    def flame(self, spot):
        most = int(self.n("n1_01")) if self.talent(1) else 3
        self.lit += 1
        self.flames = [*self.flames, [tuple(spot), self.now + 10.0, False, ("flame", self.lit)]][-most:]
        self.scenery.field(self.flames[-1][3], 639, spot, 10.0)
        self.scenery.only("flame", [one[3] for one in self.flames])

    def stages(self, monster):
        count, until = self.judged.get(monster, (0, NEVER))
        return count if until > self.now else 0

    def has(self):
        found = [("judged", who, self.stages(who), until) for who, (_, until) in self.judged.items()]
        found += [("stigmata", one.session.avatar_id, 1, until) for one, until in self.stigmas.items()]
        found += [("bright", None, 1, math.inf)] * self.bright + [("silver", None, int(self.bullets), math.inf)] * bool(self.step)
        return found

    def judge(self, monster, more=1):
        self.judged[monster] = [min(self.FULL, self.stages(monster) + more), self.now + self.n("a1_03")]

    def burst(self, spot, amount, skip=(), radius=4.0):
        """A Flame Burst: 10% of the weapon and a number of its own."""
        found, lent = self.near(spot, radius, skip), self.VERDICT if self.talent(5) and self.skills.form else None
        for monster in found:
            more = 1 + self.n("n2_01") * self.stages(monster) * self.talent(2)
            own = (self.n("g1_05") + self.n("g4_02") * self.marks) * self.power(monster, lent)
            self.deal(monster, (amount * self.n("g1_03") + own) * more, self.SILVER)
        return found

    def cast(self, skill, place):
        if skill == self.WALL:
            self.wall(skill, 0.0, self.LASTS, shield=self.SQUARE)
            self.touched = set()
            self.later(self.LASTS, self.over)
        elif skill == self.AGAIN:
            self.withdraw(self.WALL)
            if self.flames:
                self.flames.remove(min(self.flames, key=lambda one: math.dist(one[0], self.session.position)))
                self.scenery.only("flame", [one[3] for one in self.flames])
            self.wall(skill, 0.0, self.LASTS / 2, shield=self.SQUARE)
            self.touched = set()
        elif skill == self.PURIFY:
            self.purify()

    def look(self, wall, shield, life, end, yaw):
        """The client draws the square with a corner to where he looks."""
        self.corner = yaw
        super().look(wall, shield, life, end, yaw)

    def inside(self, wall, spot):
        """How far somebody is from the nearest edge of a Solar Wall: more than 0 inside, less outside."""
        x, z, turned = spot[0] - wall[0][0], spot[2] - wall[0][2], self.corner + math.pi / 4
        return self.HALF - max(abs(x * math.cos(turned) - z * math.sin(turned)), abs(x * math.sin(turned) + z * math.cos(turned)))

    def crossed(self, monster):
        """Whether a shot of his at this enemy goes through an edge. OURS: if one of the two is in the square, or the middle of the way is."""
        here, there = self.session.position, self.spot(monster)
        if not there:
            return False
        half = [(a + b) / 2 for a, b in zip(here, there)]
        sides = [[self.inside(wall, spot) > 0 for spot in (here, half, there)] for wall in self.walls]
        return any(any(one) and not all(one) for one in sides)

    def over(self):
        """The first trait: the Solar Wall has ended."""
        if self.trait(1) and self.bright and not self.skills.form:
            self.offer(self.WALL, self.AGAIN, 3.0)

    def purify(self):
        """Each flame that it touches releases another one."""
        here, reached = [tuple(self.session.position)], []
        friends = self.allies(5.0)
        for one in friends:
            one.session.combat.heal(self.n("a2_02"), by=self.session)
        if friends:  # OURS: the nearest one gets the Stigmata
            nearest = min(friends, key=lambda one: math.dist(one.session.position, self.session.position))
            self.stigmas[nearest] = self.now + self.n("a2_04")
        while here:
            center = here.pop()
            for one in self.flames:
                if not one[2] and math.dist(one[0], center) <= 5.0:
                    one[2] = True
                    here.append(one[0])
                    reached.append(one[0])
        for center in reached:
            for one in self.party(5.0, center):
                one.session.combat.heal(self.n("a2_02"), by=self.session)
            if self.trait(3):
                for monster in self.burst(center, 0.0):
                    self.judge(monster, max(1, self.stages(monster)) if self.talent(6) else 1)
        if self.trait(3):
            for one in {one for center in [self.session.position, *reached] for one in self.party(5.0, center)}:
                one.session.buffs.show(one.session.avatar_id, buffs.IMMUNE, self.FREE)
            self.stack("washed", self.FREE)

    def landed(self, monster, skill, spell, base):
        if spell == self.HAMMER:
            if self.spot(monster) and self.cooled("hammer", 0.3):
                self.flame(self.spot(monster))
            if self.spot(monster) and self.cooled("bursts", 0.3):
                if self.talent(5):
                    self.burst(self.spot(monster), 0.0)
        elif skill in (self.WALL, self.AGAIN):
            self.judge(monster)

    def lands(self, spell, spot):
        if spell == self.HAMMER:  # on the ground or a wall. If it has hit somebody the flame is at his feet (landed)
            self.later(0.2, lambda: self.flame((spot[0], min(spot[1], self.session.position[1] + 1.0), spot[2])) if self.cooled("hammer", 0.3) else None)

    def struck(self, monster, weapon, weak, amount, pellets):
        if self.energy >= self.full() and self.spot(monster):
            self.amounts[self.FLAME] = 0.0
            self.flame(self.spot(monster))
        if self.crossed(monster) and monster not in self.touched:
            self.touched.add(monster)
            self.judge(monster)
        if self.step and self.bullets >= 1 and self.cooled("silver", 1.5):
            self.bullets -= 1
            self.scenery.spell(650, self.session.position, self.spot(monster), monster)
            more = 1 + self.steps("", "g1_06", "g1_07", "g1_07", "g1_09")
            self.deal(monster, (amount * self.n("g1_03") + (self.n("g1_04") + self.n("g4_01") * self.marks) * self.power(monster)) * more, self.SILVER)
            for one in [monster, *self.burst(self.spot(monster), amount * more, (monster,))]:
                if self.step >= 4:
                    self.judge(one, 2 if self.talent(4) else 1)

    def killed(self, monster, how):
        self.judged.pop(monster, None)

    def shot(self, monster, weapon, weak):
        solar = self.step and gifts.element(self.session, weapon) == gifts.element(self.session)
        return self.n("g1_08") * self.stages(monster) if solar else 0.0

    def always(self, monster):
        return (self.n("n3_01") if self.talent(3) else 0.02) * self.stages(monster) + self.n("a1_05") * self.crossed(monster) * (not self.deep)

    @property
    def guard(self):
        return self.n("n1_02" if self.talent(1) else "p1_03") * self.bright

    def second(self):
        marked = sum(self.stages(monster) > 0 for monster in list(self.judged))
        self.gain(self.full() / self.n("p1_04" if self.fighting else "p1_05") * (1 + 0.1 * marked))  # OURS: how much Judgment helps
        most = self.n("n4_01") if self.talent(4) else 3.0
        self.bullets = min(most, self.bullets + (0.5 if self.bright else 0.25))  # OURS: one in four seconds, or in two near a flame
        near = self.around(self.session)
        self.heal(self.n("p1_06") * near)
        for one in self.allies(math.inf):
            count = len(self.flames) if self.stigmas.get(one, NEVER) > self.now else self.around(one.session)
            if count:
                one.favor("flames", 1.2, mend=self.n("p1_06") * count, rate=0.1 * count, by=self.session)
        for wall in self.walls:  # their shots go through it as well
            for one in self.allies(self.HALF, wall[0]):  # OURS: for who is inside
                one.favor("solar", 1.2, harm=self.n("a1_05"))
        if self.trait(2) and self.skills.form and near:
            self.skills.prolong(self.STAYS / self.VERDICT_ENERGY)
        for one in list(self.flames):
            for monster in self.near(one[0], RIFT):
                self.judge(monster)
            if self.trait(2) and self.skills.form:
                self.blast(one[0], 4.0, self.n("p1_02"), self.FLAME)  # the text says 100, the table 160
        for wall in self.walls:
            for monster in self.near(wall[0], 2 * self.HALF):
                if monster not in self.touched and abs(self.inside(wall, self.spot(monster))) <= self.EDGE:
                    self.touched.add(monster)
                    self.judge(monster)
        for monster in list(self.judged):
            if stages := self.stages(monster):
                self.strike(monster, self.n("a1_02") * stages * (1 + self.n("n3_02") * self.talent(3)), self.WALL)
            else:
                self.judged.pop(monster, None)

    def tick(self, now):
        self.flames = [one for one in self.flames if one[1] > now]
        if self.bright:
            self.traits.start("ascend", 0.3)
        if not self.skills.form:
            self.felt.clear()
        elif self.trait(2):
            for one in self.flames:
                if one[3] not in self.felt and math.dist(one[0], self.session.position) <= self.NEAR:
                    self.felt.add(one[3])
                    self.skills.prolong(self.TOUCHED / self.VERDICT_ENERGY)
        super().tick(now)


@kit("h211")
class Resolute(Walls):
    """The second Kabr: his shots go through his barriers."""
    BARRIER, BEAM, DEFENDER, LIGHT = 1387, 227, 1389, 1373
    ENDS, RAY, SHOT = {748, 905}, 896, 1072  # the effects of his Super's attack: all in the beam, and the first one in it, with the part of him

    def begin(self):
        super().begin()
        self.began, self.shots = 0.0, 0  # since when he charges the attack of his Super, and how many it has had
        self.pierced = set()  # whom this one has hit

    def cast(self, skill, place):
        if skill == self.BARRIER:
            if self.trait(1):
                for wall in self.walls:
                    self.scenery.mend(wall[4], self.n("p1_01"))
            self.wall(skill, 2.0, self.n("a1_03"), int(self.n("a1_07")), (2 if self.talent(6) else 1) * (self.step >= 4), 108, self.n("a1_02"),
                      "e211a1_shield_end")
        elif place == SUPER:  # they come back to him
            self.shots = 0
            for wall in self.walls:
                shown = self.scenery.all.get(wall[4])
                self.skills.refund(self.BARRIER, max(0.0, shown.life / shown.most) if shown and shown.most else 1.0)
            self.walls = []
            self.scenery.only("wall", ())
            self.barrier("expanded", 109, self.session.position, abilities.form(skill)["keepEnergy"], self.n("s1_10"))

    def blind(self, monster, seconds, abilities=True):
        self.stack("blind", max(seconds, self.left("blind", monster)), who=monster)
        self.session.feats.blinded(monster)
        self.hold(monster, seconds)
        if abilities:
            self.recover()
            self.skills.refund(self.BARRIER, 0.02 * seconds)  # OURS: how much energy a second of it gives, here and for the Super
            if self.skills.form:
                self.skills.prolong(0.02 * seconds)

    def blow(self, skill):
        self.began, self.pierced = self.now, set()

    def let_go(self, skill):
        """After so many beams his Super is over. One that he has not charged long enough is none."""
        if self.skills.form and self.place(skill) == SUPER and skill != self.DEFENDER and self.now - self.began >= self.n("s1_12"):
            self.shots += 1
            if self.shots >= self.n("s1_11"):
                self.skills.until = self.now

    def ability(self, monster, skill, spell):
        if spell == self.SHOT:
            enemy, part = self.session.enemies.find(monster), self.skills.part
            weak = enemy and any(spot["isWeak"] and (part == name or part in spot.get("activeBoneList", ()))
                                 for name, spot in combat.weak_spots(enemy.prefab_id).items())
            return self.n("s1_05") if weak else 1.0
        return 1 + self.n("a2_06") * bool(self.through()) if skill == self.BEAM else 1.0

    def pierce(self, monster, skill):
        """Somebody else in the beam."""
        if monster not in self.pierced:
            self.pierced.add(monster)
            self.strike(monster, self.n("s1_02"), skill, skill)
            self.blind(monster, self.n("s1_04"))

    def landed(self, monster, skill, spell, base):
        if spell in self.ENDS:
            more = self.n("a2_05") * (1 + self.n("a2_06") * bool(self.through()))
            self.blind(monster, more)
            if self.trait(2) and self.stack("spread", 3.0, 999, monster, more) >= self.n("p2_01"):
                self.take("spread", monster, 999)
                self.scenery.on(monster, "e211p2_hit")
                self.strike(monster, self.n("p2_02"), skill, skill)
                if self.talent(2) and self.cooled("spreads", self.n("t2_02")):
                    self.skills.refund(self.BEAM, self.n("t2_01"))
        elif spell == self.RAY:  # the client says this first, but only the other one has the part
            self.later(0.1, lambda: self.pierce(monster, skill))
        elif spell == self.SHOT:
            self.pierced.add(monster)
            self.blind(monster, self.n("s1_04"))
            if base and self.cooled("chain", 0.2):
                reached = self.near(self.spot(monster), 10.0, (monster,), int(self.n("s1_07")))
                self.scenery.link([monster, *reached], "e211s1_chain")
                for one in reached:
                    self.strike(one, self.n("s1_02") * self.n("s1_06"), skill, skill)
                    self.blind(one, self.n("s1_08"))

    def struck(self, monster, weapon, weak, amount, pellets):
        kind = kind_of(weapon)
        if not self.step or kind not in (SCOUT, LINEAR) or not self.through():
            return
        names = ("g1_01", "g1_02", "g1_03", "g1_03", "g1_04") if kind == SCOUT else ("g1_05", "g1_06", "g1_07", "g1_07", "g1_08")
        more = amount * self.steps(*names)
        if self.cooled("light", 1.0):
            self.deal(monster, more, self.LIGHT)
        for wall in self.through():
            if wall[2] and self.now >= wall[3]:  # Drifting Energy
                wall[2], wall[3] = wall[2] - 1, self.now + self.n("t6_05")
                for one in self.near(self.spot(monster), 10.0, most=int(self.n("g1_10"))):
                    self.scenery.spell(788, wall[0], self.spot(one), one)
                    self.deal(one, more * self.n("g1_09" if kind == SCOUT else "g1_12"), self.LIGHT)
                    self.blind(one, self.n("g1_11"))
                    if self.talent(1):
                        self.stack("engraved", min(self.n("t1_03"), self.left("engraved", one) + self.n("t1_01")), who=one)

    def always(self, monster):
        return self.n("t1_02") * self.many("engraved", monster)

    @property
    def precise(self):
        """The third trait, near one of his barriers."""
        near = self.trait(3) and any(math.dist(wall[0], self.session.position) <= self.n("p3_02") for wall in self.walls)
        return self.n("p3_01") * bool(near)

    def tick(self, now):
        if self.casts[self.DEFENDER] and not self.skills.form:
            self.scenery.gone("expanded")
        if self.walls and self.cooled("touch", self.n("a1_05")):
            for monster in self.touching():
                self.strike(monster, self.n("a1_04"), self.BARRIER, self.BARRIER)
                self.blind(monster, 1.0, False)
        super().tick(now)
