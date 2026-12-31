"""What some exotic weapons do besides their shots: lightning, storms, chains, explosions, fire and poison (docs/upgrades.md). Their texts have no number,
so these are those of the real server: PerkProData.perkProParams, as shares of a plain shot. What none of the two says is ours, and stands here at the top."""
import collections
import random
import time

import combat
import gifts
import handling
import perks

ALL = perks.NEVER
BLAST, FUSE = 3.0, 0.8  # Polaris Lance: metres of its explosive round, as its catalyst has for the other explosion; seconds until it goes off
SCORCH = 5.0, 0.5  # seconds that something burns, and between two times: those of the Two-Tailed Fox (e183)
LANCE = 4  # from the text of aw03s01: precise hits
CONDUCTS, CHAINS, JUMPS, LINKS = 5.0, 0.25, 8.0, 3  # Riskrunner: seconds; how often a shot makes a chain; metres from one to the next; how many
FLAMES = 5  # The Old Prefect: hits in a row until the fire is at its most and, with the catalyst, explodes
STORM, REST = 3, 2.0  # Cloudstrike: quick precise hits for a storm; seconds until the next one
STRIKE, HITS = 3.0, 12  # Thunderlord (16s06): metres of a lightning strike; hits for one, without the node that names 8
RANKS = {1: "Normal", 2: "Elite", 3: "Shinka"}  # MonsterPrefab.numericTier -> as e220 calls them; the others are bosses


def tier(enemy):
    return combat.table("BasePrefab/MonsterPrefab").get(enemy.prefab_id, {}).get("numericTier", 1) if enemy else 1


class Ill:
    """What goes on hurting an enemy."""
    def __init__(self, until, every, now):
        self.until, self.every, self.next, self.amount, self.stacks, self.worse = until, every, now + every, 0.0, 0, 0.0


