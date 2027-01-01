"""The end of the last mission of the main story (M13, "The Pit", dungeon 604701): the arena and a dream, and both once more. docs/missions.md

The order is from two videos: https://www.youtube.com/watch?v=gZiGnBCVb20&t=560s and https://www.youtube.com/watch?v=BObT6kRrc3g&t=4320s
In the arena Njorun's puppet fights, with soldiers. Through the circle one comes into the first dream: white statues, golden hands, purple, and at its end
he drives a sword into the core. Then the puppet fights once more, and behind the circle is the second dream, with Harrow. After the second sword
comes the last film. The words of the objectives are the client's own (TEXT).
The places, the soldiers and the lines are the level script's. Which line belongs where is from the videos and their numbers (camp_ch03_M13_01 to 35);
28_01 and 28_02 are in neither of them.
Ours: at what health of the puppet the soldiers come, that four of their six groups come in the first fight and two in the second, and that the puppets of
the second dream and Njorun's phantom only stand there.
Missing: Harrow's shield and the blows against which it helps, the small portals of the second fight, and the bar "Njorun's Revival Ritual".
The level script also has four groups on a way out, a circle that can be shot, and a film in which a hand grabs him. Neither video has them, so they
are not here."""
import math

import courses
import missions

PUPPET, PHANTOM = "M13_Cabal_Psion_SniperRifle_MiniBoss", "M13_Cabal_Ahamkara_Boss"
ARENA, HARROW, PORTAL = "阶段复活点-Boss外场1", "哈罗", "场景模型特效-进入圣杯传送门"
TEXT = "TID_ETS_M13.7-boss_NOD.{}.Data.nodeDesc"
DEFEAT, ENTER, BREAK, AGAIN = map(TEXT.format, (  # "Defeat Njorun's puppets.", "Enter the spell circle.", "Break the core", "Enter it again"
    "xR4gXg5q97mz4ceSDWbGp7", "64Zr2CnMw6mrnU5FioFaqL", "Uw37TbDsZxsYX9f5Vj3dyP", "NSN6nxrKSHkuVMAaft2tmT"))
FIRST, SECOND, HAND = "阶段复活点-Boss内场一2", "阶段复活点-Boss内场二4", "阶段复活点-Boss内场一抓手5"  # where he comes back to life
DREAM = [("触发器-梦境1触发1", FIRST), ("触发器-梦境1触发2", FIRST), ("触发器-梦境1触发3", HAND)]  # where he goes, and where he comes back
TAKES = "交互物-内场1交互", "交互物-内场2交互"
FILMS, OUTRO = ("iec_m13_bajian_001", "iec_m13_bajian_002"), "gc_iec_m13_outro"
GRAB = "cj_m13_zhuazhuwanjia"  # in no video
ROWS = [("触发器-梦境2尼奥伦出场", ()), ("触发器-生成傀儡1", (1, 2)), ("触发器-生成傀儡2", (3, 4)), ("触发器-生成傀儡3", (5, 6, 7, 8)),
        ("触发器-哈罗护盾破碎", ())]  # and who appears there
SOLDIERS = [f"刷怪笼-{side}场士兵{number}" for number in (1, 2, 3) for side in "左右"]
SHARES = (0.9, 0.7, 0.5, 0.3), (0.75, 0.4)  # of the puppet's health, in the first fight and in the second
WEST = -1880.0  # beyond that x is the arena, and behind it the dreams
NEAR, DEEP, FAR = 6.0, 25.0, 100.0  # metres
EMPTY = "s3127"  # the model that the level script gives to what has none of its own
BUTTON = 41  # InteractData: "Take"
SPEECH, SPOKEN = "gc_iec_m13_intro", "触发器-扎乌尔演讲"  # the film of Zau'ul's wish, and where he "speaks"
# Magic that bars the corridor: the trigger in front of it, the wall, and what one shoots so that it goes
WALLED, WALL, TARGET, WEAK = "触发器-幻影墙对话", "场景模型特效-幻影墙", "可破坏物-幻影墙1", "Common_Cabal_WarBeast_Default_Normal"
# On the way to the arena: (the step of the general course before which he goes there, the trigger, the lines that he hears then)
CALLS = [(3, "台词雷达-卡巴尔麻木", ("02",)), (3, "触发器-大门对话", ("03",)), (11, "触发器-狗廊音乐", ("05", "06")), (11, "台词雷达-狗廊台词", ("07",)), (15, WALLED, ("08",)),
         (15, "触发器-哈罗台词", ("09",)), (15, "台词雷达-浴室台词", ("10", "11")), (15, "触发器-浴池后对话", ("12",)), (15, "触发器-进入正厅1", ("13",)),
         (15, "触发器-进入正厅2", ("14",)), (25, "触发器-进入boss前", ("20",)), (25, SPOKEN, ("21",))]
