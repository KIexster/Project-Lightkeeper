"""The perks of mythic weapons and the lines of their perk upgrades (server/mythics.py) in simulated fights: python -I tools/test_mythics.py

Needs your own runtime/tables, see simfight.py. Each native perk is measured plain and enhanced (level 5), each upgrade line on a weapon that is adept
and on one that is not. MEASURES=file writes all rows, as test_arms.py does."""
import json
import math
import os
import random
import sys
import types

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import clock, combat, done  # noqa: E402
import arms  # noqa: E402
import perks  # noqa: E402

M, N, FAR = b"M" * 16, b"N" * 16, b"F" * 16
PREFABS = combat.table("BasePrefab/MonsterPrefab")


def foe(tier, race=None):
    return next(k for k, v in PREFABS.items() if v.get("numericTier") == tier and v.get("DifficultyTemplate")
                and (v.get("Property", {}).get("race") in ("Fallen", "Cabal")) == bool(race))


COMMON, ELITE, STRONG, CABAL = foe(1), foe(2), foe(3), foe(1, "Cabal")
GUN, SHOTGUN, LAUNCHER, ROCKET, SWORD, BOW, HEAVY = "aw06a04", "aw09a08", "aw05a02", "aw15a03", "aw12a02", "aw11a03", "aw15a03"
GRENADES = "aw13a04"
rows, SIZE0 = [], combat.magazine("aw06a04")[0]


def fight(perk, level=5, lines=(), gun=GUN, who=COMMON, other=(), others=(), adept=True, work=None, theirs=GUN, slot="kinetic"):
    """A weapon with this perk and its lines ("resonance"), and another one with `other` that is away."""
    clock[0] += 1000
    random.random, random.randrange = lambda: 0.999, lambda most: 0
    s = simfight.session()
    s.combat.props()
    s.combat.life = dict(s.combat.full)

    def weapon(gun, names, lines, work=None):
        made = [name + "et1" * (level == 5) for name in names]
        return {"weaponID": gun, "perkList": made, "perkLevel": [level * (level == 5)] * len(made), "level": 1, "masterWorkPerk": work,
                "resonancePerk": {name + "et1" * (level == 5): [line for line in lines if line.startswith(name)] or [f"{name}resonance00"]
                                  for name in names or ["395"]} if adept else {}}
    s.weapons = {"U": weapon(gun, [perk] if perk else [], [f"{perk}{line}" for line in lines], work), "V": weapon(theirs, other, others)}
    away = "energy" if slot == "kinetic" else "kinetic"
    s.size = s.perks.size("U") if False else combat.magazine(gun)[0]
    s.slot, s.ammo = slot, {slot: ["U", gun, s.size, 500], away: ["V", theirs, combat.magazine(theirs)[0], 500]}
    s.perks.reset()
    s.foes = {}
    for monster, x in ((M, 5.0), (N, 6.0), (FAR, 60.0)):
        s.foes[monster] = types.SimpleNamespace(prefab_id=who, pos=[x, 0.0, 0.0], walker=None, eid=monster, immune=False)
        s.monsters[monster] = s.full[monster] = 1e9
        s.places[monster] = s.foes[monster].pos
    s.enemies.find = s.foes.get
    s.dealt = []
    s.combat.strength = lambda mine, blast, prefab, hit, share=1.0, closed=(): (100.0 * share, bool(hit.get("weak")))
    s.damage = lambda monster, hit, amount, weak=False, how=None, **more: s.dealt.append((monster, amount, how))
    s.base = combat.weapon(gun)[1].get("maxHitDamageMonster", 0.0) * combat.better(s.weapons["U"])
    return s


def shot(s, weak=False, blast=False, on=(M,), dt=0.2, data=None, whole=None, miss=False):
    """What a shot does, for 1 without anything."""
    clock[0] += dt
    if whole is not None and hasattr(s, "mythics"):
        s.mythics.seen([(None, 3, {18: {M.decode(): [0] * whole}})])
    try:
        s.perks.fire(s.slot, data or {})
    except TypeError:  # an older server
        s.perks.fire(s.slot)
    s.ammo[s.slot][2] = max(0, s.ammo[s.slot][2] - 1)
    s.dealt = []
    s.perks.many = max(s.perks.many, len(on))
    for m in () if miss else on:
        s.shoot(m, {"weak": weak, combat.KEY_HIT_POS: list(s.foes[m].pos)}, blast)
    return next((amount for _, amount, how in s.dealt if how), 0) / 100


def besides(s, monster):
    return sum(amount for one, amount, how in s.dealt if not how and one == monster) / 100


def kill(s, weak=False, monster=N, how=None):
    s.dealt = []
    s.perks.killed(monster, s.foes[monster], weak, how or s.ammo[s.slot][1])
    return s


def reload(s):
    more = s.perks.reloaded(s.slot)
    s.ammo[s.slot][2] = s.perks.size("U") + more
    return s


def wait(s, seconds, step=0.1):
    for _ in range(round(seconds / step)):
        clock[0] += step
        s.perks.session.upgrades.tick(clock[0])
        if hasattr(s, "mythics"):
            s.mythics.tick(clock[0])
    return s


def left(s, number):
    s.ammo[s.slot][2] = number
    return s


def life(s, share):
    s.combat.life["hp"] = share * s.combat.full["hp"]
    return s


def hands(s, what, slot=None):
    """The sum of what the client gets for one attribute of the weapon."""
    wanted = s.handling.wanted(clock[0])
    return sum(value for key, value in wanted.items() if key.startswith(what + "@") and key.endswith("@" + (slot or s.slot)))


def cut(s, heavy=False, charged=True, dt=1.0, on=(M,), weak=False):
    """A blow with a sword."""
    clock[0] += dt
    s.perks.heavy = heavy
    if heavy:
        s.perks.swing(charged)
    try:
        s.perks.fire(s.slot, {})
    except TypeError:
        s.perks.fire(s.slot)
    s.blades.spend(s.slot, 110002 if heavy else 110000)
    s.dealt = []
    for m in on:
        s.shoot(m, {"weak": weak, combat.KEY_HIT_POS: list(s.foes[m].pos)}, False)
    return next(amount for _, amount, how in s.dealt if how) / 100


def do(s, *steps):
    """All of them, and what the last one gives."""
    result = None
    for step in steps:
        result = step(s)
    return result


