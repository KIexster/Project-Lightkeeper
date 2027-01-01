"""Exotic weapons: the two ways to shoot, their intrinsic perks, catalysts and talents, in simulated fights: python -I tools/test_arms.py

Needs your own runtime/tables, see simfight.py. With MEASURES=file every row is written there as JSON, too."""
import json
import os
import random
import sys
import types

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import clock, combat, done  # noqa: E402

M, N, FAR = b"M" * 16, b"N" * 16, b"F" * 16
prefabs = combat.table("BasePrefab/MonsterPrefab")
RANK = {tier: next(k for k, v in prefabs.items() if v.get("numericTier", 1) == tier and v.get("DifficultyTemplate")) for tier in (1, 2, 3)}
rows = []


def fight(weapon, *names, nodes=0, talent=0, foe=1, slot="kinetic"):
    """nodes: how many of the first group of the catalyst he has. Two enemies near, one far."""
    clock[0] += 1000
    random.random, random.randrange = lambda: 0.999, lambda most: 0
    s = simfight.session()
    s.combat.props()
    s.combat.life = dict(s.combat.full)
    s.weapons = {"U": {"weaponID": weapon, "perkList": list(names), "level": 1, "enhanceLevel": 0, "uid": "U"}, "V": {"weaponID": "aw03a04", "perkList": [], "level": 1, "enhanceLevel": 0}}
    s.avatar["catalysts"] = {weapon: {"1": nodes} if nodes else {}}
    if talent:
        s.resonance.state["slots"][weapon] = {"3": {"isUnlocked": True, "starLevel": talent, "fixedAffix": {"affixId": 0, "value": 0}, "randomAffixList": []}}
    size, rest = combat.magazine(weapon)
    other = "energy" if slot == "kinetic" else "kinetic"
    s.slot, s.ammo = slot, {slot: ["U", weapon, size, rest or 100], other: ["V", "aw03a04", 1, 500]}
    s.perks.reset()
    s.foes = {}
    for monster, x in ((M, 5.0), (N, 8.0), (FAR, 60.0)):
        s.foes[monster] = types.SimpleNamespace(prefab_id=RANK[foe], pos=[x, 0.0, 0.0], walker=None, eid=monster, immune=False)
        s.monsters[monster] = s.full[monster] = 1e9
        s.places[monster] = s.foes[monster].pos
    s.enemies.find = s.foes.get
    s.dealt = []
    s.combat.strength = lambda mine, explosion, prefab, hit, share=1.0, closed=(): (
        100.0 * share * (1 + s.weaponry.extra(mine, prefab, 5.0, bool(hit.get("weak")), explosion)), bool(hit.get("weak")))
    s.damage = lambda monster, hit, amount, weak=False, how=None, **more: s.dealt.append((monster, amount, how))
    bullet = combat.weapon(weapon)[1]
    s.hit = bullet.get("maxHitDamageMonster", 0.0) * combat.better(s.weapons["U"])
    s.boom = bullet.get("maxExplosiveDamageMonster", 0.0) * combat.better(s.weapons["U"])
    return s


def shot(s, weak=False, monster=M, dt=0.2, blast=False, more=(), data=None):
    """What one shot does, for 1 without anything. more: the others that the same bullet reaches."""
    clock[0] += dt
    s.perks.fire(s.slot)
    if not (hasattr(s, "arms") and s.arms.free("U", data or {})):
        s.ammo[s.slot][2] = max(0, s.ammo[s.slot][2] - 1)
    s.dealt = []
    s.perks.many = 1 + len(more)
    for one in (monster, *more):
        s.shoot(one, {"weak": weak, combat.KEY_HIT_POS: list(s.foes[one].pos)}, blast)
    return next(amount for one, amount, how in s.dealt if how) / 100


def besides(s, monster=None):
    """What the last shot did besides its own hit."""
    return sum(amount for one, amount, how in s.dealt if not how and monster in (None, one))


def wait(s, seconds):
    s.dealt = []
    for _ in range(round(seconds / 0.05)):
        clock[0] += 0.05
        s.exotics.tick(clock[0])
        if hasattr(s, "arms"):
            s.arms.tick(clock[0])
        s.nine.gifts.tick(clock[0])
    return s


