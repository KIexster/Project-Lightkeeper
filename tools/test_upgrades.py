"""Perk upgrades of mythic weapons (server/upgrades.py) in simulated fights: python -I tools/test_upgrades.py

Needs your own runtime/tables, see simfight.py. Each check compares a weapon with the upgrade with one that only has the perk."""
import math
import os
import sys
import types
import re

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import check, clock, combat, done  # noqa: E402
import perks  # noqa: E402
import prologue  # noqa: E402
import training  # noqa: E402

M, N = b"M" * 16, b"N" * 16
PREFABS = combat.table("BasePrefab/MonsterPrefab")
COMMON, POWERFUL, BOSS = (next(k for k, v in PREFABS.items() if v.get("numericTier") == tier and v.get("DifficultyTemplate")) for tier in (1, 3, 6))
GUN, LAUNCHER, SWORD = "aw06a04", "aw05a02", "aw12a02"
HP = 1e6


def armed(perk, *upgrades, gun=GUN, foe=COMMON, other=()):
    clock[0] += 1000
    s = simfight.session()
    s.combat.props()
    s.combat.life = dict(s.combat.full)
    s.weapons = {"U": {"weaponID": gun, "perkList": [perk + "et1"], "perkLevel": [5], "level": 1,
                       "resonancePerk": {perk + "et1": [perk + one for one in upgrades]}},
                 "V": {"weaponID": GUN, "perkList": list(other), "perkLevel": [5] * len(other), "level": 1, "resonancePerk": {}}}
    s.size = combat.magazine(gun)[0]
    s.slot, s.ammo = "kinetic", {"kinetic": ["U", gun, s.size, 500], "energy": ["V", GUN, 5, 500]}
    s.perks.reset()
    s.foes = {m: types.SimpleNamespace(prefab_id=foe, pos=[5.0, 0.0, 0.0], walker=None, eid=m, immune=False) for m in (M, N)}
    for m in (M, N):
        s.monsters[m] = s.full[m] = HP
        s.places[m] = [5.0, 0.0, 0.0]
    s.enemies.find = s.foes.get
    s.combat.strength = lambda mine, blast, prefab, hit, share=1.0, closed=(): (100.0 * share, bool(hit.get("weak")))
    s.damage = lambda monster, hit, amount, *rest, **more: s.dealt.append(amount)
    return s


def shot(s, weak=False, blast=False, on=(M,)):
    clock[0] += 0.2
    s.perks.fire(s.slot)
    s.ammo[s.slot][2] = max(0, s.ammo[s.slot][2] - 1)
    s.dealt = []
    s.perks.many = max(s.perks.many, len(on))
    for m in on:
        s.shoot(m, {"weak": weak, combat.KEY_HIT_POS: [5.0, 0.0, 0.0]}, blast)
    return s.dealt[0] / 100


def kill(s, weak=False):
    s.perks.killed(N, s.foes[N], weak, s.ammo[s.slot][1])


def reload(s):
    s.reload(s.slot, max(0, s.size - s.ammo[s.slot][2]), s.ammo[s.slot][2])


def gain(perk, upgrade, play, **how):
    """How much the upgrade adds to the last thing that play returns."""
    return play(armed(perk, upgrade, **how)) - play(armed(perk, **how))


def near(name, got, want):
    check(name, round(got, 4), want, 0.0015)


def hands(s, what):
    return round(sum(value for key, value in s.upgrades.hands(clock[0]).items() if key.startswith(what)), 4)


def low(share):
    def play(s):
        shot(s)
        s.monsters[M] = share * HP
        return shot(s)
    return play


# ---- a hit hurts more ----
near("395: the first hit", gain("395", "resonance", shot), 0.32)
near("395: not the second", gain("395", "resonance", lambda s: (shot(s), shot(s))[1]), 0)
near("395: the first hit on another", gain("395", "resonance", lambda s: (shot(s), shot(s, on=(N,)))[1]), 0.32)
for foe, more in ((COMMON, 0), (POWERFUL, 0.12), (BOSS, 0.12)):
    near("395: powerful enemies", gain("395", "resonance02", shot, foe=foe), more)
