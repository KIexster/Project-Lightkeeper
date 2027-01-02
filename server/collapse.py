"""The operation "Legion Vault" (dungeon 210701) and Ogrom the Cursed, whom one meets twice.
From two videos (https://www.youtube.com/watch?v=1jeGnc8ymRY, https://www.youtube.com/watch?v=zHTdmF0fnEw; searched on 2027-01-01) and the texts of the
level script: one touches a remnant, which opens the vault, and goes to the chests in it; then, twice: four remnants have to light the braziers of a hall
(remnants.py), soldiers come, then two guards, and in the arena behind it Ogrom can be hurt when four more remnants have lit the brazier in its middle.
From the level script: the ways of the remnants, the respawn points beside them, the groups, the doors and the floors.
Ours: which groups are there from the beginning, when the "mutants" of the arenas come, and that one is put at the beginning of each way and into the
vault's dream: in the game one is thrown there."""
import math
import re

import courses
import missions
import prologue
import remnants

LINE = "game_Gauntlet_Stiletto_Collapse_0"  # Njorun says it
TEXT = "TID_ETS_Primary2_Seduction_Collapse.Mission_NOD.{}.Data.bbList.{}.nodeDesc".format
TOUCH, PLUNDER = TEXT("32HWhEnPBhgod6xfQfgSWa", 0), TEXT("CV4Rckve3SScrNYvQTxEYo", 0)
STAGE, SIDE, ORB = "复活点 (阶段)", "特殊阶段复活点", "阿罕卡拉幻影"
DOWN, UP = {"Status_state": prologue.SHUTTER_DOWN}, {"Status_state": prologue.SHUTTER_UP}
SHOWN = 14.0  # metres: a point of a remnant's way so near to a respawn point beside it is one where it waits
PATIENCE = 900  # seconds, then it goes on although not every brazier burns
ABYSS, PIT = -8.0, 10.0  # below that one has fallen; so far below the floor of an arena, which has a pit under it
HELP = 0.5  # of his health: then the "mutant" of the arena comes


class Way:
    """What the two have for themselves: the words of their steps, the beginning, the respawn points beside the remnants, who is there from the
    beginning, and the waves."""
    def __init__(self, number, light, soldiers, central, start, sides, hall, arena, first, *waves):
        self.number, self.start, self.sides, self.hall, self.arena, self.first, self.waves = number, start, sides, hall, arena, first, waves
        self.light, self.soldiers, self.guard = TEXT(light, 0), TEXT(soldiers, 0), TEXT(soldiers, 1)
        self.central, self.defeat = TEXT(central, 0), TEXT(central, 1)


WAYS = (
    Way(1, "DHXFmTQvVfsdLDnwNBNwV4", "rMc69ashDFmoRYzmrUtor6", "aDRZCK4pBpLatFFadSfEBH", "2", ((1, 2), (3, 4), (5, 6)), "4", "5",
        r"蝎型炮台|刷怪笼1-(Head巨像|狙击|十夫长|百夫长.前)", r"刷怪笼1-(前面军团|盾兵|Head十夫长)|变异1", r""),
    Way(2, "soeqTtiVhiXw99exXbYNKb", "z85fUDiybxa7wbwFW3C6cB", "dsZowbMaj6wrATrqGSbZTf", "6", ((1, 2), (3, 4), (5, 6)), "8", "9",
        r"蝎型炮台|方向2蝎型炮台|刷怪笼2-(狙击|百夫长中)", r"刷怪笼2-(军团|盾兵|百夫长.$|Head巨像)", r""))


def name(thing):
    return (thing.get("Edit") or {}).get("editName") or ""