def kill(s, weak=False, monster=N):
    s.dealt = []
    s.perks.killed(monster, s.foes[monster], weak, s.ammo[s.slot][1])


def reload(s):
    s.perks.reloaded(s.slot)
    s.ammo[s.slot][2] = combat.magazine(s.ammo[s.slot][1])[0]


def switch(s):
    """He holds the reload button."""
    if hasattr(s, "arms"):
        s.arms.told(264)
        s.arms.told(268)
        s.arms.told(266)


def hands(s, name):
    return sum(value for key, value in s.handling.wanted(clock[0]).items() if key.startswith(name + "@"))


def row(weapon, perk, when, promised, measured, tolerance=2e-3):
    try:
        got = float(measured() if callable(measured) else measured)
    except Exception as error:  # an older server does not have all of it
        got = None
        if not os.environ.get("MEASURES"):
            print(weapon, perk, when, repr(error))
    good = got is not None and abs(got - promised) <= tolerance * max(1.0, abs(promised))
    simfight.results[good] += 1
    rows.append(dict(weapon=weapon, perk=perk, when=when, promised=round(promised, 4), measured=None if got is None else round(got, 4), ok=good))
    if not good and not os.environ.get("MEASURES"):
        print(f"FAILED {weapon} {perk} ({when}): {got}, not {promised}")


# ---- Royal Contravene (aw05s01) ----
def royal(*args, spread=True, **more):
    return fight("aw05s01", "a801" if spread else "a800", *args, **more)


row("aw05s01", "a801", "each of the three", 0.72, lambda: shot(royal()))
row("aw05s01", "a801", "three on one target, together", 2.16, lambda: sum(shot(s) for s in [royal()] for _ in range(3)))
row("aw05s01", "a801", "bullets for three shots", 1, lambda: (lambda s: ([shot(s) for _ in range(3)], 5 - s.ammo["kinetic"][2])[1])(royal()))
row("aw05s01", "a800", "one shot", 1.0, lambda: shot(royal(spread=False)))
row("aw05s01", "a800", "chain to the one next to it (share of the hit is OURS)", 50, lambda: (lambda s: (shot(s), besides(s, N))[1])(royal(spread=False)))
row("aw05s01", "a800/a801", "the switch exchanges the perk", 1, lambda: (lambda s: (switch(s), s.weapons["U"]["perkList"] == ["a800"])[1])(royal()))
row("aw05s01", "a800/a801", "and back", 1, lambda: (lambda s: (switch(s), switch(s), s.weapons["U"]["perkList"] == ["a801"])[2])(royal()))
row("aw05s01", "a800/a801", "one hit before and after the switch", 1 / 0.72, lambda: (lambda s: (lambda a: (switch(s), shot(s) / a)[1])(shot(s)))(royal()))
row("aw05s01", "aw05s01_talent", "a800, tier 3", 1.15, lambda: shot(royal(spread=False, talent=3)))
for bursts in 1, 2, 3, 4:
    row("aw05s01", "aw05s01_talent", f"a801, after {bursts} full bursts", 0.72 + 0.1 * min(3, bursts),
        lambda: (lambda s: ([shot(s, dt=0.2 if i % 3 else 0.7) for i in range(3 * bursts)], shot(s, dt=0.7))[1])(royal(talent=3)))
row("aw05s01", "ctaw05s01", "a800: empty after five hits, bullets back", 3, lambda: (lambda s: ([shot(s) for _ in range(5)], s.ammo["kinetic"][2])[1])(royal(spread=False, nodes=1)))
row("aw05s01", "ctaw05s01", "a801: empty after five bursts, bullets back", 3,
    lambda: (lambda s: ([shot(s, dt=0.2 if i % 3 else 0.7) for i in range(15)], s.ammo["kinetic"][2])[1])(royal(nodes=1)))
row("aw05s01", "ctaw05s01_01", "precise", 1.2, lambda: shot(royal(spread=False, nodes=2), True))
row("aw05s01", "ctaw05s01_02", "chain", 50 * 1.33, lambda: (lambda s: (shot(s), besides(s, N))[1])(royal(spread=False, nodes=3)))