near("322: the first hit", gain("322", "resonance02", shot), 0.30)
near("322: below a third", gain("322", "resonance", low(0.3)), 0.20)
near("322: above it", gain("322", "resonance", low(0.4)), 0)
near("397: below 30 %", gain("397", "resonance02", low(0.2)), 0.20)
near("196: a boss", gain("196", "resonance", shot, foe=BOSS), 0.10)
near("196: not a powerful one", gain("196", "resonance", shot, foe=POWERFUL), 0)
near("308: the second bullet", gain("308", "resonance", lambda s: (shot(s, True), shot(s, True))[1]), 0.30)
near("311: first precise hit", gain("311", "resonance", lambda s: shot(s, True)), 0.25)
near("311: the second", gain("311", "resonance02", lambda s: (shot(s, True), shot(s, True))[1]), 0.25)
near("316: one target", gain("316", "resonance", lambda s: shot(s, blast=True), gun=LAUNCHER), 1.2 - perks.numbers("316et1")["num_0"])
near("373: explosions", gain("373", "resonance", lambda s: shot(s, blast=True), gun=LAUNCHER), 0.12)
near("374: direct hits", gain("374", "resonance", shot, gun=LAUNCHER), 0.50)
near("374: explosions", gain("374", "resonance02", lambda s: shot(s, blast=True), gun=LAUNCHER), 0.20)
near("623: always", gain("623", "resonance", shot), 0.20)
near("623: precise", gain("623", "resonance02", lambda s: shot(s, True)), 0.10)
near("213: the third strong bullet", gain("213", "resonance02", lambda s: [shot(s) for _ in range(12)][-1]), 1.60)
near("213: not the second", gain("213", "resonance02", lambda s: [shot(s) for _ in range(8)][-1]), 0)
ratio = combat.weapon(GUN)[1]["hitRatio"]
near("213: always precise", gain("213", "resonance", lambda s: [shot(s) for _ in range(4)][-1]), round(perks.numbers("213et1")["num_0"] * (ratio - 1), 4))
near("622: the first three", gain("622", "resonance02", lambda s: (shot(s), reload(s), shot(s, True))[2]), 0.30)
near("622: not the fourth", gain("622", "resonance02", lambda s: (shot(s), reload(s), [shot(s, True) for _ in range(4)][-1])[2]), 0)
near("612: just drawn", gain("612", "resonance02", lambda s: (s.perks.swap("energy"), s.perks.swap("kinetic"), shot(s))[2]), 0.10)
near("627: after a kill", gain("627", "resonance02", lambda s: (shot(s), kill(s), reload(s), shot(s))[3]), 0.15)


def many(s):
    for _ in range(int(0.8 * s.size)):
        shot(s)
    return shot(s)


near("393: half of the magazine", gain("393", "resonance", many), 0.10)
near("393: three quarters", gain("393", "resonance02", many), 0.20)

# ---- stacks ----
near("388: a kill of an elite", gain("388", "resonance", lambda s: (setattr(s.foes[N], "prefab_id", BOSS),
                                                                   shot(s), kill(s), shot(s))[3]), 3 * perks.numbers("388et1")["num_1"])


def count(perk, upgrade, play, **how):
    s = armed(perk, *([upgrade] if upgrade else []), **how)
    play(s)
    return s.perks.stacks("U", perk, clock[0])


check("310: powerful", count("310", "resonance", lambda s: shot(s, True), foe=BOSS), 2)
check("310: common", count("310", "resonance", lambda s: shot(s, True)), 1)
check("658: drawn", count("658", "resonance", lambda s: (s.perks.swap("energy"), s.perks.swap("kinetic"))), 2)
check("310: a precise kill", count("310", "resonance02", lambda s: (shot(s, True), kill(s, True))), 2)
check("804: a precise kill", count("804", "resonance", lambda s: (shot(s, True), kill(s, True))), 3)
check("389: three hits", count("389", "resonance", lambda s: [shot(s) for _ in range(3)], foe=BOSS), 1)


def later(seconds):
    def play(s):
        shot(s)
        kill(s)
        clock[0] += seconds
    return play


check("389: 11 seconds", count("389", "resonance02", later(11)), 1)
check("389: without it 8", count("389", None, later(11)), 0)


def forever(s):
    for _ in range(5):
        kill(s)
    clock[0] += 60
    return shot(s)


near("268: one stack stays", gain("268", "resonance02", forever), perks.numbers("268et1")["num_0"])


# ---- bullets ----
def bullets(perk, upgrade, play, left=5, **how):
    found = []
    for one in ([], [upgrade]):
        s = armed(perk, *one, **how)
        s.ammo["kinetic"][2] = left
        play(s)
        found.append(s.ammo["kinetic"][2])
    return found[1] - found[0]


