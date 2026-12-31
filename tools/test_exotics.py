"""What exotic weapons do by themselves, their catalysts and talents, in simulated fights: python -I tools/test_exotics.py

Needs your own runtime/tables, see simfight.py."""
import os
import random
import sys
import types

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
import storms  # noqa: E402
from simfight import check, clock, combat, done  # noqa: E402

M, N, FAR = b"M" * 16, b"N" * 16, b"F" * 16
common = next(k for k, v in combat.table("BasePrefab/MonsterPrefab").items() if v.get("numericTier", 1) == 1 and v.get("DifficultyTemplate"))
dice = random.random


def fight(weapon, *names, nodes=None, talent=0):
    """With this weapon in his hands: these perks, {group: last node} of its catalyst, and the tier of its third slot. Two enemies near, one far."""
    clock[0] += 1000
    random.random = lambda: 0.999
    s = simfight.session()
    s.combat.props()
    s.weapons = {"U": {"weaponID": weapon, "perkList": list(names), "level": 1}, "V": {"weaponID": "aw03a04", "perkList": [], "level": 1}}
    s.avatar["catalysts"] = {weapon: nodes or {}}
    if talent:
        s.resonance.state["slots"][weapon] = {"3": {"isUnlocked": True, "starLevel": talent, "fixedAffix": {"affixId": 0, "value": 0}, "randomAffixList": []}}
    size, rest = combat.magazine(weapon)
    s.slot, s.ammo = "kinetic", {"kinetic": ["U", weapon, size, rest or 100], "energy": ["V", "aw03a04", 1, 500]}
    s.perks.reset()
    s.foes = {}
    for monster, x in ((M, 5.0), (N, 8.0), (FAR, 60.0)):
        s.foes[monster] = types.SimpleNamespace(prefab_id=common, pos=[x, 0.0, 0.0], walker=None, eid=monster, immune=False)
        s.monsters[monster] = s.full[monster] = 1e6
        s.places[monster] = s.foes[monster].pos
    s.enemies.find = s.foes.get
    s.dealt = []
    s.combat.strength = lambda mine, explosion, prefab, hit, share=1.0, closed=(): (100.0 * share, bool(hit.get("weak")))
    s.damage = lambda monster, hit, amount, weak=False, how=None, **more: s.dealt.append((monster, amount, how))
    return s


def shot(s, weak=False, monster=M, dt=0.2):
    """What one shot does, for 1 without anything."""
    clock[0] += dt
    s.perks.fire("kinetic")
    s.ammo["kinetic"][2] = max(0, s.ammo["kinetic"][2] - 1)
    s.dealt = []
    s.abilities.hit(None, monster, {})
    s.shoot(monster, {"weak": weak, combat.KEY_HIT_POS: [5.0, 0.0, 0.0]}, False)
    return s.dealt[0][1] / 100


def kill(s, weak=False, monster=N, how="weapon"):
    s.perks.killed(monster, s.foes[monster], weak, s.ammo["kinetic"][1] if how == "weapon" else how)


def reload(s):
    size = combat.magazine(s.ammo["kinetic"][1])[0]
    s.perks.reloaded("kinetic")
    s.ammo["kinetic"][2] = size


def node(weapon, *wanted):
    """The state of a catalyst that has these nodes unlocked, whatever comes with them."""
    s = simfight.session()
    groups = [str(group) for group in combat.table("WeaponCatalystNodeData")]
    for group in groups:
        for last in range(1, 9):
            s.avatar["catalysts"] = {weapon: {group: last}}
            if set(wanted) <= {*s.catalysts.perks(weapon)}:
                return {group: last}
    found = {}
    for one in wanted:
        found.update(node(weapon, one) if len(wanted) > 1 else {})
    assert found, wanted
    return found


# Concerto: each kill 20 % more, four times, until he dies; with it a kill fills the magazine
s = fight("aw07s01")
check("Concerto: nothing yet", shot(s), 1.0)
kill(s)
check("Concerto: the first kill fills nothing", s.ammo["kinetic"][2], combat.magazine("aw07s01")[0] - 1)
check("Concerto: one kill", shot(s), 1.2)
kill(s)
check("Concerto: with Vivid the magazine is full again", s.ammo["kinetic"][2], combat.magazine("aw07s01")[0])
for _ in range(4):
    kill(s)
