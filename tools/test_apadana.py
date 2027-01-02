"""The bosses of the strike "Apadana" (server/apadana.py): python -I tools/test_apadana.py [TABLES]
It needs runtime/levels, too."""
import collections
import math
import os
import sys
import types
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
import apadana  # noqa: E402
import combat  # noqa: E402
import courses  # noqa: E402
import missions  # noqa: E402
import walker  # noqa: E402

DUNGEON = 300701
if not missions.script(DUNGEON):
    sys.exit("No level script RSS6 in runtime/levels: tools/gamedata.py makes it.")


def check(name, got, want):
    simfight.check(name, float(got), float(want))


def everybody(step):
    return [*step.get("enemies", ()), *(enemy for _, group, *_ in (*step.get("help", ()), *step.get("wards", ())) for enemy in group)]


plan = missions.plan(DUNGEON)
fights = [step for step in plan if "fight" in step]
who = collections.Counter(enemy[0] for step in fights for enemy in everybody(step))
wrong = {kind: (who[kind], number) for kind, number in {**dict.fromkeys(who, 0), **missions.listed(DUNGEON)}.items() if who[kind] != number}
print("not as in the game's list:", wrong)
check("everybody of the game's list, and nobody else", len(wrong), 0)
places = [(kind, place) for step in fights for kind, place, *_ in everybody(step)]
check("somebody in each fight", all(step["enemies"] for step in fights), True)
check("nobody twice in one place", len(places), len(set(places)))


def fight(word):
    return next(step for step in fights if any(word in enemy[0] for enemy in step["enemies"]))


captain, shadow, tentacles = fight("MiniBoss"), fight("Boss_Shadow"), next(step for step in fights if "stands" in step)
check("the captain is the first of his fight: only of him are shares asked", "MiniBoss" in captain["enemies"][0][0], True)
check("six keepers protect him", sum(len(group) for _, group, _ in captain["wards"]), 6)
check("all at once, when he has half of his health", [ward[0] for ward in captain["wards"]] == [0.5], True)
check("the shadow has 20 helpers", sum(len(group) for _, group in shadow["help"]), 20)
check("the boss watches his tentacles", tentacles["stands"][0][0].endswith("BFG_Boss"), True)
check("and is the last fight", plan[-1]["enemies"][0][0].endswith("BFG_Boss"), True)
# the palace and its illusion 234 metres above it
ups = [number for number, step in enumerate(plan) if step.get("go") == apadana.ENTER]
downs = [number for number, step in enumerate(plan) if "breaks" in step]
check("four rifts and three crystals, in turn", [*sorted(ups + downs)] == [one for pair in zip(ups, [*downs, 1e9]) for one in pair if one < 1e9] and len(ups) == 4, True)
high, side = False, []
for number, step in enumerate(plan):
    if "take" in step:
        check(f"step {number}: one is taken only by a rift or a crystal", number - 1 in ups + downs, True)
        high = not high
    at = step["at"] if "at" in step else step["enemies"][0][1]
    side.append((at[1] > 400) == high)
    if "back" in step:
        side.append((step["back"][0][1] > 400) == high)
        check(f"step {number}: where he comes back is no abyss", step["floor"] < step["back"][0][1], True)
check("every place, and where one comes back, is on the side where one is", all(side), True)
for number in ups:
    there, pad = plan[number + 1]["take"][0], plan[number]["at"]
    check(f"step {number}: the rift is lit, and gone after it", plan[number]["sets"][0][1]["Status_state"] == 258 and all(state == -1 for _, state in plan[number + 1]["sets"]), True)
    check(f"step {number}: the client can load the ground there before", plan[number]["sets"][0][1]["targetPos"] == list(there), True)
    check(f"step {number}: one comes out above it", math.dist(there[::2], pad[::2]) < 13 and there[1] - pad[1] > 230, True)
for number in downs:
    thing = plan[number]["breaks"][0][0]
    check(f"step {number}: the client hears how far the crystal takes one", {"pos", "teleportScreenEffect"} <= {*courses.LOOKS} & missions.script(DUNGEON)[thing]["Property"].keys(), True)
    there, thing = plan[number + 1]["take"][0], plan[number]["at"]
    check(f"step {number}: one comes out below the crystal", math.dist(there[::2], thing[::2]) < 0.1 and abs(thing[1] - there[1] - 234.1) < 0.1, True)
order = [next(number for number, step in enumerate(plan) if step is one) for one in (captain, shadow, tentacles)]
check("in this order", order == sorted(order), True)
# the captain, in a session: nothing hurts him while the six keepers live
session = simfight.session()
session.protected = []
session.enemies.find = lambda eid: eid
session.strikes.protect = lambda enemy, on: session.protected.append(on)
session.reinforce = lambda enemies: session.helpers.extend([f"{len(session.helpers) + number:016d}".encode() for number in range(len(enemies))])
boss = b"boss000000000000"
session.fight, session.helpers, session.full[boss], session.monsters[boss] = [boss], [], 100.0, 100.0
acts = session.acts
acts.step, acts.wards, acts.cries = captain, list(captain["wards"]), []
check("a great blow stops at half", acts.hurt(boss, 1.0), 50)
check("the six are there, and he is protected", session.protected[-1] and len(acts.guards) == 6, True)
acts.guards.clear()
check("after the last ones he can die", acts.hurt(boss, 0.0), 0)
# the eyes of a tentacle: only the one at its top is open
session = simfight.session()
made = {}
create, session.create_in_space = session.create_in_space, lambda kind, props, place: made.update(props) or b"a tentacle"
eid = session.create_monster(apadana.TENTACLE, (0.0, 0.0, 5.0), 0.0, 1000.0)
session.create_in_space = create
states = {name: spot["state"] for name, spot in made["WeakSpot_weakSpotData"].items()}
eye = combat.EYE[apadana.TENTACLE]
check("one eye is open", [name for name, state in states.items() if state == walker.OPEN] == [eye], True)
check("the six others are shut", len(combat.shut(apadana.TENTACLE)), 6)
enemy = types.SimpleNamespace(prefab_id=apadana.TENTACLE)
bones = combat.weak_spots(apadana.TENTACLE)


def costs(name):
    return session.acts.struck(eid, enemy, {combat.KEY_HIT_PART: bones[name]["activeBoneList"][0]} if name else None, 10.0)


check("a shot into the open eye", costs(eye), 60)
check("into a shut one", costs("GH2_Ahamkara_Tentacle_WS1"), 10)
check("something that is no shot", costs(None), 10)
simfight.done()
