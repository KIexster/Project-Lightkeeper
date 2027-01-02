"""The operation "Incomplete Domain", its Eyes of Njorun and the gaze (server/torches.py, simulation.py): python -I tools/test_torches.py [TABLES]
It needs runtime/levels, too."""
import collections
import math
import os
import sys
import types
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
import missions  # noqa: E402
import orbs  # noqa: E402
import simulation  # noqa: E402
import torches  # noqa: E402

DUNGEON = 210801
if not missions.script(DUNGEON):
    sys.exit("No level script of 210801 in runtime/levels: tools/gamedata.py makes it.")
simulation.time = orbs.time = simfight.Time()


def check(name, got, want):
    simfight.check(name, float(got), float(want))


def everybody(step):
    what = step.get("simulation", {})
    return [*step.get("enemies", ()), *step.get("around", ()), *(enemy for _, group in step.get("help", ()) for enemy in group), *(enemy for group in what.get("crowds", ()) for enemy in group)]


plan = missions.plan(DUNGEON)
who, wanted = [collections.Counter(one) for one in ([enemy[0] for step in plan[:-1] for enemy in everybody(step) if "GP_Torch" not in enemy[0]] + [
    enemy[0] for enemy in everybody(plan[-1])], missions.listed(DUNGEON))]
check("nobody who is not on the game's list", not who - wanted, True)
check("only the 38 of the abandoned place are missing, and the four Minotaurs, who come by themselves", sum((wanted - who).values()) == 42, True)
check("nobody is in the abandoned place", any(torches.place(enemy[1]) == 1 for step in plan for enemy in everybody(step)), False)
check("the order of the video", [next(kind for kind in ("go", "hold", "fight") if kind in step) for step in plan] == ["go", "hold", "go", "hold", "go", "fight", "fight", "fight"], True)
check("ten, ten, none, two and four Eyes", [step["simulation"]["need"] for step in plan if "simulation" in step] == [10, 10, 0, 2, 4], True)
check("he goes on with the health that he had", [(step.get("starts", 1), step.get("until", 0)) for step in plan[5:]] == [(1, 0.8), (0.8, 0.4), (0.4, 0)], True)
check("every text is one of the level script's", all("TID_ETS_Gauntletprimary_seduction_torch_NOD." in (
    step.get("go") or step.get("fight") or step["text"]) and "{" not in str(step.get("go")) for step in plan), True)
check("somebody else is there in each of the fights", all(step.get("around") or step.get("help") for step in plan if "go" not in step), True)
for step in plan:
    if "simulation" in step:
        check("the marked ones are where the fight is", all(math.dist(spot, step.get("at") or step["enemies"][0][1]) < 120 for spot in step["simulation"]["marked"]), True)
check("four launch pads, and a light on three of them", (sum(missions.script(DUNGEON)[key]["Type"] == missions.PAD for key in missions.ways(
    tuple(missions.names(DUNGEON)))), len(plan[0]["sets"])) == (4, 3), True)
check("sparks at the two braziers", [len(step["simulation"]["sparks"]) for step in (plan[1], plan[3])] == [3, 4], True)
check("places that courses.py can use as keys", all(isinstance(enemy[1], tuple) for step in plan for enemy in everybody(step)), True)


class Loop:
    """What happens later, by the clock of simfight."""
    def __init__(self):
        self.calls = []

    def later(self, wait, what):
        self.calls.append((simfight.clock[0] + wait, what))

    def run(self, seconds):
        end = simfight.clock[0] + seconds
        while due := [one for one in self.calls if one[0] <= end]:
            first = min(due, key=lambda one: one[0])
            self.calls.remove(first)
            simfight.clock[0] = max(simfight.clock[0], first[0])
            first[1]()
        simfight.clock[0] = end


def start(step):
    loop, session, log = Loop(), simfight.session(), types.SimpleNamespace(held=0, shield=[], texts=[], falls=0, crowds=[], stacks=0, away=0)
    made = []

    def create(cls, props, spot):
        made.append(f"{len(made):016d}".encode())
        session.guids[made[-1]] = len(made)
        return made[-1]

    def reinforce(group):
        if "Minotaur" not in group[0][0]:
            log.crowds.append(group)
            return
        for prefab, spot, _ in group:
            eid = create("Monster", {}, spot)
            session.helpers.append(eid)
            session.monsters[eid] = 100.0
            log.marked = types.SimpleNamespace(eid=eid, pos=spot, prefab_id=prefab)

    session.create_in_space, session.remove_entity, session.reinforce = create, lambda eid: session.guids.pop(eid), reinforce
    session.dungeon, session.step, session.helpers, session.back, session.quest = DUNGEON, 0, [], step.get("back", plan[5]["back"]), ""
    session.later = lambda wait, number, what: loop.later(wait, lambda: session.step == number and what())
    session.held = lambda: setattr(log, "held", log.held + 1)
    session.end_node, session.start_node, session.show_fight = lambda: None, lambda *args, **more: log.texts.append(args[2]), log.texts.append
    session.shields.kinds = list
    session.enemies.find = lambda eid: eid
    session.strikes.protect = lambda enemy, on: log.shield.append(on)
    session.combat.fall = lambda *back: setattr(log, "falls", log.falls + 1)
    session.leviathan.buff = lambda eid, number, stacks=1, seconds=0: setattr(log, "stacks", stacks)
    session.teleport = lambda spot, yaw=0.0: (setattr(log, "away", log.away + 1), setattr(session, "position", spot))
    session.entity_call = lambda *args, **more: None
    session.position, session.last_seen = session.back[0], math.inf
    if "enemies" in step:
        boss = create("Monster", {}, step["enemies"][0][1])
        session.fight, session.monsters[boss], session.full[boss], session.places[boss] = [boss], 100.0, 100.0, step["enemies"][0][1]
    session.acts.step = step
    session.acts.simulation = simulation.Simulation(session.acts, step["simulation"], step.get("fight") or step["text"])
    session.acts.simulation.begin()
    return session, loop, log, session.acts.simulation