def row(perk, level, when, promised, measured, tolerance=2e-3):
    try:
        got = float(measured())
    except Exception as error:  # an older server does not have all of it
        got = None
        if not os.environ.get("MEASURES"):
            print(perk, level, when, repr(error))
    good = got is not None and abs(got - promised) <= tolerance * max(1.0, abs(promised))
    simfight.results[good] += 1
    rows.append(dict(weapon="", perk=perk, level=level, when=when, promised=round(promised, 4), measured=None if got is None else round(got, 4), ok=good))
    if not good and not os.environ.get("MEASURES"):
        print(f"FAILED {perk} {level} ({when}): {got}, not {promised}")


def native(perk, when, plain, enhanced, *steps, base=1.0, **more):
    """A native perk, plain and at level 5."""
    row(perk, 1, when, plain, lambda: do(fight(perk, 1, **more), *steps))
    row(perk, 5, when, enhanced, lambda: do(fight(perk, 5, **more), *steps))


def line(name, when, on, off, *steps, **more):
    """An upgrade line: on an adept weapon, and the same without it because the weapon is not adept."""
    perk = perks.SUFFIX.sub("", name)
    lines = [name[len(perk):]]
    if perk.startswith("ot"):
        more["work"] = perk
        perk = None
    row(name, 5, when, on, lambda: do(fight(perk, 5, lines, **more), *steps))
    row(name, 5, when + ", weapon not adept", off, lambda: do(fight(perk, 5, lines, adept=False, **more), *steps))


HIT, WEAK, BLAST = shot, lambda s: shot(s, True), lambda s: shot(s, blast=True)
TOP, LOW = (lambda s: left(s, s.size)), (lambda s: left(s, 3))
KILL, PRECISE_KILL = kill, lambda s: kill(s, True)


def times(number, step):
    return lambda s: [step(s) for _ in range(number)][-1]


def rounds(step, begin=5):
    """How many bullets a step brings (a shot takes one)."""
    return lambda s: (left(s, begin), step(s), s.ammo[s.slot][2] - begin)[2]


def rate(s):
    return hands(s, "incFireSpeed")


def swings(s):
    return hands(s, "SwingSpeedUpRatio")


def reserve(step):
    return lambda s: (step(s), 500 - s.ammo[s.slot][3])[1]


# ---- damage of guns ----
def ill(kinds):
    def step(s):
        s.nine.gifts.marks = {M: {number: 1 for number in range(kinds)}}
    return step


for kinds in (0, 1, 3, 5):
    native("269", f"{kinds} bad effects on it", 1 + 0.15 * min(3, kinds), 1 + 0.2 * min(3, kinds), ill(kinds), HIT)
line("269resonance", "second hit, nothing else on it", 1.2, 1.0, HIT, HIT)
line("269resonance02", "precise, three effects", 1.7, 1.6, ill(3), WEAK)
FULL, HALF = lambda s: shot(s, whole=10), lambda s: shot(s, whole=6)
native("279", "after one full spread", 1.2, 1.25, FULL, FULL, gun=SHOTGUN)
native("279", "after five", 1.6, 1.75, times(6, FULL), gun=SHOTGUN)
native("279", "after one that was not full", 1.0, 1.0, lambda s: s.mythics.seen([(None, 3, {18: {M.decode(): [0] * 10}})]), HALF, HALF, gun=SHOTGUN)
native("279", "after a reload", 1.0, 1.0, times(4, FULL), reload, FULL, gun=SHOTGUN)
line("279resonance", "bullets with the third", 0, -1, FULL, FULL, rounds(FULL), gun=SHOTGUN)
line("279resonance02", "after five", 1 + 4 * 0.25 * 0.9, 1.75, times(6, FULL), gun=SHOTGUN)
native("313", "the shot after two precise ones", 3.0, 4.0, WEAK, WEAK, HIT)
native("313", "bullets that it takes", -3, -4, WEAK, WEAK, rounds(HIT, 9))
native("324", "rate after a full spread", 0.25, 0.3, FULL, rate, gun=SHOTGUN)
native("324", "reload after a full spread", 30, 30, FULL, lambda s: hands(s, "addonReloadTime"), gun=SHOTGUN)
native("324", "rate, four seconds later", 0.0, 0.0, FULL, lambda s: wait(s, 4), rate, gun=SHOTGUN)
line("324resonance", "bullets with the third full spread", 0, -1, FULL, FULL, rounds(FULL), gun=SHOTGUN)
line("324resonance02", "bullets with the sixth hit", 0, -1, times(5, HIT), rounds(HIT), gun=SHOTGUN)
native("360", "after one kill", 1.12, 1.16, KILL, HIT)
native("360", "after seven", 1.6, 1.8, times(7, KILL), HIT)
native("360", "rate after five", 0.25, 0.3, times(5, KILL), rate)
native("360", "nine seconds later", 1.0, 1.0, times(7, KILL), lambda s: wait(s, 9), HIT)


def finish(s):
    skills = combat.table("ReliquaryData")[s.characters.role[1:]]["activeSkill_4"]
    kill(s, how=int(skills[0] if isinstance(skills, list) else skills))


line("360resonance", "after a finisher", 1.8, 1.0, finish, HIT)
line("360resonance", "the finisher of anybody else's weapon (rate)", 0.3, 0.0, finish, rate)
native("369", "the fifth hit", 1.0, 1.0, times(5, HIT))
native("369", "the sixth", 1.5, 1.6, times(6, HIT))
native("369", "seven seconds later", 1.0, 1.0, times(5, HIT), lambda s: wait(s, 7), HIT)


def other_hand(s):
    s.slot = "energy"
    s.perks.swap("energy")
    return shot(s)


native("369", "the other weapon on it", 1.5, 1.6, times(5, HIT), other_hand)
line("369resonance", "bullets for the kill of a marked one (half of the magazine)", round(combat.magazine(GUN)[0] * 0.5), 0, times(5, HIT),
     rounds(lambda s: kill(s, monster=M)))
