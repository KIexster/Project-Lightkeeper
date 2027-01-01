"""What the perks of weapons do in a fight (docs/upgrades.md).

What a perk does is from its text (PerkItemData.perkDesc, or perkBaseDesc where the text is missing), and so are the numbers (descParam: num_0 and so
on); its enhanced form ("101et1") has others. The server has those that change the damage, the magazine or the reserve. What makes a weapon steadier
or its reload faster is in handling.py.

Ours: that everything which makes a hit stronger is added up, and all that OURS says."""
import collections
import math
import random
import re
import time
import types

import blades
import combat
import finder
import telesto
import upgrades

NEVER, FOREVER = -math.inf, math.inf
KILL, PRECISE_KILL, ANY_KILL, CLOSE_KILL, SAME_KILL = "kill", "precise kill", "any kill", "close kill", "kill of who was hit"
HIT, PRECISE_HIT, BODY_HIT, CLOSE_HIT, DIRECT_HIT = "hit", "precise hit", "body hit", "close hit", "direct hit"
HURT, MENDED, PACED, FELL = "hurt", "mended", "precise hit, with a pause", "a teammate is down"
ALL, PRECISE, DIRECT, BLAST = "all", "precise", "direct", "blast"
# OURS: seconds for what the texts call "temporarily", "a short time" or "rapid"; until a fight is over; how much of his health in how many seconds
# is "a large amount"; hits until Target Lock is at its most; seconds without a shot until Eager Aspirant is; how far a ricochet flies; chances of
# Bullseye Rebate; seconds without a step until he stands still; how many enemies near him surround him; and from its text, how many seconds
# ctaw05s03_02 lasts
SHORT, RAPID, FIGHT, LARGE, LOCK, EAGER, RICOCHET, REBATE = 5.0, 1.5, 6.0, (0.3, 3.0), 10, 10.0, 12.0, (0.05, 0.25)
STANDS, CROWD, SPOTTED = 0.5, 3, 6.0
# For perks with allies: how near they have to be where the text only says "nearby" (266, 402 and 404 name 15 metres); how long a teammate's fall
# helps (632); and how many are a full fireteam where no activity says it
NEARBY, MOURNS, TRIO = 15.0, 10.0, 3
WIDE = 20.0  # the same with 291resonance (its radius)
RAISES, SIGHTS, LOWERS = 40, 41, 42  # commands of cs_State__Handle: the weapon up in third person, looking through the sights, and down again
SHARED = "215", "291", "640"  # the kills of nearby teammates count for these as well: Flash Mob, Solidarity, United Front
WITH_ALLIES = "169", "192", "402", "404", "632", "633"  # their "resonance" forms are another effect, and not there
# Perks that get stronger when something happens: perk -> (what, how much for each time, how often at most, for how many seconds, for which hits).
# A text is one of its numbers. RELOAD: until the weapon is reloaded or put away; LIFE: until he dies
RELOAD, LIFE = "reload", "life"
# What happens to him and not by one weapon: a perk waits for it with its weapon in his hands, or if it works in the holster (stowed())
TO_HIM = "any kill", "hurt", "mended", "a teammate is down"
GROWS = {
    "101": (KILL, "num_0", "num_1", SHORT, ALL),  # Rampage
    "215": (ANY_KILL, "num_0", "num_1", FOREVER, ALL),  # Flash Mob
    "226": (KILL, "num_0", "num_1", FOREVER, ALL),
    "640": (ANY_KILL, "num_0", 1, "num_1", ALL),  # United Front
    "137": (KILL, "num_0", 1, "num_1", ALL),  # Swashbuckler; for the blows see killed
    "642": (KILL, "num_0", 1, 6.0, ALL),  # Boondock Saint
    "608": (KILL, "num_0", "num_1", LIFE, ALL),  # Black Body
    "641": (PRECISE_KILL, "num_0", 1, "num_1", ALL),  # Deathbed Expiation
    "220": (PRECISE_KILL, "num_0", "num_3", "num_2", PRECISE),  # Shiver
    "217": (KILL, "num_0", "num_2", "num_1", ALL),  # Reincarnation
    "601": (KILL, "num_0", 1, "num_2", ALL),  # Assassin's Blade
    "268": (KILL, "num_0", 5, "num_1", ALL),  # Hyperaemia
    "165": (KILL, "num_0", "num_1", RELOAD, ALL),  # Killing Tally
    "612": (ANY_KILL, "num_0", "num_1", "num_2", ALL),  # All Comers Welcome
    "658": (CLOSE_KILL, "num_0", "num_1", "num_2", ALL),  # A Step Further
    "386": (SAME_KILL, "num_1", "num_2", 6.0, ALL),  # Dodge This
    "e214": (KILL, "num_0", "num_2", "num_1", ALL),  # Tex Fever
    "646": (HURT, "num_0", 1, "num_1", ALL),  # Last Stand
    "638": (MENDED, "num_0", 1, "num_1", ALL),  # Adrenaline
    "288": (CLOSE_HIT, "num_0", "num_2", RAPID, ALL),  # Blessed Assurance
    "310": (PRECISE_HIT, "num_1", "num_2", "num_0", PRECISE),  # Searing Mark
    "804": (PRECISE_HIT, "num_1", 3, 5.0, PRECISE),  # Bloom
    "151": (BODY_HIT, "num_0", 1, SHORT, PRECISE),  # Headseeker
    "328": (DIRECT_HIT, "num_0", 1, "num_1", DIRECT),  # Piety
    "315": (DIRECT_HIT, "num_0", "num_2", RELOAD, BLAST),  # Splash Feast
    "603": (HIT, "num_0", "num_1", RAPID, ALL),  # Whirlwind Blade
    # From the Chinese texts
    "291": (ANY_KILL, "num_0", "num_2", "num_3", ALL),
    "389": (KILL, None, "num_1", 8.0, ALL),  # each time half as much more: see stronger
    "173": (PACED, "num_0", "num_1", SHORT, PRECISE),  # see struck
    "377": (PRECISE_HIT, "num_0", 3, 6.0, PRECISE),
    "632": (FELL, "num_1", "num_2", MOURNS, ALL),  # and see stronger
    # What these do is in handling.py
    "186": (KILL, None, "num_2", SHORT, ALL),
    "194": (KILL, None, 1, "num_2", ALL),
    "164": (KILL, None, "num_1", SHORT, ALL),
    "177": (PRECISE_HIT, None, "num_2", SHORT, ALL),
    "208": (KILL, None, "num_2", "num_3", ALL),
    "e213": (KILL, None, 1, RELOAD, ALL),
    "109": (HIT, None, 5, 2.0, ALL),  # Zen Moment
    "ot101": (KILL, None, 1, "num_3", ALL),
    # Of mythic weapons, with the names of perkProParams; more in mythics.py
    "360": (KILL, "damage", "layer", "time", ALL),
    "370": (KILL, "damageRatio", "maxStackNum", "buffDuration", ALL),
    "371": (KILL, "damageRatio", "maxStackNum", "buffDuration", ALL),
}
# Where the text has another number than the server calculates with, all steps together (SUMS) or with the hit itself (TIMES: 280 % is 1.8 more): see against
SUMS = {"114": ("num_0",), "134": ("num_0",), "137": ("num_0",), "296": ("num_0",), "310": ("num_3",), "344": ("num_0",), "374": ("num_0",), "387": ("num_0",), "396": ("num_1",), "617": ("num_0",),
        "623": ("num_0",), "804": ("num_0", "num_1"), "aw08s04": ("num_1", "num_4"), "ctaw01s01_02": ("num_3",), "ctaw03s02": ("num_1",), "e218": ("num_0",),
        "371": ("num_0",), "391": ("num_0",), "405": ("num_0",), "621": ("num_1", "num_3"), "803": ("num_0",), "ctaw02s03": ("num_0",), "ctaw02s03_02": ("num_0",),
        "ctaw03s01_01": ("num_0",), "ctaw03s01_02": ("num_0",), "ctaw06s01_01": ("num_0",), "ctaw07s02_01": ("num_0",), "ctaw09s01": ("num_0",)}
