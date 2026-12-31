"""Partridge Sky (server/blades.py) and what the client is shown of its flames (server/buffs.py), in simulated fights: python -I tools/test_blades.py

Needs your own runtime/tables, see simfight.py."""
import asyncio
import math
import os
import sys
import types

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import check, clock, combat, done  # noqa: E402
import blades  # noqa: E402
import buffs  # noqa: E402
import kits  # noqa: E402
import prologue  # noqa: E402
import relics  # noqa: E402
import traits  # noqa: E402

asyncio.get_running_loop = lambda: types.SimpleNamespace(call_later=lambda *args: None, create_task=lambda one: one.close())
M, N = b"M" * 16, b"N" * 16
PREFABS = combat.table("BasePrefab/MonsterPrefab")
COMMON, BOSS = (next(k for k, v in PREFABS.items() if v.get("numericTier", 1) == tier) for tier in (1, 4))
SWORD, value = "aw12s02", traits.number
AUTO = next(k for k in combat.table("WeaponData") if kits.kind_of(k) == kits.AUTO and combat.weapon(k)[1].get("maxHitDamageMonster", 0) > 5)


def hero(role="h301", talent=(), trait=(), weapon=SWORD, nodes=(), perks=(), prefab=COMMON, life=1e9, yaw=math.pi):
    """The player at the origin, two enemies ten metres before him. yaw: where they look; pi is at him."""
    s = simfight.session(role)
    s.artifacts.places = lambda r: {}
    levels = {**{60 + n: 1 for n in talent}, **{50 + n: 1 for n in trait}}
    s.avatar["roles"] = {role: {"primeLevel": 0, "reliquaryData": {"levelData": {str(place): 1 for place in levels}}}}
    s.relics.levels = {role: {**{place: int(place in relics.AT_FIRST) for place in relics.FIELDS}, **levels}}
    s.combat.props()
    s.landed, s.reads, s.yaw, s.arrived, s.combat.depth = True, 0, 0.0, True, -math.inf
    s.weapons = {"W": {"uid": "W", "weaponID": weapon, "level": 60, "enhanceLevel": 0, "perkList": list(perks)}}
    s.ammo, s.slot = {"energy": ["W", weapon, 10, 500]}, "energy"
    s.catalysts.perks = lambda one: list(nodes)
    group = types.SimpleNamespace(members=[])
    for eid, spot in ((M, (0.0, 0.0, 10.0)), (N, (2.0, 0.0, 10.0))):
        group.members.append(types.SimpleNamespace(eid=eid, prefab_id=prefab, pos=spot, walker=None, immune=False, bursts=False, parts=[], session=s, led=False,
                                                   dazed=0.0, way=[], yaw=yaw))
        s.monsters[eid], s.full[eid], s.places[eid], s.guids[eid] = life, life, list(spot), len(s.guids) + 2
    s.guids[s.avatar_id] = 1
    s.enemies.groups = [group]
    s.enemies.find = lambda eid: next((one for one in group.members if one.eid == eid), None)
    s.abilities.first(role, weapon)
    s.traits.reset()
    s.kit = s.traits.kit
    s.seen, s.said, s.props = {}, [], {}
    s.set_attr = lambda who, path, what, *more: s.seen.__setitem__((who, *path), what)
    s.entity_call = lambda name, *args, **kwargs: s.said.append((name, args))
    s.set_props = lambda who, what, *more: s.props.update(what) if who == s.avatar_id else None
    clock[0] += 100
    return s


def rpc(s, command, data):
    s.cs_SkillLite__HandleTotalSkillLiteEventFromRPC(s.avatar_id, [[s.avatar_id.decode(), command, data]])


def lost(s, monster, do):
    before = s.monsters[monster]
    do()
    return before - s.monsters[monster]


def heavy(s):
    """A heavy attack: its start and its splinters. As the client says it."""
    rpc(s, prologue.CMD_START, {prologue.KEY_SKILL: 110005, 1: 5})
    rpc(s, prologue.CMD_EFFECT, {3: 5, 1: 7, 11: 880})


