"""The invisibility of Siorra (server/buffs.py): what the client is told, what ends it, and that enemies forget her. Simulated fights, see simfight.py:
python -I tools/test_unseen.py [TABLES]"""
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import check, clock  # noqa: E402
import buffs  # noqa: E402
import enemies  # noqa: E402
import kits  # noqa: E402
import prologue  # noqa: E402
import relics  # noqa: E402

SHROUD, STRIKE, TOUCH = 950, 951, 979
ENTER, LEAVE = "State.EnterStateFromRPC", "State.LeaveStateFromRPC"


def siorra(*places, role="h301"):
    """She, with these places of her tree, two enemies that see her, and what the client is told of its states."""
    s, told = simfight.session(role), []
    s.entity_call = lambda method, *args, **more: told.append((method, args)) if method in (ENTER, LEAVE) else None
    s.create_in_space = lambda *args, **more: os.urandom(8).hex().encode()
    s.combat.props()
    s.relics.levels = {role: {**{place: int(place in relics.AT_FIRST) for place in relics.FIELDS}, **{place: 1 for place in places}}}
    s.ammo, s.slot, s.arrived, s.landed, s.yaw = {}, "kinetic", True, True, 0.0
    s.guids[s.avatar_id] = 1
    s.abilities.first(role, "")
    s.traits.reset()
    s.enemies.together([s.enemies.add(prologue.WRETCH, [x, 0, 12]) for x in (0, 4)])
    for one in s.enemies.groups[0].members:
        one.sees = enemies.IN_SIGHT
    return s, told


def wait(s, seconds):
    for _ in range(round(seconds * 10)):
        clock[0] += 0.1
        s.enemies.tick()
        s.traits.tick(clock[0])
        s.buffs.tick(clock[0])


def seen(s, flags):
    """What the client says as soon as the state changes: 1 for somebody invisible."""
    for one in s.enemies.groups[0].members:
        s.enemies.look(one, flags)


s, told = siorra()
wait(s, 4)
check("they fight her", s.enemies.groups[0].alert, True)
s.abilities.cast(SHROUD, 1)
s.abilities.happens(1)
check("the client is told once", len(told), 1)
check("that she is in that state", told[0][0] == ENTER and told[0][1][0] == buffs.UNSEEN, True)
check("with the look of her body and of her weapons", told[0][1][1]["stateEffArgs"][4:6] == [buffs.LOOK] * 2, True)
seen(s, 1)
wait(s, 1)
check("they have forgotten her", s.enemies.groups[0].alert, False)
wait(s, 5)
check("it ends by itself", [method for method, _ in told] == [ENTER, LEAVE] and not s.traits.holds("veiled"), True)
seen(s, enemies.IN_SIGHT)
wait(s, 4)
check("and they see her again", s.enemies.groups[0].alert, True)

s, told = siorra()
s.abilities.cast(SHROUD, 1)
s.abilities.happens(1)
s.buffs.told(buffs.EXIT_STEALTH)
check("a shot that misses ends it, too", s.traits.holds("veiled") or s.buffs.unseen, False)
s.buffs.told(buffs.EXIT_STEALTH)
check("only once", [method for method, _ in told].count(LEAVE) <= 1, True)

s, told = siorra(51)
s.abilities.cast(SHROUD, 1)
s.abilities.happens(1)
s.abilities.cast(TOUCH, 2)
s.abilities.happens(2)
check("Phantom Touch does not", s.buffs.unseen, True)
s.abilities.cast(STRIKE, 3)
s.abilities.happens(3)
check("Phantom Strike does", s.buffs.unseen, False)
s.abilities.cast(SHROUD, 4)
s.abilities.happens(4)
check("and she can be so again", [method for method, _ in told] == [ENTER, LEAVE, ENTER], True)

s, told = siorra()
s.buffs.told(buffs.EXIT_STEALTH)
check("whoever is not invisible does not lose anything", len(told), 0)

for role, look in {**buffs.LOOKS, "h310": (buffs.LOOK, "")}.items():  # whoever is invisible for another reason, in his own element
    s, told = siorra(role=role)
    s.buffs.unsee(2.0)
    given = told[0][1][1]["stateEffArgs"]
    check(f"{role}: the look and the effect of his own", (given[4:6], given[1]) == ([look[0]] * 2, look[1]), True)
    wait(s, 3)
    check(f"{role}: it ends", s.buffs.unseen, False)

ARC, VOID = ("sm312a1_body_invisible,sm10077", "e312a1_bodyidle"), (200, 727)  # the look of Efrideet; rows of BuffInfo that bring that of Umeko with them
check("Ning Fei is invisible in Arc, as Efrideet", buffs.LOOKS["h305"] == ARC, True)
check("and no state that he shows makes him purple", [row for row, _ in kits.NOTICES["h305"].values() if row in VOID] == [], True)
simfight.done()
