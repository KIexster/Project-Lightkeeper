"""The kits (kits.py) of Ikora, Gwynn, Tan-2, Attal, Estela, Rossi-11 and Ikora the Hidden."""
import math
import random

import abilities
import combat
import enemies
import prologue
import scenery
from kits import (CROSSBOW, GAP, LIGHT_GRENADES, LINEAR, NEVER, ONE, ROCKETS, SCOUT, SHOTGUN, SIDEARM, SIGNATURES, SNIPER, SUPER, TWO, Kit, kind_of,
                  kit)

# The Void Spirits of Gwynn, as in the customArgs of their prefab npc103: from how many metres she picks one up, and how long it lies there before that
REACH, RIPE = 6.0, 0.5
VOID_SOUL = 1955  # SkillLite/BuffInfo: how many she has. With 6 of them the client leaves the others where they are (SummonedVoidSoulNew.HandlePickUp)


@kit("h102")
class Ikora(Kit):
    """Neutron Rebirth."""
    NOVA, SATELLITES, MINI, REBIRTH = 43, 42, 41, 1947
    BLASTS = {924, 928, 960, 48}  # the effects that are an explosion; 48 is the Mini Nova
    FLIGHT, BURST = 959, 960  # the Supernova on its way, and its end
    SPEED, LASTS, EVERY = 16.0, 5.0, 0.1  # bulletSpeed and HittimingTime of 959; OURS: how often it pulls

    def begin(self):
        self.gave = {}  # ability -> [when a kill gave it energy, how much]
        self.nova = None  # [where the Supernova has begun, its way, when, when it has last pulled]

    def reborn(self, count):
        if self.step:
            self.stack("rebirth", 3600.0, int(self.n("b1_03")), more=count)

    def cast(self, skill, place):
        if skill == self.MINI:
            self.put_up(skill, lambda spot, yaw: self.collapse(spot), 5.0)
        elif skill == self.SATELLITES:
            self.take("mini", None, 99)
        elif skill == self.NOVA and self.talent(1):
            self.put_up(skill, lambda spot, yaw: self.hole(spot) if spot else None, 6.0)

    def flies(self, spell, start, way):
        if spell == self.FLIGHT:
            self.nova = [start, way, self.now, self.now]
            self.every(self.EVERY, self.LASTS, lambda nova=self.nova: self.carry() if self.nova is nova else None)

    def carry(self):
        """The Supernova passes through enemies, hurts them and takes them with it to where it bursts. The client has an area for that (964), which it
        never begins itself."""
        start, way, since, last = self.nova
        if self.session.abilities.began.get(self.BURST, NEVER) >= since:
            self.nova = None
            return
        self.nova[3] = self.now
        place = [a + b * self.SPEED * (self.now - since) for a, b in zip(start, way)]
        place[1] -= scenery.CHEST
        for monster in self.near(place, self.n("s1_01")):
            if self.cooled(("drawn", monster), self.n("s1_05") - 0.05):
                self.strike(monster, self.n("s1_02"), self.NOVA, self.NOVA)
            if enemy := self.movable(monster):  # faster than it flies, so that they stay with it, and on the ground
                x, y, z = enemy.pos
                away = math.hypot(place[0] - x, place[2] - z)
                if (way_to := min(away - GAP, 2 * self.SPEED * (self.now - last))) > 0:
                    self.session.enemies.put(enemy, [x + (place[0] - x) * way_to / away, y, z + (place[2] - z) * way_to / away])

    def hole(self, center):
        """The Singularity where the Nova Bomb has burst."""
        if self.once("hole", self.NOVA):
            def pull():
                self.draw(center, self.n("t1_01"))
                self.blast(center, self.n("t1_01"), self.n("t1_02"), self.NOVA, self.NOVA)
                self.reborn(1)
            self.every(1.0, self.n("t1_03"), pull)
            self.scenery.field("hole", 1058, center, self.n("t1_03"))

    def collapse(self, center):
        """Gravitational Collapse pulls them in where it has burst, and holds them there."""
        if center and self.once("collapse", self.MINI):
            reach = self.n("t4_01" if self.talent(4) else "a1_01")
            self.draw(center, reach)
            for monster in self.near(center, reach):
                self.hold(monster, self.n("a1_07"))
            # Its Debris stays there: a1_03 every a1_05 seconds. The burst itself, which the client reports, is the first of these. The rest is ours to do:
            # the client has the look of it (1145) and never begins it
            self.every(self.n("a1_05"), self.n("a1_04") - self.n("a1_05"),
                       lambda: self.blast(center, self.n("t4_02" if self.talent(4) else "a1_02"), self.n("a1_03"), self.MINI, self.MINI))
            self.scenery.field("debris", 1145, center, self.n("a1_04"))

    def landed(self, monster, skill, spell, base):
        if spell in self.BLASTS and base:
            if spell != 48:  # OURS: its Debris is a continuous effect
                self.reborn(1)
            if self.trait(3) and self.once(("first", skill), skill):
                self.reborn(2)
        if skill == self.MINI:
            self.collapse(self.spot(monster))
        if skill == self.MINI and self.trait(1):
            self.stack("gravity", self.n("t2_01"), who=monster)
        spot = self.spot(monster)
        if skill == self.NOVA and spell == 960 and self.talent(1) and spot:
            self.hole(tuple(spot))
        if skill == self.SATELLITES and spell in self.BLASTS and self.talent(6) and spot and self.many("mini", spell) < self.n("t6_04"):
            self.stack("mini", 10.0, 3, spell)
            center = tuple(spot)

            def mini():
                target = (self.near(center, self.n("b1_04"), most=1) or [None])[0]
                if target:
                    self.blast(self.spot(target), self.n("b1_06"), self.n("a2_02") * self.n("t6_03"), skill, skill)
            self.later(0.8, mini)

    def struck(self, monster, weapon, weak, amount, pellets):
        if self.many("rebirth") and self.cooled("shot", 0.05):  # the pellets of a shot are one hit
            for _ in range(self.take("rebirth", count=2)):
                hit = self.n("b1_07") * (1 + self.steps("", "g1_01", "g1_02", "g1_02", "g1_03"))
                self.blast(self.spot(monster), self.n("b1_06"), hit, self.REBIRTH)
                if self.step >= 4:
                    self.strike(monster, hit * self.n("g1_04"), self.REBIRTH)
                if self.talent(2):
                    self.heal(self.n("t2_04") * self.fight.full["hp"])

    def killed(self, monster, how):
        if self.take("gravity", monster):
            self.traits.shield(self.n("p1_02"), 8.0)
        for skill in (self.SATELLITES, self.MINI):  # Mass Accretion
            self.gave[skill] = [one for one in self.gave.get(skill, []) if self.now - one[0] < self.n("b1_10")]
            more = min(self.n("t5_01" if self.talent(5) else "b1_01"), self.n("b1_02") - sum(one[1] for one in self.gave[skill]))
            if more > 0:
                self.gave[skill].append((self.now, more))
                self.skills.refund(skill, more)


