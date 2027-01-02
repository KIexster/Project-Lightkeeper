"""What the passives, traits, talents, Weapon Mastery and the halo of each character do in a fight (docs/upgrades.md), as far as it needs a memory: energies,
stacks, what is on an enemy, hits that come later or reach others. traits.py asks the kit of the character that the player is; what only makes a hit
stronger for a while is there.

The numbers are in SkillLiteParamData, what they mean is in the texts of the skills in the game. Ours, for all of them:
- an extra hit comes from the character, so it grows with his skill strength and everything that he deals more, but it does not begin another one;
- what there is to see of an Illusion, clone, drone, flame or barrier is in scenery.py. What it does is here, whether somebody sees it or not;
- an ally is another player in the same place. Every player has enemies of his own here, so what makes an enemy weaker for everybody only counts for
  the one who did it;
- three steps of Weapon Mastery that give "an additional 0.3, 0.6, 1.0" take the place of each other, as those with "increased to" do;
- control (Blind, Confined and so on) counts for common enemies and elites, not for stronger ones;
- all that OURS says."""
import collections
import math
import time

import abilities
import combat
import hotfix
import prologue
import relics
import rewards
import weaponry

ONE, TWO, SUPER = "activeSkill_1", "activeSkill_2", "superAbility"  # Abilities.place
SIGNATURES = ONE, TWO
NEVER = -math.inf
AUTO, SCOUT, LINEAR, SMG, SIDEARM, HAND_CANNON, SHOTGUN, SNIPER, BOW, BLADE, LIGHT_GRENADES, ROCKETS, CROSSBOW = (
    1, 3, 5, 6, 7, 8, 9, 10, 11, 12, 14, 15, 20)  # WeaponData.gunType