HEARD = {2: ("01",), 7: ("04",), 16: ("14_01", "15"), 19: ("16", "17", "18", "19")}  # step of the general course -> what he hears there
WISHES = ("31",), ("32",), ("34",), ("34_01",), ()  # in the second dream
TAUNTS = ("22", "22_01", "22_02", None), ("29_01", None)  # what Njorun says when the soldiers come
WIDE = 12.0  # metres: a trigger hangs up to ten metres above the ground
STATUES = [f"移动平台-旋转雕像{number}" for number in (1, 2, 3)]
PULLS = 60.0  # seconds: in these films one presses a button again and again, which the client sees to; it says so when he is done
LONGEST = 180.0  # seconds, then it goes on by itself


def named(things):
    return {(thing.get("Edit") or {}).get("editName"): key for key, thing in things.items() if missions.place(thing)}


def says(*names):
    """The lines one after the other: the session waits until the last one is over (say)."""
    return [(0.0, "camp_ch03_M13_" + name) for name in names]


def platforms(found, things):
    """The statues between the parts of the first dream: they are there from the start (missions.platforms)."""
    keys = named(things)
    return {**found, **{keys[name]: (missions.STAY, [tuple(missions.place(things[keys[name]]))]) for name in STATUES if name in keys}}


def approach(way, plan, spot, keys, things):
    """The way to the arena, with the triggers at which somebody speaks. The film of Zau'ul's wish is where he speaks, in front of the arena."""
    wall = {WALLED, WALL, TARGET} <= keys.keys()
    steps, early = [], len(plan) and plan[0].get("movie") == SPEECH  # the general course begins with it
    for number, step in enumerate(way, 1 if early else 0):
        for name, lines in ((name, lines) for at, name, lines in CALLS if at == number and name in keys):
            steps.append({"go": missions.GO, "at": spot(name), "range": WIDE, "lines": says(*lines), "floor": min(step["floor"], spot(name)[1] - DEEP)})
            if name == WALLED and wall:
                steps[-1]["sets"] = [(keys[WALL], None)]
                steps.append({"hold": LONGEST, "text": missions.GO, "at": spot(TARGET), "waves": [], "lines": (), "floor": steps[-1]["floor"],
                              "breaks": [(keys[TARGET], things[keys[TARGET]]["Type"], spot(TARGET))], "kind": WEAK, "look": EMPTY, "glows": True})
            elif steps[-2:-1] and "breaks" in steps[-2]:
                steps[-1]["sets"] = [(keys[WALL], courses.GONE)]
        steps.append({**step, "lines": says(*HEARD[number])} if number in HEARD else step)
    # the calls in front of the arena come after the last step of the way
    for name, lines in ((name, lines) for at, name, lines in CALLS if at > len(way) and name in keys):
        steps.append({"go": missions.GO, "at": spot(name), "range": WIDE, "lines": says(*lines), "floor": spot(name)[1] - DEEP})
    return [*steps, {"movie": SPEECH}] if early else steps


