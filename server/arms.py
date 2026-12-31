"""What makes each exotic weapon its own (docs/upgrades.md): the two ways to shoot that some have, the part of their perks that the client does, and
what these perks do in a fight.

Holding the reload button makes the client play the change and say so (cs_State__Handle). Which way the weapon is in is for the server to tell: another
perk in its record, or a buff (WeaponData: switchFireModePerk, switchFireModeBuff).

The client has the code of a perk (PerkProData.funcName "WeaponPassive" and so on: a passive skill), but runs it only if the skill is in
SkillLite_skillData with a number (cid), as for the passives of a character (inborn.py). It gives the bursts, the rates and the shots that explode; the
damage is the server's. The numbers are those of perkProParams; what says OURS is a guess."""
import collections
import itertools
import math
import random
import re
import time

import abilities
import combat
import gifts
import perks

BEGINS, APPLIES, ENDS = 264, 268, 266  # StateCmdType: SWITCH_FIRE_MODE, _APPLY (the hands have done it) and _END
NEVER, FOREVER = -math.inf, math.inf
NUMBERS = 32000000  # the cids of the passives begin here
PASSIVES = "WeaponPassive", "ServerCommonPassive", "EntityPassive"
# Perks whose part for the client is already in handling.py or upgrades.py, or whose spell is the damage that perks.py does
DONE = {"347", "360", "198", "154", "102", "104", "204", "377", "619", "610", "384", "174", "390resonance", "396resonance02", "aw08s04"}
BURST, PAUSE = 3, 0.4  # Royal Contravene: shots for one bullet, and seconds after which it is another burst
CHAIN = 0.5, 8.0, 3  # OURS: what a chain of a800 does, share of the hit, how far, to how many
LINKED = 8.0, 3  # OURS: the same for the other chains
CRITICAL, HOLDS = 5, 3.0  # OURS: hits in a row until the Critical Point (e199) is there, and its seconds; with the catalyst HOLDS_ON
HOLDS_ON = 5.0
FOOL = 2  # OURS: precise hits in a row for Fool's Remedy (aw03s03)
SURGE = 10.0  # OURS: seconds of the Arc Conductor (aw06s01), and what a kill adds
LONGER = 5.0
LIKELY = 0.25  # OURS: how likely its chain is
BOLTS = 12  # OURS: hits for a lightning of aw16s06; with ctaw16s06_01 the text says 8
SPEAR = 5.0  # OURS: seconds of e186
NETWORK = 3.0  # OURS: seconds between two storms of e203
FLAME = 0.5, 4.0  # OURS: a bite of the fire of aw03s02 and how long it burns
SPAN = 6.0  # OURS: seconds a charged shield (aw16s05) needs to come back
CHARGES, LAYER, HUNTER = 2724, 2728, 15  # aw03s04: buffs of its Dynamic Charge and of what that adds; rounds of the other way
EXPLOSIVE = 2108  # aw03s01: precise hits for the shot that explodes
FORGED = 738  # aw10s02
SEVERE = {1: 1.0, 2: 1.5}  # e220, by numericTier; everybody above has 2.5
NOVA = 1094
BELLS = {2305, 2306}  # BulletData: the grenades of aw16s01
# What the client casts for a weapon by itself: spell -> which share of what the weapon does (its hit or its explosion)
SPELLS = {2114: "aw03s01", 386: "aw03s02", 387: "aw03s02", 668: "aw03s04", 368: "aw04s02", 280: "aw04s02"}


def way(weapon):
    """(the buff, the perk) that is there in the second way to shoot; None for what it does not use."""
    arm = combat.weapon(weapon)[0]
    return arm.get("switchFireModeBuff"), arm.get("switchFireModePerk")


def passives(perk):
    """[(skill, the entry of PerkProData)]: the code of a perk in the client."""
    rows = combat.table("PerkProData")
    return [(int(row["customParam"]), entry) for entry in combat.table("PerkItemData").get(perk, {}).get("perkProperty") or ()
            if (row := rows.get(str(entry), {})).get("funcName", "").strip() in PASSIVES and str(row.get("customParam", "")).isdigit()]