# ---- machine guns, autos ----
row("aw01s01", "e160", "rate after 18 shots", 1.5, lambda: (lambda s: ([shot(s) for _ in range(18)], hands(s, "incFireSpeed"))[1])(fight("aw01s01", "e160")))
row("aw01s01", "ctaw01s01", "rate after 12 shots (1200 a minute)", 1 / 0.3 - 1, lambda: (lambda s: ([shot(s) for _ in range(12)], hands(s, "incFireSpeed"))[1])(fight("aw01s01", "e160", nodes=1)))
row("aw01s01", "ctaw01s01_01", "comes back while stowed, five seconds", 38, lambda: (lambda s: (s.ammo["kinetic"].__setitem__(2, 0), setattr(s, "slot", "energy"), wait(s, 5.0), s.ammo["kinetic"][2])[3])(fight("aw01s01", nodes=2)), 0.25)
crit = lambda s: ([shot(s) for _ in range(6)], shot(s))[1]
row("aw02s03", "e199", "after many hits", 2.0, lambda: crit(fight("aw02s03", "e199")))
row("aw02s03", "ctaw02s03", "after many hits", 2.5, lambda: crit(fight("aw02s03", "e199", nodes=1)))
row("aw02s03", "ctaw02s03_02", "after many hits", 2.8, lambda: crit(fight("aw02s03", "e199", nodes=3)))
row("aw02s03", "ctaw02s03_01", "six more hits give back", 4, lambda: (lambda s: ([shot(s) for _ in range(4)], s.ammo["kinetic"].__setitem__(2, 20), [shot(s) for _ in range(6)], s.ammo["kinetic"][2] - 14)[3])(fight("aw02s03", "e199", nodes=2)))


# ---- scouts ----
def polar(s):
    for _ in range(4):
        shot(s, True)
    shot(s)
    return s


row("aw03s01", "aw03s01", "a precise hit gives the bullet back", 15, lambda: (lambda s: (shot(s, True), s.ammo["kinetic"][2])[1])(fight("aw03s01")))
for nodes, foe, name, rank in ((0, 1, "aw03s01", 1.0), (0, 2, "e220", 1.5), (0, 3, "e220", 2.5), (3, 1, "ctaw03s01_02", 1.75)):
    row("aw03s01", name, f"the fifth shot explodes, tier {foe}", 3 * rank, lambda: (lambda s: besides(wait(s, 0.55), N) / s.hit)(polar(fight("aw03s01", "e220", nodes=nodes, foe=foe))))
