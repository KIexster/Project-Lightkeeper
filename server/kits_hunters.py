"""The kits (kits.py) of Siorra, Jaren, Ning Fei, Wolf, Helhest, Umeko, Efrideet and Tariq."""
import math

import abilities
import buffs
import cn_tarik
import combat
import rewards
import weaponry
from kits import HAND_CANNON, LINEAR, NEVER, ONE, SCOUT, SHOTGUN, SIGNATURES, SNIPER, SUPER, TWO, Kit, kind_of, kit


def sword(weapon):
    return abilities.info(abilities.shots(weapon)[0]).get("clsName") == "SkillSword"


@kit("h301")
class Siorra(Kit):
    """Night Energy."""
    SHROUD, STRIKE, TOUCH, WALKER, NIGHT, CROSS = 950, 951, 979, 952, 935, 1160
    BLADE = 404  # the attack of her Super
    UNSEEN = 0.5  # the text of Darkmatter Shroud: so much more from behind or on whom is Exposed, while she is invisible
    LEAP = 1.5  # OURS: seconds in which Phantom Strike arrives. It breaks the invisibility, but it is still an attack out of it
    LINGERS = 10.0  # the text of her Super: so long she is invisible again after each of its attacks
    RENEWED = 0.3  # OURS: seconds after a kill gave it back in which the rest of the same attack does not end her invisibility
    FINISH = 0.05  # OURS: whom she can finish off has no more than this of his health

    def begin(self):
        self.pursuits = {}  # enemy -> hits since the last one that was stronger
        self.strong = self.entered = False
        self.again = 0  # how often she was invisible again without an ability
        self.revealed = self.leap = self.renewed = NEVER
        self.exposed, self.taunted = {}, {}  # enemy -> until when
        self.crossed = None, 0.0  # the last Shadow Cross, and how much Night Energy went into it

    def night(self, more):
        before = self.energy
        self.gain(more)
        if self.energy > before:
            self.skills.refund(self.SHROUD, (self.energy - before) * self.n("b1_02") / 26.0)

    def veil(self, seconds):
        """She is invisible, and as long as that lasts Phantom Strike is on the button of Darkmatter Shroud; in her Super it is Shadow Cross."""
        until = self.traits.until["veiled"] = max(self.traits.until.get("veiled", NEVER), self.now + seconds)
        self.session.buffs.show(self.session.avatar_id, buffs.VEILED, until - self.now)
        self.offer(self.SHROUD, self.CROSS if self.skills.form else self.STRIKE, until - self.now)
        if self.talent(6):
            self.night(self.n("t2_02"))

    def empowers(self):
        strikes = self.offered.get(self.SHROUD, [0])[0] in (self.STRIKE, self.CROSS)
        return (self.SHROUD,) if self.energy >= (1 if strikes else self.full()) else ()  # Phantom Strike takes whatever Night Energy there is

    def behind(self, monster):
        """Whether she is at the back of an enemy. OURS: anywhere in the half behind him."""
        enemy = self.session.enemies.find(monster)
        if enemy is None:
            return False
        dx, dz = self.session.position[0] - enemy.pos[0], self.session.position[2] - enemy.pos[2]
        return dx * math.sin(enemy.yaw) + dz * math.cos(enemy.yaw) < 0

    @property
    def sneaking(self):
        return self.veiled or self.now < self.leap

    def ambush(self, monster):
        """The first talent: an attack from behind out of the invisibility."""
        if self.talent(1) and self.sneaking and self.behind(monster):
            self.stack("ambush", self.n("t1_02"))
            self.session.buffs.show(self.session.avatar_id, buffs.SPOTLIGHT, self.n("t1_02"))

    @property
    def veiled(self):
        return self.traits.holds("veiled")

    @property
    def pace(self):
        return 0.4 * self.veiled

    def cast(self, skill, place):
        if skill == self.STRIKE:
            self.leap, self.renewed = self.now + self.LEAP, NEVER
            self.traits.reveal()
            self.withdraw(self.SHROUD)
        elif skill == self.SHROUD:
            self.again = 0
            self.veil(self.n("a1_02"))
        elif skill == self.WALKER:
            for one in (self.SHROUD, self.TOUCH):
                self.skills.refund(one, 2.0)
            self.entered = True  # Abilities.cast begins the Super after this

    def uncovered(self):
        """Her invisibility is over (Traits.reveal)."""
        self.revealed = self.now
        self.session.buffs.hide(self.session.avatar_id, buffs.VEILED)
        self.withdraw(self.SHROUD)

    def night_blade(self, monster, skill):
        """Night Energy goes into a blow: as much as it takes to kill him."""
        each = self.n("b1_01") * (1 + self.n("t4_01") * self.talent(4))
        left = self.session.monsters.get(monster, 0)
        used = self.energy if self.talent(6) else min(self.energy, math.ceil(left / max(1.0, each * self.power(monster, skill))))
        if used:
            self.gain(-used * (0.5 if self.talent(6) else 1.0))
            self.strike(monster, used * each, skill, skill)

    def landed(self, monster, skill, spell, base):
        place = self.place(skill)
        if not base or not place:
            return
        self.ambush(monster)
        if skill == self.CROSS:
            self.cross(monster)
        elif place == SUPER:
            if self.once("cross", skill) or self.cooled("cross", 0.3):
                self.night(5)
                self.veil(self.LINGERS)
        elif skill in (self.STRIKE, self.SHROUD):
            self.night_blade(monster, skill)
        elif skill == self.TOUCH:
            self.taunt(monster)
            if self.trait(1) and self.cooled("touch", 1.0):
                self.veil(self.n("t6_02"))
        self.finish(monster, skill)

    def cross(self, monster):
        """Shadow Cross: the Night Energy that the first one takes hurts all whom it hits."""
        each, use = self.n("s1_03") * (1 + self.n("t4_01") * self.talent(4)), self.casts[self.CROSS]
        if self.crossed[0] != use:
            left = self.session.monsters.get(monster, 0)
            used = self.energy if self.talent(6) else min(self.energy, math.ceil(left / max(1.0, each * self.power(monster, self.CROSS))))
            self.crossed = use, used
            self.gain(-used * (0.5 if self.talent(6) else 1.0))
            self.veil(self.LINGERS)
        if self.crossed[1]:
            self.strike(monster, self.crossed[1] * each, self.CROSS, self.CROSS)

    def taunt(self, monster):
        """Phantom Touch: he turns to her, and hits of his torso count as precise. Whom nothing can taunt is Exposed instead. OURS: that those are the
        ones above an elite."""
        seconds = self.n("a2_04")
        if self.tier(monster) > weaponry.ELITE:
            self.exposed[monster] = self.now + seconds
        else:
            self.taunted[monster] = self.now + seconds
            self.session.buffs.show(monster, buffs.TAUNT, seconds)

    def torso(self, monster):
        """Whether any hit of this enemy counts as precise. OURS: we do not know which parts are the torso, so it is all of him."""
        return self.taunted.get(monster, NEVER) > self.now

    def finish(self, monster, skill):
        """The third trait."""
        left = self.session.monsters.get(monster, 0)
        if self.trait(3) and self.tier(monster) <= weaponry.ELITE and 0 < left <= self.FINISH * self.session.full.get(monster, math.inf):
            self.deal(monster, left * 10, skill)

    def struck(self, monster, weapon, weak, amount, pellets):
        self.ambush(monster)
        if self.step and self.traits.marked(monster):
            blade = sword(weapon)
            if self.strong:
                self.pursuits[monster] = 0
                self.night(self.n("g4_05" if blade else "g4_04"))
            else:
                self.pursuits[monster] = self.pursuits.get(monster, 0) + 1
            self.finish(monster, 936)

    def shot(self, monster, weapon, weak):
        """What the fourth step gives besides. The rest is in traits.py."""
        self.strong = False
        if self.step >= 4 and self.traits.marked(monster):
            self.strong = monster not in self.pursuits or self.pursuits[monster] >= (1 if sword(weapon) else 4)
        return self.n("g4_03") * self.strong

    def always(self, monster):
        unseen = self.sneaking and (self.exposed.get(monster, NEVER) > self.now or self.behind(monster))
        return self.n("t1_01") * self.many("ambush") + self.UNSEEN * unseen

    @property
    def guard(self):
        return self.n("t1_03") * self.many("ambush")

    def killed(self, monster, how):
        self.pursuits.pop(monster, None)
        self.exposed.pop(monster, None), self.taunted.pop(monster, None)
        if how != self.TOUCH and self.veiled and not self.session.blades.burning:  # this very attack breaks it
            self.ambush(monster)
            self.traits.reveal()
        if self.traits.was_marked:
            tier = self.tier(monster)
            self.night(1 + (0 if tier < weaponry.ELITE else 3 if tier == weaponry.ELITE else 6))
        if self.trait(2) and self.now - self.revealed <= 2.0 and self.again < self.n("p2_02"):
            self.again += 1
            self.renewed = self.now + self.RENEWED
            self.veil(self.n("p2_01"))

    def tick(self, now):
        if self.entered and self.skills.form:
            self.entered = False
            self.veil(self.skills.form["keepEnergy"])
        elif not self.skills.form and self.offered.get(self.SHROUD, [0])[0] == self.CROSS:
            self.withdraw(self.SHROUD)
            self.traits.until.pop("veiled", None)
            self.session.buffs.hide(self.session.avatar_id, buffs.VEILED)
        for monster, until in self.traits.marks.items():
            self.corrupt(monster, until - now)
        super().tick(now)

    def second(self):
        if self.talent(6) and self.cooled("night", self.n("t2_01")):
            self.night(1)


