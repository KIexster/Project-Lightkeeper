"""The icons at the left of the screen that say which perks of the weapon in his hands count right now (docs/upgrades.md).

The client has the code of a perk as a passive skill (arms.passives), and a state (BuffInfo) names the one it belongs to (srcSkillID): its icon, its name,
how often it can be there. The live server sends these states; perks.py and the others only count what they do. Here is which perk has which, and when.
Each asks the same numbers as the damage does, so an icon is there exactly as long as its perk counts.

Not here: the states of enemies, what needs to know whom he aims at, and those that arms.py shows itself. OURS: that only the weapon in his hands shows
its own, as in the one picture that we have of it."""
import math
import time

import blades
import combat
import handling
import perks

NEVER, FOREVER = -math.inf, math.inf
APART = 0.3  # seconds: an end that moves by less is the same one
QUICK = 1.0  # OURS: seconds after the last shot in which a weapon still fires "without a pause"


class Moment:
    """A weapon in his hands, now: what the lines of SHOWS ask for."""
    def __init__(self, session, slot, now):
        magazine = session.perks
        self.session, self.slot, self.now, self.perks = session, slot, now, magazine
        self.arms, self.mythics, self.upgrades, self.exotics = session.arms, session.mythics, session.upgrades, session.exotics
        self.ammo = session.ammo[slot]
        self.uid, self.weapon = self.ammo[0], self.ammo[1]
        self.known, self.load = magazine.of(self.uid), magazine.loads[self.uid]
        self.size, self.left, self.life = magazine.size(self.uid), magazine.left(self.uid), magazine.life()
        self.top = self.left >= self.size / 2
        self.fresh = self.uid in magazine.loaded  # he has reloaded it
        self.lower = 1.0 - min(1.0, self.left / max(1.0, self.size / 2))

    def n(self, perk, number="num_0"):
        return self.known[perk].get(number, 0.0)

    # ---- where the times are ----
    def grown(self, perk):
        return tuple(self.perks.grown.get((self.uid, perk), (0, NEVER)))

    def until(self, perk, count=1):
        return count, self.perks.until.get((self.uid, perk), NEVER)

    def gift(self, perk, most=1):
        """Until the next reload: how much of the most there is, in steps."""
        full = self.n(perk) or 1.0
        return math.ceil(min(1.0, self.perks.gifts.get((self.uid, perk), 0.0) / full) * most - 1e-6)

    def often(self, perk):
        """As handling.py counts it."""
        what = handling.TURNS[perk][1][0][0]
        return self.session.handling.often(self.uid, perk, self.known[perk], what, self.now)

    def myth(self, what, count=1):
        return count, self.mythics.until.get((self.uid, what), NEVER)

    def many(self, what):
        return self.mythics.count[self.uid, what], self.mythics.until.get((self.uid, what), NEVER)

    def arm(self, what, count=1):
        return count, self.arms.until.get((self.uid, what), NEVER)

    def marked(self, where):
        """Until when the last enemy is marked: {..., enemy} -> until."""
        return 1, max(where, default=NEVER)

    # ---- others ----
    def mates(self, radius=perks.NEARBY, anyone=False):
        return len(self.perks.company(radius, anyone))

    def near(self):
        return len(self.session.nine.gifts.near(self.session.position, combat.NEAR))

    def alive(self):
        return not any(one.combat.dead for one in self.perks.company(None, fallen=True))

    def drawn(self, seconds):
        return 1, self.perks.drawn + seconds

    def firing(self, shots):
        return self.load["held fire"] >= shots and self.now - self.perks.fired < QUICK

    def eager(self):
        grown = max(0.0, self.now - self.perks.fired - 0.5) / perks.EAGER
        return round(10 * min(1.0, self.perks.eager + grown))

    def rested(self):
        pause = max(0.0, self.now - max(self.perks.fired, self.perks.loaded.get(self.uid, NEVER)) - 0.5)
        return math.floor(5 * min(1.0, self.load["rest"] + pause / self.n("ctaw03s02")))

    def resting(self, p):
        """Shellfire Respite: as Perks.stronger has it."""
        return int(max(0.0, min(p["num_3"], (self.now - max(self.perks.calm, self.perks.fight) - p["num_0"]) // p["num_1"])))

    def decimal(self, p):
        return min(5, int((1 - self.left / self.size) / p["num_0"] + 1e-6) + 2 * self.load["kills"])

    def same_element(self):
        kind = combat.table("WeaponData").get(self.weapon, {}).get("elementType")
        return kind == combat.table("RoleData").get(self.session.characters.role, {}).get("elementType")

    def toasts(self):
        """Trinklieder: one for the full fireteam, and the more the more of the others still have their shields."""
        mates = self.perks.company(None, fallen=True)
        return self.perks.full() + sum(not one.combat.dead and one.combat.life.get("shield", 0) > 0 for one in mates)

    def sword_near(self):
        return not blades.sword(self.weapon) or self.near() > 0


def stacks(perk):
    return lambda c, p: c.grown(perk)


def until(perk):
    return lambda c, p: c.until(perk)


def turns(perk):
    return lambda c, p: c.often(perk)


def gift(perk, most=1):
    return lambda c, p: c.gift(perk, most)


# perk -> [(its state in BuffInfo; of a weapon in the kinetic slot and of one in the energy slot, if they have two of them; how often at most; how often now,
# or that and until when)]. c: a Moment, p: the numbers of the perk
SHOWS = {
    # what perks.GROWS counts
    **{perk: [(buff, most, stacks(perk))] for perk, buff, most in (
        ("101", 545, 3), ("137", 2468, 5), ("151", 2501, 1), ("165", 2467, 3), ("173", 1978, 4), ("177", 100, 5), ("164", 2466, 5), ("186", 232, 5),
        ("194", 131, 1), ("208", 110, 2), ("215", 1432, 20), ("217", 1434, 5), ("220", 1510, 4), ("226", 1685, 99), ("288", 2090, 5), ("291", 2371, 6),
        ("310", 189, 5), ("315", 159, 3), ("328", 458, 1), ("360", 1053, 5), ("370", 1914, 4), ("371", 1758, 4), ("377", 1969, 3), ("386", 2880, 5),
        ("389", 2863, 10), ("601", 152, 1), ("603", 1982, 5), ("608", 1265, 5), ("612", (1302, 2529), 5), ("638", 1659, 1), ("640", 1656, 1),
        ("641", 1652, 1), ("642", 1654, 1), ("646", 1673, 1), ("658", 2672, 5), ("804", 1836, 3), ("109", 2145, 5), ("e213", 3026, 1), ("e214", 3048, 6))},
    "268": [(1466, 5, lambda c, p: c.grown("268") if c.grown("268")[1] > c.now else int("268resonance02" in c.known and c.uid in c.upgrades.kept))],
    # what holds for some time
    **{perk: [(buff, 1, until(perk))] for perk, buff in (
        ("103", 547), ("197", 144), ("207", 116), ("209", 145), ("329", 443), ("331", 444), ("614", 1320), ("e212", 2982))},
    "134": [(562, 3, lambda c, p: c.until("134", min(3, c.load["reloaded kills"])))],
    "306": [(178, 1, lambda c, p: c.until("306", int(c.load["memory"] > 0)))],
    "195": [(141, 1, lambda c, p: (bool(c.perks.kills[c.uid]), (c.perks.kills[c.uid] or [NEVER])[-1] + p["num_0"]))],
    "311": [(206, 2, lambda c, p: (c.load["armed"], c.load["until"]))],
    "605": [(154, 1, lambda c, p: c.drawn(p["num_0"]))],
    "612resonance02": [(3305, 1, lambda c, p: c.drawn(3.0))],
    "ctaw05s03_02": [(2843, 1, lambda c, p: c.marked(till for (one, what, *enemy), till in c.perks.until.items()
                                                          if what == "ctaw05s03_02" and enemy and one == c.uid))],
    # what handling.py counts
    **{perk: [(buff, most, turns(perk))] for perk, buff, most in (
        ("118", 2098, 1), ("126", 2158, 1), ("132", 2410, 1), ("136", 2462, 1), ("149", 2472, 3), ("185", 226, 1), ("203", 117, 1), ("346", 817, 1),
        ("361", 1054, 1), ("613", 1313, 1), ("ctaw20s01_01", 1995, 1),
        ("110", 2146, 1), ("119", 2102, 1), ("123", 2153, 2), ("135", 2423, 1), ("175", 102, 1), ("179", (118, 2520), 1), ("285", 2116, 3))},
    "107": [(2139, 1, lambda c, p: c.left < c.size)],
    "190": [((2034, 2521), 1, until("190"))],
    "ot100": [(1846, 1, lambda c, p: c.drawn(p["num_0"]))],
    "373": [(1910, 1, lambda c, p: c.life > 0.6), (1915, 1, lambda c, p: c.life <= 0.6)],
    # until the next reload
    **{perk: [(buff, most, gift(perk, most))] for perk, buff, most in (
        ("212", (1407, 2526), 1), ("344", 799, 5), ("627", 1412, 1), ("e219", 3440, 3))},
    "307": [(183, 3, lambda c, p: round(c.perks.gifts.get((c.uid, "307"), 0.0) / p["num_0"]))],
    # the magazine
    "193": [(120, 3, lambda c, p: max(0, 3 - c.load["shots"]))],
    "213": [(1425, 1, lambda c, p: c.perks.shots % 4 == 3)],  # the next one
    "273": [(2078, 6, lambda c, p: 0 if c.top else min(int(p["num_1"]), c.load["top precise"]))],
    "295": [(2405, 1, lambda c, p: c.load["precise now"])],
    "296": [(2379, 5, lambda c, p: math.ceil(5 * c.lower))],
    "305": [(170, 3, lambda c, p: 0 if c.top else min(int(p["num_1"]), c.load["top kills"]))],
    "308": [(188, 1, lambda c, p: not c.load["shots"] or c.left == 1 and c.load["first precise"] > 0)],
    "308resonance": [(2655, 1, lambda c, p: c.load["shots"] == 1 and c.load["first precise"] > 0)],
    "311resonance02": [(2653, 1, lambda c, p: c.load["precise"] == 1)],
    "312": [(208, 1, lambda c, p: c.load["volley"])],
    "313": [(212, 1, lambda c, p: c.load["m twice"] >= 2)],
    "316resonance02": [(3313, 1, lambda c, p: c.load["spread"])],
    "319": [(262, 1, lambda c, p: c.load["karma"])],
    "327": [(459, 1, lambda c, p: c.perks.many > 1)],
    "279": [(2079, 10, lambda c, p: c.load["m whole"])],
    "380": [(1964, 999, lambda c, p: c.mythics.count[c.uid, "380"])],
    "383": [(2233, 99, lambda c, p: len(c.mythics.seeds.get(c.uid, ())))],
    "385": [(2687, 1, lambda c, p: c.fresh)],
    "387": [(2895, 4, lambda c, p: min(int(p["num_1"]), c.load["no kill"] + (c.load["shots"] > 0 and not c.load["shot kills"])))],
    "387resonance": [(2877, 1, lambda c, p: c.load["no kill"] >= 4)],
    "388": [(2878, 5, lambda c, p: c.decimal(p))],
    "391": [(2862, 12, lambda c, p: math.ceil(12 * c.mythics.count[c.uid, "clear"] / 100 - 1e-6))],
    "392": [(2634, 1, lambda c, p: c.fresh and (not c.load["shots"] or bool(c.load["m prime"]) and bool(c.load["m killed"] or c.load["m cracked"])))],
    "392resonance": [(2714, 1, lambda c, p: c.load["m prime"] is False and c.load["m failed"] >= 2)],
    "394": [(2865, 1, lambda c, p: not c.top and c.load["top precise"] > 0)],
    "403resonance": [(3345, 1, lambda c, p: c.load["late kill"])],
    "614resonance02": [(1320, 1, lambda c, p: c.load["low kill"])],
    "622": [(1365, 1, lambda c, p: c.load["frantic"])],
    "622resonance02": [(3295, 3, lambda c, p: c.fresh and max(0, 3 - c.load["shots"]))],
    "628": [(1414, 1, lambda c, p: c.left < c.size)],
    "631": [(1379, 20, lambda c, p: round(20 * c.load["precise"] / max(1, c.load["hits"])))],
    "637": [((1670, 2545), 1, lambda c, p: c.fresh and c.left >= c.size * (0.5 - 0.1 * c.load["kills"]))],
    "803": [(1963, 1, lambda c, p: c.load["m quick"])],
    # how he is, and who is with him
    "163": [(581, 1, lambda c, p: c.near() >= p["num_0"])],
    "169": [(2039, 1, lambda c, p: c.mates(anyone=True) >= 2)],
    "284": [(2112, 6, lambda c, p: c.resting(p))],
    "323": [(191, 1, lambda c, p: c.alive())],
    "323resonance": [(2194, 1, lambda c, p: c.alive())],
    "323resonance02": [(3288, 1, lambda c, p: c.alive())],
    "404": [(3348, 2, lambda c, p: 1 + (c.mates() > 0))],
    "404resonance": [(3350, 1, lambda c, p: c.mates() > 0)],
    "404resonance02": [(3352, 1, lambda c, p: c.mates() > 1)],
    "405resonance": [(3355, 1, lambda c, p: c.life < 0.66)],
    "611": [((1295, 2345), 10, lambda c, p: c.eager())],
    "632": [(1332, 1, lambda c, p: c.perks.full()), (1336, 4, stacks("632"))],
    "633": [(1378, 3, lambda c, p: c.toasts() if c.perks.full() else 0)],
    "633resonance02": [(3285, 1, lambda c, p: c.perks.full())],
    "635": [(1450, 1, lambda c, p: c.same_element())],
    "644": [(1678, 1, lambda c, p: c.life > 0.5)],
    "ctaw04s02": [(355, 1, lambda c, p: c.near() >= perks.CROWD)],
    "ot109": [(3136, 3, lambda c, p: min(int(p["stackNum"]), c.mates(p["radius"], True)))],
    # always
    **{perk: [(buff, 1, lambda c, p: True)] for perk, buff in (("382resonance", 2209), ("395", 2892), ("396", 2886), ("657", 2673))},
    "ot104": [(1878, 1, lambda c, p: c.sword_near())],
    # mythics.py
    "324": [(222, 1, lambda c, p: c.myth("324"))],
    "369": [(1909, 1, lambda c, p: c.marked(till for till, _ in c.mythics.marked.values()))],
    "375": [(1922, 5, lambda c, p: c.mythics.heat(c.uid, c.now))],
    "382": [(2255, 1, lambda c, p: c.myth("382"))],
    "398": [(2739, 1, lambda c, p: c.mythics.count[c.uid, "heavy"] > 0)],
    "ot103": [(90098, 3, lambda c, p: c.many("sprint"))],
    "ot103resonance03": [(2222, 3, lambda c, p: c.many("ot103"))],
    "ot105": [((1883, 2543), 1, lambda c, p: c.fresh and not c.load["kills"])],
    "ot105resonance02": [(2221, 1, lambda c, p: c.load["shots"] > 0 and not c.load["m killed"])],
    "ot105resonance03": [(2914, 1, lambda c, p: c.load["m precise now"])],
    "ot105resonance04": [(2916, 1, lambda c, p: c.myth("ot105"))],
    "ot106resonance01": [(2213, 1, lambda c, p: c.myth("ot106 rate"))],
    "ot106resonance02": [(2197, 1, lambda c, p: c.myth("ot106"))],
    "ot106resonance03": [(2196, 1, lambda c, p: c.myth("ot106 quick"))],
    "ot106resonance04": [(2195, 3, lambda c, p: max(0, 3 - c.mythics.count[c.uid, "loads"]))],
    **{f"ot108resonance0{number}": [(buff, 1, lambda c, p: c.myth("ot108"))] for number, buff in ((1, 3133), (2, 3134), (3, 3135))},
    **{f"ot109resonance0{number}": [(buff, 1, lambda c, p: c.myth("ot109"))] for number, buff in ((1, 3138), (2, 3139), (3, 3140), (4, 3141))},
    # swords
    "286": [(2117, 5, lambda c, p: min(int(p["num_1"]), c.perks.stored[c.uid]))],
    "309": [(182, 1, lambda c, p: c.perks.blows[c.uid] % 2)],
    "618": [(1284, 4, lambda c, p: c.upgrades.fencing.get(c.uid, (0, 0))[1])],
    "621": [(1363, 1, lambda c, p: c.life < 0.75)],
    "629": [(1375, 3, lambda c, p: min(int(p["num_2"]), c.perks.stored[c.uid]))],
    "629resonance02": [(3311, 1, lambda c, p: (1, c.upgrades.quick.get(c.uid, NEVER)))],
    "630": [(1376, 1, lambda c, p: c.upgrades.ready.get(c.uid, 0) >= 2)],
    "651": [(1852, 1, lambda c, p: c.load["m strong"] >= 2), (1860, 1, lambda c, p: c.load["m lights"] % 3 == 2)],
    "652": [(1913, 5, lambda c, p: c.many("652"))],
    "653": [(1832, 30, lambda c, p: c.mythics.count[c.uid, "653"])],
    "655": [(2670, 1, lambda c, p: c.myth("655"))],
    # exotic weapons and their catalysts
    "aw01s02": [(2042, 1, lambda c, p: c.left <= c.size / 2 or c.load["inherits"])],
    "aw02s02": [(357, 99, lambda c, p: (c.exotics.cursed(c.uid, c.known, c.now), max(c.exotics.curse.get(c.uid, (0, NEVER))[1], c.now + 1))
                 if c.exotics.curse.get(c.uid, (0, NEVER))[1] > c.now else c.exotics.cursed(c.uid, c.known, c.now))],
    "aw03s03": [(361, 1, lambda c, p: c.arm("fool"))],
    "aw05s01_talent": [(3438, 3, lambda c, p: c.arms.stacks(c.uid, "overload"))],
    "aw06s01": [(496, 1, lambda c, p: c.arm("conductor"))],
    "aw07s02_talent": [(3509, 1, lambda c, p: c.exotics.faster.get(c.uid, 0.0) > 0)],
    "aw08s02_talent": [(3482, 1, lambda c, p: (1, c.exotics.until.get((c.uid, "aw08s02_talent"), NEVER)))],
    "aw08s04": [(2786, 4, lambda c, p: tuple(c.exotics.dues.get((c.uid, "aw08s04 hip"), (0, NEVER)))),
                (2787, 4, lambda c, p: tuple(c.exotics.dues.get((c.uid, "aw08s04 aim"), (0, NEVER))))],
    "aw10s02_talent": [(3555, 4, lambda c, p: c.arms.stacks(c.uid, "edge"))],
    "aw21s01": [(1287, 4, lambda c, p: c.exotics.glow.get(c.uid, 0))],
    "ctaw01s01_02": [(864, 1, lambda c, p: c.now - c.perks.fired < QUICK and c.now - c.exotics.since.get(c.uid, c.now) >= p["num_0"])],
    "ctaw01s02": [(3467, 30, lambda c, p: int(c.load["energy"]))],
    "ctaw01s02_01": [(3471, 1, lambda c, p: c.load["inherits"])],
    "ctaw03s02": [(3524, 5, lambda c, p: c.rested())],
    "ctaw03s04_01": [(2729, 3, lambda c, p: 0 if c.uid in c.arms.second else c.arms.stacks(c.uid, "scout"))],
    "ctaw03s04_02": [(2730, 3, lambda c, p: c.arms.stacks(c.uid, "hunter"))],
    "ctaw04s03_01": [(654, 1, lambda c, p: c.load["follows"])],
    "ctaw06s02_02": [(1086, 1, lambda c, p: c.firing(5) and not c.firing(10)), (1087, 1, lambda c, p: c.firing(10))],
    "ctaw07s02_01": [(3410, 5, lambda c, p: c.load["set off"])],
    "ctaw10s04_01": [(3384, 1, lambda c, p: (1, c.exotics.until.get((c.uid, "ctaw10s04_01"), NEVER)))],
    "ctaw11s02": [(1442, 1, lambda c, p: c.arm("swift"))],
    "ctaw13s02": [(411, 5, lambda c, p: c.arms.second.get(c.uid, 0))],
    "ctaw16s05_01": [(1805, 5, lambda c, p: math.ceil(5 * min(perks.LOCK, c.perks.same[1]) / perks.LOCK))],
    "e100": [(219, 5, lambda c, p: c.arms.count[c.uid, "matched"])],
    "e161": [(1749, 1, lambda c, p: c.load["next links"])],
    "e186": [(108, 1, lambda c, p: c.arm("spear"))],
    "e205": [(1800, 1, lambda c, p: bool(c.arms.plate and c.arms.plate[0] > 0))],
    "e210": [(2825, 1, lambda c, p: c.arm("drilled"))],
    "e218": [(3429, 1, lambda c, p: c.load["avenges"])],
}


def emptier(theirs, heavy):
    """617: how much of its ammunition the heavy weapon has used, in three steps."""
    used = 1.0 - min(1.0, (heavy[2] + heavy[3]) / max(1, sum(combat.magazine(heavy[1]))))
    return math.ceil(3 * min(1.0, used * (2 if "617resonance02" in theirs else 1)) - 1e-6)


# The same for what the heavy weapon does for the main one in his hands, whichever of the two has the perk (perks.pair). heavy: [uid, weapon, magazine,
# reserve]
PAIRS = {
    "617": [(1355, 3, lambda c, p, heavy: emptier(p, heavy))],
    "624": [(1280, 15, lambda c, p, heavy: min(15, c.mythics.count[c.uid, "fed"]))],
    "625": [(1325, 1, lambda c, p, heavy: 1 if heavy[2] + heavy[3] <= 0 else (1, c.perks.until.get((c.uid, "625"), NEVER)))],
    "625resonance02": [(3322, 1, lambda c, p, heavy: c.load["heir"])],
}
# And for a perk of the one that is away which says "both weapons"
LENDS = {
    "369": [(1909, 1, lambda c, p: c.marked(till for till, _ in c.mythics.marked.values()))],  # both weapons
    "398": [(2739, 1, lambda c, p: c.mythics.count[c.uid, "heavy"] > 0)],
}


class Glances:
    """What a session's player is shown of the weapon in his hands."""
    def __init__(self, session):
        self.session = session
        self.shown = {}  # state -> (how often, until when), as the client has it

    def wanted(self, now):
        """{state: (how often, at most, until when)}"""
        session, found = self.session, {}
        if session.slot not in session.ammo or not session.position:
            return found
        c = Moment(session, session.slot, now)
        lines = [(buff, most, count(c, p)) for perk, p in c.known.items() for buff, most, count in SHOWS.get(perk, ())]
        for slot, other in session.ammo.items():
            if slot != c.slot:
                lines += [(buff, most, count(c, p)) for perk, p in session.perks.of(other[0]).items() for buff, most, count in LENDS.get(perk, ())]
        if c.slot == "kinetic":
            for perk, those in PAIRS.items():
                theirs, heavy = session.perks.pair(perk)
                lines += [(buff, most, count(c, theirs, heavy)) for buff, most, count in those if theirs]
        for buff, most, state in lines:
            count, ends = state if isinstance(state, tuple) else (state, FOREVER)
            if isinstance(buff, tuple):
                buff = buff[c.slot != "kinetic"]
            count = 99 if count == math.inf else int(count)
            if count > 0 and ends > now and count >= found.get(buff, (0,))[0]:
                found[buff] = min(count, most), most, ends
        return found

    def tick(self, now):
        """Ten times a second."""
        session, me = self.session, self.session.avatar_id
        if me not in session.guids:
            self.shown = {}
            return
        wanted = {} if session.combat.dead else self.wanted(now)
        for buff in [buff for buff in self.shown if buff not in wanted]:
            del self.shown[buff]
            session.buffs.hide(me, buff)
        for buff, (count, most, ends) in wanted.items():
            had = self.shown.get(buff) if (me, buff) in session.buffs.on else None  # the client may have been made anew
            if had and had[0] == count and (had[1] == ends or abs(had[1] - ends) < APART):
                continue
            self.shown[buff] = count, ends
            session.buffs.show(me, buff, ends - now, count, most)
