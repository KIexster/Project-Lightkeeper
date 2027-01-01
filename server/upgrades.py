"""What the perk upgrades of a mythic weapon do in a fight (docs/upgrades.md): resonancePerk of its record, {"395et1": ["395resonance",
"395resonance02"]}. What each does is from its text (PerkItemData.perkBaseDesc), the numbers are its own (descParam). perks.py tells what happens.

Also some perks that the upgrades build on: 198, 312, 618, 622, 625, 630."""
import combat
import mythics
import perks

STRONG, BOSS = 3, 5  # MonsterPrefab.numericTier: "powerful enemies", and those that are called a boss
LARGER = "396", "390resonance02", "609resonance02"  # perks that make a magazine larger
STREAK = 3  # OURS: so many precise hits in a row wake 312, whose text has no number


def known(weapon):
    """The upgrades of a weapon of the backpack. Only an adept one has any, and each only counts together with its perk."""
    mine = {perks.SUFFIX.sub("", name) for name in (*weapon.get("perkList", ()), weapon.get("masterWorkPerk") or "")}
    found = [name for names in (weapon.get("resonancePerk") or {}).values() for name in names if perks.SUFFIX.sub("", name) in mine]
    return found + [line for line in [mythics.own(weapon)] if line and line not in found]


class Upgrades:
    """Of the weapons that a session's player has with him."""
    def __init__(self, session):
        self.session = session
        self.reset()

    def reset(self):
        """He comes to another place."""
        self.met = set()  # (uid, enemy): this weapon has hurt it
        self.kept = set()  # uid: 268resonance02 has left one stack for good
        self.holstered = {}  # uid -> [since when it is away, how often it was loaded since then]
        self.fencing = {}  # uid -> [whether the energy of the sword was full, how many strong blows are left]
        self.ready, self.boosted = {}, False  # uid -> how many charged blows have hit (630); whether this one is stronger
        self.quick = {}  # uid -> until when it swings faster
        self.singles = {}  # uid -> how often it was loaded (198)
        self.weak, self.tier, self.away = False, 1, 0.0  # of the hit or kill that is being told

    # ---- stacks ----
    def stacks(self, uid, known, perk, had, by, most, lasts):
        """Something has happened that a perk waits for (Perks.grow). Returns how many stacks there are now, and how long
        they stay."""
        kill = self.telling == "kill"
        n = known.get
        if p := n(f"{perk}resonance"):
            if perk in ("217", "331"):
                lasts += p["num_0"]
            elif perk == "226":
                most += int(p["num_0"])
            elif perk == "291":
                most += 1
            elif perk == "310" and self.tier >= STRONG:
                by = int(p["num_0"])
            elif perk == "220" and not had and self.away > 30.0:
                by += int(p["num_1"])
        if p := n(f"{perk}resonance02"):
            if perk == "217" and kill and self.weak and had < p["num_0"]:
                by += int(p["num_1"])
            elif perk == "220":
                most += int(p["num_0"])
            elif perk == "226" and had < 10:  # the first five kills count twice
                by *= 2
            elif perk == "386":
                lasts += p["num_0"]
            elif perk == "389":
                lasts = p["num_1"]
            elif perk == "658" and had + by >= most:
                lasts = p["num_0"]
            elif perk == "268":
                if had + by >= most:
                    self.kept.add(uid)
                elif not had and uid in self.kept:
                    had = 1
        return min(most, had + by), lasts

    telling = None  # "hit" or "kill"

    # ---- how much harder a hit is ----
    def stronger(self, uid, known, load, monster, tier, weak, blast, away, health, size, left):
        magazine, n = self.session.perks, known.get
        now, shots, life, more = magazine.clock(), load["shots"], magazine.life(), 0.0
        first, strong, low = (uid, monster) not in self.met, tier >= STRONG, left < size / 2
        # when, and how much: (the upgrade, whether it counts, which of its numbers)
        for name, true, share in (
                ("196resonance", tier >= BOSS, "num_0"), ("196resonance02", tier >= BOSS and health < 0.5, "num_1"),
                ("308resonance", weak and shots == 2 and load["first precise"], "num_0"),
                ("311resonance", weak and not load["precise"], "num_0"), ("311resonance02", weak and load["precise"] == 1, "num_0"),
                ("315resonance02", not blast, "num_0"), ("317resonance02", not blast and magazine.same[0] == monster and magazine.same[1] > 0, "num_0"),
                ("322resonance", health < 0.33, "num_1"), ("322resonance02", first, "num_0"),
                ("370resonance", strong, "num_0"), ("372resonance", len(self.near(n("372resonance", {}).get("range", combat.NEAR))) == 1, "num_0"),
                ("373resonance", blast and life > 0.6, "num_1"), ("373resonance02", blast and life <= 0.6, "num_1"),
                ("374resonance", not blast and tier <= 2, "num_0"), ("374resonance02", blast and tier <= 2, "num_0"),
                ("376resonance", tier >= BOSS, "num_0"), ("378resonance", not blast and strong, "num_0"),
                ("385resonance02", not low, "num_1"), ("395resonance", first, "num_0"), ("395resonance02", strong, "num_0"),
                ("393resonance", load["on", monster] >= 0.5 * size, "num_1"), ("393resonance02", load["on", monster] >= 0.75 * size, "num_1"),
                ("397resonance02", health < 0.3, "num_1"), ("403resonance", load["late kill"], "num_0"),
                ("612resonance02", now - magazine.drawn < 3.0, "num_0"), ("614resonance02", load["low kill"], "num_1"),
                ("616resonance", weak and health < 0.5, "num_0"), ("622resonance02", weak and shots <= 3 and uid in magazine.loaded, "num_1"),
                ("623resonance", True, "num_0"), ("623resonance02", weak, "num_0"),
                ("213resonance02", magazine.shots % 12 == 0, "num_0")):
            if true and name in known:
                more += known[name][share]
        if (p := n("375resonance")) and "dis1" in p:
            more += p["ratio1"] if away <= p["dis1"] else p["ratio2"] if away <= p["dis2"] else 0.0
        if p := n("315resonance"):
            grown = magazine.grown.get((uid, "315"), (0, 0.0))
            more += p["num_0"] * min(p["num_1"], grown[0]) * (blast and grown[1] > now)
        if p := n("608resonance"):
            grown = magazine.grown.get((uid, "608"), (0, 0.0))
            more += p["num_0"] * grown[0] * (grown[1] > now)
        if "268resonance02" in known and uid in self.kept and magazine.grown.get((uid, "268"), (0, 0.0))[1] <= now:
            more += known["268"]["num_0"]
        if (p := n("316resonance")) and blast and magazine.many == 1:  # up to this much, not on top
            more += p["num_0"] - known["316"]["num_0"]
        if (p := n("388resonance")) and load["elites"]:
            before = int((1 - left / size) / known["388"]["num_0"] + 1e-6) + 2 * load["kills"]
            more += known["388"]["num_1"] * (min(5, before + p["num_0"] * load["elites"]) - min(5, before))
        if load["volley"] and (p := n("312")):
            each = 1.0 if "312resonance02" in known and left < 0.25 * size else p.get("num_5", p.get("num_2"))
            more += max(0.0, p.get("num_4", p.get("num_1")) * each - 1.0)  # against a player it is one bullet, as any other
        # swords
        charged = magazine.heavy and magazine.charged
        if (p := n("618")) and self.fencing.get(uid, (0, 0))[1] > 0:
            more += p["num_1"] + known.get("618resonance02", {}).get("num_0", 0.0) * (not magazine.heavy)
        if (p := n("630")) and charged and self.boosted:
            more += p["num_0"]
        if (p := n("629resonance")) and charged:
            more += p["num_0"] * min(p["num_1"], magazine.power)
        return more

    def lent(self, uid, load, rival=False):
        """What the heavy weapon, which is away, does for the main one in his hands (617, 625). rival: to another player."""
        magazine, more = self.session.perks, 0.0
        if self.session.slot != "kinetic":
            return more
        theirs, heavy = magazine.pair("617", rival)
        if theirs:  # Emboldening Support: the emptier that one is
            used = 1.0 - min(1.0, (heavy[2] + heavy[3]) / max(1, sum(combat.magazine(heavy[1]))))
            more += theirs["617"]["num_0"] * min(1.0, used * (2 if "617resonance02" in theirs else 1))
        theirs, heavy = magazine.pair("625", rival)
        if theirs:
            empty = heavy[2] + heavy[3] <= 0
            if empty or magazine.until.get((uid, "625"), 0.0) > magazine.clock() or load["heir"]:
                more += theirs["625"]["num_1"] + (theirs.get("625resonance", {}).get("num_0", 0.0) if empty else 0.0)
        return more

    def near(self, radius):
        return self.session.nine.gifts.near(self.session.position, radius)

    def precise(self, known):
        """Whether every hit of this shot counts as a precise one."""
        return "213resonance" in known and self.session.perks.shots % 4 == 0

    # ---- what happens ----
    def fire(self, slot, uid, known, load):
        """A shot. The magazine still has the bullet."""
        ammo = self.session.ammo[slot]
        load["drawn fast"] = 0
        if load["volley"]:
            load["volley"] = int(ammo[2] > 0)
            ammo[2] -= min(max(0, ammo[2] - 1), int(known.get("312", {}).get("num_3", known.get("312", {}).get("num_0", 1))) - 1)

    def struck(self, slot, uid, known, load, monster, tier, weak, blast, health):
        """The first hit of a shot, after its damage."""
        magazine, n = self.session.perks, known.get
        now, same = magazine.clock(), magazine.same[1]
        load["streak"] = load["streak"] + 1 if weak else 0
        load["pre"] += weak
        if "312" in known and not load["volley"] and load["streak"] >= STREAK:
            magazine.load(slot, 1.0)
            load["volley"], load["streak"] = 1, 0
        for perk in ("312", "368"):
            if (p := n(f"{perk}resonance")) and weak and load["pre"] % p["num_0"] == 0:
                magazine.load(slot, int(p["num_1"]))
        if (p := n("622")) and load["streak"] >= p["num_0"]:
            load["frantic"] = 1
        if (p := n("622resonance")) and load["frantic"] and weak:
            load["frantic hits"] += 1
            if load["frantic hits"] % p["num_0"] == 0:
                magazine.load(slot, int(p["num_1"]), free=True)
        if (p := n("319resonance02")) and load["karma"] and not load["karma paid"]:
            load["karma paid"] = 1
            magazine.load(slot, int(p["num_0"]))
        if "316" in known and blast:
            load["spread"] = int(magazine.many > 2)
        if (p := n("397resonance")) and health < p["num_0"] and not blast:
            load["trapped"] += 1
            if load["trapped"] % p["num_1"] == 0:
                self.spare(slot, int(p["num_2"]))
        if "389resonance" in known and tier >= STRONG and same % 3 == 0:
            magazine.grow(uid, "389")
        if (p := n("609resonance")) and load["double"]:
            magazine.load(slot, int(p["num_0"]), free=True)
        if "804resonance02" in known and weak and load["scoped"]:
            load["settled"] = 1
        if (p := n("629resonance02")) and tier >= STRONG:
            self.quick[uid] = now + p["num_1"]
        if self.fencing.get(uid, (0, 0))[1] > 0:
            self.fencing[uid][1] -= 1
        if magazine.heavy and magazine.charged:
            if p := n("630resonance"):
                self.session.abilities.sharpen(p["num_0"])
            if "630" in known:
                self.ready[uid] = self.ready.get(uid, 0) + 1
                if self.ready[uid] == 2:
                    self.session.abilities.sharpen()

    def swing(self, uid, charged):
        """A heavy blow with a sword."""
        self.boosted = charged and self.ready.get(uid, 0) >= 2
        if self.boosted:
            self.ready[uid] = 0

    def larger(self, uid):
        """How much more the magazine of a weapon holds, with its perks, its mods and its resonance."""
        known = self.session.perks.of(uid)
        more = sum(known[name]["num_0"] for name in LARGER if name in known)
        return more + self.session.weaponry.larger(self.session.weapons.get(uid, {}))

    def spare(self, slot, number):
        """So many bullets go into the reserve."""
        self.session.ammo[slot][3] += number
        self.session.show_ammo(slot)

    def killed(self, slot, uid, known, load, weak, tier, size, life, mine):
        """An enemy, by one of the two weapons. mine: by this one."""
        magazine, n = self.session.perks, known.get
        left = magazine.left(uid)
        if p := n("612resonance"):
            magazine.load(slot, p["num_0"])
        if not mine:
            return
        late = left < size / 2
        for name, by in (("310resonance02", 1), ("377resonance", 3), ("804resonance", 3)):
            if weak and name in known:
                self.tier = 1  # 310resonance is for hits
                magazine.grow(uid, name.split("reso")[0], by)
        self.tier = tier
        if "268resonance" in known and magazine.grown.get((uid, "268"), (0, 0.0))[0] >= 5:
            magazine.load(slot, 1.0)
        if "368resonance02" in known:
            share = known["368"]["num_1" if weak else "num_0"]
            magazine.load(slot, share)
            magazine.others(slot, share)
        load["elites"] += tier >= 2
        if p := n("388resonance02"):
            magazine.load(slot, p["num_0"])
        if (p := n("391resonance02")) and weak:
            magazine.load(slot, p["num_0"])
        if "385resonance" in known and not late and not load["harvested"]:
            load["harvested"] = 1
            magazine.load(slot, 1.0)
        if (p := n("394resonance")) and late:
            magazine.load(slot, max(0, int(size * p["num_0"]) - left))
        if late:
            load["late kill"] = 1
            if p := n("403resonance02"):
                magazine.load(slot, max(0, min(round(size * p["num_0"]), int(size * p["num_1"]) - left)))
        if life < 0.5:
            load["low kill"] = 1
        if "803resonance" in known and weak:
            load["drawn fast"] = 1

    def gone(self, monster):
        """An enemy is dead, whoever it was."""
        self.met = {pair for pair in self.met if pair[1] != monster}

    def reloaded(self, uid, known, load):
        """Before the magazine is a new one. Returns which share of it he gets on top."""
        magazine, size = self.session.perks, self.session.perks.size(uid)
        if (p := known.get("627resonance02")) and load["kills"]:
            magazine.gifts[uid, "627"] = magazine.gifts.get((uid, "627"), 0.0) + p["num_0"]
        if p := known.get("631resonance02"):
            return min(p["num_0"], magazine.left(uid) / size)
        return 0.0

    def single(self, slot, uid, normal):
        """How many cartridges go into it at once."""
        known = self.session.perks.of(uid)
        if not (p := known.get("198")):
            return normal
        if q := known.get("198resonance02"):
            self.singles[uid] = self.singles.get(uid, 0) + 1
            if self.singles[uid] % q["num_0"] == 0:
                self.session.ammo[slot][3] += 1
        return int(p.get("num_2", p.get("num_0")))

    def swap(self, slot, uid, now):
        """He takes another weapon into his hands."""
        magazine = self.session.perks
        self.holstered.pop(uid, None)
        for other, ammo in self.session.ammo.items():
            if other != slot and ammo[0] not in self.holstered:
                self.holstered[ammo[0]] = [now, 0]
        theirs, heavy = magazine.pair("625")
        if theirs and slot == "kinetic" and heavy[2] <= 0:
            magazine.until[uid, "625"] = now + theirs["625"]["num_0"]
        if p := magazine.of(uid).get("658resonance"):
            until = now + magazine.of(uid)["658"].get("num_2", 6.0)
            magazine.grown[uid, "658"] = [max(int(p["num_0"]), magazine.stacks(uid, "658", now)), until]

    def tick(self, now):
        """Ten times a second."""
        magazine, session = self.session.perks, self.session
        for slot, ammo in list(session.ammo.items()):
            uid = ammo[0]
            known = magazine.of(uid)
            if not known:
                continue
            if slot != session.slot and uid in self.holstered:
                self.away_from_hand(slot, uid, known, now)
            if "618" in known and slot == session.slot:
                full = session.abilities.sharp
                was, blows = self.fencing.get(uid, (False, 0))
                if full and not was:
                    blows = int(known.get("618resonance", known["618"])["num_0"])
                self.fencing[uid] = [full, blows]
            if slot == session.slot == "kinetic" and 0 < magazine.until.get((uid, "625"), 0.0) <= now:
                del magazine.until[uid, "625"]
                if magazine.pair("625resonance02")[0]:
                    magazine.load(slot, 1.0)
                    magazine.loads[uid]["heir"] = 1

    def away_from_hand(self, slot, uid, known, now):
        """Weapons that load themselves in the holster."""
        magazine, (since, times) = self.session.perks, self.holstered[uid]
        if p := known.get("396resonance"):
            if now - since >= p["num_0"] * (times + 1):
                self.holstered[uid][1] += 1
                magazine.load(slot, p["num_1"])
        elif first := known.get("121"):
            after = now - since - first["num_0"]
            if after >= 0 and not times:
                self.holstered[uid][1] = 1
                magazine.load(slot, 1.0)
                if "121resonance02" in known and self.session.slot in self.session.ammo:
                    magazine.load(self.session.slot, 1.0)
            elif (p := known.get("121resonance")) and times and after >= p["num_0"] * times and times <= p["num_2"] / p["num_1"]:
                self.holstered[uid][1] += 1
                magazine.overfill(slot, p["num_1"], 1.0 + p["num_2"])

    # ---- what the client has to know (handling.py) ----
    def hands(self, now):
        found, magazine = {}, self.session.perks
        for slot, ammo in list(self.session.ammo.items()):
            uid = ammo[0]
            known, load, size = magazine.of(uid), magazine.loads[uid], magazine.size(uid)
            if not known:
                continue
            for name, true, what, how, value in (
                    *((name, True, "capacity", "multi", lambda p: p["num_0"]) for name in LARGER),
                    ("198", "198resonance" not in known, "addonReloadTime", "add", lambda p: p.get("addonReloadTime", -p.get("num_3", p.get("num_1", 0)))),
                    ("316resonance02", load["spread"], "reloadTime", "multi", lambda p: -p["num_0"]),
                    ("319resonance", load["karma"], "incFireSpeed", "add", lambda p: p["num_0"]),
                    ("387resonance", load["no kill"] >= 4, "incFireSpeed", "add", lambda p: p["num_1"]),
                    ("390resonance", True, "addonReloadTime", "add", lambda p: p.get(f"speed{3 - min(2, int(3 * ammo[2] / size))}", p["num_0"]) * (ammo[2] < size)),  # OURS: thirds
                    ("396resonance02", True, "incFireSpeed", "add", lambda p: p["num_0"]),
                    ("405resonance", magazine.life() < 0.66, "incFireSpeed", "add", lambda p: p["num_1"]),
                    ("622", load["frantic"], "incFireSpeed", "add", lambda p: p["num_1"]),
                    ("622", load["frantic"], "reloadTime", "multi", lambda p: -p["num_2"]),
                    ("627resonance", load["shots"] and not load["kills"], "reloadTime", "multi", lambda p: -p["num_0"]),
                    ("629resonance02", self.quick.get(uid, 0.0) > now, "advSwingSpeed", "multi", lambda p: p["num_0"]),
                    ("803resonance", load["drawn fast"], "prepareTime", "multi", lambda p: -p["num_0"]),
                    ("803resonance", load["drawn fast"], "reloadTime", "multi", lambda p: -p["num_0"]),
                    ("804resonance02", load["settled"], "reloadTime", "multi", lambda p: -p["num_0"])):
                if true and name in known and (number := value(known[name])):
                    found[f"{what}@{how}@Perk{name}@{slot}"] = round(number, 4)
        return found