@kit("h103")
class Gwynn(Kit):
    """Void Spirits."""
    VERDICT, DANCE, SOUL, SPIRITS = 220, 219, 218, 221
    WHIRL = 2065  # the effect of Void Dance itself

    def begin(self):
        self.lying = []  # [where one is, until when, its key in scenery.py]
        self.spirits = 0
        self.rounds = 0  # of her sidearm that have hit
        self.fired = 0  # how many Void Spirits this Void Dance has sent
        self.deepened = {}  # enemy -> how much more his Rending Wound does by them
        self.sent = NEVER  # when the client has sent them out by itself
        self.shown = 0  # how many she has, as the client knows

    def spirit(self, spot, count=1):
        if self.skills.form:
            self.pick(count)
            self.back(spot, 1821)
        elif spot:
            for _ in range(count):
                self.spirits += 1
                self.lying.append([tuple(spot), self.now + self.n("b1_04"), ("spirit", self.spirits)])
                self.scenery.local(self.lying[-1][2], "npc103", spot, self.n("b1_04"))

    def back(self, spot, spell=770):
        """A Void Spirit flies to her."""
        if spot:
            self.scenery.spell(spell, spot, self.session.position)

    def pick(self, count):
        for _ in range(count):
            self.gain(1)
            self.drink()
            self.skills.refund(self.DANCE, self.n("b1_08"))

    def drink(self):
        """A Void Spirit heals her, when she gets it and when she sends it. With the third trait half of what is too much is an Overshield."""
        spare = self.heal(self.n("b1_07"))
        if self.trait(3):
            self.traits.shield(spare * self.n("p3_01"), self.n("p2_01"))

    def gather(self, reach, most=99):
        here, old = self.session.position, self.now - RIPE
        taken = [one for one in self.lying if math.dist(one[0], here) <= reach and one[1] - self.n("b1_04") <= old][:most]
        self.lying = [one for one in self.lying if one not in taken]
        for one in taken:
            self.scenery.gone(one[2])
            self.back(one[0])
        self.pick(len(taken))

    def cast(self, skill, place):
        if place == SUPER:
            self.gain(self.n("b1_03"))
        elif place == TWO:
            self.stack("steady", self.n("h5_01" if self.halo(5) else "a2_06"))
            if self.trait(2):
                self.gather(self.n("a1_01"))
        elif place == ONE:
            around = [one for one in self.lying if math.dist(one[0], self.session.position) <= self.n("a1_01")]  # they fly with hers
            self.lying = [one for one in self.lying if one not in around]
            self.fired = int(self.energy) + len(around)
            if self.fired:
                self.later(0.6, lambda: self.launch(around))

    def empowers(self):
        return (self.DANCE,) if self.energy >= self.full() else ()

    def launch(self, around=()):
        """Void Dance sends them to the enemies ahead, and with them those that lie around her."""
        count, self.amounts[self.SPIRITS] = int(self.energy) + len(around), 0.0
        for one in around:
            self.scenery.gone(one[2])
        found = self.near(self.session.position, 30.0)
        for n in range(count):
            self.skills.refund(self.DANCE, self.n("p1_01"))
            self.drink()
            if found:
                self.later(0.15 * n, lambda monster=found[n % len(found)]: self.explode(monster))

    def explode(self, monster):
        amount = self.n("a1_05") * (1 + self.n("t5_01") * self.talent(5))
        if self.spot(monster):
            self.scenery.flash("e103_soul_boom", self.spot(monster))
        for one in self.blast(self.spot(monster), self.n("a1_04"), amount, self.DANCE, self.DANCE):
            self.omen(one)
            if self.halo(1):
                self.wound(one)

    def wound(self, monster):
        """Rending Wound. Each Void Spirit of this Void Dance makes it deeper."""
        self.stack("rending", self.n("h0_01"), who=monster)
        self.deepened[monster] = self.fired * self.n("h1_01") * self.halo(1)

    def wounded_by(self, monster):
        """How much more an enemy with a Rending Wound takes."""
        if not self.many("rending", monster):
            return 0.0
        return self.n("h2_01" if self.halo(2) else "h0_02") + self.deepened.get(monster, 0.0)

    def ability(self, monster, skill, spell):
        return 1 + self.n("h1_02") * self.fired * self.halo(1) if spell == self.WHIRL else 1.0

    def shot(self, monster, weapon, weak):
        """The halo makes that part of Penetrating Shot greater, which is in traits.py."""
        if not (self.halo(4) and self.traits.holds("piercing") and self.many("rending", monster)):
            return 0.0
        return self.steps("g1_03", "g1_04", "g1_05", "g1_05", "g1_06") * self.n("h4_01")

    def omen(self, monster):
        if self.talent(1) and self.skills.form:
            self.stack("omen", self.n("t1_02"), int(self.n("t1_03")), monster)

    def landed(self, monster, skill, spell, base):
        if skill == self.DANCE:
            if base and self.once("danced", skill):
                self.heal(self.n("a1_08"))
            if self.halo():
                self.wound(monster)
        elif self.place(skill) == SUPER:
            if self.many("omen", monster):
                self.stack("omen", self.n("t1_02"), int(self.n("t1_03")), monster, 0)
            if self.many("rending", monster):
                if self.halo(3) and self.cooled("reaped", 0.2):  # OURS: one for a slash, however many it hits
                    self.spirit(self.spot(monster), int(self.n("h3_01")))
                if self.halo(6):
                    self.scenery.spell(1335, self.spot(monster) or self.session.position)
                    self.strike(monster, base * self.n("h6_01"), skill, skill)
        if skill == self.SOUL:
            self.hold(monster, self.n("a2_04"))

    def struck(self, monster, weapon, weak, amount, pellets):
        if not self.trait(1):
            return
        size = prologue.magazine(weapon)[0]
        if kind_of(weapon) == SIDEARM:
            self.rounds += 1
            cheap = self.halo(2) and self.many("rending", monster)
            if self.rounds >= max(1, math.ceil(size * self.n("h2_02" if cheap else "g1_01"))):
                self.rounds = 0
                self.spirit(self.spot(monster))
        elif kind_of(weapon) == SHOTGUN and pellets >= self.n("g1_02") * combat.pellets(weapon) and self.cooled("pellets", 0.2):
            self.spirit(self.spot(monster))
            if self.halo(6) and self.many("rending", monster) and random.random() < self.n("h6_04" if pellets >= combat.pellets(weapon) else "h6_03"):
                self.spirit(self.spot(monster), int(self.n("h6_05")))

    def killed(self, monster, how):
        self.deepened.pop(monster, None)
        ability = self.talent(6) and isinstance(how, int) and self.place(how)
        if ability and self.stack("volley", 0.5, 4) <= 3 or self.cooled("spirit", self.n("b1_05")):
            self.spirit(self.spot(monster))

    def always(self, monster):
        return self.many("omen", monster) * self.n("t1_04") + self.wounded_by(monster)

    @property
    def guard(self):
        return self.n("h5_02" if self.halo(5) else "a2_07") * self.many("steady")

    def tick(self, now):
        self.lying = [one for one in self.lying if one[1] > now]
        if self.lying and (room := math.ceil(self.full(self.SPIRITS) - self.energy)) > 0:  # what there is no room for stays there
            self.gather(REACH, room)
        if (count := int(self.energy)) != self.shown or count and (self.session.avatar_id, VOID_SOUL) not in self.scenery.states:
            self.shown = count
            if count:
                self.scenery.state(VOID_SOUL, 3600.0, count, int(self.full(self.SPIRITS)))
            else:
                self.scenery.stateless(VOID_SOUL)
        super().tick(now)


