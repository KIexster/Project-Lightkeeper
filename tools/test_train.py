"""The operation on the train and the gun that shoots the ship down (server/train.py, server/guns.py): python -I tools/test_train.py [TABLES]
It needs runtime/levels, too."""
import collections
import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
import guns  # noqa: E402
import heat  # noqa: E402
import missions  # noqa: E402
import train  # noqa: E402

DUNGEON = 210901
if not missions.script(DUNGEON):
    sys.exit("No level script of 210901 in runtime/levels: tools/gamedata.py makes it.")


def check(name, got, want):
    simfight.check(name, float(got), float(want))


things, plan = missions.script(DUNGEON), missions.plan(DUNGEON)
who = collections.Counter(enemy[0] for step in plan for enemy in step.get("enemies", ()))
check("nobody who is not on the game's list", not who - collections.Counter(missions.listed(DUNGEON)), True)
bosses = [at for at, step in enumerate(plan) if any(enemy[0].startswith(train.BOSS) for enemy in step.get("enemies", ()))]
seat = next(at for at, step in enumerate(plan) if "cannon" in step)
check("the boss, the gun, the boss again", bosses[0] < seat < bosses[1] and len(bosses) == 2, True)
check("he goes at the health with which he comes back", plan[bosses[0]]["until"] == plan[bosses[1]]["starts"], True)
check("no key that means something else in the prologue", "gun" in plan[seat], False)
check("a gun and a ship", [things[key]["Type"] for key in plan[seat]["cannon"][:2]] == ["GPChargeCannonEntity", "GP2SpaceShip"], True)


class Acts:
    def __init__(self):
        self.states = {}

    def set(self, key, state, **props):
        self.states[key] = state
        return key.encode()


class Session:
    dungeon, guids = DUNGEON, {train.GUN.encode()}

    def __init__(self):
        self.ammo = {guns.strikes.HAND: ["uid", 0, 0, 0]}

    def set_props(self, eid, props):
        pass

    def show_ammo(self, slot):
        pass


seated, now = [], [100.0]
guns.strikes.arm = lambda *a, **b: seated.append(True) or 2
guns.strikes.disarm = lambda *a: seated.pop()
guns.time = type("Clock", (), {"monotonic": staticmethod(lambda: now[0])})
acts, session = Acts(), Session()
gun = guns.Gun(session, acts, train.GUN, train.SHIP, 3)
check("the ship is open at place D", acts.states[train.SHIP], 5 * guns.PLACE + 80 + 256 + 2)
check("no hit counts while nobody sits there", gun.hit(gun.eid), False)
gun.use(b"another"), gun.use(gun.eid), gun.use(gun.eid)
check("he sits down once, at this gun", len(seated), 1)
check("with one bullet", session.ammo[guns.strikes.HAND][2:] == [1, 0], True)
results = []
for wait in (0.0, 0.2, 2.0, 2.0, 2.0):
    now[0] += wait
    results.append(gun.hit(gun.eid))
check("the third hit is the last, those of the same shell are one", results == [False, False, False, True, False], True)
gun.over()
check("his hands are empty and the ship is gone", not seated and acts.states[train.SHIP] == 2 * guns.PLACE + guns.THERE, True)


# ---- the cannonballs ----
step = plan[seat]
check("those with a cannonball are on the game's list", all(enemy[0] in missions.listed(DUNGEON) for crowd in step["shells"]["bringers"] for enemy in crowd), True)
check("two places, a Centurion first in each", [crowd[0][0].split("_")[2] for crowd in step["shells"]["bringers"]] == ["Centurion"] * 2, True)
check("nobody of the plan is lost or there twice", sorted(enemy[0] for _, crowd in plan[bosses[1]]["help"] for enemy in crowd) == ["Common_Cabal_Legionary_SlugRifle_Normal"] * 7, True)


