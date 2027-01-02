"""The power cells that one rolls into a slot (server/powercells.py), in the strike "Coliseum": python -I tools/test_powercells.py [TABLES]
It needs runtime/levels, too."""
import math
import os
import sys
import types
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
import powercells  # noqa: E402
import coliseum  # noqa: E402
import missions  # noqa: E402

DUNGEON = 998501
if not missions.script(DUNGEON):
    sys.exit("No level script Strike5 in runtime/levels: tools/gamedata.py makes it.")
plan, things = missions.plan(DUNGEON), missions.script(DUNGEON)
CLOCK, DUE = [1000.0], []
powercells.time = types.SimpleNamespace(monotonic=lambda: CLOCK[0])
powercells.timers = types.SimpleNamespace(later=lambda session, seconds, what: DUE.append((CLOCK[0] + seconds, what)))


def check(name, got, want=True):
    simfight.check(name, float(got), float(want))


def wait(seconds):
    """Time goes by."""
    end = CLOCK[0] + seconds
    while due := [one for one in DUE if one[0] <= end]:
        first = min(due, key=lambda one: one[0])
        DUE.remove(first)
        CLOCK[0] = first[0]
        first[1]()
    CLOCK[0] = end


def player(number):
    one = simfight.session()
    one.avatar_id = f"player{number:010d}".encode()
    return one


def begin(part, people=1):
    """People at the cells of a part: 0 the three, 1 the one."""
    DUE.clear()
    host = player(0)
    host.dungeon, host.props, host.calls, host.went, host.said = DUNGEON, {}, [], [], []
    host.guids, made = {}, [0]

    def create(kind, props, place, eid=None):
        made[0] += 1
        eid = f"thing{made[0]:011d}".encode()
        host.guids[eid], host.props[eid] = 1, {**props, "kind": kind, "place": tuple(place)}
        return eid
    host.create_in_space = create
    host.remove_entity = lambda eid: (host.guids.pop(eid), host.props.pop(eid))
    host.set_props = lambda eid, props: host.props[eid].update(props)
    host.entity_call = lambda name, *args, eid=None: host.calls.append((name, args, eid))
    host.say, host.held = host.said.append, lambda: host.went.append(1)
    host.later = lambda seconds, step, what: DUE.append((CLOCK[0] + seconds, what))
    others = [player(number) for number in range(1, people)]
    for one in others:
        one.crew.host = host
        one.entity_call = host.entity_call
    host.crew.members = lambda: [host, *others]
    begins = [number for number, step in enumerate(plan) if "power" in step][part]
    cells, slot, pad, *_ = plan[begins]["power"]
    host.pads = {pad: create("CabalManCannonPad", {"Status_state": 2}, (0, 0, 0))}
    host.acts.step = plan[begins]
    host.acts.power = powercells.Power(host.acts, *plan[begins]["power"])
    return host, others, [cell for cell, _ in cells], slot, pad


def thing(host, key):
    return host.props.get(host.acts.scene.get(key), {})


def roll(host, cell, place, push=False, who=None):
    state = {"pos": list(place), "yaw": 0.0, "frame": 0, "isPush": push, "impulse": [0, 0, 0], "vel": [1, 0, 0]}
    host.acts.power.moved(host.acts.scene[cell], state, who or host)


# the way
power = [number for number, step in enumerate(plan) if "power" in step]
charges = [number for number, step in enumerate(plan) if "charges" in step]
check("two pads have to be charged", len(power) == len(charges) == 2)
check("three cells, then one", [len(plan[number]["power"][0]) for number in power] == [3, 1])
for first, last in zip(power, charges):
    cells, slot, pad, *_ = plan[first]["power"]
    check("they begin before they end", first < last)
    check("every cell comes loose on the way", {cell for step in plan[first:last] for cell in step.get("frees", ())} == {cell for cell, _ in cells})
    check("and each belongs to its holder", all(things[holder]["Property"]["ballEntityKey"] == cell for cell, holder in cells))
    check("the pad comes right after", math.dist(plan[last + 1]["at"], missions.place(things[pad])) < 1)
    check("nobody waits for ever", plan[last]["hold"] > 0)
pads = [number for number, step in enumerate(plan) if "go" in step and math.dist(step["at"], missions.place(things[next(
    key for key, one in things.items() if coliseum.fights.name(one) == coliseum.ARENA)])) < 1]
check("only once to the arena", len(pads), 1)
check("and never back into the cave", all((step["at"] if "at" in step else step["enemies"][0][1])[0] > 500 for step in plan[pads[0] + 1:]))