@kit("h104")
class Tan(Kit):
    """Flare and Phosphorus."""
    SUNSET, SUNRISE, SHIFT, WELL, TURN = 1814, 1813, 1815, 1816, 1877  # the last one: the Well turns from one blessing to the other
    DUSK, DAWN = 1980, 2851  # the two kinds of Flare
    BURN = 1218
    DAWNY, DUSKY = 1199, 1200  # states of the client: the two blessings

    def begin(self):
        self.well = None  # [where it is, until when]
        self.flames = None  # [where the last Sunrise is, how far it reaches, until when]
        self.bright = False  # whether this Sunset is an enhanced one

    def has(self):
        found = []
        if self.flames and self.flames[2] > self.now and math.dist(self.flames[0], self.session.position) <= self.flames[1]:
            found.append(("dawning", None, 1, self.flames[2]))
        if self.blessed:
            found.append(("white" if self.traits.dusk is False else "red", None, 1, self.well[1]))
        return found

    def needs(self, kind):
        return self.full(kind) * (1 - self.n("h2_01") * self.many("cheaper"))

    def empowers(self):
        kind, skill = (self.DAWN, self.SUNRISE) if self.traits.dusk is False else (self.DUSK, self.SUNSET)
        return (skill,) if self.amounts[kind] >= self.needs(kind) else ()

    def flare(self, more):
        dusk = self.traits.dusk is not False
        for skill, active in ((self.DUSK, dusk), (self.DAWN, not dusk)):
            before = self.amounts[skill]
            self.gain(more * (1 if active else self.n("a2_01")), skill)
            if before < self.amounts[skill] == self.full(skill) and self.talent(6):
                self.skills.refund(self.SUNSET if skill == self.DUSK else self.SUNRISE, 1.0)

    def glow(self, seconds):
        self.stack("phosphorus", min(self.n("g1_03"), self.left("phosphorus") + seconds))

    def cast(self, skill, place):
        if skill in (self.SUNSET, self.SUNRISE):
            mine = self.DUSK if skill == self.SUNSET else self.DAWN
            needs = self.needs(mine)
            bright = self.amounts[mine] >= needs
            if bright:
                self.take("cheaper")
                self.amounts[mine] -= needs
                if self.halo() and self.many("phosphorus"):
                    self.stack("dark" if skill == self.SUNSET else "radiant", self.n("h0_03"))
                    if self.halo(2):
                        self.stack("cheaper", 3600.0)
                self.glow(self.n("g1_02"))
            if skill == self.SUNSET:
                self.bright = bright
                if bright and self.talent(2):
                    self.stack("afterglow", 60.0)
            else:
                self.put_up(skill, lambda spot, yaw: self.dawn(spot or tuple(self.session.position), bright))
        elif skill == self.WELL:
            self.well = tuple(self.session.position), self.now + self.n("s1_02")
            self.put_up(skill, self.found, 2.0)
            if self.trait(2):
                self.offer(self.WELL, self.TURN, self.n("s1_02"))
        elif skill == self.TURN and self.well and self.well[1] > self.now:
            self.traits.dusk = self.traits.dusk is False
            if self.halo(5) and self.omniscient:  # the other blessing stays for a while
                self.stack("both", self.n("h5_01"))
            self.light()
            self.later(self.n("p2_01"), lambda: self.skills.refund(self.TURN, 1.0))

    def dawn(self, center, bright):
        """Sunrise, where its orb has come down."""
        radius, lasts = self.n("a1_06" if bright else "a1_05"), self.n("a1_09" if bright else "a1_08")

        def mend(name="a1_07"):
            for one in self.party(radius, center):
                one.session.combat.heal(self.n(name), by=self.session)
        mend("a1_12")
        self.every(1.0, lasts, mend)
        self.flames = center, radius, self.now + lasts
        self.scenery.field("sunrise", 1190 if bright else 2080, center, lasts)

    def found(self, spot, yaw):
        self.well = spot or self.well[0], self.well[1]
        self.light()

    def light(self):
        """How the Well looks, and in it he: red as Dusk, white as Dawn."""
        dawn, left = self.traits.dusk is False, self.well[1] - self.now
        self.scenery.field("well", 1298 if dawn else 1299, self.well[0], left)
        self.scenery.stateless(self.DUSKY if dawn else self.DAWNY)
        self.scenery.state(self.DAWNY if dawn else self.DUSKY, left)

    @property
    def omniscient(self):
        """Dark Phosphorus and Radiant Phosphorus at once: Omniscient Phosphorus."""
        return bool(self.many("dark") and self.many("radiant"))

    @property
    def blessed(self):
        return bool(self.well) and self.well[1] > self.now and math.dist(self.well[0], self.session.position) <= self.n("s1_01")

    def second(self):
        if self.many("phosphorus"):
            self.heal(self.n("g1_07"))
            self.flare(self.n("b1_05"))
        if self.halo(3) and self.omniscient:
            self.skills.hasten(self.n("h3_01"), 1.0, self.WELL)
        if self.well and self.well[1] > self.now:
            for one in self.party(self.n("s1_01"), self.well[0]):
                if self.traits.dusk is False or self.many("both"):
                    one.session.combat.heal(self.n("s1_04"), by=self.session)
                if (self.traits.dusk is not False or self.many("both")) and one is not self.traits:  # for himself it is in always()
                    one.favor("well", 1.2, harm=self.n("s1_03"))
                if self.halo(3) and self.omniscient and one is not self.traits:
                    one.quicken(self.n("h3_02"), self.n("h3_03"), 1.0)
        for (what, monster), (_, until) in list(self.stacks.items()):
            if what == "scorch" and until > self.now:
                self.strike(monster, self.n("a1_04") * (1 + self.n("t4_02") * self.talent(4)), self.SUNSET, self.SUNSET)

    def landed(self, monster, skill, spell, base):
        if spell != self.BURN:
            return
        self.scorch(monster)
        if self.bright and self.halo(6) and self.omniscient:  # Umbral Star, and the enhanced one for somebody alone
            alone = self.traits.many < 2
            self.take("umbral" if alone else "enhanced", monster)
            self.stack("enhanced" if alone else "umbral", self.n("h6_03" if alone else "h6_01"), who=monster)
        if self.bright and self.once("again", skill):
            center = tuple(self.spot(monster))
            amount = self.n("a1_02") * (1 + self.n("t4_01") * self.talent(4))

            def again():
                for one in self.blast(center, self.n("a1_01"), amount, skill, skill):
                    self.scorch(one)
            self.later(1.0, again)

    def scorch(self, monster):
        self.stack("scorch", self.n("a1_03"), who=monster)
        self.corrupt(monster, self.n("a1_03"))

    def struck(self, monster, weapon, weak, amount, pellets):
        kind = kind_of(weapon)
        if kind in (SCOUT, SNIPER) and self.cooled("flare", 0.1):
            scout = kind == SCOUT
            self.flare(self.n("b1_01" if scout else "b1_02") + (self.n("p1_01" if scout else "p1_02") if weak and self.trait(3) else 0.0))
            if weak and self.step >= 4 and self.many("phosphorus"):
                self.glow(self.n("t6_02" if scout else "t6_01"))
            if weak and self.trait(1):
                self.prolong("scorch", self.n("b1_03" if scout else "b1_04"), monster)
        if star := self.n("h6_04") * self.many("enhanced", monster) or self.n("h6_02") * self.many("umbral", monster):
            self.deal(monster, amount * star, self.SUNSET)
        if self.take("afterglow"):
            self.scenery.spell(870, self.spot(monster))
            self.blast(self.spot(monster), self.n("t2_03"), self.n("t2_02"), self.SUNSET, self.SUNSET)

    def killed(self, monster, how):
        if not isinstance(how, int) and self.many("dark") and self.traits.weak:
            self.refill()

    def shot(self, monster, weapon, weak):
        return (self.steps("g1_01", "g1_04", "g1_05", "g1_05", "g1_06") if self.many("phosphorus") else 0.0) + (
            self.n("h4_01" if self.halo(4) else "h0_01") * self.both("h1_01") if weak and self.many("dark") else 0.0)

    def both(self, name):
        return self.n(name) if self.halo(1) and self.omniscient else 1.0

    def always(self, monster):
        return self.n("s1_03") if self.blessed and (self.traits.dusk is not False or self.many("both")) else 0.0

    @property
    def pace(self):
        return self.n("g1_08") * self.many("phosphorus")

    @property
    def guard(self):
        return self.n("h4_02" if self.halo(4) else "h0_02") * self.both("h1_02") * self.many("radiant")