TIMES = {"213": ("num_0",), "283": ("num_0",), "311": ("num_3", "num_4")}
OTHERS = {"331": "num_0", "649": "num_0", "e209": "num_1"}  # that only looks like the damage: how fast he swings, how much less a precise hit does, how weak the enemy has to be
VIVID = "ctaw07s01", "ctaw07s01_02"  # they only change the number of aw21s01, whose row has theirs, too
SUFFIX = re.compile(r"(et1|resonance\d*)$")
# The enhanced forms of these name their numbers in another way than the plain ones: theirs -> that of the plain one
RENAMED = {"132et1": {"num_2": "num_0"}, "136et1": {"num_2": "num_0"}, "163et1": {"num_2": "num_0"}, "609et1": {"num_3": "num_1", "num_4": "num_2"}}


# descParam of the enhanced 396 (75 %, 25 %, 50) is wrong: its text and perkProParams have 60 %, 36 % and 25
TRUE = {"396et1": {"num_0": "capacity", "num_1": "damageRatio", "num_2": "addonReloadTime"}}


def read(texts):
    """{num_0: 0.25} for {num_0: "25%"}."""
    return {name: float(match[1]) / (100 if match[2] else 1) for name, text in texts.items() if (match := re.fullmatch(r"\+?([\d.]+)(%?)", str(text)))}


def params(perk, which="perkProParams"):
    """What the real server calculates with, by name: {"levelRatio": 0.025}. Without the table there are none."""
    row = combat.table("PerkItemData").get(perk, {})
    return next((found for name in row.get("perkProperty") or () if (found := combat.table("PerkProData").get(name, {}).get(which))), {})


def numbers(perk):
    """Those of its text, and the others. TRUE: where the two do not agree, those of the server."""
    real = {name: value for name, value in params(perk).items() if isinstance(value, (int, float))}
    return {**real, **{RENAMED.get(perk, {}).get(name, name): value
                       for name, value in read(combat.table("PerkItemData").get(perk, {}).get("descParam") or {}).items()},
            **{name: real[his] for name, his in TRUE.get(perk, {}).items() if his in real}}


def against(perk, mine):
    """The numbers of a perk, as numbers() has them, against another player: most of what makes a hit stronger is only 30 % of that."""
    plain, theirs = params(perk), params(perk, "perkProParamsPvP")
    other = {name: (value, theirs[name]) for name, value in plain.items() if isinstance(value, (int, float)) and isinstance(theirs.get(name), (int, float))
             and value and theirs[name] != value}
    if perk in VIVID and "num_1" in mine:
        return {**mine, "num_1": mine["num_1"] * params("aw21s01", "perkProParamsPvP").get("dmgRatio", 1.0) / params("aw21s01").get("dmgRatio", 1.0)}
    if not other:
        return mine
    found = {**mine, **{name: new for name, (_, new) in other.items()}}
    share = min(new / old for old, new in other.values())
    for name, value in mine.items():
        if name.startswith("num_"):
            new = next((new for old, new in other.values() if math.isclose(old, value) and new < old), None)
            if name == OTHERS.get(SUFFIX.sub("", perk)):
                continue
            if new is not None:
                found[name] = new
            elif name in SUMS.get(SUFFIX.sub("", perk), ()):
                found[name] = value * share
            elif name in TIMES.get(SUFFIX.sub("", perk), ()):
                found[name] = 1.0 + (value - 1.0) * share
    return found


def names(weapon):
    """All that a weapon of the backpack has: its parts and perks, "101et1" for an enhanced one."""
    found, levels = [], weapon.get("perkLevel") or []
    for number, perk in enumerate([*weapon.get("perkList", ()), weapon.get("masterWorkPerk"), weapon.get("fixPerk")]):
        if (perk or "").startswith("ctaw"):  # that of the catalyst: the weapon names it even if he has not unlocked it. See Perks.of
            continue
        if number < len(levels) and levels[number] and f"{perk}et1" in combat.table("PerkItemData"):
            perk = f"{perk}et1"
        if perk:
            found.append(perk)
    return found


def perks(weapon, rival=False):
    """{perk: its numbers} of a weapon of the backpack, with its upgrades. rival: those against another player."""
    found = {base: name for name in names(weapon) if (base := SUFFIX.sub("", name)) not in WITH_ALLIES or "resonance" not in name}
    found.update({name: name for name in upgrades.known(weapon)})
    levels = dict(zip([SUFFIX.sub("", name) for name in weapon.get("perkList", ())], weapon.get("perkLevel") or []))
    return {base: against(name, graded(name, levels.get(base))) if rival else graded(name, levels.get(base)) for base, name in found.items()}


def graded(perk, level):
    """The numbers of a perk that has been raised to a level from 1 to 5: the last one is the enhanced form, those before are on the way to it, all
    steps alike (Buff1053.OnStart and others of the client: 0.05 + level * 0.002, where the enhanced one has 0.06)."""
    best = numbers(perk)
    if not perk.endswith("et1") or not level or not 0 < level < 5:
        return best
    plain = numbers(perk[:-3])
    return {name: plain.get(name, value) + (value - plain.get(name, value)) * level / 5 for name, value in best.items()}


def stowed(perk):
    """Whether a perk works with its weapon away as well. The client says it: those run on the server whatever he holds ("ServerCommonPassive",
    all whose text speaks of the holster or of the other weapon among them), the rest are a passive of the weapon in his hands ("WeaponPassive")."""
    rows = combat.table("PerkProData")
    return any(rows.get(one, {}).get("funcName") == "ServerCommonPassive" for one in combat.table("PerkItemData").get(perk, {}).get("perkProperty") or [])


