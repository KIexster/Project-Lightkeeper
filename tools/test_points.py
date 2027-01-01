"""Points of the texts that are easy to miss (server/kits_*.py), each with and without it, in simulated fights: python -I tools/test_points.py

Needs your own runtime/tables, see simfight.py."""
import inspect
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import fighters  # noqa: E402
import buffs  # noqa: E402
from fighters import M, N, cast, check, clock, done, hit, kits, lost, seen, shoot, shot_at, told, together, value, wait  # noqa: E402


def empty(s, *skills):
    """These abilities have nothing left, and nothing comes back by itself."""
    for skill in skills:
        kind = fighters.abilities.info(skill)["FireType"]
        s.abilities.charge(fighters.abilities.info(skill), 0.0)
        s.abilities.known["Slot_slotData"][kind]["rateData"]["base"]["rate"] = 0.0


def energy(s, skill):
    return s.abilities.energy(fighters.abilities.info(skill)["FireType"])


def hurt(s, health=1.0, shield=0.0):
    s.combat.life["hp"], s.combat.life["shield"] = health, shield


# the client takes the energy off once more when the use is over: what the server gave back before is said again
s = seen("h204")
s.abilities.cast(228, 7)
s.abilities.happens(7)
heard = []
s.abilities.set = lambda *path, value: heard.append(value) if path[-1] == "curEnergy" else None
s.abilities.refund(228, 0.5)
wait(s, 0.5)
s.abilities.ended(7)
check("a refund during the use is said twice", len(heard), 2)
check("and has grown in the meantime", 0 < heard[1] - heard[0] < 10, 1)
s.abilities.refund(228, 0.1)
s.abilities.ended(7)
check("a later one once", len(heard), 3)

# Ikora: the fourth talent pulls from farther away
for talent, held in ((), 0), ((4,), 1):
    s = seen("h102", talent)
    s.enemies.find(N).pos = s.places[N] = [9.0, 0.0, 10.0]  # between 8 and 10 metres
    cast(s, 41)
    hit(s, 41, 48)
    wait(s, 1.0)
    check(f"102: talent {talent} holds whom is 9 metres away", N in s.kit.held, held)

# Gwynn: the third trait with a Spirit that she sends
for trait in (), (3,):
    s = seen("h103", trait=trait)
    s.kit.drink()
    check(f"103: Overshield of a Spirit, trait {trait}", s.overshield.now,
          s.kit.n("b1_07") * value("103_p3_01") if trait else 0.0, 1e-3)

# Attal: Tranquil enemies are slower
s = seen("h105")
hit(s, 1652, 1028)
check("105: slower", s.kit.drag(M), 1 - value("105_a1_05"))
wait(s, value("105_a1_04") + 0.1)
check("105: no more", s.kit.drag(M), 1.0)

# Rossi: another use of his Super sends the gate off, and it hurts more the longer it has stood
costs = {}
for stands in 2.0, value("109_s1_08"), None:
    s = seen("h109")
    cast(s, 2622)
    told(s, 2622, (0.0, 0.0, 1.0))
    wait(s, stands or value("109_s1_02") - 0.2)
    check("109: he can use it again", energy(s, 2622), 100.0)
    check("109: nothing yet", s.monsters[M], 1e9)
    before = s.monsters[M]
    if stands:
        cast(s, 2622)
        check("109: that costs him nothing, and gives him nothing", energy(s, 2622) < 100 * (stands + 1) / value("109_s1_99"), 1)
    wait(s, 1.2)
    costs[stands] = before - s.monsters[M]
    wait(s, 2.0)
    check("109: the gate is gone", "gate" in s.traits.scenery.all, 0)
    check("109: it has hurt him once", before - s.monsters[M], costs[stands])
check("109: after 2 seconds", costs[2.0] / costs[None], (1 + 2 / value("109_s1_08")) / 2, 1e-2)
check("109: after 8 seconds as much as at the end", costs[value("109_s1_08")] / costs[None], 1.0, 1e-3)
s = seen("h109")
cast(s, 2622)
told(s, 2622, (0.0, 0.0, 1.0))
wait(s, 1.0)
shot_at(s, "gate", 1e9)
check("109: shot to pieces, his Super is used up", energy(s, 2622) < 3, 1)