row("aw03s01", "aw03s01", "then it burns, five seconds", 2.0, lambda: (lambda s: (wait(s, 0.55), besides(wait(s, 5.2), M) / s.hit)[1])(polar(fight("aw03s01"))))
row("aw03s01", "ctaw03s01_01", "then it burns, five seconds", 4.0, lambda: (lambda s: (wait(s, 0.55), besides(wait(s, 5.2), M) / s.hit)[1])(polar(fight("aw03s01", nodes=2))))
row("aw03s01", "ctaw03s01", "precise kill explodes", 1.5, lambda: (lambda s: (kill(s, True), besides(s, M) / s.hit)[1])(fight("aw03s01", nodes=1)))
row("aw03s02", "aw03s02", "fire of a shot from the hip, a second", 32, lambda: (lambda s: (shot(s), besides(wait(s, 1.02), M) / combat.better(s.weapons["U"]))[1])(fight("aw03s02")))
row("aw03s02", "aw03s02", "fire of an aimed one, a second", 20, lambda: (lambda s: (setattr(s.perks, "aims", clock[0]), shot(s), besides(wait(s, 1.02), M) / combat.better(s.weapons["U"]))[2])(fight("aw03s02")))
row("aw03s02", "ctaw03s02", "five seconds of rest: hit", 1.3, lambda: (lambda s: (shot(s), shot(s, dt=6.0))[1])(fight("aw03s02", nodes=1)))
row("aw03s02", "ctaw03s02_02", "five seconds of rest: hit", 1.6, lambda: (lambda s: (shot(s), shot(s, dt=6.0))[1])(fight("aw03s02", nodes=3)))
row("aw03s02", "ctaw03s02", "three bullets a second", 9, lambda: (lambda s: (s.ammo["kinetic"].__setitem__(2, 2), shot(s), wait(s, 4.02), s.ammo["kinetic"][2] - 1)[3])(fight("aw03s02", nodes=1)), 0.4)
fool = lambda s, weak=False: ([shot(s, True) for _ in range(2)], shot(s, weak))[1]
row("aw03s03", "aw03s03", "body after two precise", 2.0, lambda: fool(fight("aw03s03")))
row("aw03s03", "aw03s03", "and a bullet back", 13, lambda: (lambda s: (fool(s), s.ammo["kinetic"][2])[1])(fight("aw03s03")))
row("aw03s03", "ctaw03s03_01", "two bullets back", 14, lambda: (lambda s: (fool(s), s.ammo["kinetic"][2])[1])(fight("aw03s03", nodes=2)))
row("aw03s03", "ctaw03s03", "precise meanwhile", 1.25, lambda: fool(fight("aw03s03", nodes=1), True))
row("aw03s03", "e215", "precise meanwhile, at least", 1.25, lambda: fool(fight("aw03s03", "e215"), True))
row("aw03s03", "ctaw03s03_02", "rate meanwhile (180)", 0.2001, lambda: (lambda s: (fool(s, True), hands(s, "incFireSpeed"))[1])(fight("aw03s03", nodes=3)))
row("aw03s04", "ctaw03s04_01", "scout, after three precise", 1.54, lambda: ((lambda s: ([shot(s, True) for _ in range(3)], shot(s, True))[1])(fight("aw03s04", "e208", nodes=2))))
row("aw03s04", "ctaw03s04_01", "its rate", 0.18, lambda: ((lambda s: ([shot(s, True) for _ in range(3)], hands(s, "incFireSpeed"))[1])(fight("aw03s04", "e208", nodes=2))))


def seeker(charges, nodes=0):
    s = fight("aw03s04", "e208", nodes=nodes)
    for _ in range(charges):
        shot(s, True)
    switch(s)
    s.dealt = []
    s.arms.lands(668, M, {})
    return s.dealt[0][1] / combat.better(s.weapons["U"])


row("aw03s04", "aw03s04", "the switch fills it", 20, lambda: (lambda s: ([shot(s) for _ in range(9)], switch(s), s.ammo["kinetic"][2])[2])(fight("aw03s04", "e208")))
row("aw03s04", "e208", "explosion without charge", 249, lambda: seeker(0))
row("aw03s04", "e208", "with 15 charges", 249 * 4, lambda: seeker(18))
row("aw03s04", "ctaw03s04", "with 20 charges", 249 * 5, lambda: seeker(25, 1))

# ---- fusion, linear ----
row("aw04s02", "aw04s02", "fire, all of it", 1.0, lambda: (lambda s: (shot(s), besides(wait(s, 2.6), M) / s.boom)[1])(fight("aw04s02")))
row("aw04s02", "ctaw04s02_02", "fire, all of it", 1.6, lambda: (lambda s: (shot(s), besides(wait(s, 2.6), M) / s.boom)[1])(fight("aw04s02", nodes=3)))
row("aw04s02", "ctaw04s02_01", "a kill spreads it, all of it", 2.0, lambda: (lambda s: (kill(s), besides(wait(s, 5.1), M) / s.boom)[1])(fight("aw04s02", nodes=2)))
row("aw04s02", "ctaw04s02", "two near: draw time", -0.5, lambda: hands(fight("aw04s02", nodes=1), "prepareTime"))
row("aw05s03", "aw05s03", "against the shield of an element", 5.25, lambda: fight("aw05s03").arms.pierces("aw05s03"))
row("aw05s03", "aw05s03", "against that of a Shinka", 1.5, lambda: fight("aw05s03").arms.pierces("aw05s03", True))
row("aw05s03", "ctaw05s03_01", "a broken shield explodes", 1.0, lambda: (lambda s: (s.perks.cracked(M, "aw05s03"), besides(s, N) / s.hit)[1])(fight("aw05s03", nodes=2)))