def kill(session, loop, log):
    session.monsters[log.marked.eid] = 0
    session.acts.simulation.gone(log.marked)
    return session.acts.slag[-1] if session.acts.slag else None


simfight_arm = simulation.orbs.strikes.arm, simulation.orbs.strikes.disarm
simulation.orbs.strikes.arm, simulation.orbs.strikes.disarm = lambda *args, **more: "kinetic", lambda *args: None
for step in (plan[1], plan[3]):
    session, loop, log, team = start(step)
    check("one of them for one player", len(team.marked), 1)
    eyes = 0
    while team.count < team.need and eyes < 20:
        eye = kill(session, loop, log)
        check("he leaves one Eye and a safe zone", len(team.eyes) == 1 and len(team.zones) >= 1, True)
        eye.take(session)
        check("he has it in his hands", session.acts.busy(session), True)
        loop.run(1)
        check("far from the brazier it stays there", len(team.eyes), 1)
        session.position = team.goal
        loop.run(0.5)
        check("beside it it is in it", len(team.eyes), 0)
        eyes += 1
        session.position = session.back[0]
        loop.run(simulation.RETURNS)
    check("one alone needs four", eyes, 4)
    check("both of the other crowds have come", len(log.crowds), sum(map(bool, step["simulation"]["crowds"])))
    loop.run(3)
    check("it goes on, once", log.held, 1)
    check("and the brazier burns", all(key in session.acts.scene for key in step["simulation"]["shows"]), True)
    team.leave()
    session.acts.simulation = None
    check("no spark and no Eye is left", any(key in session.acts.scene for key in step["simulation"]["sparks"]) or bool(session.acts.slag), False)

session, loop, log, team = start(plan[1])
eye = kill(session, loop, log)
eye.take(session)
session.last_seen = simfight.clock[0]
loop.run(simulation.orbs.SILENT - 1)
check("who says nothing for a moment keeps the Eye", eye.own is not None, True)
loop.run(2)
check("who is gone does not: the others can take it", eye.own is None and eye.eid in session.guids, True)
team.leave()

session, loop, log, team = start(plan[1])
kill(session, loop, log)
loop.run(simulation.RETURNS)
kill(session, loop, log)
first, second = team.eyes
team.count = 9
first.take(session)
second.lie(tuple(a + 5 for a in second.home))
second.until = 0.0
session.position = team.goal
team.look()
check("the one that fills the brazier takes the others with it, for good", team.count == 10 and not team.eyes and second.eid is None, True)
check("there is time for ten of them", all(step["hold"] >= 900 for step in (plan[1], plan[3])), True)

session, loop, log, team = start(plan[1])
kill(session, loop, log).take(session)
eye = team.eyes[0]
x, y, z = team.goal
eye.fly((x + 30, y, z))
check("thrown, it flies", eye.flies, True)
eye.land((x + 20, y, z))
check("short of it, it lies there", not eye.own and eye.eid in session.guids and team.count == 0, True)
eye.take(session)
eye.fly((x + 10, y, z))
eye.fly((x + 1, y + 1, z))
check("into the brazier it counts", team.count, 3)

session, loop, log, team = start(plan[1])
session.position = tuple(a + b for a, b in zip(session.back[0], (30, 0, 0)))
loop.run(simulation.EVERY * simulation.SLOWER * 5 + 1)
check("the gaze grows, at half the pace for one who is alone", log.stacks, 5)
kill(session, loop, log)
session.position = tuple(log.marked.pos)
loop.run(0.5)
check("in the safe zone it is gone", log.stacks, 0)
loop.run(simulation.SAFE)
check("which does not stay", len(team.zones), 0)
session.position = tuple(missions.place(missions.script(DUNGEON)[plan[1]["simulation"]["sparks"][0]]))
loop.run(0.5)
check("a spark takes it away, and is gone for a while", log.stacks == 0 and plan[1]["simulation"]["sparks"][0] not in session.acts.scene, True)
session.position = tuple(a + b for a, b in zip(session.back[0], (30, 0, 0)))
loop.run(simulation.EVERY * simulation.SLOWER * 10 + 1)
check("with ten of them one dies", log.falls, 1)
check("and the spark is there again", plan[1]["simulation"]["sparks"][0] in session.acts.scene, True)
session, loop, log, team = start(plan[3])
session.position = (0.0, 0.0, 0.0)
loop.run(3)
check("who is far behind is brought", log.away, 1)

for step, needs in ((plan[6], 2), (plan[7], 4)):
    session, loop, log, team = start(step)
    check("nothing hurts him", log.shield == [True], True)
    for number in range(needs):
        check("still not", log.shield[-1], True)
        eye = kill(session, loop, log)
        eye.take(session)
        if number % 2:
            eye.fly(tuple(a + 15 for a in team.goal))
            eye.land(team.goal, b"somebody else 00")
            eye.take(session) if eye in team.eyes else None
        eye.fly(tuple(a + 15 for a in team.goal))
        eye.land(None, session.fight[0])
        check("each one counts once", team.count, number + 1)
        loop.run(simulation.RETURNS + 1)
    check("now he can be hurt", log.shield[-1], False)
    check("and that is what one reads", log.texts[-1] == step["simulation"]["then"], True)
    check("nobody leaves an Eye any more, but a safe zone", kill(session, loop, log) is None and len(team.zones) > 0, True)
simulation.orbs.strikes.arm, simulation.orbs.strikes.disarm = simfight_arm
simfight.done()