GRENADES = 13
PASSIVE_SLOT = 90  # FireType of a passive skill: its slot has his energy
# role: {skill: (FireType, what he begins with)}. The most is in SkillInfo. That of Estela is in corruption.py
ENERGIES = {
    "h103": {221: (PASSIVE_SLOT, 0.0)},  # Gwynn: Void Spirits
    "h104": {1980: (1980, 0.0), 2851: (2851, 0.0)},  # Tan-2: Flare of Duskstar and of Dawnstar
    "h109": {2619: (PASSIVE_SLOT, 0.0)},  # Rossi-11
    "h115": {1399: (PASSIVE_SLOT, 0.0)},  # Ikora, the Hidden: Annihilating Light
    "h204": {226: (PASSIVE_SLOT, 0.0)},  # Jolder: Rage
    "h206": {1643: (PASSIVE_SLOT, 0.0)},  # Maru: Resonance
    "h210": {1131: (PASSIVE_SLOT, 0.0)},  # Cassian: Sacred Flame
    "h301": {935: (PASSIVE_SLOT, 0.0)},  # Siorra: Night Energy
    "h303": {3095: (PASSIVE_SLOT, 48.0)},  # Jaren: Stag Totem
    "h308": {308001: (PASSIVE_SLOT, 0.0)},  # Wolf: Lupine Nature
    "h309": {230: (PASSIVE_SLOT, 0.0)},  # Helhest: Data Fragments
    "h310": {734: (PASSIVE_SLOT, 0.0)},  # Umeko: Shadow Energy
    "h312": {838: (PASSIVE_SLOT, 0.0)},  # Efrideet: Competitive Advantage
}
# role: {skill: (how many uses it holds, what makes it so many: a talent (1-6), a trait (-1 to -3) or the halo (11-17), how many then)}
CHARGES = {
    "h103": {218: (1, 2, "103_t2_02")},
    "h105": {1652: (1, 1, "105_t1_02"), 205: (1, -3, "105_t1_02")},
    "h108": {2029: (1, 13, 2)},
    "h109": {2621: (2, 0, None)},
    "h115": {1414: (1, 1, "115_t1_01"), 1415: ("115_b1_11", 0, None)},
    "h202": {1779: (1, 2, 2)},
    "h205": {2522: (1, 1, 2)},
    "h206": {1632: (1, 1, 2)},
    "h211": {1387: ("211_a1_06", 0, None)},
    "h301": {979: (2, 0, None)},
    "h303": {1895: (2, 0, None)},
    "h305": {1627: (1, 1, "305_t1_01")},
    "h309": {1055: ("309_a1_21", 1, "309_t1_01"), 1060: ("309_a1_21", 1, "309_t1_01")},
    "h310": {737: (3, 0, None)},
    "h311": {452: (1, 6, 2)},
    "h312": {855: (2, 0, None)},
}
# role: {what he or an enemy has, a name in Kit.stacks or in Traits.until: (its row of the client's SkillLite/BuffInfo, the most of it)}. So the client shows
# the icon, the time and the number, and how somebody looks: many of them have an effect or a material of their own. What is not here has no row there that
# says the same. For all of them (Kit.notices): "held", "slowed", "corrupt" and "weakened" are enemies, "shield" is an Overshield, "full" is his energy at its most, "form" his Super
NOTICES = {
    "h102": {"rebirth": (1298, 16), "gravity": (2485, 1), "held": (2570, 1), "shield": (2299, 1)},  # Neutron Rebirth, Gravity Susceptibility
    "h103": {"rending": (3563, 1), "steady": (3564, 1), "piercing": (995, 1), "omen": (1620, 6), "held": (2569, 1), "shield": (335, 1),
             "form": (249, 1)},  # Rending Wound, less damage, Penetrating Shot, Void Waltz
    "h104": {"phosphorus": (1334, 1), "dark": (3544, 1), "radiant": (3541, 1), "scorch": (1182, 1), "dawning": (1390, 1), "white": (1095, 1), "red": (1096, 1),
             "corrupt": (2060, 1), "shield": (1644, 1)},  # Phosphorus, Dark, Radiant, Scorched, Dawnlight: in the flames of Sunrise
    "h105": {"joy": (476, 1), "fusion": (1867, 1), "held": (2960, 1), "slowed": (948, 1)},  # Mint's Joy, Light Fusion
    "h108": {"resonance": (3538, 40), "misfortune": (164, 1), "corrupt": (2060, 1)},
    "h109": {"weave": (1064, 3), "held": (2871, 1), "shield": (1925, 1)},  # Weave
    "h115": {"annihilation": (2188, 1), "volatile": (2261, 2), "chain": (2913, 1), "ready": (2390, 1), "held": (2628, 1),
             "shield": (2299, 1)},  # Void Annihilation, Volatile Energy, Void Chain
    "h202": {"blind": (970, 1)},  # Blind
    "h204": {"starlight": (163, 10), "runs": (1088, 1), "indomitable": (2149, 1), "lit": (1142, 1), "bloom": (1030, 1), "weakened": (1796, 1),
             "shield": (334, 1)},  # Starlight, Acceleration, Unstoppable, Blades of Starlight, Blooming Flower
    "h205": {"aftermath": (2358, 3), "instinct": (1771, 3), "held": (442, 1), "infused": (1895, 1)},  # Aftermath, Mighty Instinct
    "h206": {"engulfs": (484, 1), "split": (1586, 1), "shield": (773, 1), "weakened": (1796, 1)},  # Acceleration, Explosive Resonance
    "h207": {"scorched": (650, 8), "ember": (1540, 3), "weakened": (1795, 1)},  # Scorched, Ember
    "h210": {"judged": (1702, 15), "stigmata": (1723, 1), "bright": (1662, 1), "silver": (1831, 5), "washed": (1691, 1)},  # Judgment, less damage near a
    # Sacred Flame, Silver Bullets, immune
    "h211": {"blind": (970, 1), "engraved": (2631, 2)},
    "h301": {"corrupt": (2061, 1)},
    "h303": {"stag": (584, 1), "welling": (1395, 8), "wanted": (3579, 1), "odds": (1562, 1), "full": (3164, 1), "runs": (1386, 1), "evades": (574, 1),
             "duel": (865, 6), "held": (572, 1)},  # Stag Protection, Welling Light, Wanted Mark, Against the Odds, the totem is whole, the two of his
    # Evasion, the mark of a duel
    # The row 200, with the same name, brings the Void look of Umeko: on Ning Fei it would hide the Arc of buffs.LOOKS
    "h305": {"hidden": (2094, 1), "seen": (586, 1), "beside": (1217, 1), "guarded": (1396, 1), "slowed": (1296, 1),
             "corrupt": (2059, 1)},  # Invisibility and Acceleration,
    # Phantom Strike Damage Bonus, Acceleration, less damage, Arc Tremor
    "h308": {"dash": (999, 1), "bar": (892, 1), "shield": (1212, 1), "corrupt": (2060, 1)},  # Wolf's Dash; and with the second the client draws the bar of Lupine Nature
    "h309": {"salvo": (1919, 12), "wind": (1362, 1), "deployed": (1956, 1), "residue": (2183, 4), "recovery": (514, 4), "analysis": (389, 1),
             "overclocked": (216, 1), "supply": (1948, 1), "held": (1344, 1)},  # Salvo, Agile Step, Drone Damage Bonus, Arc Residue, Arc Recovery, Scan
    # Analysis, Overclocked Shot, supplies are on their way
    "h310": {"curse": (716, 4), "voidstep": (717, 1), "spite": (1216, 1), "array": (1372, 1), "best": (1374, 1), "lights": (1021, 12), "slowed": (1373, 1),
             "held": (2569, 1)},  # Shadow's Curse, Voidstep, Spite Entanglement, Void Healing, that at its best, Redeeming Light
    "h311": {"intendment": (2519, 5), "held": (3426, 1), "shield": (1339, 1), "gale": (2530, 1)},  # Gales' Intendment, Gale Barrier
    "h312": {"playing": (1299, 1), "hunting": (1279, 1), "charged": (3080, 6), "held": (1292, 3)},  # Hunting Mode, its look, the energy of the second talent
}
GLOW = {9: 1724, 10: 3506}  # button -> the row of BuffInfo with which the client shows that the ability on it is empowered (LogicEffect.ShowButtonEnhancementEffect)
TWINS = {1055: 1060, 1060: 1055}  # two skills that share their uses: the drones of Helhest
GAP, STEPS, EVERY = 1.5, 4, 0.1  # OURS: metres from the middle where somebody comes to rest who is pulled there; in so many moves, so many seconds apart
STEEP = 3.0  # OURS: metres of height over which nobody is pulled
PASS = 8.0  # OURS: metres to his own barrier for a shot to go through it
RIFT = 2.0  # OURS: how near an enemy is that touches something


