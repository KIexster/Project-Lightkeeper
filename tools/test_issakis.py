"""Issakis: check weak spots with the prepared raid level and MonsterWeakSpotData."""
import os
import sys
import unittest.mock
from types import SimpleNamespace

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from simfight import check, done, session
import combat
import missions
import tabernacle
import walker

s = session()
s.dungeon = 200301
prefab = next(row["PrefabID"] for row in missions.script(200301).values()
              if row.get("Edit", {}).get("editName") == "至高监狱长")
spots = combat.weak_spots(prefab)
check("eleven targets and the core", set(spots) == {*tabernacle.SPOTS, tabernacle.CORE}, True)
boss = b"boss"
enemy = SimpleNamespace(eid=boss, prefab_id=prefab, walker=None)
s.fight, s.full[boss], s.monsters[boss], s.guids[boss] = [boss], 10000, 10000, 1
s.enemies.find = lambda eid: enemy
pending, states = [], []
s.later = lambda delay, step, action: pending.append(action)
s.set_attr = lambda eid, path, value: states.append(value)


def hit(name, amount):
    return s.acts.struck(boss, enemy, {combat.KEY_HIT_PART: spots[name]["activeBoneList"][0]}, amount)


for name in tabernacle.SPOTS:
    states.clear()
    s.acts.begin({"weak": [name], "until": 1 - tabernacle.SPOT})
    check("only the selected spot is open", s.acts.closed(boss) == set(spots) - {name}, True)
    check("the core is still closed", hit(tabernacle.CORE, 10000), 0)
    health = spots[name]["healthRate"] * s.full[boss]
    check("partial hit", hit(name, health / 2), 0)
    check("break stops at the next phase", hit(name, health), tabernacle.SPOT * s.full[boss])
    pending.pop()()
    check("late reveal cannot undo a break", states == [walker.BROKEN], True)

states.clear()
s.acts.begin({"weak": [tabernacle.SPOTS[0]], "until": 1 - tabernacle.SPOT})
pending.pop()()
check("intact spot opens normally", states == [walker.OPEN], True)
states.clear()
s.acts.begin({"core": tabernacle.CORE})
pending.pop()()
check("core opens", states == [walker.OPEN], True)
check("exposed core bonus", hit(tabernacle.CORE, 10), 10 * (1 + spots[tabernacle.CORE]["hitRatio"]))
check("leg now deals ordinary damage", hit(tabernacle.SPOTS[0], 10), 10)
falls = []
guest = session()
guest.arrived, guest.position = True, (1, 2, 3)
s.crew.guests = [guest]
s.combat.fall = lambda *back: falls.append(("host", back))
guest.combat.fall = lambda *back: falls.append(("guest", back))
plan = tabernacle.story(200301)
rounds = [(i, step) for i, step in enumerate(plan) if "weak" in step]
check("two weak phases", len(rounds), 2)
check("both rooms in each round, not in the same order", [step["intel"][0] for step in plan if "intel" in step] == ["A", "B", "B", "A"], True)
lines = {}
for i, step in rounds:
    s.acts.begin({})
    check("he stands in the arena, not behind its wall", all(-15 < next(iter(one["enemies"]))[1][2] < -8 for one in plan[i:i + 2]), True)
    falls.clear()
    lines.clear()  # node -> what it says. Taking away one that is not there is an error of the client, and of this test

    def set_attr(eid, path, value, *args):
        if path[0] == "Task_taskUIControlNodes":
            if value is None:
                del lines[path[1]]
            else:
                lines[path[1]] = value["startDataJs"]["bbList"][0]["nodeDesc"]
        else:
            states.append((path[1], value))
    s.set_attr = set_attr
    guest.set_attr = None  # the guests have each line of the host (Crew.set): one of their own would be there twice
    for read in plan[i - 6:i]:
        for _ in range(2 if "intel" in read else 1):  # once more begun, it shows the same
            s.acts.begin({key: read[key] for key in ("intel",) if key in read})
    first, second = s.acts.intel.values()
    check("each screen shows one of its own half", all(spot in tabernacle.SCREENS[room][1] for room, spot in s.acts.intel.items()), True)
    names = [tabernacle.POSITIONS[spot] for spot in (first, second)]
    check("two rooms show two different spots, and one line says both", first != second and list(lines.values()) == [
        f"Seen from the front: {names[0]} and {names[1]}."], True)
    s.back = step["back"]
    s.acts.begin(step)
    check("only these two are open in the arena", s.acts.closed(boss) == set(spots) - {first, second}, True)
    wrong = next(name for name in tabernacle.SPOTS if name not in (first, second))
    s.monsters[boss] = step["starts"] * s.full[boss]
    hit(wrong, 10)
    states.clear()
    pending.pop()()
    check("both glow", states == [(first, walker.OPEN), (second, walker.OPEN)], True)
    check("they are told what to hit", list(lines.values()) == [f"Hit both weak spots: {names[0]} and {names[1]}."], True)
    hit(tabernacle.CORE, 10)
    hit(wrong, 0)
    s.acts.struck(boss, enemy, {combat.KEY_HIT_PART: "unknown"}, 10)
    check("no penalty before reveal or for unrelated hits", len(falls), 0)
    check("wrong target cannot hurt the boss", hit(wrong, 10), 0)
    check("both players fall at the arena", falls == [("host", tuple(s.back)), ("guest", tuple(s.back))], True)
    s.monsters[boss] -= hit(second, 10000)  # in any order
    check("after one of them he is not open yet", step["until"] * s.full[boss] < s.monsters[boss] < step["starts"] * s.full[boss], True)
    check("now only the other one is to be hit", list(lines.values()) == [f"Hit the weak spot: {names[0]}."], True)
    check("nothing more comes from the same spot", hit(second, 10000), 0)
    check("and it is no mistake", len(falls), 2)
    s.monsters[boss] -= hit(first, 10000)
    check("with the second he is", abs(s.monsters[boss] - step["until"] * s.full[boss]) < 1e-6, True)
    hit(wrong, 10)
    check("late hit after the break is harmless", len(falls), 2)
    s.acts.begin(plan[i + 1])
    check("no line is left, and the next round has new ones", list(lines) == [tabernacle.CLOCK] and not s.acts.intel, True)
    pending.clear()
