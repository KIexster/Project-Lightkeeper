"""Fighters for the tests of the characters: two enemies before them, one far away, and what they can do. See simfight.py."""
import asyncio
import math
import os
import sys
import types

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import check, clock, combat, done  # noqa: E402
import abilities  # noqa: E402
import kits  # noqa: E402
import relics  # noqa: E402
import scenery  # noqa: E402
import traits  # noqa: E402

M, N, FAR = b"M" * 16, b"N" * 16, b"F" * 16  # 10 metres before him, 2 metres beside that one, and 60 metres away
PLACES = {M: (0.0, 0.0, 10.0), N: (2.0, 0.0, 10.0), FAR: (0.0, 0.0, 60.0)}
PREFABS = combat.table("BasePrefab/MonsterPrefab")
COMMON, ELITE, BOSS = (next(  # with weak spots, for precise shots
    k for k, v in PREFABS.items() if v.get("numericTier", 1) == tier and any(spot["isWeak"] for spot in combat.weak_spots(k).values())) for tier in (1, 2, 4))
ARMS = combat.table("WeaponData")
value = traits.number
asyncio.get_running_loop = lambda: types.SimpleNamespace(call_later=lambda *args: None, create_task=lambda one: one.close())  # who dies lies there


def gun(kind):
    return next(k for k in ARMS if kits.kind_of(k) == kind and max(combat.weapon(k)[1].get(name, 0) for name in ("maxHitDamageMonster",
                                                                                                             "maxExplosiveDamageMonster")) > 5)


def hero(role, talent=(), trait=(), mastery=0, halo=0, kind=kits.AUTO, prefab=COMMON, life=1e9):
    s = simfight.session(role)
    s.artifacts.places = lambda r: {}
    levels = {**{60 + n: 1 for n in talent}, **{50 + n: 1 for n in trait}, **{41 + n: 1 for n in range(mastery)}, **{one: 1 for one in [*relics.HALO][:halo]}}
    s.avatar["roles"] = {role: {"primeLevel": 0, "reliquaryData": {"levelData": {str(place): 1 for place in levels}}}}
    s.relics.levels = {role: {**{place: int(place in relics.AT_FIRST) for place in relics.FIELDS}, **levels}}
    s.combat.props()
    s.landed, s.reads, s.yaw = True, 0, 0.0
    s.combat.depth, s.arrived = -math.inf, True
    s.weapons = {"W": {"weaponID": gun(kind), "level": 60, "enhanceLevel": 0}}
    s.ammo, s.slot = {"kinetic": ["W", gun(kind), 10, 500]}, "kinetic"
    group = types.SimpleNamespace(members=[])
    for eid, spot in PLACES.items():
        group.members.append(types.SimpleNamespace(eid=eid, prefab_id=prefab, pos=spot, walker=None, immune=False, bursts=False, parts=[], session=s, led=False,
                                                   dazed=0.0, way=[], yaw=0.0))
        s.monsters[eid], s.full[eid], s.places[eid] = life, life, list(spot)
        s.guids[eid] = len(s.guids) + 1
    s.enemies.groups = [group]
    s.enemies.find = lambda eid: next((one for one in group.members if one.eid == eid), None)
    s.abilities.first(role, gun(kind))
    s.traits.reset()
    s.kit = s.traits.kit
    clock[0] += 100
    return s


def lost(s, monster, do):
    before = s.monsters[monster]
    do()
    return before - s.monsters[monster]


def cast(s, skill):
    s.abilities.cast(skill, 1)
    s.abilities.happens(1)  # what the client says when he lets go


def hit(s, skill, spell, monster=M):
    s.abilities.skills[5], s.abilities.spells[5] = skill, spell
    s.abilities.hit(5, monster, {combat.KEY_HIT_POS: list(PLACES[monster])})


def shoot(s, monster=M, weak=False):
    """weak: a precise shot, at a weak spot of this enemy."""
    hit_ = {combat.KEY_HIT_POS: list(PLACES[monster])}
    if weak:
        spots = combat.weak_spots(s.enemies.find(monster).prefab_id)
        hit_[combat.KEY_HIT_PART] = next(name for name, spot in spots.items() if spot["isWeak"])
    s.shoot(monster, hit_, False)
    clock[0] += 0.11


def wait(s, seconds):
    end = clock[0] + seconds
    while clock[0] < end - 1e-6:
        clock[0] += 0.05
        s.traits.tick(clock[0])


def seen(*args, **kwargs):
    """Somebody whose client draws what the server says: sent is what it has got."""
    s = hero(*args, **kwargs)
    s.guids[s.avatar_id], s.space_id, s.sent = 1, 1, []

    def make(cls, props, spot, old=None):
        s.made = getattr(s, "made", 0) + 1
        name = b"E%015d" % s.made
        s.guids[name] = s.made + 1
        s.in_space[name] = 1
        s.sent.append((cls, props))
        return name
    s.create_in_space = make

    def drawn(who, path, what):
        """What the client makes by itself: a barrier is told as the entities are."""
        if len(path) == 2 and path[0] == scenery.LOCAL and what and "skillShieldID" in what["customArgs"]:
            s.sent.append(("barrier", {"skillShieldID": what["customArgs"]["skillShieldID"], "camp": what["camp"], "Summon_ownerID": what["ownerID"]}))
    s.set_attr = drawn
    s.remove_entity = lambda name: (s.guids.pop(name, None), s.in_space.pop(name, None))
    s.entity_call = lambda name, *args, **kwargs: s.sent.append((name, args))
    s.set_props = lambda name, props: s.sent.append((name, props))
    s.call = lambda *args, **kwargs: None
    return s


def told(s, skill, spot, way=(0.0, 0.0, 1.0)):
    s.traits.told({64: [1, "", skill], 205: {0: 17, 13: {"pos": list(spot), "direction": list(way)}}})


def together(one, other):
    one.others.seen, other.others.seen = lambda: [other], lambda: [one]


def shot_at(s, key, damage=100.0):
    s.traits.scenery.shot(key, s.enemies.find(M), damage, "MS", s)
