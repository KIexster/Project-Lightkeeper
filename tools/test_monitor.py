"""The operation of the key and its great eye (server/monitor.py): python -I tools/test_monitor.py [TABLES]
It needs runtime/levels, too."""
import collections
import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
import missions  # noqa: E402
import combat  # noqa: E402
import monitor  # noqa: E402
import orbs  # noqa: E402
import overload  # noqa: E402
import walker  # noqa: E402

DUNGEON = 210601
if not missions.script(DUNGEON):
    sys.exit("No level script of 210601 in runtime/levels: tools/gamedata.py makes it.")


overload.time = orbs.time = simfight.Time()


def check(name, got, want):
    simfight.check(name, float(got), float(want))


def everybody(step):
    return [*step.get("enemies", ()), *(enemy for _, group, *_ in step.get("help", step.get("waves", ())) for enemy in group)]


plan, script = missions.plan(DUNGEON), missions.script(DUNGEON)
fights, bases = [step for step in plan if "fight" in step], [step for step in plan if "base" in step]
once = [step for step in plan if step not in (bases[1], *fights[2:])]
who = collections.Counter(enemy[0] for step in once for enemy in everybody(step)) + collections.Counter(
    enemy[0] for enemy in everybody(fights[2]) if enemy[0] != monitor.BOSS)
listed = {kind: number for kind, number in missions.listed(DUNGEON).items() if number and not any(one in kind for one in monitor.LEAVE)}
check("everybody of the game's list, but those with containers, and nobody else", {k: v for k, v in who.items() if v} == listed, True)
check("the order of the video", [next(kind for kind in ("go", "base", "valve", "fight") if kind in step) for step in plan] == [
    "go", "go", "go", "fight", "go", "base", "valve", "fight", "base", "valve", "fight"], True)
check("its health", [(step.get("starts", 1), step.get("until", 0)) for step in fights] == [(1, 0.85), (0.85, 0.6), (0.6, 0)], True)
check("the objectives are the game's", all("Primary1_Prison_Key" in (step.get("go") or step.get("fight") or step["text"]) for step in plan), True)
check("places that courses.py can use as keys", all(isinstance(enemy[1], tuple) for step in plan for enemy in everybody(step)), True)
check("nine eyes at the walls, and only in the first round", [sum("SpiderEye" in enemy[0] for enemy in everybody(step)) for step in bases] == [9, 0], True)
for step in bases:
    check("six places for those with containers, two in each room, far from the base", [len(step["base"]["from"]), min(
        monitor.math.dist(spot, step["base"]["engine"]) for spot in step["base"]["from"]) > 30] == [6, True], True)
check("the eye hangs above its base", fights[1]["enemies"][0][1][1] - bases[0]["base"]["engine"][1], monitor.HIGH)

# ---- a round: containers into the base ----
session = simfight.session()
session.dungeon, session.space_id, calls = DUNGEON, "the operation", []
session.create_in_space = lambda *what, **_: f"thing{id(what)}".encode()
session.remove_entity = lambda eid: None
session.later = lambda wait, step, what: calls.append((wait, what))
told = []
session.entity_call = lambda *what, **_: told.append(what[:2])


def run():
    """What was to come later comes, but for those who look all the time."""
    now, calls[:] = [what for _, what in calls if getattr(what, "__name__", "") not in ("look", "watch")], []
    for what in now:
        what()


acts = session.acts
came = []


def reinforce(group):
    for enemy in group:
        came.append(enemy)
        session.helpers.append(f"helper{len(came)}".encode())


session.helpers, session.reinforce = [], reinforce
base = acts.simulation = overload.Base(acts, bases[0]["base"])
base.begin()
check("who is alone needs four", base.need, 4)
check("three come, one in each room", len({enemy[1] for enemy in came}), 3)
held = []
session.held = lambda: held.append(1)
Enemy = collections.namedtuple("Enemy", "eid pos")
for number in range(4):
    check("no container yet", len(base.eyes), 0)
    base.gone(Enemy(f"helper{number + 1}".encode(), came[number][1]))
    base.gone(Enemy(b"somebody else", (0, 0, 0)))
    check("he leaves one", len(base.eyes), 1)
    one = base.eyes[0]
    one.land((0.0, 0.0, 0.0))
    check("thrown elsewhere it lies there", [len(base.eyes), base.count] == [1, number], True)
    one.land(tuple(base.goal))
    check("into the base", base.count, number + 1)
    run()
check("the round is over", len(held), 1)
check("nobody comes any more", len(came), 6)
base.leave()

# ---- the emissions ----
session.position, hurts = (base.goal[0] + 50, base.goal[1], base.goal[2]), []
session.combat.wound = lambda enemy, damage, skill: hurts.append(damage)
acts.set = lambda key, state, **_: None
valve = acts.motraks = overload.Valve(acts, plan[6]["valve"])
valve.begin()
check("first a message", told[-1][1] == overload.VALVE, True)
check("there is time to get out", len(hurts), 0)
valve.since -= overload.LEFT + 1
valve.look()
check("then it burns in the rooms", len(hurts), 1)
session.position = tuple(base.goal)
valve.look()
check("not in the middle", len(hurts), 1)

# ---- the eye ----
boss = b"motraks"
session.fight, session.full, session.monsters, states = [boss], {boss: 1000.0}, {boss: 1000.0}, {}
session.guids[boss] = 7
found = collections.namedtuple("Found", "prefab_id")(monitor.BOSS)
session.enemies.find = lambda eid: found if eid == boss else None
session.set_attr = lambda eid, path, state, *_: states.update({path[1]: state})
eye = acts.motraks = overload.Eye(acts)
eye.begin()
core, vents = {combat.KEY_HIT_PART: overload.CORE}, [name for name in combat.weak_spots(monitor.BOSS) if name.startswith(overload.VENT)]
check("nine vents", len(vents), 9)
check("its shield lets little through", eye.struck(boss, found, core, 100.0), 40)
check("all its weak spots are shut", len(eye.closed(boss)), len(combat.weak_spots(monitor.BOSS)))
check("not those of others", eye.closed(b"other") is None and eye.struck(b"other", found, core, 100.0) == 100.0, True)
eye.until = 0.0
eye.look()
check("it gives off heat", [eye.part == "heat", told[-1][1] == overload.HEATS, sum(states[name] == walker.OPEN for name in vents)] == [True, True, 9], True)
check("immune but for the vents", eye.struck(boss, found, core, 100.0), 0)
eye.until = 0.0
eye.look()
check("too slow: it has recovered", [eye.part, *(one[1] for one in told[-2:])] == ["captures", overload.RECOVERED, overload.CAPTURES], True)
eye.until = 0.0
eye.look()
for name in vents[:eye.enough]:
    check("still hot", eye.part == "heat", True)
    eye.struck(boss, found, {combat.KEY_HIT_PART: name}, 1.5)
    eye.struck(boss, found, {combat.KEY_HIT_PART: name}, 1.5)
check("three broken vents weaken it for somebody alone", [eye.part, told[-1][1], states[overload.CORE]] == ["weak", overload.WEAKENED, walker.OPEN], True)
check("now everything hurts it", eye.struck(boss, found, core, 100.0), 100)
check("something that kills it in any case", eye.struck(boss, found, None, 100.0), 100)
eye.until = 0.0
eye.look()
check("and it begins again", [eye.part, states[overload.CORE]] == ["captures", walker.SHUT], True)
simfight.done()
