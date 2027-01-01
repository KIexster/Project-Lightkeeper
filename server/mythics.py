"""The perks of mythic weapons that wait for more than a number: native ones (PerkItemData, also enhanced) and the lines of their perk upgrades, with
that of the perk that a weapon always has (WeaponData.resonancePerk: ot104resonance03). perks.py tells what happens, as it does upgrades.py.

What each does is from its text (perkBaseDesc), the numbers are its own: descParam ("num_0") and what the real server calculates with (perkProParams,
"ratio"). The lines for allies count those that perks.Perks.company finds: 169, 291, 386, 404, 633 and ot109.

OURS, where the text has no number: see the constants, and "OURS" further down."""
import collections
import math
import random
import time

import combat
import handling
import perks

STRONG, ELITE = 3, 2  # MonsterPrefab.numericTier
QUICK = 5.0  # seconds between two kills "in a row" (keepKillTime of ot109resonance01)
HEAT, COOLS = 0.5, 0.2  # OURS, 375: seconds without a shot until the rate falls, and how long each step takes
SCATTERED = 2.0  # OURS, 154resonance: the small bombs that track reach so many times as far
WARHEADS = 4.0  # OURS, 383: metres, for a gun without a boomRange
RUNS = 5.5  # OURS, ot103resonance01: metres a second that are a run
CRACKS = 1.5  # OURS, 631resonance: a precise hit counts as so many
SIPS = 1  # OURS, 624resonance: bullets for the heavy weapon with each precise hit
SWING = "SwingSpeedUpRatio"  # a share
FOES = "Fallen", "Cabal"  # ot104resonance: Property.race


def own(weapon):
    """The upgrade line of the perk that all weapons of this kind have. A mythic weapon has it when it is adept."""
    line = combat.table("WeaponData").get(weapon.get("weaponID"), {}).get("resonancePerk")
    if line and any((weapon.get("resonancePerk") or {}).values()) and perks.SUFFIX.sub("", line) == perks.SUFFIX.sub("", weapon.get("masterWorkPerk") or ""):
        return line


def well(one):
    """Which share of his health a teammate has."""
    return 0.0 if one.combat.dead else one.combat.life.get("hp", 0.0) / max(1.0, one.combat.full.get("hp", 1.0))


