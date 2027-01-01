"""Partridge Sky (server/blades.py), Siorra's abilities and talents (server/kits_hunters.py) and what the client is shown of them (server/buffs.py),
in simulated fights: python -I tools/test_blades.py

Needs your own runtime/tables, see simfight.py."""
import asyncio
import math
import os
import sys
import types

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import check, clock, combat, done  # noqa: E402
import abilities  # noqa: E402
import blades  # noqa: E402
import buffs  # noqa: E402
import kits  # noqa: E402
import prologue  # noqa: E402
import relics  # noqa: E402
import training  # noqa: E402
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

# ---- what a blow takes of the ammunition ----
def strike(s, skill, charged, left):
    """A blow with so much left. Returns what it has taken, and its part of the damage."""
    s.ammo["energy"][2] = left
    s.abilities.sharpen() if charged else setattr(s.abilities, "swung", clock[0])
    s.abilities.known["SkillLite_skillData"].setdefault(skill, {"button": 0})
    rpc(s, prologue.CMD_START, {prologue.KEY_SKILL: skill, 1: 5})
    rpc(s, prologue.CMD_SKILL, {1: 5, prologue.KEY_PHASE: prologue.LANDS})
    return left - s.ammo["energy"][2]


for role in ("h301", "h204"):
    for sword, light, blow, whole in (("aw12a02", 110000, 110002, 3), ("aw12a05", 110001, 110003, 3), ("aw12s02", 110000, 110005, 6), ("aw12b01", 110000, 110002, 3)):
        for left in (60, 6, 5, 4, 3, 2, 1, 0):
            for what, skill, sharp, price in (("light", light, False, 1), ("heavy", blow, False, whole), ("charged", blow, True, whole)):
                s = hero(role, weapon=sword)
                s.show_ammo = types.MethodType(prologue.Prologue.show_ammo, s)
                check(f"{role} {sword} {what} with {left}", strike(s, skill, sharp, left), min(price, left))
                check("   the client is told", s.seen.get((s.avatar_id, "Backpack_weaponData", "W", "bulletNumMask"), -1) & 1023, left - min(price, left))
                if sword != "aw12s02":
                    check("   its strength", s.abilities.wield(5) / (s.abilities.blow if what != "light" else 1), 1 if left else 0.8 if what == "light" else 0, 1e-6)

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

# ---- Siorra ----
TOUCH, SHROUD, STRIKE, SUPER, CROSS = 979, 950, 951, 952, 1160
SPELL = {TOUCH: 596, STRIKE: 835, CROSS: 590, 960: 404}


def cast(s, skill):
    s.abilities.cast(skill, 1)
    s.abilities.happens(1)  # what the client says when he lets go


def hit(s, skill, monster=M):
    s.abilities.skills[5], s.abilities.spells[5] = skill, SPELL[skill]
    s.abilities.hit(5, monster, {combat.KEY_HIT_POS: list(s.places[monster])})


def button(s, skill):
    return s.abilities.known["SkillLite_skillData"][skill]["button"]


def shoot(s, monster=M):
    s.shoot(monster, {combat.KEY_HIT_POS: list(s.places[monster])}, False)


s = hero(weapon=AUTO, trait=(1, 2))
cast(s, SHROUD)
check("Shroud: Phantom Strike is on the button", button(s, STRIKE), 9)
check("she is seen to be invisible", shown(s, s.avatar_id, buffs.VEILED), 1)
hit(s, TOUCH)
check("Phantom Touch does not end it", s.kit.veiled, 1)
check("Corrupt is shown", shown(s, M, buffs.CORRUPT), 1)
check("Strike: its own number", lost(s, M, lambda: (cast(s, STRIKE), hit(s, STRIKE))) / (value("301_b1_03") * s.combat.skilled("activeSkill_1")), 1, 1e-5)
check("Strike ends it", (s.kit.veiled, shown(s, s.avatar_id, buffs.VEILED), button(s, STRIKE)) == (False, False, 0), 1)
s.abilities.refund(TOUCH, 2.0)
clock[0] += 2
cast(s, TOUCH)
hit(s, TOUCH)
check("Touch with the first trait: another Strike", (s.kit.veiled, button(s, STRIKE)) == (True, 9), 1)
cast(s, STRIKE)
s.monsters[M] = 1.0
hit(s, STRIKE)
check("a kill with it: invisible again, and another Strike", (s.kit.veiled, button(s, STRIKE)) == (True, 9), 1)
for n in range(4):
    s.monsters[M] = 1.0
    cast(s, STRIKE)
    hit(s, STRIKE)
check("three times at most", (s.kit.again, s.kit.veiled) == (3, False), 1)
cast(s, SHROUD)
wait(s, value("301_a1_02") + 0.1)
check("over by itself", (button(s, STRIKE), button(s, SHROUD), shown(s, s.avatar_id, buffs.VEILED)) == (0, 9, False), 1)

plain = lost(s := hero(weapon=AUTO), N, lambda: shoot(s, N))
s = hero(weapon=AUTO, talent=(1,))
cast(s, SHROUD)
check("invisible, from the front", lost(s, N, lambda: shoot(s, N)) / plain, 1, 1e-5)
check("nothing of the first talent", s.kit.many("ambush"), 0)
s = hero(weapon=AUTO, talent=(1,), yaw=0.0)
cast(s, SHROUD)
check("from behind", lost(s, N, lambda: shoot(s, N)) / plain, 1.5, 1e-5)
check("the first talent", lost(s, N, lambda: shoot(s, N)) / plain, 1 + value("301_t1_01"), 1e-5)
check("and it protects her", s.traits.guard, 1 - value("301_t1_03"), 1e-6)
check("and is seen", shown(s, s.avatar_id, buffs.SPOTLIGHT), 1)
wait(s, value("301_t1_02") + 0.1)
check("for five seconds", lost(s, N, lambda: shoot(s, N)) / plain, 1, 1e-5)
s = hero(weapon=AUTO, prefab=BOSS)
hit(s, TOUCH)
cast(s, SHROUD)
exposed = lost(s, M, lambda: shoot(s))
clock[0] += 5
check("a boss is Exposed instead", exposed / lost(s, M, lambda: shoot(s)), 1.5, 1e-5)
s = hero(weapon=AUTO, talent=(6,))
cast(s, SHROUD)
check("the sixth talent: Night Energy with each invisibility", s.kit.energy, value("301_t2_02"))