check("Concerto: at most four", shot(s), 1.8)
clock[0] += 60
check("Concerto: it lasts", shot(s), 1.8)
s.perks.died()
check("Concerto: until he dies", shot(s), 1.0)
kill(s, how=1)
check("Concerto: not by an ability", shot(s), 1.0)
s = fight("aw07s01", nodes=node("aw07s01", "ctaw07s01"))
kill(s)
check("Concerto: the catalyst", shot(s), 1.25)
s = fight("aw07s01", talent=3)
for _ in range(20):
    shot(s)
check("Concerto: the talent, 20 bullets, and 10 % more for each", shot(s), 1.3)
s = fight("aw07s01", talent=1)
for _ in range(38):
    shot(s)
check("Concerto: 40 at the first tier", shot(s), 1.0)
check("Concerto: 3 % there", shot(s), 1.23)

# SUROS Regime: the second half of the magazine
s = fight("aw01s02")
size = combat.magazine("aw01s02")[0]
check("SUROS: first half", shot(s), 1.0)
s.ammo["kinetic"][2] = size // 2 + 1
check("SUROS: the last of the first half", shot(s), 1.0)
check("SUROS: second half", shot(s), 1.5)
s.combat.hurt = clock[0]
kill(s)
check("SUROS: health only now and then", s.combat.hurt, clock[0])
random.random = lambda: 0.0
kill(s)
check("SUROS: and then it does", s.combat.hurt < clock[0], True)
reload(s)
check("SUROS: without the node a reload ends it", shot(s), 1.0)

# Until Its Eternal Death: Judgment
s = fight("aw08s05")
check("Judgment: the first hit", shot(s, True), 1.0)
check("Judgment: one", shot(s), 1.2)
check("Judgment: not for others", shot(s, monster=N), 1.0)
for _ in range(7):
    shot(s, True)
check("Judgment: at most five", shot(s), 2.0)
clock[0] += 8
check("Judgment: gone after 8 seconds", shot(s), 1.0)
s = fight("aw08s05", nodes=node("aw08s05", "ctaw08s05"))
for _ in range(5):
    shot(s, True)
kill(s, monster=M)
check("Judgment: spreads, three at most", s.exotics.stacks(N), 3)
check("Judgment: only near", s.exotics.stacks(FAR), 0)

# Manifesto: it burns, every quarter of a second for five seconds
s = fight("aw07s02")
shot(s)
s.dealt = []
base = combat.weapon("aw07s02")[1]["maxHitDamageMonster"] * combat.better(s.weapons["U"])
for _ in range(70):
    clock[0] += 0.1
    s.exotics.tick(clock[0])
check("Manifesto: twenty times half", sum(amount for _, amount, _ in s.dealt), base * 10, 1e-3)
check("Manifesto: over", len(s.exotics.fires), 0)
s = fight("aw07s02", nodes=node("aw07s02", "ctaw07s02"))
shot(s)
kill(s, monster=M)
check("Manifesto: the fire goes over to who is near", sorted(s.exotics.fires) == [N], True)
s = fight("aw07s02", talent=3)
s.ammo["kinetic"][2] = 0
s.perks.reloaded("kinetic")
check("Manifesto: the talent makes it faster", s.exotics.hands()["incFireSpeed@add@Exotic@kinetic"], 0.3)

# Crimson: the last of three
s = fight("aw08s02", nodes=node("aw08s02", "ctaw08s02"))
check("Crimson: each third one", [round(shot(s), 3) for _ in range(6)] == [1, 1, 1.3, 1, 1, 1.3], True)
s = fight("aw08s02", nodes=node("aw08s02", "ctaw08s02"), talent=3)
for _ in range(9):
    shot(s, True)
check("Crimson: the talent, for the first two", [round(shot(s), 3) for _ in range(3)] == [1.3, 1.3, 1.3], True)

# Izanagi's Burden, Jötunn, Monte Carlo
s = fight("aw10s02", "e218")
shot(s, True)
kill(s, True)
check("Izanagi: a bullet", s.ammo["kinetic"][2], combat.magazine("aw10s02")[0])
check("Izanagi: precise ones hurt twice as much", shot(s, True), 2.0)
check("Izanagi: others do not", shot(s), 1.0)
s = fight("aw04s02", "e219")
kill(s)
reload(s)
check("Jötunn: a third after one kill", shot(s), 1.15)
check("Jötunn: the other weapon is loaded", s.ammo["energy"][2], combat.magazine("aw03a04")[0])
s = fight("aw10s04", nodes=node("aw10s04", "ctaw10s04_01"))
kill(s, True)
check("Cloudstrike: precise ones after a bolt", shot(s, True), 1.3)
clock[0] += 5
check("Cloudstrike: for five seconds", shot(s, True), 1.0)