@kit("h303")
class Jaren(Kit):
    """Stag Totem and Welling Light."""
    SHOT, EVASION, DUEL, STAG, WELLING = 1896, 1895, 385, 3095, 106

    def begin(self):
        self.rewarded = 0
        self.row = {}  # (what, enemy) -> [hits in a row, the last one]
        self.targets = 1  # of this Blazing Shot
        self.protected = False  # whether this Blazing Shot is an enhanced one
        self.volley = {}  # enemy with a Wanted Mark -> how often this Blazing Shot has hit him
        self.extra = 0  # bullets of Light that this Super has added

    def empowers(self):
        return (self.SHOT, self.EVASION) if self.energy >= self.full() else ()

    def pictures(self):  # that of Blazing Shot is the same with the totem
        return {self.EVASION: "303a2_special"} if self.energy >= self.full() else {}

    @property
    def stag(self):
        return self.many("stag") > 0

    def totem(self, more):
        before = self.energy
        self.gain(more)
        if before < self.energy >= self.full():
            self.skills.refund(self.EVASION, 1.0)

    def cast(self, skill, place):
        if place in SIGNATURES and self.energy >= self.full():
            self.amounts[self.STAG] = 0.0
            self.stack("stag", 12.0)
            if self.step:
                self.stack("welling", self.n("g1_02"), 8, more=4)
            if self.talent(6):
                self.skills.refund(self.SHOT, 1.0)
        longer = self.n("h5_03") * self.halo(5)
        if skill == self.SHOT:
            self.protected, self.volley = self.stag, {}
        elif skill == self.EVASION:
            self.refill(slots=[slot for slot in ("kinetic", "energy") if slot in self.session.ammo])
            self.stack("evades", 8.0 + longer)
            self.stack("runs", 6.0 + longer)
            self.stack("sidesteps", 8.0 + longer) if self.stag else None
            self.session.buffs.unsee(self.n("a2_06"))
        elif place == SUPER:
            self.extra = 0
            if self.halo(6):
                self.stack("fated", self.n("h6_02"))
            self.skills.refund(self.EVASION, 2.0)

    @property
    def pace(self):
        return 0.4 * self.many("runs")

    def runs(self, what, monster, seconds):
        """How many times this has hit him in a row before."""
        count, last = self.row.get((what, monster), (0, NEVER))
        count = count + 1 if self.now - last <= seconds else 0
        self.row[what, monster] = [count, self.now]
        return count

    def ability(self, monster, skill, spell):
        if skill == self.SHOT:
            run = self.runs("vow", monster, 2.0)
            marked = self.skills.marked
            more = self.n("t1_01") * self.talent(1) * max(0, 6 - len({*(marked or [monster])})) / 5
            return (1 + self.n("b1_08") if self.protected else max(1 - self.n("a1_09"), 1 - 0.1 * run)) * (1 + more)
        if skill == self.EVASION:
            return 1 + self.n("a2_10") * self.stag
        if self.place(skill) == SUPER:
            return (1 + min(0.5, 0.1 * self.runs("duel", monster, 5.0)) * self.trait(3)) * (1 + 0.2 * self.talent(3))
        return 1.0

    def always(self, monster):
        duel = self.many("duel", monster)
        more = self.n("h4_01" if self.halo(4) else "h0_03") * self.many("wanted", monster) + self.n("h6_01") * self.many("fated")
        return more + (self.n("t6_01") + self.n("t6_02") * duel if duel else 0.0)

    @property
    def guard(self):
        first, second = ("h5_01", "h5_02") if self.halo(5) else ("a2_12", "a2_13")
        return (self.n(first) + self.n(second) * self.many("sidesteps")) * self.many("evades")

    def landed(self, monster, skill, spell, base):
        if not base:
            return
        if skill == self.SHOT or self.place(skill) == SUPER:
            self.totem(1)
        if self.place(skill) == SUPER and self.halo(6) and self.many("wanted", monster) and self.extra < self.n("h6_04"):
            self.extra += 1
            self.later(0.1, lambda: self.strike(monster, self.n("a1_05") * self.n("h6_03"), self.SHOT, self.SHOT))
        if skill == self.SHOT:
            if self.halo(2) and (self.volley.get(monster) or self.many("wanted", monster)):  # he had the mark at the first one
                self.volley[monster] = self.volley.get(monster, 0) + 1
                if self.volley[monster] in (self.n("h2_01"), self.n("h2_04")):
                    self.skills.refund(self.SHOT, self.n("h2_02"))
                    self.skills.refund(self.DUEL, self.n("h2_03"))
            if self.protected and self.talent(6):
                self.stack("duel", self.n("t6_04"), int(self.n("t6_03")), monster)
            if self.halo() and self.stack("sought", 60.0, 99, monster) >= self.n("h0_01"):
                self.stack("wanted", self.n("h0_02"), who=monster)
        elif skill == self.EVASION:
            self.hold(monster, self.n("a2_11") + self.talent(5))

    def shot(self, monster, weapon, weak):
        if not self.step or kind_of(weapon) not in (HAND_CANNON, SHOTGUN) or not (self.many("welling") or self.many("welled")):
            return 0.0
        free = self.halo(3 if kind_of(weapon) == SHOTGUN else 1) and self.many("wanted", monster)
        if self.many("welling") and self.cooled("shot", 0.05):  # the pellets of a shot are one hit
            if not free:
                self.take("welling")
            self.stack("welled", 0.05)
            self.run = self.runs("welling", monster, 6.0)
        more = min(self.n("g1_08"), self.n("g1_07") * self.run) if self.step >= 4 else 0.0
        if free:
            more += self.n("h3_01" if kind_of(weapon) == SHOTGUN else "h1_01")
        return self.steps("g1_03", "g1_04", "g1_05", "g1_05", "g1_06") * (1 + more) + self.n("t4_01") * self.talent(4)

    def struck(self, monster, weapon, weak, amount, pellets):
        if self.cooled("totem", 0.2):
            self.totem(1 + (kind_of(weapon) == SHOTGUN and 2 * pellets >= combat.pellets(weapon)))
            if weak and self.trait(1):
                self.rewarded += 1
                if self.rewarded >= 3:
                    self.rewarded = 0
                    self.totem(2)
        if self.many("welled") and self.trait(2):
            self.heal(amount * 0.3 * self.n("p2_01"))  # OURS: which part of the shot was Welling Light

    def killed(self, monster, how):
        self.totem(1 + (self.tier(monster) >= weaponry.ELITE))


