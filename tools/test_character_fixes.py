"""Abilities that are held, two uses, what brings one back, Void Spirits and what Estela summons, in simulated fights:
python -I tools/test_character_fixes.py

Needs your own runtime/tables, see simfight.py."""
import math
import os
import sys
import types

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import check, clock, combat, done  # noqa: E402
import abilities  # noqa: E402
import corruption  # noqa: E402
import enemies  # noqa: E402
import kits  # noqa: E402
import prologue  # noqa: E402
import relics  # noqa: E402

M, N = b"M" * 16, b"N" * 16
PLACES = {M: (0.0, 0.0, 20.0), N: (2.0, 0.0, 40.0)}
COMMON = next(name for name, row in combat.table("BasePrefab/MonsterPrefab").items() if row.get("rank", 1) == 1)
RPC = "SkillLite.HandleTotalSkillLiteEventFromRPC"


def gun(kind, **more):
    return next(uid for uid, row in combat.table("WeaponData").items() if row.get("gunType") == kind and uid.startswith("aw")
                and all(combat.weapon(uid)[1].get(name) == value for name, value in more.items()))


def hero(role, trait=(), weapon=None, step=0):
    s = simfight.session(role)
    s.calls = []
    s.entity_call = lambda name, *args, eid=None: s.calls.append((name, args, eid))
    s.set_props = lambda eid, props: s.calls.append(("props", props, eid))
    s.artifacts.places = lambda r: {}
    levels = {**{50 + which: 1 for which in trait}, **{41 + which: 1 for which in range(step)}}
    s.avatar["roles"] = {role: {"primeLevel": 0, "reliquaryData": {"levelData": {str(place): 1 for place in levels}}}}
    s.relics.levels = {role: {**{place: int(place in relics.AT_FIRST) for place in relics.FIELDS}, **levels}}
    s.combat.props()
    s.landed, s.reads, s.yaw = True, 0, 0.0
    s.combat.depth, s.arrived, s.space_id = -math.inf, True, "space"
    s.settled, s.guids[s.avatar_id] = True, 1
    weapon = weapon or gun(kits.AUTO)
    s.weapons = {"W": {"weaponID": weapon, "level": 60, "enhanceLevel": 0}}
    s.ammo, s.slot = {"power": ["W", weapon, *prologue.magazine(weapon)]}, "power"
    s.call = lambda *args, **kwargs: None
    group = types.SimpleNamespace(members=[])
    for eid, spot in PLACES.items():
        group.members.append(types.SimpleNamespace(eid=eid, prefab_id=COMMON, pos=spot, walker=None, immune=False, bursts=False, parts=[], session=s, led=False,
                                                   dazed=0.0, way=[], yaw=0.0, eyes={}))
        s.monsters[eid], s.full[eid], s.places[eid] = 1e9, 1e9, list(spot)
        s.guids[eid] = len(s.guids) + 1
    s.enemies.groups = [group]
    s.enemies.find = lambda eid: next((one for one in group.members if one.eid == eid), None)
    s.abilities.first(role, weapon)
    s.traits.reset()
    s.kit = s.traits.kit
    clock[0] += 100
    return s


def does(s, *events):
    s.cs_SkillLite__HandleTotalSkillLiteEventFromRPC(s.avatar_id, [[s.avatar_id.decode(), *event] for event in events])


def press(s, skill, number=1):
    does(s, (1, {10: skill, 1: number, 202: True}), (5, {57: 1, 1: number}))


def wait(s, seconds):
    end = clock[0] + seconds
    while clock[0] < end - 1e-6:
        clock[0] += 0.05
        s.abilities.tick(clock[0])
        s.traits.tick(clock[0])


def energy(s, skill):
    return s.abilities.energy(abilities.info(skill)["FireType"])


# ---- an ability that is held ----
s = hero("h303")
EVASION = 1895
one = abilities.info(EVASION)["useEnergy"]
check("Jaren begins with two uses", energy(s, EVASION), 2 * one)
press(s, EVASION)
check("nothing is taken while he holds the button", energy(s, EVASION), 2 * one)
does(s, (5, {57: 2, 1: 1}))
check("nor when he lets go: the client would take it off a second time", energy(s, EVASION), 2 * one)
does(s, (5, {57: 3, 1: 1}))
check("when it happens, it costs one use of the two", energy(s, EVASION), one)
does(s, (5, {57: 5, 1: 1}), (15, {1: 1}))
check("and nothing more at its end", energy(s, EVASION), one)
wait(s, 2)
got = energy(s, EVASION)
check("the first comes back little by little", one < got < 2 * one, 1)
for back in ((5, {57: 7, 1: 3}), (5, {57: 6, 1: 3}), (5, {57: 8, 1: 3}), (10, {1: 3}), (15, {1: 3})):
    before = energy(s, EVASION)
    press(s, EVASION, 3)
    does(s, back)
    does(s, (5, {57: 5, 1: 3}))
    check(f"taken back with {back}", energy(s, EVASION), before)
press(s, EVASION, 5)
does(s, (2, {1: 6, 3: 5, 11: 1148}), (3, {1: 6, 21: M.decode(), 27: list(PLACES[M])}))
check("it counts if it hits somebody, whatever the client has said", energy(s, EVASION) < 2 * one - 1 and not s.abilities.waiting, 1)

s = hero("h108")
press(s, corruption.ILLUSION)
check("no Illusion while she holds the button", len(s.abilities.corruption.illusions), 0)
does(s, (5, {57: 7, 1: 1}), (15, {1: 1}))
check("none if she takes it back", len(s.abilities.corruption.illusions) + (corruption.FULL - s.abilities.corruption.amount), 0)