# Ikora the Hidden
s = seen("h115")
hit(s, 1414, 950)
plain = lost(s, N, lambda: s.kit.burst(M, s.kit.spot(M), 1))
s.kit.volatile(M)
check("115: the detonation sets off Volatile Energy", lost(s, N, lambda: hit(s, 1414, 950)) / plain, 1 + value("115_a1_14"), 1e-3)
check("115: and takes it", s.kit.many("volatile", M), 0)
s = seen("h115")
hit(s, 1415, 944)
check("115: a small hole holds", s.kit.held[M] > clock[0], 1)
wait(s, value("115_a2_13") - 1.0)
hit(s, 1415, 944)
check("115: only once in a while", s.kit.held.get(M, 0.0) > clock[0], 0)
wait(s, 1.1)
hit(s, 1415, 944)
check("115: and then again", s.kit.held[M] > clock[0], 1)
s = seen("h115")
empty(s, 1414, 1415)
s.kit.empowered = True
cast(s, 1415)
check("115: Annihilation", s.kit.annihilates, 1)
wait(s, value("115_b1_06") + 0.2)
check("115: and after it", (energy(s, 1414), energy(s, 1415)) == (100 * value("115_b1_10"), 100 * value("115_b1_11")), 1)

# Kabr: the flash of the sixth talent
s = seen("h202", (6,))
cast(s, 1774)
told(s, 1774, (0.0, 0.0, 9.0))
s.kit.stacks.clear()
shot_at(s, ("wall", 1), 1e9)
check("202: a flash when they shoot it to pieces", s.kit.many("blind", M), 1)
s.kit.stacks.clear()
wait(s, value("202_a1_03") + 0.2)
check("202: and only one", s.kit.many("blind", M), 0)

# Jolder
for talent in (), (2,):
    s = seen("h204", talent)
    empty(s, 228)
    cast(s, 228)
    cast(s, 1811)
    check(f"204: the Slam recalls her shield, talent {talent}", s.kit.many("runs"), 1)
    check(f"204: energy of the Recall, talent {talent}", energy(s, 228), 100 * value("204_t5_02") if talent else 0.0, 1e-3)
    wait(s, value("204_a1_05") + 0.2)
    check("204: only once", energy(s, 228), 100 * value("204_t5_02") if talent else 0.0, 1e-3)

# Xuan Wei: the second talent heals with the explosions of his Weapon Mastery
for talent, mastery in ((), 1), ((2,), 0), ((2,), 1):
    s = seen("h205", talent, mastery=mastery, kind=kits.SHOTGUN)
    hit(s, 2522, 1712)
    hurt(s)
    shoot(s)
    check(f"205: health of the explosion, talent {talent}, mastery {mastery}", s.combat.life["hp"] - 1, s.kit.n("t2_02") if talent and mastery else 0.0, 1e-3)

# Finnala: her Super
s, other = seen("h207"), seen("h207")
cast(s, 2151)
check("207: Funerary Flames in her Super", lost(s, M, lambda: hit(s, 2147, 1572)) / lost(other, M, lambda: hit(other, 2147, 1572)), 1 + value("207_s1_08"), 1e-5)

for share in 0.25, 0.75:
    s = seen("h207")
    cast(s, 2133)
    told(s, 2133, (0.0, 0.0, 0.0))
    wait(s, value("207_a1_02") * share)
    cast(s, 2133)
    check(f"207: she takes her barrier back after {share}", len(s.kit.walls), 0)
    rate = 100 / value("207_a1_01")
    check(f"207: and gets energy for the rest, {share}", energy(s, 2133), min(100.0, 100 * (1 - share) + rate * value("207_a1_02") * share), 1.5)
s = seen("h207")
cast(s, 2133)
wait(s, value("207_a1_02") + 0.1)
check("207: nothing for one whose time is over", energy(s, 2133) < 100, 1)

# the second Kabr
s = seen("h211", trait=(3,))
check("211: far from his barriers", s.kit.precise, 0.0)
cast(s, 1387)
told(s, 1387, (0.0, 0.0, 2.0))
check("211: near one", s.kit.precise, value("211_p3_01"))
wall = s.traits.scenery.all[s.kit.walls[0][4]]
empty(s, 1387)
s.traits.scenery.wear(s.kit.walls[0][4], wall.most / 2)
cast(s, 1389)
check("211: his Super takes back what is left of it", energy(s, 1387), 50.0, 1e-3)