@kit("h105")
class Attal(Kit):
    """Mint's Joy, and Tranquility for Mini Missiles."""
    MISSILE, MEND, SMALL = 1652, 205, 2109
    HITS, HEALS = 12.0, 15.0  # OURS: Tranquility for a hit of Arc Missile and for Mint Mend. No number that we know says it

    def begin(self):
        self.calm = 0.0
        self.loaded = {}  # slot -> how many bullets in the magazine are Mini Missiles

    def quiet(self, more):
        self.calm = min(100.0, self.calm + more * (1 + self.n("t3_04") * self.talent(3)))

    def cast(self, skill, place):
        if place in SIGNATURES:
            self.stack("joy", min(self.n("b1_03"), self.left("joy") + self.n("b1_02")))
            if place == TWO:
                self.quiet(self.HEALS)
                self.friend()
        elif place == SUPER and self.trait(1):  # Song of Peace; what it does for herself is in traits.py
            def sing():
                for one in self.allies(self.n("p1_01")):
                    one.session.combat.heal(self.n("p1_03"), by=self.session)
            self.every(self.n("p1_02"), self.n("p1_04"), sing)

    def friend(self):
        """Mint Mend for somebody else. OURS: it always goes to the nearest one, too, whether she aims at him or not."""
        near = sorted(self.allies(30.0), key=lambda one: math.dist(one.session.position, self.session.position))[:1]
        fuses = self.talent(6) and (self.skills.form or any(one.session.abilities.form for one in near))  # Light Fusion, for herself alone, too
        if fuses:
            self.traits.start("fusion", self.n("t6_02"))
        for one in near:
            one.session.combat.heal(self.n("a2_02"), by=self.session)
            one.favor("joy", self.n("b1_02"), mend=self.n("b1_01"), pace=self.n("b1_04"), by=self.session)
            if fuses:
                one.favor("fusion", self.n("t6_02"), harm=self.n("t6_01"))

    @property
    def pace(self):
        return self.n("b1_04") * self.many("joy")

    def second(self):
        if self.many("joy"):
            self.heal(self.n("b1_01"))
        self.calm = min(100.0, self.calm + self.n("g1_07") * (1 if self.fighting else 1 + self.n("g1_08")))

    def landed(self, monster, skill, spell, base):
        if place := self.place(skill):
            if place == ONE and base:
                self.quiet(self.HITS)
                self.serene(monster)

    def serene(self, monster):
        if self.many("serenity", monster):
            self.hold(monster, self.n("a1_04"))
        self.slow(monster, self.n("a1_05"), self.n("a1_04"))
        self.stack("serenity", self.n("a1_04"), who=monster)

    def reloaded(self, slot):
        if self.step and self.calm >= 100.0:
            self.calm = 0.0
            slots = [slot]
            if self.step >= 4:
                slots = [one for one in self.session.ammo if one in ("kinetic", "energy")] or slots
                self.refill(slots=[one for one in slots if one != slot])
            self.loaded = {**self.loaded, **{one: self.session.ammo[one][2] for one in slots}}

    def struck(self, monster, weapon, weak, amount, pellets):
        slot = self.session.slot
        if self.loaded.get(slot, 0) > 0 and self.cooled("shot", 0.05):
            self.loaded[slot] -= 1
            hit = self.n("g1_01") * (1 + self.steps("", "g1_03", "g1_04", "g1_04", "g1_05"))
            hit *= 1 + self.n("g1_06") * (kind_of(weapon) == LINEAR)
            self.scenery.spell(1939 if self.traits.holds("fusion") else 218, self.session.position, self.spot(monster), monster)
            self.later(0.4, lambda: self.strike(monster, hit, self.SMALL))
            if self.trait(2) and self.stack("small", 10.0, 2, monster) == 2:
                self.take("small", monster, 2)
                self.serene(monster)


class Vision:
    """One of Estela's Illusions. one: what corruption.py knows of it: [until when it is there, its level]."""
    def __init__(self, one, now, key):
        self.one, self.key = one, key
        self.again, self.strong = now + 1.0, now + 3.0  # its next attack and its next Intrusion
        self.spot = None  # where it stands
        self.safe = self.saved = NEVER  # until when nothing hurts it, and until when it cannot be saved once more
        self.slain, self.burning = False, False  # whether enemies have destroyed it, and whether it flies at one of them all the same

    @property
    def level(self):
        return self.one[1]


