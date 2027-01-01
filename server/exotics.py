"""What an exotic weapon does by itself in a fight, the nodes of its catalyst that change that, and the talent of its third resonance slot
(docs/upgrades.md). WeaponData.fixPerkPropID names the perk; what it does and when is from its text (PerkItemData.perkBaseDesc), the numbers are its
own (descParam). Only those are here whose text has a number and waits for something that the server knows."""
import collections
import random
import time

import combat
import handling
import perks
import telesto

NEVER = perks.NEVER
SPINNING = 0.5  # OURS: with a longer pause between two shots the barrel has stopped
BURST = 3  # Crimson: shots of one burst
ENDS, ENDS_LAST = 3, 8.0  # from the text of aw08s02_talent: precise last shots in a row, and seconds
TICK, BURNS = 0.25, 5.0  # from the text of aw07s02: seconds
HARVEST = 3  # OURS: with so many kills e219 is at its most
TOLD = {"aw02s02": {"num_0": 5.0, "num_1": 0.2, "num_2": 5}, "aw06s02": {}, "aw01s01": {}}  # their texts have the numbers, but descParam does not
PAID, SETTLED, STEPS = "aw08s04 hip", "aw08s04 aim", 4  # aw08s04, "Paid in Full" and "One by One" (our names): so many hits until it is at its most (stack)
MULTI = 2, 3.0  # OURS: kills in so many seconds are a multikill (e180)


def own(weapon):
    """The perk that is the weapon itself."""
    return combat.table("WeaponData").get(weapon, {}).get("fixPerkPropID")


