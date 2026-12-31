"""The kits (kits.py) of Ikora, Gwynn, Tan-2, Attal, Estela, Rossi-11 and Ikora the Hidden."""
import math

import abilities
import combat
import enemies
import prologue
from kits import (CROSSBOW, LIGHT_GRENADES, LINEAR, NEVER, ONE, ROCKETS, SCOUT, SHOTGUN, SIDEARM, SIGNATURES, SNIPER, SUPER, TWO, Kit, kind_of,
                  kit)

# The Void Spirits of Gwynn, as in the customArgs of their prefab npc103: from how many metres she picks one up, and how long it lies there before that
REACH, RIPE = 6.0, 0.5
VOID_SOUL = 1955  # SkillLite/BuffInfo: how many she has. With 6 of them the client leaves the others where they are (SummonedVoidSoulNew.HandlePickUp)


@kit("h102")
class Ikora(Kit):
    """Neutron Rebirth."""
    NOVA, SATELLITES, MINI, REBIRTH = 43, 42, 41, 1947
    BLASTS = {924, 928, 960, 48}  # the effects that are an explosion; 48 is the Mini Nova

    def begin(self):
        self.gave = {}  # ability -> [when a kill gave it energy, how much]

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

    def hole(self, center):
        """The Singularity where the Nova Bomb has burst."""
        if self.once("hole", self.NOVA):
            def pull():
                self.draw(center, self.n("t1_01"))
                self.blast(center, self.n("t1_01"), self.leveled("t1_02"), self.NOVA, self.NOVA)
                self.reborn(1)
            self.every(1.0, self.n("t1_03"), pull)
            self.scenery.effect("hole", "e102s1_mf", center, self.n("t1_03"))

    def collapse(self, center):
        """Gravitational Collapse pulls them in where it has burst, and holds them there."""
        if center and self.once("collapse", self.MINI):
            self.draw(center, self.n("a1_01"))
            for monster in self.near(center, self.n("a1_01")):
                self.hold(monster, self.n("a1_07"))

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
                    self.blast(self.spot(target), self.n("b1_06"), self.leveled("a2_02") * self.n("t6_03"), skill, skill)
            self.later(0.8, mini)

    def struck(self, monster, weapon, weak, amount, pellets):
        if self.many("rebirth") and self.cooled("shot", 0.05):  # the pellets of a shot are one hit
            for _ in range(self.take("rebirth", count=2)):
                hit = self.leveled("b1_07") * (1 + self.steps("", "g1_01", "g1_02", "g1_02", "g1_03"))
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

    def begin(self):
        self.lying = []  # [where one is, until when, its key in scenery.py]
        self.spirits = 0
        self.rounds = 0  # of her sidearm that have hit
        self.sent = NEVER  # when the client has sent them out by itself
        self.shown = 0  # how many she has, as the client knows

    def spirit(self, spot, count=1):
        if self.skills.form:
            self.pick(count)
        elif spot:
            for _ in range(count):
                self.spirits += 1
                self.lying.append([tuple(spot), self.now + self.n("b1_04"), ("spirit", self.spirits)])
                self.scenery.local(self.lying[-1][2], "npc103", spot, self.n("b1_04"))

    def pick(self, count):
        for _ in range(count):
            self.gain(1)
            spare = self.heal(self.n("b1_07"))
            self.skills.refund(self.DANCE, self.n("b1_08"))
            if self.trait(3):
                self.traits.shield(spare * self.n("p3_01"), self.n("p2_01"))

    def gather(self, reach, most=99):
        here, old = self.session.position, self.now - RIPE
        taken = [one for one in self.lying if math.dist(one[0], here) <= reach and one[1] - self.n("b1_04") <= old][:most]
        self.lying = [one for one in self.lying if one not in taken]
        for one in taken:
            self.scenery.gone(one[2])
        self.pick(len(taken))

    def cast(self, skill, place):
        if place == SUPER:
            self.gain(self.n("b1_03"))
        elif place == TWO:
            self.stack("steady", self.n("a2_06"))
            if self.trait(2):
                self.gather(self.n("a1_01"))
        elif place == ONE and self.energy:
            self.later(0.6, self.launch)

    def launch(self):
        """Void Dance sends them to the enemies ahead."""
        count, self.amounts[self.SPIRITS] = int(self.energy), 0.0
        found = self.near(self.session.position, 30.0)
        for n in range(count):
            self.skills.refund(self.DANCE, self.n("p1_01"))
            self.heal(self.n("b1_07"))
            if found:
                self.later(0.15 * n, lambda monster=found[n % len(found)]: self.explode(monster))

    def explode(self, monster):
        amount = self.leveled("a1_05") * (1 + self.n("t5_01") * self.talent(5))
        if self.spot(monster):
            self.scenery.flash("e103_soul_boom", self.spot(monster))
        for one in self.blast(self.spot(monster), self.n("a1_04"), amount, self.DANCE, self.DANCE):
            self.omen(one)

    def omen(self, monster):
        if self.talent(1) and self.skills.form:
            self.stack("omen", self.n("t1_02"), int(self.n("t1_03")), monster)

    def landed(self, monster, skill, spell, base):
        if skill == self.DANCE:
            if self.halo():
                self.stack("rending", self.n("h0_01"), who=monster)
        elif self.place(skill) == SUPER and self.many("omen", monster):
            self.stack("omen", self.n("t1_02"), int(self.n("t1_03")), monster, 0)
        if skill == self.SOUL:
            self.hold(monster, self.n("a2_04"))

    def struck(self, monster, weapon, weak, amount, pellets):
        if not self.trait(1):
            return
        size = prologue.magazine(weapon)[0]
        if kind_of(weapon) == SIDEARM:
            self.rounds += 1
            if self.rounds >= max(1, math.ceil(size * self.n("g1_01"))):
                self.rounds = 0
                self.spirit(self.spot(monster))
        elif kind_of(weapon) == SHOTGUN and pellets >= self.n("g1_02") * combat.pellets(weapon) and self.cooled("pellets", 0.2):
            self.spirit(self.spot(monster))

    def killed(self, monster, how):
        ability = self.talent(6) and isinstance(how, int) and self.place(how)
        if ability and self.stack("volley", 0.5, 4) <= 3 or self.cooled("spirit", self.n("b1_05")):
            self.spirit(self.spot(monster))

    def always(self, monster):
        return self.many("omen", monster) * self.n("t1_04") + self.n("h0_02") * (self.many("rending", monster) > 0)

    @property
    def guard(self):
        return self.n("a2_07") * self.many("steady")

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
        self.bright = False  # whether this Sunset is an enhanced one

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
            bright = self.amounts[mine] >= self.full(mine)
            if bright:
                if self.halo() and self.many("phosphorus"):
                    self.stack("dark" if skill == self.SUNSET else "radiant", self.n("h0_03"))
                self.amounts[mine] = 0.0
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
            self.light()
            self.later(self.n("p2_01"), lambda: self.skills.refund(self.TURN, 1.0))

    def dawn(self, center, bright):
        """Sunrise, where its orb has come down."""
        radius, lasts = self.n("a1_06" if bright else "a1_05"), self.n("a1_09" if bright else "a1_08")

        def mend(name="a1_07"):
            for one in self.party(radius, center):
                one.session.combat.heal(self.leveled(name), by=self.session)
        mend("a1_12")
        self.every(1.0, lasts, mend)
        self.scenery.effect("sunrise", "e104a1_boom_w02", center, lasts, radius / self.n("a1_05"))

    def found(self, spot, yaw):
        self.well = spot or self.well[0], self.well[1]
        self.light()

    def light(self):
        """How the Well looks, and in it he: red as Dusk, white as Dawn."""
        dawn, left = self.traits.dusk is False, self.well[1] - self.now
        self.scenery.effect("well", "e104s1_loop_w" if dawn else "e104s1_loop_r", self.well[0], left)
        self.scenery.stateless(self.DUSKY if dawn else self.DAWNY)
        self.scenery.state(self.DAWNY if dawn else self.DUSKY, left)

    @property
    def blessed(self):
        return bool(self.well) and self.well[1] > self.now and math.dist(self.well[0], self.session.position) <= self.n("s1_01")

    def second(self):
        if self.many("phosphorus"):
            self.heal(self.n("g1_07"))
            self.flare(self.n("b1_05"))
        if self.well and self.well[1] > self.now:
            for one in self.party(self.n("s1_01"), self.well[0]):
                if self.traits.dusk is False:
                    one.session.combat.heal(self.n("s1_04"), by=self.session)
                elif one is not self.traits:  # for himself it is in always()
                    one.favor("well", 1.2, harm=self.n("s1_03"))
        for (what, monster), (_, until) in list(self.stacks.items()):
            if what == "scorch" and until > self.now:
                self.strike(monster, self.leveled("a1_04") * (1 + self.n("t4_02") * self.talent(4)), self.SUNSET, self.SUNSET)

    def landed(self, monster, skill, spell, base):
        if spell != self.BURN:
            return
        self.stack("scorch", self.n("a1_03"), who=monster)
        if self.bright and self.once("again", skill):
            center = tuple(self.spot(monster))
            amount = self.leveled("a1_02") * (1 + self.n("t4_01") * self.talent(4))
            self.later(1.0, lambda: self.blast(center, self.n("a1_01"), amount, skill, skill))

    def struck(self, monster, weapon, weak, amount, pellets):
        kind = kind_of(weapon)
        if kind in (SCOUT, SNIPER) and self.cooled("flare", 0.1):
            scout = kind == SCOUT
            self.flare(self.n("b1_01" if scout else "b1_02") + (self.n("p1_01" if scout else "p1_02") if weak and self.trait(3) else 0.0))
            if weak and self.step >= 4 and self.many("phosphorus"):
                self.glow(self.n("t6_02" if scout else "t6_01"))
            if weak and self.trait(1):
                self.prolong("scorch", self.n("b1_03" if scout else "b1_04"), monster)
        if self.take("afterglow"):
            self.blast(self.spot(monster), self.n("t2_03"), self.leveled("t2_02"), self.SUNSET, self.SUNSET)

    def killed(self, monster, how):
        if not isinstance(how, int) and self.many("dark") and self.traits.weak:
            self.refill()

    def shot(self, monster, weapon, weak):
        return (self.steps("g1_01", "g1_04", "g1_05", "g1_05", "g1_06") if self.many("phosphorus") else 0.0) + (
            self.n("h0_01") if weak and self.many("dark") else 0.0)

    def always(self, monster):
        return self.n("s1_03") if self.blessed and self.traits.dusk is not False else 0.0

    @property
    def pace(self):
        return self.n("g1_08") * self.many("phosphorus")

    @property
    def guard(self):
        return self.n("h0_02") * self.many("radiant")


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
        for one in sorted(self.allies(30.0), key=lambda one: math.dist(one.session.position, self.session.position))[:1]:
            one.session.combat.heal(self.leveled("a2_02"), by=self.session)
            one.favor("joy", self.n("b1_02"), mend=self.n("b1_01"), pace=self.n("b1_04"), by=self.session)
            if self.talent(6) and (self.skills.form or one.session.abilities.form):  # Light Fusion
                self.traits.start("fusion", self.n("t6_02"))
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
            hit = self.leveled("g1_01") * (1 + self.steps("", "g1_03", "g1_04", "g1_04", "g1_05"))
            hit *= 1 + self.n("g1_06") * (kind_of(weapon) == LINEAR)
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

    @property
    def level(self):
        return self.one[1]


