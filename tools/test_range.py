"""Enemies of the Training Ground that fight back, and the two choices of its console: python -I tools/test_range.py

Needs your own runtime/tables, see simfight.py."""
import math
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import check, clock, done  # noqa: E402
import enemies  # noqa: E402
import hotfix  # noqa: E402
import prologue  # noqa: E402
import training  # noqa: E402

DREG = "Common_Fallen_Dreg_Pistol_Normal"


rows = {}


def keep(new):
    rows.update(new)
    return []


real, hotfix.rows = hotfix.rows, keep
training.for_client()
hotfix.rows = real
hotfix.opnames = lambda: {"opnames": {}, "caches": {}}  # as with runtime/opmap.json
hotfix.range_panel_again = lambda: ["the panel"]
told = []
hotfix.send = lambda session, bodies, eid=None: told.extend(bodies)
CONSOLE = b"C" * 16, "InteractEntity", {}, (0.0, 0.0, 0.0)


def console(s):
    s.training.data, s.training.console = b"D" * 16, CONSOLE
    s.training.write()


def press(s, kind):
    """He chooses this line, whatever it says."""
    eid = next(eid for eid, one in s.training.switches.items() if one == kind)
    s.training.use(eid, s.training.line(kind))


def lines(s):
    """What the console says now."""
    names = {number: text for _, number, row in rows["InteractData"] for text in [row["text"]]}
    return [names[s.training.line(kind)] for kind in s.training.switches.values()]


def hall():
    """Somebody in the hall, in front of its enemies."""
    clock[0] += 1000
    s = simfight.session()
    s.combat.props()
    s.spaceno, s.position, s.arrived, s.landed = training.SPACE, (-20.0, -10.8, -80.0), True, True
    s.gone = []
    s.remove_entity = s.gone.append
    s.create_in_space = s.create_entity = lambda *args, **kwargs: os.urandom(8).hex().encode()
    console(s)
    s.combat.shots = 0

    def shoot(*args):
        s.combat.shots += 1
    s.combat.shoot, s.combat.blow = shoot, lambda *args: None
    return s


def go(s, seconds):
    for _ in range(int(seconds * 10)):
        clock[0] += 0.1
        for group in s.training.groups:
            for enemy in group.members:
                enemy.arrival = None
                enemy.sees = enemies.IN_SIGHT
        s.enemies.tick()


s = hall()
check("they fight from the start", s.training.fights, True)
check("both lines are there, and one says that it holds", lines(s) == ["Offensive Enemies (Active)", "Passive Enemies"], True)
s.training.choose({101: {0: DREG, 1: DREG}})
check("two came", sum(len(group.members) for group in s.training.groups), 2)
go(s, 8)
check("they shoot", s.combat.shots > 0, True)
before = list(s.training.switches)
press(s, training.REST)
check("now the other holds", lines(s) == ["Offensive Enemies", "Passive Enemies (Active)"], True)
check("both are written anew", (s.gone == before, set(before) & set(s.training.switches) == set()) == (True, True), True)
check("the console comes first, then to fight, then not", s.training.asked(list(s.training.switches)[1]) == [CONSOLE[0], *s.training.switches], True)
check("another thing is only itself", s.training.asked(b"X" * 16) == [b"X" * 16], True)
before = list(s.training.switches)
s.training.use(CONSOLE[0], training.CHOOSE)
check("its page opens: nothing changes below it", (s.training.fights, list(s.training.switches) == before) == (False, True), True)
s.training.told(training.PAGE_CLOSED)
check("it is closed: they come below the console again", (s.training.fights, s.gone[-2:] == before) == (False, True), True)
before = list(s.training.switches)
s.training.told(training.PAGE_CLOSED)
check("another page is closed: nothing", list(s.training.switches) == before, True)
check("the display is opened again each time, if it is gone", told == ["the panel"] * 2, True)
press(s, training.REST)
check("once more changes nothing", (s.training.fights, lines(s)) == (False, ["Offensive Enemies", "Passive Enemies (Active)"]), True)
s.combat.shots = 0
go(s, 8)
check("they are targets", s.combat.shots, 0)
check("none of them fights", any(group.alert for group in s.training.groups), False)
check("and none can be sure of him", all(enemy.notices(s.position) == math.inf for group in s.training.groups for enemy in group.members), True)
s.training.choose({101: {0: DREG}})
go(s, 8)
check("nor do new ones", s.combat.shots, 0)
s.training.leave()
check("it is kept", s.training.fights, False)
console(s)
s.training.use(b"X" * 16, training.WAKE[0])
check("another thing does not change it", s.training.fights, False)
press(s, training.WAKE)
go(s, 8)
check("they shoot again", s.combat.shots > 0, True)
hotfix.opnames = lambda: None
check("without opmap.json they are lines that the client has", [s.training.line(kind) for kind in (training.WAKE, training.REST)] == [1008, 1009], True)
check("and nothing is sent", training.for_client() == [], True)

# ---- what counts is what the numbers on the screen say ----
for endless in (True, False):
    s = hall()
    s.hints, s.counted, s.enemy_dies = [], [], lambda *args: None
    s.entity_call = lambda method, *args, **kwargs: s.hints.extend(line[2] for line in args[0]) if method == "Behavior.ShowDamageHintList" else None
    s.training.dealt = lambda amount, how, place: s.counted.append(amount)
    s.training.choose({101: {0: DREG}}, endless=endless)
    eid = s.training.groups[0].members[0].eid
    hit, full = {prologue.KEY_HIT_POS: [0.0, 0.0, 0.0]}, s.full[eid]
    s.damage(eid, hit, full / 4, how="aw01a09")
    catch, s.shields.catch = s.shields.catch, lambda eid, amount, how, hit, element=None: (amount * 0.75, {prologue.shields.KEY_CAUGHT: amount * 0.25})
    s.damage(eid, hit, full / 4, how="aw01a09")
    s.shields.catch = catch
    check(f"each hit, with what a shield caught, {endless}", [round(one / full, 6) for one in s.counted] == [0.25, 0.25], True)
    s.damage(eid, hit, full * 3, how="aw01a09")
    check(f"the last one: all of it only if nobody dies, {endless}", round(s.counted[-1] / full, 4), 3.0 if endless else 0.5625)
    check(f"and that is what he sees, {endless}", endless is False or [round(one, 3) for one in s.hints] == [round(one, 3) for one in s.counted], True)

# ---- nobody dies there ----
s = hall()
s.training.choose({101: {0: DREG}})
foe = s.training.groups[0].members[0]
deaths = []
s.combat.die = lambda *args, **kwargs: deaths.append(args)
full = dict(s.combat.life)
s.combat.wound(foe, 1.0, None)
check("a small hit costs something", s.combat.life["shield"] + s.combat.life["hp"] < full["shield"] + full["hp"], True)
for n in range(3):
    clock[0] += 5
    s.combat.wound(foe, 1e9, None)
    check(f"a fatal hit leaves one, {n}", s.combat.life["hp"], 1.0)
check("and no shield", s.combat.life["shield"], 0.0)
s.combat.wound(None, 1e9, None)
check("the ground leaves one as well", s.combat.life["hp"], 1.0)
s.teleport, s.film_fall = lambda *args: deaths.append("back"), lambda: False
s.combat.fall((0.0, 0.0, 0.0), 0.0)
check("a fall puts him back", deaths == ["back"], True)
deaths.clear()
s.combat.heal(50.0)
check("he can be healed", s.combat.life["hp"] > 1, True)
s.training.leave()
clock[0] += 5
s.combat.wound(foe, 1e9, None)
check("somewhere else he dies", len(deaths), 1)
done()