s.set_map = lambda eid, name, value: states.append((eid, name, value))
s.acts.scene, s.guids[b"screen"] = {"key": b"screen"}, 2
states.clear()
s.acts.begin({"intel": ("A", "key", {"RF": 5})})
check("the screen marks it", states == [(b"screen", "partStates", {5: tabernacle.SHOWN})], True)
check("after one room they are told where to go", "hall" in lines[s.acts.clue.node], True)
s.acts.forget()  # they leave the mission
s.acts.forget()
check("only the line that is there is taken away", not any("Intel" in node for node in lines), True)
cores = [step for step in tabernacle.story(200301) if "core" in step]
warnings, wounds = [], []
s.show_fight = warnings.append
s.combat.wound = lambda *args: wounds.append("host")
guest.combat.wound = lambda *args: wounds.append("guest")
for i, step in enumerate(cores):
    pending.clear()
    wounds.clear()
    warnings.clear()
    s.position = step["back"][0]
    guest.position = (s.position[0], s.position[1] + 3, s.position[2])
    s.landed, guest.landed = False, True
    s.acts.begin(step)
    # Run the wave timer independently of the boss bar and weak spot timers.
    warn = pending.pop()
    pending.clear()
    warn()
    check("say first that it comes", warnings == ["Arc wave is coming."] and not wounds, True)
    pending.pop(0)()
    check("then when to jump", warnings[1:] == [tabernacle.JUMP] and not wounds, True)
    pending.pop(0)()
    check("a jump is safe, a low platform only in round one", wounds == (["guest"] if i else []), True)
    check("restore the core objective", warnings[-1] == step["fight"], True)
    s.landed, guest.landed = True, False
    pending.pop(0)()
    pending.pop(0)()
    pending.pop(0)()
    check("the next wave hits the grounded player", wounds[-1] == "host", True)
    pending.pop(0)()
    s.acts.begin({})
    before = list(wounds)
    pending.pop(0)()
    check("no wave after the phase ends", wounds == before and not pending, True)

# He stands at the sides until his circuit breakers there are broken
steps = [step for step in tabernacle.story(200301) if "stage" in step]
check("left and right, in both rounds", ["breaks" in step for step in steps] == [False, True] * 4, True)
check("two breakers at each side", [len(step["breaks"]) for step in steps if "breaks" in step] == [2] * 4, True)
sides = [step["stage"][1] for step in steps]
check("the same place for both steps of a side", sides[::2] == sides[1::2] and sides[0] != sides[2], True)
check("his waves are higher in the second round", [step["stage"][3] for step in steps] == [2.0] * 4 + [5.0] * 4, True)
timers, made, gone, shown, nodes = [], [], [], {}, []
s.later = lambda seconds, step, what: timers.append((seconds, what))
s.show_fight = lambda text: None
s.set_map = lambda *args: None
s.remove_entity = lambda eid: (gone.append(eid), s.guids.pop(eid, None))


def reinforce(group):
    made.append(group)
    eid = b"issakis%d" % len(made)
    s.guids[eid] = 1
    s.helpers.append(eid)


def passes(seconds):
    """The newest timer of that length."""
    next(what for wait, what in reversed(timers) if wait == seconds)()


def says(who):
    def told(eid, path, value, *args):
        if value is None:
            nodes.remove((who, path[-1]))  # the client reports an error for one that is not there
        else:
            nodes.append((who, path[-1]))
        shown["host"] = shown["guest"] = value and value["startDataJs"]["bbList"][0]["nodeDesc"]
    return told