def story(plan, things):
    """The course of the operation (missions.plan), as in the videos."""
    keys = {}
    for key, thing in things.items():
        if missions.place(thing):
            keys.setdefault(name(thing), key)
    groups = [(name(thing), missions.place(thing)) for thing in things.values() if thing["Type"] in ("BatchSpawn", "Monster") and missions.place(thing)]
    who = [(min(groups, key=lambda group: math.dist(group[1], enemy[1]))[0], enemy) for step in plan for enemy in step.get("enemies", ())]
    fight = next(step for step in plan if "enemies" in step)

    def spot(called):
        return tuple(missions.place(things[keys[called]]))

    def back(called, towards):
        at, ahead = spot(called), spot(towards)
        return at, math.atan2(ahead[0] - at[0], ahead[2] - at[2])

    def guards(way):
        """The Colossus nearest to each of the two places where the guards come."""
        found = []
        for number in (1, 2):
            at = spot(f"勇士{way.number}-{number}")
            found.append(min((enemy for _, enemy in who if "Colossus" in enemy[0] and enemy not in found), key=lambda enemy: math.dist(enemy[1], at)))
        return found

    def waits(way, number):
        """The points at which a remnant waits: those beside the respawn points. Between them it is high above an abyss."""
        points = [spot(f"{ORB}{way.number}-{number}"), *(stop["Property"]["pos"] for stop in things[keys[f"{ORB}{way.number}-{number}"]]["MovingEnt"]["destPositions"])]
        found = []
        for pair in way.sides:
            places = [spot(f"{SIDE}{way.number}-{side}") for side in pair]
            near = {at: min(math.dist(point, place) for place in places) for at, point in enumerate(points)}
            best = min(near, key=near.get)
            if near[best] < SHOWN:
                found.append(0 if best < 2 and not found else best)
        return tuple(found)

    opening = f"{ORB}0-1"
    steps = [plan[0], {
        "hold": courses.LONG, "text": TOUCH, "at": spot(opening), "waves": [], "back": plan[0]["back"], "floor": spot(opening)[1] - 40,
        "sets": [(keys["门0"], DOWN)], "remnants": {"ways": {keys[opening]: ((0,), keys["火盆火焰特效0"])}}}, {
        "go": PLUNDER, "at": spot("开场假宝箱1"), "range": 5, "back": plan[0]["back"], "floor": spot(opening)[1] - 40, "sets": [(keys["门0"], UP)]}]
    for way in WAYS:
        one = way.number
        here = [(group, enemy) for group, enemy in who if (enemy[1][0] > -60) == (one == 1)]
        boss = next(enemy for _, enemy in here if "GP_Collapse" in enemy[0])
        two, center = guards(way), spot(f"Boss火盆火焰特效{one}")
        hall = [(group, enemy) for group, enemy in here if enemy is not boss and enemy not in two]
        late = [enemy for _, enemy in hall if math.dist(enemy[1], center) < 30]
        hall = [(group, enemy) for group, enemy in hall if enemy not in late]
        first = [enemy for group, enemy in hall if re.match(way.first, group)]
        hall = [(group, enemy) for group, enemy in hall if enemy not in first]
        start = back(STAGE + way.start, f"{SIDE}{one}-{way.sides[0][0]}")
        doors = [(keys[f"门{one}-{number}"], state) for state in (DOWN, UP) for number in (1, 2)]
        lanes = {keys[f"{ORB}{one}-{number}"]: (waits(way, number), keys[f"火盆火焰特效{one}-{number}"]) for number in range(1, 5)}
        backs = [back(f"{SIDE}{one}-{pair[0]}", f"{SIDE}{one}-{after[0]}") for pair, after in zip(way.sides, way.sides[1:])]
        backs.append(back(f"{SIDE}{one}-{way.sides[-1][0]}", STAGE + way.hall))
        steps.append({"hold": PATIENCE, "text": way.light, "at": spot(f"{ORB}{one}-1"), "waves": [], "take": start, "back": start, "floor": ABYSS, "around": first,
                      "sets": [*doors[:2]], "lines": [(2.0, LINE + str(one - 1))], "remnants": {"ways": lanes, "backs": backs}})
        home = back(STAGE + way.hall, f"门{one}-1")
        for number, pattern in enumerate(way.waves):
            wave = [enemy for group, enemy in hall if re.match(pattern, group)]
            hall = [(group, enemy) for group, enemy in hall if enemy not in wave]
            steps.append({**fight, "fight": way.soldiers, "enemies": wave, **({"back": home, "floor": ABYSS} if not number else {})})
        steps.append({**fight, "fight": way.guard, "enemies": two})
        arena, floors = back(STAGE + way.arena, f"火盆{one}"), [keys[f"破碎动画地板{one}-{number}"] for number in (1, 2, 3)]
        below = arena[0][1] - PIT
        steps.append({"go": way.central, "at": arena[0], "range": 12, "back": home, "floor": below,
                      "sets": [*doors[2:], *((floor, remnants.WHOLE) for floor in floors), (keys[f"火盆{one}"], None)],
                      "remnants": {"ways": {keys[f"{ORB}{one}-{number}"]: ((), keys[f"Boss火盆火焰特效{one}"]) for number in range(5, 9)}, "alone": True}})
        steps.append({**fight, "fight": way.central, "enemies": [boss], "back": arena, "floor": below, **({"help": [(HELP, late)]} if late else {}),
                      **({"cries": [(0.0, LINE + "2")]} if one == len(WAYS) else {}),
                      "remnants": {"rounds": [[keys[f"输出幻影{3 * (one - 1) + turn}-{number}"] for number in range(1, 5)] for turn in (1, 2, 3)],
                                   "fire": keys[f"Boss火盆火焰特效{one}"], "area": keys[f"区域buff{one}"], "floors": floors, "text": way.defeat}})
    return steps