class Perks:
    """Those of the weapons that a session's player has with him."""
    def __init__(self, session):
        self.session = session
        self.board = None  # the health of a target in the range, while he hits one
        self.known = {}  # uid -> (what it was made from, its perks)
        self.reset()

    def reset(self):
        """He comes to another place."""
        self.grown = {}  # (uid, perk) -> [how often, until when]
        self.until = {}  # (uid, perk) -> until when something holds
        self.loads = collections.defaultdict(collections.Counter)  # uid -> what has happened with this magazine
        self.gifts = {}  # (uid, perk) -> more damage until the next reload
        self.kills = collections.defaultdict(list)  # uid -> when it has killed
        self.counts = {}  # uid -> its shots, and how many enemies its last two have hit, while it is away
        self.stowed, self.loaded = {}, {}  # uid -> since when it is away; when it was reloaded
        self.drawn = NEVER  # since when he has the one in his hands
        self.fight = self.calm = self.last = NEVER  # since when he fights; when he was hurt last; when anything happened in the fight
        self.wounds, self.marks = [], {}  # [(when, share of his health)]; enemy -> {uid: when a weapon has hit it}
        self.shot, self.same, self.shots = True, [None, 0], 0  # whether the last shot has hit; who was hit how often in a row; how many shots
        self.precise, self.targets = [], {}  # times of precise hits; enemy -> when it was hit
        self.aims = None  # since when he aims
        self.many, self.before = 1, 0  # how many enemies the bullet has hit, and the one before
        self.eager, self.fired, self.shield = 0.0, time.monotonic(), []  # for Eager Aspirant; his last shot; how often Disturbance still helps
        self.heavy, self.charged, self.landed = False, False, False  # the hit is a heavy blow; the last of those was charged; and has hit
        self.stored, self.power, self.blows = collections.Counter(), 0, collections.Counter()  # uid -> light hits; those in this blow; charged ones
        self.open = {}  # enemy -> (until when everything hurts it more, by how much)
        self.session.exotics.reset()
        self.session.arms.reset()
        self.session.mythics.reset()
        self.session.upgrades.reset()
        self.session.blades.fires = []
        self.super = False  # whether he was in one
        self.worn = {}  # slot -> (uid, its perks), as of the last tick

    def forget(self, uid, gone=None):
        """He has put this weapon back into his bag: whatever was counted for it is over. gone: only what these perks had."""
        session = self.session
        if gone is None and uid in session.arms.second:
            weapon = session.weapons.get(uid, {}).get("weaponID")
            session.arms.leave(uid, arms.way(weapon)[0])
        for part in (self, session.arms, session.mythics, session.upgrades, session.exotics):
            for name, kept in vars(part).items():
                if name == "known" or not isinstance(kept, (dict, set)):
                    continue
                for key in [key for key in kept if key == uid and gone is None or isinstance(key, tuple) and key[0] == uid and (
                        gone is None or str(key[1]).split(" ")[0] in gone)]:
                    kept.remove(key) if isinstance(kept, set) else kept.pop(key)

    def tick(self):
        """Ten times a second: another perk, node or part of a weapon that he has with him counts at once."""
        session, worn, form = self.session, {}, bool(self.session.abilities.form)
        if self.super and not form:
            for uid, known in self.all:
                if "190" in known:
                    self.until[uid, "190"] = time.monotonic() + known["190"]["num_0"]
        self.super = form
        for slot, ammo in list(session.ammo.items()):
            uid, known = ammo[0], self.of(ammo[0])
            worn[slot] = uid, known
            before = self.worn.get(slot)
            if before and before[0] == uid and before[1] is not known:
                self.forget(uid, before[1].keys() - known.keys())
                if slot == session.slot and slot in session.equipped:
                    session.abilities.hold(ammo[1])
        self.worn = worn

    # ---- which there are ----
    def of(self, uid, rival=False):
        """{perk: its numbers}. rival: against another player."""
        weapon = self.session.weapons.get(uid) if self.usable else None
        if not weapon:
            return {}
        nodes = self.session.catalysts.perks(weapon["weaponID"])
        made = repr((weapon.get("perkList"), weapon.get("perkLevel"), weapon.get("masterWorkPerk"), weapon.get("fixPerk"),
                     weapon.get("resonancePerk"), nodes,
                     self.session.resonance.talent(weapon["weaponID"])))
        if self.known.get(uid, ("",))[0] != made:
            mine = {**perks(weapon), **{node: numbers(node) for node in nodes}, **self.session.exotics.known(weapon["weaponID"])}
            theirs = {perk: against(perk, found) for perk, found in mine.items()} | perks(weapon, rival=True)
            self.known[uid] = made, mine, theirs
        return self.known[uid][1 + rival]

    @property
    def usable(self):
        """In Bulwark Ops everybody is the same."""
        return not self.session.beginner and not self.session.bulwark.data

    @property
    def all(self):
        """The weapons that he has with him: [(uid, its perks)]"""
        return [(ammo[0], self.of(ammo[0])) for ammo in self.session.ammo.values()]

    def pair(self, perk, rival=False):
        """617, 624 and 625 tie the main weapon to the heavy one: what the one does helps the other. Their texts name both and not which has the perk,
        and only main weapons come with 617 and 625. Returns (the perks of the one that has it, the heavy one: [uid, weapon, magazine, reserve]), or
        two times None. OURS: on both it counts once, that of the main one."""
        ammo = self.session.ammo
        if "kinetic" in ammo and "energy" in ammo:
            for slot in ("kinetic", "energy"):
                known = self.of(ammo[slot][0], rival)
                if perk in known:
                    return known, ammo["energy"]
        return None, None

    @property
    def hand(self):
        ammo = self.session.ammo.get(self.session.slot)
        return ammo and ammo[0]

    # ---- numbers ----
    def grow(self, uid, perk, by=1):
        """Something has happened that this perk waits for."""
        n, now = self.of(uid)[perk], time.monotonic()
        _, _, most, lasts, _ = GROWS[perk]
        stacks, until = self.grown.get((uid, perk), (0, NEVER))
        lasts = n.get(lasts, SHORT) if lasts not in (RELOAD, LIFE) and isinstance(lasts, str) else lasts
        count, seconds = self.session.upgrades.stacks(uid, self.of(uid), perk, stacks if until > now else 0, by,
                                                      int(n.get(most, 1) if isinstance(most, str) else most),
                                                      FOREVER if isinstance(lasts, str) else lasts)
        self.grown[uid, perk] = [count, now + seconds]
        return self.grown[uid, perk][0]

    def happened(self, what, uid=None):
        """uid: only the perks of this weapon."""
        for one, known in self.all:
            for perk in known:
                if perk in GROWS and GROWS[perk][0] == what and uid in (None, one) and (
                        what not in TO_HIM or one == self.hand or stowed(perk)):
                    self.grow(one, perk)

    def health(self, monster, who=None):
        """Which share of its health an enemy has left, or another player (who)."""
        if self.board is not None:
            return self.board
        if who:
            return who.combat.life.get("hp", 0.0) / max(1.0, who.combat.full.get("hp", 1.0))
        return self.session.monsters.get(monster, 0.0) / max(1.0, self.session.full.get(monster, 1.0))

    def stacks(self, uid, perk, now):
        count, until = self.grown.get((uid, perk), (0, NEVER))
        return count if until > now else 0

    @staticmethod
    def clock():
        return time.monotonic()

    # ---- those on his side ----
    def company(self, radius=NEARBY, anyone=False, fallen=False):
        """The others who play this with him, bots as well; in the open world his fireteam, or anyone whom he sees there. Never a rival. radius: None is
        anywhere. fallen: also who is down."""
        me = self.session
        if me.dungeon:
            found = [*me.crew.others(), *me.crew.lead.crew.bots.here]
        else:
            seen = me.others.seen()
            found = seen if anyone else [one for one in me.strikes.fireteam.mates() if one in seen]
        return [one for one in found if one is not me and one.arrived and one.others.pvp.camp == me.others.pvp.camp and (fallen or not one.combat.dead)
                and (radius is None or math.dist(one.position, me.position) <= radius)]

    def aim(self, command, how=None):
        """His client says that he aims, or no longer. With isAuto it is only the weapon that goes up by itself for a shot from the hip."""
        if command == LOWERS:
            self.aims = None
        elif command == SIGHTS or command == RAISES and not (isinstance(how, dict) and how.get("isAuto")):
            self.aims = self.aims or time.monotonic()

    def calmly(self, uid, now):
        """Whether he has aimed with this weapon for as long as Box Breathing wants, without a shot."""
        p = self.of(uid).get("126")
        return bool(p and uid == self.hand and self.aims is not None and now - max(self.aims, self.fired) >= p["num_0"])

    def full(self):
        """Whether nobody else fits into his fireteam. Who has none at all lacks nobody, outside of the activities for several: a picture of the live game
        has Trinklieder (633) and its second resonance with a single player in the Training Ground."""
        mates = self.company(None, fallen=True)
        if not self.session.dungeon and not mates and not self.session.strikes.fireteam.mates():
            return True
        most = finder.rules(self.session.strikes.gameplay).get("maxTeamAvatarNum") if self.session.dungeon else TRIO
        return len(mates) + 1 >= max(2, most or TRIO)

    def share(self):
        """He has killed an enemy: that counts for the teammates near him, too."""
        for one in self.company(WIDE):
            if not getattr(one, "bot", False):
                near = math.dist(one.position, self.session.position) <= NEARBY
                for uid, known in one.perks.all:
                    if uid == one.perks.hand and (near or "291resonance" in known):  # "the weapon in his hands", all three
                        for perk in known.keys() & ({*SHARED} if near else {"291"}):
                            one.perks.grow(uid, perk)
                        one.mythics.mate(uid, known)

    def fell(self):
        """He is down: his teammates get stronger, wherever they are."""
        for one in self.company(None):
            if not getattr(one, "bot", False):
                one.perks.happened(FELL)

    def life(self):
        combat_ = self.session.combat
        return combat_.life.get("hp", 0.0) / max(1.0, combat_.full.get("hp", 1.0))

    def size(self, uid):
        """How many bullets its magazine holds."""
        size = next((max(1, combat.magazine(ammo[1])[0]) for ammo in self.session.ammo.values() if ammo[0] == uid), 1)
        return math.ceil(size * (1 + self.session.upgrades.larger(uid)) - 1e-6)  # like the client

    def left(self, uid):
        """How many bullets are in it."""
        return next((ammo[2] for ammo in self.session.ammo.values() if ammo[0] == uid), 0)

    # ---- how much harder a hit is ----
    def stronger(self, monster, enemy, weak, blast, away, who=None):
        """away: how far the hit is from him, in metres. who: the player whom it hits, instead of an enemy."""
        uid, now = self.hand, time.monotonic()
        known = self.of(uid, bool(who))
        if not known:
            return 1.0 + self.session.upgrades.lent(uid, self.loads[uid], bool(who)) + self.session.exotics.given(uid, bool(who))
        session, more, n = self.session, 0.0, known.get
        health = self.health(monster, who)
        size, left, load = self.size(uid), self.left(uid), self.loads[uid]
        top, tier = left >= size / 2, combat.table("BasePrefab/MonsterPrefab").get(enemy.prefab_id, {}).get("numericTier", 1)
        tier = 3 if who and getattr(who.abilities, "form", None) else tier  # Vorpal Weapon: "Lightbearers in their Super"
        lower = 1.0 - min(1.0, left / max(1.0, size / 2))  # 0 at half of the magazine, 1 with the last bullet
        for perk in known.keys() & GROWS.keys():
            stacks, until = self.grown.get((uid, perk), (0, NEVER))
            _, share, _, _, kind = GROWS[perk]
            if until > now and (kind == ALL or kind == (BLAST if blast else DIRECT) or kind == PRECISE and weak):
                more += stacks * (known["ctaw06s02_01"]["num_1"] if perk == "e214" and "ctaw06s02_01" in known else known[perk].get(share, 0.0))
        for perk in known:
            if gift := self.gifts.get((uid, perk), 0.0):  # against a player as much less as the number of its text
                more += gift * known[perk].get("num_0", 1.0) / (self.of(uid)[perk].get("num_0") or 1.0)
        # what the enemy is like
        if p := n("643"):  # Hound the Broken
            more += p["num_0"] * (health < 0.5)
        if p := n("397"):  # Beast Trap
            more += p["num_0"] * (health < 0.6)
        if p := n("395"):  # Barb
            more += p["num_0"] if health > 0.5 else p["num_1"]
        if p := n("322"):  # Annihilation
            more += p["num_0"] * (1.0 - health)
        if p := n("648"):  # Deadly Warrant
            more += p["num_0"] if tier <= 2 else p["num_1"] * weak
        if p := n("196"):  # Vorpal Weapon
            more += p["num_0"] * (tier > 2)
        if (p := n("393")) and load["on", monster] >= p["num_0"] * size:
            more += p["num_1"]
        if p := n("e210"):  # Sigmund's Bane
            more += p["num_0"] * (tier >= 2 and not blast)
        # how far he is away
        if p := n("645"):  # Hand-to-Hand
            more += p["num_0"] * (not weak and away <= combat.NEAR)
        if p := n("647"):  # Nito-ryu
            more += p["num_0"] * (not weak and away <= combat.NEAR) + p["num_1"] * (weak and away > combat.NEAR)
        if p := n("283"):  # Point-Blank
            more += (p["num_0"] - 1.0) * max(0.0, 1.0 - away / combat.NEAR)
        if (p := n("190")) and blast and self.until.get((uid, "190"), NEVER) > now:  # Unstoppable: after a Super
            more += p["num_0" if p["num_0"] < 1 else "num_1"]
        if (p := n("285")) and weak:
            more += p["num_1"] * self.calmer(p, now)
        if p := n("163"):  # Surrounded
            more += p["num_1"] * (len(session.nine.gifts.near(session.position, combat.NEAR)) >= p["num_0"])
        # how he is
        if p := n("644"):  # Yin & Yang
            more += p["num_0"] * (self.life() > 0.5)
        if p := n("203"):  # Frenzy
            more += p["num_1"] * (self.fighting(now) >= p["num_0"])
        if p := n("284"):  # Shellfire Respite
            more += p["num_2"] * max(0.0, min(p["num_3"], (now - max(self.calm, self.fight) - p["num_0"]) // p["num_1"]))
        if p := n("323"):  # Fraternity: alone, everybody is alive
            more += p["num_0"] * (not any(one.combat.dead for one in self.company(None, fallen=True)))
        # with others
        if (p := n("169")) and weak:  # Firing Lane
            more += p["num_0"] * (len(self.company(anyone=True)) >= 2)
        if p := n("402"):
            more += p["num_0"] * min(p["num_1"], len(self.company()))
        if p := n("404"):
            more += p["num_1" if self.company() else "num_0"]
        if (p := n("632")) and self.full():
            more += p["num_0"]
        if (p := n("633")) and self.full():  # Trinklieder: and the more of them still have their shields
            mates = self.company(None, fallen=True)
            more += p["num_0"] + p["num_1"] * sum(not one.combat.dead and one.combat.life.get("shield", 0) > 0 for one in mates) / max(1, len(mates))
        if (p := n("635")) and combat.table("WeaponData").get(session.weapons[uid]["weaponID"], {}).get("elementType") == (
                combat.table("RoleData").get(session.characters.role, {}).get("elementType")):  # Conjugation
            more += p["num_0"]
        if p := n("611"):  # Eager Aspirant
            more += p["num_0"] * self.eager
        if (p := n("613")) and weak and self.standing(now):
            more += p["num_1"]
        if (p := n("373")) and blast:
            more += p["num_0"] if self.life() > 0.6 else p["num_2"]
        if p := n("605"):  # En Garde
            more += p["num_1"] * (now - self.drawn < p["num_0"])
        # catalysts of exotic weapons
        if (p := n(telesto.CATALYST)) and blast and not who:  # OURS: not against players
            more += p["num_1"] * session.exotics.bonds.last(monster, session.abilities.osiris.bullet)
        if p := n("ctaw04s02"):
            more += p["num_1"] * (len(session.nine.gifts.near(session.position, combat.NEAR)) >= CROWD)
        if p := n("ctaw04s03_01"):
            more += p["num_0"] * load["shot follows"]
        if (p := n("ctaw05s03_02")) and weak and self.until.get((uid, "ctaw05s03_02", monster), NEVER) > now:
            more += p["num_1"]
        if p := n("ctaw08s04_01"):
            more += p["num_0"] * top
        if (p := n("ctaw10s01_01")) and self.matches(monster):
            more += p["num_0"]
        if (p := n("ctaw12s02_01")) and self.heavy and blast:
            more += p["num_0"]
        if (p := n("ctaw12s02_02")) and self.heavy and self.charged:
            more += p["num_0"] * (1.0 - health)
        if (p := n("ctaw14s01_01")) and not blast:
            more += p["num_0"]
        if p := n("ctaw15s01"):
            more += p["num_1"] * (away <= p["num_0"])
        if (p := n("ctaw15s02_02") or n("ctaw15s02_01")) and blast:
            more += p["num_0"] * (load["on", monster] > 0)
        if (p := n("ctaw16s05_02") or n("ctaw16s05_01")) and self.same[0] == monster:
            more += p["num_0"] * min(LOCK, self.same[1]) / LOCK
        if p := n("ctaw01s02"):
            more += p["num_4"] * load["shot unstable"]
        if (p := n("ctaw03s02_02") or n("ctaw03s02")) and not blast:
            more += p.get("num_1", p["num_0"]) * load["rest"]
        if p := n("126"):  # Box Breathing
            more += p["num_2"] * (weak and load["calm"])
        more += session.exotics.stronger(uid, known, load, monster, weak, bool(load["shot lower"]))
        more += session.arms.stronger(uid, known, load, monster, weak, blast, away, tier, self.many)
        # swords
        blow = self.heavy and self.charged
        if (p := n("287")) and self.heavy:
            more += p["num_0"] * (health < 0.5)
        if (p := n("309")) and blow:  # every other one
            more += p["num_0"] * ((self.blows[uid] - self.landed) % 2)
        for perk in ("286", "629"):
            if (p := n(perk)) and blow:
                more += p["num_0" if perk == "286" else "num_1"] * min(self.power, p["num_1" if perk == "286" else "num_2"])
        if (p := n("329")) and self.until.get((uid, "329"), NEVER) > now:
            more += p["num_0"]
        if (p := n("331")) and not self.heavy and self.until.get((uid, "331"), NEVER) > now:
            more += p["num_1"]
        if (p := n("e212")) and not self.heavy and self.until.get((uid, "e212"), NEVER) > now:
            more += p["num_2"] if self.until.get((uid, "e212 kill"), NEVER) > now else p["num_0"]
        # the magazine
        if (p := n("389")) and (grown := self.grown.get((uid, "389"), (0, NEVER)))[1] > now:
            more += p["num_0"] * (2.0 - 0.5 ** (grown[0] - 1))
        if (p := n("311")) and weak and load["shot armed"]:
            more += p["num_3" if load["shot armed"] == 2 else "num_4"] - 1.0
        if p := n("114"):  # High-Impact Reserves
            more += p["num_0"] * lower
        if p := n("296"):  # Fire Rush
            more += p["num_0"] * lower
        if p := n("390"):  # Horror's Metabolism
            more += weak * (p["num_0"] - (p["num_0"] - p["num_1"]) * lower)
        if p := n("305"):  # Causal Interference
            more += 0.0 if top else p["num_0"] * min(p["num_1"], load["top kills"])
        if p := n("273"):  # Vicious Surge
            more += 0.0 if top else weak * p["num_0"] * min(p["num_1"], load["top precise"])
        if p := n("637"):  # Restock; a kill is worth a tenth of the magazine
            more += p["num_0"] * (uid in self.loaded and left >= size * (0.5 - 0.1 * load["kills"]))
        if p := n("385"):  # Farsighted Magazine
            more += (p["num_0"] if top or load["top kills"] else p["num_1"]) * (uid in self.loaded)
        if p := n("185"):  # Dharana
            more += p["num_0"] * (load["shots"] == 1 and uid in self.loaded)
        if p := n("193"):  # Reservoir Burst
            more += p["num_0"] * (load["shots"] <= 3)
        if p := n("308"):  # Antecedent
            more += weak * (p["num_0"] * (load["shots"] == 1) + p["num_1"] * (left == 0 and load["first precise"] > 0))
        if (p := n("310")) and left == 0 and weak:  # Searing Mark: the last bullet
            stacks, until = self.grown.get((uid, "310"), (0, NEVER))
            more += p["num_3"] * stacks / p["num_2"] * (until > now)
        if p := n("213"):  # Syncopation
            more += (p["num_0"] - 1.0) * (self.shots % 4 == 0)
        if p := n("387"):  # 'Til the End
            more += p["num_0"] * min(p["num_1"], load["no kill"])
        if p := n("388"):  # Decimal System
            more += p["num_1"] * min(5, int((1 - left / size) / p["num_0"] + 1e-6) + 2 * load["kills"])
        if p := n("631"):  # Clepsydra
            more += p["num_0"] * load["precise"] / max(1, load["hits"])
        if p := n("319"):  # Karmic Reward
            more += p["num_1"] * load["karma"]
        if p := n("317"):  # Infernal Explosion
            more += p["num_0"] * (blast and self.same[0] == monster and self.same[1] > 0)
        # Focused Fury, One For All, Kill Clip, Multikill Clip, Defiant Blood
        for perk, share in (("209", "num_0"), ("197", "num_0"), ("103", "num_0"), ("134", "num_0"), ("614", "num_1")):
            if (p := n(perk)) and self.until.get((uid, perk), NEVER) > now:
                more += p[share] * (min(3, load["reloaded kills"]) / 3 if perk == "134" else 1.0)
        if (p := n("306")) and self.until.get((uid, "306"), NEVER) > now and load["memory"] > 0:  # Muscle Memory
            more += p["num_2"]
        if (p := n("642")) and self.until.get((uid, "642"), NEVER) > now and weak:  # Boondock Saint
            more += p["num_1"]
        # explosions
        if (p := n("327")) and self.before > 1:  # Jack-of-All-Trades
            more += p["num_0"]
        if (p := n("316")) and blast:  # Polyploidy
            more += p["num_0"] if self.many == 1 else p["num_1"]
        if (p := n("374")) and blast:  # Groundbreaking
            more += p["num_0"] * min(3, self.before) / 3
        # always
        for perk, share in (("396", "num_1"), ("623", "num_0"), ("205", "num_2")):  # Polymer Chamber, Spinosaurus Shots, Lasting Impression
            if p := n(perk):
                more += p.get(share, 0.0)
        if p := n("649"):  # Meat Grinder
            more += -p["num_0"] if weak else p["num_1"]
        if (p := n("271")) and not blast:  # Ablation Shell
            more += p["num_1"]
        if (p := n("609")) and load["double"]:  # Time Marches On
            more += p["num_2"] - 1.0
        more += session.upgrades.stronger(uid, known, load, monster, tier, weak, blast, away, health, size, left)
        more += session.mythics.stronger(uid, known, load, monster, enemy, tier, weak, blast, away, health, size, left)
        more += session.upgrades.lent(uid, load, bool(who)) + session.exotics.given(uid, bool(who))
        # Voodoo Doll, and one that makes a body shot the more like a precise one the emptier the magazine is
        like = 1.0 if (p := n("616")) and health < p["num_0"] or session.upgrades.precise(known) else 1.0 - min(1.0, left / size) if "628" in known else 0.0
        if "e209" in known and not load["scoped"] and health < (known["e209"]["num_0"] if tier <= 2 else known["e209"]["num_1"]):
            more += known["e209"].get("extraRatio", 0.0) * (not weak and not blast)
        if like and not weak and not blast:
            more += like * (1.0 + more) * (combat.weapon(session.weapons[uid]["weaponID"])[1].get("hitRatio", 1.0) - 1.0)
        return max(0.0, 1.0 + more)

    def against(self, who, weak, blast, away):
        """How much harder a hit on another player is."""
        return self.stronger(who.avatar_id, self.target(who), weak, blast, away, who)

    @staticmethod
    def target(who):
        """Another player, as far as the perks ask for an enemy."""
        return types.SimpleNamespace(eid=who.avatar_id, pos=who.position, prefab_id=None, player=who)

    # ---- what happens ----
    def fire(self, slot, data=None):
        """A shot. The magazine still has the bullet."""
        now, (uid, _, left, _) = time.monotonic(), self.session.ammo[slot]
        known, load = self.of(uid), self.loads[uid]
        if load["shots"] and not self.shot:
            self.same = [None, 0]
            self.gifts.pop((uid, "344"), None)
            if (p := known.get("182")) and random.random() < p["num_0"]:  # Mulligan
                self.load(slot, 1, free=True)
            load["row"] = 0
            if (p := known.get("295")) and load["precise before"] and random.random() < p["num_0"]:  # it has missed; for a body shot see struck
                self.load(slot, 1, free=True)
        load["precise before"], load["precise now"] = load["precise now"], 0
        load["scoped"], load["calm"] = int(self.aims is not None), int(self.calmly(uid, now))
        load["shot armed"] = load["armed"] if load["until"] > now else 0  # the same for everybody whom this bullet hits
        if load["shots"] and not load["shot kills"]:
            load["no kill"] += 1
        elif load["shots"]:
            load["no kill"] = 0
        load["shot kills"] = 0
        self.eager = max(0.0, min(1.0, self.eager + max(0.0, now - self.fired - 0.5) / EAGER) - 0.1)
        pause = max(0.0, now - max(self.fired, self.loaded.get(uid, NEVER)) - 0.5)  # without a shot
        before, self.shot, self.fired, self.shots = self.fired, False, now, self.shots + 1
        self.before, self.many = self.many, 1
        load["shots"] += 1
        load["shot lower"] = int(left <= self.size(uid) / 2)
        self.session.exotics.fire(uid, known, load, now, before)
        self.session.arms.fire(slot, uid, known, load, now, before)
        load["shot follows"], load["follows"] = load["follows"], 0
        load["shot unstable"] = int(left - 1 < self.size(uid) / 2 and load["energy"] > 0)
        load["energy"] -= load["shot unstable"]
        load["rest"] = min(1.0, load["rest"] + pause / known["ctaw03s02"]["num_0"]) if "ctaw03s02" in known else 0
        load["double"] = 0
        if (p := known.get("609")) and left > p["num_1"] and random.random() < p["num_0"]:
            load["double"] = 1
            self.session.ammo[slot][2] -= int(p["num_1"]) - 1
        self.session.upgrades.fire(slot, uid, known, load)
        self.session.mythics.fire(slot, uid, known, load, data)

    def struck(self, monster, enemy, weak, blast, away, amount):
        """A hit of the weapon in his hands, after its damage."""
        uid, now = self.hand, time.monotonic()
        self.fought(now)
        known, load, first = self.of(uid), self.loads[uid], not self.shot  # of a shot with many bullets only the first one counts
        if not known:
            return
        self.shot = True
        self.marks.setdefault(monster, {})[uid] = now
        slot, size, ups = self.session.slot, self.size(uid), self.session.upgrades
        ups.met.add((uid, monster))
        tier = combat.table("BasePrefab/MonsterPrefab").get(enemy.prefab_id, {}).get("numericTier", 1)
        ups.telling, ups.weak, ups.tier, ups.away = "hit", weak, tier, away
        if (p := known.get(telesto.CATALYST)) and self.session.exotics.bonds.struck(monster, self.session.abilities.osiris.bullet, blast):
            self.load(slot, int(p["num_0"]), free=True)
        if first:
            load["hits"] += 1
            load["precise"] += weak
            load["precise now"] = int(weak)
            if (p := known.get("295")) and load["precise before"] and not weak and random.random() < p["num_0"]:
                self.load(slot, 1, free=True)
            load["on", monster] += 1
            load["top precise"] += weak and self.left(uid) >= size / 2
            load["first precise"] += weak and load["shots"] == 1
            load["focus"] += weak
            self.same = [monster, self.same[1] + 1 if self.same[0] == monster else 1]
            if (p := known.get("319")) and self.same[1] >= p["num_0"]:
                load["karma"] = 1
            if load["memory"]:
                load["memory"] -= 1
            for what, true in ((HIT, True), (PRECISE_HIT, weak), (BODY_HIT, not weak), (CLOSE_HIT, away <= combat.NEAR), (DIRECT_HIT, not blast)):
                if true:
                    self.happened(what, uid)
            self.targets[monster] = now
            if (p := known.get("173")) and weak and (  # after the last time it takes a while until it begins again
                    self.grown.get((uid, "173"), (0, NEVER))[1] > now or now >= self.until.get((uid, "173"), NEVER)):
                self.grow(uid, "173")
                self.until[uid, "173"] = self.grown[uid, "173"][1] + p["num_2"]
            if "ctaw04s03_01" in known and self.session.monsters.get(monster, 0) > 0:
                load["follows"] = 1
            load["aimed"] = 0 if not weak else load["aimed"] + 1 if self.same[1] > 1 else 1
            if (p := known.get("ctaw05s03_02")) and load["aimed"] >= p["num_0"]:
                self.until[uid, "ctaw05s03_02", monster] = now + SPOTTED
            if (p := known.get("ctaw01s02")) and self.left(uid) >= size / 2:
                load["pairs"] += 1
                load["energy"] += p["num_1"] * (load["pairs"] % p["num_0"] == 0)
            if "ctaw10s04" in known and weak and any(now - when < RAPID for when in self.precise):
                self.load(slot, 1)
            if p := known.get("311"):
                if load["armed"] and load["until"] > now:
                    load["armed"] -= weak
                else:
                    load["armed"], load["row"] = 0, load["row"] + 1 if weak else 0
                    if load["row"] >= p["num_0"]:
                        load["armed"], load["row"], load["until"] = int(p["num_2"]), 0, now + p["num_1"]
            if (p := known.get("209")) and load["focus"] >= size / 2:
                self.until[uid, "209"] = now + p["num_1"]
                load["focus"] = 0
            if "197" in known and sum(now - when < 3.0 for when in self.targets.values()) >= 3:
                self.until[uid, "197"] = now + 10.0
            if "344" in known:  # Target Lock
                self.gifts[uid, "344"] = known["344"]["num_0"] * min(LOCK, self.same[1]) / LOCK
            self.precise = [when for when in self.precise if now - when < known.get("130", {}).get("num_0", RAPID)] + [now] * weak
            self.session.exotics.struck(uid, known, load, monster, weak)
            if (p := known.get("130")) and len(self.precise) >= 3:  # Triple Tap
                self.precise = []
                self.load(slot, int(p["num_1"]), free=True)
            if (p := known.get("289")) and weak and random.random() < REBATE[0]:  # Bullseye Rebate
                self.load(slot, p["num_0"])
            ups.struck(slot, uid, known, load, monster, tier, weak, blast,
                       self.health(monster, getattr(enemy, "player", None)))
        self.session.arms.struck(slot, uid, known, load, monster, enemy, weak, blast, away, amount, first)
        self.session.mythics.struck(slot, uid, known, load, monster, enemy, tier, weak, blast, away, amount, first, size,
                                    self.health(monster, getattr(enemy, "player", None)))
        if known.keys() & {"286", "629"} and not self.heavy:
            self.stored[uid] = min(self.stored[uid] + 1, 5)
        if self.heavy and self.charged:
            if not self.landed:
                self.landed = True
                self.blows[uid] += 1
            for perk, seconds in (("331", "num_2"), ("e212", "num_1")):
                if p := known.get(perk):
                    self.until[uid, perk] = now + p[seconds] + known.get(f"{perk}resonance", {}).get("exDuration", 0.0)
        for perk in ("610", "384"):  # Misfortune's Confetti, Splash Zone
            if (p := known.get(perk)) and not blast:
                for other in self.session.nine.gifts.near(enemy.pos, RICOCHET, monster)[:1]:
                    self.session.nine.gifts.hurt(other, amount * p["num_0"] / (self.session.mythics.plain(uid, known, weak) if perk == "610" else 1))
        if (p := known.get("174")) and blast:  # Double Whammy
            self.session.nine.gifts.hurt(monster, amount * p["num_0"])

    def swing(self, charged):
        """A heavy blow with a sword. charged: with all of its energy."""
        self.charged, self.landed, self.power = charged, False, 0
        if charged:
            self.power = self.stored.pop(self.hand, 0)
        self.session.upgrades.swing(self.hand, charged)
        self.session.mythics.swing(self.hand, charged)

    def matches(self, monster):
        """Whether the enemy has a shield of the element of the weapon in his hands."""
        shield, uid = self.session.shields.on.get(monster), self.hand
        return bool(shield and shield.element is not None and shield.now > 0 and combat.table("WeaponData").get(
            self.session.weapons[uid]["weaponID"], {}).get("elementType") == shield.element)

    def bursting(self, how):
        """How much stronger the explosion of a shield of the same element is."""
        p = self.of(self.hand).get("ctaw10s01_02") if isinstance(how, str) else None
        return 1.0 + p["num_0"] if p else 1.0

    def cracked(self, monster, how, shinka=False, same=False):
        """The shield of an enemy is gone. how: as for killed; shinka: it was that of a Shinka for precise hits, of which ot108 says nothing; same:
        it was of the element of the hit."""
        if not isinstance(how, str) or not (known := self.of(self.hand)):
            return
        if (p := known.get("ot108")) and not shinka:
            self.load(self.session.slot, p["num_0"])
        if "ctaw05s03" in known:
            self.load(self.session.slot, 1.0, free=same)
        if p := known.get("e211"):
            self.open[monster] = time.monotonic() + p["num_0"], p["num_1"]
        self.session.arms.cracked(self.hand, known, monster, same)
        self.session.mythics.cracked(self.hand)

    def exposed(self, monster):
        """How much more everything hurts this enemy."""
        until, more = self.open.get(monster, (NEVER, 0.0))
        return 1.0 + more * (until > time.monotonic())

    def others(self, slot, share):
        """The weapons that are away get bullets, too."""
        for other in [other for other in self.session.ammo if other != slot]:
            self.load(other, share)

    def fighting(self, now):
        """For how many seconds he has been in a fight, 0 without one."""
        return now - self.fight if now - self.last < FIGHT else 0.0

    def calmer(self, p, now):
        """285: how often it counts. OURS: that it takes as long for each as for a fight to be over."""
        return min(int(p["num_3"]), 1 + int(self.fighting(now) / FIGHT)) if self.fighting(now) else 0

    def standing(self, now):
        """Whether he does not move."""
        return self.session.emanare.place is not None and now - self.session.emanare.since >= STANDS

    def fought(self, now):
        if now - self.last > FIGHT:
            self.fight = now
        self.last = now

    def killed(self, monster, enemy, weak, how):
        """how: the id of the weapon, or the number of the skill; None: something else."""
        now, hand, session = time.monotonic(), self.hand, self.session
        gun, near = isinstance(how, str), math.dist(session.position, enemy.pos)
        blow = isinstance(how, int) and session.abilities.place(how) == "activeSkill_3"
        tier = combat.table("BasePrefab/MonsterPrefab").get(enemy.prefab_id, {}).get("numericTier", 1)
        ups = session.upgrades
        ups.telling, ups.weak, ups.tier, ups.away = "kill", weak, tier, near
        for slot, ammo in list(session.ammo.items()):
            uid, known = ammo[0], self.of(ammo[0])
            mine, load, size = gun and uid == hand, self.loads[uid], self.size(uid)
            if not known:
                continue
            hit = now - self.marks.get(monster, {}).get(uid, NEVER) < 5.0
            for what, true in ((ANY_KILL, True), (KILL, mine), (PRECISE_KILL, mine and weak), (CLOSE_KILL, mine and near <= combat.NEAR),
                               (SAME_KILL, hit)):
                if true:
                    self.happened(what, uid)
            if "137" in known and blow and uid == self.hand:
                self.grow(uid, "137")
            if (p := known.get("129")) and blow and uid == self.hand:  # Grave Robber
                self.load(slot, p["num_0"])
            if (p := known.get("ot107")) and gun and not mine:  # Sequential Activation
                self.load(slot, p["num_0"])
            if gun:
                ups.killed(slot, uid, known, load, weak, tier, size, self.life(), mine)
            session.mythics.killed(slot, uid, known, load, monster, enemy, weak, tier, size, mine, how)
            if not mine:
                continue
            load["kills"] += 1
            load["shot kills"] += 1
            if (p := known.get("192")) and (allies := self.company(p["num_0"], anyone=True)):
                session.combat.heal((p.get("baseRatio", 0.0) + p.get("levelRatio", 0.0) * len(allies)) * session.combat.full["hp"])
            load["top kills"] += self.left(uid) >= size / 2
            load["precise kills"] += weak
            self.kills[uid] = [when for when in self.kills[uid] if now - when < 8.0] + [now]
            quick = sum(now - when < 3.0 for when in self.kills[uid])
            session.exotics.killed(slot, uid, known, load, weak, bool(load["shot lower"]))
            session.arms.killed(slot, uid, known, load, monster, enemy, weak, tier, quick)
            if (p := known.get("212")) and now - self.loaded.get(uid, NEVER) < 3.0:  # Quick Reflexes
                self.gifts[uid, "212"] = p["num_0"]
            if (p := known.get("306")) and weak:
                self.until[uid, "306"], load["memory"] = now + p["num_0"], int(p["num_1"])
            if "642" in known and weak:
                self.until[uid, "642"] = now + 6.0
            for perk, share in (("178", "num_0"), ("636", "num_0")):  # Subsistence, Sinful Karma
                if p := known.get(perk):
                    self.load(slot, p[share] * (2 if perk == "636" and known.keys() & {"217", "268"} else 1))
            if "268" in known and self.grown[uid, "268"][0] in (3, 5):
                self.load(slot, 1.0)
            if p := known.get("368"):
                self.load(slot, p["num_1" if weak else "num_0"])
                self.others(slot, p["num_1" if weak else "num_0"])
            if "ctaw06s02" in known or weak and known.keys() & {"ctaw08s05_01", "ctaw09s02"}:
                self.load(slot, 1.0)
            if (p := known.get("ctaw01s02")) and self.left(uid) >= size / 2:
                load["energy"] += p["num_2"]
            if "ctaw11s02" in known and quick + (tier > 2) >= 2:  # a strong one counts for two
                self.mend()
            if "e181" in known:
                self.mend()
                if weak:
                    self.load(slot, 1.0)
            if self.heavy and self.charged:
                if p := known.get("329"):
                    self.until[uid, "329"] = now + p["num_1"]
                if p := known.get("e212"):
                    self.until[uid, "e212 kill"] = now + p["num_1"]
            if (p := known.get("289")) and weak and random.random() < REBATE[1]:
                self.load(slot, p["num_1"])
            if (p := known.get("ot106")) and len(self.shield) > 1 and now - self.shield[0] < 10.0:  # Disturbance
                self.shield = self.shield[:1] + self.shield[2:] if len(self.shield) > 1 else []
                if blades.sword(session.weapons[uid]["weaponID"]):  # its energy instead
                    session.mythics.energy(p.get("num_1", 0.2))
                else:
                    self.load(slot, p["num_0"])
            if (p := known.get("ot102")) and near <= p["num_0"]:  # Yelnya Guards
                self.mend()
            if (p := known.get("614")) and self.life() < p["num_0"]:  # Defiant Blood
                self.until[uid, "614"] = now + p["num_2"]
                self.mend()
            if (p := known.get("200")) and quick >= 2:  # Unrelenting
                session.combat.heal(p["num_0"])
            if telesto.AGAIN in known:
                telesto.chain(session, session.weapons[uid], tuple(enemy.pos), known, monster)
            if (p := known.get("116")) and weak:  # Dragonfly
                shot = combat.weapon(how)[1].get("maxHitDamageMonster", 25.0) * combat.better(session.weapons[uid])
                session.nine.gifts.blast(tuple(enemy.pos), p["num_0"], shot * p["num_1"], monster)
            if (p := known.get("193")) and load["shots"] <= 3:
                shot = combat.weapon(how)[1].get("maxHitDamageMonster", 25.0) * combat.better(session.weapons[uid])
                session.nine.gifts.blast(tuple(enemy.pos), 4.0, shot * p["num_1"], monster)
        ups.gone(monster)
        session.exotics.gone(monster, tuple(enemy.pos))
        session.arms.gone(monster)
        session.mythics.gone(monster)
        self.marks.pop(monster, None)
        self.targets.pop(monster, None)
        self.open.pop(monster, None)

    def mend(self):
        """His health comes back at once."""
        self.session.combat.hurt = NEVER

    def load(self, slot, number, free=False):
        """Bullets come into the magazine by themselves: a share of it, or so many. free: not from the reserve."""
        ammo = self.session.ammo[slot]
        size = self.size(ammo[0])
        number = min(max(1, round(size * number)) if isinstance(number, float) else number, max(0, size - ammo[2]), 999 if free else ammo[3])
        if number > 0:
            ammo[2] += number
            ammo[3] -= 0 if free else number
            self.session.show_ammo(slot, reloaded=True)

    def overfill(self, slot, share, most):
        """A share of the magazine more from the reserve, also above its size, up to so many magazines."""
        ammo = self.session.ammo[slot]
        size = self.size(ammo[0])
        number = min(max(1, round(size * share)), round(size * most) - ammo[2], ammo[3])
        if number > 0:
            ammo[2:] = ammo[2] + number, ammo[3] - number
            self.session.show_ammo(slot, reloaded=True)

    def reloaded(self, slot):
        """He has reloaded, or something has done it for him. Returns how many bullets more than usual are in it."""
        now, uid = time.monotonic(), self.session.ammo[slot][0]
        known, load, size = self.of(uid), self.loads[uid], self.size(uid)
        for key in [key for key in self.gifts if key[0] == uid]:
            del self.gifts[key]
        for perk in known.keys() & GROWS.keys():
            if GROWS[perk][3] == RELOAD:
                self.grown.pop((uid, perk), None)
        recent = sum(now - when < 8.0 for when in self.kills[uid])
        if (p := known.get("103")) and load["kills"]:
            self.until[uid, "103"] = now + p["num_1"]
        if (p := known.get("207")) and load["kills"]:
            self.until[uid, "207"] = now + p["num_2"]
        if (p := known.get("134")) and recent:
            self.until[uid, "134"] = now + p["num_1"]
        if p := known.get("627"):  # Ensured Yields
            self.gifts[uid, "627"] = p["num_0"] if load["kills"] else p["num_1"] * min(1.0, load["hits"] / size)
        if p := known.get("307"):  # Incline Relay
            self.gifts[uid, "307"] = p["num_0"] * min(p["num_1"], load["precise kills"])
        if (p := known.get("195")) and self.kills[uid] and now - self.kills[uid][-1] < p["num_0"]:
            self.others(slot, 1.0)
        more = self.session.upgrades.reloaded(uid, known, load)
        if p := known.get("183"):  # Ambitious Assassin
            more += p["num_0"] * min(p["num_1"], recent)
        if p := known.get("199"):  # Clown Cartridge
            more += random.uniform(p["num_0"], p["num_1"])
        more += self.session.mythics.reloaded(slot, uid, known, load)
        kept = self.session.exotics.reloaded(slot, uid, known, load, 1 - min(1.0, self.left(uid) / size))
        kept |= self.session.arms.reloaded(slot, uid, known, load, 1 - min(1.0, self.left(uid) / size))
        self.loads[uid] = collections.Counter({"reloaded kills": recent, **kept})
        self.loaded[uid] = now
        return round(size * more)

    def swap(self, slot):
        """He takes another weapon into his hands."""
        now, uid = time.monotonic(), self.session.ammo.get(slot, [None])[0]
        for one, known in self.all:
            if one != uid:
                if one not in self.stowed:
                    self.stowed[one], self.counts[one] = now, (self.shots, self.many, self.before)
                if "165" in known:
                    self.grown.pop((one, "165"), None)
                self.loads[one]["focus"] = 0
        self.session.upgrades.swap(slot, uid, now)
        self.session.exotics.swap(slot, uid)
        self.session.mythics.swap(slot, uid, now)
        if (p := self.of(uid).get("121")) and now - self.stowed.get(uid, now) >= p["num_0"]:  # Auto-Loading Holster
            self.load(slot, 1.0)
        if self.stowed.pop(uid, None) is not None:
            self.drawn, self.eager = now, 0.0
            self.shots, self.many, self.before = self.counts.pop(uid, (0, 1, 0))  # those of the other one are not its own
            self.same, self.precise = [None, 0], []  # hits in a row are those of one weapon

    def hurt(self, share):
        """An enemy has hurt him. share: of all that he has."""
        now, before = time.monotonic(), self.life()
        self.fought(now)
        self.calm = now
        self.wounds = [one for one in self.wounds if now - one[0] < LARGE[1]] + [(now, share)]
        if sum(part for _, part in self.wounds) >= LARGE[0]:
            self.happened(HURT)
        self.session.mythics.hurt()
        for slot, ammo in list(self.session.ammo.items()):
            p = self.of(ammo[0]).get("132")  # Pulse Monitor
            if p and before < p["num_0"] and now > self.until.get((ammo[0], "132"), NEVER):
                self.until[ammo[0], "132"] = now + 10.0
                self.load(slot, 1.0)

    def broken(self):
        """His shield is gone."""
        most = int(self.of(self.hand).get("ot106", {}).get("num_2", 0))
        self.shield = [time.monotonic()] * (most + 1) if most else []

    def mended(self):
        """His health has begun to come back."""
        self.happened(MENDED)

    def picked(self, slot):
        """He has found ammunition for a weapon."""
        ammo = self.session.ammo[slot]
        known, size = self.of(ammo[0]), self.size(ammo[0])
        if known.keys() & {"e158", "aw01s01"} or "297" in known and ammo[0] == self.hand and ammo[2] <= size / 2:  # one of an exotic weapon; Low-ammo Phobia
            self.load(slot, 1.0)
        self.session.mythics.picked(slot)
        if (p := known.get("117")) and ammo[3]:  # Overflow
            more = min(ammo[3], max(0, round(size * (1.0 + p["num_0"])) - ammo[2]))
            ammo[2:] = ammo[2] + more, ammo[3] - more
            self.session.show_ammo(slot, reloaded=True)

    def died(self):
        self.session.exotics.died()
        for key in [key for key, _ in self.grown.items() if GROWS[key[1]][3] == LIFE]:
            del self.grown[key]