# ---- submachine guns, sidearms ----
def arc(s, *_):
    s.arms.attacked(1)
    return s


row("aw06s01", "aw06s01", "after an arc hit", 1.5, lambda: shot(arc(fight("aw06s01"))))
row("aw06s01", "ctaw06s01_01", "after an arc hit", 1.75, lambda: shot(arc(fight("aw06s01", nodes=2))))
row("aw06s01", "aw06s01", "what a second arc hit costs", 0.8, lambda: arc(fight("aw06s01")).arms.attacked(1))
row("aw06s01", "ctaw06s01_01", "what a second arc hit costs", 0.75, lambda: arc(fight("aw06s01", nodes=2)).arms.attacked(1))


def risk(nodes=0):
    s = arc(fight("aw06s01", "e162", nodes=nodes))
    random.random = lambda: 0.0
    shot(s)
    return s


row("aw06s01", "e162", "chain, on the first", 1.2, lambda: (lambda s: besides(s, M) / s.hit)(risk()))
row("aw06s01", "e162", "chain, on the next", 0.8, lambda: (lambda s: besides(s, N) / s.hit)(risk()))
row("aw06s01", "ctaw06s01_02", "chain, on the next", 0.8 * 1.33, lambda: (lambda s: besides(s, N) / s.hit)(risk(3)))
row("aw06s02", "ctaw06s02_02", "after 25 shots", 1.5, lambda: (lambda s: ([shot(s, dt=0.1) for _ in range(25)], shot(s, dt=0.1))[1])(fight("aw06s02", nodes=3)))
row("aw07s01", "ctaw07s01_01", "5 metres", 1.4, lambda: shot(fight("aw07s01", nodes=2)))
row("aw07s01", "ctaw07s01_01", "8 metres", 1.2, lambda: shot(fight("aw07s01", nodes=2), monster=N))


def sun(left, nodes=0, talent=0):
    s = fight("aw07s02", "e217", nodes=nodes, talent=talent)
    shot(s), shot(s, monster=N)
    s.ammo["kinetic"][2] = round(combat.magazine("aw07s02")[0] * left)
    s.dealt = []
    reload(s)
    return s


row("aw07s02", "e217", "reload sets it off, magazine full", 6.0, lambda: (lambda s: besides(s, M) / s.hit)(sun(1.0)))
row("aw07s02", "e217", "half of the magazine", 9.0, lambda: (lambda s: besides(s, M) / s.hit)(sun(0.5)))
row("aw07s02", "e217", "nearly empty", 10.5, lambda: (lambda s: besides(s, M) / s.hit)(sun(0.1)))
row("aw07s02", "ctaw07s02_02", "nearly empty", 13.5, lambda: (lambda s: besides(s, M) / s.hit)(sun(0.1, 3)))
row("aw07s02", "aw07s02_talent", "nearly empty, tier 3", 12.3, lambda: (lambda s: besides(s, M) / s.hit)(sun(0.1, 0, 3)))
row("aw07s02", "ctaw07s02_01", "two set off", 1.2, lambda: shot(sun(0.1, 2)))

# ---- shotguns, hand cannons ----
ember = lambda nodes: (lambda s: ([shot(s) for _ in range(5)], s)[1])(fight("aw08s03", "e184", nodes=nodes))
row("aw08s03", "e184", "fifth hit", 1.2, lambda: (lambda s: ([shot(s) for _ in range(4)], shot(s))[1])(fight("aw08s03", "e184")))
row("aw08s03", "ctaw08s03", "the fifth explodes", 4.0, lambda: (lambda s: besides(s, N) / s.hit)(ember(1)))
row("aw08s03", "ctaw08s03_02", "the fifth explodes", 8.0, lambda: (lambda s: besides(s, N) / s.hit)(ember(3)))
row("aw08s05", "e216", "the fifth precise hit: lightning", 3.6, lambda: (lambda s: ([shot(s, True) for _ in range(5)], besides(s, M) / s.hit)[1])(fight("aw08s05", "e216")))
row("aw08s05", "ctaw08s05_02", "the sixth", 1.8, lambda: (lambda s: ([shot(s, True) for _ in range(6)], besides(s, M) / s.hit)[1])(fight("aw08s05", "e216", nodes=3)))