for role in ("h308", "h303"):  # a Super that lasts
    s = hero(role)
    skill = next(one for one in s.abilities.own if s.abilities.place(one) == kits.SUPER)
    if abilities.form(skill):
        press(s, skill)
        check(f"{role}: no Super yet", bool(s.abilities.form), 0)
        does(s, (5, {57: 2, 1: 1}))
        check(f"{role}: the Super", bool(s.abilities.form), 1)

# ---- Wolf's Strike ----
s = hero("h308")
STRIKE = 1743


def strike(s, life):
    press(s, STRIKE)
    does(s, (5, {57: 2, 1: 1}), (5, {57: 3, 1: 1}))
    s.monsters[M] = life
    does(s, (2, {1: 2, 3: 1, 11: 1284}), (3, {1: 2, 21: M.decode(), 27: list(PLACES[M])}))
    return energy(s, STRIKE)


used = strike(s, 1e9)
check("Wolf's Strike is used up", used < abilities.info(STRIKE)["maxEnergy"], 1)
wait(s, 1)
check("a body does not bring it back", strike(s, 0.0) < abilities.info(STRIKE)["maxEnergy"], 1)
s.damage = lambda monster, *args, **more: s.monsters.__setitem__(monster, 0.0)
check("a kill does", strike(s, 1.0), abilities.info(STRIKE)["maxEnergy"])

# ---- Void Spirits ----
SHOT = gun(kits.SHOTGUN, scatterLevel=3)
check("pellets of a shotgun", combat.pellets(SHOT), 13)
check("one of a slug", combat.pellets(next(uid for uid, row in combat.table("WeaponData").items() if row.get("gunType") == kits.SHOTGUN
                                             and uid.startswith("aw") and not combat.weapon(uid)[1].get("scatterLevel"))), 1)


def pellets(s, *parts):
    """One shot: so many pellets in each part."""
    landed = [[list(PLACES[M]), part, True] for part, count in enumerate(parts) for _ in range(count)]
    landed = [[place, f"part{part}", True] for place, part, _ in landed]
    does(s, (3, {1: 77, prologue.KEY_PELLETS: {M.decode(): landed}}))
    clock[0] += 1


for parts, count in (((3, 3), 0), ((4, 3), 1), ((3, 2, 2), 1), ((13,), 1)):
    s = hero("h103", (1,), SHOT)
    pellets(s, *parts)
    check(f"spirits for pellets {parts}", len(s.kit.lying), count)

s = hero("h103", (1,), SHOT)
s.position = PLACES[M]
s.kit.spirit(PLACES[M], 8)
wait(s, 0.3)
check("a spirit is not picked up at once", len(s.kit.lying), 8)
wait(s, 1)
check("six are all that she can have", s.kit.energy, 6)
check("the others stay", len(s.kit.lying), 2)
check("the client knows how many", (s.avatar_id, 1955) in s.traits.scenery.states, 1)
s.kit.gain(-1)
wait(s, 0.1)
check("then she takes another one", len(s.kit.lying), 1)

# ---- what Estela summons ----
s = hero("h108")
REVERIE, ILLUSION = 2374, 2212
press(s, ILLUSION)
does(s, (5, {57: 2, 1: 1}), (5, {57: 3, 1: 1}), (2, {1: 2, 3: 1, 11: 1547, 22: [3.0, 0.0, 12.0]}))
wait(s, 0.2)
known = s.kit.strikes[0]
check("the Illusion is where she has aimed", math.dist(known.spot, (3.0, 0.0, 12.0)), 0)
check("the client has it", known.key in s.traits.scenery.all, 1)
s.calls.clear()
before = s.monsters[M]
wait(s, 1.0)
check("its attack is seen", [args[0][0][2][10] for name, args, _ in s.calls if name == RPC and args[0][0][1] == 1][0] in s.kit.BLOWS, 1)
check("and does nothing before the bullet leaves", before - s.monsters[M], 0)
wait(s, 0.6)
check("then it hurts", before - s.monsters[M] > 0, 1)
check("the bullet is seen", sum(name == "AttackAccess" for name, *_ in s.calls) > 0, 1)
s.monsters[M] = 0.0
wait(s, 3)
check("it goes to the next one", math.dist(known.spot, PLACES[N]) < 4, 1)
check("which is seen", sum(name == "DisplayOnFlash" for name, *_ in s.calls), 1)

s = hero("h108")
press(s, REVERIE)
does(s, (5, {57: 2, 1: 1}), (5, {57: 3, 1: 1}), (2, {1: 2, 3: 1, 11: 1652, 22: [0.0, 0.0, 5.0]}))
wait(s, 1)
check("Violent Reverie leaves alone whoever is behind a wall", 2e9 - s.monsters[M] - s.monsters[N], 0)
s.enemies.find(N).eyes[None] = enemies.IN_SIGHT
wait(s, 1)
check("it hits the one that it sees", 1e9 - s.monsters[N] > 0, 1)
check("and only that one", 1e9 - s.monsters[M], 0)
beams = [args[0] for name, args, _ in s.calls if name == RPC]
check("there is one beam", sum(event[1] == 2 for events in beams for event in events), 1)
check("it fires", sum(name == "Summon.FireEventToGraph" and args == ("ToFire",) for name, args, _ in s.calls), 1)
does(s, (3, {1: s.kit.ray, 21: M.decode(), 27: list(PLACES[M])}))
check("what the client says of the beam costs nothing", 1e9 - s.monsters[M], 0)
wait(s, 16)
beams = [args[0] for name, args, _ in s.calls if name == RPC]
check("the beam ends with it", sum(event[1] == 10 for events in beams for event in events), 1)
s.kit.gaze(N)
s.traits.reset()
beams = [args[0] for name, args, _ in s.calls if name == RPC]
check("and when she is somewhere else", sum(event[1] == 10 for events in beams for event in events), 2)

done()