def story(plan, things):
    """The course of the mission (missions.plan): its way to the arena as it is, then this. If the level script lacks something, it stays the general one:
    it is the last mission of the story, and one has to be able to finish it."""
    keys = named(things)
    puppets = [f"尼奥伦的傀儡{number}" for _, numbers in ROWS for number in numbers]
    goals = [name for name, _ in (*DREAM, *ROWS)]
    if not {ARENA, HARROW, PORTAL, FIRST, SECOND, HAND, "尼奥伦的傀儡", *TAKES, *SOLDIERS, *puppets, *goals} <= keys.keys():
        return plan

    def spot(name):
        return tuple(missions.place(things[keys[name]]))

    def back(name):
        return spot(name), math.radians(missions.turn(things, things[keys[name]]))  # an enemy's direction is in degrees

    def go(name, home, text, **more):
        return {"go": text, "at": spot(name), "range": NEAR, "back": back(home), "floor": min(spot(name)[1], spot(home)[1]) - DEEP, **more}

    def one(name):
        thing = things[keys[name]]
        return thing["PrefabID"], spot(name), missions.turn(things, thing)

    def take(name, home, text, lines):
        return {"hold": LONGEST, "text": text, "at": spot(name), "waves": [], "lines": lines, "unmarked": True, "gathers": (BUTTON, [keys[name]]),
                "back": back(home), "floor": spot(name)[1] - DEEP}

    def fights(at, text, **more):
        """The puppet in the arena. at: the first time or the second."""
        groups = SOLDIERS[:4] if at == 0 else SOLDIERS[4:]
        return {**fight, **arena, "fight": text, "enemies": [one("尼奥伦的傀儡")], "wards": [
            (share, crowd[name], line and "camp_ch03_M13_" + line) for share, name, line in zip(SHARES[at], groups, TAUNTS[at]) if crowd[name]], **more}

    way = [step for step in plan if step.get("movie") not in (*FILMS, GRAB, OUTRO)]
    start = next(at for at, step in enumerate(way) if "at" in step and step["at"][0] < WEST)
    crowd = {name: [] for name in SOLDIERS}
    for step in way[start:]:
        for enemy in step.get("enemies", ()):
            near = min((math.dist(spot(name), enemy[1]) for name in crowd), default=0.0)
            if enemy[0] in (PUPPET, PHANTOM) or near > FAR:  # those of the way out
                continue
            same = [name for name in crowd if math.dist(spot(name), enemy[1]) < near + 2.0]
            crowd[min(same, key=lambda name: len(crowd[name]))].append(enemy)
    fight = next(step for step in way[start:] if "enemies" in step)
    walk = approach([step for step in way[:start] if step.get("movie") != SPEECH], plan, spot, keys, things)
    arena = {"back": back(ARENA), "floor": spot(ARENA)[1] - DEEP}
    circle = {"at": spot(PORTAL), "range": NEAR, **arena, "sets": [(keys[PORTAL], None)]}
    steps = [*walk, {**go(ARENA, ARENA, DEFEAT), "back": way[start].get("back", back(ARENA))}, fights(0, DEFEAT),
             {"go": ENTER, **circle, "lines": says("23", "24")}]
    steps += [go(name, home, ENTER, lines=says(*lines), **({"take": back(FIRST)} if at == 0 else {}))
              for at, ((name, home), lines) in enumerate(zip(DREAM, (("25",), (), ("27",))))]
    steps += [take(TAKES[0], HAND, ENTER, says("28")), {"movie": FILMS[0], "timeout": PULLS}, {**go(ARENA, ARENA, BREAK), "take": back(ARENA), "sets": [(keys[PORTAL], courses.GONE)]},
              fights(1, BREAK, lines=says("28_01", "28_02", "29")), {"go": AGAIN, **circle, "lines": says("30")}]
    thing = things[keys[HARROW]]
    harrow = {"prefabID": thing["PrefabID"], "etsName": thing["script"], "entityKey": keys[HARROW], "mapDataID": "", "position": spot(HARROW),
              "yaw": missions.turn(things, thing)}
    row, phantom = [], (PHANTOM, (spot(TAKES[1])[0], spot(TAKES[1])[1], spot(TAKES[1])[2] - 40.0), 0.0)
    for at, (name, numbers) in enumerate(ROWS):
        row += [one(f"尼奥伦的傀儡{number}") for number in numbers]
        steps.append(go(name, SECOND, AGAIN, lines=says(*WISHES[at]),
                        **({"take": back(SECOND), "people": [harrow]} if at == 0 else {"stands": [phantom, *row]})))
    steps += [take(TAKES[1], SECOND, AGAIN, says("35")), {"movie": FILMS[1], "timeout": PULLS}]
    return [*(step if "movie" in step else {**step, "listens": True} for step in steps), {"movie": OUTRO}]  # they go on talking while he walks