s = hero(weapon=AUTO, talent=(5,))
cast(s, SUPER)
wait(s, 0.1)
check("the Super: Shadow Cross on the button", button(s, CROSS), 9)
base = value("301_s1_02") * s.combat.skilled("superAbility")
s.kit.gain(5 - s.kit.energy)
s.monsters[N] = 1e9
check("Shadow Cross", lost(s, N, lambda: (cast(s, CROSS), hit(s, CROSS, N))) / base, 1 + 5 * value("301_s1_03") / value("301_s1_02"), 1e-4)
check("it takes the Night Energy", s.kit.energy, 0)
check("invisible again", s.kit.veiled, 1)
wait(s, 25)
check("the Super is over", (button(s, CROSS), button(s, SHROUD), s.kit.veiled) == (0, 9, False), 1)

# her tree: what a level of an ability gives to Night Energy, and a kill with a weapon
def ten(level):
    s = hero()
    s.relics.levels["h301"][relics.FIRST] = level
    cast(s, SHROUD)
    s.kit.gain(10 - s.kit.energy)
    return lost(s, N, lambda: (cast(s, STRIKE), hit(s, STRIKE, N))) / s.combat.skilled("activeSkill_1")


HURTS = combat.table("SkillLiteParamData")
for level, name in ((1, "PVEVal"), (18, "PVEVal_18")):
    check(f"ten points of Night Energy at level {level}", ten(level), HURTS["301_b1_03"][name] + 10 * HURTS["301_b1_01"][name], 1)
s = hero(weapon=AUTO, trait=(2,))
cast(s, SHROUD)
shoot(s, N)
check("a shot ends it, and gives an Overshield", (s.kit.veiled, s.overshield.now > 0) == (False, True), 1)
s.monsters[N] = 1.0
shoot(s, N)
check("a kill with a weapon: invisible again, and another Strike", (s.kit.veiled, button(s, STRIKE)) == (True, 9), 1)
clock[0] += 1
shoot(s, M)
check("the next shot ends it", s.kit.veiled, 0)

# ---- the red targets of the Practice Range ----
BALL = b"B" * 16


def range_cost(do, **more):
    """What a red target loses."""
    s = hero(**more)
    s.training.balls[BALL] = training.TARGET["hp"]
    do(s)
    return training.TARGET["hp"] - s.training.balls[BALL]


def at(s, effect):
    rpc(s, prologue.CMD_HIT, {1: effect, 16: [{21: BALL.decode(), combat.KEY_HIT_POS: [0.0, 1.0, 10.0]}]})


def blow(s):
    rpc(s, prologue.CMD_START, {prologue.KEY_SKILL: 110000, 1: 5})
    rpc(s, prologue.CMD_EFFECT, {3: 5, 1: 7, 11: abilities.info(110000).get("spell", 869)})
    at(s, 7)


def touch(s):
    s.abilities.skills[5], s.abilities.spells[5] = TOUCH, SPELL[TOUCH]
    at(s, 5)


check("a rifle at a red target", range_cost(lambda s: at(s, 99), weapon=AUTO) > 0, 1)
check("a blow of a sword", range_cost(blow, role="h104") > 0, 1)
check("splinters", range_cost(lambda s: (heavy(s), burst(s, (10, 0.0, BALL))), role="h104") > 0, 1)
check("Phantom Touch", range_cost(touch) > 0, 1)

# Coming to another place puts Osiris's energy back, for whoever has it: the others have their abilities on the same buttons
for role in ("h301", "h104", "h311"):
    s = hero(role)
    slots = s.abilities.known["Slot_slotData"]
    before = {kind: dict(slot) for kind, slot in slots.items()}
    s.abilities.osiris.reset()
    check(f"{role}: another place leaves the buttons alone", slots == before, 1)
    check(f"{role}: all of them ready", all(slot["curEnergy"] >= slot["useEnergy"] for kind, slot in slots.items() if 50 <= kind < 60), 1)
check("the other hits have their own", abilities.HURTS[596] != abilities.HURTS[835], 1)

# ---- a client that lies ----
for name, many, share in (("a changed client says a million", (10 ** 6,), 1), ("or 100 times ten", (10,) * 100, 1), ("or fewer than none", (-1000,), 0), ("or no number", ("x",), 0)):
    s = hero("h104")
    wait(s, 0.1)
    heavy(s)
    got = lost(s, M, lambda: burst(s, *((n, 0.0, M) for n in many)))
    check(name, got / first, share, 0.01)
for weapon in SWORD, AUTO:  # not a heavy blow, and another weapon
    found = []
    for many in 1, 10:
        s = hero("h104", weapon=weapon)
        wait(s, 0.1)
        found.append(lost(s, M, lambda: burst(s, (many, 0.0, M))))
    check("without splinters, many are one", found[1], found[0])
s = hero("h104")
wait(s, 0.1)
for far in range(100):
    s.blades.light([3.0 * far, 0.0, 0.0], "W", SWORD)
check("so many fires and no more", len(s.blades.fires), blades.MOST)

done()