native("370", "after one kill", 1.15, 1.2, KILL, HIT)
native("370", "after six kills", 1.6, 1.8, times(6, KILL), HIT)
native("370", "rate after one", 0.08, 0.1, KILL, rate)
native("370", "bullets for a precise kill", round(combat.magazine(GUN)[0] * 0.25), round(combat.magazine(GUN)[0] * 0.25), rounds(PRECISE_KILL))
line("370resonance02", "bullets for a precise kill", round(combat.magazine(GUN)[0] * 0.4), round(combat.magazine(GUN)[0] * 0.25), rounds(PRECISE_KILL))
native("371", "after two kills", 1.3, 1.4, times(2, KILL), HIT)
native("371", "after six kills", 1.6, 1.8, times(6, KILL), HIT)
native("371", "bullets that a shot takes then", 0, 0, times(4, KILL), rounds(HIT))
line("371resonance", "after four kills, a primary weapon", 1.92, 1.8, times(4, KILL), HIT)
line("371resonance", "rate after four kills, a power weapon", 0.15, 0.0, times(4, KILL), rate, slot="energy")
native("372", "a strong enemy", 2.0, 2.4, HIT, who=STRONG)
native("372", "a common one", 1.0, 1.0, HIT)
native("372", "bullets on a strong one", -2, -2, rounds(HIT), who=STRONG)
native("375", "any hit", 1.35, 1.45, HIT)
native("375", "rate after ten shots", 0.5, 0.5, times(10, HIT), rate)
native("375", "rate two seconds later", 0.0, 0.0, times(10, HIT), lambda s: wait(s, 2), rate)
native("376", "an elite", 1.3, 1.4, HIT, who=ELITE, gun=SHOTGUN)
native("376", "a common one", 1.0, 1.0, HIT, gun=SHOTGUN)
native("378", "the direct hit", 2.5, 3.0, HIT, gun=ROCKET)
native("378", "the explosion, two enemies", 1.16, 1.2, lambda s: shot(s, blast=True, on=(M, N)), gun=ROCKET)


def stow(seconds):
    def step(s):
        s.slot = "energy"
        s.perks.swap("energy")
        wait(s, seconds)
        s.slot = "kinetic"
        s.perks.swap("kinetic")
    return step


native("380", "after five seconds away", 1.6, 1.75, stow(5.05), HIT)
native("380", "the sixth shot after that", 1.0, 1.0, stow(5.05), times(6, HIT))
line("380resonance", "the sixth shot after five seconds", 1.75, 1.0, stow(5.05), times(6, HIT))
line("380resonance02", "the first shot", 2.0, 1.75, stow(5.05), HIT)
line("380resonance02", "the second", 1.75, 1.75, stow(5.05), HIT, HIT)
native("382", "rate", 0.8, 1.0, rate)
native("382", "reload time with an empty magazine", 0.4, 0.3, lambda s: left(s, 1), HIT, lambda s: hands(s, "reloadTime"))
line("382resonance", "the direct hit", 1.25, 1.0, HIT)


def seeds(number):
    return lambda s: ([shot(s, blast=True) for _ in range(number)], s.__setattr__("dealt", []), s.perks.reloaded(s.slot), besides(s, M))[3]


native("383", "two warheads, reload", 1.2, 1.6, seeds(2), gun=GRENADES)
native("383", "two warheads, the enemy dies", 1.2, 1.6, BLAST, BLAST, lambda s: kill(s, monster=M), lambda s: besides(s, N), gun=GRENADES)
line("383resonance", "three warheads", 2.4 * 1.1, 2.4, seeds(3), gun=GRENADES)
line("383resonance", "five warheads", 4.0 * 1.15, 4.0, seeds(5), gun=GRENADES)
line("387resonance02", "the third shot after two precise hits without a kill", 1 + 4 * perks.numbers("387et1")["num_0"], 1 + 2 * perks.numbers("387et1")["num_0"], WEAK, WEAK, HIT)
native("391", "after a magazine with six precise hits", 1.3, 1.375, times(6, WEAK), reload, HIT)
native("391", "after one with twelve", 1.6, 1.75, times(12, WEAK), reload, HIT)
native("391", "the magazine after that", 1.0, 1.0, times(12, WEAK), reload, HIT, reload, HIT)
line("391resonance", "half of the magazine precise", 1.75, 1 + 0.75 * min(12, math.ceil(combat.magazine(GUN)[0] / 2)) / 12,
     times(math.ceil(combat.magazine(GUN)[0] / 2), WEAK), reload, HIT)
native("392", "the first shot", 1.8, 2.0, reload, HIT)
native("392", "the second, no kill", 1.4, 1.5, reload, HIT, HIT)
native("392", "the second after a kill", 1.8, 2.0, reload, HIT, KILL, HIT)
native("392", "the second after a broken shield", 1.8, 2.0, reload, HIT, lambda s: s.perks.cracked(M, GUN), HIT)
line("392resonance", "the third, no kill", 1.6, 1.5, reload, HIT, HIT, HIT)
native("394", "precise, first half", 1.25, 1.3, WEAK)
native("394", "precise, second half after two precise", 1.35, 1.42, WEAK, WEAK, LOW, WEAK)
native("394", "precise, second half after seven", 1.5, 1.6, times(7, WEAK), LOW, WEAK)
native("394", "not precise", 1.0, 1.0, HIT)
line("394resonance02", "bullets with the third hit on a strong one, second half", 0, -1, LOW, HIT, HIT, rounds(HIT, 5), who=STRONG)


def brick(s):
    s.perks.picked("energy")


native("398", "after a heavy brick", 1.4, 1.5, brick, HIT, theirs=HEAVY)
native("398", "after a reload", 1.0, 1.0, brick, reload, HIT, theirs=HEAVY)
native("398", "more in the brick, bullets of a magazine of 8", 2, 2, lambda s: (brick(s), s.ammo["energy"][3] - 500)[1], theirs=SHOTGUN)
line("398resonance", "bullets with a heavy brick", combat.magazine(GUN)[0] - 5, 0, rounds(brick), theirs=HEAVY)
native("403", "second half", 1.5, 1.6, LOW, HIT)
native("403", "first half", 1.0, 1.0, HIT)
for share, plain, best in ((1.0, 1.0, 1.0), (0.8, 1.25, 1.3), (0.5, 1.375, 1.45), (0.2, 1.5, 1.6)):
    native("405", f"{share:.0%} health", plain, best, lambda s, share=share: life(s, share), HIT)
line("405resonance02", "bullets at 20 % health", 0, -1, lambda s: life(s, 0.2), rounds(HIT))
native("610", "the splinter of a precise hit", perks.numbers("610")["num_0"] / combat.weapon(GUN)[1]["hitRatio"], perks.numbers("610et1")["num_0"] / combat.weapon(GUN)[1]["hitRatio"], WEAK, lambda s: besides(s, N))
line("610resonance02", "the splinter of a precise hit", perks.numbers("610et1")["num_0"], perks.numbers("610et1")["num_0"] / combat.weapon(GUN)[1]["hitRatio"], WEAK, lambda s: besides(s, N))


def lucky(s):
    random.random = lambda: 0.1
    s.foes[FAR].pos = s.places[FAR] = [7.0, 0.0, 0.0]


