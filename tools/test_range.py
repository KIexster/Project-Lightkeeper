"""Enemies of the Training Ground that fight back, and the two choices of its console: python -I tools/test_range.py

Needs your own runtime/tables, see simfight.py."""
import math
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import check, clock, done  # noqa: E402
import enemies  # noqa: E402
import training  # noqa: E402

DREG = "Common_Fallen_Dreg_Pistol_Normal"


def hall():
    """Somebody in the hall, in front of its enemies."""
    clock[0] += 1000
    s = simfight.session()
    s.combat.props()
    s.spaceno, s.position, s.arrived, s.landed = training.SPACE, (-20.0, -10.8, -80.0), True, True
    s.sent = []
    s.set_props = lambda eid, props, *rest: s.sent.append((eid, props))
    s.create_in_space = s.create_entity = lambda *args, **kwargs: os.urandom(8).hex().encode()
    s.training.data, s.training.switch = b"D" * 16, b"C" * 16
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
check("the console can end that", s.training.offer == training.REST, True)
s.training.choose({101: {0: DREG, 1: DREG}})
check("two came", sum(len(group.members) for group in s.training.groups), 2)
go(s, 8)
check("they shoot", s.combat.shots > 0, True)
s.training.use(s.training.switch, training.REST)
check("the console can start it", s.training.offer == training.WAKE, True)
check("the client is told", any("Interact_cfgs" in props for eid, props in s.sent if eid == s.training.switch), True)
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
s.training.data, s.training.switch = b"D" * 16, b"C" * 16
s.training.use(b"X" * 16, training.WAKE)
check("another thing does not change it", s.training.fights, False)
s.training.use(s.training.switch, training.WAKE)
go(s, 8)
check("they shoot again", s.combat.shots > 0, True)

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
