"""Crota's End, the raid (dungeons 200601 to 200604, 200605 to 200608 are the harder form): the Abyss, the Bridge, Ir Yut on hard and Crota.
docs/crota.md has more. The Abyss, from the client: the way along the 16 lanterns, the respawn points, the groups (each has the number of its lantern in its name) and how many of
each kind there are. The general plan left out most of the Thralls, because it did not know where they belong.
Ours: how many Thralls come at which lantern, which five lanterns require the Chalice, and that the bridge at the end is there when
everybody is dead. In the game that takes the Chalice of Light, which players hand to each other, and the darkness slows them down."""
import collections
import functools
import math
import random
import re
import time

import combat
import crew
import lines
import missions
import oversoul
import prologue
import shields
import strikes

ABYSS, CROTA = (200601, 200605), (200604, 200608)  # normal, harder
CROSSING, SONGS = (200602, 200606), (200603, 200607)
WIZARD, PHANTOM = "CE_Hive_Wizard_Default_Boss", "Wizard_Hive_Incarnation"
# The podium, and what one sees while it is locked and when it no longer is
PODIUM = {"place": "Hive光能领奖台{}", "closed": "领奖台封闭特效{}", "open": "领奖台解除特效{}"}
# The last plate: its podium, what shows the percentage, its button and what one sees when it is on
THRONE = {"place": "Hive光能领奖台16", "slate": "Hive石板占领点-结尾", "button": "桥塞启迪交互-结尾", "on": "桥占领激活特效-结尾"}
STOPPERS = re.compile("Knight|_Shinka_")  # of the last fight: who stops the bridge. Ours
SUBMIT, BUILDS = 203, 40.0  # InteractData, "Submit Enlightenment" (Interact_Save_Enlightened); seconds until the last bridge is there, ours
# MessageData: "The Podium has been locked. Defeat the combatants to unlock it.", "A Podium of Light has been activated, temporarily dispelling the Darkness."
LOCKED, LIGHTS = "gt02076", "gt02075"
SECRET = "模型门", "隐藏宝箱"  # the door and the hidden chest behind it
HIDDEN_CHEST = 196  # InteractData: the Triumphs 17029 and 17030 wait for this one
EXPLORE = "TID_ETS_Raid_Crota_2_NOD.EmnH8QRSV5KQAdraXzzhFf"  # "Explore to receive an additional reward."
ON_PLATE, WAKES = 2.0, 30.0  # metres from a side of the door at the back of the Bridge; to a Shrieker, for who is behind its wall. Ours
DOOR_SHUT, DOOR_OPENS, AT_DOOR = 48, 80, 6.0  # Status_state (UConst.SceneEntityStatus: INTERACTABLE, Openning); metres, ours
PUT, BESIDE_IT = 201, 3.0  # InteractData, "Place Chalice" (Interact_Save_Chalice); metres from the podium to the Chalice, ours
# The lanterns where the Chalice is put down; ours. The script has podiums at eleven of them, and no champion at 1 and at 16: that one is beside the last plate
STOPS = 1, 4, 8, 12, 14
CHAMPION = re.compile(r"_Shinka_(ROF|AOE)")  # Rapid-Fire, Spread. Normal: one at each stop from the second on (docs/crota.md)
LANTERN, GROUP = re.compile(r"Hive光能灯笼(\d+)$"), re.compile(r"刷怪笼(\d+)-\d|刷怪笼-(?:勇士|锁台怪)(\d+)")
THRALL = re.compile("Thrall_Default")
DEEP = -500.0  # metres: the abyss is below that
NEAR = 12.0  # metres
BOSS, SOUL, HALF = "CE_Hive_Knight_Cleaver_Boss", "CE_Hive_Default_Oversoul_Boss", 0.5
DARK, LIT = 8192, 12288  # Status_state: CHARGING and CHARGE_END, HiveLamp.RefreshStateMaterial
# His shield and the swords. From the client: the sword's form (SkillLiteTransformData 10040, the weapon o1040), its light and its heavy blow
# (SkillInfo 2100 and 2101), where swords lie, and how large the shield is (initMaxShieldRatio of CE_Crota). Ours: all of the next five lines
BLOWS = {2100: 1.0, 2101: 2.0}  # how much a blow counts for everybody else
# From videos of the live game (docs/crota.md): the clash begins when one walks up to him with the sword; when it is won he kneels, and the
# shield loses what the sword takes; that takes two swords
HOLDS = 2.0  # swords that the shield takes
CLOSE, PAUSE = 6.0, 5.0  # metres; seconds after a clash that was not won, until there can be another
PLACE = 2102  # SkillInfo: the clash is a skill of the player, which the server starts. It opens the screen with the button
FREE = 17.5  # seconds from the start of a clash until there can be another one: so long the client keeps its screen, also when it is won at once
SPENT = 2.5  # seconds after he has won until the sword is used up, and its part of the shield is gone. In the live game he cuts it himself while Crota
# kneels, but after a clash the client starts no blow of the sword any more (docs/crota.md)
CLASH = 20.0  # seconds after which a clash that nobody has ended is over: the client opens its screen after 1.5 and closes it 15 later
CUTS = 1.0  # of the health of a common soldier: what a blow costs everybody else, and him without his shield
FORM, TAKE, RELIC = "10040", 204, "CrotaSwordRelic"  # TAKE: InteractData, Interact_Get_Sword of HiveCrotaMiscEnum (UConst.py), held for a second
LIGHT = 2790  # Enlightened (CrotasEndBuff, UConst.py): without it the client shows no button at a sword
# The Chalice of Light. Its buffs and its button are from the client. Ours: how fast its light grows, and that one player alone needs nobody to
# take it from him: when it is full he is Enlightened, and it is back at its place
CUP, GROWS, ENGULFED = "HiveChaliceOfLight", 2772, 2795  # its Type; the light in his hands, by stacks; "Engulfed in Light", for a full one
FULL, BEAT, LIFT = 10, 1.5, 200  # stacks (leviathan.buff tells the client that there are 10); seconds for each; InteractData, Interact_Get_Chalice
PASS_RANGE, PASS_TIME = 3.0, 5.0  # metres and seconds for a teammate to take a full Chalice
INSIDE, BEARER = "克洛塔邪魔族刀剑测试内场", "CE_Hive_Knight_Cleaver_Head"
BRIDGE = {"Status_state": 2, "enterActiveTime": 1.0, "leaveActiveTime": 0.0, "beginChangeProgress": 0.0, "maxChangeTime": 3.0}  # it has long been there

# The way down, from the level script: who stands on the plate lets the first bridge grow, and at its end a pad throws him into the shaft
NOW, GONE = "now", -1  # courses.Acts.set puts the time there; it is not there any more (courses.GONE)
GROWING = {**BRIDGE, "enterActiveTime": NOW}
# The way behind the portal in Crota's hall, from the level script. OUTER: the portal; DOOR, SPAN: the three doors and the bridges to them; SERF: the Thralls
# that float around him at the end. RUNES: HiveRuneIndexMap. Ours: the metres, and what the last two lines say
OUTER, DOOR, SPAN, SERF = "外场传送门", re.compile(r"内场传送门(\d)$"), re.compile(r"Hive组合超灵桥(\d)$"), re.compile(r"奴仆\d?$")
OPENED, RUNES, DOORWAY, FALL = {"Status_state": 2}, range(1, 9), 2.5, 20.0
EATS, MEAL = 30.0, 0.05  # seconds after which he eats a Thrall that still floats there, and how much of his health that gives him
PLATE, FIRST, LAUNCH, STAND = "Hive石板占领点", "Hive组合超灵桥-教学", "抛物线弹射板", 20.0  # STAND: seconds on the plate; ours


def name(thing):
    return (thing.get("Edit") or {}).get("editName") or ""


def number(label):
    """The lantern that a group belongs to, 16 for those of the last fight."""
    found = GROUP.match(label)
    return int(found[1] or found[2]) if found else 16