class Mythics:
    """Of the weapons that a session's player has with him."""
    def __init__(self, session):
        self.session = session
        self.reset()

    def reset(self):
        """He comes to another place."""
        self.until = {}  # (uid, what) -> until when it holds
        self.count = collections.Counter()  # (uid, what) -> what a reload does not take away
        self.marked = {}  # enemy -> (until when, how much more both weapons hurt it): 369
        self.seeds = collections.defaultdict(list)  # uid -> [(place, how much, enemy)]: 383
        self.wounded = set()  # (uid, enemy): 659
        self.pierced = set()  # (uid, enemy): it has had a precise hit
        self.soon = []  # (when, what to do)
        self.whole, self.most = None, collections.Counter()  # whom all pellets of the last shot have hit; weapon -> most pellets seen
        self.blow = {}  # what the heavy blow of now has taken with it
        self.parrying, self.sharp = None, None  # the parry that he holds; since when the sword is full
        self.kills, self.path, self.ran, self.rate = [], None, 0.0, 1.0

    # ---- small things ----
    def lasts(self, uid, what):
        return self.until.get((uid, what), perks.NEVER) > time.monotonic()

    def hold(self, uid, what, seconds):
        self.until[uid, what] = time.monotonic() + seconds

    def later(self, seconds, what):
        self.soon.append((time.monotonic() + seconds, what))

    def back(self, slot, number=1):
        """Bullets come back into the magazine, from nowhere."""
        self.session.perks.load(slot, number, free=True)

    def spared(self, slot):
        """The bullet of this shot comes out of the reserve."""
        ammo = self.session.ammo[slot]
        if ammo[3] > 0:
            ammo[2:] = ammo[2] + 1, ammo[3] - 1
            self.later(0, lambda: self.session.show_ammo(slot, reloaded=True))

    def base(self, uid):
        """What a plain hit of a weapon does."""
        weapon = self.session.weapons[uid]
        return combat.weapon(weapon["weaponID"])[1].get("maxHitDamageMonster", 25.0) * combat.better(weapon)

    def ills(self, uid, monster):
        """How many bad things an enemy suffers from (269)."""
        found = {kind for kind in self.session.nine.gifts.marks.get(monster, {})} | {kind for who, kind in self.session.arms.dots if who == monster}
        return len(found) + (monster in self.session.exotics.fires) + (monster in self.session.exotics.marks) + self.count[uid, "ill", monster]

    def energy(self, share):
        """A part of its energy comes back into the sword."""
        slot = self.session.abilities.known.get("Slot_slotData", {}).get(14)  # abilities.PARRY
        if slot:
            self.session.abilities.sharpen(share * float(slot["maxEnergy"]))

    @staticmethod
    def race(enemy):
        return combat.table("BasePrefab/MonsterPrefab").get(enemy.prefab_id, {}).get("Property", {}).get("race")

    def reach(self, uid):
        """How far a weapon does all of its damage."""
        weapon = self.session.weapons[uid]["weaponID"]
        bullet = combat.weapon(weapon)[1]
        points = combat.table("WeaponData").get(weapon, {}).get("addonHitRange", 0.0) + self.session.fittings.sum(uid, "addonHitRange")
        return bullet.get("hitRange", 0.0) + bullet.get("hitRangeCoe", 0.0) * points

    def seen(self, events):
        """What the client tells at once: of a shotgun, whom its pellets have hit."""
        self.whole = None
        for *_, command, data in events:
            if command == 3 and isinstance(data, dict) and isinstance(data.get(18), dict):  # CMD_HIT, KEY_PELLETS
                weapon = self.session.ammo.get(self.session.slot, (None, None))[1]
                landed = {who: len(there) for who, there in data[18].items()}
                self.most[weapon] = max(self.most[weapon], *landed.values())  # OURS: all of them is as many as have ever hit at once
                if len(landed) == 1 and max(landed.values()) >= self.most[weapon]:
                    self.whole = next(iter(landed)).encode()

    def stacks(self, uid, what, most, seconds=None, by=1):
        """One more, for so many seconds."""
        self.count[uid, what] = min(most, (self.count[uid, what] if seconds is None or self.lasts(uid, what) else 0) + by)
        if seconds is not None:
            self.hold(uid, what, seconds)
        return self.count[uid, what]

    def has(self, uid, what):
        return self.count[uid, what] if self.lasts(uid, what) else 0

    # ---- how much harder a hit is ----
    def stronger(self, uid, known, load, monster, enemy, tier, weak, blast, away, health, size, left):
        more, n = 0.0, known.get
        magazine, life = self.session.perks, self.session.perks.life()
        top = left >= size / 2
        until, share = self.marked.get(monster, (perks.NEVER, 0.0))  # 369: both weapons
        more += share * (until > time.monotonic())
        more += self.count[uid, "heavy"] / 100  # 398, whichever of the two has it
        if (p := n("404resonance02")) and len(magazine.company()) > 1:
            more += p["ratio"]
        if (p := n("633resonance")) and magazine.full():  # OURS: the share of the teammates who are that well
            mates = magazine.company(None, fallen=True)
            more += p["ratio3"] * sum(well(one) > p["hpRatio"] for one in mates) / max(1, len(mates))
        if p := n("269"):
            ills = min(int(p["maxCount"]), self.ills(uid, monster))
            more += p["ratio"] * ills + known.get("269resonance02", {}).get("ratio", 0.0) * (weak and ills >= 3)
        if p := n("279"):
            more += p["ratio"] * load["m shot whole"] * (1 - known.get("279resonance02", {}).get("decRatio", 0.0))
        if load["m volley"] and (p := n("313")):
            more += load["m volley"] - 1
        if (p := n("371resonance")) and self.session.slot == "kinetic" and magazine.stacks(uid, "371", time.monotonic()) >= 4:
            more += 4 * p["damageRatio"]
        if (p := n("372")) and tier >= STRONG and left >= p["exCostBullet"]:
            more += p["exDamageRatio"]
        if p := n("375"):
            more += p["damageRatio"]
        if p := n("376"):
            more += p["damageRatio"] * (tier >= ELITE)
        if p := n("378"):
            more += p["explodeRatio"] * min(p["maxCount"], magazine.many) if blast else p["damageRatio"]
        if (p := n("380")) and load["m charged"]:
            more += p["ratio"] + known.get("380resonance02", {}).get("ratio", 0.0) * (load["m charged"] == 2)
        if (p := n("382resonance")) and not blast:
            more += p["ratio"]
        if p := n("391"):
            more += p["num_0"] * self.count[uid, "clear"] / 100
        if p := n("392"):
            if load["m prime"]:
                more += p["ratio"]
            elif load["m prime"] is False:
                q = n("392resonance")
                more += q["ratio"] if q and load["m failed"] >= 2 else p["extraRatio"]
        if (p := n("394")) and weak:
            more += p["num_0"] + (0.0 if top else (p["num_1"] - p["num_0"]) * min(p["stackNum"], load["top precise"]) / p["stackNum"])
        if p := n("403"):
            more += p["ratio"] * (not top)
        if p := n("405"):  # OURS: the three steps of perkProParams as shares of what the text promises (50 %, where the first of them is 64 %)
            step = p["ratio1"] if life < 1 / 3 else p["ratio2"] if life < 2 / 3 else p["ratio3"] if life < 0.995 else 0.0
            more += p["num_0"] * step / p["ratio1"]
        if (p := n("614resonance")) and self.lasts(uid, "614") and not magazine.until.get((uid, "614"), perks.NEVER) > time.monotonic():
            more += known["614"]["num_1"] * p["ratio"]
        if "631resonance" in known:
            shares = load["precise"] / max(1, load["hits"])
            more += known["631"]["num_0"] * (min(1.0, CRACKS * shares) - shares)
        for other, theirs in magazine.all:
            if "617resonance02" in theirs and other != uid:
                ammo = next(ammo for ammo in self.session.ammo.values() if ammo[0] == other)
                empty = 1.0 - min(1.0, (ammo[2] + ammo[3]) / max(1, sum(combat.magazine(ammo[1]))))
                more += theirs["617"]["num_0"] * (min(1.0, 2 * empty) - empty)
            if (p := theirs.get("624")) and other != uid and weak and load["m fed"]:
                more += p["ratio"]
        if (p := n("636resonance02")) and load["m over"]:
            more += p["ratio"]
        if (p := n("803")) and weak and load["m perfect"]:
            more += p.get("num_0", p["weakRatio"]) + known.get("803resonance02", {}).get("weakRatio", 0.0) * (tier >= STRONG)
        more += self.always(uid, n, load, monster, enemy, weak, blast, away, top)
        if combat.weapon(self.session.weapons[uid]["weaponID"])[0].get("swordDefenseEnergyRecoveryRate"):
            more += self.blade(uid, n, load, monster, left, size, life)
        return more

    def always(self, uid, n, load, monster, enemy, weak, blast, away, top):
        """The lines of the perks that a weapon always has."""
        more = 0.0
        if (p := n("ot103resonance02")) and weak and (uid, monster) not in self.pierced:
            more += p["ratio"]
        if foe := self.race(enemy) in FOES:
            for name, true, share in (("ot104resonance01", True, "ratio"), ("ot104resonance02", weak, "ratio"), ("ot104resonance04", blast, "damageRatio")):
                if name in (known := self.session.perks.of(uid)) and true and foe:
                    more += known[name][share]
        if (p := n("ot104resonance03")) and away <= max(self.reach(uid), 0.0):
            more += p["damageRatio"]
        if (p := n("ot105resonance01")) and not top and not load["top kills"]:
            more += p["ratio"]
        if (p := n("ot105resonance02")) and blast and load["m failed"]:
            more += p["damageRatio"]
        if (p := n("ot105resonance03")) and load["m follows"]:
            more += p["ratio"]
        for name, true, share in (("ot105resonance04", True, "ratio"), ("ot106resonance02", weak, "ratio"), ("ot108resonance02", True, "damageRatio"),
                                  ("ot108resonance03", weak, "weekRatio"), ("ot109resonance02", True, "ratio"), ("ot109resonance03", weak, "ratio"),
                                  ("ot109resonance04", blast, "ratio")):
            if (p := n(name)) and true and self.lasts(uid, name[:5]):
                more += p[share]
        return more

    def blade(self, uid, n, load, monster, left, size, life):
        """Swords."""
        more, magazine, blow = 0.0, self.session.perks, self.blow
        light, charged = not magazine.heavy, magazine.heavy and magazine.charged
        if (p := n("331resonance02")) and light and magazine.until.get((uid, "331"), perks.NEVER) > time.monotonic():
            more += p["ratio"]
        if p := n("334"):
            more += p["bulletRatio"] * charged
        if p := n("621resonance02"):
            more += p["ratio"] * (light and life < 0.75)
        if p := n("651"):
            more += p["ratio"] * (light and load["m lights"] % 3 == 2) + p["ratioHeavy"] * (charged and blow.get("651", 0) >= 2)
        if (p := n("651resonance")) and left < size * p["limitRatio"]:
            more += p["ratio"] * light + p["ratioHeavy"] * charged
        if p := n("652"):
            more += p["ratio1"] * self.has(uid, "652") * light + p["ratio2"] * blow.get("652", 0) * charged
        if p := n("653"):
            more += p["ratio"] * (light and self.count[uid, "653"] > 0) + p["ratioHeavy"] * blow.get("653", 0) / 5 * charged
        if (p := n("655")) and light:
            more += p["ratio"] * self.lasts(uid, "655") + known_ratio(n("655resonance")) * (load["m near"] > 0)
        if p := n("657"):
            more += p["ratio"] * light
        if (p := n("659")) and (uid, monster) in self.wounded:
            more += p["ratio1"] * light + p["ratio2"] * charged
        if (p := n("659resonance")) and charged and not self.count[uid, "charged", monster]:
            more += p["ratio"]
        if p := n("660"):
            more += p["ratio"] * charged
        return more

    # ---- what happens ----
    def fire(self, slot, uid, known, load, data=None):
        """A shot. The magazine still has the bullet."""
        ammo, magazine, n = self.session.ammo[slot], self.session.perks, known.get
        now, size = time.monotonic(), magazine.size(uid)
        load["m failed"] = 0 if load["m killed"] or load["shots"] <= 1 else load["m failed"] + 1  # shots without a kill before this one, in a row
        if "392" in known:  # the first after a reload; and the next one if that has killed or broken a shield
            first = load["shots"] == 1 and uid in magazine.loaded
            load["m prime"] = True if first or load["m prime"] is True and (load["m killed"] or load["m cracked"]) else (
                False if load["m prime"] is not None and load["shots"] > 1 and uid in magazine.loaded else None)
        load["m killed"], load["m cracked"], load["m done"] = 0, 0, 0
        load["m follows"], load["m precise now"] = load["m precise now"], 0
        load["m shot whole"] = load["m whole"]
        load["m volley"] = 0
        if (p := n("313")) and load["m twice"] >= 2:
            load["m volley"], load["m twice"] = min(int(p["num"]), ammo[2]), 0
            ammo[2] -= load["m volley"] - 1
        load["m over"] = int(ammo[2] > size)
        load["m charged"] = 0
        if self.count[uid, "380"] > 0:
            load["m charged"] = 2 if self.count[uid, "380 first"] else 1
            self.count[uid, "380"] -= 1
            self.count[uid, "380 first"] = 0
        self.count[uid, "heat"] = min(5, self.heat(uid, now) + 1)
        self.count[uid, "last"] = now
        if ammo[2] <= 1 and (p := n("382")):
            self.hold(uid, "382", p["buffDuration"])
        load["m quick"] = 0  # 803
        ratio = (data or {}).get(118)  # KEY_PREPARE_RATIO
        if "803" in known and ratio is not None:  # OURS: 1.1 seconds more, as its passive in the client makes it (perfectTime)
            gun = combat.weapon(ammo[1])[0]  # not by uid: a cannon that he has found is not in the backpack
            load["m perfect"] = int(1.0 <= ratio <= 1.0 + (gun.get("perfectTime", 0.5) + 1.1) / max(0.1, gun.get("prepareTime", 1.0)))
        load["m fed"] = 0
        for other, theirs in magazine.all:
            if other != uid and "624" in theirs and self.count[other, "fed"] > 0:
                self.count[other, "fed"] -= 1
                load["m fed"] = 1
        if "371" in known and magazine.stacks(uid, "371", now) >= 4 or "405resonance02" in known and magazine.life() < known["405resonance02"]["hpratio"]:
            self.spared(slot)

    def heat(self, uid, now):
        """375: how many steps the rate has grown."""
        rest = now - self.count[uid, "last"] - HEAT if self.count[uid, "last"] else 0.0
        return max(0, self.count[uid, "heat"] - max(0, math.ceil(rest / COOLS)))

    def struck(self, slot, uid, known, load, monster, enemy, tier, weak, blast, away, amount, first, size, health):
        """After the damage of a hit."""
        magazine, n, gifts = self.session.perks, known.get, self.session.nine.gifts
        if first:
            if weak:
                self.pierced.add((uid, monster))
                load["m precise now"] = 1
            load["m twice"] = load["m twice"] + 1 if weak else 0
            if "269resonance" in known:
                self.count[uid, "ill", monster] = 1
            whole = self.whole == monster
            if p := n("279"):
                most = int(p["maxLevel"]) + ("279resonance02" in known)
                before, load["m whole"] = load["m whole"], min(most, load["m whole"] + whole)
                if "279resonance" in known and load["m whole"] == most and before < most:
                    magazine.load(slot, 1)
            if (p := n("324")) and whole:
                self.hold(uid, "324", p["duration"])
            load["m wholes"] = load["m wholes"] + 1 if whole else 0
            if (p := n("324resonance")) and load["m wholes"] and load["m wholes"] % p["hitNum"] == 0:
                magazine.load(slot, int(p["bulletNum"]))
            if (p := n("324resonance02")) and load["on", monster] % p["hitNum"] == 0:
                self.back(slot, int(p["bulletNum"]))
            if p := n("369"):
                load["m mark", monster] += 1
                if load["m mark", monster] >= p["maxStackNum"]:
                    load["m mark", monster] = 0
                    self.marked[monster] = time.monotonic() + p["buffDuration"], p["damageRatio"]
            if (p := n("372")) and tier >= STRONG and self.session.ammo[slot][2] >= p["exCostBullet"]:
                self.session.ammo[slot][2] -= int(p["exCostBullet"])
                self.later(0, lambda: self.session.show_ammo(slot, reloaded=True))
            if "387resonance02" in known and weak and self.session.monsters.get(monster, 0) > 0:
                load["no kill"] += 1
            if "394resonance02" in known and tier >= STRONG and magazine.left(uid) < size / 2:
                load["m strong hits"] += 1
                if load["m strong hits"] % 3 == 0:
                    self.back(slot)
            if (p := n("624")) and weak:
                kinetic = next((ammo[0] for other, ammo in self.session.ammo.items() if other != slot), None)
                if kinetic:
                    most = magazine.size(kinetic) * known.get("624resonance02", p)["maxStackRatio"]
                    self.count[uid, "fed"] = min(round(most), self.count[uid, "fed"] + round(magazine.size(kinetic) * p["layerRatio"]))
            if weak and slot == "kinetic":
                for other, ammo in self.session.ammo.items():
                    if other != slot and "624resonance" in magazine.of(ammo[0]):
                        magazine.load(other, SIPS)
            if (p := n("803")) and weak and load["m perfect"]:
                load["m quick"] = 1
            if (p := n("383")) and blast:
                self.seeds[uid].append((tuple(enemy.pos), amount * p["ratio"], monster))
            if (p := n("154")) and blast:  # OURS: all eight reach whoever is that near
                gifts.blast(tuple(enemy.pos), p["range"] * (SCATTERED if "154resonance" in known else 1), 8 * p["ratio"] * amount)
        if (p := n("610resonance")) and not blast and random.random() < p["probability"]:
            for other in gifts.near(enemy.pos, perks.RICOCHET, monster)[1:2]:
                gifts.hurt(other, amount * known["610"]["num_0"] / self.plain(uid, known, weak))
        if combat.weapon(self.session.weapons[uid]["weaponID"])[0].get("swordDefenseEnergyRecoveryRate"):
            self.cut(slot, uid, known, load, monster, enemy, tier, first, health)

    def plain(self, uid, known, weak):
        """What a splinter of 610 leaves out: that the hit was a precise one."""
        return combat.weapon(self.session.weapons[uid]["weaponID"])[1].get("hitRatio", 1.0) if weak and "610resonance02" not in known else 1.0

    def cut(self, slot, uid, known, load, monster, enemy, tier, first, health):
        """A blow of a sword has hit."""
        magazine, n = self.session.perks, known.get
        if magazine.heavy:
            if not magazine.charged:
                return
            if p := n("331"):
                magazine.until[uid, "331"] = time.monotonic() + p["num_2"] + known.get("331resonance", {}).get("exDuration", 0.0)
            self.count[uid, "charged", monster] += 1
            if "659" in known:
                self.wounded.add((uid, monster))
            if not self.blow.get("hit"):
                self.blow["hit"] = True
                if (p := n("287resonance")) and health < 0.5:
                    self.energy(p["energyRatio"])
                if p := n("334resonance"):
                    self.count[uid, "same"] = self.count[uid, "same"] + 1 if self.blow.get("before") == monster else 1
                    if self.count[uid, "same"] >= 2:
                        self.count[uid, "same"] = 0
                        self.energy(p["ratio"])
                self.count[uid, "target"] = monster
            if (p := n("656resonance")) and 0 < health < p["thres"] and not self.blow.get("burst"):
                self.blow["burst"] = True
                self.burst(uid, known["656"], enemy)
            return
        if not first:
            return
        if "651" in known:
            load["m strong"] += load["m lights"] % 3 == 2
        load["m lights"] += 1
        load["m near"] = max(0, load["m near"] - 1)
        if p := n("652"):
            self.stacks(uid, "652", int(p["maxLevel"]), 5.0)
        if self.count[uid, "653"] > 0:
            self.count[uid, "653"] -= 1
        if "659" in known:
            self.count[uid, "light", monster] += 1
            if self.count[uid, "light", monster] >= 3:
                self.wounded.add((uid, monster))
        if p := n("ot103resonance03"):
            self.stacks(uid, "ot103", int(p["buffLayer"]), p["duration"])

    def burst(self, uid, p, enemy):
        """656: around the enemy, as much as a plain hit of the sword."""
        self.session.nine.gifts.blast(tuple(enemy.pos), p["boomRange"], p["ratio"] * self.base(uid))

    def swing(self, uid, charged):
        """A heavy blow of a sword begins. charged: with all of its energy."""
        now, slot, n = time.monotonic(), self.session.slot, self.session.perks.of(uid).get
        load, full = self.session.perks.loads[uid], self.sharp
        self.sharp, self.blow = None, {"before": self.count[uid, "target"]}
        if not charged:
            return
        self.blow["651"], load["m strong"] = load["m strong"], 0
        self.blow["652"] = self.has(uid, "652")
        self.count[uid, "652"] = 0
        self.blow["653"] = min(5, self.count[uid, "653"])
        self.count[uid, "653"] -= self.blow["653"]
        if n("334") and full is not None and now - full >= self.session.abilities.whets:  # OURS: twice as long for twice the energy
            self.later(0, self.session.abilities.sharpen)
        if p := n("657resonance"):
            self.later(0, lambda: self.back(slot, int(p["num"])))

    def price(self, uid, cost, charged):
        """What a blow of a sword takes with these perks. cost: without them."""
        n = self.session.perks.of(uid).get
        if not charged:
            return cost
        cost += int((n("660") or {}).get("num", 0))
        if n("630resonance02") and self.session.upgrades.boosted:
            cost = math.ceil(cost / 2)
        return cost

    def killed(self, slot, uid, known, load, monster, enemy, weak, tier, size, mine, how):
        """An enemy, whoever has killed it, for each of the two weapons."""
        magazine, n, now = self.session.perks, known.get, time.monotonic()
        if "360resonance" in known and self.finisher(how):
            magazine.grow(uid, "360", int(known["360"]["layer"]))
        if not mine:
            return
        load["m killed"] = 1
        late = magazine.left(uid) < size / 2
        until, _ = self.marked.get(monster, (perks.NEVER, 0))
        if (p := n("369resonance")) and until > now:
            magazine.load(slot, p["kineticRatio" if slot == "kinetic" else "energyRatio"])
        if (p := n("296resonance")) and late:
            magazine.load(slot, p["ratio"])
        if (p := n("370")) and weak:
            magazine.load(slot, p["bulletRatio"] + known.get("370resonance02", {}).get("bulletRatio", 0.0))
        if (p := n("614resonance")) and magazine.life() > p["threshold"]:
            self.hold(uid, "614", known["614"]["num_2"])
        if (p := n("636resonance")) and "636" in known:
            magazine.overfill(slot, known["636"]["num_0"] * (2 if known.keys() & {"217", "268"} else 1), 1 + p["bulletRatio"])
        if n("655") and self.lasts(uid, "655"):
            self.hold(uid, "655", known["655"]["duration"])
        self.kills = [when for when in self.kills if now - when < QUICK] + [now]
        if len(self.kills) >= 2:
            self.hold(uid, "ot109", QUICK)
        if weak and self.lasts(uid, "ot106"):
            self.hold(uid, "ot106", 5.0)
        if p := n("ot103"):
            self.stacks(uid, "sprint", 3, 5.0)
        if magazine.heavy and magazine.charged:
            for name, number in (("287resonance02", "bulletNum"), ("660resonance", "num")):
                if p := n(name):
                    self.back(slot, int(p[number]))
            if self.blow.get("652"):
                if "652resonance" in known and tier >= STRONG:
                    self.back(slot, self.session.blades.spent)
                self.stacks(uid, "652", int(known["652"]["maxLevel"]), 5.0, self.blow["652"])  # a blow that kills does not take them
                self.blow["652 kept"] = self.blow.pop("652")
            if p := n("656"):
                self.burst(uid, p, enemy)

    def mate(self, uid, known):
        """A teammate near him has killed somebody."""
        if (p := known.get("291resonance02")) and not self.lasts(uid, "291 loads"):
            self.hold(uid, "291 loads", p["reloadCD"])
            for slot, ammo in self.session.ammo.items():
                if ammo[0] == uid:
                    self.session.perks.load(slot, float(p["ratio"]))

    def finisher(self, how):
        """Whether this is the way in which his character ends an enemy."""
        skills = combat.table("ReliquaryData").get(self.session.characters.role[1:], {}).get("activeSkill_4") or []
        return isinstance(how, int) and how in map(int, skills if isinstance(skills, list) else [skills])

    def gone(self, monster):
        """An enemy is dead, whoever it was."""
        self.marked.pop(monster, None)
        self.wounded = {pair for pair in self.wounded if pair[1] != monster}
        self.pierced = {pair for pair in self.pierced if pair[1] != monster}
        for key in [key for key in self.count if key[-1] == monster and len(key) == 3]:
            del self.count[key]
        for uid in [uid for uid, seeds in self.seeds.items() if any(who == monster for *_, who in seeds)]:
            self.detonate(uid)

    def detonate(self, uid):
        """383: all small warheads at once."""
        known, seeds = self.session.perks.of(uid), self.seeds.pop(uid, [])
        p = known.get("383resonance", {})
        more = 1 + (p.get("ratio2", 0.0) if len(seeds) >= 5 else p.get("ratio1", 0.0) if len(seeds) >= 3 else 0.0)
        radius = combat.weapon(self.session.weapons.get(uid, {}).get("weaponID"))[1].get("boomRange") or WARHEADS
        for place, amount, _ in seeds:
            self.session.nine.gifts.blast(place, radius, amount * more)

    def cracked(self, uid):
        """A shield is broken by the weapon in his hands."""
        self.session.perks.loads[uid]["m cracked"] = 1

    def reloaded(self, slot, uid, known, load):
        """Before the magazine is a new one. Returns which share of it he gets on top of it."""
        size, now = self.session.perks.size(uid), time.monotonic()
        self.count[uid, "clear"] = 0
        if p := known.get("391"):
            full = "391resonance" in known and load["precise"] >= size / 2
            self.count[uid, "clear"] = 100 * (1.0 if full else min(1.0, load["precise"] / p["stack"]))
        self.count[uid, "heavy"] = 0
        self.count[uid, "loads"] += 1
        for what in ("ot106 rate",):
            self.until.pop((uid, what), None)
        if p := known.get("ot105resonance04"):
            self.until[uid, "ot105"] = now + p["duration"]
        if self.seeds.get(uid):
            self.detonate(uid)
        p = known.get("386resonance")
        return min(p["maxRatio"], p["ratio"] * len(self.session.perks.company())) if p else 0.0

    def single(self, slot, uid, normal, before):
        """How many cartridges go into it at once (620). before: how many were left when he began."""
        known = self.session.perks.of(uid)
        p, ammo = known.get("620"), self.session.ammo[slot]
        if not p or before:
            return normal
        if ammo[2] == 0:
            if q := known.get("620resonance"):
                ammo[3] += int(q["num"])
            return int(p["num"])
        return max(normal, int(p["num2"])) if ammo[2] == p["num"] else normal

    def swap(self, slot, uid, now):
        """He takes another weapon into his hands."""
        known, load = self.session.perks.of(uid), self.session.perks.loads[uid]
        self.count[uid, "loads"] = 0
        self.sharp = None
        if known.get("ot106resonance01"):
            self.until[uid, "ot106 rate"] = perks.FOREVER
        self.hold(uid, "ot106", 5.0)
        self.hold(uid, "ot106 quick", 3.0)
        if (p := known.get("655")) and not self.lasts(uid, "655 rest"):
            self.hold(uid, "655", p["duration"])
            self.hold(uid, "655 rest", p["cd"])
        if (p := known.get("655resonance")) and self.session.nine.gifts.near(self.session.position, p["radius"]):
            load["m near"] = 3

    def hurt(self):
        """An enemy has hurt him."""
        for uid, known in self.session.perks.all:
            for number in ("1", "2", "3"):
                if f"ot108resonance0{number}" in known:
                    self.hold(uid, "ot108", 5.0)

    def attacked(self):
        """An enemy hits him: 653 if he holds the sword before him."""
        uid = self.session.perks.hand
        if (p := self.session.perks.of(uid).get("653")) and self.parrying is not None and not self.lasts(uid, "653 rest"):
            self.count[uid, "653"] = min(30, self.count[uid, "653"] + int(p["stack"]))
            self.hold(uid, "653 rest", 3.0)

    def picked(self, slot):
        """He has found ammunition for a weapon: 398 waits for that of a heavy one."""
        ammo = self.session.ammo[slot]
        if combat.table("WeaponData").get(ammo[1], {}).get("ammoType") != 3:
            return
        for uid, known in self.session.perks.all:
            if p := known.get("398"):
                ammo[3] += max(1, round(self.session.perks.size(ammo[0]) * p["incHeavyBulletPick"]))
                for other, theirs in self.session.ammo.items():
                    self.count[theirs[0], "heavy"] = 100 * p["damageRatio"]
                    if "398resonance" in known:
                        self.session.perks.load(other, 1.0)
                self.session.show_ammo(slot, reloaded=True)

    def tick(self, now):
        """Ten times a second."""
        due, self.soon = [one for one in self.soon if one[0] <= now], [one for one in self.soon if one[0] > now]
        for _, what in due:
            what()
        magazine, session = self.session.perks, self.session
        hand = magazine.hand
        for slot, ammo in list(session.ammo.items()):
            uid, known = ammo[0], magazine.of(ammo[0])
            if (p := known.get("380")) and uid != hand and uid in magazine.stowed:
                each = known.get("380resonance", p)["cd"]
                begun = max(magazine.stowed[uid], self.until.get((uid, "380 next"), 0.0))
                if now - begun >= each - 1e-6 and self.count[uid, "380"] < magazine.size(uid):
                    self.count[uid, "380"] += 1
                    self.count[uid, "380 first"] = 1
                    self.until[uid, "380 next"] = begun + each
        if session.position:
            if self.path and now > self.path[0]:
                pace = math.dist(session.position, self.path[1]) / (now - self.path[0])
                self.ran = self.ran + now - self.path[0] if RUNS <= pace < 20 else 0.0
                if self.ran >= 3.0 and hand:
                    self.ran -= 3.0
                    if p := magazine.of(hand).get("ot103resonance01"):
                        magazine.load(session.slot, p["ratio"])
            self.path = now, tuple(session.position)
        if session.abilities.sharp:
            self.sharp = now if self.sharp is None else self.sharp
        else:
            self.sharp = None
        if self.whet() != self.rate:
            self.rate = self.whet()
            session.abilities.hone(session.abilities.known)

    # ---- swords and what the client has to know ----
    def whet(self):
        """How much faster the sword gets its energy back."""
        uid = self.session.perks.hand
        n, life, more = self.session.perks.of(uid).get if uid else {}.get, self.session.perks.life(), 1.0
        if p := n("621"):
            more += (p["charge"] if life < 0.5 else p["charge2"] if life < 0.75 else 0.0) / 100
        if p := n("653resonance"):
            more += p["ratio"] / 100 * self.count[uid, "653"] / 30
        if (p := n("ot104")) and "sword" in p and self.session.nine.gifts.near(self.session.position, combat.NEAR):
            more += p["sword"] / 100
        if p := n("ot109"):  # OURS: a point is one in a hundred
            more += p["chargeEfficiency"] / 100 * min(int(p["stackNum"]), len(self.session.perks.company(p["radius"], anyone=True)))
        if p := n("657"):
            more *= 1 + p["charge"]
        return round(more, 4)

    def hands(self):
        found, now, magazine = collections.Counter(), time.monotonic(), self.session.perks
        for slot, ammo in list(self.session.ammo.items()):
            uid = ammo[0]
            known, load, life = magazine.of(uid), magazine.loads[uid], magazine.life()
            n = known.get

            def give(what, value, how="add"):
                found[f"{what}@{how}@Mythic@{slot}"] += value
            if p := n("324"):
                if self.lasts(uid, "324"):
                    give(handling.RATE, p["fireSpeed"])
                    give(handling.RELOAD, p["reload"])
            if "323resonance" in known:
                give(handling.HANDLING, n("323resonance")["addonOperationalCoe"])
                give(handling.RELOAD, n("323resonance")["addonReloadTime"])
            if (p := n("323resonance02")) and uid == magazine.hand:
                found[f"{handling.BASE}add@Mythic@entity"] += p["incBaseSpeed"]
            if p := n("ot109"):
                give(handling.RELOAD, p["reloadTime"] * min(int(p["stackNum"]), len(magazine.company(p["radius"], anyone=True))))
            if (p := n("169resonance")) and len(magazine.company(anyone=True)) >= 2:
                give(handling.RELOAD_TIME, p["reloadTime"], "multi")
            if (p := n("404resonance")) and magazine.company():
                give(handling.RELOAD, p["ratio"])
                give("addonHitRange", p["ratio"])
            if (p := n("404resonance02")) and len(magazine.company()) > 1:
                give(handling.RATE, p["ratio"])
            if (p := n("633resonance02")) and magazine.full():
                give(handling.RELOAD, p["addonReloadTime"])
                give("addonHitRange", p["addonHitRange"])
            if p := n("360"):
                give(handling.RATE, p["ratio"] * magazine.stacks(uid, "360", now))
                give(SWING, p["sword"] * magazine.stacks(uid, "360", now))
            if p := n("370"):  # from its text: 8 %, enhanced 10 %
                give(handling.RATE, (0.08 if p["damageRatio"] < 0.18 else 0.1) * magazine.stacks(uid, "370", now))
            if (p := n("371resonance")) and slot != "kinetic" and magazine.stacks(uid, "371", now) >= 4:
                give(handling.RATE, p["incFireSpeed"])
            if p := n("375"):
                give(handling.RATE, min(p["num_1"], p["incFireSpeed"] * self.heat(uid, now)))
            if p := n("382"):
                give(handling.RATE, p["incFireSpeed"])
                give(handling.RELOAD_TIME, p["reloadTime"] * self.lasts(uid, "382"), "multi")
            if p := n("621"):
                give(SWING, (p["speed"] if life < 0.5 else p["speed2"] if life < 0.75 else 0.0) / 100)
            if p := n("655"):
                give(SWING, p["swing"] * self.lasts(uid, "655"))
            if p := n("657"):
                give(SWING, p["swing"])
            if (p := n("803")) and load["m quick"]:
                give("prepareTime", p["prepareTime"], "multi")
                give(handling.RELOAD_TIME, p["reloadTime"], "multi")
            for other, theirs in self.session.ammo.items():
                if other != slot and (p := magazine.of(theirs[0]).get("617resonance")) and theirs[3] < combat.magazine(theirs[1])[1] * p["threshold"]:
                    give(handling.RELOAD_TIME, -p["ratio"], "multi")
            if p := n("ot103"):
                found[f"{handling.PACES[0]}@add@Mythic@entity"] += p["speedUpRatio"] * self.has(uid, "sprint") * (uid == magazine.hand)
            if p := n("ot103resonance03"):
                give(SWING, p["ratio"] * self.has(uid, "ot103"))
            if (p := n("ot105")) and uid in magazine.loaded and not load["kills"]:
                revised = combat.table("ParamReviseData")
                flies = combat.table("WeaponData").get(ammo[1], {}).get("gunType") in handling.FLIES
                for one in revised.get(p_name(ammo[0], self.session, "explode" if flies else "common"), {}).get("AttrsModify", ()):
                    give(combat.table("AttributeData").get(str(one["attrID"]), {}).get("var"), one["modify"])
            if (p := n("ot106resonance01")) and self.lasts(uid, "ot106 rate"):
                give(handling.RATE, p["incFireSpeed"])
            if (p := n("ot106resonance03")) and self.lasts(uid, "ot106 quick"):
                give(handling.RATE, p["intervalTime"])
                give(SWING, p["SwingSpeedUpRatio"])
            if (p := n("ot106resonance04")) and self.count[uid, "loads"] < 3:
                give(handling.RELOAD_TIME, p["reloadTime"], "multi")
            if self.lasts(uid, "ot108"):
                give(handling.RATE, n("ot108resonance01", {}).get("incFireSpeed", 0.0))
                give(handling.RELOAD, n("ot108resonance02", {}).get("reloadSpeed", 0.0))
                give(handling.PRECISE, n("ot108resonance03", {}).get("advPrecision", 0.0))
            if (p := n("ot109resonance01")) and self.lasts(uid, "ot109"):
                give(handling.RATE, p["ratio"])
        return {name: round(value, 4) for name, value in found.items() if value}


def known_ratio(p):
    return p["ratio"] if p else 0.0


def p_name(uid, session, kind):
    """The row of ParamReviseData of ot105, plain or enhanced."""
    perk = next((name for name in perks.names(session.weapons.get(uid, {})) if perks.SUFFIX.sub("", name) == "ot105"), "ot105")
    return perks.params(perk).get(kind)
