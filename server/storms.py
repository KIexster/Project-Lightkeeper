"""What some exotic weapons do besides their shots: lightning, storms, chains, explosions, fire and poison (docs/upgrades.md). Their texts have no number,
so these are those of the real server: PerkProData.perkProParams, as shares of a plain shot, and perkProParamsPvP against other players. What none of
the two says is ours, and stands here at the top."""
import collections
import math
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
WAITS = {"ctaw05s01", "aw03s01", "e162", "e184", "e203", "aw11s02", "e204"}  # those for which a hit does something
RANKS = {1: "Normal", 2: "Elite", 3: "Shinka"}  # MonsterPrefab.numericTier -> as e220 calls them; the others are bosses


def tier(enemy):
    return combat.table("BasePrefab/MonsterPrefab").get(enemy.prefab_id, {}).get("numericTier", 1) if enemy else 1


class Ill:
    """What goes on hurting an enemy."""
    def __init__(self, until, every, now):
        self.side = None
        self.until, self.every, self.next, self.amount, self.stacks, self.worse = until, every, now + every, 0.0, 0, 0.0


class Foes:
    """The enemies: whom an effect can hit, and what it does to them."""
    rivals = False

    def __init__(self, storms, uid):
        self.session, self.known, self.weapon = storms.session, storms.session.perks.of(uid, self.rivals), storms.session.weapons[uid]
        self.plain = self.shot()  # what a plain shot does

    def shot(self):
        return combat.weapon(self.weapon["weaponID"])[1].get("maxHitDamageMonster", 25.0) * combat.better(self.weapon)

    def near(self, place, radius, but=None):
        return self.session.nine.gifts.near(place, radius, but)

    def place(self, one):
        return self.session.places.get(one) if self.lives(one) else None

    def lives(self, one):
        return self.session.monsters.get(one, 0) > 0

    def hurt(self, one, amount):
        self.session.nine.gifts.hurt(one, amount)

    def blast(self, place, radius, amount, but=None):
        for one in self.near(place, radius, but):
            self.hurt(one, amount)