class Exotics:
    """Of the weapons that a session's player has with him. perks.py tells what happens."""
    def __init__(self, session):
        self.session = session
        self.reset()

    def reset(self):
        """He comes to another place."""
        self.glow = {}  # uid -> stacks of Vivid, until he dies
        self.marks = {}  # enemy -> [stacks of Judgment, until when, how long each holds, (how many go over to others, how far) or None]
        self.fires = {}  # enemy -> [until when, when it hurts next, how much, how far it spreads when the enemy dies]
        self.since = {}  # uid -> since when he fires without a pause
        self.until = {}  # (uid, perk) -> until when something holds
        self.curse = {}  # uid -> [stacks of Cursed Thrall (aw02s02), until when]
        self.lender = None  # the weapon from which a heavy one has got its Vivid
        self.dues = {}  # (uid, PAID or SETTLED) -> [hits, until when]
        self.bonds = telesto.Bonds()
        self.faster = {}  # uid -> how much faster it fires until the next reload

    def known(self, weapon):
        """{perk: its numbers}: what every such weapon has, and the talent if its slot is open."""
        perk, found = own(weapon), {}
        if perk:
            found[perk] = perks.numbers(perk) or TOLD.get(perk, {})
        row = combat.table("WeaponExoticResonanceData").get(weapon, {})
        level = self.session.resonance.talent(weapon)
        if level and (talent := row.get("TalentId")):
            tier = row.get("TalentPerkDescParam", {}).get(str(level))
            share = row.get("TalentStartCof", {}).get(str(level), 1.0)
            n = perks.numbers(talent)
            found[talent] = perks.read(tier) if tier else {name: value * share for name, value in n.items()}
        return found

    def stacks(self, monster):
        count, until = self.marks.get(monster, (0, NEVER))[:2]
        return count if until > time.monotonic() else 0

    def cursed(self, uid, known, now):
        """How many stacks of its curse a weapon has. A catalyst lets some of them stay."""
        count, until = self.curse.get(uid, (0, NEVER))
        kept = (known.get("ctaw02s02_02") or known.get("ctaw02s02") or {"num_0": 0})["num_0"]
        return count if until > now else min(count, int(kept))

    @staticmethod
    def vivid(known):
        """How much each stack of the Vivid is worth."""
        return (known.get("ctaw07s01_02") or known.get("ctaw07s01") or {"num_1": known["aw21s01"]["num_0"]})["num_1"]

    def given(self, uid, rival=False):
        """What the Vivid does that a heavy weapon has got from another (e189). rival: to another player."""
        known = self.session.perks.of(self.lender, rival)
        return self.glow.get(uid, 0) * self.vivid(known) if uid != self.lender and "aw21s01" in known else 0.0

    def due(self, uid, which):
        """How far one of the two bonuses of aw08s04 has grown, 0 to 1."""
        count, until = self.dues.get((uid, which), (0, NEVER))
        return count / STEPS if until > time.monotonic() else 0.0

    def owe(self, uid, which, seconds, hits=1):
        self.dues[uid, which] = [min(STEPS, round(self.due(uid, which) * STEPS) + hits), time.monotonic() + seconds]

    # ---- how much harder a hit is ----
    def stronger(self, uid, known, load, monster, weak, lower):
        """lower: whether the bullet was one of the second half of the magazine."""
        more, now = 0.0, time.monotonic()
        if "aw21s01" in known:  # Concerto: Vivid
            more += self.glow.get(uid, 0) * (self.vivid(known) + known.get("aw07s01_talent", {}).get("num_1", 0.0))
        if p := known.get("aw02s02"):
            more += p["num_1"] * self.cursed(uid, known, now)
        if p := known.get("aw01s02"):
            more += p["num_0"] * (lower or load["inherits"] > 0)
        if p := known.get("aw08s04"):
            most = p["num_4"] + known.get("aw08s04_talent", {}).get("num_2", 0.0)
            more += p["num_1"] * self.due(uid, PAID) + weak * most * self.due(uid, SETTLED)
        if (p := known.get("aw20s01_talent")) and weak and load["scoped"]:
            more += p["num_1"]
        if p := known.get("aw08s05"):
            more += p["num_0"] * self.stacks(monster)
        if p := known.get("ctaw08s02_02") or known.get("ctaw08s02"):
            if load["shots"] % BURST == 0:
                more += p["num_0"]
            elif self.until.get((uid, "aw08s02_talent"), NEVER) > now:
                more += p["num_0"] * known["aw08s02_talent"]["num_0"]
        if (p := known.get("ctaw10s04_01")) and weak and self.until.get((uid, "ctaw10s04_01"), NEVER) > now:
            more += p["num_1"]
        if (p := known.get("e218")) and weak and load["avenges"]:
            more += p["num_0"] / 100  # its text has the number without a %
        if p := known.get("ctaw01s01_02"):
            firing = now - self.since.get(uid, now)
            more += p["num_3"] if firing >= p["num_2"] else p["num_1"] if firing >= p["num_0"] else 0.0
        return more

    # ---- what happens ----
    def fire(self, uid, known, load, now, before):
        """A shot. before: when the last one was. load["shots"] has this one already."""
        if now - before > SPINNING or uid not in self.since:
            self.since = {uid: now}
        if (p := known.get("aw07s01_talent")) and "aw21s01" in known:
            load["melody"] += 1
            if load["melody"] % p["num_0"] == 0:
                self.shine(uid, known)

    def shine(self, uid, known):
        self.glow[uid] = min(int(known["aw21s01"]["num_1"]), self.glow.get(uid, 0) + 1)

    def struck(self, uid, known, load, monster, weak):
        """The first hit of a shot."""
        now = time.monotonic()
        if (p := known.get("aw08s05")) and weak:
            spread = known.get("ctaw08s05")
            self.marks[monster] = [min(int(p["num_1"]), self.stacks(monster) + 1), now + p["num_2"], p["num_2"],
                                   spread and (int(spread["num_0"]), spread["num_1"])]
        if p := known.get("aw07s02"):
            weapon = self.session.weapons[uid]
            base = combat.weapon(weapon["weaponID"])[1].get("maxHitDamageMonster", 25.0) * combat.better(weapon)
            self.light(monster, base * p["num_1"] * (1 + self.until_burns(uid, known, now)), known.get("ctaw07s02", {}).get("num_0", 0.0))
        if p := known.get("aw08s04"):
            if not load["scoped"]:
                self.owe(uid, PAID, p["num_0"])
            elif weak:
                self.owe(uid, SETTLED, p["num_3"])
        if "aw08s02_talent" in known and load["shots"] % BURST == 0:
            load["ends"] = load["ends"] + 1 if weak else 0
            if load["ends"] >= ENDS:
                load["ends"], self.until[uid, "aw08s02_talent"] = 0, now + ENDS_LAST
        if "ctaw10s04_01" in known and weak and len(self.session.perks.precise) > 1:  # e203: quick precise hits make a storm
            self.until[uid, "ctaw10s04_01"] = now + known["ctaw10s04_01"]["num_0"]

    def until_burns(self, uid, known, now):
        """How much more a fire hurts after a reload has set the burning ones off (e217)."""
        return known["e217"]["num_0"] if self.until.get((uid, "e217"), NEVER) > now else 0.0

    def swap(self, slot, uid):
        """He takes another weapon into his hands. e189: the heavy one gets a full magazine and some of the Vivid."""
        session = self.session
        for other, ammo in list(session.ammo.items()):
            known = session.perks.of(ammo[0])
            if other != slot and slot == "energy" and "e189" in known and self.glow.get(ammo[0]):
                session.perks.load(slot, 1.0)
                count = min(int(known["e189"]["num_0"]), self.glow[ammo[0]])
                self.glow[ammo[0]] -= count
                self.glow[uid], self.lender = count, ammo[0]

    def light(self, monster, amount, spreads):
        """It burns, or goes on doing so. OURS: that a second fire does not come on top."""
        now = time.monotonic()
        old = self.fires.get(monster)
        self.fires[monster] = [now + BURNS, old[1] if old and old[0] > now else now + TICK, amount, spreads]

    def killed(self, slot, uid, known, load, weak, lower):
        """An enemy, by this weapon in his hands."""
        now, magazine = time.monotonic(), self.session.perks
        if "aw21s01" in known:
            if self.glow.get(uid):
                magazine.load(slot, 1.0)
            self.shine(uid, known)
        if p := known.get("aw02s02"):
            longer = known.get("ctaw02s02_01", {"num_0": p["num_2"], "num_1": p["num_0"]})
            count = min(int(longer["num_0"]), self.cursed(uid, known, now) + 1)
            self.curse[uid] = [count, now + longer["num_1"]]
            magazine.load(slot, 1.0)
            if count >= longer["num_0"] and (q := known.get("e221")):
                magazine.overfill(slot, q["num_0"], 1.0 + q["num_0"])
        if "aw06s02" in known:
            magazine.load(slot, 1.0)
        if p := known.get("aw01s02"):
            if lower and random.random() < p["num_1"]:  # how much health the text does not say
                magazine.mend()
            if lower and "ctaw01s02_01" in known:
                load["bequeaths"] = 1
        if (p := known.get("aw08s04")) and "ctaw08s04" in known and (weak or not load["scoped"]):
            self.owe(uid, *((SETTLED, p["num_3"]) if load["scoped"] else (PAID, p["num_0"])), STEPS)
        if "ctaw10s04_01" in known and weak:  # aw10s04: a precise final blow makes a lightning arrow
            self.until[uid, "ctaw10s04_01"] = now + known["ctaw10s04_01"]["num_0"]
        if "e218" in known and weak:
            magazine.load(slot, 1)
            load["avenges"] = 1
        if "e180" in known and sum(now - when < MULTI[1] for when in magazine.kills[uid]) >= MULTI[0]:
            for each in list(self.session.ammo):
                magazine.load(each, 1.0)

    def gone(self, monster, place):
        """An enemy is dead, whoever it was."""
        now, others = time.monotonic(), self.session.nine.gifts
        fire, count, mark = self.fires.pop(monster, None), self.stacks(monster), self.marks.pop(monster, None)
        if fire and fire[0] > now and fire[3]:
            for other in others.near(place, fire[3], monster):
                self.light(other, *fire[2:])
        if count and mark[3]:
            most, radius = mark[3]
            for other in others.near(place, radius, monster):
                self.marks[other] = [max(self.stacks(other), min(count, most)), now + mark[2], *mark[2:]]

    def reloaded(self, slot, uid, known, load, empty):
        """load: what has happened with the magazine before. empty: which share of it was used. Returns what the next one begins with."""
        if (p := known.get("e219")) and load["kills"]:
            self.session.perks.gifts[uid, "e219"] = p["num_0"] * min(HARVEST, load["kills"]) / HARVEST
            self.session.perks.others(slot, 1.0)
        self.faster.pop(uid, None)
        now = time.monotonic()
        if (p := known.get("e217")) and self.fires:
            if not self.until_burns(uid, known, now):
                for fire in self.fires.values():
                    fire[2] *= 1 + p["num_0"]
            self.until[uid, "e217"] = now + BURNS
        if "ctaw08s04_02" not in known:
            for which in PAID, SETTLED:
                self.dues.pop((uid, which), None)
        if p := known.get("aw07s02_talent"):
            self.faster[uid] = p["num_0"] * empty
        return {"inherits": 1} if load["bequeaths"] else {}

    def died(self):
        self.glow = {}

    def hands(self):
        """What the client has to know (handling.py)."""
        found, now = collections.Counter(), time.monotonic()
        for slot, ammo in list(self.session.ammo.items()):
            uid = ammo[0]
            known, faster = self.session.perks.of(uid), f"{handling.RATE}@add@Exotic@{slot}"
            found[faster] += self.faster.get(uid, 0.0)
            if (p := known.get("e221")) and "aw02s02" in known:
                most = known.get("ctaw02s02_01", {"num_0": known["aw02s02"]["num_2"]})["num_0"]
                if self.cursed(uid, known, now) >= most:  # the text says 20 %, the server counts with the time between two shots
                    found[faster] += 1 / (1 + p["intervalRatio"]) - 1 if "intervalRatio" in p else p["num_1"]
            if p := known.get("aw08s04"):
                paid, talent = self.due(uid, PAID), known.get("aw08s04_talent", {})
                found[f"{handling.RELOAD_TIME}@multi@Exotic@{slot}"] -= (p["num_2"] + talent.get("num_1", 0.0)) * paid
                found[faster] += talent.get("num_0", 0.0) * paid
                found[f"{handling.PRECISE}@add@Exotic@{slot}"] += p["num_5"] * self.due(uid, SETTLED)
        return {name: round(value, 4) for name, value in found.items() if value}

    def tick(self, now):
        """Ten times a second."""
        for monster, fire in list(self.fires.items()):
            if self.session.monsters.get(monster, 0) <= 0:
                self.fires.pop(monster, None)
                continue
            due = 0
            while fire[1] <= min(now, fire[0]):
                fire[1] += TICK
                due += 1
            if due:
                self.session.nine.gifts.hurt(monster, fire[2] * due)
            if fire[0] <= now and self.fires.get(monster) is fire:
                del self.fires[monster]