line("610resonance", "the second splinter, with luck (30 %)", perks.numbers("610et1")["num_0"], 0.0, lucky, HIT, lambda s: besides(s, FAR))
line("614resonance", "after a kill with full health", 1 + perks.numbers("614et1")["num_1"] / 2, 1.0, KILL, HIT)


def empty(share):
    def step(s):
        size, rest = combat.magazine(HEAVY)
        s.ammo["energy"][2:] = 0, round((size + rest) * share)
    return step


HELP = perks.numbers("617et1")["num_0"]
row("617resonance02", 5, "half of the heavy ammunition left", 1 + HELP, lambda: do(fight(None, theirs=HEAVY, other=["617"], others=["617resonance02"]), empty(0.5), HIT), 0.03)
row("617resonance02", 5, "half of the heavy ammunition left, weapon not adept", 1 + HELP / 2, lambda: do(fight(None, theirs=HEAVY, other=["617"], others=["617resonance02"], adept=False), empty(0.5), HIT), 0.03)
row("617resonance", 5, "reload time of the other one, a third left", -0.15, lambda: do(fight(None, theirs=HEAVY, other=["617"], others=["617resonance"]), empty(0.3), lambda s: hands(s, "reloadTime")))
row("617resonance", 5, "reload time of the other one, a third left, weapon not adept", 0.0, lambda: do(fight(None, theirs=HEAVY, other=["617"], others=["617resonance"], adept=False), empty(0.3), lambda s: hands(s, "reloadTime")))
native("620", "cartridges at once into an empty one", 4, 4, lambda s: (left(s, 0), s.mythics.single("kinetic", "U", 1, 0))[1], gun=SHOTGUN)
native("620", "the second time", 1, 2, lambda s: (left(s, 4), s.mythics.single("kinetic", "U", 1, 0))[1], gun=SHOTGUN)
native("620", "into one that is not empty", 1, 1, lambda s: (left(s, 2), s.mythics.single("kinetic", "U", 1, 2))[1], gun=SHOTGUN)
line("620resonance", "one of them for nothing", 1, 0, lambda s: (left(s, 0), s.mythics.single("kinetic", "U", 1, 0), s.ammo["kinetic"][3] - 500)[2], gun=SHOTGUN)


def feeds(level, lines=(), hits=1, more=(), adept=True):
    """The heavy weapon hits precisely, then the main one shoots."""
    def run():
        s = fight(None, level, theirs=GUN, other=["624"], others=[f"624{one}" for one in lines], adept=adept)
        s.slot = "energy"
        s.weapons["U"], s.weapons["V"] = s.weapons["U"], s.weapons["V"]
        for _ in range(hits):
            shot(s, True)
        s.slot = "kinetic"
        s.perks.swap("kinetic")
        return do(s, *more)
    return run


SIZE = combat.magazine(GUN)[0]
row("624", 1, "the main weapon, precise", 1.45, feeds(1, more=[WEAK]))
row("624", 5, "the main weapon, precise", 1.6, feeds(5, more=[WEAK]))
row("624", 5, "not precise", 1.0, feeds(5, more=[HIT]))
row("624", 1, "bullets that have it, one hit", round(0.3 * SIZE), feeds(1, more=[lambda s: s.mythics.count["U", "fed"]]))
row("624", 5, "bullets that have it, ten hits", round(2.5 * SIZE), feeds(5, hits=10, more=[lambda s: s.mythics.count["U", "fed"]]))
row("624resonance02", 5, "bullets that have it, ten hits", round(3.0 * SIZE), feeds(5, ["resonance02"], hits=10, more=[lambda s: s.mythics.count["U", "fed"]]))
row("624resonance02", 5, "bullets that have it, ten hits, weapon not adept", round(2.5 * SIZE), feeds(5, ["resonance02"], hits=10, more=[lambda s: s.mythics.count["U", "fed"]], adept=False))
for adept in (True, False):
    row("624resonance", 5, "bullets for it with a precise hit of the main one" + ("" if adept else ", weapon not adept"), int(adept),
        lambda adept=adept: (lambda s: (s.ammo["energy"].__setitem__(2, 1), shot(s, True), s.ammo["energy"][2] - 1)[2])(
            fight(None, other=["624"], others=["624resonance"], adept=adept)))
line("631resonance", "after a precise and a plain hit", 1 + 0.75 * perks.numbers("631et1")["num_0"], 1 + 0.5 * perks.numbers("631et1")["num_0"], WEAK, HIT, HIT)
line("636resonance", "bullets for a kill with a full magazine", round(SIZE * perks.numbers("636et1")["num_0"]), 0, rounds(KILL, SIZE))
row("636resonance02", 5, "a bullet above the magazine, with 636resonance", 1.15, lambda: do(fight("636", 5, ["resonance", "resonance02"]), KILL, HIT))
row("636resonance02", 5, "a bullet above the magazine, with 636resonance, weapon not adept", 1.0, lambda: do(fight("636", 5, ["resonance", "resonance02"], adept=False), KILL, HIT))
line("296resonance", "bullets for a kill in the second half", round(SIZE * 0.2), 0, rounds(KILL, 3))
line("323resonance", "handling and reload", 40, 0, lambda s: hands(s, "addonReloadTime") + hands(s, "addonOperationalCoe"))
line("323resonance02", "how much faster he goes", 0.15, 0.0, lambda s: hands(s, "incSprintSpeed", "entity"))
DRAWN = lambda s: shot(s, True, data={118: 1.2})  # noqa: E731
native("803", "precise, a perfect draw", 1.6, 1.0 + perks.numbers("803et1")["num_0"], DRAWN, gun=BOW)
native("803", "precise, not drawn all the way", 1.0, 1.0, lambda s: shot(s, True, data={118: 0.7}), gun=BOW)
native("803", "the next draw time", -0.2, -0.3, DRAWN, lambda s: hands(s, "prepareTime"), gun=BOW)
line("803resonance02", "precise, a perfect draw, a strong enemy", 1.15 + perks.numbers("803et1")["num_0"], 1.0 + perks.numbers("803et1")["num_0"], DRAWN, gun=BOW, who=STRONG)
native("154", "the eight small bombs", 0.48, 0.64, BLAST, lambda s: besides(s, N), gun=ROCKET)

# ---- those whose numbers are elsewhere (perks.py, upgrades.py) and the ones that the client does itself ----
V = lambda name, what: perks.numbers(name)[what]  # noqa: E731


def runs(s, name):
    """Whether the client gets the passive of a line of the weapon in his hands."""
    entries = {entry for _, entry in arms.passives(name)}
    return bool(entries) and entries <= set(s.arms.wanted().values())