@kit("h108")
class Estela(Kit):
    """Illusions, Accidents and how Misfortune spreads. Her energy is in corruption.py. What the client shows of them, it shows only if it is told to
    (docs/upgrades.md)."""
    REVERIE, GUIDE, ILLUSION, ACCIDENT = 2374, 2029, 2212, 403
    BLOWS = 2328, 3116, 3116  # what an Illusion of each level does when it attacks
    AIM = 0.6  # its HittimingTime: seconds until the bullet leaves
    GAP = 0.2  # OURS: seconds between the two bullets of an attack
    NEXT, AWAY = 3.0, 12.0  # OURS: metres from whom it appears beside, and from how many on it goes there
    LASER = 1771  # SkillSpell: the beam of Violent Reverie. It is an effect of the player, and the server says where it goes
    MUZZLE, BODY = 2.5, 1.0  # OURS: metres above the ground where it begins and ends
    WILL = 6.0  # metres around the middle of Ahamkara's Will (Radius of SkillSpell 1337 and 1338)
    NEAR = 10.0  # OURS: so near it finds an enemy that does not see her

    def begin(self):
        self.reverie = NEVER  # until when it is there
        self.eye = None  # where it is
        self.gazes, self.ray, self.rays = None, 0, abilities.OURS + 100000  # whom its beam is on; the number of the effect, and of the last one
        self.called, self.aimed = 0, None  # how many Illusions there were; where the next one is to come
        self.strikes = []  # a Vision for each Illusion of corruption.py
        self.spreads = {}  # enemy -> (how often Misfortune was handed on to him, for how long)
        self.fell = {}  # enemy -> how many Accidents he has had
        self.areas = 0  # how many times Ahamkara's Will has been on the ground
        self.resonance, self.longer = 0.0, {}  # stacks; Ahamkara's Will (an enemy, or None: that of the Super) -> by how many seconds it is longer

    def has(self):
        return [("resonance", None, self.resonance, math.inf), *(("misfortune", who, 1, until) for who, until in self.traits.marks.items())]

    def empowers(self):  # as soon as it is an Illusion of the highest level
        return (self.ILLUSION,) if self.skills.corruption.amount >= self.n("a1_04") else ()

    def pictures(self):  # with the level that an Illusion would have
        level = self.skills.corruption.level
        return {self.ILLUSION: f"108a1_{level}"} if level else {}

    def summons(self, monster):
        """How much harder what she has summoned hits. The fifth talent for the Super is in talents.py."""
        more = 1 + self.n("t5_11") * self.talent(5)
        if self.traits.marked(monster):
            more *= 1 + self.n("t4_03" if self.talent(4) else "a2_05")
        return more

    def willed(self, monster):
        return self.halo() and (self.reverie > self.now or self.many("will", monster) > 0)

    def will(self, spot):
        """Ahamkara's Will on the ground, for as long as the client has it there."""
        self.areas += 1
        self.scenery.field(("will", self.areas), 1337, self.floor(spot), self.n("h0_01"))

    def floor(self, spot):
        """What she throws can come to rest at a body, and then a place is over the ground. OURS: as low as the nearest who stands there, if that is less than
        3 metres."""
        x, y, z = spot
        low = min([self.session.position, *(one.pos for one in self.foes())], key=lambda one: math.hypot(one[0] - x, one[2] - z))[1]
        return x, low if 0 < y - low < 3.0 else y, z

    @property
    def strength(self):
        """How much harder what she has summoned hits in Ahamkara's Will."""
        return self.n("h3_01" if self.halo(3) else "h0_04")

    @property
    def wills(self):
        """How many of them hold, for the halo no more than two."""
        there = sum(what == "will" and until > self.now for (what, _), (_, until) in self.stacks.items()) + (self.reverie > self.now)
        return min(2, there) if self.halo(4) else 0

    @property
    def guard(self):
        return self.n("h4_01") * self.wills

    @property
    def pace(self):
        return self.n("h4_02") * self.wills

    def lengthen(self):
        """An Accident at the most stacks of Resonance: each Will is a second longer, by five at most."""
        most = self.n("h6_03")
        for (what, monster), one in self.stacks.items():
            if what == "will" and one[1] > self.now and self.longer.get(monster, 0) < most:
                one[1] += 1.0
                self.longer[monster] = self.longer.get(monster, 0) + 1

    def cast(self, skill, place):
        if place == SUPER:
            self.reverie = self.now + self.n("s1_02")
            self.put_up(skill, self.arrive, 1.5)
        elif skill == self.ILLUSION:
            self.aimed = None
            self.put_up(skill, self.aim, 0.8)

    def aim(self, spot, yaw):
        self.aimed = spot

    # ---- what enemies do to them ----
    def draws_fire(self, key):
        return key == "reverie" or key[0] == "illusion"

    def sheltered(self, spot):
        """Whether a place is in Ahamkara's Will."""
        return any(math.dist(one.spot, spot) <= self.WILL for key, one in self.scenery.all.items() if key == "will" or key[0] == "will")

    def vision(self, key):
        return next((known for known in self.strikes if known.key == key), None)

    def resists(self, key):
        known = self.vision(key)
        if known and known.safe > self.now:
            return 1.0
        return self.n("h1_01") * (self.halo(1) and self.sheltered(self.scenery.all[key].spot))

    def felled(self, key):
        """With the halo an Illusion stays with 1 health, is safe for a moment, recovers, and there is Ahamkara's Will around it. OURS: that the 12 of
        h0_03, which no text names, are the seconds until that can happen to it again."""
        known, sight = self.vision(key), self.scenery.all[key]
        if not known:
            self.reverie = self.skills.corruption.reverie = min(self.reverie, self.now)
            self.scenery.gone("will")
            return False
        if known.slain:
            return known.burning
        if self.halo() and self.now >= known.saved:
            known.safe, known.saved = self.now + self.n("h0_02"), self.now + self.n("h0_03")
            self.scenery.wear(key, 1.0)
            self.every(0.5, self.n("h0_02"), lambda: self.scenery.mend(key, 0.5 / self.n("h0_02")))
            self.will(sight.spot)
            return True
        known.slain, known.one[0] = True, self.now
        known.burning = bool(self.halo(5) and self.talent(2) and self.sheltered(sight.spot))
        return known.burning

    def battle(self, key, monster, amount):
        """The first talent: what one of them does to somebody with Misfortune gives it health."""
        sight = self.scenery.all.get(key)
        if self.talent(1) and sight and sight.most and self.traits.marked(monster):
            self.scenery.mend(key, self.n("t1_02") * amount / sight.most)

    # ---- Violent Reverie ----
    def arrive(self, spot, yaw):
        """It comes where she has aimed."""
        left = self.reverie - self.now
        self.eye = spot or self.before(3.0)
        self.scenery.summon("reverie", "npc108_s", self.eye, left, yaw=yaw)
        if self.halo():
            self.scenery.field("will", 1338, self.floor(self.eye), left)
        self.every(self.n("s1_06"), left, self.beam)

    def visible(self, monster):
        """Whether there is nothing between her and an enemy, as far as we can tell: the client says what each enemy sees."""
        enemy, lead = self.session.enemies.find(monster), self.session.crew.lead
        return bool(enemy) and (math.dist(enemy.pos, self.eye) < self.NEAR or bool(
            getattr(enemy, "eyes", {}).get(None if lead is self.session else self.session, 0) & enemies.IN_SIGHT))

    def beam(self):
        if self.reverie <= self.now:
            return
        found = [one for one in self.near(self.eye, self.n("s1_05")) if self.visible(one)]
        target = self.gazes if self.gazes in found else found[0] if found else None  # OURS: it stays on whom it has begun with
        self.gaze(target)
        for monster in self.near(self.spot(target), self.n("s1_09")) if target else ():
            more = (1 + self.n("t4_03" if self.talent(4) else "a2_05") * self.traits.marked(monster)) * (1 + self.strength * self.willed(monster))
            self.minion(monster, self.n("s1_07") * more, self.REVERIE, self.REVERIE)
            self.battle("reverie", monster, self.n("s1_07"))

    def gaze(self, target):
        """What is seen of it: it turns to him, fires, and there is a beam."""
        if target != self.gazes:
            if bool(target) != bool(self.gazes):
                self.scenery.order("reverie", "Summon.FireEventToGraph", "ToFire" if target else "ToIdle")
            self.scenery.have("reverie", {"targetID": target.decode() if target else ""})
            self.gazes = target
        me = self.session.avatar_id.decode()
        if target and not self.ray:
            self.rays += 2
            self.ray = self.rays
            self.skills.spells[self.ray] = self.LASER
            self.scenery.does((prologue.CMD_EFFECT, {1: self.ray, 3: 0, 11: self.LASER, 2: me, 50: me}))
        if target:
            x, y, z = self.spot(target)
            a, b, c = self.eye
            self.scenery.does((22, {1: self.ray, 67: {"Event": "UpdateLaserDirectionInfo", "Data": {
                84: [[a, b + self.MUZZLE, c], [x, y + self.BODY, z]]}}}))
        elif self.ray:
            self.scenery.does((10, {1: self.ray}))
            self.skills.spells.pop(self.ray, None)
            self.ray = 0

    # ---- Bewitched Illusions ----
    def breathe(self, monster, amount, known):
        self.minion(monster, amount * self.summons(monster) * (1 + self.strength * self.willed(monster)), self.ILLUSION, self.ILLUSION)
        self.battle(known.key, monster, amount)
        if self.cooled("breath", 1.0):
            self.heal(self.n("a1_20"))

    def illusions(self, now):
        there = self.skills.corruption.illusions
        for one in there:
            if not any(known.one is one for known in self.strikes):
                self.called += 1
                self.strikes.append(Vision(one, now, ("illusion", self.called)))
        for known in self.strikes[:]:
            targets = self.near(self.session.position, self.n("a1_24"))
            target = next((m for m in targets if self.traits.marked(m)), targets[0] if targets else None)
            if not any(one is known.one for one in there):
                self.strikes.remove(known)
                if self.talent(2) and target and (known.burning or not known.slain):  # Sacrifice: it flies at him
                    self.scenery.order(known.key, "DisplayOnDestroy", target.decode(), 0.5)
                    self.later(0.6, lambda key=known.key: self.scenery.gone(key))
                    amount = self.n(("t3_03", "t3_04", "t3_05")[known.level - 1]) * (1 + self.strength * self.willed(target))
                    if self.halo(5):
                        self.skills.refund(self.REVERIE, (0.01, 0.02, self.n("h5_01"))[known.level - 1])  # the first two are only in the text
                    for monster in self.near(self.spot(target), self.n("t3_06")):
                        self.minion(monster, amount * self.summons(monster), self.ILLUSION, self.ILLUSION)
                else:
                    self.scenery.gone(known.key)
                continue
            if known.one[0] - now > 0.3 and self.ILLUSION not in self.waits:  # until then the client may still say where it is to be
                self.stand(known)
            if target and now >= known.again:
                if known.spot and math.dist(known.spot, self.spot(target)) > self.AWAY:
                    self.blink(known, self.spot(target))
                    known.again = now + 0.5
                else:
                    self.attack(known, target, now)

    def attack(self, known, target, now):
        pause, breaths = (("a1_10", "a1_11"), ("a1_12", "a1_13"), ("a1_14", "a1_15"))[known.level - 1]
        known.again = now + self.n(pause) / (1 + self.n("h0_05") * self.willed(target))
        amounts = [self.n("a1_09")] * int(self.n(breaths))
        if known.level == 3 and now >= known.strong:  # Intrusion
            known.strong = now + self.n("a1_16")
            amounts.append(self.n("a1_18"))
        self.scenery.moves(known.key, self.BLOWS[known.level - 1], target.decode(), self.later)
        for n, amount in enumerate(amounts):
            self.later(self.AIM + n * self.GAP, lambda amount=amount: self.bullet(known, target, amount))

    def bullet(self, known, target, amount):
        self.called += 1
        self.scenery.order(known.key, "AttackAccess", target.decode(), f"{self.session.avatar_id.decode()}_{self.called}")
        self.breathe(target, amount, known)

    def stand(self, known):
        """It comes where she has aimed, or beside her. OURS: it stays there until it goes for somebody, or until she is too far away."""
        shown = self.scenery.all.get(known.key)
        aside = math.pi / 3 * (1 if known.key[1] % 2 else -1) + self.session.yaw
        x, y, z = self.session.position
        beside = x + self.NEXT * math.sin(aside), y, z + self.NEXT * math.cos(aside)
        if not shown:
            known.spot, self.aimed = known.spot or self.aimed or beside, None
            self.scenery.summon(known.key, ("npc108", "npc108_2", "npc108_3")[known.level - 1], known.spot, max(0.1, known.one[0] - self.now),
                                known.level, self.session.yaw)
        elif math.dist(known.spot, self.session.position) > self.n("a1_24"):
            self.blink(known, None, beside)

    def blink(self, known, whom, spot=None):
        """It is beside somebody at once: on the side from which it comes."""
        if not spot:
            x, y, z = whom
            a, _, c = known.spot
            far = math.hypot(a - x, c - z) or 1.0
            spot = x + self.NEXT * (a - x) / far, y, z + self.NEXT * (c - z) / far
        if known.key in self.scenery.all:
            self.scenery.order(known.key, "DisplayOnFlash", [list(known.spot), list(spot)])
            self.scenery.all[known.key].spot = tuple(spot)
        known.spot = tuple(spot)

    def landed(self, monster, skill, spell, base):
        if skill == self.GUIDE and base:
            self.spreads.pop(monster, None)
            self.stack("will", self.n("h0_01"), who=monster)
            self.longer.pop(monster, None)
            spot = self.spot(monster)
            if self.halo() and spot and self.once("will", skill):
                self.will(spot)
            if self.trait(3):  # their Blink
                for known in self.strikes:
                    if known.spot and self.spot(monster):
                        self.blink(known, self.spot(monster))
                    for _ in range(int(self.n("t4_02"))):
                        self.breathe(monster, self.n("a1_09"), known)

    def struck(self, monster, weapon, weak, amount, pellets):
        if self.halo(6) and self.willed(monster):
            self.resonance = min(40.0, self.resonance + 1)  # so many, by the text
        if not self.step or not self.traits.marked(monster):
            return
        had = self.fell.get(monster, 0)
        needs = max(self.n("g1_15"), self.n("g1_07") - had) if self.step >= 4 else self.n("g1_07")
        if self.stack("hits", 3600.0, 99, monster) >= needs:
            self.take("hits", monster, 99)
            self.fell[monster] = had + 1
            more = self.steps("", "g1_12", "g1_13", "g1_13", "g1_14") + self.resonance * self.n("h6_01")
            self.strike(monster, self.n("g1_05") * (1 + more), self.ACCIDENT)
            if self.resonance >= 40:
                self.lengthen()
            self.skills.corruption.gain(self.n("t4_11" if self.talent(6) else "g1_06"))

    def killed(self, monster, how):
        marked, accidents = self.traits.was_marked, self.fell.pop(monster, 0)
        times, seconds = self.spreads.pop(monster, (0, self.n("a2_04")))
        self.take("hits", monster, 99)
        if marked and accidents:
            self.skills.corruption.gain(self.n("g1_04") * accidents)
        if marked and self.trait(1) and times < self.n("g1_02"):
            for other in self.near(self.spot(monster), self.n("p1_01"), (monster,), 1):
                seconds = max(self.n("p1_04"), seconds - self.n("p1_03"))
                self.spreads[other] = times + 1, seconds
                self.traits.marks[other] = max(self.traits.marks.get(other, NEVER), self.now + seconds)
                self.skills.corruption.gain(self.n("a2_07"))
                self.scenery.flash("e108a2_boom", self.spot(other))
                self.strike(other, self.n("p1_02"), self.GUIDE, self.GUIDE)

    def tick(self, now):
        if self.trait(2) and self.reverie > now:  # its countdown stands still
            passed = min(0.5, now - getattr(self, "before_now", now))
            self.traits.marks = {monster: until + passed * (until > now) for monster, until in self.traits.marks.items()}
        self.before_now = now
        for monster, until in self.traits.marks.items():  # who has Misfortune is Corrupt
            self.corrupt(monster, until - now)
        if self.resonance and not self.fighting:  # so many less in a second
            self.resonance = max(0.0, self.resonance - self.n("h6_02") * 0.1)
        self.illusions(now)
        super().tick(now)
        if now >= self.reverie and (self.gazes or self.ray):
            self.gaze(None)


