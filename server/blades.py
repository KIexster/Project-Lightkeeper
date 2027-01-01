"""Swords that do more than strike: the shrapnel and the flames of Partridge Sky, and the glow of a sword that has all its energy (docs/upgrades.md).

A heavy attack with Partridge Sky (skill 110005) throws ten splinters (the client's spell 880). Each bursts, and the client reports the bursts together:
prologue.KEY_BURSTS. FixPerkData has no blast damage for the sword; that of a splinter is in BulletData, one bullet for a heavy attack with all the energy
of the sword and one for the others."""
import math
import time

import abilities
import buffs
import combat
import prologue

SPLINTERS = {"aw12s02": (2105, 2104)}  # sword -> its splinters: without and with all the energy
FLAMES, RADIUS = "e20001", 3.0  # how the ground burns, and how far (the client's spell 884)
EVERY = 0.5  # seconds between two burns (BuffInfo 733, GapTime)
APART = 1.5  # OURS: two bursts that are nearer to each other than this light one fire
MOST = 64  # fires of one player at a time; ours. They go by these numbers, too (light)
FULL = "Weapon_swordFull"
SWORD = 12  # WeaponData.gunType
EXOTIC, HEAVY_EXOTIC, HEAVY = 127, 6, 3  # WeaponData.gunQualityType; what a heavy blow takes, see price


def sword(weapon):
    return (combat.table("WeaponData").get(weapon) or {}).get("gunType") == SWORD


def price(weapon, skill):
    """How much ammunition a blow takes, with and without the energy of the sword: 1 for a light one, 6 for a heavy one with an exotic sword and 3 with any
    other. OURS: that 3, after what a player reports. CostBulletNum of the skill has it only for the lightweight sword, and 5 for the others."""
    conf = abilities.info(skill)
    if conf.get("FireType") == abilities.HEAVY:
        return HEAVY_EXOTIC if (combat.table("WeaponData").get(weapon) or {}).get("gunQualityType") == EXOTIC else HEAVY
    return int(conf.get("CostBulletNum", 1))


def splinter(weapon, charged):
    """The bullet of a burst of this sword; None if it throws none."""
    return SPLINTERS[weapon][bool(charged)] if weapon in SPLINTERS else None


def fades(bullet, away):
    """Which share of a blast is left so far from its middle: all of it at first, then less, down to what is left at its edge."""
    first, last = bullet.get("EXPLODE_BEGIN_DECAY_DIS", 1.0), bullet.get("EXPLODE_END_DECAY_DIS", 1.0)
    least, part = bullet.get("EXPLODE_MIN_DECAY_DAMAGE_RATIO", 1.0), away / (bullet.get("boomRange") or math.inf)
    return 1.0 if part <= first or last <= first else max(least, 1 - (part - first) / (last - first) * (1 - least))


class Blades:
    """Of a session's player."""
    def __init__(self, session):
        self.session = session
        self.fires = []  # [where, until when, the uid of the sword]
        self.again, self.number = 0.0, 0
        self.glows = 0
        self.spent = 0  # what the last blow has taken
        self.dull = 1.0  # how much of its damage that blow does: with no ammunition left a light one 0.8 and a heavy one nothing
        self.burning = False  # while the flames hurt somebody

    def reset(self):
        """He comes to another place, or the client makes him anew."""
        self.fires, self.glows = [], 0

    def spend(self, slot, skill):
        """A blow has been struck. With less ammunition than it needs it takes what there is, and is as strong as ever."""
        s = self.session
        ammo, charged = s.ammo[slot], s.perks.heavy and s.perks.charged
        self.spent = min(ammo[2], s.mythics.price(ammo[0], price(ammo[1], skill), charged))
        ammo[2] -= self.spent
        self.dull = 1.0 if self.spent else 1 - abilities.info(skill).get("EmptyBulletDampingRate", 0.0)
        s.show_ammo(slot)

    def light(self, spot, uid, weapon):
        """The splinter of a charged attack has burst: the ground burns."""
        lasts, now = combat.table("BulletData").get(str(splinter(weapon, True)), {}).get("magicfieldTimeout", 5.0), time.monotonic()
        if len(self.fires) >= MOST or any(math.dist(one[0], spot) < APART and one[1] - now > lasts - EVERY for one in self.fires):
            return
        self.fires.append([tuple(spot), now + lasts, uid])
        self.number = (self.number + 1) % MOST
        me = self.session.avatar_id
        if me in self.session.guids:
            self.session.entity_call("SFX.PlayEffectInWorldByServer", f"flames{self.number}", FLAMES, list(spot), [0.0, 0.0, 0.0], lasts, [1.0, 1.0, 1.0],
                                     eid=me)

    def burn(self, monster, uid):
        """What the flames do in half a second. OURS: burnDamageRatio is the share of the sword's own damage that they do in a second."""
        s = self.session
        mine, enemy = s.weapons.get(uid), s.enemies.find(monster)
        if not mine or not enemy:
            return
        x, y, z = s.places.get(monster, enemy.pos)
        hit = {prologue.KEY_HIT_POS: [x, y + 1.0, z]}
        share = combat.table("PerkProData").get(mine["weaponID"], {}).get("perkProParams", {}).get("burnDamageRatio", 0.0) * EVERY
        if hotter := s.perks.of(uid).get("ctaw12s02"):
            share *= 1 + hotter["num_0"]
        near = {combat.KEY_HIT_POS: list(s.position)}  # flames do not get weaker with the distance to him
        amount, _ = s.combat.strength(mine, False, enemy.prefab_id, near, share)
        self.burning = True  # it is not an attack of his: whoever is invisible stays so
        s.damage(monster, hit, amount, how=mine["weaponID"])
        self.burning = False

    def tick(self, now):
        """Ten times a second."""
        full = int(self.session.abilities.sharp)
        if full != self.glows and self.session.avatar_id in self.session.guids:
            self.glows = full
            self.session.set_props(self.session.avatar_id, {FULL: full})
        self.fires = [one for one in self.fires if one[1] > now]
        if not self.fires or now < self.again:
            return
        self.again = now + EVERY
        for monster, place in list(self.session.places.items()):
            fire = next((one for one in self.fires if math.dist(one[0], place) <= RADIUS), None)
            if fire and self.session.monsters.get(monster, 0) > 0:
                if self.session.buffs.on.get((monster, buffs.ABLAZE), 0.0) < now + EVERY:
                    self.session.buffs.show(monster, buffs.ABLAZE, 2 * EVERY + 0.5, every=EVERY)
                self.burn(monster, fire[2])