for name, gun, what in (("313resonance", GUN, "reload +20 with an empty magazine"), ("317resonance", LAUNCHER, "explosion 30 % wider"),
                        ("621resonance", SWORD, "swing 25 % faster")):
    line(name, f"the client does it: {what}", 1, 0, lambda s, name=name: runs(s, name), gun=gun)


def spaced(s, away):
    s.foes[N].pos = s.places[N] = [5.0 + away, 0.0, 0.0]


BOMBS = V("154et1", "range")
line("154resonance", "the small bombs at 1.5 times their range", 0.64, 0.0, lambda s: spaced(s, 1.5 * BOMBS), BLAST, lambda s: besides(s, N), gun=ROCKET)
G217, G220 = V("217et1", "num_0"), V("220et1", "num_0")
native("217", "after one kill", 1 + V("217", "num_0"), 1 + G217, KILL, HIT)
line("217resonance", "eight seconds after a kill", 1 + G217, 1.0, KILL, lambda s: shot(s, dt=8))
line("217resonance02", "after one precise kill", 1 + 2 * G217, 1 + G217, PRECISE_KILL, HIT)
native("220", "precise after a precise kill", 1 + V("220", "num_0"), 1 + G220, PRECISE_KILL, WEAK)
line("220resonance", "precise after a precise kill far away", 1 + 2 * G220, 1 + G220,
     lambda s: s.upgrades.__setattr__("away", 60.0), lambda s: kill(s, True, FAR), WEAK)
line("220resonance02", "precise after six precise kills", 1 + 4 * G220, 1 + 3 * G220, times(6, PRECISE_KILL), WEAK)
native("226", "after 30 kills", 1 + 15 * V("226", "num_0"), 1 + 20 * V("226et1", "num_0"), times(30, KILL), HIT)
line("226resonance", "after 30 kills", 1 + 24 * V("226et1", "num_0"), 1 + 20 * V("226et1", "num_0"), times(30, KILL), HIT)
line("226resonance02", "after three kills", 1 + 6 * V("226et1", "num_0"), 1 + 3 * V("226et1", "num_0"), times(3, KILL), HIT)
line("291resonance", "after eight kills", 1 + 6 * V("291et1", "num_0"), 1 + 5 * V("291et1", "num_0"), times(8, KILL), HIT)
line("310resonance", "precise after a precise hit on a strong one", 1 + 2 * V("310et1", "num_1"), 1 + V("310et1", "num_1"), WEAK, WEAK, who=STRONG)
line("312resonance", "bullets with the third precise hit", 0, -1, WEAK, HIT, WEAK, HIT, rounds(WEAK))
line("368resonance", "bullets with the third precise hit", 0, -1, WEAK, WEAK, rounds(WEAK))
native("323", "alone", 1 + V("323", "num_0"), 1 + V("323et1", "num_0"), HIT)
native("385", "first half of the magazine", 1 + V("385", "num_0"), 1 + V("385et1", "num_0"), reload, HIT)
native("385", "second half, no kill", 1 + V("385", "num_1"), 1 + V("385et1", "num_1"), reload, HIT, LOW, HIT)
native("387", "after three hits without a kill", 1 + 3 * V("387", "num_0"), 1 + 3 * V("387et1", "num_0"), HIT, HIT, HIT, HIT)
line("386resonance02", "nine seconds after the enemy that he has hit is dead", 1 + V("386et1", "num_1"), 1.0, HIT, lambda s: kill(s, monster=M), lambda s: shot(s, dt=9))
line("389resonance02", "eleven seconds after a kill", 1.0 + V("389et1", "num_0"), 1.0, KILL, lambda s: shot(s, dt=11))
line("658resonance02", "nine seconds after five kills near", 1 + 5 * V("658et1", "num_0"), 1.0, times(5, KILL), lambda s: shot(s, dt=9))
native("614", "after a kill with little health", 1 + V("614", "num_1"), 1 + V("614et1", "num_1"), lambda s: life(s, 0.3), KILL, HIT)
native("636", "bullets for a kill", round(SIZE0 * V("636", "num_0")), round(SIZE0 * V("636et1", "num_0")), rounds(KILL, 2))
native("404", "alone", 1 + V("404", "num_0"), 1 + V("404et1", "num_0"), HIT)
native("404", "rate, alone", V("404", "num_0"), V("404et1", "num_0"), rate)
for name in ("169", "402"):
    native(name, "alone (it needs others)", 1.0, 1.0, WEAK)
native("633", "alone he lacks nobody", 1 + V("633", "num_0"), 1 + V("633et1", "num_0"), HIT)
def cracked(s):
    s.perks.shield = [clock[0]] * 4


row("ot106", 1, "bullets for a kill, his shield is broken", round(SIZE0 * 0.2), lambda: do(fight(None, work="ot106"), cracked, rounds(KILL, 2)))
row("ot106", 1, "bullets for the fourth kill", 0, lambda: do(fight(None, work="ot106"), cracked, times(3, KILL), rounds(KILL, 2)))
row("ot104", 1, "how much more of the damage is left from far away", 0.15, lambda: (lambda s: (s.weapons["U"].__setitem__("uid", "U"), s.weaponry.farthest(s.weapons["U"]))[1])(
    fight(None, work="ot104")))


def dying(s):
    s.monsters[M] = 0.2 * s.full[M]


native("616", "a body shot counts as a precise one, the enemy has 20 % health", *2 * [combat.weapon(GUN)[1]["hitRatio"]], dying, HIT)
native("296", "damage, last bullet", 1 + V("296", "num_0"), 1 + V("296et1", "num_0"), lambda s: left(s, 1), HIT)

# ---- swords ----
def energy(s):
    """What sharpen gets, as a share of the sword's energy."""
    s.given = 0.0
    type(s.abilities).whets = property(lambda self: 10.0)  # class_whets: seconds
    s.abilities.known = {"SkillLite_skillData": {}, "Slot_slotData": {14: {"maxEnergy": 100.0, "skillID": 0, "curEnergy": 0.0}}}

    def sharpen(points=None):
        s.given += 1.0 if points is None else points / 100
    s.abilities.sharpen = sharpen


BLADE = dict(gun=SWORD)
LIGHT, CHARGE = cut, lambda s: cut(s, True)
line("287resonance", "energy after a charged hit on a weak enemy", 0.5, 0.0, lambda s: (s.monsters.__setitem__(M, 4e8), energy(s), CHARGE(s), s.given)[3], **BLADE)
line("287resonance02", "bullets for a charged kill", -2, -3, rounds(lambda s: (CHARGE(s), kill(s)), 40), **BLADE)