@kit("h305")
class Ning(Kit):
    """His Clones, Arc Disarray and what is left of Overloaded Arc: whom it reaches besides."""
    STRIKE, TRICK, STAFF, CHAIN, OVERLOAD = 1635, 1627, 1728, 1991, 2988
    FINAL, AT_ONCE = 1104, 0.2  # a spell; its first blow comes with it, the second a third of a second later

    def begin(self):
        self.clones, self.made = [], 0  # [where, until when, when it attacks again, whether it is a Trickster, its key in scenery.py]; how many there were
        self.arcs = {}  # enemy -> what the last hits of Overloaded Arc have cost

    def cast(self, skill, place):
        if skill == self.TRICK:  # OURS: at the enemy that is nearest to the point before him
            self.double(self.before(self.n("a1_03") / 2))
        elif skill == self.STRIKE and self.halo(4):  # where it comes down: on the first that it hits, or where he is then
            self.later(1.2, lambda: self.fallen(tuple(self.session.position)))
        elif place == SUPER and self.halo(6):
            for one in (self.STRIKE, self.TRICK):
                self.skills.refund(one, self.n("h6_02"))
        if self.trait(3) and place in SIGNATURES:  # Lightning Fast Reload
            self.stack("quick", 60.0)

    def double(self, spot, trickster=False):
        """One more Clone. The oldest goes when there are too many."""
        self.made += 1
        self.clones.append([spot, self.now + self.n("a1_04"), self.now + self.n("a1_05"), trickster, ("clone", self.made)])
        while len(self.clones) > self.n("a1_15"):
            self.gone(self.clones.pop(0))
        self.scenery.only("clone", [one[4] for one in self.clones])
        self.scenery.clone(self.clones[-1][4], spot, self.n("a1_04"), self.session.yaw)
        self.ring(self.clones[-1])
        if trickster:
            self.rise(self.clones[-1])

    def ring(self, one):
        """How far a Clone helps him, and the Trickster Barrier."""
        self.scenery.field(("ring", one[4]), 1333 if one[3] else 1323, one[0], one[1] - self.now)

    def rise(self, one):
        """It is a Trickster Clone now."""
        one[3] = True
        if self.halo(1):
            one[1] = self.now + self.n("h1_01")
            if shown := self.scenery.all.get(one[4]):
                shown.until = one[1]
        self.ring(one)

    # ---- what enemies do to them ----
    def double_of(self, key):
        return next((one for one in self.clones if one[4] == key), None)

    def draws_fire(self, key):
        return key[0] == "clone"

    def taunts(self, key):
        one = self.double_of(key)
        return (int(self.n("h5_02" if self.halo(5) else "h0_02")), self.n("a1_08")) if one and one[3] else (0, 0.0)

    def resists(self, key):
        one = self.double_of(key)
        return self.n("h5_01" if self.halo(5) else "h0_01") if one and one[3] else 0.0

    def felled(self, key):
        if one := self.double_of(key):
            one[1] = self.now
        return False

    def gone(self, one):
        self.scenery.gone(("ring", one[4]))
        if one[3] and self.halo(2):
            self.skills.refund(self.STRIKE, self.n("h2_02"))

    def fallen(self, spot):
        if self.once("fallen", self.STRIKE):
            self.double(spot, True)

    @property
    def barriers(self):
        """How many Trickster Barriers there are, for the last of the halo."""
        return sum(one[3] and one[1] > self.now for one in self.clones) if self.halo(6) else 0

    def killed(self, monster, how):
        if self.halo(4) and how == self.STRIKE:
            self.skills.refund(self.STAFF, self.n("h4_02"))

    def reloaded(self, slot):
        self.take("quick")

    def has(self):
        return [("beside", None, 1, math.inf), ("guarded", None, 1, math.inf)] if self.beside else ()

    @property
    def reloads(self):
        return self.n("p2_01") * self.many("quick")

    @property
    def pace(self):
        return self.n("a1_09") * bool(self.beside or self.many("beside"))

    def blow(self, skill):
        if self.talent(5):
            self.sparing(0.3)

    def ability(self, monster, skill, spell):
        """The final strike of the Arts of Staff. Held down, the button makes one effect (1070) with three blows and then, again and again, one (1104) that
        begins with the fourth, half a second later, and goes on with the three. Seen in the game."""
        final = spell == self.FINAL and self.now - self.skills.began.get(spell, NEVER) < self.AT_ONCE
        staff = 1 + self.n("h6_01") * self.barriers if self.place(skill) == SUPER else 1.0
        return (1 + self.n("t5_02") * final * self.talent(5)) * staff

    def disarray(self, monster):
        """Chain Lightning has hit him."""
        if self.stack("disarray", self.n("b1_01"), 9, monster) >= self.n("b1_02"):
            self.take("disarray", monster, 9)
            for one in self.blast(self.spot(monster), self.n("b1_05"), self.n("b1_06"), self.CHAIN):
                self.slow(one, self.n("b1_04"), self.n("b1_03"))

    def clone(self, one, monster, amount):
        """A Clone hits somebody."""
        more = 1 + self.n("s1_05") * bool(self.skills.form)
        if (shown := self.scenery.all.get(one[4])) and isinstance(shown.name, bytes):
            self.scenery.link([shown.name, monster], "e305a1_chain")
        self.scenery.on(monster, "e305a1_chain_boom")
        self.minion(monster, amount * more, self.TRICK, self.TRICK)
        self.heal(amount * more * self.n("a1_16"))
        if one[3]:
            self.traits.stacks = min(int(self.n("g1_04")), self.traits.stacks + int(self.n("h0_03")))
            if self.halo(2):
                self.skills.refund(self.STRIKE, self.n("h2_01"))

    def landed(self, monster, skill, spell, base):
        spot = self.spot(monster)
        if not base or not spot:
            return
        if skill == self.STRIKE:
            self.corrupt(monster, self.n("a2_05"))
            for one in self.clones:
                if math.dist(one[0], spot) <= self.n("a1_06") and self.once(("clone", id(one)), skill):
                    if self.halo() and not one[3]:
                        self.rise(one)
                    for target in self.near(spot, self.n("a2_03")):
                        self.clone(one, target, self.n("a2_04") * (1 + self.n("t3_05") * self.talent(3)))
            if self.halo(4):
                self.fallen(spot)
        elif self.place(skill) == SUPER:
            self.disarray(monster)
            if self.talent(6) and self.cooled("staff", 0.2):
                for one in self.clones:
                    for target in self.near(one[0], self.n("a1_06")):
                        self.clone(one, target, base * 0.2 * (1 + self.n("h6_01") * self.barriers))

    def shot(self, monster, weapon, weak):
        """The fourth talent: the first target. The rest is in traits.py."""
        return self.steps("g1_02", "g1_07", "g1_08", "g1_08", "g1_15") * self.n("t4_02") * self.talent(4) if self.traits.stacks else 0.0

    def struck(self, monster, weapon, weak, amount, pellets):
        if not self.step or not self.traits.stacks or not self.cooled("arc", self.n("g1_03")):
            return
        each = amount * self.steps("g1_02", "g1_07", "g1_08", "g1_08", "g1_15")
        hit = [monster, *self.near(self.spot(monster), self.n("g1_05"), (monster,), int(self.n("g1_06")))]
        self.scenery.link(hit, "e305p_chain")
        self.scenery.on(hit[1:], "e305p_chain_boom_lv2")
        for one in hit[1:]:  # that of the first is a part of the shot
            self.deal(one, each, self.OVERLOAD)
        if self.step >= 4:
            for one in hit:
                self.arcs[one] = [*self.arcs.get(one, []), each][-int(self.n("g1_13")):]
                if self.stack("overload", self.n("g1_09"), 9, one) >= self.n("g1_10"):
                    self.take("overload", one, 9)
                    tremor = sum(self.arcs.pop(one)) * self.n("g1_14")
                    for n, other in enumerate(self.near(self.spot(one), self.n("g1_11"), most=int(self.n("g1_12")))):
                        self.deal(other, tremor * (1 + self.n("t4_02") * self.talent(4) * (n == 0)), self.OVERLOAD)

    @property
    def beside(self):
        """The Clones near him, and for a moment after that."""
        near = [one for one in self.clones if one[1] > self.now and math.dist(one[0], self.session.position) <= self.n("a1_08")]
        if near:
            self.stack("beside", self.n("a1_11"))
        return near

    def always(self, monster):
        return self.n("h3_01" if self.halo(3) else "h0_04") * any(one[3] for one in self.beside)

    @property
    def guard(self):
        if self.halo(5) and any(one[3] for one in self.beside):
            self.stack("behind", self.n("a1_11"))
        return self.n("h5_03") if self.many("behind") else self.n("a1_10") * bool(self.beside or self.many("beside"))

    def tick(self, now):
        for one in [one for one in self.clones if one[1] <= now]:
            self.clones.remove(one)
            self.gone(one)
        for one in self.clones:
            if now >= one[2]:
                one[2] = now + self.n("a1_05") - self.n("h1_02") * (one[3] and self.halo(1))
                for target in self.near(one[0], self.n("a1_06"), most=1):
                    self.clone(one, target, self.n("a1_07"))
                    self.disarray(target)
        super().tick(now)


