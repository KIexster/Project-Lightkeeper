"""The operation "Legion Vault" with its remnants and Ogrom (server/collapse.py, remnants.py): python -I tools/test_collapse.py [TABLES]
It needs runtime/levels, too."""
import collections
import math
import os
import sys
import types
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
import collapse  # noqa: E402
import courses  # noqa: E402
import missions  # noqa: E402
import remnants  # noqa: E402

DUNGEON = 210701
if not missions.script(DUNGEON):
    sys.exit("No level script of 210701 in runtime/levels: tools/gamedata.py makes it.")


def check(name, got, want):
    simfight.check(name, float(got), float(want))


def everybody(step):
    return [*step.get("enemies", ()), *step.get("around", ()), *(enemy for _, group in step.get("help", ()) for enemy in group)]


remnants.time = simfight.Time()  # it came after simfight
script, plan = missions.script(DUNGEON), missions.plan(DUNGEON)
who = collections.Counter(enemy[0] for step in plan for enemy in everybody(step))
check("everybody of the game's list, and nobody else", who == collections.Counter(missions.listed(DUNGEON)), True)
check("somebody in each fight", all(step["enemies"] for step in plan if "fight" in step), True)
check("the same order for both ways, as in the videos", [["hold" in step, "go" in step, "fight" in step] for step in plan[3:9]] == [
    ["hold" in step, "go" in step, "fight" in step] for step in plan[9:15]], True)
check("nothing after the second Ogrom", len(plan), 15)
pushes, ogroms = [plan[3], plan[9]], [plan[8], plan[14]]
for push in pushes:
    ways = push["remnants"]["ways"]
    check("four remnants light four braziers", len(ways) == 4 and len({flame for _, flame in ways.values()}) == 4, True)
    for key, (stops, _) in ways.items():
        points = [missions.place(script[key]), *(stop["Property"]["pos"] for stop in script[key]["MovingEnt"]["destPositions"])]
        check("each waits three times", len(stops) == 3 and stops[0] == 0 and sorted(stops) == [*stops], True)
        check("beside a respawn point each time", all(
            abs(points[stop][2] - spot[2]) < 12 and abs(points[stop][1] - spot[1]) < 5 for stop, (spot, _) in zip(stops, push["remnants"]["backs"])), True)
        check("the last one is before the brazier", stops[-1] < len(points) - 1, True)
for step in (plan[6], plan[12]):
    check("two guards, both Colossi", [("Colossus" in enemy[0]) for enemy in step["enemies"]] == [True, True], True)
for step in ogroms:
    what = step["remnants"]
    check("Ogrom is alone at first", len(step["enemies"]) == 1 and "GP_Collapse" in step["enemies"][0][0], True)
    check("three sets of four remnants", [len(one) for one in what["rounds"]] == [4, 4, 4] and len({key for one in what["rounds"] for key in one}) == 12, True)
    fire = missions.place(script[what["fire"]])
    check("all of them end in the brazier", all(math.dist(script[key]["MovingEnt"]["destPositions"][-1]["Property"]["pos"], fire) < 4 for one in what["rounds"] for key in one), True)
    check("where one comes back is above the pit", step["floor"] < step["back"][0][1] - 4.5, True)


# ---- the remnants, in a session ----
class Loop:
    """What happens later, by the clock of simfight."""
    def __init__(self):
        self.calls = []

    def call_later(self, wait, what, *args):
        self.calls.append((simfight.clock[0] + wait, len(self.calls), what, args))

    def run(self, seconds):
        end = simfight.clock[0] + seconds
        while due := [one for one in self.calls if one[0] <= end]:
            first = min(due, key=lambda one: one[0])
            self.calls.remove(first)
            simfight.clock[0] = max(simfight.clock[0], first[0])
            first[2](*first[3])
        simfight.clock[0] = end


def arena(step):
    """A session in which these remnants are there, and a loop."""
    loop = Loop()
    remnants.asyncio = types.SimpleNamespace(get_running_loop=lambda: loop)
    session = simfight.session()
    session.dungeon, session.step, session.held_ = DUNGEON, 0, 0
    session.later = lambda wait, number, what: loop.call_later(wait, lambda: session.step == number and what())
    session.held = lambda: setattr(session, "held_", session.held_ + 1)
    session.call = lambda *args, **kwargs: None

    def create(cls, props, spot):
        eid = f"{len(session.in_space) + len(made):016d}".encode()
        made.append(eid)
        session.guids[eid] = len(made)
        return eid

    made, session.create_in_space, session.remove_entity = [], create, lambda eid: session.guids.pop(eid)
    session.texts, session.show_fight = [], lambda text: session.texts.append(text)
    session.shields_, boss = [], b"boss000000000000"
    session.enemies.find = lambda eid: eid
    session.strikes.protect = lambda enemy, on: session.shields_.append(on)
    session.fight, session.monsters[boss], session.full[boss] = [boss], 100.0, 100.0
    session.position = (0.0, 500.0, 0.0)
    session.acts.step, session.acts.states, put = step, {}, session.acts.set

    def note(key, state, **more):
        session.acts.states[key] = state
        return put(key, state, **more)

    session.acts.set = note
    session.acts.remnants = remnants.Remnants(session.acts, step["remnants"], step["remnants"].get("text"))
    session.acts.remnants.begin()
    return session, loop