def story(plan, things):
    """The course of a part of the raid (missions.plan)."""
    dungeon = next(one for one in (*ABYSS, *CROSSING, *CROTA) if missions.script(one) is things)  # it is read only once
    if dungeon in CROSSING:
        return crossing(plan, things)
    return abyss(plan, things, dungeon) if dungeon in ABYSS else crota(plan, things)


def ir_yut(plan, things=()):
    """The two shades come in Ir Yut's fight. The list of the harder form has them before it, that of the normal form leaves them out, though they come there as
    well (docs/crota.md). In a live run they came at about half health."""
    pair = [enemy for step in plan for enemy in step.get("enemies", ()) if enemy[0] == PHANTOM] or [
        (PHANTOM, tuple(missions.place(things[key])), missions.turn(things, things[key])) for key in things if things[key].get("PrefabID") == PHANTOM]
    boss = next((step for step in plan if step.get("enemies") and step["enemies"][0][0] == WIZARD), None)
    if len(pair) != 2 or boss is None:
        return plan
    steps = []
    for step in plan:
        if "enemies" in step:
            group = [enemy for enemy in step["enemies"] if enemy[0] != PHANTOM]
            if not group:
                continue
            if step is boss:
                step = {**step, "wards": [(HALF, pair, None)], "ir_yut": True}
            step = {**step, "enemies": group}
        steps.append(step)
    return steps


def spot_of(things, label):
    return next(tuple(missions.place(thing)) for thing in things.values() if name(thing) == label)


def crota(plan, things):
    """Outside first: his guards, then Crota himself, with the Oversoul while he can be hurt (oversoul.py). Then the inner arena, where he stands
    once more: the chest is there. The general plan had him last, but outside."""
    fights = [step for step in plan if "enemies" in step]
    boss = next(step for step in fights if step["enemies"][0][0] == BOSS)
    soul = next(step for step in fights if step["enemies"][0][0] == SOUL)
    outside = [step for step in fights if step["enemies"][0][1][1] < DEEP and step not in (boss, soul)]
    inside = [step for step in fights if step["enemies"][0][1][1] > DEEP]
    stand, home = spot_of(things, "克洛塔"), spot_of(things, "外场复活点")
    back = home, math.atan2(stand[0] - home[0], stand[2] - home[2])
    steps = []
    for step in outside:
        spot = step["enemies"][0][1]
        steps += [{"go": missions.GO, "at": spot, "range": NEAR, "back": back, "floor": spot[1] - 60}, step]
    steps += [{"go": missions.GO, "at": stand, "range": NEAR, "back": back, "floor": stand[1] - 60},
              {**boss, "until": oversoul.FLEES, "swords": next(key for key, thing in things.items() if name(thing) == INSIDE)}]
    points = {name(thing): tuple(missions.place(thing)) for thing in things.values() if re.match(r"内场复活点\d", name(thing))}
    spot, arena = points[max(points)], spot_of(things, "负剑者")  # the last one: on the way there, three of them have no ground
    back = spot, math.atan2(arena[0] - spot[0], arena[2] - spot[2])
    steps.append({"go": missions.GO, "at": spot, "range": NEAR, "back": back, "floor": spot[1] - 60, "take": back})
    last = {**boss, "starts": oversoul.FLEES, "enemies": [(BOSS, arena, 180.0), *boss["enemies"][1:]]}
    # those who are inside come each time that he fetches a sword (Portal); the four Thralls belong to the end
    crew = [enemy for step in inside for enemy in step["enemies"] if not THRALL.search(enemy[0])]
    next(step for step in steps if "swords" in step)["beyond"] = {"to": back, "crew": sorted(crew, key=lambda enemy: enemy[0] == BEARER), "soul": soul["enemies"][0]}
    last["eats"] = [(thing["PrefabID"], tuple(missions.place(thing)), missions.turn(things, thing)) for thing in things.values() if SERF.match(name(thing))]
    return [*steps, last]


WARNING = "A Knight is at a totem! Kill him."  # ours: the host sees nothing of the client's own warning (docs/crota.md)
TOTEM, ANNIHILATOR, GATEKEEPER = "HiveAnnihilationTotems", "CE_Hive_Knight_Cleaver_Totem_Elite", BEARER + "_WithShield"
SPREAD = "Common_Hive_Wizard_Default_Shinka_AOE"
BESIDE, LONGEST = 3.0, 1800.0  # metres from a totem where its Knight stands; seconds, then it goes on without the swords: nobody is stuck


class Totems:
    """The Annihilation Totems of the Bridge. A Knight walks to the nearest one. When he is there its clock runs, and at its end the team dies, unless
    somebody kills him before. The clock at the totem is the client's own (HiveAnnihilationTotems), the line on the left is ours."""
    def __init__(self, acts, keys):
        self.acts, self.session, self.since = acts, acts.session, {}
        self.line = self.warned = None  # the line on the left, and the totem that it is about, with the time since when
        things = missions.script(self.session.dungeon)
        self.places = {key: (tuple(missions.place(things[key])), things[key]["Property"]["countdown"]) for key in keys}
        for key in keys:
            acts.set(key, {})
        self.tick()

    def tick(self):
        now, session, there = time.monotonic(), self.session, {}
        for knight in session.enemies.alive():
            if knight.prefab_id != ANNIHILATOR or knight.arrival or knight.wait == math.inf:  # a client that does not have him yet would let him run (enemies.ready)
                continue
            key = min(self.places, key=lambda key: math.dist(self.places[key][0], knight.pos))
            (x, y, z), _ = self.places[key]
            away = math.hypot(x - knight.pos[0], z - knight.pos[2])
            if away <= BESIDE + 0.5:
                there.setdefault(key, []).append(knight)
                knight.stands = True  # he does not go away from it to fight
            elif not knight.post:
                part = (away - BESIDE) / away
                spot = [a + (b - a) * part for a, b in zip(knight.pos, (x, y, z))]
                session.enemies.walk(knight, session.enemies.ground.way(knight.pos, spot) or [spot])
                knight.post = spot
        for key, (_, seconds) in self.places.items():
            if key not in there:
                self.still(key)
            elif key not in self.since:
                self.since[key] = now
                self.acts.set(key, {"Status_state": 2, "enterTimestamp": NOW, "leaveTimestamp": 0.0, "leftTime": seconds})
            elif now - self.since[key] >= seconds:
                for one in self.places:
                    self.still(one)
                for knight in there[key]:  # else he would do it again while they come back
                    session.damage(knight.eid, {}, 1e9)
                session.crew.wipe()
                break
        self.warn(now)
        session.later(0.25, session.step, self.tick)

    def warn(self, now):
        """Everybody is told of the totem that kills first, also the host, whose client does not. The line of the host is for all (crew.PROPS)."""
        first = min(self.since.items(), key=lambda one: one[1] + self.places[one[0]][1], default=None)
        if first == self.warned:
            return
        self.hush()
        self.warned = first
        if first:
            key, since = first
            self.line = f"totem{key}{since:.2f}"  # a new one each time: the client keeps the text and the clock of a node
            strikes.objective(self.session, self.line, "Annihilator Totem", WARNING, 0, 1, False, seconds=since + self.places[key][1] - now)
        elif hasattr(self.acts.duel, "again"):
            self.acts.duel.again()
        else:
            self.session.tell_again()

    def hush(self):
        if self.line:
            self.session.set_attr(self.session.avatar_id, ["Task_taskUIControlNodes", self.line], None)
        self.line = None

    def still(self, key):
        """Nobody is at this one any more."""
        if self.since.pop(key, None) is not None:
            self.acts.set(key, {"Status_state": 0, "leaveTimestamp": NOW})

    def clear(self):
        self.hush()
        for key in self.places:
            self.acts.set(key, GONE)