@kit("h108")
class Estela(Kit):
    """Illusions, Accidents and how Misfortune spreads. Her energy is in corruption.py. What the client shows of them, it shows only if it is told to
    (docs/upgrades.md)."""
    REVERIE, GUIDE, ILLUSION, ACCIDENT = 2374, 2029, 2212, 403
    MISFORTUNE = 164  # SkillLite/BuffInfo: how an enemy looks that has it
    BLOWS = 2328, 3116, 3116  # what an Illusion of each level does when it attacks
    AIM = 0.6  # its HittimingTime: seconds until the bullet leaves
    GAP = 0.2  # OURS: seconds between the two bullets of an attack
    NEXT, AWAY = 3.0, 12.0  # OURS: metres from whom it appears beside, and from how many on it goes there
    LASER = 1771  # SkillSpell: the beam of Violent Reverie. It is an effect of the player, and the server says where it goes
    MUZZLE, BODY = 2.5, 1.0  # OURS: metres above the ground where it begins and ends
    NEAR = 10.0  # OURS: so near it finds an enemy that does not see her

    def begin(self):
        self.reverie = NEVER  # until when it is there
        self.eye = None  # where it is
        self.gazes, self.ray, self.rays = None, 0, abilities.OURS + 100000  # whom its beam is on; the number of the effect, and of the last one
        self.called, self.aimed = 0, None  # how many Illusions there were; where the next one is to come
        self.strikes = []  # a Vision for each Illusion of corruption.py
        self.spreads = {}  # enemy -> (how often Misfortune was handed on to him, for how long)
        self.fell = {}  # enemy -> how many Accidents he has had

    def summons(self, monster):
        """How much harder what she has summoned hits. The fifth talent for the Super is in talents.py."""
        more = 1 + self.n("t5_11") * self.talent(5)
        if self.traits.marked(monster):
            more *= 1 + self.n("t4_03" if self.talent(4) else "a2_05")
        return more

    def willed(self, monster):
        return self.halo() and (self.reverie > self.now or self.many("will", monster) > 0)

    def cast(self, skill, place):
        if place == SUPER:
            self.reverie = self.now + self.n("s1_02")
            self.put_up(skill, self.arrive, 1.5)
        elif skill == self.ILLUSION:
            self.aimed = None
            self.put_up(skill, self.aim, 0.8)

    def aim(self, spot, yaw):
        self.aimed = spot

    # ---- Violent Reverie ----
    def arrive(self, spot, yaw):
        """It comes where she has aimed."""
        left = self.reverie - self.now
        self.eye = spot or self.before(3.0)
        self.scenery.summon("reverie", "npc108_s", self.eye, left, yaw=yaw)
        self.every(self.n("s1_06"), left, self.beam)

    def visible(self, monster):
        """Whether there is nothing between her and an enemy, as far as we can tell: the client says what each enemy sees."""
        enemy, lead = self.session.enemies.find(monster), self.session.crew.lead
        return bool(enemy) and (math.dist(enemy.pos, self.eye) < self.NEAR or bool(
            getattr(enemy, "eyes", {}).get(None if lead is self.session else self.session, 0) & enemies.IN_SIGHT))

    def beam(self):
        found = [one for one in self.near(self.eye, self.n("s1_05")) if self.visible(one)]
        target = self.gazes if self.gazes in found else found[0] if found else None  # OURS: it stays on whom it has begun with
        self.gaze(target)
        for monster in self.near(self.spot(target), self.n("s1_09")) if target else ():
            more = (1 + self.n("a2_05") * self.traits.marked(monster)) * (1 + self.n("h0_04") * self.willed(monster))
            self.minion(monster, self.leveled("s1_07") * more, self.REVERIE, self.REVERIE)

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
    def breathe(self, monster, amount):
        self.minion(monster, amount * self.summons(monster) * (1 + self.n("h0_04") * self.willed(monster)), self.ILLUSION, self.ILLUSION)
        if self.cooled("breath", 1.0):
            self.heal(self.leveled("a1_20"))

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
                self.scenery.gone(known.key)
                if self.talent(2) and target:  # Sacrifice
                    amount = self.leveled(("t3_03", "t3_04", "t3_05")[known.level - 1]) * (1 + self.n("h0_04") * self.willed(target))
                    for monster in self.near(self.spot(target), self.n("t3_06")):
                        self.minion(monster, amount * self.summons(monster), self.ILLUSION, self.ILLUSION)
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
        amounts = [self.leveled("a1_09")] * int(self.n(breaths))
        if known.level == 3 and now >= known.strong:  # Intrusion
            known.strong = now + self.n("a1_16")
            amounts.append(self.leveled("a1_18"))
        self.scenery.moves(known.key, self.BLOWS[known.level - 1], target.decode(), self.later)
        for n, amount in enumerate(amounts):
            self.later(self.AIM + n * self.GAP, lambda amount=amount: self.bullet(known, target, amount))

    def bullet(self, known, target, amount):
        self.called += 1
        self.scenery.order(known.key, "AttackAccess", target.decode(), f"{self.session.avatar_id.decode()}_{self.called}")
        self.breathe(target, amount)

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
            self.scenery.state(self.MISFORTUNE, self.n("a2_04"), who=monster)
            if self.trait(3):  # their Blink
                for known in self.strikes:
                    if known.spot and self.spot(monster):
                        self.blink(known, self.spot(monster))
                    for _ in range(int(self.n("t4_02"))):
                        self.breathe(monster, self.leveled("a1_09"))

    def struck(self, monster, weapon, weak, amount, pellets):
        if not self.step or not self.traits.marked(monster):
            return
        had = self.fell.get(monster, 0)
        needs = max(self.n("g1_15"), self.n("g1_07") - had) if self.step >= 4 else self.n("g1_07")
        if self.stack("hits", 3600.0, 99, monster) >= needs:
            self.take("hits", monster, 99)
            self.fell[monster] = had + 1
            self.strike(monster, self.leveled("g1_05") * (1 + self.steps("", "g1_12", "g1_13", "g1_13", "g1_14")), self.ACCIDENT)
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
                self.scenery.state(self.MISFORTUNE, seconds, who=other)
                self.scenery.flash("e108a2_boom", self.spot(other))
                self.strike(other, self.leveled("p1_02"), self.GUIDE, self.GUIDE)

    def tick(self, now):
        if self.trait(2) and self.reverie > now:  # its countdown stands still
            passed = min(0.5, now - getattr(self, "before_now", now))
            self.traits.marks = {monster: until + passed * (until > now) for monster, until in self.traits.marks.items()}
        self.before_now = now
        self.illusions(now)
        super().tick(now)
        if now >= self.reverie and (self.gazes or self.ray):
            self.gaze(None)