s.reinforce, s.helpers, s.set_attr, guest.set_attr = reinforce, [], says("host"), None  # as in the game: what the host has, the guests have (Crew.set)
s.fight = []
first, second, other = steps[:3]
base = first["back"][0]
s.position, guest.position = base, first["stage"][1]
s.acts.stand(first)
check("both are warned first", [shown[who] for who in ("host", "guest")] == [tabernacle.LOOKS_OUT] * 2 and not made, True)
s.acts.step = first
falls.clear()
passes(tabernacle.LANDS)
check("only who stands under him dies", falls == [("guest", first["back"])], True)
boss = s.acts.stage.boss
check("he is there, and no helper whom the next step takes away", (len(made), s.helpers, shown["host"]) == (1, [], None), True)
check("no hit does anything to him", s.acts.struck(boss, enemy, {"hit": True}, 100.0), 0.0)
wounds.clear()
s.landed, guest.landed, guest.position = True, True, (base[0], base[1] + 3, base[2])
passes(tabernacle.EVERY - tabernacle.WARNING)
check("they are told that it comes", shown["guest"] == "Arc wave is coming." and not wounds, True)
passes(tabernacle.WARNING - tabernacle.AHEAD)
check("they are told to jump", shown["guest"] == tabernacle.JUMP and not wounds, True)
passes(tabernacle.AHEAD)
check("a low wave misses who stands higher", wounds == ["host"] and shown["host"] is None, True)
passes(tabernacle.EVERY - tabernacle.WARNING)
old = timers[-1][1]
s.acts.stand(second)
s.acts.step = second
check("no warning stays when the step changes before the wave", shown["host"] is None and not nodes, True)
check("he stays for the breakers", s.acts.stage.boss == boss and not gone, True)
count = len(timers)
old()
check("the clock of the step before is over", len(timers), count)
s.acts.stand(other)
check("then he goes to the other side", gone == [boss] and s.acts.stage.boss is None and s.acts.stage.spot == other["stage"][1], True)
s.acts.step = other
passes(tabernacle.LANDS)
last = s.acts.stage.boss
s.acts.stand({})
check("and is gone from there when he goes to the middle", gone == [boss, last] and s.acts.stage is None, True)
s.acts.issakis_clock = False
for _ in range(2):
    tabernacle.clear_clock(s)
s.acts.step, s.show_fight = cores[0], lambda text: None
nodes.clear()
tabernacle.waves(s.acts, boss)
for _ in range(2):
    tabernacle.clear_clock(s)  # he dies, and the step ends
check("no line is left on their screens", nodes == [], True)

# The harder form: three in a row, for him at the side and for him in the middle
check("a jump of a second fits between two of them", tabernacle.NEXT > 1.2, True)
for what in ("side", "middle"):
    told, hits, clock = [], [], []
    with unittest.mock.patch.object(tabernacle, "sweep", lambda session, high: hits.append((round(now[0], 2), high))):
        now, plan = [0.0], []
        s.later = lambda seconds, step, act: plan.append((now[0] + seconds, act))
        s.acts.step = {**cores[0], "row": tabernacle.ROW, "wave": tabernacle.TALL}
        if what == "side":
            s.acts.stage = stage = tabernacle.Stage(s.acts, "x", (0.0, 0.0, 0.0), 0.0, tabernacle.TALL, tabernacle.ROW)
            stage.boss, stage.tell = boss, lambda text: told.append(text) or clock.append((now[0], text))
            stage.goes_on()
        else:
            s.show_fight, s.fight, s.monsters[boss] = lambda text: told.append(text) or clock.append((now[0], text)), [boss], 100.0
            tabernacle.waves(s.acts, boss)
        while plan and now[0] < 2 * tabernacle.EVERY + 4:
            plan.sort(key=lambda one: one[0])
            now[0], act = plan.pop(0)
            act()
    first, gap = tabernacle.EVERY, tabernacle.NEXT
    after = first + 2 * gap + tabernacle.EVERY
    check(f"{what}: three waves, then a pause", [at for at, _ in hits][:5] == [first, first + gap, first + 2 * gap, after, after + gap], True)
    check(f"{what}: tall ones", {high for _, high in hits} == {s.acts.step["back"][0][1] + tabernacle.TALL}, True)
    jumps = [at for at, text in clock if text and "Jump" in text]
    check(f"{what}: to jump is said just before each", len(jumps) > 3 and all(
        abs(hit - at - tabernacle.AHEAD) < 0.01 for at, (hit, _) in zip(jumps, hits)), True)
    check(f"{what}: each one is said", [text for text in told if text and "Jump" in text][:4] == [f"Arc wave {k} of 3! Jump now!" for k in (1, 2, 3, 1)], True)
s.acts.stage = None
done()