@kit("h308")
class Wolf(Kit):
    """Lupine Nature."""
    FLAMES, STRIKE, BUTCHERY, NATURE, COMBUSTION = 1792, 1743, 1781, 308001, 555
    BETTER = {STRIKE: 1052, FLAMES: 1053}  # the enhanced ones, which the client shows by itself: the flames go off twice there
    IGNITES, SLASH = 1143, 1245
    FINISH = 0.05  # OURS: below this much health the second trait ends it

    def begin(self):
        self.enhanced = {}  # skill -> whether this use of it is an enhanced one
        self.kept = {}  # enemy -> what Wolf's Combustion has cost him while he burns

    def cast(self, skill, place):
        usual = next((one for one, other in self.BETTER.items() if other == skill), skill)
        if usual in self.BETTER:
            strong = skill != usual or self.energy >= self.full() and (skill == self.STRIKE or self.trait(1))
            self.enhanced[skill] = strong
            if skill != usual:
                self.skills.recharge(usual, 0.0)
            skill = usual
            if skill == self.FLAMES and self.trait(1):  # Wolf's Dash
                self.stack("dash", self.n("s1_10"))
            if strong:
                if self.talent(2):
                    self.runs(self.n("t6_01"))
                self.amounts[self.NATURE] = 0.0
                for one in self.BETTER:
                    self.withdraw(one)
                self.traits.shield(self.n("b1_03"), self.n("b1_04" if skill == self.STRIKE else "p1_04"))
                if self.skills.form:
                    self.skills.prolong(self.n("t6_04"))
            if skill == self.STRIKE and self.talent(1):
                self.traits.shield(self.n("b1_03"), self.n("t1_02"))
        elif place == SUPER and self.once("super", self.BUTCHERY):
            self.nature(self.n("s1_08") * self.full())
            self.runs(self.n("s1_09"))

    def runs(self, reach):
        """Wolf's Dash for everybody near him."""
        self.stack("dash", self.n("s1_10"))
        for one in self.allies(reach):
            one.favor("dash", self.n("s1_10"), pace=self.n("s1_11"))

    @property
    def pace(self):
        return self.n("s1_11") * self.many("dash")

    def has(self):
        return [("bar", None, 1, math.inf)]

    def empowers(self):
        return (self.STRIKE, self.FLAMES)[:2 if self.trait(1) else 1] if self.energy >= self.full() and not self.skills.form else ()

    def enhance(self):
        for one in self.empowers():
            if one not in self.offered:
                self.offer(one, self.BETTER[one])

    def notify(self):
        self.enhance()  # also if it was full before: in his Super there are other buttons
        super().notify()

    def nature(self, more):
        before = self.energy
        self.gain(more)
        if before < self.energy >= self.full():
            self.skills.refund(self.STRIKE, 1.0)
            if self.trait(1):
                self.skills.refund(self.FLAMES, 1.0)
            self.enhance()

    def ability(self, monster, skill, spell):
        return 1 + self.n("b1_02") if skill in (self.STRIKE, self.BETTER[self.STRIKE]) and self.enhanced.get(skill) else 1.0

    def landed(self, monster, skill, spell, base):
        spot = self.spot(monster)
        if spell == self.IGNITES:
            self.corrupt(monster, 6.0)  # by the text
        if spell == self.IGNITES and self.enhanced.get(skill) and spot and self.once("twice", skill):
            center = tuple(spot)
            self.later(0.3, lambda: self.blast(center, self.n("a2_02") * (1 + self.n("p1_02")), self.n("a2_03"), skill, skill))
        elif spell == self.SLASH and self.talent(6) and self.cooled("beam", 0.3):
            for one in self.ahead(20.0, 2.5):
                self.strike(one, base * 0.6, skill, skill)
                if self.session.monsters.get(one, 0) > 0:
                    self.skills.burn(one, self.n("a2_05") * self.power(one, self.FLAMES), 12.0, self.FLAMES)
        left = self.session.monsters.get(monster, 0)
        if self.trait(2) and base and self.tier(monster) <= weaponry.ELITE and 0 < left <= self.FINISH * self.session.full.get(monster, math.inf):
            self.deal(monster, left * 10, skill)
            self.skills.refund(self.STRIKE, 1.0)

    def shot(self, monster, weapon, weak):
        """The fifth talent. The rest is in traits.py."""
        return 0.2 if self.step and self.talent(5) and self.traits.burns(monster) else 0.0

    def struck(self, monster, weapon, weak, amount, pellets):
        if self.step >= 4 and self.traits.burns(monster):
            share = self.steps("g1_01", "g1_02", "g1_03", "g1_03", "g1_05") + 0.2 * self.talent(5)
            self.kept[monster] = self.kept.get(monster, 0.0) + amount * share / (1 + share)

    def bang(self, monster, spot):
        if kept := self.kept.pop(monster, 0.0):
            if spot:
                self.scenery.spell(429, spot)
            for one in self.near(spot, self.n("g1_04")):
                self.deal(one, kept * self.n("g1_04_01"), self.COMBUSTION)

    def killed(self, monster, how):
        self.bang(monster, self.spot(monster))
        if isinstance(how, int) and self.place(how):
            self.nature(self.n("b1_07" if self.tier(monster) < weaponry.ELITE else "b1_08"))

    def second(self):
        self.nature(self.n("b1_05" if self.fighting else "b1_06"))

    def tick(self, now):
        for monster in [one for one in self.kept if not self.traits.burns(one)]:
            self.bang(monster, self.spot(monster))
        super().tick(now)