def burst(s, *found):
    """found: (how many, how far from their middle, the enemy)"""
    rpc(s, prologue.CMD_HIT, {1: 7, 48: [[[[0.0, 1.0, 10.0], many], [[[away, 1.0, 10.0], "b21", who.decode()]]] for many, away, who in found], 16: []})


def shown(s, who, buff):
    return bool(s.seen.get((who, buffs.SYNC, buffs.FIRST + buff)))


def wait(s, seconds):
    end = clock[0] + seconds
    while clock[0] < end - 1e-6:
        clock[0] += 0.05
        s.abilities.tick(clock[0])
        s.blades.tick(clock[0])
        s.buffs.tick(clock[0])
        s.traits.tick(clock[0])


# ---- the splinters ----
s = hero("h104")
wait(s, 0.1)
check("the blade glows with all its energy", s.props.get(blades.FULL), 1)
heavy(s)
first = lost(s, M, lambda: burst(s, (6, 0.0, M), (4, 0.0, M)))
check("ten splinters with all the energy", first / (680 * combat.better(s.weapons["W"])), 1, 0.7)
check("they hurt at all", first > 0, 1)
check("the ground burns", [one[0] for one in s.said].count("SFX.PlayEffectInWorldByServer"), 1)
wait(s, 0.1)
check("the glow is gone", s.props.get(blades.FULL), 0)
check("an enemy in the fire", shown(s, M, buffs.ABLAZE), 1)
s = hero("h104")
heavy(s)
charged = lost(s, M, lambda: burst(s, (10, 0.0, M)))
check("the same in one burst", charged, first, 1e-3)
heavy(s)
check("without the energy", lost(s, M, lambda: burst(s, (10, 0.0, M))) / charged, 42 / 68, 1e-5)
check("no fire of those", len(s.blades.fires), 1)
s = hero("h104")
heavy(s)
check("at the edge", lost(s, M, lambda: burst(s, (10, 3.5, M))) / charged, 0.5, 1e-5)
check("half of the way down", lost(s, M, lambda: burst(s, (10, 2.45, M))) / charged, 0.75, 1e-5)
check("nearly in the middle", lost(s, M, lambda: burst(s, (10, 1.4, M))) / charged, 1, 1e-5)

# ---- the fire ----
s = hero("h104")
heavy(s)
burst(s, (10, 0.0, M))
fire = lost(s, M, lambda: wait(s, 7))
s2 = hero("h104", nodes=["ctaw12s02"])
heavy(s2)
burst(s2, (10, 0.0, M))
check("the fire hurts", fire > 0, 1)
check("the first node of the catalyst: a stronger fire", lost(s2, M, lambda: wait(s2, 7)) / fire, 1.2, 1e-4)
check("the fire goes out", len(s.blades.fires), 0)
check("and he does not burn any more", shown(s, M, buffs.ABLAZE), 0)

# ---- the other nodes ----
for node, health, want in (("ctaw12s02_01", 1.0, 1.2), ("ctaw12s02_02", 1.0, 1.0), ("ctaw12s02_02", 0.5, 1.6), ("ctaw12s02_02", 0.1, 2.08),
                           ("ctaw12s02_a3", 1.0, 1.12), ("ctaw12s02_a5", 1.0, 1.15), ("ctaw12s02_a7", 1.0, 1.15), ("ctaw12s02_a2", 1.0, 1.0)):
    s = hero("h104", nodes=[node])
    s.monsters[M] = s.full[M] * health
    heavy(s)
    check(f"{node} at {health}", lost(s, M, lambda: burst(s, (10, 0.0, M))) / charged, want, 1e-4)
s = hero("h104")
check("the energy comes back in", s.abilities.whets, 6)
s = hero("h104", nodes=["ctaw12s02_a4"])
check("with more Charge Efficiency", s.abilities.whets, 6 * 35 / 45, 1e-6)
heavy(s)
wait(s, 4.8)
check("full again", s.props.get(blades.FULL), 1)

done()