# one player: one cell is enough
host, _, cells, slot, pad = begin(0)
ball, goal = cells[0], missions.place(things[slot])
home = missions.place(things[ball])
check("the pad is dead", host.props[host.pads[pad]]["Status_state"], powercells.DEAD)
check("the cells sit fast", all(thing(host, holder)["Status_state"] == powercells.LOCKED for holder in host.acts.power.cells.values()))
roll(host, ball, goal, True)
check("and cannot be rolled", len(host.calls), 0)
host.acts.power.free([ball])
check("until the guards are dead", thing(host, host.acts.power.cells[ball])["Status_state"], powercells.LOOSE)
roll(host, ball, home, True)
check("who pushes it has it", thing(host, ball)["lastPushAvatarId"] == host.avatar_id.decode())
check("and the others hear it", [(name, args[1]["frame"]) for name, args, _ in host.calls] == [("RespSyncByClient", 1)])
roll(host, ball, ("x", 0, 0))
roll(host, ball, (math.nan, 0, 0))
roll(host, ball, ())
check("nonsense is no place", len(host.calls), 1)
roll(host, ball, [goal[0], goal[1] + 1.6, goal[2] + 4])
check("beside the slot is not in it", len(host.acts.power.inside), 0)
roll(host, ball, [goal[0], goal[1] + 1.6, goal[2] + 1])
eid = host.acts.scene[ball].decode()
check("the slot draws it in", thing(host, slot)["trapTargetID"] == eid and thing(host, ball)["isPause"])
check("the pad waits for that", host.props[host.pads[pad]]["Status_state"], powercells.DEAD)
host.acts.step = plan[charges[0]]
wait(3)
check("then it works", host.props[host.pads[pad]]["Status_state"], powercells.WORKS)
check("the cell is gone", ball in host.acts.scene, False)
check("one is enough for one", sum(name == "ShowTips" for name, *_ in host.calls), 1)
check("it worked!", host.said == [coliseum.SAID("3_2")])
check("and it goes on, once", len(host.went), 1)
wait(300)
check("nothing more comes of it", len(host.went), 1)

# it is over before they come to the slot
host, _, cells, slot, pad = begin(1)
host.acts.power.free(cells)
goal = missions.place(things[slot])
roll(host, cells[0], goal, True)
wait(3)
check("charged on the way", host.acts.power.over and host.props[host.pads[pad]]["Status_state"] == powercells.WORKS)
check("but that is no end of a fight", len(host.went), 0)
check("all the cells there are: no word about few players", sum(name == "ShowTips" for name, *_ in host.calls), 0)

# it falls down, or lies somewhere
host, _, cells, slot, pad = begin(1)
ball = cells[0]
host.acts.power.free(cells)
old = host.acts.scene[ball]
roll(host, ball, [760, goal[1] - 20, 150], True)
check("a cell that has fallen down comes again", host.acts.scene[ball] != old and thing(host, ball)["place"] == tuple(missions.place(things[ball])))
old = host.acts.scene[ball]
roll(host, ball, [760, -6, 150], True)
wait(40)
roll(host, ball, [761, -6, 150])
wait(40)
check("while it rolls it stays", host.acts.scene[ball] == old)
wait(30)
check("when it lies there it comes again", host.acts.scene[ball] != old)
host.crew.standing, host.position = (lambda: [host]), (765.0, -6.0, 150.0)
old = host.acts.scene[ball]
roll(host, ball, [760, -6, 150], True)
wait(200)
check("not while somebody is beside it", host.acts.scene[ball] == old)
host.position = (700.0, 0.0, 150.0)
wait(70)
check("but when he has left it", host.acts.scene[ball] != old)
old = host.acts.scene[ball]
wait(300)
check("at home it can wait", host.acts.scene[ball] == old)

# several
host, (ben, cid), cells, slot, pad = begin(0, 3)
goal = missions.place(things[slot])
host.acts.power.free(cells)
roll(host, cells[0], [200, -50, 40], True, ben)
before = len(host.calls)
roll(host, cells[0], [201, -50, 40], False, cid)
check("only who has pushed it last says where it is", len(host.calls), before)
roll(host, cells[0], [201, -50, 40], True, cid)
check("then somebody else has it", thing(host, cells[0])["lastPushAvatarId"] == cid.avatar_id.decode())
for number, cell in enumerate(cells):
    check("three players, three cells", host.acts.power.over, False)
    roll(host, cell, goal, True, ben)
    wait(3)
check("now it works", host.props[host.pads[pad]]["Status_state"], powercells.WORKS)

host, (ben, cid), cells, slot, pad = begin(0, 3)
host.acts.power.free(cells)
roll(host, cells[0], goal, True)
wait(1)
roll(host, cells[1], goal, True, ben)
second = host.acts.scene[cells[1]].decode()
wait(1.5)
check("the slot goes on with a second one", thing(host, slot)["trapTargetID"] == second and cells[0] not in host.acts.scene)
wait(1)
check("and lets go of that, too", thing(host, slot)["trapTargetID"] == "")

# too long, and somebody who leaves
host, _, cells, slot, pad = begin(0)
host.acts.power.end()
check("after a while the pad works anyway", host.props[host.pads[pad]]["Status_state"], powercells.WORKS)
host, _, cells, slot, pad = begin(0)
host.acts.power.free(cells)
roll(host, cells[0], goal, True)
host.acts = types.SimpleNamespace(step={})
wait(100)
check("nothing happens in another mission", len(host.went) + len(host.said), 0)
simfight.done()