def visit(session, loop, orb):
    """He goes to one of them, and away again."""
    session.position = tuple(orb.spot)
    loop.run(0.3)
    session.position = (0.0, 500.0, 0.0)


session, loop = arena(plan[1])
loop.run(20)
check("the first one waits for him", len(session.acts.remnants.waiting()), 1)
visit(session, loop, session.acts.remnants.orbs[0])
loop.run(4)
check("touched, it opens the vault", session.held_, 1)

for push in pushes:
    session, loop = arena(push)
    team = session.acts.remnants
    loop.run(30)
    check("nobody there: none of them moves", [orb.at for orb in team.orbs] == [0] * 4, True)
    session.position = tuple(a + b for a, b in zip(team.orbs[0].spot, (remnants.WIDE + 1, 0, 0)))
    loop.run(1)
    check("not near enough", team.orbs[0].at == 0 and not team.orbs[0].flies, True)
    first = team.orbs[0]
    visit(session, loop, first)
    check("it flies away from him", first.flies, True)
    loop.run(20)
    check("and waits at its next stop", (first.at, first.flies) == (first.stops[1], False), True)
    check("who falls comes back beside the first stop", session.back == push["remnants"]["backs"][0], True)
    visit(session, loop, first)
    check("then beside the second one", session.back == push["remnants"]["backs"][1], True)
    loop.run(20)
    visits = 2
    while team.orbs and visits < 40:
        visit(session, loop, team.orbs[0])
        check("one who drives the last ones is not sent back further", session.back[0] in [spot for spot, _ in push["remnants"]["backs"][1:]], True)
        loop.run(20)
        visits += 1
    check("one alone does it with three visits to each", visits, 12)
    check("then it goes on, once", session.held_, 1)
    check("and four fires burn", sum(flame in session.acts.scene for _, flame in push["remnants"]["ways"].values()), 4)
    check("the remnants are gone", any(key in session.acts.scene for key in push["remnants"]["ways"]), False)

session, loop = arena(plan[7])
loop.run(8)
check("behind the guards they fly by themselves, and light the brazier in the arena", ogroms[0]["remnants"]["fire"] in session.acts.scene, True)
check("the way there ends when somebody is there", session.held_, 0)

for step in ogroms:
    session, loop = arena(step)
    team, what = session.acts.remnants, step["remnants"]
    check("nothing hurts him at first", session.shields_ == [True], True)
    for number in range(4):  # the third set comes again and again
        loop.run(4)
        check(f"round {number}: four remnants in the corners", [orb.at for orb in team.orbs] == [1] * 4 and [orb.key for orb in team.orbs] == what["rounds"][number % 3], True)
        check(f"round {number}: one of the floors is still whole", sum(
            session.acts.states.get(floor) == remnants.BROKEN for floor in what["floors"]), min(number + 1, 2))
        check(f"round {number}: the brazier is out", what["fire"] in session.acts.scene, False)
        for left in (3, 2, 1, 0):
            orb = team.orbs[0]
            for _ in orb.stops:
                check("he is protected until the last one is there", session.shields_[-1], True)
                visit(session, loop, orb)
                loop.run(4)
            check("one less", len(team.orbs), left)
        check(f"round {number}: now he can be hurt", session.shields_[-1], False)
        check(f"round {number}: and that is what one reads", session.texts[-1] == what["text"], True)
        check("far from the brazier one is no stronger", session.acts.struck(b"x" * 16, types.SimpleNamespace(prefab_id="x"), {1: 1}, 10.0), 10)
        session.position = tuple(missions.place(script[what["fire"]]))
        check("beside it one is", session.acts.struck(b"x" * 16, types.SimpleNamespace(prefab_id="x"), {1: 1}, 10.0), 10 * remnants.FORCE)
        session.position = (0.0, 500.0, 0.0)
        loop.run(remnants.BURNS)
        check(f"round {number}: it goes out, and he is protected again", session.shields_[-1] and session.texts[-1] == step["fight"], True)
    team.leave()
    session.acts.remnants = None
    check("nothing of it is left", any(key in session.acts.scene for one in what["rounds"] for key in one), False)
    told = len(session.shields_)
    loop.run(200)
    check("nor does anything go on", len(session.shields_), told)
session, loop = arena(ogroms[0])
session.monsters[session.fight[0]] = 0.0
for _ in range(4):
    for _ in range(3):
        loop.run(4)
        visit(session, loop, session.acts.remnants.orbs[0])
    loop.run(4)
loop.run(200)
check("a dead one is not protected again", session.shields_ == [True], True)
simfight.done()