line("331resonance", "a light hit six seconds after a charged one", 1 + perks.numbers("331et1")["num_1"], 1.0, CHARGE, lambda s: cut(s, dt=perks.numbers("331et1")["num_2"] + 1), **BLADE)
line("331resonance", "a light hit seven seconds after a charged one", 1.0, 1.0, CHARGE, lambda s: cut(s, dt=7), **BLADE)
line("331resonance02", "a light hit after a charged one", 1.15 + perks.numbers("331et1")["num_1"], 1 + perks.numbers("331et1")["num_1"], CHARGE, LIGHT, **BLADE)
native("334", "charged", 1.0, 1.2, CHARGE, **BLADE)
native("334", "ready again at once after twice the time", 1, 1, energy, lambda s: s.mythics.__setattr__("sharp", clock[0] - 1e3), lambda s: type(s.abilities).whets, CHARGE,
       lambda s: s.mythics.tick(clock[0] + 0.1), lambda s: s.given, **BLADE)
line("334resonance", "energy with the second charged hit on the same", 0.25, 0.0, energy, CHARGE, CHARGE, lambda s: s.given, **BLADE)
for share, slow, fast in ((1.0, 0.0, 0.0), (0.6, 0.25, 0.35), (0.4, 0.35, 0.5)):
    native("621", f"swing, {share:.0%} health", slow, fast, lambda s, share=share: life(s, share), swings, **BLADE)
    native("621", f"energy comes back so much faster, {share:.0%} health", 1 + slow, 1 + fast, lambda s, share=share: life(s, share), lambda s: s.mythics.whet(), **BLADE)
line("621resonance02", "a light hit, 60 % health", 1.15, 1.0, lambda s: life(s, 0.6), LIGHT, **BLADE)
native("651", "the third light hit", 2.2, 2.5, times(3, LIGHT), **BLADE)
native("651", "the second", 1.0, 1.0, times(2, LIGHT), **BLADE)
native("651", "charged after six light ones", 1.8, 2.2, times(6, LIGHT), CHARGE, **BLADE)
line("651resonance", "light, little ammunition", 1.15, 1.0, lambda s: left(s, 3), LIGHT, **BLADE)
line("651resonance", "charged, little ammunition", 1.3, 1.0, lambda s: left(s, 3), CHARGE, **BLADE)
native("652", "the third light hit", 1.2, 1.2, times(3, LIGHT), **BLADE)
native("652", "charged after five light ones", 1.8, 2.0, times(5, LIGHT), CHARGE, **BLADE)
native("652", "charged once more", 1.0, 1.0, times(5, LIGHT), CHARGE, CHARGE, **BLADE)
native("652", "charged once more after a kill", 1.8, 2.0, times(5, LIGHT), CHARGE, KILL, CHARGE, **BLADE)
line("652resonance", "bullets, a strong one killed by a charged blow", 0, -3, times(5, LIGHT), rounds(lambda s: (CHARGE(s), kill(s)), 40), who=STRONG, **BLADE)


def parry(number):
    def step(s):
        s.mythics.parrying = 1
        for _ in range(number):
            s.mythics.attacked()
            clock[0] += 3.1
        s.mythics.parrying = None
    return step


native("653", "light after a parry", 1.5, 1.6, parry(1), LIGHT, **BLADE)
native("653", "charged after a parry", 2.2, 2.5, parry(1), CHARGE, **BLADE)
native("653", "the eleventh light one", 1.0, 1.0, parry(1), times(11, LIGHT), **BLADE)
line("653resonance", "energy comes back so much faster, 30 layers", 1.6, 1.0, parry(4), lambda s: s.mythics.whet(), **BLADE)
DRAW = lambda s: s.perks.swap("kinetic")  # noqa: E731
native("655", "light after it is drawn", 1.25, 1.3, DRAW, LIGHT, **BLADE)
native("655", "swing after it is drawn", 0.25, 0.3, DRAW, swings, **BLADE)
native("655", "seven seconds later", 1.0, 1.0, DRAW, lambda s: cut(s, dt=7), **BLADE)
line("655resonance", "the third light one, enemies near", 1.6, 1.3, DRAW, times(3, LIGHT), **BLADE)
line("655resonance", "the fourth", 1.3, 1.3, DRAW, times(4, LIGHT), **BLADE)
native("656", "a charged kill: around it, in plain hits", 1.0, 1.25, CHARGE, KILL, lambda s: besides(s, M) * 100 / s.base, **BLADE)
line("656resonance", "a charged hit that leaves less than 30 %", 1.25, 0.0, lambda s: s.monsters.__setitem__(M, 2e8), CHARGE, lambda s: besides(s, N) * 100 / s.base, **BLADE)
native("657", "light", 1.4, 1.5, LIGHT, **BLADE)
native("657", "swing", 0.2, 0.25, swings, **BLADE)
native("657", "energy comes back so much faster", 0.5, 0.5, lambda s: s.mythics.whet(), **BLADE)
line("657resonance", "bullets for a charged blow", -2, -3, rounds(lambda s: (CHARGE(s), s.mythics.tick(clock[0] + 0.1)), 40), **BLADE)
native("659", "light after three light ones", 1.6, 1.75, times(4, LIGHT), **BLADE)
native("659", "charged after a charged one", 2.2, 2.5, CHARGE, CHARGE, **BLADE)
native("659", "charged after a charged one, another enemy", 1.0, 1.0, CHARGE, lambda s: cut(s, True, on=(N,)), **BLADE)
line("659resonance", "the first charged one", 1.3, 1.0, CHARGE, **BLADE)
native("660", "charged", 1.5, 1.6, CHARGE, **BLADE)
native("660", "bullets for it", -4, -4, rounds(CHARGE, 40), **BLADE)
line("660resonance", "bullets, with a kill", -3, -4, rounds(lambda s: (CHARGE(s), kill(s)), 40), **BLADE)


def twice(s):
    total = 0
    for _ in range(4):
        s.upgrades.ready["U"] = 2
        left(s, 40)
        cut(s, True)
        s.mythics.tick(clock[0] + 0.1) if hasattr(s, "mythics") else None
        total += s.ammo["kinetic"][2] - 40
    return total


line("630resonance02", "bullets for four strong charged blows", -8, -12, twice, **BLADE)

for skill, blow in ((110000, 1), (110001, 1), (110002, 1), (next(int(k) for k, v in combat.table("SkillLite/SkillInfo").items() if isinstance(v, dict)
                                                                and v.get("clsName") == "SkillSword" and v.get("FireType") == 14), 0)):
    row("652", 5, f"skill {skill}: what counts as a blow with a sword", blow, lambda skill=skill: (lambda s: (
        s.abilities.skills.__setitem__(7, skill), s.abilities.wields(7))[1])(fight("652", **BLADE)))