# Wolf: his Super makes everybody near him faster
s, ally = seen("h308"), seen("h301")
together(s, ally)
cast(s, 1781)
check("308: Wolf's Dash", (s.kit.pace, ally.traits.favored("pace")) == (value("308_s1_11"),) * 2, 1)
wait(s, value("308_s1_10") + 0.2)
check("308: over", (s.kit.pace, ally.traits.favored("pace")) == (0.0, 0.0), 1)

# Helhest: the fourth step, and what Overclocked Shot does for a Linear Fusion Rifle
for mastery, want in (3, 0.0), (4, value("309_g1_02")):
    s = seen("h309", mastery=mastery, kind=kits.LINEAR)
    s.kit.stack("salvo", 10.0)
    check(f"309: charges faster, step {mastery}", -s.traits.hands().get("prepareTime@multi@Kit@kinetic", 0.0), want)
    check(f"309: Overclocked Shot, step {mastery}", s.traits.shot(M, fighters.gun(kits.LINEAR)) > 0, mastery == 4)

# Umeko: Tangled Void
s = seen("h310")
cast(s, 217)
check("310: Tangled Void", s.kit.tangled[0] == M, 1)
check("310: only for so long", s.kit.tangled[1] - clock[0], value("310_a2_09"), 1e-5)
check("310: a precise hit", s.kit.torso(M), 1)
shoot(s)
check("310: Void Healing at its best", s.traits.array[2], s.kit.n("a2_04") * s.kit.n("a2_06"), 1e-3)
check("310: it is gone", s.kit.torso(M), 0)
s = seen("h310")
hit(s, 737, 1064)
hit(s, 737, 1064)
check("310: two of her curses make slower", s.kit.drag(M), 1 - value("310_a1_13"))

# Efrideet
for trait in (), (2,):
    s = seen("h312", trait=trait)
    cast(s, 837)
    until = s.kit.playing
    s.kit.point(10.0)
    score = s.kit.score
    wait(s, 1.0)
    cast(s, 837)
    check(f"312: another dodge keeps Competition, trait {trait}", (s.kit.playing, s.kit.score) == (until, score), 1)
for hits, back in (0, 100 * value("312_a2_05")), (1, 0.0):
    s = seen("h312")
    empty(s, 855)
    cast(s, 855)
    for _ in range(hits):
        hit(s, 855, 478)
    wait(s, 2.2)
    check(f"312: a javelin with {hits} hits gives back", energy(s, 855), back, 1e-3)

# ---- the Hidden: Stellar Projection turns a second time, and hits less then
s = seen("h115", (6,))
cast(s, 1414)
first = lost(s, M, lambda: hit(s, 1414, 754))
check("115: the second turn", lost(s, M, lambda: hit(s, 1414, 754)) / first, value("115_t6_02"), 0.01)
cast(s, 1414)
check("115: another use is whole again", lost(s, M, lambda: hit(s, 1414, 754)) / first, 1.0, 0.01)

# ---- Maru: Abyss Engulf uses up its energy, and is over when the client says so
s = seen("h206")
usual = s.abilities.known["Slot_slotData"][50]["rateData"]["base"]["rate"]
s.abilities.cast(1638, 9)
s.abilities.happens(9)
check("206: the barrier takes a hit", s.traits.absorb(100.0), 0.0)
wait(s, 2.0)
check("206: two of its eight seconds are gone", energy(s, 1638), 75.0, 3.0)
s.abilities.ended(9)
check("206: let go it is over", s.traits.absorb(100.0), 100.0)
check("206: and the energy comes back", s.abilities.known["Slot_slotData"][50]["rateData"]["base"]["rate"], usual)
s.abilities.cast(1638, 10)
s.abilities.happens(10)
wait(s, 9.0)
check("206: without energy it is over, too", s.traits.absorb(100.0), 100.0)

# ---- Finnala: Fiery Rampage hurts more the longer she has charged it
plain = None
for seconds, more in (0.0, 0.0), (1.0, 0.5), (2.0, 1.0), (7.0, 1.0):
    s = seen("h207")
    cast(s, 2147)
    s.traits.told({64: [1, "", 2147], 205: {5: {"holdTime": seconds} if seconds else {}}})
    cost = lost(s, M, lambda: hit(s, 2147, 1572))
    plain = plain or cost
    check(f"207: charged for {seconds:.0f} s", cost / plain - 1, more * value("207_a2_08"), 0.01)

# ---- Finnala: the spins of her Super
s = seen("h207")
cast(s, 2151)
check("207: a spin of her Super", lost(s, M, lambda: hit(s, 2422, 2173)) >= value("207_s1_04"), 1)
check("207: and it scorches", M in s.kit.burning, 1)