def crossing(plan, things):
    """The Bridge. SpaceData starts over a kilometre below the plate. On hard the general course visits the far bank first."""
    def one(kind):
        return next(key for key, thing in things.items() if thing["Type"] == kind)

    def spots(pattern):
        """Where those of a group come. The two scripts call them differently."""
        found = sorted((name(thing), tuple(missions.place(thing))) for thing in things.values() if re.fullmatch(pattern, name(thing)))
        return list(dict.fromkeys(spot for _, spot in found))

    plate, bridge = one("HiveSlateOccupyPoint"), one("HiveGroupBridge")
    home = tuple(missions.place(things[plate]))
    far = min((tuple(missions.place(thing)) for thing in things.values() if thing["Type"] == "ProcessRebornPoint"),
              key=lambda spot: math.dist(home, spot))
    yaw = math.atan2(far[0] - home[0], far[2] - home[2])
    banks, secret = {home: [], far: []}, []
    cages = spots(r"刷怪笼-(奴仆|骑士)[12]-\d|尖啸者[12]")  # on the way to the hidden chest. Live the encounter is over before it
    # Two of the four Spread champions wait over there, before the last Gatekeepers (https://www.youtube.com/watch?v=5_eodwoVrUU 7:31). The script has places
    # for them on both sides, and the general plan puts all of them on this one
    posts = spots("刷怪笼-对面[左右]勇士2")
    for index, fight in enumerate(plan):
        if "enemies" in fight:
            those = [enemy for enemy in fight["enemies"] if enemy[0] not in (BEARER, GATEKEEPER)]  # they come with the swords
            here = [enemy for enemy in those if enemy[0] == SPREAD]
            those = [enemy for enemy in those if enemy not in here[len(here) // 2:]]
            secret += [enemy for enemy in those if min(math.dist(enemy[1], cage) for cage in cages) < BESIDE]
            those = [enemy for enemy in those if enemy not in secret]
            way = plan[index - 1]
            bank = min(banks, key=lambda pos: math.dist(pos, way["at"]))
            if those:
                banks[bank].append(({**way, "floor": min(bank[1], way["at"][1]) - missions.FALL}, {**fight, "enemies": those}))

    def fights(bank):
        """Go from the bridge toward the back of the bank. Keep the waves at each place in order."""
        for way, fight in sorted(banks[bank], key=lambda pair: math.dist(bank, pair[0]["at"])):
            yield way
            yield fight

    look = math.degrees(yaw)
    import swordsigns
    relics = sorted((key for key, thing in things.items() if thing.get("PrefabID") == RELIC and re.fullmatch(r"邪魔族刀剑\d", name(thing))),
                    key=lambda key: name(things[key]))
    cup = next(key for key, thing in things.items() if thing["Type"] == CUP and name(thing) == "圣杯")
    bearers = spots(r"刷怪笼-负剑者-.|负剑者\d-\d")
    # The harder script says nothing of the Knights for the totems: there they come where the bearers come, on the left and on the right
    sides = spots("刷怪笼-己岸献祭骑士.") or [min(bearers, key=lambda spot: spot[2]), max(bearers, key=lambda spot: spot[2])]
    stand = things[plate]["Property"]
    swords = {
        "plate": {"bridge": bridge, "spots": [home, tuple(stand["moreUnitPosList"][0]["Property"]["pos"])], "range": stand["effectRadius"]},
        "cup": cup, "relics": relics, "far": far, "bearers": [(BEARER, spot, look) for spot in bearers], "knights": [(ANNIHILATOR, spot, look) for spot in sides],
        "guards": [(GATEKEEPER, spot, look + 180) for spot in spots("刷怪笼-守门人-[左右]")],
        "stands": sorted((key for key, thing in things.items() if re.fullmatch(r"存储交互物\d", name(thing))), key=lambda key: name(things[key])), **swordsigns.found(things)}
    last = {"relics": relics, "guards": [(GATEKEEPER, spot, look + 180) for spot in spots("刷怪笼-守门人-终波[左右]")],
            "cup": cup, "spot": next(tuple(missions.place(thing)) for thing in things.values() if name(thing) == "圣杯底座-对岸")}
    floor = home[1] - missions.FALL
    start = {"go": missions.GO, "at": home, "range": NEAR, "back": (home, yaw), "floor": floor}
    steps = [
        start, *fights(home), dict(start),
        {"hold": 10 * STAND, "text": missions.GO, "at": home, "waves": [], "lines": (), "unmarked": True, "zone": (plate, STAND)},
        {"hold": LONGEST, "text": "Kill the sword bearers. With the Chalice's light, carry each sword across and kill its Gatekeeper.", "at": home,
         "waves": [], "sets": [(bridge, GROWING)], "crossing": swords, "sword_crossing": True, "back": (home, yaw), "floor": floor},
        {"go": missions.GO, "at": last["spot"], "range": NEAR, "back": (far, yaw), "floor": far[1] - missions.FALL},
        *fights(far),
        {"go": missions.GO, "at": last["spot"], "range": NEAR, "back": (far, yaw), "floor": far[1] - missions.FALL},
        {"fight": missions.FIGHT, "enemies": [(SPREAD, spot, look + 180) for spot in posts]},
        {"hold": LONGEST, "text": "Touch the Chalice, take the swords and defeat the last Gatekeepers.", "at": last["spot"],
         "waves": [], "gatekeepers": last, "back": (far, yaw), "floor": far[1] - missions.FALL, "passage": passage(secret, things)}]
    totems = [key for key, thing in things.items() if thing["Type"] == TOTEM]
    return [{**step, "totems": totems} for step in steps]


def champions(who, stops, groups):
    """{lantern: the champion of its podium}. The guide to the normal mode: none at the first, then two Rapid-Fire, then two Spread.
    Each has a place near his podium (刷怪笼-勇士). The harder form has Knights there."""
    places = [groups[f"刷怪笼-勇士{n}"] for n in stops[1:] if f"刷怪笼-勇士{n}" in groups]
    found = sorted((enemy for group in who.values() for enemy in group if CHAMPION.search(enemy[0])), key=lambda enemy: "_AOE" in enemy[0])
    if len(places) != len(found):
        return {}
    for group in who.values():
        group[:] = [enemy for enemy in group if not CHAMPION.search(enemy[0])]
    return {n: (enemy[0], spot, look) for n, enemy, (spot, look) in zip(stops[1:], found, places)}


def throne(fight, things, cup, bridge, back):
    """The last plate. Part of the last fight comes when the bridge begins to grow, and those who stop it halfway: the Knights, and on hard the champions, too."""
    found = {what: next((key for key, thing in things.items() if name(thing) == label), None) for what, label in THRONE.items()}
    spot = tuple(missions.place(things[found["slate"]]))
    stop = [enemy for enemy in fight["enemies"] if STOPPERS.search(enemy[0])]
    rest = [enemy for enemy in fight["enemies"] if not STOPPERS.search(enemy[0])]
    fight["enemies"] = rest[::2]
    return {"hold": 900, "text": "Consume Enlightenment to activate the stone plate.", "at": spot, "waves": [], "lamp": spot,
            "podium": {"place": found.pop("place")}, "throne": {**found, "cup": cup, "bridge": bridge, "begin": rest[1::2], "stop": stop}, "back": (back, math.pi / 2), "floor": spot[1] - 40}


def abyss(plan, things, dungeon):
    lanterns = {int(found[1]): (key, tuple(missions.place(thing))) for key, thing in things.items() if (found := LANTERN.match(name(thing)))}
    points = {missions.number(r"阶段复活点(\d+)", name(thing)): tuple(missions.place(thing)) for thing in things.values()
              if thing["Type"] == "ProcessRebornPoint"}
    groups = {key: (name(thing), tuple(missions.place(thing))) for key, thing in things.items() if thing["Type"] == "BatchSpawn"
              and missions.place(thing)[1] < DEEP}
    fight = next(step for step in plan if "enemies" in step)
    below = next(at for at, step in enumerate(plan) if "at" in step and step["at"][1] < DEEP)
    who = {n: [] for n in lanterns}
    for enemy in (enemy for step in plan[below:] for enemy in step.get("enemies", ())):
        if not THRALL.search(enemy[0]):
            who[number(min(groups.values(), key=lambda group: math.dist(group[1], enemy[1]))[0])].append(enemy)
    there = collections.Counter(enemy[0] for step in plan[:below] for enemy in step.get("enemies", ()))
    left = [kind for kind, count in sorted(missions.listed(dungeon).items()) if THRALL.search(kind) for _ in range(count - there[kind])]
    hordes = sorted((number(label), label, spot, key) for key, (label, spot) in groups.items() if re.match(r"刷怪笼\d+-\d", label))
    for place, (n, _, spot, key) in enumerate(hordes):
        who[n] += missions.stand(left[place::len(hordes)], spot, missions.turn(things, things[key]))
    plate, first, launch = (next((key, tuple(missions.place(thing))) for key, thing in things.items() if name(thing) == label) for label in (PLATE, FIRST, LAUNCH))
    top = {"back": (plate[1], math.atan2(first[1][0] - plate[1][0], first[1][2] - plate[1][2])), "floor": plate[1][1] - 40}
    steps, back = [*plan[:below], {"go": missions.GO, "at": plate[1], "range": NEAR, **top},
                   {"hold": 10 * STAND, "text": missions.GO, "at": plate[1], "waves": [], "lines": (), "unmarked": True, "zone": (plate[0], STAND)},
                   {"go": missions.GO, "at": launch[1], "range": 5.0, "sets": [(first[0], GROWING)], **top}], None
    cup = next(key for key, thing in things.items() if thing["Type"] == CUP and missions.place(thing)[1] < DEEP)
    altars = {name(thing): tuple(missions.place(thing)) for thing in things.values() if thing["Type"] == "HiveLightAltar"}
    guardian = next((thing.get("PrefabID") for thing in things.values() if name(thing) == "圣杯守护者"), None)
    runes = collections.defaultdict(list)
    for key, thing in things.items():
        if thing["Type"] == "HiveRuneDestructible" and (match := re.fullmatch(r"Hive符文可破坏物(\d+)-\d+", name(thing))):
            runes[int(match[1])].append(key)
    locks = champions(who, STOPS, {label: (spot, missions.turn(things, things[key])) for key, (label, spot) in groups.items()})
    secret = tuple(next(key for key, thing in things.items() if name(thing) == label) for label in SECRET)
    for n, (key, spot) in sorted(lanterns.items()):
        back = points.get(n) or back
        way = {"go": missions.GO, "at": spot, "range": NEAR, "back": (back, math.atan2(spot[0] - back[0], spot[2] - back[2])), "floor": spot[1] - 40,
               "secret": secret}
        if n == 1:  # he would fall for a kilometre
            steps.append({**way, "at": back, "take": way["back"], "sets": [(other, DARK) for other, _ in lanterns.values()]})
        if n in STOPS:
            count = STOPS.index(n) + 1
            text = ("Charge the Chalice and shoot the marked runes" if runes[n] else
                    "Defeat the champion, let the Chalice fill and place it on the podium" if n in locks else "Let the Chalice fill and place it on the podium")
            steps.append({"hold": 240, "text": f"{text} ({count}/5).",
                          "at": altars[f"Hive光能领奖台{n}"], "waves": [], "altar": (cup, count), "runes": runes[n], "champion": locks.get(n),
                          "podium": {what: key for key, thing in things.items() for what, label in PODIUM.items() if name(thing) == label.format(n)},
                          "lamp": spot, "back": way["back"], "floor": way["floor"]})
            if guardian and runes[n]:
                for key, (label, position) in groups.items():
                    if label == f"刷怪笼-锁台怪{n}":
                        steps[-1]["guardian"] = guardian, position, missions.turn(things, things[key])
                        steps[-1]["text"] = f"Charge the Chalice, shoot the marked runes and defeat the Knight ({count}/5)."
                        break
            way.update(go="Bring the Light to the lantern.", range=5.0, lantern=count)
        if n > 1:
            way["darkness"] = True
        steps += [way, {**fight, "enemies": who[n], "sets": [(key, LIT)]}]
    bridge, door = (next((key, tuple(missions.place(thing))) for key, thing in things.items() if name(thing) == label)
                    for label in ("Hive组合超灵桥-结尾", "Hive克洛塔第一关关底大门"))
    steps.append(throne(steps[-1], things, cup, bridge[0], back))
    steps[-1]["sets"] = [(door[0], {"Status_state": 1})]
    return [*steps, {"go": "Cross the bridge to the exit.", "at": (door[1][0] - NEAR, *door[1][1:]), "range": 5.0,
                     "floor": door[1][1] - 40, "back": (points[20], math.pi / 2), "sets": [(bridge[0], BRIDGE), (door[0], OPENED)]}]


def feat(dungeon, done, lamps):
    """The Triumph that a whole team gets at the end of an encounter, or None. done: what each has done (Strikes.feats). The client's words: "light all
    the lanterns, with all members of the fireteam lighting at least 2 lanterns each", "one teammate defeat all Swordbearers", "all members of the
    fireteam defeat at least 1 Shield Singer each". Ours: six players light one each, since a lantern counts for two players and there are five."""
    if dungeon in ABYSS and lamps >= len(STOPS) and min(one["lanterns"] for one in done) >= min(2, 2 * len(STOPS) // len(done)):
        return "crotaLightLamp"
    if dungeon in CROSSING and 0 < sum(one["bearers"] for one in done) == max(one["bearers"] for one in done):
        return "crotaKillSwordman"
    if dungeon in SONGS and min(one["singers"] for one in done) > 0:
        return "crotaKillWizard"
    return None


class Chest:
    """A hidden chest. Everybody opens it for himself. There is nothing in it, but it finishes a Triumph, and that gives an emote."""
    def __init__(self, acts, chest):
        self.spot, self.found = tuple(missions.place(missions.script(acts.session.dungeon)[chest])), []
        self.eid = acts.set(chest, {"Status_state": strikes.CLOSED, "BornStatus_bornState": 2, **strikes.usable(HIDDEN_CHEST, 0, None)})

    def use(self, eid, who):
        if eid != self.eid or who in self.found or who.combat.dead or not who.position or math.dist(who.position, self.spot) > AT_DOOR:
            return eid == self.eid
        self.found.append(who)
        with who.crew.only():
            who.set_props(eid, {"Status_state": strikes.OPENED})
        who.triumphs.happened("ActiveInteract", interactID=HIDDEN_CHEST, spaceno=who.spaceno)
        return True


class Secret:
    """The hidden chest of the Abyss, behind a door at the sixth lantern (https://www.youtube.com/watch?v=5_eodwoVrUU 1:42). Ours: the door opens when
    somebody comes near."""
    def __init__(self, acts, door, chest):
        self.acts, self.session, self.door, self.open = acts, acts.session, door, False
        self.at_door = tuple(missions.place(missions.script(self.session.dungeon)[door]))
        acts.set(door, {"Status_state": DOOR_SHUT})
        self.chest = Chest(acts, chest)

    def watch(self):
        """Timers belong to one step, so each step begins it anew."""
        if self.open:
            return
        if any(who.position and math.dist(who.position, self.at_door) < AT_DOOR for who in self.session.crew.standing()):
            self.open = True
            self.acts.set(self.door, {"Status_state": DOOR_OPENS})
            return
        self.session.later(0.5, self.session.step, self.watch)

    def use(self, eid, who):
        return self.chest.use(eid, who)

    def dead(self, who):
        pass


def passage(enemies, things):
    """The way to the hidden chest of the Bridge, from the level script, with the enemies who are there: before the first wall, between the two, behind them."""
    key = {name(thing): at for at, thing in things.items()}
    at = {label: tuple(missions.place(things[key[label]])) for label in ("过滤门1", "过滤门2", "尖啸者1", "尖啸者2")}
    walls = [(key[f"过滤门{n}"], key[f"门特效{n}"], at[f"过滤门{n}"], at[f"尖啸者{n}"]) for n in (1, 2)]
    groups = [[], [], []]
    for enemy in enemies:
        groups[next((n for n, (_, _, wall, eye) in enumerate(walls) if not beyond(enemy[1], wall, eye)), 2)].append(enemy)
    return {"door": key["结尾开门"], "plates": [tuple(missions.place(things[key[label]])) for label in ("触发器开门左", "触发器开门右")], "walls": walls,
            "cup": key["圣杯-连通关"], "first": key["圣杯底座1"], "podium": key["圣杯底座2"], "chest": key["隐藏关宝箱"], "groups": groups}


def beyond(spot, wall, eye):
    """Whether he has gone through a wall. eye: the Shrieker behind it."""
    return (spot[0] - wall[0]) * (eye[0] - wall[0]) + (spot[2] - wall[2]) * (eye[2] - wall[2]) > 0


DARK_SECONDS = 60


class Darkness:
    """A minute to reach the next lantern. Combat and Chalice stops are untimed locally."""
    def __init__(self, acts):
        self.acts, self.session = acts, acts.session
        self.start()

    def start(self):
        session = self.session
        session.set_props(session.strikes.data, {"darknessWipeOutConfCountDown": DARK_SECONDS, "darknessWipeOutStartTime": time.time()})
        session.later(DARK_SECONDS, session.step, self.expire)

    def expire(self):
        if self.acts.darkness is self:
            self.session.crew.wipe()
            if self.acts.darkness is self:
                self.start()

    def clear(self):
        if self.session.strikes.data:
            self.session.set_props(self.session.strikes.data, {"darknessWipeOutStartTime": 0.0, "darknessWipeOutConfCountDown": 0})


RETURN_SECONDS, RETURN_NODE = 90, lines.ALONE + "CrotaReturn"  # local window shared by the players behind the portal; only they see it


class Portal:
    """The way behind the large portal, for the team of a session: in with the light, the Knight with the sword, and out through one of three doors.
    beyond: where one arrives, and who is there (crota)."""
    def __init__(self, session, duel, beyond):
        self.session, self.duel, (self.start, self.yaw), self.crew = session, duel, beyond["to"], beyond["crew"]
        script = missions.script(session.dungeon)
        self.keys = {name(thing): key for key, thing in script.items() if name(thing) == OUTER or DOOR.match(name(thing)) or SPAN.match(name(thing))}
        self.doors = sorted(label for label in self.keys if DOOR.match(label))
        self.spots = {label: tuple(missions.place(script[key])) for label, key in self.keys.items()}
        self.deadline, self.remaining = None, 0
        self.inside, self.right, self.there = [], None, []  # the players inside; the door that leads out, once there are doors; the enemies inside
        session.later(0.3, session.step, functools.partial(self.tick, session.step))

    def tick(self, step):
        """Where they are, is asked three times a second."""
        session, acts, duel = self.session, self.session.acts, self.duel
        if acts.duel is not duel or duel.portal is not self:
            return
        if self.inside:
            remaining = math.ceil(self.deadline - time.monotonic())
            if remaining <= 0:
                # A sword already carried back into the hall belongs to the player outside.
                if duel.sword and (not duel.own or duel.holder in self.inside):
                    duel.drop()
                self.empty()
            elif remaining != self.remaining:
                self.remaining = remaining
                for who in self.inside:
                    strikes.progress(who, RETURN_NODE, remaining, RETURN_SECONDS)
        opened = bool(self.inside or duel.cup.lit and not duel.own)
        if opened != (self.keys[OUTER] in acts.scene):
            acts.set(self.keys[OUTER], OPENED if opened else GONE)
        for who in session.crew.standing():
            if not who.position:
                continue
            if who not in self.inside:
                if who in duel.cup.lit and not duel.own and math.dist(who.position, self.spots[OUTER]) < DOORWAY:
                    self.enter(who)
            elif who.position[1] < self.start[1] - FALL:
                self.begin(who)
            elif self.right:
                door = next((label for label in self.doors if math.dist(who.position, self.spots[label]) < DOORWAY), None)
                if door == self.right:
                    self.out(who)
                elif door:
                    self.begin(who)
        session.later(0.3, step, functools.partial(self.tick, step))

    def put(self, who, spot, yaw):
        """Each has a place of his own there: two in one spot can fall through the floor (crew.beside)."""
        who.teleport(crew.beside(spot, yaw, self.session.crew.members().index(who)), yaw)

    def begin(self, who):
        """Where one arrives."""
        self.put(who, self.start, self.yaw)

    def enter(self, who):
        """The enemies are there from the first player on."""
        if not self.inside:
            self.deadline, self.remaining = time.monotonic() + RETURN_SECONDS, RETURN_SECONDS
        self.inside.append(who)
        strikes.objective(who, RETURN_NODE, "Return through the portal", "Seconds left", self.remaining, RETURN_SECONDS)
        self.begin(who)
        if len(self.inside) == 1:
            before = set(self.session.helpers)
            self.session.reinforce(self.crew)
            self.there = [monster for monster in self.session.helpers if monster not in before]

    def lead(self):
        """He has the sword: three bridges grow. In the live game those outside light two pillars for that, and tell him the rune of the right door."""
        runes = random.sample(RUNES, len(self.doors))
        self.right = random.choice(self.doors)
        for label, rune in zip(self.doors, runes):
            self.session.acts.set(self.keys[label], {"Status_state": 2, "runeIndex": rune, "trueRuneIdx": rune,
                                                     "GuideUI_visible": int(label == self.right)})
        for label, key in self.keys.items():
            if SPAN.match(label):
                self.session.acts.set(key, GROWING)

    def out(self, who):
        """Back in the hall, beside the portal. The last one shuts it."""
        x, y, z = self.spots[OUTER]
        self.gone(who)
        self.put(who, (x, y + 0.3, z + 2 * DOORWAY), 0.0)

    def gone(self, who):
        """He is not inside any more."""
        who.set_attr(who.avatar_id, ["Task_taskUIControlNodes", RETURN_NODE], None)
        self.inside.remove(who)
        if not self.inside:
            self.shut()

    def empty(self):
        """There is no sword to be had in there any more: everybody back into the hall."""
        for who in reversed(self.inside):
            self.out(who)

    def shut(self):
        """Nothing is left inside."""
        for who in self.inside:
            who.set_attr(who.avatar_id, ["Task_taskUIControlNodes", RETURN_NODE], None)
        self.deadline, self.remaining = None, 0
        session, self.inside, self.right = self.session, [], None
        for label, key in self.keys.items():
            session.acts.set(key, GONE)
        for monster in self.there:
            if monster in session.helpers:
                session.helpers.remove(monster)
            if session.monsters.pop(monster, 0) > 0 or monster in session.guids:
                session.remove_entity(monster)
        self.there = []


class Chalice:
    """The Chalice of Light of a level script, for the team of a session. One carries it at a time."""
    def __init__(self, session, key):
        self.session, self.key, self.eid = session, key, None
        self.who = session  # the session of the player who carries it, or has carried it last
        self.light = 0  # how many stacks he has while he carries it
        self.lit = []  # the sessions of those who are Enlightened
        self.turn = 0  # how often it was taken or put back: an old timer does nothing

    def lay(self, spot=None):
        """It is at its place or on one of the altars in the Abyss."""
        script = missions.script(self.session.dungeon)
        self.eid = self.session.create_in_space(CUP, {
            **missions.ids(script, self.key), "carryOwnerID": "", "chaliceBuffID": GROWS, "engulfedInLightBuffID": ENGULFED, "enlightenedBuffID": LIGHT,
            "exhaustedLightBuffID": 2901, "mustLightArea": False, **strikes.usable(LIFT, 0, None)}, spot or missions.place(script[self.key]))

    def use(self, eid, who):
        """He takes it, and its light begins to grow."""
        if self.eid is None or eid != self.eid or who in self.lit or who.combat.dead:
            return
        if self.light:
            if self.light == FULL and self.near(who):
                self.bless(self.turn, who)
            return
        self.take(who)

    def near(self, who):
        return (who is not self.who and who not in self.lit and who.position is not None and self.who.position is not None
                and math.dist(who.position, self.who.position) <= PASS_RANGE)

    def take(self, who):
        eid = self.eid
        self.who = who
        self.session.set_props(eid, {"carryOwnerID": who.avatar_id.decode()})
        self.turn += 1
        self.grow(self.turn)

    def grow(self, turn):
        who = self.who
        if turn != self.turn:
            return
        self.light += 1
        who.leviathan.buff(who.avatar_id, GROWS, self.light)
        if self.light == FULL:
            who.leviathan.buff(who.avatar_id, ENGULFED)  # the client says that it is full
        self.schedule()

    def schedule(self):
        """Timers belong to one mission step. Continue a handoff on the next step without adding a stack."""
        session = self.session
        if self.light < FULL:
            session.later(BEAT, session.step, functools.partial(self.grow, self.turn))
            return
        delay = PASS_TIME if any(self.near(one) for one in session.crew.standing()) else BEAT
        session.later(delay, session.step, functools.partial(self.bless, self.turn))

    def bless(self, turn, receiver=None):
        """The outgoing carrier is Enlightened. Without a handoff it returns to its place."""
        if turn == self.turn:
            self.back()
            self.lit = [*(one for one in self.lit if one is not self.who), self.who]
            self.who.leviathan.buff(self.who.avatar_id, LIGHT)
            if receiver:
                self.take(receiver)

    def dim(self, who):
        """His light is gone."""
        self.lit = [one for one in self.lit if one is not who]
        who.leviathan.buff(who.avatar_id, LIGHT, 0)

    def back(self):
        """It is out of his hands, and at its place again."""
        if self.light:
            for buff in (GROWS, ENGULFED):
                self.who.leviathan.buff(self.who.avatar_id, buff, 0)
            self.session.set_props(self.eid, {"carryOwnerID": ""})
        self.light, self.turn = 0, self.turn + 1

    def leave(self):
        self.back()
        for who in self.lit:  # he has the light, and never took a sword with it
            self.dim(who)
        if self.eid in self.session.guids:
            self.session.remove_entity(self.eid)
        self.eid = None

    def dead(self, who):
        if self.who is who:
            self.back()
        if who in self.lit:
            self.dim(who)


class Passage(Chalice):
    """The hidden chest of the Bridge, after the reward (https://www.youtube.com/watch?v=5_eodwoVrUU 7:55 to 9:04). Two players open the door at the back.
    One lifts the Chalice behind it, and when it is full another takes it from him. He is Enlightened then and can go through a green wall, where a
    Shrieker wakes up. When it is dead the wall is gone. The Chalice goes onto the podium at the end, and the chest is there."""
    def __init__(self, acts, way):
        super().__init__(acts.session, way["cup"])
        self.acts, self.way, self.chest, self.open, self.usable = acts, way, None, False, False
        self.eyes = [None, None]  # the Shriekers: an entity, or GONE when it is dead
        acts.set(way["door"], {"Status_state": DOOR_SHUT})
        for wall, glow, *_ in way["walls"]:
            acts.set(wall, {"canPassBuffID": LIGHT})
            acts.set(glow, {})
        acts.set(way["first"], {"Interact_num": 0})
        self.podium = acts.set(way["podium"], {"Interact_num": 0})
        text = f"ZH_STR(, {EXPLORE}.Data"
        strikes.objective(self.session, EXPLORE.rsplit(".", 1)[1], f"{text}.nodeTitle)", f"{text}.bbList.0.style3_promptText)", 0, 1, False)
        self.watch()

    def watch(self):
        session, here = self.session, [who.position for who in self.session.crew.standing() if who.position]
        if not self.open:
            left, right = self.way["plates"]
            sides = {min((left, right), key=lambda plate: math.dist(plate, spot)) for spot in here if min(math.dist(spot, left), math.dist(spot, right)) < ON_PLATE}
            if sides and (len(sides) == 2 or len(session.crew.members()) < 2):
                self.open = True
                self.acts.set(self.way["door"], {"Status_state": DOOR_OPENS})
                self.lay(tuple(missions.place(missions.script(session.dungeon)[self.way["first"]])))  # the normal script has the Chalice at 0, 0, 0
                session.reinforce(self.way["groups"][0])
        for n, (wall, glow, spot, eye) in enumerate(self.way["walls"]):
            if self.eyes[n] is None and any(math.dist(one, eye) < WAKES and beyond(one, spot, eye) for one in here):
                before = set(session.helpers)
                session.reinforce(self.way["groups"][n + 1])
                self.eyes[n] = next((eid for eid in session.helpers if eid not in before and "Shrieker" in session.enemies.find(eid).prefab_id), GONE)
            if self.eyes[n] not in (None, GONE) and session.monsters.get(self.eyes[n], 0) <= 0:
                self.eyes[n] = GONE
                self.acts.set(wall, GONE)
                self.acts.set(glow, GONE)
        session.later(0.5, session.step, self.watch)

    def schedule(self):
        """When it is full it waits for somebody who takes it. Is there nobody, he has its light and keeps it: he has to go on alone. Ours"""
        if self.light < FULL:
            return super().schedule()
        if not any(one is not self.who and one not in self.lit for one in self.session.crew.standing()):
            self.lit = [*(one for one in self.lit if one is not self.who), self.who]
            self.who.leviathan.buff(self.who.avatar_id, LIGHT)

    def show(self):
        usable = bool(self.light) and not self.chest
        if usable != self.usable:
            self.usable = usable
            self.session.set_props(self.podium, strikes.usable(PUT, 0, None) if usable else {"Interact_num": 0})

    def take(self, who):
        super().take(who)
        self.show()

    def back(self):
        super().back()
        self.show()

    def use(self, eid, who):
        if self.chest and self.chest.use(eid, who):
            return True
        if eid == self.podium:
            if self.usable and who is self.who and not who.combat.dead:
                self.back()
                self.session.remove_entity(self.eid)  # without a carrier the client shows it where it was made
                self.lay(tuple(missions.place(missions.script(self.session.dungeon)[self.way["podium"]])))
                self.session.set_props(self.eid, {"Interact_num": 0})
                self.session.set_props(self.podium, {"placeChaliceEntityID": self.eid.decode()})
                self.chest = Chest(self.acts, self.way["chest"])
            return True
        if eid != self.eid or self.eid is None:
            return False
        if not self.chest:
            super().use(eid, who)
        return True


RUNE_MODEL = "s3127"


def show_rune(acts, key, rune, right):
    """The level has no model here. The client needs an invisible one (BaseModel) to show the rune."""
    return acts.set(key, {"charid": RUNE_MODEL, "runeIndex": rune, "Status_state": 2, "maxhp": 1.0, "hp": 1.0, "camp": 3,
                          "GuideUI_visible": int(right)})


class Altar(Chalice):
    """Abyss. One player fills the Chalice for the team, somebody places it on the podium, then the lantern can be lit. A champion locks the
    podium until he is dead. Where there are runes (the harder form), they take the place of both."""
    def __init__(self, session, key, count, spot):
        super().__init__(session, key)
        self.count, self.ready = count, False
        self.shots = {}
        self.guardian = self.champion = self.podium = None
        self.things, self.usable = session.acts.step.get("podium", {}), False  # usable: whether the client shows the button, to the one who carries it
        x, y, z = spot
        if "place" in self.things:
            self.podium = session.acts.set(self.things["place"], {"Interact_num": 0})
            lantern = session.acts.step["lamp"]
            part = BESIDE_IT / max(math.hypot(lantern[0] - x, lantern[2] - z), BESIDE_IT)
            x, z = x + (lantern[0] - x) * part, z + (lantern[2] - z) * part
        self.lay((x, y, z))
        if champion := session.acts.step.get("champion"):
            self.lock(champion)

    def lock(self, champion):
        session = self.session
        before = set(session.helpers)
        session.reinforce([champion])
        self.champion = next((eid for eid in session.helpers if eid not in before), None)
        if self.champion:
            session.acts.set(self.things["closed"], {})
            self.tell(LOCKED)

    def tell(self, message):
        for player in self.session.crew.members():
            player.entity_call("ShowTipsByMessageID", message, eid=player.avatar_id)

    def died(self, monster):
        if monster == self.champion:
            self.unlock()

    def unlock(self):
        """The champion is dead."""
        self.champion = None
        self.session.acts.set(self.things["closed"], GONE)
        self.session.acts.set(self.things["open"], {})
        self.show()

    def show(self):
        """The button of the podium: when it is not locked, and the Chalice is full, or somebody has its light already and has handed it on. Ours"""
        usable = bool(self.podium and not self.ready and not self.champion and self.light and (self.light == FULL or self.lit) and not self.runes())
        if usable != self.usable:
            self.usable = usable
            self.session.set_props(self.podium, strikes.usable(PUT, 0, None) if usable else {"Interact_num": 0})

    def runes(self):
        return self.session.acts.step.get("runes", ())

    def use(self, eid, who):
        if eid and eid == self.podium:
            if self.usable and who is self.who and not who.combat.dead:
                self.place()
            return
        super().use(eid, who)

    def place(self):
        """It stands on the podium. Who placed it has its light, too, else nobody would have it when one plays alone. Ours"""
        who = self.who
        self.back()
        if who not in self.lit:
            self.lit.append(who)
            who.leviathan.buff(who.avatar_id, LIGHT)
        self.session.set_props(self.podium, {"placeChaliceEntityID": self.eid.decode()})
        self.tell(LIGHTS)
        self.complete()

    def grow(self, turn):
        super().grow(turn)
        self.show()

    def back(self):
        super().back()
        self.show()

    def schedule(self):
        if self.light == FULL and not self.runes() and not self.ready:
            return  # it waits for the podium, or for somebody who takes it
        super().schedule()

    def bless(self, turn, receiver=None):
        if self.turn != turn or self.ready or self.shots:
            return
        super().bless(turn, receiver)
        acts = self.session.acts
        keys = self.runes()
        if not keys:
            self.show()
            return
        self.turn += 1  # a teammate who took the Chalice keeps it without charging again
        if guard := acts.step.get("guardian"):
            before = set(self.session.helpers)
            self.session.reinforce([guard])
            for eid in set(self.session.helpers) - before:
                if (enemy := self.session.enemies.find(eid)) and enemy.prefab_id == guard[0]:
                    self.guardian = eid
                    self.session.strikes.protect(enemy, True)
                    break
        right = random.sample(keys, max(1, len(keys) - 2))
        reader = self.lit[0]
        together = any(one is not reader for one in self.session.crew.standing())
        for key, rune in zip(keys, random.sample(RUNES, len(keys))):
            eid = show_rune(acts, key, rune, key in right and not together)
            self.shots[eid] = key, key in right
            if together and key in right:
                with reader.crew.only():
                    reader.set_props(eid, {"GuideUI_visible": 1})

    def dead(self, who):
        reader = who in self.lit
        super().dead(who)
        if reader:  # the remaining players must still be able to see the clues
            for eid, (_, right) in self.shots.items():
                if right:
                    self.session.set_props(eid, {"GuideUI_visible": 1})

    def shot(self, eid, who):
        if eid not in self.shots:
            return False
        key, right = self.shots[eid]
        if not right or who in self.lit and any(one is not who for one in self.session.crew.standing()):
            self.session.entity_call("RuneHitFailure", eid=eid)
            return True
        del self.shots[eid]
        self.session.acts.set(key, GONE)
        if not any(marked for _, marked in self.shots.values()):
            if self.guardian and (enemy := self.session.enemies.find(self.guardian)):
                self.hide()
                self.session.strikes.protect(enemy, False)
                self.session.set_props(self.guardian, {"GuideUI_visible": 1})
            else:
                self.complete()
        return True

    def hide(self):
        for key, _ in self.shots.values():
            self.session.acts.set(key, GONE)
        self.shots.clear()

    def complete(self):
        self.hide()
        self.ready = True
        self.session.held()

    def leave(self):
        self.hide()
        super().leave()
        for key in self.things.values():
            self.session.acts.set(key, GONE)
        self.podium = None


class Throne(Altar):
    """The end of the Abyss. An Enlightened player gives his light to the plate, and the bridge grows. Halfway enemies stop it until they are dead
    (https://www.youtube.com/watch?v=5_eodwoVrUU 3:41, dVvSBWIhogE 9:37). The Chalice can be left on the podium beside it."""
    def __init__(self, session, parts, spot):
        self.parts, self.on, self.stops = parts, False, None  # stops: who stops the bridge now
        super().__init__(session, parts["cup"], 0, spot)
        self.button = session.acts.set(parts["button"], strikes.usable(SUBMIT, 0, None))

    def use(self, eid, who):
        if eid and eid == self.button:
            if who in self.lit and not self.on and not who.combat.dead:
                self.start(who)
            return
        super().use(eid, who)

    def take(self, who):
        self.session.set_props(self.podium, {"placeChaliceEntityID": ""})
        super().take(who)

    def complete(self):
        """It stands there, and can be taken again."""

    def start(self, who):
        session, self.on = self.session, True
        self.dim(who)
        session.acts.set(self.parts["button"], GONE)
        session.acts.set(self.parts["on"], {})
        session.reinforce(self.parts["begin"])
        self.say("Build the Oversoul Throne Bridge.")
        self.build(0.0)

    def say(self, text):
        session = self.session
        kind, title, _, more = session.told
        session.end_node()
        session.start_node(kind, title, text, **more)

    def build(self, done):
        """It grows, to the half and then to the end."""
        import contracts
        session, now = self.session, time.time()
        for props in ({"CProgress_refreshTime": now, "CProgress_point": 100.0 * done}, {"CProgress_rate": 100.0 / BUILDS}, {"statusCode": contracts.OCCUPYING}):
            session.acts.set(self.parts["slate"], props)
        session.acts.set(self.parts["bridge"], {**BRIDGE, "enterActiveTime": now, "beginChangeProgress": done, "maxChangeTime": BUILDS})
        session.later(BUILDS / 2, session.step, self.end if done else self.halt)

    def halt(self):
        session = self.session
        before = set(session.helpers)
        session.reinforce(self.parts["stop"])
        self.stops = {eid for eid in session.helpers if eid not in before}
        if not self.stops:
            self.build(0.5)
            return
        session.acts.set(self.parts["slate"], {"CProgress_rate": 0.0, "CProgress_point": 50.0})
        session.acts.set(self.parts["bridge"], {**BRIDGE, "enterActiveTime": time.time(), "beginChangeProgress": 0.5, "maxChangeTime": 1e6})
        self.say("The bridge has stopped! Defeat the Knights.")

    def died(self, monster):
        if self.stops and monster in self.stops:
            self.stops.discard(monster)
            if not self.stops:
                self.say("Build the Oversoul Throne Bridge.")
                self.build(0.5)

    def end(self):
        import contracts
        self.session.acts.set(self.parts["slate"], {"statusCode": contracts.FINISHED, "CProgress_rate": 0.0, "CProgress_point": 100.0})
        self.session.held()

    def leave(self):
        super().leave()
        for what in "button", "on", "slate":
            self.session.acts.set(self.parts[what], GONE)


class Duel:
    """Crota's shield, which only a sword breaks, for the team of a session. One at a time has a sword. key: that of the sword in the level script. It lies where the Knight behind
    the portal dies. beyond: see Portal; its "soul" is the Oversoul."""
    def __init__(self, session, key, beyond):
        self.session, self.key, self.beyond = session, key, beyond
        self.cup = Chalice(session, next(key for key, thing in missions.script(session.dungeon).items() if thing["Type"] == CUP))
        self.boss, self.left = None, 0.0  # Crota; how many swords his shield still holds
        self.kneels = 0.0  # since when he does
        self.calm = 0.0  # no clash before that
        self.clash = 0  # the number of the clash that is on, else 0
        self.clashes = 0
        self.free = 0.0  # when the client has closed the screen of the last clash
        self.full = 0.0  # what the client shows of it
        self.soul = oversoul.Oversoul(self, beyond["soul"])
        self.window = 0  # the number of the time in which he can be hurt: an old timer does nothing
        self.portal = None  # the way to the sword
        self.sword = self.own = None  # the sword that is there, and the slot of his own weapon while he carries it
        self.holder = session  # the session of the player who has it, or had it last

    def face(self, boss):
        """Crota is there."""
        self.boss = boss
        self.rise()

    def rise(self):
        """His shield is up, and there is a sword."""
        session = self.session
        if session.monsters.get(self.boss, 0) <= 0:
            return
        prefab = combat.table("BasePrefab/MonsterPrefab").get(BOSS, {})
        ratio = combat.rules(prefab, session.combat.scene).get("Property", {}).get("initMaxShieldRatio", 1.0)
        self.full = ratio * combat.by_rank(prefab, combat.growth(session.combat.level).get("baseShield", [100.0]))
        self.left = HOLDS
        session.set_props(self.boss, {"shield": self.full, "maxshield": self.full,
                                      "finalValue": {"maxHP": session.full[self.boss], "maxShield": self.full}})
        self.ward(True)
        if not self.cup.eid:
            self.cup.lay()
        if not self.portal:
            self.portal = Portal(session, self, self.beyond)

    def open(self, seconds=None):
        """His shield is up again after so many seconds from now, whatever was said before. None: until this is called again."""
        self.window += 1
        if seconds is not None:
            self.session.later(seconds, self.session.step, functools.partial(self.close, self.window))

    def close(self, window):
        if window == self.window:
            self.rise()

    def ward(self, on):
        """The client shows that nothing else hurts him. He goes on fighting, so he is not `immune` (strikes.protect)."""
        self.session.set_map(self.boss, "protectedParts", dict.fromkeys(("all", "body", *combat.weak_spots(BOSS)), int(on)))

    def lay(self, spot):
        """A sword lies there."""
        session, script = self.session, missions.script(self.session.dungeon)
        self.sword = session.create_in_space("InteractWeaponEntity", {
            **missions.ids(script, self.key), "sunshinePrefabID": RELIC, "GuideUI_visible": 1, "GuideUI_style": 1, "GuideUI_offset": [0, 2.0, 0],
            **strikes.usable(TAKE, 0, None, pickUpLiteTransformID=int(FORM))}, spot)

    def gone(self, enemy):
        """An enemy is dead."""
        self.soul.gone(enemy.eid)
        if enemy.prefab_id == BEARER and not self.sword:
            self.lay(tuple(enemy.pos))

    def use(self, eid, who):
        """One of them takes the chalice or the sword."""
        if not (self.own and self.holder is who):
            self.cup.use(eid, who)
        if eid != self.sword or self.own or who not in self.portal.inside or who not in self.cup.lit or self.cup.light and self.cup.who is who:
            return
        self.holder = who
        self.own = strikes.arm(who, FORM, eid, {"belongEtsName": missions.script(self.session.dungeon)[self.key]["script"],
                                                         "entityType": "InteractWeaponEntity", "entityKey": self.key}, loaded=True)
        if self.own:
            self.session.set_props(eid, {"visible": False, "GuideUI_visible": 0})
            self.portal.lead()
            self.meet(self.sword)

    def meet(self, sword):
        """Whether he has come close to Crota with the sword is asked twice a second."""
        session = self.session
        if sword != self.sword or not self.own:
            return
        now, enemy, who = time.monotonic(), session.enemies.find(self.boss), self.holder
        if enemy and self.holds(self.boss) and not (self.clash or self.kneels) and now >= self.calm and who in session.crew.standing() and (
                who.position and math.dist(who.position, enemy.pos) < CLOSE):
            self.clashes += 1
            self.clash, self.free = self.clashes, now + FREE
            me = who.avatar_id
            who.entity_call("SkillLite.HandleTotalSkillLiteEventFromRPC", [[me.decode(), prologue.CMD_START, {
                prologue.KEY_SKILL: PLACE, prologue.KEY_ID: PLACE + self.clash}]], eid=me)
            session.later(CLASH, session.step, functools.partial(self.end, self.clash))
            session.later(FREE + 0.5, session.step, functools.partial(self.wake, self.clash))
        session.later(0.5, session.step, functools.partial(self.meet, sword))

    def wake(self, clash):
        """The client has closed the screen of the clash: Crota gets up."""
        if clash == self.clashes:
            self.stand()

    def stand(self):
        """He gets up again."""
        if not self.kneels:
            return
        enemy = self.session.enemies.find(self.boss)
        self.kneels, self.calm = 0.0, max(time.monotonic(), self.free)
        if enemy:
            enemy.dazed = 0.0
            self.session.entity_call("State.HandleFromRPC", shields.AWAKE, {}, eid=self.boss)

    def drop(self):
        """The sword is gone, and he has his own weapon again."""
        if self.clash:
            self.lose()
        eid, own, self.sword, self.own = self.sword, self.own, None, None
        if own:
            strikes.disarm(self.holder, FORM, own)
        if eid in self.session.guids:
            self.session.remove_entity(eid)
        if own:
            self.cup.dim(self.holder)
        if self.portal and self.portal.right:  # the next sword needs the next Knight
            self.portal.empty()

    def dead(self, who):
        """One of them has died, or has left: his sword and his light are gone, and so is the chalice from his hands. If nobody else has a sword or
        looks for one, they begin again in the hall."""
        if self.cup.who is who:
            self.cup.back()
        self.cup.dim(who)
        if self.portal and who in self.portal.inside:
            self.portal.gone(who)
        if self.own and self.holder is who:
            self.stand()
            self.drop()
        elif not self.own and self.sword and not (self.portal and self.portal.inside):  # it lay in there
            self.drop()

    def leave(self):
        self.drop()
        self.soul.leave()
        self.cup.leave()
        if self.portal:
            self.portal, portal = None, self.portal
            portal.shut()

    def holds(self, monster):
        return monster == self.boss and self.left > 0

    def strike(self, monster, hit, skill, who):
        """A blow with the sword. His shield it does not hurt: only a won clash does."""
        if self.own and self.holder is who and not self.holds(monster):
            who.damage(monster, hit, CUTS * BLOWS[skill] * combat.growth(who.combat.level).get("baseHp", [100.0])[0], how=skill)

    def spend(self, sword):
        """The sword that has won is used up, and its part of the shield is gone."""
        session = self.session
        if sword != self.sword or not self.own or not self.holds(self.boss):
            return
        self.left = max(0.0, self.left - 1)
        session.set_props(self.boss, {"shield": self.full * self.left / HOLDS})
        self.drop()
        if self.left:
            return
        self.holder.triumphs.happened("CustomEnumTrigger", crotaBeakShield=1)
        session.entity_call("Behavior.RpcNotifyShieldExplode", True, 1.0, self.holder.avatar_id.decode(), eid=self.boss)
        self.ward(False)
        wait = max(0.0, self.free - time.monotonic())
        self.soul.after(wait)
        self.open(oversoul.OPEN + wait)

    def end(self, clash):
        """Nobody has said how it ended."""
        if self.clash == clash:
            self.lose()

    def lose(self, who=None):
        """He was too slow. In the live game Crota hits him then; here that is what he does anyway. who: the player who says so."""
        if self.clash and who in (None, self.holder):
            self.clash, self.calm = 0, max(time.monotonic(), self.free) + PAUSE

    def win(self, who):
        """He has won the clash: Crota kneels, and his shield loses what a sword takes."""
        enemy = self.session.enemies.find(self.boss)
        if not self.clash or not self.own or who is not self.holder or not self.holds(self.boss) or not enemy:
            return
        self.clash, enemy.strike = 0, []  # a blow that comes after this is an error for the client (coliseum.py)
        self.kneels, self.calm = time.monotonic(), self.free
        enemy.dazed = self.kneels + CLASH  # he gets up when the player can do something again (wake)
        self.session.later(SPENT, self.session.step, functools.partial(self.spend, self.sword))
        self.session.enemies.stop(enemy, True)
        self.session.entity_call("State.HandleFromRPC", shields.DAZED, {}, eid=self.boss)


def meal(session, serfs):
    """The end: he eats a Thrall that nobody has killed, and that heals him."""
    boss = session.fight[0]
    left = [serf for serf in serfs if session.monsters.get(serf, 0) > 0]
    if not left or session.monsters.get(boss, 0) <= 0:
        return
    session.damage(left[0], {}, 1e9)
    session.monsters[boss] = min(session.full[boss], session.monsters[boss] + MEAL * session.full[boss])
    session.set_props(boss, {"hp": session.monsters[boss]})
    session.later(EATS / 3, session.step, functools.partial(meal, session, left[1:]))