# ---- the line of the perk that a weapon always has ----
row("ot106", 1, "energy for a sword, his shield is broken", 0.2, lambda: do(fight(None, work="ot106", **BLADE), energy, cracked, KILL, lambda s: s.given))
line("ot103resonance02", "the first precise hit on an enemy", 1.15, 1.0, WEAK, gun="aw11a06")
line("ot103resonance02", "the second", 1.0, 1.0, WEAK, WEAK, gun="aw11a06")
line("ot103resonance03", "swing after four light hits", 0.15, 0.0, times(4, LIGHT), swings, gun="aw12a05")


def run(s):
    left(s, 1)
    for number in range(35):
        clock[0] += 0.1
        s.position = (0.7 * number, 0.0, 0.0)
        s.mythics.tick(clock[0]) if hasattr(s, "mythics") else None
    return s.ammo["kinetic"][2] - 1


SPRINT = "aw20a01"
line("ot103resonance01", "bullets after three seconds of running", max(1, round(combat.magazine(SPRINT)[0] * 0.25)), 0, run, gun=SPRINT)
line("ot104resonance01", "a Cabal", 1.1, 1.0, HIT, gun="aw02a05", who=CABAL)
line("ot104resonance01", "somebody else", 1.0, 1.0, HIT, gun="aw02a05")
line("ot104resonance02", "precise, a Cabal", 1.1, 1.0, WEAK, gun="aw10a06", who=CABAL)
line("ot104resonance03", "near", 1.08, 1.0, HIT, gun="aw04a03")
line("ot104resonance03", "far away", 1.0, 1.0, lambda s: shot(s, on=(FAR,)), gun="aw07a05")
line("ot104resonance04", "explosion, a Cabal", 1.1, 1.0, BLAST, gun="aw15a05", who=CABAL)
line("ot105resonance01", "second half, no kill in the first", 1.15, 1.0, LOW, HIT, gun="aw16a03")
line("ot105resonance01", "second half after a kill in the first", 1.0, 1.0, KILL, LOW, HIT, gun="aw16a03")
line("ot105resonance02", "explosion after one without a kill", 1.1, 1.0, BLAST, BLAST, gun="aw14a03")
line("ot105resonance03", "after a precise hit", 1.075, 1.0, WEAK, HIT, gun="aw08a08")
line("ot105resonance04", "after a reload", 1.08, 1.0, reload, HIT, gun="aw09a08")
line("ot105resonance04", "five seconds after a reload", 1.0, 1.0, reload, lambda s: shot(s, dt=5), gun="aw09a08")
line("ot106resonance01", "rate after it is drawn", 0.15, 0.0, DRAW, rate, gun="aw02a04")
line("ot106resonance02", "precise after it is drawn", 1.1, 1.0, DRAW, WEAK, gun="aw10a05")
line("ot106resonance02", "precise after eight seconds and a precise kill in between", 1.1, 1.0, DRAW, lambda s: wait(s, 4), PRECISE_KILL, lambda s: wait(s, 4), WEAK, gun="aw10a05")
line("ot106resonance03", "rate after it is drawn", 0.15, 0.0, DRAW, rate, gun="aw07b01")
line("ot106resonance04", "reload time after it is drawn", -0.1, 0.0, DRAW, lambda s: hands(s, "reloadTime"), gun="aw15a04")
line("ot106resonance04", "after three reloads", 0.0, 0.0, DRAW, reload, reload, reload, lambda s: hands(s, "reloadTime"), gun="aw15a04")
HURT = lambda s: s.perks.hurt(0.05)  # noqa: E731
line("ot108resonance01", "rate when he is hurt", 0.15, 0.0, HURT, rate, gun="aw02a07")
line("ot108resonance02", "when he is hurt", 1.05, 1.0, HURT, HIT, gun="aw09a09")
line("ot108resonance03", "precise when he is hurt", 1.06, 1.0, HURT, WEAK, gun="aw03a07")
line("ot109resonance02", "after two quick kills", 1.08, 1.0, KILL, KILL, HIT, gun="aw09a05")
line("ot109resonance03", "precise after two quick kills", 1.1, 1.0, KILL, KILL, WEAK, gun="aw10a03")
line("ot109resonance04", "explosion after two quick kills", 1.08, 1.0, KILL, KILL, BLAST, gun="aw15a03")
native_103 = lambda s: hands(s, "incSprintSpeed", "entity")  # noqa: E731
row("ot103", 1, "he runs faster after two kills", 0.1, lambda: do(fight(None, work="ot103", gun="aw11a06"), KILL, KILL, native_103))
row("ot105", 1, "handling and range after a reload", 40, lambda: do(fight(None, work="ot105", gun="aw09a08"), reload, lambda s: hands(s, "addonHitRange") + hands(s, "addonOperationalCoe")))
row("ot105", 1, "handling and range after a kill", 0, lambda: do(fight(None, work="ot105", gun="aw09a08"), reload, KILL, lambda s: hands(s, "addonHitRange") + hands(s, "addonOperationalCoe")))

for level in range(1, 6):
    row("360", level, f"after one kill, level {level}", 1.12 + 0.04 * level / 5, lambda level=level: (lambda s: (
        s.weapons["U"].__setitem__("perkLevel", [level]), kill(s), shot(s))[2])(fight("360")))

# ---- with others ----
def mate(at=3.0, hp=1.0, bot=True):
    return types.SimpleNamespace(bot=bot, arrived=True, position=(at, 0.0, 0.0), others=types.SimpleNamespace(pvp=types.SimpleNamespace(camp=None)),
                                 combat=types.SimpleNamespace(dead=False, life={"hp": hp, "shield": 0.0}, full={"hp": 1.0}))


def team(*mates):
    def step(s):
        s.position, s.dungeon, s.others.pvp.camp = (0.0, 0.0, 0.0), "test", None
        s.crew.others = lambda: list(mates)
    return step