size = combat.magazine(GUN)[0]
check("388: a kill loads", bullets("388", "resonance02", kill), round(0.2 * size))
check("612: a kill loads", bullets("612", "resonance", kill), round(0.3 * size))
check("319: two bullets", bullets("319", "resonance02", lambda s: [shot(s) for _ in range(2)]), 2)
check("319: once", bullets("319", "resonance02", lambda s: [shot(s) for _ in range(4)], left=9), 2)
check("368: three precise hits", bullets("368", "resonance", lambda s: [shot(s, True) for _ in range(3)]), 1)
check("631: what was left", bullets("631", "resonance02", reload), 5)
s = armed("397", "resonance")
s.monsters[M] = 0.5 * HP
[shot(s) for _ in range(4)]
check("397: into the reserve", s.ammo["kinetic"][3], 501)
s = armed("198", "resonance02")
check("198: three at once", [s.upgrades.single("kinetic", "U", 1) for _ in range(3)][-1], 3)
check("198: one comes back", s.ammo["kinetic"][3], 501)
for upgrade, seconds, loaded in (("121", 3, size), ("121", 0.5, 5), ("121 more", 5.1, size + round(0.25 * size)),
                                ("121 more", 60, 2 * size), ("396", 3.1, 5 + round(0.25 * math.ceil(1.6 * size)))):
    s = armed(upgrade.split()[0], *(["resonance"] if upgrade != "121" else []))
    s.ammo["kinetic"][2] = 5
    s.slot = "energy"
    s.perks.swap("energy")
    for _ in range(int(seconds * 10)):
        clock[0] += 0.1
        s.upgrades.tick(clock[0])
    check(f"{upgrade}: {seconds} s in the holster", s.ammo["kinetic"][2], loaded)

# ---- in his hands ----
check("396: rate", hands(armed("396", "resonance02"), "incFireSpeed"), 0.12)
s = armed("390", "resonance")
check("390: full", hands(s, "addonReloadTime"), 0)
s.ammo["kinetic"][2] = 0
check("390: empty", hands(s, "addonReloadTime"), 30)
for share, faster in ((0.9, 10), (0.5, 20), (0.2, 30)):
    s.ammo["kinetic"][2] = round(share * s.size)
    check(f"390: {share} left", hands(s, "addonReloadTime"), faster)
s = armed("627", "resonance")
shot(s)
check("627: no kill", hands(s, "reloadTime"), -0.3)
kill(s)
check("627: a kill", hands(s, "reloadTime"), 0)
s = armed("319", "resonance")
[shot(s) for _ in range(2)]
check("319: rate", hands(s, "incFireSpeed"), 0.25)
reload(s)
check("319: until he reloads", hands(s, "incFireSpeed"), 0)
s = armed("316", "resonance02", gun=LAUNCHER)
s.foes[b"O" * 16] = s.foes[M]
shot(s, blast=True, on=(M, N, b"O" * 16))
shown = hands(s, "reloadTime")
check("316: three targets", shown, -0.2)
check("198: slower", hands(armed("198"), "addonReloadTime"), -79)  # the text says 40
check("198: not any more", hands(armed("198", "resonance"), "addonReloadTime"), 0)

# ---- perks that were not there ----
s = armed("622")
[shot(s, True) for _ in range(3)]
check("622: rate", hands(s, "incFireSpeed"), 0.45)
check("622: reload", hands(s, "reloadTime"), -0.3)
s = armed("312")
[shot(s, True) for _ in range(3)]
check("312: a full magazine", s.ammo["kinetic"][2], s.size)
near("312: three hits", shot(s), 3 * 0.65)
check("312: three bullets", s.ammo["kinetic"][2], s.size - 3)
s = armed("625", "resonance")
s.slot = "energy"
s.perks.swap("energy")
s.ammo["energy"][2] = 0
s.slot = "kinetic"
s.perks.swap("kinetic")
near("625: the main weapon, which has it, after the heavy one was emptied", shot(s), 1.75)
clock[0] += 8.1
near("625: eight seconds", shot(s), 1)
s.ammo["energy"][2:] = 0, 0
near("625: no bullets at all", shot(s), 2.0)


def sword(perk, *upgrades, **how):
    s = armed(perk, *upgrades, gun=SWORD, **how)
    s.known = {}
    s.abilities.session.combat.props()
    s.sharp = []
    s.abilities.sharpen = lambda points=None: s.sharp.append(points)
    return s


def blow(s, charged):
    s.perks.heavy = True
    s.perks.swing(charged)
    found = shot(s)
    s.perks.heavy = False
    return found


s = sword("630", "resonance")
near("630: the first", blow(s, True), 1)
near("630: the second", blow(s, True), 1)
check("630: energy", s.sharp == [25, 25, None], True)
near("630: then stronger", blow(s, True), 2.6)
near("630: once", blow(s, True), 1)
s = sword("629", "resonance")
[shot(s) for _ in range(3)]
near("629: three light ones", blow(s, True), 1 + 3 * (perks.numbers("629et1")["num_1"] + 0.05))
s = sword("618", "resonance02")
s.upgrades.fencing["U"] = [True, 3]
check("618", [round(shot(s), 2) for _ in range(4)] == [1.8, 1.8, 1.8, 1.0], True)