def number(name, level=1):
    if not isinstance(name, str):
        return name or 0.0
    return abilities.number("@" + name, level) or 0.0


def charges(role, skill, has):
    """How many uses of this skill he can save up. has(which): whether he has the talent, or the trait if it is less than 0."""
    base, which, then = CHARGES.get(role, {}).get(skill, (1, 0, None))
    return max(1, int(number(then if which and has(which) else base)))


def kind_of(weapon):
    return combat.table("WeaponData").get(weapon, {}).get("gunType")


class Kit:
    """What every character has, and nothing more for one without a class of his own."""
    def __init__(self, traits):
        self.traits, self.session, self.role = traits, traits.session, traits.role
        self.amounts = {skill: begin for skill, (_, begin) in ENERGIES.get(self.role, {}).items()}
        self.noted = {}  # (who, buff) -> what the client shows of it: how many, until when
        self.drawn, self.space, self.surely = {}, None, NEVER  # ability -> (its button, the picture on it now); see repaint
        self.glows = {}  # button -> what was on it when the client was told that it glows
        self.told = {}  # skill -> what the client knows of its energy
        self.stacks = {}  # (what, enemy or None) -> [how many, until when]
        self.fields = []  # [when it does something again, every how many seconds, until when, what]
        self.casts = collections.Counter()  # skill -> how often he has used it
        self.done = set()  # what is only there once for a use
        self.deep = False  # one of our own hits is on its way
        self.held = {}  # enemy -> until when he cannot do anything
        self.slowed = {}  # enemy -> [how much slower he is, until when]
        self.corrupted = {}  # enemy -> until when he is Corrupt
        self.weakened = {}  # enemy -> until when he has Suppression
        self.last = NEVER  # when he has hit somebody last
        self.ready = {}  # what -> from when on it is there again
        self.offered = {}  # skill -> [the one that has its button now, until when]
        self.repeats = {}  # skill -> [since when, the energy that it had then, what another use of it does]
        self.waits = {}  # skill -> [until when it waits for its place, what is done there]
        self.blew = NEVER  # when the last attack of his Super was
        self.begin()

    def begin(self):
        """What a character has besides."""

    # ---- short names ----
    @property
    def now(self):
        return time.monotonic()

    @property
    def step(self):
        """How many steps of Weapon Mastery."""
        return self.traits.mastery

    @property
    def fight(self):
        return self.session.combat

    @property
    def skills(self):
        return self.session.abilities

    @property
    def fighting(self):
        return self.now - max(self.last, self.fight.hurt) < combat.HEALTH_AFTER

    def n(self, name):
        """One of his numbers. What grows with the level of an ability is at the level that he has."""
        return self.skills.number(f"@{self.role[1:]}_{name}")

    def talent(self, which):
        return self.traits.talent(self.role, which)

    def trait(self, which):
        return self.traits.trait(self.role, which)

    def halo(self, which=0):
        return self.traits.level([*relics.HALO][which]) > 0

    def steps(self, *names):
        """The number of the step that he has: one name for each, "" for none."""
        return self.n(names[self.step - 1]) if self.step and names[self.step - 1] else 0.0

    def place(self, skill):
        return self.skills.place(skill)

    def heal(self, amount):
        return self.fight.heal(amount)

    # ---- time ----
    def cooled(self, what, seconds):
        """Whether it is there again. From now on it is gone for so long."""
        if self.now < self.ready.get(what, NEVER):
            return False
        self.ready[what] = self.now + seconds
        return True

    def once(self, what, skill):
        """Whether this is the first time since he has used the skill."""
        key = what, self.casts[skill]
        if key in self.done:
            return False
        self.done = {one for one in self.done if one[0] != what} | {key}
        return True

    def later(self, seconds, do):
        self.fields.append([self.now + seconds, 0.0, NEVER, do])

    def every(self, step, seconds, do):
        self.fields.append([self.now + step, step, self.now + seconds + 0.01, do])

    # ---- stacks ----
    def many(self, what, who=None):
        count, until = self.stacks.get((what, who), (0, NEVER))
        return count if until > self.now else 0

    def left(self, what, who=None):
        return max(0.0, self.stacks.get((what, who), (0, NEVER))[1] - self.now)

    def stack(self, what, seconds, most=1, who=None, more=1):
        """More of it, all of them for so long from now on. Returns how many there are."""
        count = min(most, self.many(what, who) + more)
        self.stacks[what, who] = [count, self.now + seconds]
        return count

    def take(self, what, who=None, count=1):
        """Uses some of them up. Returns how many there were to take."""
        had = self.many(what, who)
        if had <= count:
            self.stacks.pop((what, who), None)
        else:
            self.stacks[what, who][0] -= count
        return min(had, count)

    def prolong(self, what, seconds, who=None, most=math.inf):
        if self.many(what, who):
            self.stacks[what, who][1] = min(self.now + most, self.stacks[what, who][1] + seconds)

    # ---- what one sees (scenery.py), and the others ----
    @property
    def scenery(self):
        return self.traits.scenery

    def barrier(self, key, shield, spot, seconds, life, end=None, yaw=None):
        """One that stops the bullets of enemies. shield: SkillShieldInfo."""
        return self.scenery.barrier(key, shield, spot, seconds, life, lambda *bullet: self.blocked(key, *bullet),
                                    self.session.yaw if yaw is None else yaw, end)

    def put_up(self, skill, show, seconds=2.5):
        """The client says where something of a skill is, soon after its use (Traits.told): show(spot, yaw). If it does not, it is where he expects it:
        show(None, yaw)."""
        self.waits[skill] = [self.now + seconds, show]

    def pressed(self, skill):
        """The button of a skill goes down. cast comes later, when its use counts (Abilities.phase)."""

    def steady(self):
        """Whether a hit does not interrupt how his health and shield come back."""
        return False

    def let_go(self, skill):
        """The client says that the use of a skill is over."""

    def charged(self, skill, seconds):
        """The client says how long he has held the button of a skill, before what it does begins."""

    def lands(self, spell, spot):
        """The client says where an effect of his begins, as the blast of what he has thrown."""

    def flies(self, spell, start, way):
        """An effect of his begins here and goes that way, a unit vector."""

    def event(self, number):
        """A SkillEvent of the client, by its number."""

    def placed(self, skill, spot, yaw):
        if skill in self.waits:
            self.waits.pop(skill)[1](spot, self.session.yaw if yaw is None else yaw)

    def allies(self, radius, center=None):
        """The traits of the other players around a point, or around him."""
        center = center or self.session.position
        return [one.traits for one in self.session.others.seen() if not one.combat.dead and math.dist(one.position, center) <= radius]

    def party(self, radius, center=None):
        """The same with himself, if he is there."""
        here = center is None or math.dist(center, self.session.position) <= radius
        return [*[self.traits] * here, *self.allies(radius, center)]

    # ---- enemies ----
    def spot(self, monster):
        return self.session.places.get(monster)

    def tier(self, monster):
        return self.traits.tier(monster)

    def foes(self):
        """Everybody that can be hurt, the boss, too."""
        return [e for group in self.session.enemies.near() for e in group.members if self.session.monsters.get(e.eid, 0) > 0 and not e.immune]

    def near(self, center, radius, skip=(), most=None):
        """The enemies around a point, the nearest first."""
        if center is None:
            return []
        found = sorted((math.dist(center, e.pos), n, e.eid) for n, e in enumerate(self.foes()) if e.eid not in skip)
        return [eid for away, _, eid in found if away <= radius][:most]

    def power(self, monster, skill=None):
        """How much harder his own hits are."""
        return self.fight.skilled(self.place(skill) if skill else None) * (1 + self.traits.always(monster))

    def deal(self, monster, amount, skill):
        """A hit of ours. skill: whose it is. It does not begin another one of the same kind."""
        spot = self.spot(monster)
        if spot is None or amount <= 0 or self.session.monsters.get(monster, 0) <= 0:
            return
        before, self.deep = self.deep, True
        try:
            self.session.damage(monster, {prologue.KEY_HIT_POS: [spot[0], spot[1] + 1.0, spot[2]]}, amount, how=skill)
        finally:
            self.deep = before

    def strike(self, monster, amount, skill, place=None):
        """The same with a number of a skill, which grows with him. place: the ability with which it grows."""
        self.deal(monster, amount * self.power(monster, place), skill)

    def minion(self, monster, amount, skill, place=None):
        """The same for a hit of one of his Summons."""
        self.strike(monster, amount * self.session.feats.minion(monster), skill, place)

    def blast(self, center, radius, amount, skill, place=None, skip=(), most=None):
        """All enemies around a point. Returns them."""
        found = self.near(center, radius, skip, most)
        for monster in found:
            self.strike(monster, amount, skill, place)
        return found

    def ahead(self, length, width):
        """The enemies on the line that he looks along."""
        return [monster for monster, _ in self.along(self.session.position, self.session.yaw, length, width)]

    def along(self, spot, yaw, length, width):
        """The enemies on a line, and how far away from its beginning each one is."""
        (x, _, z), found = spot, []
        for enemy in self.foes():
            dx, dz = enemy.pos[0] - x, enemy.pos[2] - z
            along, aside = dx * math.sin(yaw) + dz * math.cos(yaw), dx * math.cos(yaw) - dz * math.sin(yaw)
            if 0 <= along <= length and abs(aside) <= width:
                found.append((enemy.eid, along))
        return found

    def before(self, metres):
        """The point so far in front of him."""
        x, y, z = self.session.position
        return x + metres * math.sin(self.session.yaw), y, z + metres * math.cos(self.session.yaw)

    def hold(self, monster, seconds):
        """The enemy cannot attack or walk: Blind, Knockout, Suppression, Confined."""
        enemy = self.session.enemies.find(monster)
        if enemy is None or seconds <= 0 or self.tier(monster) > weaponry.ELITE or enemy.walker or enemy.led:
            return False
        if getattr(enemy, "dazed", 0.0) and monster not in self.held:  # it is so already, by its shield
            return True
        until = self.now + seconds
        if monster not in self.held and enemy.way:
            self.session.enemies.stop(enemy, True)
        self.held[monster] = enemy.dazed = max(until, self.held.get(monster, NEVER))
        return True

    def slow(self, monster, share, seconds):
        """The enemy walks and runs so much slower."""
        had, until = self.slowed.get(monster, (0.0, NEVER))
        self.slowed[monster] = max(share, had if until > self.now else 0.0), self.now + seconds

    def corrupt(self, monster, seconds):
        """Corrupt: he takes more damage from everybody (Traits.frail) and gets no health back."""
        enemy = self.session.enemies.find(monster)
        if enemy and seconds > 0:
            self.corrupted[monster] = until = max(self.corrupted.get(monster, NEVER), self.now + seconds)
            enemy.corrupt = max(getattr(enemy, "corrupt", NEVER), until)

    def suppress(self, monster, seconds):
        """Suppression: his hits hurt less, whoever they reach (Combat.harder)."""
        enemy = self.session.enemies.find(monster)
        if enemy and seconds > 0:
            self.weakened[monster] = until = max(self.weakened.get(monster, NEVER), self.now + seconds)
            enemy.suppressed = max(getattr(enemy, "suppressed", NEVER), until)

    def drag(self, monster):
        """How fast an enemy still is."""
        share, until = self.slowed.get(monster, (0.0, NEVER))
        return 1 - share if until > self.now else 1.0

    def movable(self, monster):
        """An enemy who can be pulled, or None: bosses, tanks and who is led somewhere stay."""
        enemy = self.session.enemies.find(monster)
        return None if enemy is None or self.tier(monster) > weaponry.ELITE or enemy.walker or enemy.led else enemy

    def draw(self, center, radius=math.inf, only=None, gap=GAP):
        """Enemies are pulled to a place: those around it, or only these. Bosses, tanks and who is led somewhere stay."""
        if center is None:
            return
        center = tuple(center)
        for monster in self.near(center, radius) if only is None else only:
            enemy = self.movable(monster)
            if enemy is None or abs(enemy.pos[1] - center[1]) > STEEP:
                continue
            away = math.dist(enemy.pos, center)
            if away <= gap:
                continue
            if enemy.way:
                self.session.enemies.stop(enemy, True)
            start, end = list(enemy.pos), [a + (b - a) * (away - gap) / away for a, b in zip(enemy.pos, center)]

            def move(part, monster=monster, start=start, end=end):
                if (now := self.session.enemies.find(monster)) and self.session.monsters.get(monster, 0) > 0:
                    self.session.enemies.put(now, [a + (b - a) * part for a, b in zip(start, end)])
            for n in range(1, STEPS + 1):
                self.later(EVERY * n, lambda part=n / STEPS, move=move: move(part))

    # ---- his own energy ----
    @property
    def energy(self):
        return next(iter(self.amounts.values()), 0.0)

    def full(self, skill=None):
        skill = skill or next(iter(self.amounts), 0)
        return float(abilities.number(abilities.info(skill).get("maxEnergy"))) or 100.0

    def share(self):
        """How full it is: 0 to 1."""
        return self.energy / self.full()

    def gain(self, more, skill=None):
        """Returns what there was no room for."""
        skill = skill or next(iter(self.amounts))
        want = self.amounts[skill] + more
        self.amounts[skill] = max(0.0, min(self.full(skill), want))
        return max(0.0, want - self.full(skill))

    def slots(self):
        """What the client has to know of it: {FireType: (skill, how much, the most)}."""
        return {kind: (skill, float(self.amounts[skill]), self.full(skill)) for skill, (kind, _) in ENERGIES.get(self.role, {}).items()
                if abilities.info(skill)}

    def show(self):
        """Tells the client what has changed."""
        s = self.session
        known = s.abilities.known.get("Slot_slotData")
        if not known or s.avatar_id not in s.guids:
            return
        for kind, (skill, amount, _) in self.slots().items():
            slot = known.get(kind)
            if slot and slot["skillID"] == skill and self.told.get(skill) != amount:
                self.told[skill] = amount
                slot.update(curEnergy=amount, refreshTime=time.time())
                for key in ("curEnergy", "refreshTime"):
                    s.set_attr(s.avatar_id, ["Slot_slotData", kind, key], slot[key])
                s.entity_call("Slot.UpdateSlot", [kind], True, eid=s.avatar_id)

    def has(self):
        """What there is besides the stacks and Traits.until for the client to show: (name, enemy or None, how many, until when)."""
        return ()

    def empowers(self):
        """The abilities that his passive makes stronger if he uses them now."""
        return ()

    def glowing(self):
        """{button: what is on it}: those that glow. A stand-in (offer) has the button of the skill."""
        known = self.skills.known.get("SkillLite_skillData") or {}
        found = {}
        for skill in self.empowers():
            one = self.offered.get(skill, [skill])[0]
            button = (known.get(one) or {}).get("button")
            if button in GLOW:
                found[button] = one, bool(self.skills.form)
        return found

    def pictures(self):
        """{ability: the picture that its button has now instead of its own}."""
        return {}

    def repaint(self):
        """The client puts these pictures on the buttons. In a new place it knows nothing of them, and it may not have its buttons yet: once more a bit later."""
        s = self.session
        if s.avatar_id not in s.guids:
            return
        if self.space is not s.buffs.on:  # a new one whenever the client makes the player anew
            self.space, self.drawn, self.surely = s.buffs.on, {}, self.now + 4.0
        elif self.surely < self.now:
            self.drawn, self.surely = {}, math.inf
        known = self.skills.known.get("SkillLite_skillData") or {}
        wanted = {skill: (known[skill]["button"], icon) for skill, icon in self.pictures().items() if "button" in (known.get(skill) or {})}
        for skill in {**self.drawn, **wanted}:
            if self.drawn.get(skill) != (new := wanted.get(skill)):
                button, icon = new or (self.drawn[skill][0], None)
                hotfix.send(s, hotfix.picture(skill, button, icon))
        self.drawn = wanted

    def notices(self):
        """{(who, buff): (how many, until when, the most)}: what the client has to show now."""
        rows, me, now = NOTICES.get(self.role, {}), self.session.avatar_id, self.now
        held = [(what, who or me, count, until) for (what, who), (count, until) in self.stacks.items()]
        held += [("held", who, 1, until) for who, until in self.held.items()] + [("slowed", who, 1, until) for who, (_, until) in self.slowed.items()]
        held += [("corrupt", who, 1, until) for who, until in self.corrupted.items()]
        held += [("weakened", who, 1, until) for who, until in self.weakened.items()]
        held += [("shield", me, 1, max(until for until, _ in parts))] if (parts := self.session.overshield.parts) else []
        held += [("full", me, 1, math.inf)] if self.amounts and self.energy >= self.full() else []
        held += [("form", me, 1, self.skills.until)] if self.skills.form else []
        held += [(what, me, 1, until) for what, until in self.traits.until.items()] + [(what, who or me, *rest) for what, who, *rest in self.has()]
        return {(who, rows[what][0]): (int(count), until, rows[what][1]) for what, who, count, until in held if what in rows and count >= 1 and until > now}

    def notify(self):
        """Tells the client what has changed. A time that only gets a little longer all the time is told about once a second."""
        buffs, found, lit = self.session.buffs, self.notices(), self.glowing()
        for button, what in lit.items():
            key = self.session.avatar_id, GLOW[button]
            found[key] = 1, math.inf, 1
            if self.glows.get(button) != what:  # another ability on a button puts its glow out
                self.noted.pop(key, None)
        self.glows = lit
        for key, (count, until, most) in found.items():
            had = self.noted.get(key)
            if not had or key not in buffs.on or had[0] != count or (until != had[1] and abs(until - had[1]) > 1.0):
                self.noted[key] = count, until
                buffs.show(*key, until - self.now, count, most)
        for key in [key for key in self.noted if key not in found]:
            del self.noted[key]
            buffs.hide(*key)
        self.repaint()

    def silence(self):
        """Somebody else begins."""
        for skill, (button, _) in self.drawn.items():
            hotfix.send(self.session, hotfix.picture(skill, button, None))
        self.drawn = {}
        for key in self.noted:
            self.session.buffs.hide(*key)
        self.noted = {}

    # ---- his buttons ----
    def offer(self, skill, other, seconds=math.inf):
        """Another skill is on the button of this one, for so long or until it is used."""
        self.offered[skill] = [other, self.now + seconds]
        self.arrange()
        self.skills.refund(other, 1.0)

    def repeat(self, skill, do):
        """As long as what it has made is there he can use the same skill once more, which does something else. The client lets him if it has its energy."""
        kind = abilities.info(skill)["FireType"]

        def give():
            self.repeats[skill] = self.now, self.skills.energy(kind), do
            self.skills.refund(skill, 1.0)
        self.later(0.05, give)  # when this use has cost its energy

    def repeated(self, skill):
        """Whether this use of the skill is that second one."""
        if skill not in self.repeats:
            return False
        do = self.repeats[skill][2]
        self.settle(skill)
        do()
        return True

    def settle(self, skill):
        """It is over: the skill has what it would have by now."""
        if skill in self.repeats:
            since, had, _ = self.repeats.pop(skill)
            slot = self.skills.known["Slot_slotData"][abilities.info(skill)["FireType"]]
            self.skills.recharge(skill, min(slot["maxEnergy"], had + slot["rateData"]["base"]["rate"] * (self.now - since)))

    def withdraw(self, skill):
        if skill in self.offered:
            other, _ = self.offered.pop(skill)
            self.arrange(others=(skill, other))

    def arrange(self, made=None, others=()):
        """Says so to the client. made: the skills that he is about to get (Abilities.hold), which nobody has told it."""
        known = (self.skills.known if made is None else made).get("SkillLite_skillData") or {}
        want = {others[1]: 0, others[0]: abilities.info(others[0]).get("buttonEnum", 0)} if others else {}  # first off the button, then the other on it
        for skill, (other, _) in self.offered.items():
            want.update({skill: 0, other: abilities.info(skill).get("buttonEnum", 0)})
        if not all(skill in known for skill in want):
            return
        for skill, button in want.items():
            if known[skill]["button"] != button:
                known[skill]["button"] = button
                if made is None:
                    self.skills.set("SkillLite_skillData", skill, "button", value=button)
        if made is None and want and self.session.avatar_id in self.session.guids:
            self.session.entity_call("Slot.UpdateSlot", [abilities.info(skill)["FireType"] for skill in want], True, eid=self.session.avatar_id)

    # ---- his weapons ----
    def refill(self, share=1.0, slots=None, over=1.0):
        """Bullets go from the reserve into the magazine. over: how much of the magazine can be in it."""
        for slot in slots or [self.session.slot]:
            if slot in self.session.ammo:
                _, weapon, loaded, reserve = self.session.ammo[slot]
                size = prologue.magazine(weapon)[0]
                more = max(0, min(math.ceil(size * share), int(size * over) - loaded, reserve))
                self.session.ammo[slot][2:] = loaded + more, reserve - more
                if more:
                    self.session.feats.refilled()
                self.session.show_ammo(slot)

    # ---- what a character does with it: nothing here ----
    def always(self, monster):
        """How much more everything hurts this enemy."""
        return 0.0

    def shot(self, monster, weapon, weak):
        """The part of Weapon Mastery that is so much of the shot."""
        return 0.0

    def reaches(self, effect, targets):
        """An attack has reached these enemies: before the first of them is hurt."""

    def ability(self, monster, skill, spell):
        """What an ability costs: a factor."""
        return 1.0

    guard = 0.0  # how much of a hit does not get through to him
    healing = 0.0
    precise = 0.0  # how much more a precise hit does
    overclocked = False  # whether the next shots are the ones of Overclocked Shot
    pace = 0.0  # how much faster he is: walking, reloading, shooting. The client itself makes him faster in his Super
    reloads = 0.0
    rate = 0.0
    draws = 0.0  # so much less time for the charge of a Linear Fusion Rifle and for a bow

    def swing(self, weapon):
        """The same for the blows of a sword."""
        return 0.0

    def cast(self, skill, place):
        """He uses an ability."""

    def blow(self, skill):
        """An attack of his Super."""

    def sparing(self, share):
        """This attack of his Super takes so much less of its energy. OURS: here the energy runs out by time, so he gets that share of the time since the
        last attack back; of a second at most."""
        passed, self.blew = min(1.0, self.now - self.blew), self.now
        if self.skills.form:
            self.skills.prolong(share * passed / self.skills.form["keepEnergy"])

    def struck(self, monster, weapon, weak, amount, pellets):
        """A hit with a weapon has cost so much."""

    def landed(self, monster, skill, spell, base):
        """A hit with an ability."""

    def killed(self, monster, how):
        """An enemy is dead, by whatever of his."""

    def seen(self):
        """The client has ended his invisibility: he has shot or used something."""

    def torso(self, monster):
        """Whether any hit of a weapon counts as a precise one for this enemy."""
        return False

    def dealt(self, monster, amount, how):
        """Anything of his has cost an enemy so much."""

    def absorb(self, damage):
        """What of a hit gets past something that catches it."""
        return damage

    def draws_fire(self, key):
        """Whether enemies go for this thing of his (lures.py)."""
        return False

    def taunts(self, key):
        """How many enemies must go for it, and from how many metres on."""
        return 0, 0.0

    def resists(self, key):
        """The share of a hit that it does not take."""
        return 0.0

    def felled(self, key):
        """It has no health left. Whether it stays all the same."""
        return False

    def blocked(self, key, enemy, damage, skill, session):
        """A bullet has hit a barrier of his. session: that of the player at whom somebody shot. The health of the barrier is in scenery.py."""

    def wounded(self, monster, share):
        """A hit has cost him this share of his health and shield."""

    def reloaded(self, slot):
        """He has reloaded."""

    def second(self):
        """Once a second."""

    def tick(self, now):
        for monster, until in list(self.held.items()):
            if now >= until:
                del self.held[monster]
                enemy = self.session.enemies.find(monster)
                if enemy and enemy.dazed <= until:
                    enemy.dazed = 0.0
        for one in list(self.fields):
            while now >= one[0] and one in self.fields:
                again, step, until, do = one
                if step and again + step <= until:
                    one[0] += step
                else:
                    self.fields.remove(one)
                do()
        for skill, (_, until) in list(self.offered.items()):
            if now >= until:
                self.withdraw(skill)
        for skill, (until, _) in list(self.waits.items()):
            if now >= until:
                self.placed(skill, None, None)
        if self.cooled("second", 1.0):
            self.second()
            self.stacks = {key: one for key, one in self.stacks.items() if one[1] > now}
        self.show()
        self.notify()


KITS = {}


def kit(role):
    def add(cls):
        KITS[role] = cls
        return cls
    return add


def of(traits):
    return KITS.get(traits.role, Kit)(traits)


import kits_hunters  # noqa: E402,F401
import kits_titans  # noqa: E402,F401
import kits_warlocks  # noqa: E402,F401