@kit("h309")
class Helhest(Kit):
    """Drones, Salvo and Data Fragments."""
    BOOST, HEAL, SALVO, STORM, DATA, ANALYSIS = 1055, 1060, 2805, 233, 230, 2079
    ROCKET = {107, 1972}
    LOCK = 552  # SkillSpell: finds the weak spot that is nearest to her sights, and her shots go there

    def begin(self):
        self.locks = False  # whether the client does that now
        self.drones = {}  # skill -> [level, until when, when it fires again, where it is]
        self.storm = [NEVER, 0.0]  # until when her Super Drone is there, and when it fires again
        self.aim = None

    @property
    def top(self):
        return int(self.n("t6_01" if self.talent(6) else "a1_22"))

    @property
    def stormy(self):
        return self.storm[0] > self.now

    @property
    def overclocked(self):
        """Overclocked Shot: after Salvo, and with the fourth step for as long as she has a stack of it."""
        return self.traits.holds("overclocked") or self.step >= 4 and self.many("salvo") > 0

    @property
    def draws(self):
        return self.n("g1_02") * bool(self.step and self.overclocked)

    @property
    def better(self):
        return 1 + (self.n("s1_03") if self.stormy else self.n("p1_01") * self.many("deployed"))

    def drone(self, skill):
        one = self.drones.get(skill)
        return one[0] if one and one[1] > self.now else 0

    def cast(self, skill, place):
        if skill in (self.BOOST, self.HEAL):
            full = self.talent(1) and self.many("full")
            level = self.top if full or self.trait(3) and self.stormy else min(self.top, self.drone(skill) + 1)
            self.drones[skill] = [level, self.now + self.n("a1_03"), self.now + 1.0, self.before(self.n("a1_02"))]
            self.put_up(skill, lambda spot, yaw: self.send(skill, spot), 1.0)
            if self.trait(1):
                self.stack("deployed", self.left("deployed") + self.n("p1_02"))
        elif skill == self.SALVO:
            self.stack("salvo", 30.0, 99, more=int(self.n("t5_01" if self.talent(5) else "a2_02")))
        elif place == SUPER:
            self.storm = [self.now + self.n("s1_02"), self.now + 1.0]
            self.scenery.summon("storm", "npc309_s", self.session.position, self.n("s1_02"), yaw=self.session.yaw)
            for skill, one in self.drones.items():
                one[2] = self.now
                if self.trait(3) and one[1] > self.now:
                    one[:2] = self.top, self.now + self.n("a1_03")
                    self.fly(skill)

    def send(self, skill, spot):
        """To where she aimed, but no farther than it flies."""
        if skill in self.drones:
            if spot:
                here = self.session.position
                share = min(1.0, self.n("a1_04") / max(0.1, math.dist(here, spot)))
                self.drones[skill][3] = tuple(a + (b - a) * share for a, b in zip(here, spot))
            self.fly(skill)

    def fly(self, skill):
        """A drone as the client shows it: in the air, with its level and its time beside the health bar."""
        level, until, _, spot = self.drones[skill]
        self.scenery.local(("drone", skill), "npc309_4" if skill == self.BOOST else "npc309_5", spot, until - self.now, level, self.session.yaw)

    def reach(self, skill):
        """How far a drone helps."""
        return self.n("a1_07" if skill == self.BOOST else "a1_11") * (1 + self.n("t6_02") * (self.drone(skill) > 2))

    @property
    def pace(self):
        return self.n("p2_01") * self.many("wind")

    def support_all(self):
        """What the drones do for the others, and the second trait for everybody. OURS: for her they work wherever she is."""
        for skill in (self.BOOST, self.HEAL):
            if not self.drone(skill):
                continue
            if math.dist(self.drones[skill][3], self.session.position) > self.n("a1_20"):  # it flies back to her
                self.skills.refund(skill, (self.drones[skill][1] - self.now) / self.n("a1_03"))
                del self.drones[skill]
                self.scenery.gone(("drone", skill))
                continue
            for one in self.party(self.reach(skill), self.drones[skill][3]):
                if one is self.traits:
                    if self.trait(2):
                        self.stack("wind", self.n("p2_02"))
                    continue
                if self.trait(2):
                    one.favor("wind", self.n("p2_02"), pace=self.n("p2_01"))
                if skill == self.BOOST:
                    one.favor("boost", self.n("a1_10"), harm=self.always(None))
                else:
                    one.favor("drone", 1.2, mend=self.mending, by=self.session)

    @property
    def supplies(self):
        """How many Data Fragments become ammunition."""
        return self.n("t4_01" if self.talent(4) else "b1_05")

    def empowers(self):  # as soon as a drone is there
        return (self.BOOST,) if self.energy >= self.supplies else ()

    @property
    def mending(self):
        level = self.drone(self.HEAL)
        return self.n("a1_12" if level == 1 else "a1_13") * (1.5 if level > 2 else 1.0) * self.better if level else 0.0

    def always(self, monster):
        level = self.drone(self.BOOST)
        return (self.n("a1_08" if level == 1 else "a1_09") * (1.5 if level > 2 else 1.0) * self.better) if level else 0.0  # OURS: the third level

    def volley(self, spot):
        """All drones and her prosthetic."""
        idle = 2 - sum(self.drone(one) > 0 for one in (self.BOOST, self.HEAL))
        self.blast(spot, self.n("a2_04"), self.n("a2_05") + self.n("a2_17") * idle / 2, self.SALVO, self.SALVO)
        self.support(spot)

    def support(self, spot):
        """What the drones do when she fires a volley."""
        if self.drone(self.BOOST) or self.drone(self.HEAL):
            self.scenery.spell(1972, spot)
        for skill in (self.BOOST, self.HEAL):
            if self.drone(skill):
                for monster in self.blast(spot, self.n("a2_04"), self.n("a2_05"), skill, self.SALVO):
                    if skill == self.BOOST:
                        self.stack("residue", self.n("a2_07"), int(self.n("a2_11")), monster)
        if self.drone(self.HEAL):
            self.stack("recovery", self.n("a2_09"), int(self.n("a2_13")))

    def landed(self, monster, skill, spell, base):
        if self.place(skill):
            self.data(monster)
        if skill == self.SALVO and base:
            self.hold(monster, self.n("a2_06"))
            if self.spot(monster) and self.once("support", skill):
                self.support(tuple(self.spot(monster)))

    def data(self, monster):
        self.aim = monster
        self.stack("analysis", self.n("b1_02"), who=monster)

    def struck(self, monster, weapon, weak, amount, pellets):
        self.data(monster)
        if self.many("salvo") and self.cooled("volley", 0.4):
            if self.step >= 4 and kind_of(weapon) == LINEAR:
                self.refill(1e-6)
            self.take("salvo")
            self.volley(tuple(self.spot(monster)))
        if self.talent(6) and self.cooled("directed", self.n("a1_14")):
            for skill in (self.BOOST, self.HEAL):
                if self.drone(skill) >= 3:
                    self.deal(monster, amount * self.n("t6_03"), skill)

    def killed(self, monster, how):
        if self.take("analysis", monster):
            if self.spot(monster):
                self.scenery.spell(133, self.spot(monster), self.session.position)
            self.gain(self.n("b1_09"))

    def second(self):
        self.heal(self.mending)
        self.support_all()
        if self.many("recovery"):
            self.heal(self.n("a2_12") * self.many("recovery"))
        if self.stormy:
            self.heal(self.n("s1_08"))
        for what, monster in list(self.stacks):
            if what == "residue" and self.many(what, monster):
                self.strike(monster, self.n("a2_10") * self.many(what, monster), self.SALVO, self.SALVO)
        if self.talent(2) and any(what == "analysis" and self.many(what, who) for what, who in list(self.stacks)) and self.cooled("data", self.n("t2_03")):
            self.gain(self.n("t2_04"))
        needs = self.supplies
        if self.energy >= needs and any(self.drone(one) for one in (self.BOOST, self.HEAL)):  # OURS: at once, without going to the drone
            self.gain(-needs)
            self.stack("supply", 3.0)
            self.session.rewards.lay(rewards.HEAVY_AMMO, self.session.position)

    def tick(self, now):
        locks = bool(self.step and self.overclocked and self.session.perks.aims is not None and not self.session.combat.dead)
        if locks != self.locks:  # Overclocked Shot, while she aims. OURS: with every weapon, as the text names none
            self.locks = locks
            self.skills.aim(locks, self.LOCK)
        slot = (self.skills.known.get("Slot_slotData") or {}).get(abilities.info(self.BOOST).get("FireType"))
        if slot and self.skills.energy(slot["fireType"]) >= slot["maxEnergy"]:
            self.stack("full", 0.3)
        target = self.aim if self.session.monsters.get(self.aim, 0) > 0 else None
        for skill, one in self.drones.items():
            if one[1] > now >= one[2]:
                one[2] = now + self.n("a1_14") * (self.n("s1_09") if self.stormy else 1.0)
                for monster in [target] if target else self.near(self.session.position, self.n("a1_15"), most=1):
                    self.scenery.on(monster, "e309a1_uav01_hit01")
                    self.minion(monster, self.n("a1_17" if one[0] == 1 else "a1_18"), skill, self.BOOST)
        if self.stormy and now >= self.storm[1]:
            self.storm[1] = now + self.n("s1_05")
            for monster in [target] if target else self.near(self.session.position, self.n("s1_04"), most=1):
                if shown := self.scenery.all.get("storm"):
                    self.scenery.link([shown.name, monster], "e309s1attack")
                self.minion(monster, self.n("s1_07") * self.n("s1_06"), self.STORM, self.STORM)
        super().tick(now)