# ---- larger magazines ----
full = combat.magazine(GUN)[0]
for perk, upgrades, holds in (("395", (), full), ("390", ("resonance02",), math.ceil(1.2 * full)), ("396", (), math.ceil(1.6 * full))):
    s = armed(perk, *upgrades)
    check(f"{perk}: the magazine holds", s.perks.size("U"), holds)
    check(f"{perk}: the client knows it", hands(s, "capacity"), {"390": 0.2, "396": 0.6}.get(perk, 0))
    s.ammo["kinetic"][2] = 3
    s.cs_Weapon__OnReloadEnd(None, "kinetic")
    check(f"{perk}: he reloads", s.ammo["kinetic"][2], holds)
near("396: enhanced is stronger", shot(armed("396")), 1.36)

# ---- targets of the range ----
s = armed("395", "resonance", "resonance02")
s.position = (0.0, 0.0, 0.0)
hit = {combat.KEY_HIT_POS: [5.0, 0.0, 0.0]}
first, second = (s.practise(b"T" * 16, hit, False, 1.0)(BOSS) for _ in range(2))
near("the range: perks count", second / 100, 1 + perks.numbers("395et1")["num_0"] + 0.12)
near("the range: the first hit", (first - second) / 100, 0.32)

# the same as the client tells it: a bullet that lands on a target
ball = b"B" * 16
for upgrades in ((), ("resonance02",)):
    s = armed("395", *upgrades)
    s.position = (0.0, 0.0, 0.0)
    s.training.balls[ball] = before = training.TARGET["hp"]
    s.combat.strength = lambda mine, blast, prefab, hit, share=1.0, closed=(): (100.0, False)
    s.cs_SkillLite__HandleTotalSkillLiteEventFromRPC(None, [[s.avatar_id.decode(), prologue.CMD_HIT, {
        prologue.KEY_ID: 7, "hits": [{prologue.KEY_TARGET_ID: ball.decode(), prologue.KEY_HIT_POS: [5.0, 0.0, 0.0]}]}]])
    near(f"the range: a bullet {upgrades}", (before - s.training.balls[ball]) / 100, 1 + perks.numbers("395et1")["num_0"])

# ---- the numbers of the server (perkProParams): how near, and while he aims ----
def ahead(s, away):
    return s.perks.stronger(M, s.foes[M], False, False, away)


for away, more in ((2.0, 0.15), (4.0, 0.075), (6.0, 0.0)):
    near(f"375: at {away} metres", ahead(armed("375", "resonance"), away) - ahead(armed("375"), away), more)
for place, more in (([4.0, 0.0, 0.0], 0.0), ([8.0, 0.0, 0.0], 0.1)):  # the other enemy; one is at three metres
    found = []
    for upgrades in (("resonance",), ()):
        s = armed("372", *upgrades)
        s.position = [0.0, 0.0, 0.0]
        s.places[M], s.places[N] = [3.0, 0.0, 0.0], place
        found.append(ahead(s, 3.0))
    near(f"372: another one at {place[0]} metres", found[0] - found[1], more)
for aims, faster in ((False, 0), (True, -0.3)):
    s = armed("804", "resonance02")
    s.perks.aim(perks.SIGHTS if aims else perks.LOWERS)
    shot(s, True)
    check(f"804: aims {aims}", hands(s, "reloadTime"), faster)

# ---- against another player: the other numbers, once ----
def rival(s, life=1.0):
    form = types.SimpleNamespace(form=None)
    return types.SimpleNamespace(avatar_id=b"R" * 16, position=[5.0, 0.0, 0.0], abilities=form,
                                 combat=types.SimpleNamespace(life={"hp": 100.0 * life}, full={"hp": 100.0}))


def duel(perk, *upgrades, life=1.0):
    s = armed(perk, *upgrades)
    s.perks.fire(s.slot)
    who = rival(s, life)
    more = s.perks.against(who, False, False, 5.0)
    s.perks.struck(who.avatar_id, s.perks.target(who), False, False, 5.0, 10.0)
    return more, s


theirs = perks.params("395resonance", "perkProParamsPvP").get("damageRatio", 0.32)
near("395 against a player", duel("395", "resonance")[0] - duel("395")[0], theirs)
s = duel("397", "resonance")[1]
check("397: a healthy player is not a weak one", s.perks.loads["U"]["trapped"], 0)
s = duel("397", "resonance", life=0.3)[1]
check("397: a weak one is", s.perks.loads["U"]["trapped"], 1)
s = armed("625")
s.ammo["energy"][2:] = 0, 0
near("625 against a player", s.perks.against(rival(s), False, False, 5.0), 1.225)

# ---- every upgrade that is named here is in the tables ----
source = open(os.path.join(simfight.SERVER, "upgrades.py"), encoding="utf-8").read()
for name in {*re.findall(r'"(\d+resonance\d*)"', source)}:
    check(f"{name} is there", name in combat.table("PerkItemData"), True)
done()