# ---- Kabr (211): the beams of his Super
def beam(s, seconds, *hits, part=None):
    s.kit.blow(1394)
    wait(s, seconds)
    s.abilities.part = part
    for spell, monster in hits:
        hit(s, 1394, spell, monster)
    wait(s, 0.2)
    s.kit.let_go(1394)


s = seen("h211")
cast(s, 1389)
first, other = s.monsters[M], s.monsters[N]
beam(s, 1.0, (896, M), (896, N), (1072, M))
check("211: the beam hits the first one once, and the one behind him", (first - s.monsters[M]) / (other - s.monsters[N]), 1 / 1.24, 0.01)
weak = next(name for name, spot in __import__("combat").weak_spots(s.enemies.find(M).prefab_id).items() if spot["isWeak"])
s.abilities.part = weak
check("211: at a weak spot", s.kit.ability(M, 1394, 1072), value("211_s1_05"))
beam(s, 0.2)
check("211: a beam that is not charged is none", s.kit.shots, 1)
beam(s, 1.0, (1072, M))
check("211: two beams, and he is still in his Super", s.abilities.until > clock[0], 1)
beam(s, 1.0, (1072, M))
check("211: after three it is over", s.abilities.until <= clock[0], 1)

# ---- Cassian: his Super begins with the energy that there is, and keeps what is left when he presses it again
for energy_, lasts in (60.0, 5.0), (120.0, 10.0):
    s = seen("h210")
    s.abilities.charge(fighters.abilities.info(1148), energy_)
    cast(s, 1148)
    check(f"210: with {energy_:.0f} of 120 Verdict lasts", s.abilities.until - clock[0], lasts, 0.1)
    wait(s, 2.0)
    cast(s, 1148)
    check("210: pressed again it is over", bool(s.abilities.form), False)
    check("210: and what is left stays", energy(s, 1148), 120.0 * (lasts - 2.0) / 10.0, 2.0)
for trait in (), (2,):
    s = seen("h210", (), trait)
    cast(s, 1148)
    wait(s, 2.0)
    until = s.abilities.until
    s.kit.flame((0.0, 0.0, 1.0))
    s.traits.tick(clock[0])
    check(f"210: a new flame prolongs Verdict, trait {trait}", s.abilities.until - until, 0.8 if trait else 0.0, 1e-3)
    s.traits.tick(clock[0])
    check("210: only once", s.abilities.until - until, 0.8 if trait else 0.0, 1e-3)
for trait in (), (3,):
    s = seen("h210", (), trait)
    cast(s, 1147)
    check(f"210: Solar Purify makes immune, trait {trait}", (s.avatar_id, buffs.IMMUNE) in s.buffs.on, bool(trait))
s = seen("h210")
cast(s, 1148)
s.abilities.spell({1: 7, 3: 5, 11: 664, 4: {7: [5.0, 0.5, 9.0]}})
wait(s, 0.5)
check("210: the hammer on the ground makes a flame", [one[0] for one in s.kit.flames] == [(5.0, 0.5, 9.0)], True)
s.abilities.spell({1: 9, 3: 5, 11: 664, 4: {7: [0.0, 1.0, 5.0]}})
hit(s, 1157, 664)
wait(s, 0.5)
check("210: one on an enemy makes only one", len(s.kit.flames), 2)
for prime in 0, 5:
    s = seen("h210")
    s.avatar["roles"]["h210"]["primeLevel"] = prime
    s.kit.flame((0.0, 0.0, 1.0))
    guard = 1 - value("210_p1_03")
    s.traits.tick(clock[0])
    less = fighters.abilities.number("@210_prime_2", 5) if prime else 0.0
    check(f"210: Ascend {prime} near a flame", s.traits.guard, guard - less, 1e-3)

# ---- nobody has a method of his own with the name of one of Kit that is called in another way, and the end of a use harms nobody
for role in kits.KITS:
    s = seen(role)
    mine = type(s.kit)
    for name, how in vars(kits.Kit).items():
        if callable(how) and getattr(mine, name) is not how:
            check(f"{role}: {name}", len(inspect.signature(getattr(mine, name)).parameters), len(inspect.signature(how).parameters))
    for number, skill in enumerate(fighters.abilities.of(role)):
        s.abilities.cast(skill, 50 + number)
        s.abilities.happens(50 + number)
        s.abilities.ended(50 + number)
done()