def volley(left, nodes=0):
    s = fight("aw09s01", "e188", nodes=nodes)
    s.ammo["kinetic"][2] = left
    switch(s)
    return shot(s)


row("aw09s01", "aw09s01", "volley of eight", 1.8, lambda: volley(8))
row("aw09s01", "aw09s01", "volley of two", 1.2, lambda: volley(2))
row("aw09s01", "ctaw09s01", "volley of eight", 2.0, lambda: volley(8, 1))
row("aw09s01", "ctaw09s01_01", "one by one: the fourth", 1.9, lambda: (lambda s: ([shot(s) for _ in range(3)], shot(s))[1])(fight("aw09s01", nodes=2)))
row("aw09s02", "e186", "precise after a precise kill", 1.8, lambda: (lambda s: (kill(s, True), shot(s, True))[1])(fight("aw09s02", "e186")))
row("aw09s02", "ctaw09s02_02", "precise after a precise hit, with the node before", 1.8 * 1.15, lambda: (lambda s: (shot(s, True), shot(s, True))[1])(fight("aw09s02", "e186", nodes=3)))

# ---- snipers ----
row("aw10s01", "e100", "after a shield of its element", 2.0, lambda: (lambda s: (s.perks.cracked(M, "aw10s01", same=True), shot(s))[1])(fight("aw10s01", "e100")))
row("aw10s01", "e100", "the sixth shot", 1.0, lambda: (lambda s: (s.perks.cracked(M, "aw10s01", same=True), [shot(s) for _ in range(5)], shot(s))[2])(fight("aw10s01", "e100")))
row("aw10s01", "ctaw10s01", "a strong enemy", 1.2, lambda: shot(fight("aw10s01", nodes=1, foe=3)))
row("aw10s02", "aw10s02", "one round of four (OURS: +50 % for each)", 3.0, lambda: (lambda s: (switch(s), shot(s))[1])(fight("aw10s02")))
row("aw10s02", "ctaw10s02", "one round of four, precise", 3.2, lambda: (lambda s: (switch(s), shot(s, True))[1])(fight("aw10s02", nodes=1)))
row("aw10s02", "aw10s02_talent", "after four precise kills", 3.6, lambda: (lambda s: ([kill(s, True) for _ in range(4)], switch(s), shot(s))[2])(fight("aw10s02", talent=3)))
row("aw10s02", "ctaw10s02_02", "precise, a strong enemy", 1.2, lambda: shot(fight("aw10s02", nodes=3, foe=3), True))
row("aw10s04", "aw10s04", "precise kill: arrow", 1.0, lambda: (lambda s: (kill(s, True), besides(s, M) / s.hit)[1])(fight("aw10s04")))
row("aw10s04", "ctaw10s04_02", "precise kill: arrow", 1.3, lambda: (lambda s: (kill(s, True), besides(s, M) / s.hit)[1])(fight("aw10s04", nodes=3)))
row("aw10s04", "e203", "and its four small ones after that, two for each", 3.0, lambda: (lambda s: ([shot(s, True) for _ in range(2)], besides(wait(s, 1.5), N) / s.hit)[1])(fight("aw10s04", "e203")))
row("aw10s04", "e203", "two quick precise hits: the storm", 3.0, lambda: (lambda s: ([shot(s, True) for _ in range(2)], besides(s, N) / s.hit)[1])(fight("aw10s04", "e203")))