class Rivals(Foes):
    """The players of the other side."""
    rivals = True

    def shot(self):
        return combat.weapon(self.weapon["weaponID"])[1].get("maxHitDamage") or 0.0

    def who(self, one):
        who = self.session.others.pvp.rival(one)
        return who if who and who.arrived and who.position and not who.combat.dead and not who.others.pvp.over else None

    def near(self, place, radius, but=None):
        found = [(math.dist(place, who.position), one) for one in list(self.session.others.shown) if one != but and (who := self.who(one))]
        return [one for away, one in sorted(found) if away <= radius]

    def place(self, one):
        who = self.who(one)
        return who and tuple(who.position)

    def lives(self, one):
        return bool(self.who(one))

    def hurt(self, one, amount):
        if amount > 0 and (who := self.who(one)):
            self.session.others.pvp.strikes(who, amount, self.weapon["weaponID"])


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
    def sides(self, uid):
        """Whom something that goes off in a place can hit. Nobody, if he has given the weapon away by now."""
        if uid not in self.session.weapons:
            return []
        return [Foes(self, uid)] + ([Rivals(self, uid)] if self.session.others.pvp.camp is not None or self.session.trove.lesson else [])

    def side(self, uid, monster):
        return (Rivals if self.session.others.pvp.rival(monster) else Foes)(self, uid)

    def later(self, seconds, what):
        self.soon.append((time.monotonic() + seconds, what))

    def burn(self, side, one, perk, amount, lasts, every):
        """It goes on hurting, from now on for so long. A second one does not come on top."""
        now, old = time.monotonic(), self.ills.get((one, perk))
        ill = self.ills[one, perk] = old if old and old.until > now else Ill(now, every, now)
        ill.side, ill.until, ill.amount = side, now + lasts, amount
        return ill

    def rank(self, side, one):
        """e220: the higher the rank of the enemy, the more the explosive rounds of Polaris Lance and their fire hurt."""
        p = side.known.get("e220")
        return p.get(RANKS.get(tier(self.session.enemies.find(one)), "Boss"), 1.0) if p and not side.rivals else 1.0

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
        if not known.keys() & WAITS:
            return
        session, now, side = self.session, time.monotonic(), self.side(uid, monster)
        known = side.known
        self.count[uid, "hits"] += "ctaw05s01" in known
        if "aw03s01" in known:
            if self.count[uid, "explosive"]:
                self.count[uid, "explosive"] = 0
                self.later(FUSE, lambda: self.bang(uid, side, monster))
            if weak:
                session.perks.load(slot, 1, free=True)
                self.count[uid, "lance"] += 1
                if self.count[uid, "lance"] >= LANCE:
                    self.count[uid, "lance"], self.count[uid, "loaded"] = 0, 1
        if (p := known.get("e162")) and self.charged(uid) and random.random() < CHAINS:
            session.perks.load(slot, 1, free=True)
            self.chain(side, monster, place, 1 + known.get("ctaw06s01_02", {}).get("ratio", 0.0), p["firstRatio"], p["ratio"])
        if "e184" in known:
            self.scorch(uid, side, monster, place)
        if "e203" in known and weak:
            self.quick = [when for when in self.quick if now - when < perks.RAPID * STORM] + [now]
            if len(self.quick) >= STORM and now - self.last.get((uid, "storm"), ALL) > REST:
                self.quick, self.last[uid, "storm"] = [], now
                self.bolted(uid, known, now)
                self.storm(uid, place)
        if p := known.get("aw11s02"):
            self.poison(side, monster)
            if weak:
                for each in self.sides(uid):
                    for other in each.near(place, known.get("ctaw11s02_01", {}).get("radius", p["range"]), monster):
                        self.poison(each, other)
        if "e204" in known:
            self.count[uid, "strike"] += 1
            if self.count[uid, "strike"] >= known.get("ctaw16s06_01", {}).get("num", HITS):
                self.count[uid, "strike"] = 0
                self.strike(uid, slot, place)

    def bolted(self, uid, known, now):
        """Cloudstrike: for a while precise hits are stronger after lightning (exotics.stronger)."""
        if p := known.get("ctaw10s04_01"):
            self.session.exotics.until[uid, "ctaw10s04_01"] = now + p["num_0"]

    def killed(self, uid, known, slot, monster, weak, place):
        """An enemy, by this weapon in his hands."""
        if "aw06s01" in known and self.charged(uid):
            self.conducts[uid] = time.monotonic() + CONDUCTS
        if "aw16s06" in known:
            self.strike(uid, slot, place, monster)
        for side in self.sides(uid) if weak and known.keys() & {"ctaw03s01", "aw10s04"} else ():
            if p := side.known.get("ctaw03s01"):
                best = side.known.get("ctaw03s01_02", {})
                side.blast(place, best.get("boomRange", p["boomRange"]), side.plain * best.get("damageRatio", p["damageRatio"]), monster)
            if p := side.known.get("aw10s04"):
                side.blast(place, p["range"], side.plain * p["ratio"] * (1 + side.known.get("ctaw10s04_02", {}).get("ratio", 0.0)), monster)

    def judged(self, uid, known, monster, before, now):
        """08s05: his marks have become so many. With the last one lightning strikes at once."""
        if "e216" in known and before < known["aw08s05"]["num_1"] <= now:
            side = self.side(uid, monster)
            side.hurt(monster, side.plain * side.known["e216"]["ratio"])

    # ---- its effects ----
    def bang(self, uid, side, monster):
        """The explosive round of Polaris Lance. It sticks to whom it has hit; if he is gone by now, nothing happens."""
        if not (place := side.place(monster)):
            return
        for each in self.sides(uid):
            p, best = each.known["aw03s01"], each.known.get("ctaw03s01_02", {})
            dot = each.known.get("ctaw03s01_01", {}).get("dotRatio", p["dotRatio"])
            for other in each.near(place, best.get("boomRange", BLAST)):
                share = each.plain * self.rank(each, other)
                self.burn(each, other, "aw03s01", dot * share, *SCORCH)
                each.hurt(other, best.get("boomRatio", p["dmgRatio"]) * share)

    def chain(self, side, monster, place, more, first, rest):
        """Lightning that goes from one to the next of his side."""
        hit = [monster]
        for _ in range(LINKS):
            another = next((one for one in side.near(place, JUMPS) if one not in hit), None)
            if another is None:
                break
            hit.append(another)
            place = side.place(another)
        for number, one in enumerate(hit):
            side.hurt(one, side.plain * more * (first if number == 0 else rest))

    def scorch(self, uid, side, monster, place):
        """The Old Prefect sets him on fire, hotter with each hit in a row."""
        p, best = side.known["e184"], 1 + side.known.get("ctaw08s03_01", {}).get("num_0", 0.0)
        ill = self.burn(side, monster, "e184", 0.0, *SCORCH)
        before, ill.stacks = ill.stacks, min(FLAMES, ill.stacks + 1)
        ill.worse, ill.amount = p["incdamage"] * best, side.plain * p["ratioinc"] * best * ill.stacks
        if "ctaw08s03" in side.known and before < FLAMES <= ill.stacks:
            del self.ills[monster, "e184"]  # and it begins again
            for each in self.sides(uid):
                boom, more = each.known["ctaw08s03"], each.known.get("ctaw08s03_02", {})
                each.blast(place, boom["boomrange"] * (1 + more.get("boomRatio", 0.0)), each.plain * boom["ratio"] * (1 + more.get("damageRatio", 0.0)))

    def storm(self, uid, place):
        """Cloudstrike: a big bolt, and small ones around. Nobody is hit by more than two of the small ones."""
        for side in self.sides(uid):
            p, plain = side.known["e203"], side.plain * (1 + side.known.get("ctaw10s04_02", {}).get("ratio", 0.0))
            small = side.near(place, p["smallhitrange"])
            bolts = [one for _ in range(int(p["maxhit"])) for one in small][:int(p["sum"])]
            side.blast(place, p["bighitrange"], plain * p["bighit"])
            for number, one in enumerate(bolts):
                self.later(0.2 * (number + 1), lambda side=side, one=one, amount=plain * p["smallhit"]: side.hurt(one, amount))

    def poison(self, side, one):
        """Ours: that every arrow is a poisoned one. How far he has drawn the bow the server does not know."""
        known, p = side.known, side.known["aw11s02"]
        more = 1 + known["e222"]["num_0"] if "e222" in known and not side.rivals and tier(self.session.enemies.find(one)) <= 2 else 1.0
        self.burn(side, one, "aw11s02", side.plain * known.get("ctaw11s02_02", {}).get("dotCof", p["dotCof"]) * more, p["buffTime"], p["buffGapTime"])

    def strike(self, uid, slot, place, but=None):
        """Lightning from the sky."""
        for side in self.sides(uid):
            if p := side.known.get("aw16s06"):
                side.blast(place, STRIKE, side.plain * p["ratio"] * (1 + side.known.get("ctaw16s06_01", {}).get("ratio", 0.0)), but)
        if p := self.session.perks.of(uid).get("ctaw16s06"):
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
            if not ill.side.lives(key[0]):
                self.ills.pop(key, None)
                continue
            times = 0
            while ill.next <= min(now, ill.until) + 1e-6:
                ill.next += ill.every
                times += 1
            if times:
                ill.side.hurt(key[0], ill.amount * times)
            if ill.until <= now and self.ills.get(key) is ill:
                del self.ills[key]