@kit("h109")
class Rossi(Kit):
    """Ionic Protection, and Weave for Ionic Cascade."""
    CAGE, THREADS, GATE, IONIC, CASCADE = 2620, 2621, 2622, 2619, 2723
    POINT = 10.0  # the slot counts 90 for his 9 points
    FAR, SPEED = 40.0, 20.0  # OURS: how many metres the Photoelectric Gate goes, and how many in a second

    def begin(self):
        self.turned = NEVER  # when it has become an Overshield last
        self.cage = None  # [where it is, until when]
        self.gate = None  # since when it is there, and where it looks

    @property
    def points(self):
        return self.energy / self.POINT

    def cast(self, skill, place):
        if skill == self.GATE:
            self.gate = [self.now, self.session.yaw]

            def show(spot, yaw):
                if self.gate:
                    self.gate[1] = yaw
                    seconds = self.n("s1_02") + self.FAR / self.SPEED + 1.0  # with those of its way
                    self.barrier("gate", 63, spot or self.before(1.0), seconds, self.n("s1_01"), "e109s1_shieldend", yaw)
            self.put_up(skill, show)
            self.repeat(skill, self.advance)
            self.later(self.n("s1_02"), lambda gate=self.gate: self.advance() if self.gate is gate else None)
        elif skill == self.CAGE:
            self.put_up(skill, lambda spot, yaw: self.lock_up(spot) if spot else None, 5.0)
        elif skill == self.THREADS:
            if self.talent(1) and self.cage and self.cage[1] > self.now:  # OURS: that one always goes through the cage
                center = self.cage[0]
                self.later(0.4, lambda: self.scenery.spell(471, center))
                self.later(0.4, lambda: self.blast(center, self.n("t1_02"), self.n("t1_01"), self.CAGE, self.CAGE))
            if self.talent(2):  # once he has got his own
                self.later(0.6, self.share_out)

    def lock_up(self, spot):
        """The Arc Cage, where the orb has burst."""
        if self.once("cage", self.CAGE):
            self.cage = spot, self.now + self.n("a1_05")
            self.draw(spot, self.n("a1_01"))
            self.barrier("cage", 65, spot, self.n("a1_05"), self.n("a1_04") * (1 + self.n("t5_01") * self.talent(5)), "e109a1_end")

    def share_out(self):
        for one in self.allies(self.n("t2_02")):
            if over := self.session.overshield.now * self.n("t2_01"):
                one.shield(over, self.n("t2_03"))

    def advance(self):
        """The Photoelectric Gate goes off to where it looks, and hurts whom it reaches: the more the longer it has stood."""
        shown = self.scenery.all.get("gate")
        if self.gate is None or shown is None:  # they have shot it to pieces
            return
        (since, yaw), self.gate = self.gate, None
        self.settle(self.GATE)
        (x, y, z), begins, better = shown.spot, self.now, 1 + self.n("t4_01") * self.talent(4)
        amount = self.n("s1_05") * (1 + self.n("s1_07") * min(1.0, (begins - since) / self.n("s1_08"))) * better
        speed, reached = self.SPEED * better, set()

        def fly():
            way = min(self.FAR, (self.now - begins) * speed)
            if self.scenery.all.get("gate") is not shown:
                return
            self.scenery.move("gate", (x + way * math.sin(yaw), y, z + way * math.cos(yaw)), yaw, speed)
            for monster, _ in self.along((x, y, z), yaw, way, self.n("s1_04") / 2):
                if monster not in reached:
                    reached.add(monster)
                    self.strike(monster, amount, self.GATE, self.GATE)
                    self.hold(monster, self.n("s1_06"))
            if way >= self.FAR:
                self.scenery.gone("gate")
        self.every(0.1, self.FAR / speed + 0.2, fly)

    def landed(self, monster, skill, spell, base):
        if self.place(skill):
            self.gain(self.POINT)
            if self.spot(monster) and self.cooled("flies", 0.2):  # the energy that he gets
                self.scenery.spell(376, self.spot(monster), self.session.position)
        if skill == self.CAGE:
            if self.spot(monster):
                self.lock_up(tuple(self.spot(monster)))
            self.session.feats.confine(monster)
            self.hold(monster, self.n("a1_02"))

    def convert(self):
        amount = round(self.points) * self.n("b1_02") * (1 + self.n("t3_01") * self.talent(3))
        self.amounts[self.IONIC], self.turned = 0.0, self.now
        self.traits.shield(amount, self.n("b1_03"))
        if self.step:
            self.stack("weave", math.inf, 3)

    def struck(self, monster, weapon, weak, amount, pellets):
        if self.step >= 4 and kind_of(weapon) == CROSSBOW and self.energy and self.cooled("bolt", self.n("g1_06")):
            self.convert()
        if self.take("weave"):
            self.scenery.spell(494, self.spot(monster))
            self.blast(self.spot(monster), self.n("g1_01"), self.n("g1_02") * (1 + self.steps("", "g1_03", "g1_04", "g1_04", "g1_05")), self.CASCADE)

    def blocked(self, key, enemy, damage, skill, session):
        if key == "gate" and self.trait(2) and self.cooled("gate", 1.0):
            self.gain(self.POINT)
        if self.scenery.all[key].life <= 0:
            setattr(self, key, None)
            if key == "gate":
                self.settle(self.GATE)

    def tick(self, now):
        if self.energy and now - self.turned >= self.n("b1_01"):
            self.convert()
        super().tick(now)