# ---- bows ----
row("aw11s01", "e161", "the shot after a precise kill", 1.5, lambda: (lambda s: (kill(s, True), shot(s), besides(s, N) / s.hit)[2])(fight("aw11s01", "e161")))
row("aw11s01", "ctaw11s01", "after any kill", 1.5, lambda: (lambda s: (kill(s), shot(s), besides(s, N) / s.hit)[2])(fight("aw11s01", "e161", nodes=1)))
row("aw11s01", "ctaw11s01_02", "after a kill", 2.25, lambda: (lambda s: (kill(s), shot(s), besides(s, N) / s.hit)[2])(fight("aw11s01", "e161", nodes=3)))
row("aw11s02", "aw11s02", "poison of a precise hit, all of it", 1.2, lambda: (lambda s: (shot(s, True), besides(wait(s, 2.6), M) / s.hit)[1])(fight("aw11s02")))
row("aw11s02", "aw11s02", "the one next to it", 1.2, lambda: (lambda s: (shot(s, True), besides(wait(s, 2.6), N) / s.hit)[1])(fight("aw11s02")))
row("aw11s02", "ctaw11s02_02", "poison, all of it", 1.6, lambda: (lambda s: (shot(s, True), besides(wait(s, 2.6), M) / s.hit)[1])(fight("aw11s02", nodes=3)))
row("aw11s02", "e222", "poison, all of it, a common enemy", 1.56, lambda: (lambda s: (shot(s, True), besides(wait(s, 2.6), M) / s.hit)[1])(fight("aw11s02", "e222")))

# ---- heavy ----
row("aw14s01", "aw14s01", "the drill, all of it", 0.6, lambda: (lambda s: (shot(s), besides(wait(s, 0.7), M) / s.boom)[1])(fight("aw14s01")))
row("aw14s01", "ctaw14s01", "with the explosion", 1.1, lambda: (lambda s: (shot(s), besides(wait(s, 1.2), M) / s.boom)[1])(fight("aw14s01", nodes=1)))
row("aw14s01", "ctaw14s01_02", "with the explosion", 1.6, lambda: (lambda s: (shot(s), besides(wait(s, 1.2), M) / s.boom)[1])(fight("aw14s01", nodes=3)))
row("aw15s03", "e183", "fire, all of it", 0.2, lambda: (lambda s: (shot(s, blast=True), besides(wait(s, 5.1), M) / s.boom)[1])(fight("aw15s03", "e183")))
row("aw15s03", "ctaw15s03", "the third rocket", 0.4, lambda: (lambda s: ([shot(s, blast=True) for _ in range(2)], besides(wait(s, 0.35), N) / s.boom)[1])(fight("aw15s03", "e183", nodes=1)))
row("aw15s03", "ctaw15s03_01", "the third rocket", 1.0, lambda: (lambda s: ([shot(s, blast=True) for _ in range(2)], besides(wait(s, 0.35), N) / s.boom)[1])(fight("aw15s03", "e183", nodes=2)))
row("aw15s03", "ctaw15s03_02", "explosion", 1.18, lambda: shot(fight("aw15s03", nodes=3), blast=True))
row("aw16s01", "aw16s01", "its grenade", 5.1, lambda: shot(fight("aw16s01"), blast=True))
row("aw16s01", "ctaw16s01_02", "its grenade", 5.1 * 1.4, lambda: shot(fight("aw16s01", nodes=3), blast=True))
row("aw16s01", "e213", "bullets for the kill of a grenade", 6, lambda: (lambda s: (s.ammo["kinetic"].__setitem__(2, 10), shot(s, blast=True), kill(s), s.ammo["kinetic"][2] - 9)[3])(fight("aw16s01", "e213")))
row("aw13s02", "e187", "charged", 1.5, lambda: shot(fight("aw13s02", "e187"), blast=True, data={118: 1.0}))
row("aw13s02", "ctaw13s02_01", "charged", 2.0, lambda: shot(fight("aw13s02", "e187", nodes=2), blast=True, data={118: 1.0}))
row("aw16s05", "e205", "a plate while aiming takes, share of all he has", 0.2, lambda: (lambda s: (setattr(s.perks, "aims", clock[0]), wait(s, 0.1), s.arms.plate[0] / (s.combat.full["hp"] + s.combat.full["shield"]))[2])(fight("aw16s05", "e205")))
row("aw16s05", "e205", "a solar hit costs", 1 - 0.156, lambda: (lambda s: (setattr(s.perks, "aims", clock[0]), wait(s, 0.1), s.arms.attacked(2))[2])(fight("aw16s05", "e205")))
row("aw16s05", "ctaw16s05", "a solar hit costs", 1 - 0.378, lambda: (lambda s: (setattr(s.perks, "aims", clock[0]), wait(s, 0.1), s.arms.attacked(2))[2])(fight("aw16s05", "e205", nodes=1)))
row("aw16s06", "aw16s06", "a kill calls lightning", 3.0, lambda: (lambda s: (kill(s), besides(s, N) / s.hit)[1])(fight("aw16s06")))
row("aw16s06", "ctaw16s06_01", "the eighth hit", 4.5, lambda: (lambda s: ([shot(s) for _ in range(8)], besides(s, M) / s.hit)[1])(fight("aw16s06", "e204", nodes=2)))
row("aw16s06", "ctaw16s06", "bullets with a lightning", 7, lambda: (lambda s: (s.ammo["kinetic"].__setitem__(2, 10), kill(s), s.ammo["kinetic"][2] - 10)[2])(fight("aw16s06", nodes=1)))
row("aw20s01", "e202", "from the hip, through the first", 1.2, lambda: shot(fight("aw20s01", "e202"), more=(N,)))
row("aw20s01", "ctaw20s01", "from the hip, through the first", 1.45, lambda: shot(fight("aw20s01", "e202", nodes=1), more=(N,)))
row("aw20s01", "e202", "aimed and precise", 1.8, lambda: (lambda s: (setattr(s.perks, "aims", clock[0]), shot(s, True))[1])(fight("aw20s01", "e202")))
row("aw20s01", "ctaw20s01_02", "each bolt of four", 0.9, lambda: shot(fight("aw20s01", nodes=3)))