@kit("h310")
class Umeko(Kit):
    """Shadow Energy and the stacks of Shadow's Curse."""
    SHURIKEN, VOIDSTEP, AGAIN, SINGULARITY, SHADOW, WEAKNESS, LIGHT = 737, 217, 621, 481, 734, 745, 782  # AGAIN: the second dash of her first talent
    TEARS = 428, 463  # what the Singularity costs besides

    def begin(self):
        self.reached = set()  # whom this throw has hit
        self.torn = 0
        self.spite = set()  # who has Spite Entanglement
        self.heavy = False  # whether this throw is the one of the sixth talent
        self.lights = []  # until when each Redeeming Light heals
        self.tangled = None, NEVER  # who has Tangled Void, and until when

    def cast(self, skill, place):
        if skill == self.SHURIKEN:
            self.reached = set()
            self.heavy = self.talent(6) and self.cooled("heavy", self.n("t6_01"))
        elif skill == self.VOIDSTEP:
            self.traits.until["voidstep"] = self.now + self.n("a2_03")
            self.slip()
            ahead = {one: n for n, one in enumerate(self.ahead(self.n("a1_01"), 10.0))}  # OURS: the nearest one, before all one that she looks at
            for one in sorted(self.near(self.session.position, self.n("a1_01")), key=lambda one: one not in ahead)[:int(self.n("a2_07"))]:
                self.tangled = one, self.now + self.n("a2_09")
        elif skill == self.AGAIN:
            self.slip()
        elif place == SUPER:
            self.reached = set()

    def has(self):
        found = [("spite", one, 1, math.inf) for one in self.spite]
        if self.traits.array:
            best = self.traits.array[2] >= self.n("a2_04") * self.n("a2_06") - 1e-6
            found.append(("best" if best else "array", None, 1, self.traits.array[1]))
        if self.lights:
            found.append(("lights", None, len(self.lights), max(self.lights)))
        return found

    def slip(self):
        """She is invisible as long as Voidstep lasts."""
        if self.traits.holds("voidstep"):
            self.session.buffs.unsee(self.traits.until["voidstep"] - self.now)

    def seen(self):
        """An attack ends it, but not Voidstep. A second later she is invisible again (310_a2_11)."""
        self.later(self.n("a2_11"), self.slip)

    def torso(self, monster):
        """Spite Entanglement and Tangled Void: the hit that breaks them is a precise one. OURS: any hit does, as nobody sees where they are."""
        return monster in self.spite or self.tangled[0] == monster and self.tangled[1] > self.now

    def untangle(self, monster):
        """Tangled Void breaks: Void Healing is at its best at once, and she is invisible."""
        if self.tangled[0] == monster and self.tangled[1] > self.now:
            self.tangled = None, NEVER
            if self.traits.array:
                self.traits.array[2] = self.n("a2_04") * self.n("a2_06")
            self.slip()

    def curse(self, monster, more, most, seconds):
        before = self.many("curse", monster)
        count = self.stack("curse", max(seconds, self.left("curse", monster)), max(most, before), monster, more)
        self.traits.marks[monster] = max(self.traits.marks.get(monster, NEVER), self.now + seconds)
        self.hold(monster, seconds if count >= self.n("a1_14") else 0.0)
        if count >= self.n("a1_12"):
            self.slow(monster, self.n("a1_13"), seconds)
        if before < 3 <= count:
            if self.step >= 4:
                self.spite.add(monster)
            if self.talent(2):
                self.stack("next", 30.0)
        return count

    def cursed(self, skip=()):
        return [who for what, who in list(self.stacks) if what == "curse" and who not in skip and self.many(what, who)]

    def landed(self, monster, skill, spell, base):
        if skill == self.SHURIKEN:
            self.untangle(monster)
            if base and self.many("curse", monster) >= self.n("a1_06"):
                spot = self.spot(monster)
                for one in self.cursed((monster,)):
                    if math.dist(self.spot(one) or (math.inf,) * 3, spot) <= self.n("a1_07"):
                        self.strike(one, self.n("a1_08"), skill, skill)
            self.curse(monster, int(self.n("t6_03")) if self.heavy else int(self.n("a1_03")), int(self.n("a1_11")), self.n("a1_04"))
            if monster not in self.reached:
                self.reached.add(monster)
                if self.trait(1) and len(self.reached) in (self.n("p1_01"), self.n("p1_03")):
                    self.shadow(self.n("p1_02"))
        elif skill == self.SINGULARITY:
            if self.spot(monster) and self.once("wraith", skill):
                self.scenery.summon("wraith", "npc310_s", self.spot(monster), 6.0, yaw=self.session.yaw)
            self.reached.add(monster)
            self.curse(monster, int(self.n("s1_03")), int(self.n("s1_03")), self.n("s1_04"))

    def ability(self, monster, skill, spell):
        return 1 + min(self.n("s1_09"), len(self.reached) * self.n("s1_08")) if spell in self.TEARS else 1.0

    def shadow(self, more):
        """More Shadow Energy. A full one is another shuriken."""
        spare = self.gain(more * (1 + self.n("b1_05") * (self.now - self.traits.stepped < self.n("a2_03"))))
        if self.energy >= self.full():
            kind = abilities.info(self.SHURIKEN).get("FireType")
            slot = (self.skills.known.get("Slot_slotData") or {}).get(kind)
            if slot and self.skills.energy(kind) < slot["maxEnergy"]:
                self.amounts[self.SHADOW] = 0.0
                self.skills.refund(self.SHURIKEN, self.n("b1_04"))
            elif spare:
                self.skills.refund(self.VOIDSTEP, min(self.n("b1_07"), spare * self.n("b1_06")))

    def struck(self, monster, weapon, weak, amount, pellets):
        self.shadow(amount * self.n("b1_01") * (self.n("b1_08") if kind_of(weapon) == SCOUT else 1.0))
        self.strengthen()
        self.untangle(monster)
        if monster in self.spite:
            self.spite.discard(monster)
            for one in self.cursed():
                if math.dist(self.spot(one) or (math.inf,) * 3, self.spot(monster)) <= self.n("g1_05"):
                    self.deal(one, amount * self.n("g1_06"), self.WEAKNESS)
        if self.take("next"):
            for one in self.near(self.spot(monster), 20.0, (monster,), 1):
                self.curse(one, int(self.n("t2_03")), int(self.n("a1_11")), self.n("t2_04"))

    def strengthen(self):
        """Void Healing gets better with each hit. OURS: how fast."""
        if self.traits.array and self.cooled("healing", 0.5):
            best = self.n("a2_04") * self.n("a2_06")
            self.traits.array[2] = min(best, self.traits.array[2] + self.n("a2_04") * 0.5)

    def shot(self, monster, weapon, weak):
        return self.n("t2_02") * self.many("next")

    def always(self, monster):
        return self.many("curse", monster) * self.n("a1_10")

    def killed(self, monster, how):
        self.spite.discard(monster)
        if self.take("curse", monster, 9):
            self.shadow(self.n("b1_02"))
            if self.spot(monster):
                self.scenery.spell(431, self.spot(monster), self.session.position)
            if self.trait(3) and self.tier(monster) >= weaponry.ELITE:
                count = int(self.n("t5_01" if self.talent(5) else "p3_01"))
                self.lights += [self.now + self.n("p3_04")] * count

    def second(self):
        self.lights = [until for until in self.lights if until > self.now - 0.5]
        self.heal(len(self.lights) * self.n("p3_03") * (1 + self.n("t5_02") * self.talent(5)))
        if self.traits.array:
            left = max(1.2, self.traits.array[1] - self.now)
            for one in self.allies(self.n("a2_02")):
                one.favor("array", 1.2, mend=self.traits.array[2] * self.n("a2_13"), by=self.session)
                if self.trait(2):
                    one.favor("step", left, pace=self.n("a2_10"))

    @property
    def pace(self):
        return self.n("a2_10") * bool(self.traits.array)

    @property
    def reloads(self):
        return 0.4 * bool(self.traits.array)  # OURS: how much; the text only says that it is faster