class Storms:
    """Of the weapons of a session's player. exotics.py tells what happens."""
    def __init__(self, session):
        self.session = session
        self.reset()

    def reset(self):
        self.soon = []  # (when, what to do)
        self.ills = {}  # (enemy, perk) -> Ill
        self.count = collections.Counter()  # (uid, what) -> how many since the last time
        self.last = {}  # (uid, what) -> when
        self.conducts = {}  # uid -> until when Riskrunner is an Arc conductor
        self.quick = []  # precise hits, one soon after the other

    # ---- helpers ----
    def shot(self, uid):
        """What a plain shot of the weapon does."""
        weapon = self.session.weapons[uid]
        return combat.weapon(weapon["weaponID"])[1].get("maxHitDamageMonster", 25.0) * combat.better(weapon)

    def place(self, monster):
        return tuple(self.session.places[monster])

    def later(self, seconds, what):
        self.soon.append((time.monotonic() + seconds, what))

    def burn(self, monster, perk, amount, lasts, every):
        """It goes on hurting, from now on for so long. A second one does not come on top."""
        now, old = time.monotonic(), self.ills.get((monster, perk))
        ill = old if old and old.until > now else Ill(now, every, now)
        ill.until, ill.amount = now + lasts, amount
        self.ills[monster, perk] = ill
        return ill

    def rank(self, known, monster):
        """e220: the higher the rank of the enemy, the more his explosive rounds and their fire hurt."""
        p = known.get("e220")
        return p.get(RANKS.get(tier(self.session.enemies.find(monster)), "Boss"), 1.0) if p else 1.0

    # ---- what happens ----
    def stronger(self, uid, known):
        """How much more a hit does."""
        if (p := known.get("aw06s01")) and self.charged(uid):
            return known.get("ctaw06s01_01", {}).get("damagec", p["damage"])
        return 0.0

    def worse(self, monster):
        """How much more a hit of The Old Prefect does to somebody who burns by it."""
        ill = self.ills.get((monster, "e184"))
        return ill.worse * ill.stacks if ill and ill.until > time.monotonic() else 0.0

    def fire(self, uid, known, slot, left):
        """A shot. left: how many bullets there were before."""
        if self.count[uid, "loaded"]:  # Polaris Lance: this one is explosive
            self.count[uid, "loaded"], self.count[uid, "explosive"] = 0, 1
        else:
            self.count[uid, "explosive"] = 0
        if "ctaw05s01" in known and left <= 1:  # Royal Contravene: the last one. It has to land first
            self.later(0.3, lambda: self.refill(uid, slot))

    def refill(self, uid, slot):
        hits, self.count[uid, "hits"] = self.count[uid, "hits"], 0
        if hits and self.session.ammo.get(slot, (None,))[0] == uid:
            self.session.perks.load(slot, hits)

    def reloaded(self, uid):
        self.count[uid, "hits"] = 0

    def struck(self, uid, known, slot, monster, weak, place):
        """The first hit of a shot. place: where that is; if it has killed him, places does not have him any more."""
        session, now, plain = self.session, time.monotonic(), self.shot(uid)
        self.count[uid, "hits"] += "ctaw05s01" in known
        if p := known.get("aw03s01"):
            if self.count[uid, "explosive"]:
                self.count[uid, "explosive"] = 0
                self.later(FUSE, lambda: self.bang(uid, known, monster, plain))
            if weak:
                session.perks.load(slot, 1, free=True)
                self.count[uid, "lance"] += 1
                if self.count[uid, "lance"] >= LANCE:
                    self.count[uid, "lance"], self.count[uid, "loaded"] = 0, 1
        if (p := known.get("e162")) and self.charged(uid) and random.random() < CHAINS:
            session.perks.load(slot, 1, free=True)
            self.chain(monster, place, plain * (1 + known.get("ctaw06s01_02", {}).get("ratio", 0.0)), p["firstRatio"], p["ratio"])
        if p := known.get("e184"):
            self.scorch(known, p, monster, place, plain)
        if (p := known.get("e203")) and weak:
            self.quick = [when for when in self.quick if now - when < perks.RAPID * STORM] + [now]
            if len(self.quick) >= STORM and now - self.last.get((uid, "storm"), ALL) > REST:
                self.quick, self.last[uid, "storm"] = [], now
                self.bolted(uid, known, now)
                self.storm(p, place, plain * (1 + known.get("ctaw10s04_02", {}).get("ratio", 0.0)))
        if p := known.get("aw11s02"):
            self.poison(known, p, monster, plain)
            if weak:
                for other in session.nine.gifts.near(place, known.get("ctaw11s02_01", {}).get("radius", p["range"]), monster):
                    self.poison(known, p, other, plain)
        if "e204" in known:
            self.count[uid, "strike"] += 1
            if self.count[uid, "strike"] >= known.get("ctaw16s06_01", {}).get("num", HITS):
                self.count[uid, "strike"] = 0
                self.strike(uid, known, slot, place)

    def bolted(self, uid, known, now):
        """Cloudstrike: for a while precise hits are stronger after lightning (exotics.stronger)."""
        if p := known.get("ctaw10s04_01"):
            self.session.exotics.until[uid, "ctaw10s04_01"] = now + p["num_0"]

    def killed(self, uid, known, slot, monster, weak, place):
        """An enemy, by this weapon in his hands."""
        gifts_, plain = self.session.nine.gifts, self.shot(uid)
        if (p := known.get("ctaw03s01")) and weak:
            best = known.get("ctaw03s01_02", {})
            gifts_.blast(place, best.get("boomRange", p["boomRange"]), plain * best.get("damageRatio", p["damageRatio"]), monster)
        if "aw06s01" in known and self.charged(uid):
            self.conducts[uid] = time.monotonic() + CONDUCTS
        if (p := known.get("aw10s04")) and weak:
            gifts_.blast(place, p["range"], plain * (p["ratio"] + known.get("ctaw10s04_02", {}).get("ratio", 0.0)), monster)
        if "aw16s06" in known:
            self.strike(uid, known, slot, place, monster)

    def judged(self, uid, known, monster, before, now):
        """08s05: his marks have become so many. With the last one lightning strikes at once."""
        if (p := known.get("e216")) and before < known["aw08s05"]["num_1"] <= now:
            self.session.nine.gifts.hurt(monster, self.shot(uid) * p["ratio"])

    # ---- its effects ----
    def bang(self, uid, known, monster, plain):
        """The explosive round of Polaris Lance."""
        p, session = known["aw03s01"], self.session
        if monster not in session.places:
            return
        best, dot = known.get("ctaw03s01_02", {}), known.get("ctaw03s01_01", {}).get("dotRatio", p["dotRatio"])
        for other in session.nine.gifts.near(self.place(monster), best.get("boomRange", BLAST)):
            share = self.rank(known, other)
            self.burn(other, "aw03s01", plain * dot * share, *SCORCH)
            session.nine.gifts.hurt(other, plain * best.get("boomRatio", p["dmgRatio"]) * share)

    def chain(self, monster, place, plain, first, rest):
        """Lightning that goes from one to the next."""
        hit = [monster]
        for _ in range(LINKS):
            another = [one for one in self.session.nine.gifts.near(place, JUMPS) if one not in hit]
            if not another:
                break
            hit.append(another[0])
            place = self.place(another[0])
        for number, one in enumerate(hit):
            self.session.nine.gifts.hurt(one, plain * (first if number == 0 else rest))

    def scorch(self, known, p, monster, place, plain):
        """The Old Prefect sets him on fire, hotter with each hit in a row."""
        best = known.get("ctaw08s03_01", {})
        ill = self.burn(monster, "e184", 0.0, *SCORCH)
        before, ill.stacks = ill.stacks, min(FLAMES, ill.stacks + 1)
        ill.worse, ill.amount = p["incdamage"] * (1 + best.get("num_0", 0.0)), plain * p["ratioinc"] * (1 + best.get("num_0", 0.0)) * ill.stacks
        if (boom := known.get("ctaw08s03")) and before < FLAMES <= ill.stacks:
            more = known.get("ctaw08s03_02", {})
            del self.ills[monster, "e184"]  # and it begins again
            self.session.nine.gifts.blast(place, boom["boomrange"] * (1 + more.get("boomRatio", 0.0)),
                                          plain * boom["ratio"] * (1 + more.get("damageRatio", 0.0)))

    def storm(self, p, place, plain):
        """Cloudstrike: a big bolt, and small ones around. Nobody is hit by more than two of the small ones."""
        gifts_ = self.session.nine.gifts
        small = gifts_.near(place, p["smallhitrange"])
        bolts = [one for _ in range(int(p["maxhit"])) for one in small][:int(p["sum"])]
        gifts_.blast(place, p["bighitrange"], plain * p["bighit"])
        for number, one in enumerate(bolts):
            self.later(0.2 * (number + 1), lambda one=one: gifts_.hurt(one, plain * p["smallhit"]))

    def poison(self, known, p, monster, plain):
        """Ours: that every arrow is a poisoned one. How far he has drawn the bow the server does not know."""
        more = 1 + known["e222"]["num_0"] if "e222" in known and tier(self.session.enemies.find(monster)) <= 2 else 1.0
        self.burn(monster, "aw11s02", plain * known.get("ctaw11s02_02", {}).get("dotCof", p["dotCof"]) * more, p["buffTime"], p["buffGapTime"])

    def strike(self, uid, known, slot, place, but=None):
        """Lightning from the sky."""
        if p := known.get("aw16s06"):
            self.session.nine.gifts.blast(place, STRIKE, self.shot(uid) * p["ratio"] * (1 + known.get("ctaw16s06_01", {}).get("num_1", 0.0)), but)
            if p := known.get("ctaw16s06"):
                self.session.perks.load(slot, int(p["bullet"]))

    # ---- Riskrunner ----
    def charged(self, uid):
        return self.conducts.get(uid, ALL) > time.monotonic()

    def holds(self, perk):
        """The weapon in his hands and what it has, if it has this perk."""
        ammo = self.session.ammo.get(self.session.slot)
        known = self.session.perks.of(ammo[0]) if ammo else {}
        return (ammo[0], known) if perk in known else (None, {})

    def braced(self, element):
        """An enemy hits him with this element. Returns the share of it that he takes."""
        uid, known = self.holds("aw06s01")
        if not uid or element != gifts.ARC:
            return 1.0
        already, self.conducts[uid] = self.charged(uid), time.monotonic() + CONDUCTS
        return 1.0 - known.get("ctaw06s01_01", {}).get("decArcDamagec", known["aw06s01"]["decArcDamage"]) if already else 1.0

    def cast(self):
        """He has used an ability."""
        uid, _ = self.holds("ctaw06s01")
        if uid and "aw06s01" in self.session.perks.of(uid) and gifts.element(self.session) == gifts.ARC:
            self.conducts[uid] = time.monotonic() + CONDUCTS

    # ---- the rest ----
    def hands(self):
        """16s06: the longer he fires, the faster and the more precise."""
        found = {}
        for slot, ammo in list(self.session.ammo.items()):
            known = self.session.perks.of(ammo[0])
            if p := known.get("e204"):
                node, fired = known.get("ctaw16s06_02", {}), self.session.exotics.row(ammo[0])
                step = 2 if fired >= node.get("bullet2", p["bullet2"]) else 1 if fired >= node.get("bullet1", p["bullet1"]) else 0
                if step:
                    found[f"{handling.RATE}@add@Exotic@{slot}"] = round(combat.weapon(ammo[1])[0]["intervalTime"] / p[f"interval{step}"] - 1, 4)
                    found[f"{handling.PRECISE}@add@Exotic@{slot}"] = p[f"advPrecision{step}"]
        return found

    def gone(self, monster):
        for key in [key for key in self.ills if key[0] == monster]:
            del self.ills[key]

    def tick(self, now):
        due, self.soon = [one for one in self.soon if one[0] <= now], [one for one in self.soon if one[0] > now]
        for _, what in due:
            what()
        for key, ill in list(self.ills.items()):
            if self.session.monsters.get(key[0], 0) <= 0:
                self.ills.pop(key, None)
                continue
            times = 0
            while ill.next <= min(now, ill.until) + 1e-6:
                ill.next += ill.every
                times += 1
            if times:
                self.session.nine.gifts.hurt(key[0], ill.amount * times)
            if ill.until <= now and self.ills.get(key) is ill:
                del self.ills[key]