class Arms:
    """Of a session's player."""
    def __init__(self, session):
        self.session = session
        self.cids, self.guid, self.held = {}, None, None  # skill -> (its number, entry); whose they are; the weapon
        self.reset()

    def reset(self):
        """He comes to another place."""
        self.second = {}  # uid of the weapons that are in their second way -> rounds left in it, or inf
        self.begun, self.loose = False, []  # the bullets that the client has just told of
        self.count = collections.Counter()  # (uid, what) -> how often
        self.until = {}  # (uid, what) -> until when
        self.grown = {}  # (uid, what) -> [stacks, until when]
        self.soon = []  # (when, what to do)
        self.dots = {}  # (monster, what) -> [until, next, every, amount]
        self.shown = {}  # buff -> stacks that the client knows of
        self.burst = [None, 0, NEVER, None, 0]  # uid, shots of this burst, when the last was, whom they hit, how many of them
        self.plate = None  # aw16s05: [what the shield still takes, since when it is broken]

    # ---- the ways to shoot ----
    def told(self, command):
        if command == BEGINS:
            self.begun = True
        elif command in (APPLIES, ENDS) and self.begun:  # some weapons have no moment of their own for it
            self.begun = False
            self.switch()

    def switch(self):
        session = self.session
        ammo = session.ammo.get(session.slot)
        buff, perk = way(ammo[1]) if ammo else (None, None)
        if perk:
            self.exchange(ammo[0], perk)
        elif buff and ammo[0] in self.second:
            self.leave(ammo[0], buff)
        elif buff:
            self.enter(ammo, buff)

    def exchange(self, uid, perk):
        """One of its sights for the other."""
        record = self.session.weapons.get(uid)
        if not record:
            return
        others = [name for name in combat.table("PerkItemData") if re.fullmatch(re.escape(perk[:-1]) + r"\d", name) and name != perk]
        had = list(record.get("perkList", ()))
        new = others[0] if perk in had else perk
        self.session.weaponry.change(uid, perkList=[new, *(name for name in had if name not in (perk, *others))])

    def enter(self, ammo, buff):
        session, (uid, weapon) = self.session, ammo[:2]
        known, rounds = session.perks.of(uid), FOREVER
        if buff == NOVA and not self.supercharge(known):
            return
        if weapon == "aw03s04":  # e208: it is full, and the charges go into the rounds
            session.perks.load(session.slot, 1.0)
            rounds, self.count[uid, "power"] = HUNTER, self.stacks(uid, "charge")
            self.grown.pop((uid, "charge"), None)
        elif buff == FORGED:  # the magazine becomes one round
            if ammo[2] < 1:
                return
            self.count[uid, "forged"], rounds = ammo[2], 1
            ammo[2] = 1
            session.show_ammo(session.slot)
        elif buff == NOVA:
            rounds = int(perks.numbers("ctaw13s02").get("num_1", 5))
        self.second[uid] = rounds
        session.buffs.show(session.avatar_id, buff, FOREVER)

    def supercharge(self, known):
        """Half of a full Super becomes grenades (ctaw13s02)."""
        skills = self.session.abilities
        slot = skills.known.get("Slot_slotData", {}).get(abilities.SUPER_ENERGY)
        if "ctaw13s02" not in known or not slot or skills.form or slot["curEnergy"] < slot["maxEnergy"] - 0.5:
            return False
        skills.set("Slot_slotData", abilities.SUPER_ENERGY, "curEnergy", value=slot["maxEnergy"] * (1 - known["ctaw13s02"].get("num_0", 0.5)))
        slot["curEnergy"] = slot["maxEnergy"] * (1 - known["ctaw13s02"].get("num_0", 0.5))
        return True

    def leave(self, uid, buff):
        self.second.pop(uid, None)
        self.session.buffs.hide(self.session.avatar_id, buff)

    # ---- helpers ----
    def stacks(self, uid, what):
        count, until = self.grown.get((uid, what), (0, NEVER))
        return count if until > time.monotonic() else 0

    def grow(self, uid, what, most, seconds, by=1):
        self.grown[uid, what] = [min(most, self.stacks(uid, what) + by), time.monotonic() + seconds]
        return self.grown[uid, what][0]

    def lasts(self, *key):
        return self.until.get(key, NEVER) > time.monotonic()

    def base(self, uid, blast=False):
        """What a hit of the weapon does before anything makes it stronger."""
        weapon = self.session.weapons.get(uid)
        if not weapon:
            return 0.0
        bullet = combat.weapon(weapon["weaponID"])[1]
        return bullet.get("maxExplosiveDamageMonster" if blast else "maxHitDamageMonster", 0.0) * combat.better(weapon)

    def later(self, seconds, what):
        self.soon.append((time.monotonic() + seconds, what))

    def burn(self, monster, what, amount, every, seconds):
        """Something goes on hurting the enemy. The same again only makes it last."""
        now, old = time.monotonic(), self.dots.get((monster, what))
        self.dots[monster, what] = [now + seconds + 1e-3, old[1] if old and old[0] > now else now + every, every,
                                    max(amount, old[3] if old and old[0] > now else 0.0)]

    def chain(self, monster, place, amount, reach=LINKED[0], most=LINKED[1]):
        """Lightning goes on to the ones next to it."""
        for other in self.session.nine.gifts.near(place, reach, monster)[:most]:
            self.session.nine.gifts.hurt(other, amount)

    def show(self, buff, stacks, most, seconds=FOREVER):
        """The icon with its number."""
        if self.shown.get(buff) == stacks and seconds == FOREVER:
            return
        self.shown[buff] = stacks
        me = self.session.avatar_id
        self.session.buffs.show(me, buff, seconds, stacks, most) if stacks else self.session.buffs.hide(me, buff)

    @staticmethod
    def rank(enemy):
        return combat.table("BasePrefab/MonsterPrefab").get(enemy.prefab_id, {}).get("numericTier", 1)

    # ---- how much harder a hit is ----
    def stronger(self, uid, known, load, monster, weak, blast, away, tier, many):
        """What is added to the other bonuses."""
        more, n, now = 0.0, known.get, time.monotonic()
        talent = n("aw05s01_talent", {})
        if p := n("a801"):
            more += p["ratio"] + talent.get("num_0", 0.0) * load["overload"]
        if "a800" in known:
            more += talent.get("num_1", 0.0)
        if "e199" in known and self.lasts(uid, "critical", monster):
            more += known["e199"]["ratio"] + n("ctaw02s03", {}).get("ratio", 0.0) + n("ctaw02s03_02", {}).get("ratio", 0.0)
        if "aw03s03" in known:
            if self.lasts(uid, "fool") and not weak and load["fool shot"]:
                more += known["aw03s03"]["ratio"]
            if weak and self.lasts(uid, "fool"):
                more += n("ctaw03s03", {}).get("hitRatio", 0.0)
                if p := n("e215"):
                    more += next(p[f"ratio{i}"] for i, edge in ((1, p["prop1"]), (2, p["prop1"] + p["prop2"]), (3, FOREVER)) if load["luck"] < edge * 1000)
        if (p := n("ctaw03s04_01")) and weak and uid not in self.second:
            more += p["damageRatio"] * self.stacks(uid, "scout")
        if (p := n("ctaw03s04_02")) and blast:
            more += p["damageRatio"] * self.stacks(uid, "hunter")
        if ("aw06s01" in known) and self.lasts(uid, "conductor"):
            more += n("ctaw06s01_01", {}).get("damagec", known["aw06s01"]["damage"])
        if p := n("ctaw06s02_02"):
            more += p["ratio2"] * min(1.0, load["held fire"] / 20) if load["held fire"] >= 10 else p["ratio1"] * (load["held fire"] >= 5)
        if p := n("ctaw07s01_01"):
            more += p["dmgRatio1"] if away <= p["distance1"] else p["dmgRatio2"] if away <= p["distance2"] else 0.0
        if p := n("ctaw07s02_01"):
            more += p["ratio"] * load["set off"]
        if p := n("e184"):
            more += (p["incdamage"] + n("ctaw08s03_01", {}).get("incDamage", 0.0)) * self.stacks(uid, ("ember", monster))
        if p := n("aw09s01"):
            if uid in self.second:
                more += p["ratio"] * load["shells"] + n("ctaw09s01", {}).get("ratio", 0.0)
            else:
                more += n("ctaw09s01_01", {}).get("ratio", 0.0) * max(0, load["shots"] - 1)
        if (p := n("e186")) and weak and self.lasts(uid, "spear"):
            more += p["ratio"]
        if (p := n("e100")) and load["matched shot"]:
            more += p["ratio"]
        if "aw10s02" in known and load["forged"]:
            more += 0.5 * load["forged"] + n("aw10s02_talent", {}).get("num_0", 0.0) * self.stacks(uid, "edge")  # OURS: half as much more for each bullet
            if load["forged"] >= 4 and weak:
                more += n("ctaw10s02", {}).get("num_0", 0.0)
        if ("e187" in known) and blast and load["charged"]:
            more += known["e187"]["ct1baseIncDamageRatio" if "ctaw13s02_01" in known else "baseIncDamageRatio"]
        if "ctaw13s02" in known and blast and uid in self.second:
            more += known["ctaw13s02"]["baseArcIncDamageRatio"] + n("ctaw13s02_02", {}).get("num_0", 0.0)
        if "ctaw15s01_02" in known:
            more += 0.05 * max(0, load["rocket", monster])  # OURS: the text has no number
        if (p := n("e202")):
            if load["scoped"]:
                more += (p["aimRatio"] - 1.0) * weak
            elif many > 1:
                more += p["ratio"] - 1.0 + n("ctaw20s01", {}).get("ratio", 0.0) + n("aw20s01_talent", {}).get("num_0", 0.0)
        if p := n("ctaw20s01_02"):
            more += p["ratio"] - 1.0
        return more

    # ---- what happens ----
    def seen(self, events):
        """What the client tells at once: with every shot which bullet it was."""
        self.loose = [data[14] for *_, command, data in events if command == 2 and isinstance(data, dict) and 14 in data]  # CMD_EFFECT, KEY_BULLET_ID

    def instead(self, uid, blast, amount, direct):
        """What a hit does. The grenades of a gun have no number of their own: they are so many of its hits. direct: one of those."""
        known, load = self.session.perks.of(uid), self.session.perks.loads[uid]
        p = known.get("aw16s01")
        load["grenades"] = int(bool(p and blast))
        return direct() * p["ratio"] * (1 + known.get("ctaw16s01_02", {}).get("ratio", 0.0)) if p and blast else amount

    def free(self, uid, data):
        """Whether this shot costs no bullet."""
        known = self.session.perks.of(uid)
        bullet = self.loose.pop(0) if self.loose else None
        self.session.perks.loads[uid]["charged"] = int((data.get(118) or 0.0) >= 0.9)  # KEY_PREPARE_RATIO
        if data.get(245) or bullet in BELLS:  # KEY_NO_COST_BULLET
            return True
        return "a801" in known and self.burst[0] == uid and self.burst[1] % BURST != 0

    def fire(self, slot, uid, known, load, now, before):
        """A shot. load["shots"] has this one already."""
        if self.burst[0] != uid or now - self.burst[2] > PAUSE or self.burst[1] >= BURST:
            self.burst = [uid, 0, now, None, 0]
        self.burst[1], self.burst[2] = self.burst[1] + 1, now
        if self.burst[1] == 1:
            count, until = self.grown.get((uid, "overload"), (0, NEVER))
            seconds = known.get("aw05s01_talent", {}).get("expireTime", 3)
            load["overload"] = max(0, count - max(0, math.ceil((now - until) / seconds))) if count else 0  # they go one by one
        load["held fire"] = load["held fire"] + 1 if now - before < 0.5 else 1
        load["luck"] = random.randrange(1000)
        load["fool shot"] = int(self.lasts(uid, "fool") and not load["fooled"])
        load["matched shot"] = 0
        if self.count[uid, "matched"] > 0:
            self.count[uid, "matched"] -= 1
            load["matched shot"] = 1
        load["forged"] = 0
        load["links"], load["next links"] = load["next links"], 0  # e161: the shot after a precise kill
        load["explosive"], self.count[uid, "explosive"] = self.count[uid, "explosive"], 0
        if load["explosive"]:
            self.show(EXPLOSIVE, 0, 4)
        if uid in self.second:
            buff = way(self.session.weapons[uid]["weaponID"])[0]
            if buff == 493:  # all shells at once
                ammo = self.session.ammo[slot]
                load["shells"], ammo[2] = max(1, ammo[2]), min(1, ammo[2])
            elif buff == FORGED:
                load["forged"] = self.count.pop((uid, "forged"), 0)
            self.second[uid] -= 1
            if self.second[uid] <= 0:
                self.leave(uid, buff)

    def struck(self, slot, uid, known, load, monster, enemy, weak, blast, away, amount, first):
        """A hit. first: of this shot."""
        now, n, magazine, place = time.monotonic(), known.get, self.session.perks, tuple(enemy.pos)
        others, tier = self.session.nine.gifts, self.rank(enemy)
        # Royal Contravene
        if "a801" in known and first:
            same = self.burst[3] in (None, monster)
            self.burst[3], self.burst[4] = monster, self.burst[4] + 1 if same else 0
            if self.burst[4] == BURST and "aw05s01_talent" in known:
                self.grown[uid, "overload"] = [min(3, load["overload"] + 1), now + known["aw05s01_talent"].get("expireTime", 3)]
                self.burst[4] = 0
        if "a800" in known and first:
            stronger = n("ctaw05s01_02", {}).get("num_0", 0.0)
            self.chain(monster, place, amount * CHAIN[0] * (1 + stronger * (2 if weak else 1)), *CHAIN[1:])
        if "ctaw05s01" in known and first:
            load["royal hits"] += 1
            if magazine.left(uid) == 0 and (self.burst[1] >= BURST or "a800" in known):
                more = round(load["royal hits"] * (0.6 if "a800" in known else 0.2))
                if more and load["royal hits"] > (1 if "a800" in known else BURST):
                    load["royal hits"] = 0
                    magazine.load(slot, more)
        # Nemesis 3
        if "e199" in known and first:
            if magazine.same[1] >= CRITICAL or self.lasts(uid, "critical", monster):
                self.until[uid, "critical", monster] = now + (HOLDS_ON if "ctaw02s03" in known else HOLDS)
                if p := n("ctaw02s03_01"):
                    self.count[uid, "nemesis"] += 1
                    if self.count[uid, "nemesis"] % int(p["bullet"]) == 0:
                        magazine.load(slot, int(p["round"]))
        # Polaris Lance
        if "aw03s01" in known and first:
            if load["explosive"]:
                self.sunburst(uid, known, monster, place, tier)
            elif weak:
                magazine.load(slot, 1, free=True)
                self.count[uid, "polar"] += 1
                if self.count[uid, "polar"] >= 4:
                    self.count[uid, "polar"], self.count[uid, "explosive"] = 0, 1
                self.show(EXPLOSIVE, 4 if self.count[uid, "explosive"] else self.count[uid, "polar"], 4)
        # Skyburner's Oath
        if "aw03s02" in known and first:
            self.flames(uid, known, load, monster)
        # Jade Rabbit
        if "aw03s03" in known and first:
            if weak:
                self.count[uid, "row"] += 1
                if self.count[uid, "row"] >= FOOL:
                    self.until[uid, "fool"], load["fooled"] = now + known["aw03s03"]["duration"], 0
            else:
                if load["fool shot"]:
                    magazine.load(slot, 1 + int(n("ctaw03s03_01", {}).get("exBulletNum", 0)), free=True)
                    load["fooled"] = 1
                    self.until.pop((uid, "fool"), None)
                self.count[uid, "row"] = 0
        # Symmetry
        if "aw03s04" in known and first:
            if uid in self.second:
                if p := n("ctaw03s04_02"):
                    self.grow(uid, "hunter", int(p["level"]), p["duration"])
            elif weak:
                self.charge(uid, known, 1)
                if p := n("ctaw03s04_01"):
                    self.grow(uid, "scout", int(p["level"]), p["duration"])
        # Jotunn, whose bolt explodes and burns
        if p := n("aw04s02"):
            self.burn(monster, "jotunn", self.base(uid, True) * n("ctaw04s02_02", {}).get("dotRatio", p["ratio"]), p["buffIterTime"], p["duration"])
        # Riskrunner
        if "e162" in known and first and self.lasts(uid, "conductor") and random.random() < LIKELY:
            p, stronger = known["e162"], 1 + n("ctaw06s01_02", {}).get("ratio", 0.0)
            others.hurt(monster, self.base(uid) * p["firstRatio"] * stronger)
            self.chain(monster, place, self.base(uid) * p["ratio"] * stronger)
            magazine.load(slot, 1, free=True)
        # Lumina's neighbour: fire of the shotgun
        if p := n("e184"):
            if first:
                level = self.grow(uid, ("ember", monster), 5, 4.0)  # OURS: five of them, four seconds
                self.burn(monster, "ember", self.base(uid) * (p["ratioinc"] + n("ctaw08s03_01", {}).get("ratio", 0.0)) * level, 0.5, 4.0)
                if (q := n("ctaw08s03")) and level >= 5 and not self.lasts(uid, "ember rest", monster):
                    self.until[uid, "ember rest", monster] = now + 4.0
                    self.grown.pop((uid, ("ember", monster)), None)
                    r = n("ctaw08s03_02", {})
                    others.blast(place, q["boomrange"] * (1 + r.get("boomRatio", 0.0)), self.base(uid) * q["ratio"] * (1 + r.get("damageRatio", 0.0)))
        # Judgment: lightning when it is at its most
        if (p := n("e216")) and weak and first:
            full = self.session.exotics.stacks(monster) >= known.get("aw08s05", {"num_1": 5})["num_1"]
            if full and not self.lasts(uid, "judged", monster):
                self.until[uid, "judged", monster] = now + known.get("aw08s05", {"num_2": 8.0})["num_2"]
                others.hurt(monster, self.base(uid) * p["ratio"])
            elif full and (q := n("ctaw08s05_02")):
                self.until[uid, "judged", monster] = now + known.get("aw08s05", {"num_2": 8.0})["num_2"]
                others.hurt(monster, self.base(uid) * p["ratio"] * q["ratio"])
        if "ctaw09s02_02" in known and weak:
            self.until[uid, "spear"] = now + SPEAR
        # Izanagi's Burden's pupil: more edge is for kills. Thunderlord and the like: enough hits
        if "e204" in known and first:
            self.count[uid, "thunder"] += 1
            if self.count[uid, "thunder"] >= n("ctaw16s06_01", {}).get("num", BOLTS):
                self.count[uid, "thunder"] = 0
                self.lightning(slot, uid, known, monster, place)
        # Le Monarque
        if (p := n("aw11s02")) and weak and first:
            self.poison(uid, known, monster)
            for other in others.near(place, n("ctaw11s02_01", {}).get("radius", p["range"]), monster):
                self.poison(uid, known, other)
        # Trinity Ghoul
        if first and load["links"] and (p := n("e161")):
            stronger = 1 + n("ctaw11s01_02", {}).get("ratio", 0.0)
            self.chain(monster, place, self.base(uid) * p["damageRatioLink"] * stronger, 8.0, 5)
            if (q := n("ctaw11s01_01")) and weak and load["renewed"] < q["availableTimes"]:
                load["renewed"] += 1
                load["next links"] = 1
        # Ace of Spades has none of these; the storm of e203
        if (p := n("e203")) and weak and first and len(magazine.precise) >= p["maxhit"] and not self.lasts(uid, "storm"):
            self.until[uid, "storm"] = now + NETWORK
            stronger = 1 + n("ctaw10s04_02", {}).get("ratio", 0.0)
            others.blast(place, p["bighitrange"], self.base(uid) * p["bighit"] * stronger)
            for i, other in enumerate(itertools.islice(itertools.cycle(others.near(place, p["bighitrange"]) or [monster]), 4)):  # OURS: four small ones
                self.later(0.3 * (i + 1), lambda other=other: others.hurt(other, self.base(uid) * p["smallhit"] * stronger))
        # the drill
        if (p := n("aw14s01")) and not blast and first:
            share = self.plating() * n("aw14s01_talent", {}).get("num_0", 0.0)
            self.burn(monster, "drill", self.base(uid, True) * p["ratio"] * (1 + share), p["intervalTime"], p["intervalTime"] * p["count"])
            if q := n("ctaw14s01_02") or n("ctaw14s01"):
                amount = self.base(uid, True) * q["ratio"] * (1 + self.plating() * n("aw14s01_talent", {}).get("num_1", 0.0))
                self.later(p["delay"] + p["intervalTime"] * p["count"], lambda: others.blast(place, 2.75, amount))
        load["rocket", monster] += blast
        # Two-Tailed Fox
        if (p := n("e183")) and blast:
            self.burn(monster, "fox", self.base(uid, True) * p["ratio"], p["gapTime"], p["duration"])
            if (q := n("ctaw15s03")) and load["shots"] % 2 == 0 and not load["third"]:
                load["third"] = 1
                more = self.base(uid, True) * (q["ctRatio"] if "ctaw15s03_01" in known else q["ratio"])
                self.later(0.3, lambda: others.blast(place, 5.15, more))

    def plating(self):
        """How much of all that he has is shield."""
        fight = self.session.combat
        return fight.life.get("shield", 0.0) / max(1.0, fight.full.get("shield", 0.0) + fight.full.get("hp", 1.0))

    def flames(self, uid, known, load, monster):
        p = known["aw03s02"]
        rested = load["rest"] * known.get("ctaw03s02_02", known.get("ctaw03s02", {})).get("num_0", 0.0) if "ctaw03s02_01" in known else 0.0
        weapon = self.session.weapons[uid]
        self.burn(monster, "oath", (p["buffDamageAim"] if load["scoped"] else p["buffDamage"]) * combat.better(weapon) * (1 + rested), *FLAME)

    def sunburst(self, uid, known, monster, place, tier):
        """The round of aw03s01 that explodes a moment later, and what then burns."""
        p, rank = known["aw03s01"], SEVERE.get(tier, 2.5) if "e220" in known else 1.0
        amount = self.base(uid) * p["dmgRatio"] * known.get("ctaw03s01_02", {}).get("num_0", 0.0)
        self.later(0.5, lambda: (self.session.nine.gifts.blast(place, 3.0, (self.base(uid) * p["dmgRatio"] + amount) * rank),
                                                    self.burn(monster, "polaris", self.base(uid) * known.get("ctaw03s01_01", {}).get(
                                                        "dotRatio", p["dotRatio"]) * rank, 0.5, 5.0)))

    def poison(self, uid, known, monster):
        p = known["aw11s02"]
        self.burn(monster, "poison", self.base(uid) * known.get("ctaw11s02_02", p)["dotCof"], p["buffGapTime"], p["buffTime"])

    def lightning(self, slot, uid, known, monster, place):
        """From the sky (aw16s06)."""
        p = known["aw16s06"]
        self.session.nine.gifts.blast(place, 4.0, self.base(uid) * p["ratio"] * (1 + known.get("ctaw16s06_01", {}).get("num_1", 0.0)))
        if q := known.get("ctaw16s06"):
            self.session.perks.load(slot, int(q["bullet"]))

    def charge(self, uid, known, by):
        """The Dynamic Charge of aw03s04."""
        most = int(known.get("ctaw03s04", {}).get("chargeLevel", 15))
        self.show(CHARGES, self.grow(uid, "charge", most, FOREVER, by), most)

    def lands(self, spell, monster, hit):
        """What the client has cast for a weapon has reached an enemy. Returns whether that was one of them."""
        perk, session = SPELLS.get(spell), self.session
        ammo = session.ammo.get(session.slot)
        if not perk:
            return False
        known = session.perks.of(ammo[0]) if ammo else {}
        if perk not in known or not (enemy := session.enemies.find(monster)):
            return True
        uid, load = ammo[0], session.perks.loads[ammo[0]]
        if perk == "aw04s02":  # the bolt itself
            amount = self.base(uid, True)
            amount *= session.perks.stronger(monster, enemy, False, True, math.dist(session.position, enemy.pos))
            session.damage(monster, hit, amount, False, how=ammo[1], blast=True)
            p = known["aw04s02"]
            self.burn(monster, "jotunn", self.base(uid, True) * known.get("ctaw04s02_02", p).get("dotRatio", p["ratio"]), p["buffIterTime"], p["duration"])
        elif perk == "aw03s02":
            self.flames(uid, known, load, monster)
        elif perk == "aw03s04":
            p, layers = known.get("e208", {}), self.count[uid, "power"]
            amount = p.get("explodeDamage", 249) * combat.better(session.weapons[uid]) * (1 + p.get("explodeDamageRatio", 0.2) * layers)
            amount *= 1 + known.get("ctaw03s04_02", {}).get("damageRatio", 0.0) * self.stacks(uid, "hunter")
            session.damage(monster, hit, amount, False, how=ammo[1], blast=True)
        return True  # 2114 is sunburst

    def killed(self, slot, uid, known, load, monster, enemy, weak, tier, quick):
        """An enemy, by this weapon in his hands."""
        n, now, place, others = known.get, time.monotonic(), tuple(enemy.pos), self.session.nine.gifts
        if (p := n("ctaw03s01")) and weak:
            others.blast(place, p["boomRange"], self.base(uid) * p["damageRatio"] * (1 + n("ctaw03s01_02", {}).get("num_0", 0.0)), monster)
        if "aw03s04" in known and uid not in self.second:
            self.charge(uid, known, 2 if weak else 1)
        if p := n("ctaw04s02_01"):
            for other in others.near(place, p["radius2"] if tier > 2 else p["radius1"], monster):
                self.burn(other, "jotunn", self.base(uid, True) * n("ctaw04s02_02", p)["dotRatio"], 0.25, p["duration"])
        if "aw06s01" in known and self.lasts(uid, "conductor"):
            self.until[uid, "conductor"] += LONGER
        if "e186" in known and weak:
            self.until[uid, "spear"] = now + SPEAR
        if (p := n("aw10s02_talent")) and weak:
            self.grow(uid, "edge", int(p.get("maxStack", 4)) if p.get("maxStack", 4) >= 1 else 4, FOREVER)
        if (p := n("aw10s04")) and weak:
            others.blast(place, p["range"], self.base(uid) * p["ratio"] * (1 + n("ctaw10s04_02", {}).get("ratio", 0.0)), monster)
        if "e161" in known and (weak or "ctaw11s01" in known):
            load["next links"], load["renewed"] = 1, 0
        if (p := n("ctaw11s02")) and quick + (tier > 2) >= 2:
            self.session.combat.heal(p["heal"])
            self.until[uid, "swift"] = now + 5.0
        if "aw16s06" in known:
            self.lightning(slot, uid, known, monster, place)
        if (p := n("e213")) and load["grenades"]:
            self.session.perks.load(slot, p["reload"])
        if p := n("e210"):
            self.until[uid, "drilled"] = now + p["buffDuration"]

    def gone(self, monster):
        for key in [key for key in self.dots if key[0] == monster]:
            del self.dots[key]

    def cracked(self, uid, known, monster, same):
        """The shield of an enemy is gone. same: it was of the element of the hit."""
        if "e100" in known and same:
            self.session.perks.load(self.session.slot, 1.0)
            self.count[uid, "matched"] = 5  # from its text
        if (p := known.get("ctaw05s03_01")) and monster in self.session.places:
            self.session.nine.gifts.blast(self.session.places[monster], 5.0, self.base(uid) * p["ratio"], monster)

    def pierces(self, how, shinka=False):
        """How much more a weapon does to a shield."""
        uid = self.session.perks.hand
        known = self.session.perks.of(uid) if isinstance(how, str) else {}
        if p := known.get("aw05s03"):
            return p["ratio"] if shinka else p["penRatio"]
        return 1.0

    def reloaded(self, slot, uid, known, load, empty):
        """empty: which share of the magazine was used. Returns what the next one begins with."""
        kept, others = {}, self.session.nine.gifts
        if p := known.get("e217"):  # Sunshot's cousin: everything that burns goes off
            burning = [one for one, fire in self.session.exotics.fires.items() if fire[0] > time.monotonic()]
            left = 1 - empty
            grown = p["cof2"] if left <= p["pct2"] else p["cof1"] if left <= p["pct1"] else 0.0
            more = 1 + grown + known.get("ctaw07s02_02", {}).get("ratio", 0.0) + known.get("aw07s02_talent", {}).get("num_1", 0.0)
            for one in burning:
                others.hurt(one, self.base(uid) * p["ratio"] * more)
            if q := known.get("ctaw07s02_01"):
                kept["set off"] = min(int(q["maxLevel"]), len(burning))
        if self.count.pop((uid, "row"), 0) and "aw03s03" in known:
            self.until.pop((uid, "fool"), None)
        if uid in self.second and way(self.session.weapons[uid]["weaponID"])[0] == 2712:
            self.leave(uid, 2712)
        return kept

    def attacked(self, kind):
        """An enemy hurts him with this element. Returns which share of it he feels."""
        uid, share = self.session.perks.hand, 1.0
        known = self.session.perks.of(uid)
        if p := known.get("aw06s01"):
            if kind == gifts.ARC:
                if self.lasts(uid, "conductor"):
                    share -= known.get("ctaw06s01_01", {}).get("decArcDamagec", p["decArcDamage"])
                self.until[uid, "conductor"] = max(self.until.get((uid, "conductor"), NEVER), time.monotonic() + SURGE)
        if (p := known.get("e205")) and self.plate and self.plate[0] > 0:
            q = known.get("ctaw16s05", p)
            share -= {gifts.ARC: q.get("decArc", 0.0), gifts.SOLAR: q["decSolar"], gifts.VOID: q["decVoid"]}.get(kind, q["decKinetic"])
        return share

    def suffers(self, damage):
        """The plate of aw16s05 takes some of the damage. Returns what is left."""
        if not self.plate or self.plate[0] <= 0:
            return damage
        caught = min(self.plate[0], damage)
        self.plate[0] -= caught
        if self.plate[0] <= 0:
            self.plate[1] = time.monotonic()
            ammo, known = self.session.ammo.get("energy"), self.session.perks.of(self.session.perks.hand)
            if ammo and (p := known.get("ctaw16s05")):
                self.session.perks.load("energy", p.get("num_2", 0.5))
        return damage - caught

    def ability(self):
        """He uses one of his abilities. ctaw06s01: with arc that wakes the weapon."""
        for uid, known in self.session.perks.all:
            if "ctaw06s01" in known and gifts.element(self.session) == gifts.ARC:
                self.until[uid, "conductor"] = time.monotonic() + SURGE

    # ---- what the client has to know ----
    def hands(self):
        found, now = collections.Counter(), time.monotonic()
        for slot, ammo in list(self.session.ammo.items()):
            uid = ammo[0]
            known, load = self.session.perks.of(uid), self.session.perks.loads[uid]
            n = known.get
            if (p := n("e160")) and slot == self.session.slot and now - self.session.perks.fired < 0.6:
                q = n("ctaw01s01", p)
                share = 1 - q["intervalCof"] * min(1.0, load["held fire"] / q["maxEnergy"])
                found[f"incFireSpeed@add@Arms@{slot}"] += 1 / share - 1
                found[f"addonHitRange@add@Arms@{slot}"] += 100 * p["rangeCof"] * min(p["maxEnergy"], load["held fire"]) / 2  # OURS: points of a share
            if (p := n("ctaw03s03_02")) and self.lasts(uid, "fool"):
                interval = combat.weapon(ammo[1])[0].get("intervalTime", 0.4)
                found[f"incFireSpeed@add@Arms@{slot}"] += interval / (interval + p["intervalTime"]) - 1
            if (p := n("ctaw03s04_01")) and uid not in self.second:
                found[f"incFireSpeed@add@Arms@{slot}"] += p["fireSpeed"] * self.stacks(uid, "scout")
            if (p := n("ctaw04s02")) and len(self.session.nine.gifts.near(self.session.position, combat.NEAR)) >= 2:
                found[f"prepareTime@multi@Arms@{slot}"] += p["chargeTime"]
            if (p := n("ctaw11s02")) and self.lasts(uid, "swift"):
                found[f"prepareTime@multi@Arms@{slot}"] += p["preparetime"]
            if (p := n("a801")) and self.session.perks.same[1] >= BURST and uid == self.session.perks.hand and now - self.session.perks.fired < 3.0:
                found[f"prepareTime@multi@Arms@{slot}"] += n("ctaw05s01", {"prepare": -0.1})["prepare"]  # OURS: that it is as much as this
            if (p := n("e186")) and self.lasts(uid, "spear"):
                found[f"addonOperationalCoe@add@Arms@{slot}"] += 30  # OURS
                found[f"addonHitRange@add@Arms@{slot}"] += 30
            if (p := n("e210")) and self.lasts(uid, "drilled"):
                found[f"addonReloadTime@add@Arms@{slot}"] += p["addonReloadTime"]
        return {name: round(value, 4) for name, value in found.items() if value}

    # ---- the part of the client ----
    def wanted(self):
        """{skill: the entry of PerkProData} of the weapon in his hands."""
        session, ammo = self.session, self.session.ammo.get(self.session.slot)
        weapon = ammo and session.weapons.get(ammo[0])
        if not weapon or not session.perks.usable:
            return {}
        mine = combat.table("WeaponData").get(weapon["weaponID"], {}).get("fixPerkPropID")
        names = [mine, *perks.names(weapon), *session.perks.of(ammo[0])]
        return {skill: entry for perk in dict.fromkeys(names) if perk and perks.SUFFIX.sub("", perk) not in DONE and perk not in DONE
                for skill, entry in passives(perk)}

    def record(self, skill, weapon):
        cid, entry = self.cids[skill]
        return {"skillID": skill, "enable": True, "button": 0, "servercid": cid, "cid": cid,
                "args": {"perkProID": entry, "weaponID": weapon["weaponID"], "equipUID": weapon.get("uid", "")}}

    def tell(self):
        """The passives of the weapon that he has in his hands now, and no others."""
        session = self.session
        known = session.abilities.known.get("SkillLite_skillData")
        if known is None or session.avatar_id not in session.guids or session.beginner:
            return
        uid = session.perks.hand
        weapon = session.weapons.get(uid)
        wanted = self.wanted()
        fresh = session.guids[session.avatar_id] != self.guid
        if fresh:
            self.guid = session.guids[session.avatar_id]
            self.cids = {}
        if self.held != uid:  # what they change is that of the weapon in his hands: they begin again
            wanted, self.held = {}, uid
        for skill in [skill for skill in self.cids if self.cids[skill][1] != wanted.get(skill)]:
            del self.cids[skill]
            if known.pop(skill, None):
                session.set_attr(session.avatar_id, ["SkillLite_skillData", skill], None)
        for skill, entry in wanted.items():
            if skill not in self.cids and skill not in known:
                self.cids[skill] = NUMBERS + 2 * next(session.combat.numbers), entry
                known[skill] = self.record(skill, weapon)
                session.set_attr(session.avatar_id, ["SkillLite_skillData", skill], known[skill])

    def loadout(self):
        """prologue.skills has given him others: ours are gone."""
        self.cids, self.held = {}, None

    def tick(self, now):
        """Ten times a second."""
        session = self.session
        self.tell()
        due, self.soon = [one for one in self.soon if one[0] <= now], [one for one in self.soon if one[0] > now]
        for _, what in due:
            what()
        for (monster, what), dot in list(self.dots.items()):
            if session.monsters.get(monster, 0) <= 0:
                self.dots.pop((monster, what), None)
                continue
            due = 0
            while dot[1] <= min(now, dot[0]):
                dot[1] += dot[2]
                due += 1
            if due:
                more = 1.0
                if what == "poison" and (p := next((known["e222"] for _, known in session.perks.all if "e222" in known), None)):
                    enemy = session.enemies.find(monster)
                    more += p["num_0"] * bool(enemy and self.rank(enemy) <= 2)
                session.nine.gifts.hurt(monster, dot[3] * due * more)
            if dot[0] <= now and self.dots.get((monster, what)) is dot:
                del self.dots[monster, what]
        for slot, ammo in list(session.ammo.items()):
            known = session.perks.of(ammo[0])
            if slot == session.slot:
                if (p := known.get("ctaw03s02")) and now - session.perks.fired > 1.0 and now - self.until.get((ammo[0], "refill"), NEVER) >= 1.0:
                    self.until[ammo[0], "refill"] = now
                    session.perks.load(slot, int(p.get("num_2", 3)))
                if p := known.get("e205"):
                    self.shielded(p, now)
            elif (p := known.get("ctaw01s01_01")) and now - self.until.get((ammo[0], "holster"), now - 9) >= 1.0:
                self.until[ammo[0], "holster"] = now
                session.perks.load(slot, p["ratio"] / 5)  # OURS: a quarter of the magazine in five seconds

    def shielded(self, p, now):
        """aw16s05: with all of his health he has a plate while he aims."""
        fight = self.session.combat
        full = fight.full.get("hp", 0.0) + fight.full.get("shield", 0.0)
        if self.session.perks.aims is None:
            if self.plate and self.plate[0] > 0:
                self.plate = None
        elif not self.plate and fight.life.get("hp", 0.0) >= fight.full.get("hp", 1.0) or self.plate and self.plate[0] <= 0 and now - self.plate[1] > SPAN:
            self.plate = [p["shieldRatio"] * full, NEVER]
