"""Enemies that go for what somebody has summoned (server/lures.py), and what their hits do to it: python -I tools/test_lures.py

Needs your own runtime/tables, see simfight.py."""
import math
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
from fighters import M, N, PLACES, cast, check, clock, done, seen, shot_at, wait  # noqa: E402
import bots  # noqa: E402



def fighting(*args, **kwargs):
    """Somebody whose enemies have seen him and do not move."""
    s = seen(*args, **kwargs)
    s.settled = True
    s.enemies.groups[0].alert, s.enemies.groups[0].guests = True, []
    for enemy in s.enemies.groups[0].members:
        enemy.strike, enemy.whom, enemy.bait, enemy.group = [], None, None, None
    s.others.seen = lambda: []
    return s


def illusion(s):
    s.abilities.corruption.amount = 100.0
    cast(s, 2212)
    wait(s, 1.5)
    return next(key for key in s.kit.scenery.all if key[0] == "illusion")


def life(s, key):
    return s.kit.scenery.all[key].life


def hits(s, damage):
    """What is left of it: how hard an enemy hits depends on him, too."""
    return damage * s.combat.harder(s.enemies.find(M))


def over(s):
    s.abilities.corruption.tick(clock[0])
    wait(s, 0.3)


# ---- Estela ----
s = fighting("h108")
key = illusion(s)
full = s.abilities.number("@108_a1_05")
check("an Illusion has the health of its row", life(s, key), full)
shown = [props for _, props in s.sent if isinstance(props, dict) and props.get("prefabID", "").startswith("npc108")][-1]
check("and the client knows", shown["maxhp"], full)
s.lures.tick(clock[0])
check("enemies can go for it", len(s.lures.known), 1)
went = 0
for _ in range(200):
    s.lures.goes.clear()
    s.lures.choose(s.enemies.find(M), None, clock[0])
    went += s.lures.bait(s.enemies.find(M)) is not None
check("some do", went > 0, True)
shot_at(s, key, 50.0)
check("a hit costs it health", life(s, key), full - hits(s, 50.0))
known = next(iter(s.lures.known.values()))
s.lures.goes[M] = [known, math.inf]
check("the enemy has it as its target", s.enemies.target(s.enemies.find(M)) is known, True)
bots.AT_HIM, before = 1.0, bots.AT_HIM
s.combat.loose(77, s.enemies.find(M), 20.0, "MS")
check("a shot goes at it", s.lures.shot_at(s.enemies.find(M), 20.0, "MS", 77), True)
clock[0] += 1
s.lures.tick(clock[0])
check("and costs the same", life(s, key), full - hits(s, 70.0))
s.combat.loose(78, s.enemies.find(M), 20.0, "MS")
s.lures.shot_at(s.enemies.find(M), 20.0, "MS", 78)
s.combat.caught(78)
clock[0] += 1
s.lures.tick(clock[0])
check("but not what has hit something else", life(s, key), full - hits(s, 70.0))
bots.AT_HIM = before
shot_at(s, key, 1e6)
over(s)
check("without health it is gone", key in s.kit.scenery.all, False)
check("for the energy as well", len(s.abilities.corruption.illusions), 0)
s.lures.tick(clock[0])
check("the enemy has another target", s.lures.bait(s.enemies.find(M)) is None, True)

s = fighting("h108", (1,))  # Battle for Battle
key = illusion(s)
shot_at(s, key, 400.0)
before = life(s, key)
s.kit.battle(key, M, 50.0)
check("nothing without Misfortune", life(s, key), before)
s.traits.marks[M] = clock[0] + 10
s.kit.battle(key, M, 50.0)
check("three times what it does is health for it", life(s, key), before + 150.0)
s.kit.battle(key, M, 1e6)
check("no more than all of it", life(s, key), full)

s = fighting("h108", (), halo=1)
key = illusion(s)
shot_at(s, key, 1e6)
check("with the halo it stays", life(s, key), 1.0)
check("Ahamkara's Will is around it", any(k[0] == "will" for k in s.kit.scenery.all), True)
shot_at(s, key, 1e6)
check("nothing hurts it", life(s, key), 1.0)
wait(s, 3.1)
check("it has recovered", life(s, key), full, 1.5)
shot_at(s, key, 1e6)
over(s)
check("not twice in a row", key in s.kit.scenery.all, False)

s = fighting("h108", (2,), halo=2)
key = illusion(s)
s.kit.will(s.kit.scenery.all[key].spot)
shot_at(s, key, 100.0)
check("half of a hit in Ahamkara's Will", life(s, key), full - hits(s, 50.0))
s.kit.scenery.only("will", ())
shot_at(s, key, 100.0)
check("all of it outside", life(s, key), full - hits(s, 150.0))

for halo, flies in (5, False), (6, True):
    s = fighting("h108", (2,), halo=halo)
    key = illusion(s)
    s.kit.vision(key).saved = math.inf
    s.kit.will(s.kit.scenery.all[key].spot)
    before = s.monsters[M]
    shot_at(s, key, 1e6)
    s.sent.clear()
    over(s)
    check(f"halo {halo}: Sacrifice of a destroyed one", any(one[0] == "DisplayOnDestroy" for one in s.sent), flies)

s = fighting("h108")
cast(s, 2374)
wait(s, 2.0)
check("the one of the Super has its own", life(s, "reverie"), s.abilities.number("@108_s1_03"))
shot_at(s, "reverie", 1e6)
check("and can be destroyed", "reverie" in s.kit.scenery.all or s.kit.reverie > clock[0], False)
before = s.monsters[M]
wait(s, 2.0)
check("its beam ends", s.monsters[M], before)

# ---- Ning Fei ----
s = fighting("h305")
s.kit.double((0.0, 0.0, 8.0))
key = s.kit.clones[0][4]
check("a Clone has health", life(s, key), 2000.0)
s.lures.tick(clock[0])
check("nobody has to go for it", len(s.lures.taunted(s.enemies.groups[0].members)), 0)
shot_at(s, key, 100.0)
check("it takes a hit as it is", life(s, key), 2000.0 - hits(s, 100.0))
shot_at(s, key, 1e6)
wait(s, 0.2)
check("without health it is gone", len(s.kit.clones), 0)
for halo, share, most in (1, 0.5, 1), (6, 0.2, 2):
    s = fighting("h305", halo=halo)
    s.kit.double((0.0, 0.0, 8.0), True)
    key = s.kit.clones[0][4]
    s.lures.tick(clock[0])
    forced = [eid for eid in PLACES if s.lures.bait(s.enemies.find(eid))]
    check(f"halo {halo}: a Trickster Clone taunts", len(forced) >= most, True)
    check(f"halo {halo}: only those near it", set(s.lures.taunted(s.enemies.groups[0].members)) <= {M, N}, True)
    check(f"halo {halo}: how many", len(s.lures.taunted(s.enemies.groups[0].members)), most)
    shot_at(s, key, 100.0)
    check(f"halo {halo}: and takes less", life(s, key), 2000.0 - hits(s, 100.0) * share)
s.kit.scenery.clear()
s.lures.tick(clock[0])
check("nobody is left to go for", len(s.lures.goes), 0)
done()