@kit("h115")
class Hidden(Kit):
    """Annihilating Light and Volatile Energy."""
    STARS, PROJECTION, TRAVERSAL, SPILLED, LIGHT = 1416, 1414, 1415, 1400, 1399
    PIERCES, DETONATES, COLLAPSES, FALLS = 754, 950, 944, 804

    def begin(self):
        self.prisms, self.made = [], 0  # [where, until when, its key in scenery.py]; how many there were
        self.empowered = False
        self.stored = 0.0  # Light Shattered
        self.stronger = set()  # the abilities for which this use was paid with Annihilating Light
        self.reached = 0  # enemies and prisms of this Stellar Projection
        self.turned = set()  # (effect, enemy): whom this one has hit already. The sixth talent lets it turn once more
        self.holes = 0
        self.spell = None  # the effect that hits now

    def has(self):
        return [("ready", None, 1, math.inf)] if self.empowered else ()

    def empowers(self):
        paid = self.annihilates and self.energy >= self.n("b1_12")
        return (self.PROJECTION, self.TRAVERSAL) if paid else (self.TRAVERSAL,) if self.empowered else ()

    def pictures(self):  # OURS: that of Void Annihilation, which the ability brings then. The client has no other one for it
        return {self.TRAVERSAL: "115b1"} if self.empowered else {}

    @property
    def annihilates(self):
        return self.many("annihilation") > 0

    def light(self, more):
        """More Annihilating Light."""
        before = self.energy
        spare = self.gain(more * (1 + self.n("b1_08") * self.annihilates))
        if self.trait(3):
            self.stored = min(self.n("p3_01"), self.stored + spare)
        if before < self.energy >= self.n("b1_05"):
            self.empowered = True
            self.skills.refund(self.TRAVERSAL, 1.0)

    def cast(self, skill, place):
        if place in SIGNATURES:
            self.stronger.discard(place)
            if self.annihilates and self.energy >= self.n("b1_12"):
                self.gain(-self.n("b1_13"))
                self.stronger.add(place)
                self.later(0.05, lambda: self.skills.refund(skill, 1.0))  # it is paid with Annihilating Light instead
        if place == ONE:
            self.reached = 0
            self.turned.clear()
        elif place == TWO:
            self.refill(self.n("a2_06"), over=self.n("a2_07"))
            self.holes += int(self.n("a2_08"))
            self.light(self.stored)
            self.stored = 0.0
            if self.empowered:
                self.empowered = False
                if self.trait(3):  # OURS: a use is worth as much Light Shattered as it costs then, and he keeps it for the time after that
                    uses = sum(self.skills.energy(abilities.info(one)["FireType"]) / 100.0 for one in (self.PROJECTION, self.TRAVERSAL))
                    self.stored = min(self.n("p3_01"), self.stored + uses * self.n("b1_13"))
                self.stack("annihilation", self.n("b1_06"))
                self.later(self.n("b1_06") + 0.05, self.calms)

    def calms(self):
        if not self.annihilates:
            self.amounts[self.LIGHT] = min(self.energy, self.n("b1_09"))
            for one, uses in ((self.PROJECTION, "b1_10"), (self.TRAVERSAL, "b1_11")):
                self.skills.recharge(one, self.n(uses) * 100.0)

    def ability(self, monster, skill, spell):
        self.spell = spell
        more = 1 + self.n("b1_14") * (self.place(skill) in self.stronger)
        if spell == self.DETONATES:
            more *= 1 + min(self.n("a1_10"), self.reached * self.n("a1_09"))
        return more * (self.n("t6_02") if (spell, monster) in self.turned else 1.0)

    def always(self, monster):
        return self.many("suppressed", monster) * (self.n("s1_11") + self.n("t5_02") * self.talent(5))

    def volatile(self, monster, more=1):
        self.stack("volatile", self.n("g1_01"), 2 if self.talent(1) else 1, monster, more)

    def burst(self, monster, spot, stacks, more=0.0):
        """A Volatile Blast."""
        amount = self.n("g1_03" if stacks < 2 else "g1_10") * (1 + self.n("t4_01") * self.talent(4)) * (1 + more)
        self.blast(spot, self.n("g1_02"), amount, self.SPILLED)
        self.light(self.n("b1_04"))

    def detonate(self, monster, skill, spot):
        """What Stellar Projection leaves in an enemy goes off. The client knows the explosion, but never begins it. Each enemy is hit by one of them."""
        center = self.spot(monster) or spot
        self.scenery.spell(self.DETONATES, center)
        for one in self.near(center, self.n("a1_11")):
            if self.cooled(("detonated", one), 0.8):
                self.deal(one, self.n("a1_06") * self.fight.skilled(self.place(skill)) * self.traits.skill(one, skill, self.DETONATES), skill)
                self.traits.landed(one, skill, self.n("a1_06"), self.DETONATES)

    def landed(self, monster, skill, spell, base):
        spot = self.spot(monster)
        if spell in (self.PIERCES, self.DETONATES):
            self.turned.add((spell, monster))
        if spell == self.PIERCES and spot:
            near = [one for one in self.prisms if math.dist(one[0], spot) <= self.n("g1_02")]
            self.prisms = [one for one in self.prisms if one not in near]
            self.scenery.only("prism", [one[2] for one in self.prisms])
            self.reached += 1 + len(near)
            self.later(self.n("a1_05"), lambda: self.detonate(monster, skill, spot))
            if self.talent(1):
                self.volatile(monster, int(self.n("t1_02")))
            if self.talent(2):
                self.stack("chain", self.n("t2_01"), who=monster)
        elif spell == self.DETONATES:  # it sets off the Volatile Energy that he has
            if (stacks := self.take("volatile", monster, 9)) and spot:
                self.burst(monster, spot, stacks, self.n("a1_14"))
        elif spell == self.COLLAPSES:
            self.volatile(monster)
            seconds, wide = self.n("a2_12"), self.trait(1) and self.many("holes")
            if wide:
                seconds *= 1 + self.n("p1_03")
                if self.stack("fed", 3.0, 99) * self.n("p1_05") <= self.n("p1_06") + 1e-6:
                    for one in (self.PROJECTION, self.TRAVERSAL):
                        self.skills.refund(one, self.n("p1_05"))
            if self.cooled(("collapse", monster), self.n("a2_13")):
                self.hold(monster, seconds)
            if spot and self.once("small hole", skill):
                self.draw(spot, self.n("a2_10") + self.n("p1_02") * bool(wide))
        elif spell == self.FALLS:
            self.volatile(monster)
        if self.place(skill) == SUPER:
            self.stack("suppressed", self.n("s1_12"), who=monster)
            self.hold(monster, self.n("s1_12"))

    def struck(self, monster, weapon, weak, amount, pellets):
        kind = kind_of(weapon)
        if self.holes:
            if self.holes > self.n("p1_01"):
                self.stack("holes", 2.0)
            self.holes = 0
        if kind not in (LIGHT_GRENADES, ROCKETS):
            return
        if self.cooled("shot", 0.05):
            self.light(self.n("b1_01" if kind == LIGHT_GRENADES else "b1_02") + min(self.n("b1_03"), self.traits.many))
            if self.step and self.many("volatile", monster):
                more = self.steps("", "g1_06", "g1_07", "g1_07", "g1_09") + self.n("g1_08") * (self.step >= 4)
                self.strike(monster, self.n("g1_13" if kind == LIGHT_GRENADES else "g1_14") * (1 + more), self.SPILLED)
                if self.step >= 4:
                    self.burst(monster, self.spot(monster), 1)

    def killed(self, monster, how):
        stacks, spot = self.take("volatile", monster, 9), self.spot(monster)
        if stacks and spot:
            self.made += 1
            self.prisms = [*self.prisms, [tuple(spot), self.now + self.n("g1_05"), ("prism", self.made)]][-20:]
            self.scenery.local(self.prisms[-1][2], "npc115", spot, self.n("g1_05"))
            self.burst(monster, spot, stacks, self.n("a1_14") * (how == self.PROJECTION and self.spell == self.DETONATES))

    def dealt(self, monster, amount, how):
        if self.many("chain", monster) and not self.deep:  # what goes to the others does not go any farther
            for other in [who for (what, who) in list(self.stacks) if what == "chain" and who != monster and self.many(what, who)]:
                self.deal(other, amount * self.n("t2_02"), self.PROJECTION)

    def tick(self, now):
        self.prisms = [one for one in self.prisms if one[1] > now]
        super().tick(now)
