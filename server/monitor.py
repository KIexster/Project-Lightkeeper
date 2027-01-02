"""The operation of the key, "The Walls Have Eyes" (dungeon 210601), and its great eye, Motraks-2. overload.py has the video and what the eye does.
From the client: the way (复活点 1, 2, 3 and 9 of the level script), who is there, the objectives, and that three rooms lie around the eye, A, B and C, with
three small eyes each at its walls, and with places for those who leave a container: A0, B0 and C0, and A2, B2 and C2, here for the two rounds.
Ours: when the others in the rooms come, and how high the eye hangs below: the level script has it where its rail begins, 38 m above."""
import math
import re

import missions
import overload

BOSS, TITLE = "GP_Key_Fallen_SpiderEye_Boss", "The Walls Have Eyes"
NEAR, FOLLOWS = 9.0, 16.0  # metres
EYE = re.compile(r"([ABC])-监视之眼\d")
ROOMS = {"A": 1.0, "B": 20.0, "C": 40.0}  # seconds from the beginning of a round until those in a room wake
WIDE = 25.0  # metres from it to the walls of the middle
SHARES = 0.85, 0.6  # of its health, when it goes down and when it charges again
FROM = (("A0-E下-servitor", "B0-E下-servitor", "C0-E高-servitor", "A0-E右-servitor", "B0-E左-servitor", "C0-E中-servitor"),
        ("A2-E右-heavyshank", "B2-E中-servitor", "C2-E高-heavyshank", "A2-E左-servitor", "B2-E上-servitor", "C2-E左-servitor"))
LEAVE = "_Servitor_", "_HeavyShank_"  # they come in the rounds (overload.Base)
HIGH = 5.3  # metres above the middle, as above
LONG = 480.0  # seconds, then the next part begins although the base is not full
ENTER, FOLLOW, DESTROY, EVACUATE = [overload.NOD(node, 0) for node in (
    "7QTb97iuBvpqD2nb782oQo", "UzCAL9XVJWKt9WmTwqFCxM", "5ifrNfdAi62vCNJ4zFoL8F", "68B8m4Rm9QcCDGXczbn57G")]


def name(thing):
    return (thing.get("Edit") or {}).get("editName") or ""


def story(plan, things):
    """The course of the operation (missions.plan)."""
    points = {name(thing): tuple(missions.place(thing)) for thing in things.values() if thing["Type"] == "ProcessRebornPoint"}
    spots = {name(thing): tuple(missions.place(thing)) for thing in things.values() if thing["Type"] in ("BatchSpawn", "CombatDestructible")}
    eyes = {tuple(missions.place(thing)): match[1] for thing in things.values() if (match := EYE.match(name(thing)))}
    fights = [step for step in plan if "enemies" in step]
    last = next(step for step in reversed(fights) if step["enemies"][0][0] == BOSS)
    first = fights[:next(number for number, step in enumerate(fights) if step["enemies"][0][1][1] < 0)]  # those above, where one learns it
    engine = spots["砸球引擎第一轮"]

    def back(number, to):
        spot = points[f"复活点 {number}"]
        return spot, math.atan2(to[0] - spot[0], to[2] - spot[2])

    def go(text, number, to, near=NEAR):
        spot = points[f"复活点 {number}"]
        return {"quest": TITLE, "go": text, "at": spot, "range": near, "back": back(number, to), "floor": spot[1] - 40}

    boss, rooms, middle = last["enemies"][0], {room: [] for room in ROOMS}, []
    free = sorted((name(thing), key) for key, thing in things.items() if EYE.match(name(thing)))
    for enemy in (enemy for _, group, *_ in last["help"] for enemy in group):
        if "SpiderEye" in enemy[0]:  # the plan had put them where their guards are
            label, key = free.pop(0)
            rooms[label[0]].append((enemy[0], tuple(missions.place(things[key])), missions.turn(things, things[key])))
        elif math.dist(boss[1][::2], enemy[1][::2]) < WIDE:
            middle.append(enemy)
        else:
            rooms[eyes[min(eyes, key=lambda spot: math.dist(spot, enemy[1]))]].append(enemy)
    above = next(enemy for step in first for enemy in step["enemies"] if enemy[0] == BOSS)
    learns = [enemy for step in first for enemy in step["enemies"] if enemy[0] != BOSS]
    below = boss[0], (engine[0], engine[1] + HIGH, engine[2]), boss[2]
    others = [[enemy for enemy in step["enemies"] if not any(kind in enemy[0] for kind in LEAVE)] for step in fights[len(first):] if step is not last]
    called = {name(thing): key for key, thing in things.items() if thing["Type"] in ("SceneModelEffect", "SceneEffect")}
    fires = [called[f"火焰特效{room}"] for room in ROOMS]
    smoke = [key for label, key in called.items() if "高温烟雾" in label]
    start, home = back(3, engine), back(9, engine)

    def hold(text, seconds, **more):
        return {"quest": TITLE, "hold": seconds, "text": text, "at": engine, "waves": [], "unmarked": True, **more}

    def round_(number):
        waves = [(wait, [enemy for enemy in rooms[room] if not number or "SpiderEye" not in enemy[0]]) for room, wait in ROOMS.items()]
        return [hold(overload.BRING, LONG, back=start if not number else home, waves=[wave for wave in waves if wave[1]],
                     base={"engine": engine, "from": [spots[one] for one in FROM[number]], "shows": [called["下场护罩"]]}),
                hold(EVACUATE, overload.LEFT + overload.BURNING, back=home, valve={"engine": engine, "fires": fires, "smoke": smoke})]

    def fight(eye, **more):
        return {"quest": TITLE, "fight": DESTROY, "enemies": [eye], "vents": True, **more}
    return [{**plan[0], "quest": TITLE, "go": ENTER}, go(ENTER, 1, points["复活点 2"]), go(ENTER, 2, above[1]),
            fight(above, back=back(2, above[1]), until=SHARES[0], help=[(0.97, learns[:2]), (0.94, learns[2:4]), (0.91, learns[4:])]),
            go(FOLLOW, 3, engine, FOLLOWS), *round_(0),
            fight(below, back=home, starts=SHARES[0], until=SHARES[1], help=[(0.8, others[0]), (0.7, middle)]), *round_(1),
            fight(below, back=home, starts=SHARES[1], help=[(0.45, others[1])])]