# Sweet Business: longer and longer
s = fight("aw01s01", nodes=node("aw01s01", "ctaw01s01_02"))
found = [round(shot(s, dt=0.1), 3) for _ in range(45)]
check("Sweet Business: at once", found[0], 1.0)
check("Sweet Business: two seconds", found[25], 1.25)
check("Sweet Business: four seconds", found[-1], 1.5)
check("Sweet Business: a pause", shot(s, dt=1.0), 1.0)

# ---- storms.py: lightning, explosions, fire and poison, as shares of a plain shot ----

def same(what, got, want):
    if got != want:
        print("     ", what, got, "not", want)
    check(what, got == want, True)


def pays(s, monster=None):
    """What has been dealt since the last look by all that is not a shot, as so many shots: {enemy: how many}."""
    plain, found = storms.Foes(s.exotics.storms, "U").plain, {}
    for who, amount, how in s.dealt:
        if how is None:
            found[who] = round(found.get(who, 0) + amount / plain, 3)
    s.dealt = []
    return found if monster is None else found.get(monster, 0)


def wait(s, seconds):
    """Time goes by. Returns what that has cost whom."""
    s.dealt = []
    for _ in range(round(seconds * 10)):
        clock[0] += 0.1
        s.exotics.tick(clock[0])
    return pays(s)


def every(weapon):
    """All nodes of its catalyst."""
    return node(weapon, *[f"ct{weapon}{end}" for end in ("", "_01", "_02")])


s = fight("aw03s01", "e220")
s.ammo["kinetic"][2] = 9
for _ in range(4):
    shot(s, True)
same("Polaris Lance: precise hits cost no bullet", s.ammo["kinetic"][2], 9)
same("Polaris Lance: nothing explodes yet", wait(s, 2), {})
shot(s)
same("Polaris Lance: the fifth explodes, and it burns", wait(s, 7), {M: 5.0, N: 5.0})
shot(s)
same("Polaris Lance: only that one", wait(s, 7), {})
for number in range(5):
    shot(s, number < 4)
mine = s.weapons.pop("U")
s.exotics.tick(clock[0] + 1)  # it was due after he had taken the weapon apart
s.weapons["U"] = mine
same("Polaris Lance: no explosion of a weapon that is gone", wait(s, 7), {})
boss = next(k for k, v in combat.table("BasePrefab/MonsterPrefab").items() if v.get("numericTier") == 6)
s.foes[M].prefab_id = boss
for _ in range(5):
    shot(s, True)
same("Polaris Lance: 2.5 times against a boss", wait(s, 7)[M], 12.5)
s = fight("aw03s01", nodes=every("aw03s01"))
for _ in range(5):
    shot(s, True)
same("Polaris Lance: with its catalyst", wait(s, 7), {M: 9.25, N: 9.25})
s.dealt = []
kill(s, True)
same("Polaris Lance: a precise kill explodes", pays(s), {M: 2.625})
kill(s)
same("Polaris Lance: another one does not", pays(s), {})

s = fight("aw06s01", "e162")
random.random = lambda: 0.0
same("Riskrunner: nothing by itself", (shot(s), pays(s)), (1.0, {}))
same("Riskrunner: the first Arc hit is a whole one", s.exotics.storms.braced(1), 1.0)
same("Riskrunner: the next one is less", s.exotics.storms.braced(1), 0.8)
same("Riskrunner: other elements do not count", s.exotics.storms.braced(2), 1.0)
s.ammo["kinetic"][2] = 9
same("Riskrunner: charged", shot(s), 1.5)
same("Riskrunner: lightning goes to the next one", pays(s), {M: 1.2, N: 0.8})
same("Riskrunner: and gives the bullet back", s.ammo["kinetic"][2], 9)
clock[0] += 4
kill(s)
clock[0] += 4
same("Riskrunner: a kill makes it last", shot(s), 1.5)
clock[0] += 6
same("Riskrunner: it ends", shot(s), 1.0)
random.random = lambda: 0.999
s = fight("aw06s01", "e162", nodes=every("aw06s01"))
s.characters.role = next(role for role, row in combat.table("RoleData").items() if row.get("elementType") == 1)
s.exotics.storms.cast()
same("Riskrunner: with its catalyst an Arc ability is enough", shot(s), 1.75)
same("Riskrunner: and it protects better", s.exotics.storms.braced(1), 0.75)