class Player:
    last_seen = property(lambda self: self.__dict__.get("silent", now[0]))  # his client says something all the time

    def __init__(self, spot):
        self.position, self.landed, self.took_off = spot, True, None
        self.ammo = {guns.strikes.HAND: ["uid", 0, 0, 0]}
        self.combat = type("Combat", (), {"dead": False, "ghost": spot, "wounds": 0})()
        self.combat.wound = lambda enemy, damage, skill: setattr(self.combat, "wounds", self.combat.wounds + damage)
        self.buffs, self.avatar_id, self.calls = {}, b"me", []
        self.leviathan = type("Buffs", (), {"buff": lambda _, eid, number, stacks: self.buffs.__setitem__(number, stacks)})()

    def show_ammo(self, slot):
        pass

    def entity_call(self, *args, **kwargs):
        self.calls.append(args)


class Team(Player):
    dungeon, quest, step, avatar_id = DUNGEON, 1, 0, b"me"

    def __init__(self, *others):
        super().__init__((0.0, 0.0, 0.0))
        self.later_on, self.monsters, self.helpers, self.props, self.guids, self.made = [], {}, [], {}, set(), 0
        self.nodes, self.all = [], [self, *others]
        self.crew = type("Crew", (), {"members": lambda _: self.all, "standing": lambda _: [one for one in self.all if not one.combat.dead]})()

    def later(self, seconds, step, what):
        self.later_on.append(what)

    def reinforce(self, enemies):
        for _ in enemies:
            self.made += 1
            self.monsters[b"m%d" % self.made] = 1.0
            self.helpers.append(b"m%d" % self.made)

    def create_in_space(self, cls, props, spot):
        self.made += 1
        self.guids.add(b"e%d" % self.made)
        return b"e%d" % self.made

    def remove_entity(self, eid):
        self.guids.discard(eid)

    def set_props(self, eid, props):
        self.props.setdefault(eid, {}).update(props)

    def end_node(self):
        pass

    def start_node(self, kind, quest, text, **more):
        self.nodes.append(text)


def turn(team):
    now[0] += 0.5
    due, team.later_on = team.later_on, []
    for what in due:
        what()


def falls(team, gun, spot):
    eid = next(iter(gun.bringers))
    team.monsters[eid] = 0
    gun.gone(type("Enemy", (), {"eid": eid, "pos": spot})())


def crew_of(number):
    team = Team(*(Player((0.0, 0.0, 0.0)) for _ in range(number - 1)))
    team.acts = acts = Acts()
    acts.blaze = None
    acts.gun = guns.Shells(team, acts, *step["cannon"], step["shells"])
    team.guids.update((acts.gun.eid, acts.gun.bar))
    acts.gun.begin()
    turn(team)
    return team, acts.gun


holds = []
guns.strikes.arm = lambda who, form, *a, **b: holds.append((who, form)) or "kinetic"
guns.strikes.disarm = lambda who, form, own: holds.remove((who, form))
team, gun = crew_of(1)
check("the ship has its health at the top of the screen", any(call[0] == "SetMonsterHpUI" for call in team.calls), True)
check("one who is alone gets one of them at a time", len(gun.bringers), 1)
check("the seat is of no use without a cannonball", gun.use(gun.eid, team) or len(holds), 0)
for shot in range(3):
    falls(team, gun, (5.0, 4.0, 650.0))
    turn(team)
    team.position = (5.0, 4.0, 680.0)
    gun.use(gun.balls[0].eid, team)
    check("nobody takes it from afar", len(holds), 0)
    team.position = (5.0, 4.0, 650.0)
    gun.use(gun.balls[0].eid, team)
    check("he carries it", gun.busy(team) and holds == [(team, guns.BALL)], True)
    check("not from there", gun.loads(gun.loader, team), False)
    team.position = gun.spot
    check("it is in the gun, and his hands are empty", gun.loads(gun.loader, team) and not holds and not gun.balls, True)
    gun.use(gun.eid, team)
    now[0] += 5
    last = gun.hit(gun.eid, team)
    check("the third one is the last", last, shot == 2)
    check("he has to fetch the next one", bool(holds) or gun.loaded, False)
    if shot < 2:
        check("the bar of the ship is as in the video", team.props[gun.bar]["hp"] / guns.TOUGH, (0.27, 0.08)[shot])
        turn(team)
        check("somebody brings the next one", len(gun.bringers), 1)