@kit("h312")
class Efrideet(Kit):
    """Competitive Advantage, Competition and Electrostatic Energy."""
    COMPETITION, JAVELIN, STORM, EDGE, BURST = 837, 855, 857, 838, 841
    SHOT, THROW, LOST, FADES = 8.0, 20.0, 150.0, 2.0  # OURS: Competitive Advantage for a shot and a javelin; for a hit that costs everything; per second
    LANDS = 478, 476
    CRASH, FLIES = 557, 5.0  # the blow when an enemy is thrown against another one, which the client never begins; OURS: how far the javelin throws him

    def begin(self):
        self.score = 0.0
        self.playing = NEVER  # until when Competition lasts
        self.pinned = {}  # enemy -> [until when, Electrostatic Energy]
        self.free = 0.0  # that of the second talent
        self.field = [None, NEVER]
        self.flying = 0  # javelins of which nobody knows yet whom they hit

    def has(self):
        return [("playing", None, 1, self.playing), ("hunting", None, 1, self.playing), ("charged", None, int(self.free), self.playing)]

    @property
    def plays(self):
        return self.playing > self.now

    @property
    def pace(self):
        return self.n("a1_04") * self.plays

    @property
    def rate(self):
        return self.n("a1_03") * self.plays

    def point(self, more):
        had = self.score
        self.score = min(self.n("t5_02" if self.talent(5) else "a1_08"), self.score + more)
        if self.trait(3):
            self.skills.refund(self.JAVELIN, (self.score - had) * self.n("p3_01"))

    def cast(self, skill, place):
        if skill == self.COMPETITION:
            if not self.plays:  # else it is only another dodge
                self.playing, self.score = self.now + self.n("a1_02"), 0.0
                self.point(self.n("a1_05"))
                self.free = self.n("t2_01") if self.talent(2) else 0.0
                self.later(self.n("a1_02") + 0.01, self.ends)
            if self.trait(2):
                for slot in ("kinetic", "energy"):
                    self.refill(1e-6, [slot], self.n("p2_02"))
        elif skill == self.JAVELIN:
            self.flying += 1
            self.later(2.0, self.falls)
        elif skill == self.STORM:
            self.put_up(skill, lambda spot, yaw: self.storm(spot) if spot else None, 6.0)

    def falls(self):
        """A javelin that has hit nobody gives back a part of its energy. OURS: after two seconds."""
        if self.flying:
            self.flying -= 1
            self.skills.refund(self.JAVELIN, self.n("a2_05"))

    def ends(self):
        if not self.plays and self.score:
            if self.trait(3):
                self.skills.refund(self.JAVELIN, self.score * 2 * self.n("p3_01"))
            self.score = 0.0

    def landed(self, monster, skill, spell, base):
        spot = self.spot(monster)
        if skill == self.JAVELIN and base:
            self.flying = max(0, self.flying - 1)
            seconds = self.n("t4_02" if self.talent(4) else "a2_04")
            first = self.once("hit", skill)
            if first:
                self.gain(self.THROW)
            self.pin(monster, seconds)
            if spot:
                self.crash(monster, spot)
            if first and spot:  # the Phantom Javelins look for others
                others = self.near(spot, 15.0, (monster,), self.trait(1) + self.talent(6))
                for one in others or [monster] * self.talent(6):  # that of the sixth talent comes back to him if there is nobody else
                    self.strike(one, self.n("a2_02") * self.n("p1_01"), skill, skill)
                    if self.session.monsters.get(one, 0) > 0:
                        self.pin(one, seconds)
        elif self.place(skill) == SUPER and base and spot:
            self.storm(tuple(spot))

    def crash(self, monster, spot):
        """Where the javelin throws him he hits another enemy, or the edge of Storm Exclusion. OURS: what else is in his way we do not know."""
        x, _, z = self.session.position
        yaw = math.atan2(spot[0] - x, spot[2] - z)
        others = [one for one, way in self.along(spot, yaw, self.FLIES, 1.0) if one != monster and way > 0.1]
        end = spot[0] + self.FLIES * math.sin(yaw), spot[1], spot[2] + self.FLIES * math.cos(yaw)
        center, until = self.field
        edge = until > self.now and math.dist(center, spot) < self.n("s1_04") < math.dist(center, end)
        if others or edge:
            self.scenery.spell(self.CRASH, (self.spot(others[0]) if others else None) or end)
            for one in [monster, *others]:
                if self.once(("crash", one), self.JAVELIN):
                    self.strike(one, self.n("a2_03"), self.JAVELIN, self.JAVELIN)

    def storm(self, spot):
        """The field of lightning where the javelin of her Super has come down."""
        if self.once("storm", self.STORM):
            self.field = [spot, self.now + self.n("s1_10")]
            self.every(1 / self.n("s1_05"), self.n("s1_10"), self.lightning)
            self.scenery.summon("tree", "npc312a2", spot, self.n("s1_10"), 9)
            self.scenery.field("storm", 479, spot, self.n("s1_10"))

    def pin(self, monster, seconds):
        self.pinned[monster] = [self.now + seconds, self.n("g1_01")]
        self.hold(monster, seconds)

    def lightning(self):
        found = self.near(self.field[0], self.n("s1_04"))
        if found:
            monster = found[int(self.now * 1000) % len(found)]
            self.strike(monster, self.n("s1_06"), self.STORM, self.STORM)
            self.stack("storm", max(0.1, self.field[1] - self.now), who=monster)
            self.hold(monster, self.n("s1_07"))

    def struck(self, monster, weapon, weak, amount, pellets):
        kind = kind_of(weapon)
        if self.plays:
            self.gain(self.SHOT)
            self.point(self.n("a1_06" if kind == HAND_CANNON else "a1_07") * (2 if weak else 1))
        until, energy = self.pinned.get(monster, (NEVER, 0.0))
        if not self.step or kind not in (HAND_CANNON, SNIPER):
            return
        if until > self.now and energy >= 1 and self.cooled("burst", self.n("g1_05")):
            used = min(energy, self.n("g1_02" if kind == HAND_CANNON else "g1_03"))
            self.pinned[monster][1] -= used
            self.burst(monster, used, weak)
        elif self.plays and self.free >= self.n("t2_02") and self.cooled("burst", self.n("g1_05")):
            self.free -= self.n("t2_02")
            self.burst(monster, self.n("t2_02"), weak)

    def burst(self, monster, used, weak):
        names = ("", "g1_09", "g1_10", "g1_10", "g1_11") if weak else ("", "g1_06", "g1_07", "g1_07", "g1_08")
        amount = used * self.n("g1_04") * (1 + self.steps(*names) + self.n("t4_01") * self.talent(4))
        spot = self.spot(monster)
        self.scenery.on(monster, "e312g1_hit")
        self.strike(monster, amount, self.BURST)
        if self.step >= 4 and spot:
            others = self.near(spot, self.n("g1_12"), (monster,))
            self.scenery.link([monster, *others[:1]], "e312_thunder_beam")
            for one in others[:1]:
                self.strike(one, amount * self.n("g1_13"), self.BURST)
            for one in [one for one in others if self.pinned.get(one, (NEVER,))[0] > self.now][:1]:  # the other javelin
                self.strike(one, amount, self.BURST)
                self.strike(monster, amount * self.n("g1_13"), self.BURST)

    def always(self, monster):
        low, high = self.n("b1_01"), self.n("t5_01" if self.talent(5) else "b1_02")
        return ((low + (high - low) * self.share()) if self.energy else 0.0) + self.n("s1_08") * self.many("storm", monster)

    def absorb(self, damage):
        """Each point of Competition takes a part of a hit."""
        most = self.fight.full["hp"] + self.fight.full["shield"]
        if self.plays and self.score >= 1 and damage > 0:
            used = min(int(self.score), math.ceil(damage / max(1.0, most * self.n("a1_10"))))
            self.score -= used
            if self.score < 1:
                self.playing = NEVER
            return max(0.0, damage - used * most * self.n("a1_10"))
        return damage

    def wounded(self, monster, share):
        before = self.energy
        self.gain(-self.LOST * share)
        self.heal(before - self.energy)  # OURS: a point is one health

    def second(self):
        if self.share() > self.n("b1_03") and not self.plays:
            self.amounts[self.EDGE] = max(self.n("b1_03") * self.full(), self.energy - self.FADES)

    def killed(self, monster, how):
        self.pinned.pop(monster, None)