s = fight("aw08s03", "e184")
same("The Old Prefect: 5 % more for each hit before", [round(shot(s), 3) for _ in range(7)], [1.0, 1.05, 1.1, 1.15, 1.2, 1.25, 1.25])
s.exotics.tick(clock[0])  # what was due while he shot
same("The Old Prefect: burns for five seconds", wait(s, 7), {M: 10.0})
same("The Old Prefect: and then no more", shot(s), 1.0)
s = fight("aw08s03", "e184", nodes=every("aw08s03"))
for _ in range(5):
    shot(s)
same("The Old Prefect: explodes with the fifth", pays(s), {M: 8.0, N: 8.0})

s = fight("aw08s05", "e216")
for number in range(7):
    shot(s, True)
    same(f"08s05: lightning only with the fifth mark ({number + 1})", pays(s), {M: 3.6} if number == 4 else {})

s = fight("aw10s04", "e203")
s.foes[N].pos[0] = 6.0
for number in range(3):
    shot(s, True)
same("Cloudstrike: the third quick precise hit makes a storm", pays(s), {M: 3.0, N: 3.0})
same("Cloudstrike: two small bolts each", wait(s, 2), {M: 3.0, N: 3.0})
s = fight("aw10s04", "e203", nodes=node("aw10s04", "ctaw10s04_02"))
kill(s, True)
same("Cloudstrike: lightning where a precise kill was", pays(s), {M: 1.3})
kill(s)
same("Cloudstrike: not for others", pays(s), {})

s = fight("aw11s02", "e222")
shot(s)
same("Le Monarque: poison, 30 % more for a common one", wait(s, 4), {M: 1.56})
shot(s, True)
same("Le Monarque: a precise hit gives it to those near", wait(s, 4), {M: 1.56, N: 1.56})

s = fight("aw16s06", "e204")
kill(s)
same("16s06: lightning where one was killed", pays(s), {M: 3.0})
s.foes[N].pos[0] = 30.0
found = []
for _ in range(12):
    shot(s, dt=0.1)
    found.append(pays(s, M))
same("16s06: and with the twelfth hit", found, [0] * 11 + [3.0])
same("16s06: faster the longer he fires", s.exotics.hands(), {})
for _ in range(5):
    shot(s, dt=0.1)
same("16s06: from the 17th on", s.exotics.hands(), {"incFireSpeed@add@Exotic@kinetic": 0.333, "advPrecision@add@Exotic@kinetic": 10})
clock[0] += 1
same("16s06: a pause ends it", s.exotics.hands(), {})
s = fight("aw16s06", "e204", nodes=every("aw16s06"))
s.ammo["kinetic"][2:] = [9, 100]
kill(s)
same("16s06: with its catalyst", (pays(s), s.ammo["kinetic"][2:]), ({M: 4.5}, [16, 93]))

s = fight("aw05s01", nodes=every("aw05s01"))
size = combat.magazine("aw05s01")[0]
for number in range(size):
    if number != 1:
        shot(s)
    else:  # one goes past
        clock[0] += 0.2
        s.perks.fire("kinetic")
        s.ammo["kinetic"][2] -= 1
same("Royal Contravene: empty", s.ammo["kinetic"][2], 0)
wait(s, 0.5)
same("Royal Contravene: a bullet for each hit", s.ammo["kinetic"][2], size - 1)

s = fight("aw03s01", "e220")
for name in ("e162", "e184", "e203", "aw11s02", "e204"):  # he dies by the very shot: places does not have him any more
    s.weapons["U"]["perkList"].append(name)
s.perks.reset()
s.exotics.storms.braced(1)
random.random = lambda: 0.0
place = s.places.pop(M)
s.monsters[M] = 0
for _ in range(9):
    clock[0] += 0.2
    s.perks.fire("kinetic")
    s.perks.struck(M, s.foes[M], True, False, 5.0, 100.0)
kill(s, True, M)
wait(s, 8)
same("whoever is gone already does no harm", M in s.places, False)
random.random = dice
done()