TWO = team(mate(), mate())
native("169", "precise, two near", 1 + V("169", "num_0"), 1 + V("169et1", "num_0"), TWO, WEAK)
native("402", "two near", 1 + 2 * V("402", "num_0"), 1 + 2 * V("402et1", "num_0"), TWO, HIT)
native("404", "one near", 1 + V("404", "num_1"), 1 + V("404et1", "num_1"), team(mate()), HIT)
native("633", "a full fireteam", 1 + V("633", "num_0"), 1 + V("633et1", "num_0"), TWO, HIT)
line("169resonance", "reload time, two near", -0.3, 0.0, TWO, lambda s: hands(s, "reloadTime"))
line("404resonance", "reload and range, one near", 40, 0, team(mate()), lambda s: hands(s, "addonReloadTime") + hands(s, "addonHitRange"))
line("404resonance", "reload and range, nobody nearer than 40 m", 0, 0, team(mate(40.0)), lambda s: hands(s, "addonReloadTime") + hands(s, "addonHitRange"))
line("404resonance02", "two near", 1.06 + V("404et1", "num_1"), 1 + V("404et1", "num_1"), TWO, HIT)
line("404resonance02", "rate, two near", 0.06 + V("404et1", "num_1"), V("404et1", "num_1"), TWO, rate)
line("633resonance", "a full fireteam in good health", 1.1 + V("633et1", "num_0"), 1 + V("633et1", "num_0"), TWO, HIT)
line("633resonance", "one of the two has half of his health", 1.05 + V("633et1", "num_0"), 1 + V("633et1", "num_0"), team(mate(), mate(hp=0.5)), HIT)
line("633resonance02", "reload and range in a full fireteam", 40, 0, TWO, lambda s: hands(s, "addonReloadTime") + hands(s, "addonHitRange"))
line("386resonance", "share of the magazine more after a reload, one near", 0.25, 0.0, team(mate()), lambda s: s.perks.reloaded(s.slot) / s.size)
line("386resonance", "with three", 0.5, 0.0, team(mate(), mate(), mate()), lambda s: s.perks.reloaded(s.slot) / s.size)


def shares(at, number=1):
    """Kills of a teammate who is that far away."""
    def step(s):
        s.bot, s.arrived, s.position = False, True, (0.0, 0.0, 0.0)
        other = fight(None)
        other.position, other.dungeon, other.others.pvp.camp, s.others.pvp.camp = (at, 0.0, 0.0), "test", None, None
        other.crew.others = lambda: [s]
        for _ in range(number):
            other.perks.share()
    return step


native("291", "after the kill of a teammate near him", 1 + V("291", "num_0"), 1 + V("291et1", "num_0"), shares(5.0), HIT)
line("291resonance", "after the kill of a teammate 18 m away", 1 + V("291et1", "num_0"), 1.0, shares(18.0), HIT)
line("291resonance02", "bullets, two kills of a teammate at once", round(SIZE0 * 0.2), 0, lambda s: (left(s, 2), shares(5.0, 2)(s), s.ammo["kinetic"][2] - 2)[2])
row("ot109", 1, "reload, two near", 20, lambda: do(fight(None, work="ot109"), TWO, lambda s: hands(s, "addonReloadTime")))
row("ot109", 1, "energy of a sword comes back so much faster, two near", 1.2, lambda: do(fight(None, work="ot109", **BLADE), TWO, lambda s: s.mythics.whet()))
native("317", "explosion after a direct hit on the same", 1 + V("317", "num_0"), 1 + V("317et1", "num_0"), HIT, BLAST, gun=LAUNCHER)
for level, name in ((1, "617"), (5, "617et1")):
    row("617", level, "half of the heavy ammunition left", 1 + V(name, "num_0") / 2, lambda level=level: do(fight(None, level, theirs=HEAVY, other=["617"]), empty(0.5), HIT), 0.03)

# ---- against other players nothing of it may fail, whatever the weapon ----
fine = 0
for perk in sorted({perks.SUFFIX.sub("", name) for name in combat.table("PerkItemData") if "resonance" in name and name[:3].isdigit()}):
    s = fight(perk, lines=("resonance", "resonance02"), gun=SWORD if perk[0] == "6" and perk > "650" else GUN)
    him = types.SimpleNamespace(avatar_id=M, position=(5.0, 0.0, 0.0), abilities=types.SimpleNamespace(form=None),
                                combat=types.SimpleNamespace(life={"hp": 50.0, "shield": 0.0}, full={"hp": 100.0}, dead=False))
    for weak in (True, False):
        s.perks.fire(s.slot, {})
        amount = s.perks.against(him, weak, False, 5.0)
        s.perks.struck(M, s.perks.target(him), weak, False, 5.0, 100.0)
        s.perks.killed(M, s.perks.target(him), weak, s.ammo[s.slot][1])
        fine += amount > 0
row("all", 5, "hits on a player, two for each perk", fine, lambda: fine)

# ---- the lines need their own perk ----
row("391resonance", 5, "on a weapon without 391", 0, lambda: "391resonance" in perks.upgrades.known(
    {"weaponID": GUN, "perkList": ["395et1"], "resonancePerk": {"395et1": ["391resonance"]}}))
row("ot104resonance03", 5, "a weapon becomes adept", 1, lambda: (lambda s: (
    "ot104resonance03" not in s.perks.of("U"), s.weapons["U"].__setitem__("resonancePerk", {"395et1": ["395resonance"]}),
    {"ot104resonance03", "395resonance"} <= s.perks.of("U").keys())[::2] == (True, True))(fight("395", gun="aw04a03", work="ot104", adept=False)))

# ---- together ----
row("360+403", 5, "two kills, second half: they add up", 1 + 0.32 + 0.6, lambda: (lambda s: (
    s.weapons["U"]["perkList"].append("403et1"), s.weapons["U"]["perkLevel"].append(5), kill(s), kill(s), left(s, 3), shot(s))[5])(fight("360")))
row("369+395", 5, "a marked enemy above half: they add up", 1 + 0.6 + perks.numbers("395et1")["num_0"], lambda: (lambda s: (
    s.weapons["U"]["perkList"].append("395et1"), s.weapons["U"]["perkLevel"].append(5), [shot(s) for _ in range(6)][-1])[2])(fight("369")))
row("371+403", 5, "six kills, second half", 1 + 0.8 + 0.6, lambda: (lambda s: (
    s.weapons["U"]["perkList"].append("403et1"), s.weapons["U"]["perkLevel"].append(5), [kill(s) for _ in range(6)], left(s, 3), shot(s))[4])(fight("371")))
row("624+369", 5, "both weapons, precise, marked", 1 + 0.6 + 0.6, lambda: (lambda s: (
    [shot(s) for _ in range(5)], setattr(s, "slot", "energy"), shot(s, True), setattr(s, "slot", "kinetic"), shot(s, True))[4])(fight("369", other=["624"])))
if os.environ.get("MEASURES"):
    with open(os.environ["MEASURES"], "w", encoding="utf-8") as file:
        json.dump(rows, file, ensure_ascii=False, indent=1)
done()