@kit("h109")
class Rossi(Kit):
    """Ionic Protection, and Weave for Ionic Cascade."""
    CAGE, THREADS, GATE, IONIC, CASCADE = 2620, 2621, 2622, 2619, 2723
    POINT = 10.0  # the slot counts 90 for his 9 points

    def begin(self):
        self.turned = NEVER  # when it has become an Overshield last
        self.cage = None  # [where it is, until when]
        self.gate = None  # since when it is there

    @property
    def points(self):
        return self.energy / self.POINT

    def cast(self, skill, place):
        if skill == self.GATE:
            self.gate = self.now
            self.put_up(skill, lambda spot, yaw: self.barrier("gate", 63, spot or self.before(1.0), self.n("s1_02"), self.leveled("s1_01"),
                                                              "e109s1_shieldend", yaw))
            self.later(self.n("s1_02"), self.advance)
        elif skill == self.CAGE:
            self.put_up(skill, lambda spot, yaw: self.lock_up(spot) if spot else None, 5.0)
        elif skill == self.THREADS:
            if self.talent(1) and self.cage and self.cage[1] > self.now:  # OURS: that one always goes through the cage
                center = self.cage[0]
                self.later(0.4, lambda: self.blast(center, self.n("t1_02"), self.leveled("t1_01"), self.CAGE, self.CAGE))
            if self.talent(2):  # once he has got his own
                self.later(0.6, self.share_out)

    def lock_up(self, spot):
        """The Arc Cage, where the orb has burst."""
        if self.once("cage", self.CAGE):
            self.cage = spot, self.now + self.n("a1_05")
            self.draw(spot, self.n("a1_01"))
            self.barrier("cage", 65, spot, self.n("a1_05"), self.leveled("a1_04") * (1 + self.n("t5_01") * self.talent(5)), "e109a1_end")

    def share_out(self):
        for one in self.allies(self.n("t2_02")):
            if over := self.session.overshield.now * self.n("t2_01"):
                one.shield(over, self.n("t2_03"))

    def advance(self):
        """The Photoelectric Gate goes off along his line. OURS: he turns with it."""
        if self.gate is None:  # they have shot it to pieces
            return
        self.gate = None
        for monster in self.ahead(40.0, self.n("s1_04") / 2):
            self.strike(monster, self.leveled("s1_05") * (1 + self.n("s1_07")) * (1 + self.n("t4_01") * self.talent(4)), self.GATE, self.GATE)
            self.hold(monster, self.n("s1_06"))

    def landed(self, monster, skill, spell, base):
        if self.place(skill):
            self.gain(self.POINT)
        if skill == self.CAGE:
            if self.spot(monster):
                self.lock_up(tuple(self.spot(monster)))
            self.session.feats.confine(monster)
            self.hold(monster, self.n("a1_02"))

    def convert(self):
        amount = round(self.points) * self.leveled("b1_02") * (1 + self.n("t3_01") * self.talent(3))
        self.amounts[self.IONIC], self.turned = 0.0, self.now
        self.traits.shield(amount, self.n("b1_03"))
        if self.step:
            self.stack("weave", 3600.0, 3)

    def struck(self, monster, weapon, weak, amount, pellets):
        if self.step >= 4 and kind_of(weapon) == CROSSBOW and self.energy and self.cooled("bolt", self.n("g1_06")):
            self.convert()
        if self.take("weave"):
            self.blast(self.spot(monster), self.n("g1_01"), self.leveled("g1_02") * (1 + self.steps("", "g1_03", "g1_04", "g1_04", "g1_05")), self.CASCADE)

    def blocked(self, key, enemy, damage, skill, session):
        if key == "gate" and self.trait(2) and self.cooled("gate", 1.0):
            self.gain(self.POINT)
        if self.scenery.all[key].life <= 0:
            setattr(self, key, None)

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
        self.holes = 0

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
        if place == ONE:
            self.reached = 0
        elif place == TWO:
            self.refill(self.n("a2_06"), over=self.n("a2_07"))
            self.holes += int(self.n("a2_08"))
            self.light(self.stored)
            self.stored = 0.0
            if self.empowered:
                self.empowered = False
                self.stack("annihilation", self.n("b1_06"))
                self.later(self.n("b1_06") + 0.05, self.calms)

    def calms(self):
        if not self.annihilates:
            self.amounts[self.LIGHT] = min(self.energy, self.n("b1_09"))

    def ability(self, monster, skill, spell):
        more = 1 + self.n("b1_14") * (self.place(skill) in self.stronger)
        if spell == self.DETONATES:
            more *= 1 + min(self.n("a1_10"), self.reached * self.n("a1_09"))
        return more

    def always(self, monster):
        return self.many("suppressed", monster) * (self.n("s1_11") + self.n("t5_02") * self.talent(5))

    def volatile(self, monster, more=1):
        self.stack("volatile", self.n("g1_01"), 2 if self.talent(1) else 1, monster, more)

    def burst(self, monster, spot, stacks):
        """A Volatile Blast."""
        amount = self.leveled("g1_03" if stacks < 2 else "g1_10") * (1 + self.n("t4_01") * self.talent(4))
        self.blast(spot, self.n("g1_02"), amount, self.SPILLED)
        self.light(self.n("b1_04"))

    def landed(self, monster, skill, spell, base):
        spot = self.spot(monster)
        if spell == self.PIERCES and spot:
            near = [one for one in self.prisms if math.dist(one[0], spot) <= self.n("g1_02")]
            self.prisms = [one for one in self.prisms if one not in near]
            self.scenery.only("prism", [one[2] for one in self.prisms])
            self.reached += 1 + len(near)
            if self.talent(1):
                self.volatile(monster, int(self.n("t1_02")))
            if self.talent(2):
                self.stack("chain", self.n("t2_01"), who=monster)
        elif spell == self.COLLAPSES:
            self.volatile(monster)
            seconds = self.n("a2_12")
            if self.trait(1) and self.many("holes"):
                seconds *= 1 + self.n("p1_03")
                if self.stack("fed", 3.0, 99) * self.n("p1_05") <= self.n("p1_06") + 1e-6:
                    for one in (self.PROJECTION, self.TRAVERSAL):
                        self.skills.refund(one, self.n("p1_05"))
            self.hold(monster, seconds)
            if spot and self.once("small hole", skill):
                self.draw(spot, self.n("a2_10"))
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
                self.strike(monster, self.leveled("g1_13" if kind == LIGHT_GRENADES else "g1_14") * (1 + more), self.SPILLED)
                if self.step >= 4:
                    self.burst(monster, self.spot(monster), 1)

    def killed(self, monster, how):
        stacks, spot = self.take("volatile", monster, 9), self.spot(monster)
        if stacks and spot:
            self.made += 1
            self.prisms = [*self.prisms, [tuple(spot), self.now + self.n("g1_05"), ("prism", self.made)]][-20:]
            self.scenery.local(self.prisms[-1][2], "npc115", spot, self.n("g1_05"))
            self.burst(monster, spot, stacks)

    def dealt(self, monster, amount, how):
        if self.many("chain", monster) and not self.deep:  # what goes to the others does not go any farther
            for other in [who for (what, who) in list(self.stacks) if what == "chain" and who != monster and self.many(what, who)]:
                self.deal(other, amount * self.n("t2_02"), self.PROJECTION)

    def tick(self, now):
        self.prisms = [one for one in self.prisms if one[1] > now]
        super().tick(now)