@kit("h311")
class Tariq(Kit):
    """What cn_tarik.py and cn_tarik_mastery.py do not have: Gale Barrier, his traits, two of his talents, what his abilities and his Super do to enemies."""
    BLADES, VORTEX, SCIMITAR = 1159, 452, 688  # the last one: the effect of an attack of his Super
    OUT_AND_BACK = 661, 662  # the effects of his scimitars. The client has one for the whole way of each
    BLAST = 401, 874  # those of a cyclone that explodes
    PRISON = 683  # that of the Super when it makes the Windwrought Prison
    MOST = 32  # so many effects are remembered
    KNOCKED = 1.0  # OURS: seconds of Knockout for whom the scimitars hit twice; the text has no number

    def begin(self):
        self.flights = {}  # effect -> {enemy: how often it has hit him}
        self.back = 0  # how many the scimitars have gone through on their way back
        self.effect, self.marked = None, 0.0  # what hits now, and what the marks of all whom it hits are worth (the third trait)
        self.blessed = 0.0  # how much stronger Gales' Intendment has made this Cyclone Ablaze

    def empowers(self):
        return (self.BLADES, self.VORTEX) if self.session.feats.passive.get("solar_ready") else ()

    def has(self):
        gale = self.scenery.all.get("gale")
        return [("gale", None, 1, gale.until)] if gale else ()

    @property
    def marks(self):
        return {monster for monster, (until, _) in self.session.feats.death_marks.items() if until > self.now}

    def cast(self, skill, place):
        if skill == self.BLADES:
            self.flights = {effect: hits for effect, hits in self.flights.items() if self.skills.spells.get(effect) not in self.OUT_AND_BACK}
            self.back = 0
        elif skill == self.VORTEX:
            self.blessed = self.take("intendment", count=math.inf) * self.n("t6_02")

    # ---- what the client says of his attacks (cn_tarik.event) ----
    def reaches(self, effect, targets):
        self.effect, spell = effect, self.skills.spells.get(effect)
        shares = [self.n("p3_01") if self.tier(one) < weaponry.ELITE else self.n("p3_02") if self.tier(one) == weaponry.ELITE else self.n("p3_03")
                  for one in targets & self.marks] if self.trait(3) else []
        self.marked = min(self.n("p3_04"), sum(shares))
        if spell in (*self.OUT_AND_BACK, *cn_tarik.CYCLONES, self.SCIMITAR):
            hits = self.flights.setdefault(effect, {})
            for one in targets:
                hits[one] = hits.get(one, 0) + 1
            if len(self.flights) > self.MOST:
                del self.flights[next(iter(self.flights))]
        if spell in self.OUT_AND_BACK:
            self.back += sum(hits[one] == 2 for one in targets)
            for one in targets:
                if sum(flight.get(one, 0) for other, flight in self.flights.items() if self.skills.spells.get(other) in self.OUT_AND_BACK) > 1:
                    self.hold(one, self.KNOCKED)
        elif spell == self.PRISON and "prison" in self.scenery.all:  # OURS: the text does not say so, but the game has the numbers and tells us whom
            self.draw(self.scenery.all["prison"].spot, self.n("s1_04"), targets)
            for one in targets:
                self.hold(one, self.n("s1_11"))

    def moved(self, effect, begins, spot):
        """One of his effects begins here, or it has ended here."""
        spell = self.skills.spells.get(effect)
        if not spot:
            return
        if spell in cn_tarik.CYCLONES and begins and self.trait(2):
            self.draw(spot, self.n("p2_01"))
        elif spell in cn_tarik.CYCLONES and not begins:  # with everybody whom it has caught on its way
            self.draw(spot, only=list(self.flights.pop(effect, ())))
        elif spell == self.PRISON and begins:
            self.barrier("prison", 106, spot, self.n("s1_06"), self.n("s1_03"))

    def returned(self, enhanced):
        """His scimitars are with him again: Gale Barrier."""
        most = round(self.n("a1_14") / self.n("a1_13"))
        through = min(most, self.back)
        self.skills.refund(self.BLADES, through * self.n("a1_13"))
        life = min(self.n("a1_17" if enhanced else "a1_16"), self.n("a1_04" if enhanced else "a1_03") + through * self.n("a1_05"))
        life *= 1 + self.n("t3_01") * self.talent(3)
        seconds = min(self.n("a1_12"), self.n("a1_11") + through)
        self.around(self.traits, life, seconds)
        if self.trait(1):
            for one in self.allies(self.n("p1_01")):
                self.around(one, life * self.n("p1_02"), seconds)

    def around(self, who, life, seconds):
        """The barrier that goes with somebody: it catches the bullets of enemies and makes him faster."""
        who.favor("gale", seconds, pace=self.n("a1_18"))
        who.scenery.barrier("gale", 110, who.session.position, seconds, life, lambda *bullet: None)

    # ---- what it does ----
    def landed(self, monster, skill, spell, base):
        if spell in self.BLAST:
            self.hold(monster, self.n("a2_06"))

    def always(self, monster):
        return self.marked

    def ability(self, monster, skill, spell):
        if skill == self.VORTEX:
            return 1 + self.blessed
        if spell == self.SCIMITAR:  # after a ricochet it hits the same one again
            return (1 - self.n("s1_10")) ** (self.flights.get(self.effect, {}).get(monster, 1) - 1)
        return 1.0

    def dealt(self, monster, amount, how):
        if self.talent(6):
            self.stack("intendment", math.inf, round(self.n("t6_03") / self.n("t6_02")))