check("the objectives of the game, in turn", team.nodes[:3] == train.SHELLS, True)

team, gun = crew_of(3)
other = team.all[1]
check("for several players there are two", len(gun.bringers), 2)
falls(team, gun, (5.0, 4.0, 650.0))
ball = gun.balls[0]
team.position = other.position = (5.0, 4.0, 650.0)
gun.use(ball.eid, other)
gun.use(ball.eid, team)
check("two cannot have the same", [who for who, _ in holds] == [other], True)
other.position = (9.0, 4.0, 655.0)
gun.lets_go(other)
check("he lets go of it where he stands", not holds and ball.spot == other.position, True)
now[0] += guns.LOST + 1
turn(team)
check("nobody has taken it: it is where it fell", ball.spot == (5.0, 4.0, 650.0), True)
gun.use(ball.eid, other) if setattr(other, "position", ball.spot) is None else None
other.combat.dead = True
gun.dead(other)
check("he has died: it lies there, and his hands are empty", not holds and ball.spot == ball.home and ball.eid in team.guids, True)
other.combat.dead = False
gun.use(ball.eid, other)
other.silent = now[0]
now[0] += guns.SILENT + 1
turn(team)
check("his connection is gone: the others can have it", not holds and not ball.own and ball.eid in team.guids, True)
del other.silent
gun.use(ball.eid, other)
gun.over()
check("the step is over: nobody has anything, and nothing lies there", not holds and not gun.balls and ball.eid is None, True)

# ---- the heat ----
warm = [step.get("heat", {}).get("message") for step in plan]
check("on both stretches and on the deck", [message for at, message in enumerate(warm) if message and message != warm[at - 1]] == [train.SHIPS, train.SHIPS, train.DECKS], True)
check("there is cover everywhere", all(len(step["heat"]["safe"]) >= 5 for step in plan if "heat" in step), True)
heat.time, queue = guns.time, []
heat.timers = type("Timers", (), {"later": staticmethod(lambda session, seconds, what: queue.append(what))})
what = next(step["heat"] for step in plan if "heat" in step)
hidden, indoors = Player(what["safe"][0]), Player((8.0, 4.0, 20.0))
team = Team(hidden, indoors)
team.acts = acts = Acts()
team.position = (what["safe"][0][0] + 9, what["safe"][0][1], what["safe"][0][2])
acts.blaze = blaze = heat.Heat(acts_of := type("A", (), {"session": team, "blaze": None})(), what)
team.acts = acts_of
acts_of.blaze = blaze
blaze.begin()
check("everybody is warned", all(any(call[0] == "ShowTipsByMessageID" for call in one.calls) for one in team.all), True)
begun, hot = now[0], []
while now[0] < begun + 40:
    before = team.combat.wounds
    now[0] += heat.EVERY
    queue.pop(0)()
    hot.append(team.combat.wounds > before)
starts = [at * heat.EVERY for at in range(1, len(hot)) if hot[at] and not hot[at - 1]]
check("three waves in forty seconds", len(starts), 3)
check("14 seconds from one to the next", {b - a for a, b in zip(starts, starts[1:])} == {14.0}, True)
check("no heat behind cover or in the carriage", hidden.combat.wounds + indoors.combat.wounds, 0)
acts_of.blaze = None
blaze.leave()
queue.pop(0)()
check("it ends, also what he sees", not queue and not team.buffs.get(heat.SEEN), True)
simfight.done()