# ---- what the client gets: the passives of the weapon in his hands ----
def told(weapon, *names, **more):
    s = fight(weapon, *names, **more)
    s.guids[s.avatar_id] = b"1"
    s.abilities.known = {"SkillLite_skillData": {}, "Slot_slotData": {}}
    for _ in range(2):
        s.arms.tell()
    return s.abilities.known["SkillLite_skillData"]


row("aw05s01", "a801", "its passive (the burst of three) runs in the client", 1, lambda: told("aw05s01", "a801")[384]["cid"] > 0)
row("aw05s01", "a800", "its passive runs in the client", 1, lambda: told("aw05s01", "a800")[383]["cid"] > 0)
row("aw16s01", "aw16s01", "its passive (two grenades) runs in the client", 1, lambda: told("aw16s01")[377]["cid"] > 0)
row("aw02s03", "aw02s03", "its passive (the rate) runs in the client", 1, lambda: told("aw02s03")[491]["cid"] > 0)
row("aw01s02", "e107", "its passive (the rate) runs in the client", 1, lambda: told("aw01s02", "e107")[340]["cid"] > 0)
row("aw16s06", "e204", "its passive (the rate) runs in the client", 1, lambda: told("aw16s06", "e204")[1247]["cid"] > 0)
# against other players nothing of it may fail, with any exotic weapon
fine = tried = 0
for weapon in sorted({entry["weapon"] for entry in rows}):
    s = fight(weapon, nodes=2, talent=3)
    him = types.SimpleNamespace(avatar_id=M, position=(5.0, 0.0, 0.0), abilities=types.SimpleNamespace(form=None),
                                combat=types.SimpleNamespace(life={"hp": 50.0, "shield": 0.0}, full={"hp": 100.0}, dead=False))
    for weak, blast in ((True, False), (False, False), (False, True)):
        tried += 1
        s.perks.fire(s.slot, {})
        amount = s.perks.against(him, weak, blast, 5.0)
        s.perks.struck(M, s.perks.target(him), weak, blast, 5.0, 100.0)
        s.perks.killed(M, s.perks.target(him), weak, weapon)
        fine += amount > 0
row("all", "", "hits on a player, three for each weapon", tried, lambda: fine)
if os.environ.get("MEASURES"):
    with open(os.environ["MEASURES"], "w", encoding="utf-8") as file:
        json.dump(rows, file, ensure_ascii=False, indent=1)
done()
