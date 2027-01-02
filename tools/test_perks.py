"""Weapon perks and catalysts in simulated fights: python -I tools/test_perks.py

Needs your own runtime/tables, see simfight.py. num_0 and so on are the numbers of the perk (PerkItemData.descParam)."""
import math
import random
import types
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import check, clock, combat, done  # noqa: E402
import abilities  # noqa: E402
import catalysts  # noqa: E402
import perks  # noqa: E402
import shields  # noqa: E402

real_random = random.random
M, N = (b'M' * 16, b'N' * 16)
common = next((k for k, v in combat.table('BasePrefab/MonsterPrefab').items() if v.get('numericTier',
    1) == 1 and v.get('DifficultyTemplate')))


def fight(weapon, *names, enhanced=False, ammo=None):
    """A session with this weapon and only these perks in his hands, and two enemies."""
    clock[0] += 1000
    s = simfight.session()
    s.combat.props()
    s.weapons = {'U': {'weaponID': weapon, 'perkList': list(names), 'perkLevel': [5 * int(enhanced)] * len(names), 'level': 1, 'enhanceLevel': 0},
        'V': {'weaponID': 'aw03a04', 'perkList': [], 'level': 1, 'enhanceLevel': 0}}
    size, res = combat.magazine(weapon)
    s.slot = 'kinetic'
    s.ammo = {'kinetic': ['U', weapon, ammo or size, res or 100], 'energy': ['V', 'aw03a04', 1, 500]}
    s.perks.reset()
    s.size = size
    for m in (M, N):
        foe(s, m)
    s.dmg = []
    s.combat.strength = lambda mine, explosion, prefab, hit, share=1.0, closed=(): (100.0 * share, bool(hit.get('weak')))
    s.damage = lambda monster, hit, amount, weak=False, how=None, **more: (s.dmg.append(amount * s.perks.exposed(monster)),)
    return s


def foe(s, m, hp=1000000.0):
    e = types.SimpleNamespace(prefab_id=common, pos=[5.0, 0.0, 0.0], walker=None, eid=m, immune=False)
    s.foes = getattr(s, 'foes', {})
    s.foes[m] = e
    s.monsters[m] = hp
    s.full[m] = hp
    s.places[m] = e.pos
    s.enemies.find = lambda k: s.foes.get(k)


def shot(s, weak=False, hits=(M,), blast=False, dt=0.2, miss=False):
    """One shot; returns what it does to the first enemy, for 100 without perks."""
    clock[0] += dt
    s.perks.fire('kinetic')
    s.ammo['kinetic'][2] = max(0, s.ammo['kinetic'][2] - 1)
    if miss:
        return 0
    s.dmg = []
    for m in hits:
        s.abilities.hit(None, m, {})
        s.shoot(m, {'weak': weak, combat.KEY_HIT_POS: [5.0, 0.0, 0.0]}, blast)
    return s.dmg[0] / 100


def kill(s, weak=False, m=N):
    s.perks.killed(m, s.foes[m], weak, s.ammo['kinetic'][1])


def num(k):
    return perks.numbers(k)


CH = 'aw12a02'
HV, LT = (11, 12)


def sword(*k, **kw):
    """With a sword in his hands. CH: which one."""
    s = fight(CH, *k, **kw)
    s.ammo['kinetic'][2] = 50
    s.abilities.known = {'Slot_slotData': {abilities.PARRY: {'skillID': parry}}}
    s.abilities.charge = lambda *a: None
    s.abilities.spells[HV] = s.abilities.spells[LT] = 1
    s.abilities.skills[HV], s.abilities.skills[LT] = (heavy, light)
    s.abilities.swung = -1000000000.0
    return s


W = combat.table('WeaponData')[CH]
light, heavy, parry = (W['weaponSkillLiteID'], W['weaponRSkillLiteID'], W['weaponDefenseSkillLiteID'])


def blow(s, hits=(M,), charged=True):
    clock[0] += 1
    s.abilities.swung = -1000000000.0 if charged else clock[0]
    s.abilities.swing()
    s.dmg = []
    for m in hits:
        s.shoot(m, {combat.KEY_HIT_POS: [5.0, 0.0, 0.0]}, False, s.abilities.hit(HV, m, {}) / s.abilities.blow)
    return [d / 100 for d in s.dmg]


def cut(s):
    clock[0] += 0.3
    s.dmg = []
    s.shoot(M, {combat.KEY_HIT_POS: [5.0, 0.0, 0.0]}, False, s.abilities.hit(LT, M, {}))
    return s.dmg[0] / 100


for e in ('', 'et1'):
    en = bool(e)
    T = ' enhanced' if en else ''
    p = num('291' + e)
    s = fight('aw01a10', '291', enhanced=en)
    check('291 before' + T, shot(s), 1)
    for i in range(7):
        kill(s)
    check('291 most' + T, shot(s), 1 + p['num_0'] * p['num_2'])
    clock[0] += 8
    check('291 over' + T, shot(s), 1)
    p = num('389' + e)
    s = fight('aw01a10', '389', enhanced=en)
    a = p['num_0']
    for want in (a, 1.5 * a, 1.75 * a, 1.75 * a):
        kill(s)
        check('389 step' + T, shot(s), 1 + want)
    check('389 most is what the text says' + T, 1.75 * a, p['num_2'])
    p = num('173' + e)
    s = fight('aw03a04', '173', enhanced=en)
    check('173 body' + T, shot(s), 1)
    got = [shot(s, True) for _ in range(6)]
    check('173 first' + T, got[0], 1)
    check('173 second' + T, got[1], 1 + p['num_0'])
    check('173 most' + T, got[5], 1 + 4 * p['num_0'])
    check('173 not for the body' + T, shot(s), 1)
    clock[0] += 6
    check('173 over' + T, shot(s, True), 1)
    check('173 has its pause' + T, shot(s, True), 1)
    clock[0] += 10
    shot(s, True)
    check('173 again' + T, shot(s, True), 1 + p['num_0'])
    p = num('613' + e)
    s = fight('aw10a03', '613', enhanced=en)
    s.emanare.tick(clock[0])
    check('613 just stopped' + T, shot(s, True), 1)
    clock[0] += 1
    check('613 stands' + T, shot(s, True), 1 + p['num_1'])
    check('613 body' + T, shot(s), 1)
    s.position = (3.0, 0.0, 0.0)
    s.emanare.tick(clock[0])
    check('613 moves' + T, shot(s, True), 1)
    p = num('393' + e)
    s = fight('aw01a02', '393', enhanced=en)
    need = math.ceil(p['num_0'] * s.size)
    got = [shot(s) for _ in range(need + 1)]
    check('393 not yet' + T, got[need - 1], 1)
    check('393 then' + T, got[need], 1 + p['num_1'])
    check('393 another enemy' + T, shot(s, hits=(N,)), 1)
    s.perks.reloaded('kinetic')
    check('393 reloaded' + T, shot(s), 1)
    p = num('373' + e)
    s = fight('aw14a04', '373', enhanced=en)
    check('373 blast' + T, shot(s, blast=True), 1 + p['num_0'])
    check('373 direct' + T, shot(s), 1)
    p = num('311' + e)
    s = fight('aw10a07', '311', enhanced=en)
    s.ammo['kinetic'][2] = 50
    got = [shot(s, True) for _ in range(5)]
    [check(f'311 hit {i + 1}' + T, g, w) for i, (g, w) in enumerate(zip(got, (1, 1, p['num_3'], p['num_4'], 1)))]
    s = fight('aw10a07', '311', enhanced=en)
    s.ammo['kinetic'][2] = 50
    shot(s, True)
    shot(s, miss=True)
    shot(s, True)
    check('311 a miss between' + T, shot(s, True), 1)
    check('311 body does not use it' + T, shot(s), 1)
    check('311 still there' + T, shot(s, True), p['num_3'])
    s.perks.reloaded('kinetic')
    check('311 reloaded' + T, shot(s, True), 1)
    s = fight('aw10a07', '311', enhanced=en)
    s.ammo['kinetic'][2] = 50
    shot(s, True)
    shot(s, True)
    clock[0] += 6
    check('311 too late' + T, shot(s, True), 1)
    # sword
    p = num('309' + e)
    s = sword('309', enhanced=en)
    got = [blow(s, (M, N)) for _ in range(4)]
    for i, g in enumerate(got):
        for g1 in g:
            check(f'309 blow {i + 1}' + T, g1, 1 + p['num_0'] * (i % 2))
    check('309 light' + T, cut(s), 1)
    check('309 not charged' + T, blow(s, charged=False)[0], 1)
    p = num('287' + e)
    s = sword('287', enhanced=en)
    check('287 healthy' + T, blow(s)[0], 1)
    s.monsters[M] = 400000.0
    check('287 weak' + T, blow(s)[0], 1 + p['num_0'])
    check('287 light' + T, cut(s), 1)
    for k, (x, y) in {'286': ('num_0', 'num_1'), '629': ('num_1', 'num_2')}.items():
        p = num(k + e)
        s = sword(k, enhanced=en)
        cut(s)
        cut(s)
        check(k + ' light' + T, cut(s), 1)
        check(k + ' after 3' + T, blow(s, (M, N))[1], 1 + 3 * p[x])
        check(k + ' used up' + T, blow(s)[0], 1)
        for _ in range(8):
            cut(s)
        check(k + ' most' + T, blow(s)[0], 1 + p[y] * p[x])
    p = num('331' + e)
    s = sword('331', enhanced=en)
    check('331 before' + T, cut(s), 1)
    blow(s)
    check('331 light' + T, cut(s), 1 + p['num_1'])
    check('331 heavy not' + T, blow(s)[0], 1)
    clock[0] += 5
    check('331 over' + T, cut(s), 1)
    p = num('329' + e)
    s = sword('329', enhanced=en)
    cut(s)
    kill(s)
    check('329 light kill' + T, cut(s), 1)
    blow(s)
    kill(s)
    check('329 heavy kill' + T, cut(s), 1 + p['num_0'])
    clock[0] += 6
    check('329 over' + T, cut(s), 1)
    # ammunition
    p = num('368' + e)
    for w, x in ((False, 'num_0'), (True, 'num_1')):
        s = fight('aw08a06', '368', enhanced=en, ammo=1)
        s.ammo['kinetic'][2] = 0
        s.ammo['energy'][2] = 0
        r0 = s.ammo['kinetic'][3]
        kill(s, w)
        o = combat.magazine('aw03a04')[0]
        check(f'368 precise={w}' + T, s.ammo['kinetic'][2], round(s.size * p[x]))
        check('368 the other one' + T, s.ammo['energy'][2], round(o * p[x]))
        check('368 from the reserve' + T, r0 - s.ammo['kinetic'][3], s.ammo['kinetic'][2])
    p = num('195' + e)
    o = combat.magazine('aw03a04')[0]
    for dt, want in ((1, o), (p['num_0'] + 1, 1)):
        s = fight('aw15a03', '195', enhanced=en)
        kill(s)
        clock[0] += dt
        s.perks.reloaded('kinetic')
        check(f'195 after {dt} s' + T, s.ammo['energy'][2], want)
    p = num('295' + e)
    real = random.random
    for roll, want in ((p['num_0'] - 0.01, 1), (p['num_0'] + 0.01, 0)):
        for second in ('body', 'miss', 'precise'):
            s = fight('aw03a06', '295', enhanced=en)
            s.ammo['kinetic'][2] = 5
            random.random = lambda: roll
            shot(s, True)
            shot(s, second == 'precise', miss=second == 'miss')
            shot(s, True)
            check(f'295 {second} {want}' + T, s.ammo['kinetic'][2], 2 + want * (second != 'precise'))
    random.random = real
    p = num('ot108' + e)
    s = fight('aw02a07', 'ot108', enhanced=en)
    s.ammo['kinetic'][2] = 0
    s.shields.on[M] = shields.Shield(2, 50.0)
    s.shields.catch(M, 1.0, 'aw02a07', {})
    check('ot108 not broken' + T, s.ammo['kinetic'][2], 0)
    s.shields.catch(M, 10000.0, 'aw02a07', {})
    check('ot108 broken' + T, s.ammo['kinetic'][2], max(1, round(s.size * p['num_0'])))
    s.shields.on[M] = shields.Shield(2, 50.0)
    s.ammo['kinetic'][2] = 0
    s.shields.catch(M, 10000.0, 1774, {})
    check('ot108 broken by an ability' + T, s.ammo['kinetic'][2], 0)
# exotic weapons
ratio = combat.weapon('aw01a10')[1]['hitRatio']
s = fight('aw01a10', '628')
s.ammo['kinetic'][2] = s.size + 1
check('628 full', shot(s), 1)
s.ammo['kinetic'][2] = 1
check('628 last bullet', shot(s), ratio)
s.ammo['kinetic'][2] = 1
check('628 precise', shot(s, True), 1)
p = num('e212')
CH = 'aw12s02'
W = combat.table('WeaponData')[CH]
light, heavy, parry = (W['weaponSkillLiteID'], W['weaponRSkillLiteID'], W['weaponDefenseSkillLiteID'])
s = sword('e212')
blow(s)
check('e212 light', cut(s), 1 + p['num_0'])
blow(s)
kill(s)
check('e212 after a kill', cut(s), 1 + p['num_2'])
clock[0] += 5
check('e212 over', cut(s), 1)
p = num('e211')
s = fight('aw05s03', 'e211')
s.shields.on[M] = shields.Shield(2, 50.0)
s.shields.catch(M, 10000.0, 'aw05s03', {})
check('e211 this enemy', s.perks.exposed(M), 1 + p['num_1'])
check('e211 another one', s.perks.exposed(N), 1)
clock[0] += 7
check('e211 over', s.perks.exposed(M), 1)
for kind, name in ((3, 'PEN'), (1, 'ROF'), (4, 'AOE')):
    pf = next((k for k, v in combat.table('BasePrefab/MonsterPrefab').items() if v.get('shinkaShieldType') == kind), None)
    if pf:
        s = fight('aw05s03', 'e211')
        sh = shields.Shinka(pf, 100.0)
        sh.now = 0.001
        s.foes[M].dazed = 0.0
        s.enemies.stop = lambda *a: None
        s.shields.shinkas[M] = sh
        s.shields.chip(M, sh, 10000.0, 'aw05s03', {combat.KEY_HIT_PART: next(iter(sh.spots), 'x')})
        check(f'e211 shinka {kind} broken', sh.now, 0)
        check(f'e211 shinka {kind}', s.perks.exposed(M), 1 + p['num_1'] * (kind == 3))
s = fight('aw15s01', 'e158')
s.ammo['kinetic'][2] = 0
s.perks.picked('kinetic')
check('e158', s.ammo['kinetic'][2], s.size)
for w in (False, True):
    s = fight('aw08s02', 'e181')
    s.ammo['kinetic'][2] = 0
    s.combat.hurt = clock[0]
    kill(s, w)
    check(f'e181 ammo {w}', s.ammo['kinetic'][2], s.size * w)
    check('e181 mends', s.combat.hurt == -math.inf, 1)
# nothing without them, and nothing in Bulwark Ops
s = fight('aw01a10')
[kill(s) for _ in range(5)]
check('no perks', shot(s, True), 1)
s = fight('aw01a10', '291', '389')
[kill(s) for _ in range(5)]
s.bulwark.data = {'x': 1}
check('Bulwark Ops', s.perks.stronger(M, s.foes[M], True, False, 5.0), 1)
# the real damage(), with a real enemy's health


def real(open_):
    s = fight('aw05s03', 'e211')
    del s.damage
    s.foes[M].bursts = False
    s.strikes.dealt = lambda *a: None
    if open_:
        s.perks.open[M] = (clock[0] + 5, 0.25)
    s.prey.taken = lambda m, e, a, *r: a
    s.prey.fatal = lambda m, e, hp, a: a
    s.bulwark.taken = lambda e, a: a
    s.bounties.hit = lambda *a: None
    s.nine.gifts.stronger = lambda *a: 1.0
    s.shoot(M, {combat.KEY_HIT_POS: [5.0, 0.0, 0.0]}, False)
    one = 1000000.0 - s.monsters[M]
    s.damage(M, {combat.KEY_HIT_POS: [5.0, 0.0, 0.0]}, 100.0, how=1774)
    return (one, 1000000.0 - s.monsters[M] - one)


a, b = (real(False), real(True))
check('real damage happens', a[0] > 0 and a[1] > 0, 1)
check('e211 real shot', b[0] / a[0], 1.25)
check('e211 real ability', b[1] / a[1], 1.25)
# found by Codex
s = fight('aw10a07', '311')
s.ammo['kinetic'][2] = 50
p = num('311')
shot(s, True)
shot(s, True)
shot(s, True, hits=(M, N))
check('311 both enemies of a bullet, first', s.dmg[0] / 100, p['num_3']) if s.dmg else 0
s = fight('aw10a07', '311')
s.ammo['kinetic'][2] = 50
shot(s, True)
shot(s, True)
clock[0] += 0.2
s.perks.fire('kinetic')
s.dmg = []
for m in (M, N):
    s.shoot(m, {'weak': True, combat.KEY_HIT_POS: [5.0, 0.0, 0.0]}, False)
check('311 one bullet, first enemy', s.dmg[0] / 100, p['num_3'])
check('311 one bullet, second enemy', s.dmg[1] / 100, p['num_3'])
check('311 next bullet', shot(s, True), p['num_4'])
check('311 then none', shot(s, True), 1)
random.random = lambda: 0.0
s = fight('aw03a06', '295')
s.ammo['kinetic'][2] = 2
shot(s, True)
shot(s)
check('295 last bullet comes back at once', s.ammo['kinetic'][2], 1)
random.random = real_random
s = fight('aw02a07', 'ot108')
s.ammo['kinetic'][2] = 0
s.perks.cracked(M, 'aw02a07', shinka=True)
check('ot108 not for Shinkas', s.ammo['kinetic'][2], 0)
# ---- catalysts ----


def cat(weapon, *nodes, perk=(), **kw):
    s = fight(weapon, *perk, **kw)
    s.catalysts.perks = lambda w: list(nodes) if w == weapon else []
    return s


def crowd(s, k):
    s.nine.gifts.near = lambda pos, reach, *r: [None] * k


s = cat('aw04s02', 'ctaw04s02')
p = num('ctaw04s02')
crowd(s, 3)
check('04s02 surrounded', shot(s), 1 + p['num_1'])
crowd(s, 2)
check('04s02 not', shot(s), 1)
s = cat('aw04s02', 'ctaw04s03_01')
check('04s03_01 first', shot(s), 1)
check('04s03_01 next', shot(s, hits=(M, N)), 1.25)
check('04s03_01 does not stack', s.dmg[1] / 100, 1.25)
shot(s, miss=True)
check('04s03_01 after a miss', shot(s), 1)
s.monsters[M] = 0
shot(s)
check('04s03_01 after a kill', shot(s, hits=(N,)), 1)
s = cat('aw05s03', 'ctaw05s03_02')
s.ammo['kinetic'][2] = 50
shot(s, True)
check('05s03_02 second', shot(s, True), 1)
check('05s03_02 third', shot(s, True), 1.35)
check('05s03_02 body', shot(s), 1)
check('05s03_02 another enemy', shot(s, True, hits=(N,)), 1)
clock[0] += 7
check('05s03_02 over', shot(s, True), 1)
s = cat('aw08s04', 'ctaw08s04_01')
check('08s04_01 full', shot(s), 1.3)
s.ammo['kinetic'][2] = 2
s.exotics.dues.clear()
check('08s04_01 empty', shot(s), 1)
s = cat('aw10s01', 'ctaw10s01_01', 'ctaw10s01_02')
el = combat.table('WeaponData')['aw10s01']['elementType']
check('10s01 no shield', shot(s), 1)
s.shields.on[M] = shields.Shield(el, 100.0)
check('10s01_01 same element', shot(s), 1.45)
s.shields.on[M] = shields.Shield(el % 3 + 1, 100.0)
check('10s01_01 other element', shot(s), 1)
s.shields.on[M] = shields.Shield(el, 100.0)
s.shields.on[M].now = 0
check('10s01_01 broken', shot(s), 1)


def boom(s):
    s.shields.on[M] = shields.Shield(el, 100.0)
    return s.shields.catch(M, 10000.0, 'aw10s01', {})[1].get(shields.KEY_BURST, 0)


check('10s01_02 explosion', boom(s) / boom(cat('aw10s01')), 2)
s = cat('aw14s01', 'ctaw14s01_01')
check('14s01_01 direct', shot(s), 1.15)
check('14s01_01 blast', shot(s, blast=True), 1)
s = cat('aw15s01', 'ctaw15s01')
check('15s01 near', s.perks.stronger(M, s.foes[M], False, True, 19.0), 1.2)
check('15s01 far', s.perks.stronger(M, s.foes[M], False, True, 21.0), 1)
for nodes, most in ((('ctaw15s02_01',), 1.3), (('ctaw15s02_01', 'ctaw15s02_02'), 1.5)):
    s = cat('aw15s02', *nodes)
    check('15s02 first', shot(s, blast=True), 1)
    check('15s02 again', shot(s, blast=True), most)
    check('15s02 another', shot(s, blast=True, hits=(N,)), 1)
for nodes, most in ((('ctaw16s05_01',), 1.25), (('ctaw16s05_01', 'ctaw16s05_02'), 1.5)):
    s = cat('aw16s05', *nodes)
    s.ammo['kinetic'][2] = 99
    got = [shot(s) for _ in range(15)]
    check('16s05 first', got[0], 1)
    check('16s05 grows', got[5] > got[2] > 1, 1)
    check('16s05 most', got[-1], most)
s = cat('aw06s02', 'ctaw06s02', 'ctaw06s02_01', perk=('e214',))
s.ammo['kinetic'][2] = 0
kill(s)
check('06s02 fills', s.ammo['kinetic'][2], s.size)
check('06s02_01 20 %', shot(s), 1.2)
s = fight('aw06s02', 'e214')
kill(s)
check('e214 alone 15 %', shot(s), 1.15)
for w, k in (('aw08s05', 'ctaw08s05_01'), ('aw09s02', 'ctaw09s02')):
    for weak in (False, True):
        s = cat(w, k)
        s.ammo['kinetic'][2] = 0
        kill(s, weak)
        check(f'{k} precise={weak}', s.ammo['kinetic'][2], s.size * weak)
s = cat('aw10s04', 'ctaw10s04')
s.ammo['kinetic'][2] = 3
shot(s, True)
check('10s04 first', s.ammo['kinetic'][2], 2)
shot(s, True)
check('10s04 quick', s.ammo['kinetic'][2], 2)
shot(s, True, dt=3)
check('10s04 slow', s.ammo['kinetic'][2], 1)
s = cat('aw11s02', 'ctaw11s02')
s.combat.hurt = clock[0]
kill(s)
check('11s02 one', s.combat.hurt == -math.inf, 0)
clock[0] += 1
kill(s)
check('11s02 two', s.combat.hurt == -math.inf, 1)
s = cat('aw11s02', 'ctaw11s02')
s.foes[N].prefab_id = next((k for k, v in combat.table('BasePrefab/MonsterPrefab').items() if v.get('numericTier', 1) > 2))
s.combat.hurt = clock[0]
kill(s)
check('11s02 a strong one', s.combat.hurt == -math.inf, 1)
s = sword()
s.catalysts.perks = lambda w: ['ctaw12s02_02']
s.perks.known = {}
check('12s02_02 healthy', blow(s)[0], 1)
s.monsters[M] = 250000.0
check('12s02_02 at a quarter', blow(s)[0], 1 + 1.2 * 0.75)
check('12s02_02 light', cut(s), 1)
check('12s02_02 not charged', blow(s, charged=False)[0], 1)
s = cat('aw03s02', 'ctaw03s02')
shot(s)
check('03s02 firing', shot(s, dt=0.3), 1)
check('03s02 rested', shot(s, dt=10), 1.3)
check('03s02 stays', shot(s, dt=0.3), 1.3)
check('03s02 blast', shot(s, blast=True), 1)
s.perks.reloaded('kinetic')
check('03s02 reloaded', shot(s, dt=0.3), 1)
check('03s02 half', shot(s, dt=3), 1.15)
s = cat('aw03s02', 'ctaw03s02', 'ctaw03s02_02')
shot(s)
check('03s02_02', shot(s, dt=10), 1.6)
s = cat('aw01s02', 'ctaw01s02')  # the weapon itself does 50 % more with the second half of its magazine
s.ammo['kinetic'][2] = s.size
[shot(s) for _ in range(5)]
s.ammo['kinetic'][2] = s.size // 2 - 2
got = [shot(s) for _ in range(4)]
for g, w in zip(got, (2, 2, 1.5, 1.5)):
    check('01s02 five hits: two', g, w)
s = cat('aw01s02', 'ctaw01s02')
kill(s)
check('01s02 upper half', shot(s), 1)
s.ammo['kinetic'][2] = s.size // 2 - 2
got = [shot(s) for _ in range(4)]
check('01s02 a kill: three', sum(got), 2 * 3 + 1.5)
s = cat('aw05s03', 'ctaw05s03')
el5 = combat.table('WeaponData')['aw05s03']['elementType']
for e5, cost in ((el5, 0), (el5 % 3 + 1, 1)):
    s.ammo['kinetic'][2] = 0
    r = s.ammo['kinetic'][3] = 50
    s.shields.on[M] = shields.Shield(e5, 5.0)
    s.shields.catch(M, 10000.0, 'aw05s03', {})
    check('05s03 filled', s.ammo['kinetic'][2], s.size)
    check('05s03 from the reserve', r - s.ammo['kinetic'][3], s.size * cost)
# locked, and unlocked through what is saved
s = fight('aw14s01')
s.weapons['U']['masterWorkPerk'] = 'ctaw14s01_01'
s.perks.known = {}
check('locked: nothing', shot(s), 1)
catalysts.catalyst = lambda w: {'perks1': ['ctaw14s01'], 'perks2': ['ctaw14s01_01']} if w == 'aw14s01' else {}
check('still locked', shot(s), 1)
s.avatar['catalysts'] = {'aw14s01': {'1': 1, '2': 1}}
check('unlocked while he plays', shot(s), 1.15)
# found by Codex, second review
s = fight('aw10s04')
s.weapons['V']['weaponID'] = 'aw10s04'
s.ammo['energy'] = ['V', 'aw10s04', 5, 50]
s.catalysts.perks = lambda w: ['ctaw10s04']
s.ammo['kinetic'][2] = 5
s.perks.swap('kinetic')
shot(s, True)
s.slot = 'energy'
s.perks.swap('energy')
s.ammo['energy'][2] = 2
clock[0] += 0.2


def other():
    s.perks.fire('energy')
    s.ammo['energy'][2] -= 1
    s.shoot(M, {'weak': True, combat.KEY_HIT_POS: [5.0, 0.0, 0.0]}, False)


other()
check('10s04 not across weapons', s.ammo['energy'][2], 1)
other()
check('10s04 second of this one', s.ammo['energy'][2], 1)
s = cat('aw16s05', 'ctaw16s05_01')
s.ammo['kinetic'][2] = 99
s.perks.swap('kinetic')
[shot(s) for _ in range(12)]
s.slot = 'energy'
s.perks.swap('energy')
s.slot = 'kinetic'
s.perks.swap('kinetic')
check('16s05 begins again after a change', shot(s), 1)
s = fight('aw14s01')
s.avatar['catalysts'] = {'aw14s01': {'1': 4, '2': 1, '9': 2}}
check('more nodes than the table has', len(s.catalysts.perks('aw14s01')), 2)
check('they do not break a shot', shot(s), 1.15)


# ---- with others ----
def mate(at=3.0, camp=None, dead=False, shield=100.0, bot=True):
    return types.SimpleNamespace(bot=bot, arrived=True, position=(at, 0.0, 0.0), others=types.SimpleNamespace(pvp=types.SimpleNamespace(camp=camp)),
                                 combat=types.SimpleNamespace(dead=dead, life={'hp': 1.0, 'shield': shield}))


def together(weapon, perk, *mates, enhanced=False, mission=True):
    s = fight(weapon, perk, enhanced=enhanced)
    s.position, s.dungeon = (0.0, 0.0, 0.0), 'test' if mission else None
    s.others.pvp.camp = None
    s.crew.others = lambda: list(mates)
    s.others.seen, s.strikes.fireteam.mates = lambda: list(mates), lambda: list(mates[:1])
    return s


near, far, foe_, down = mate(), mate(40.0), mate(camp=2), mate(dead=True)
for e in ('', 'et1'):
    T, en = ' enhanced' if e else '', bool(e)
    p = num('169' + e)
    check('169 alone' + T, shot(together('aw01a10', '169', enhanced=en), True), 1)
    check('169 with one' + T, shot(together('aw01a10', '169', near, enhanced=en), True), 1)
    check('169 with two' + T, shot(together('aw01a10', '169', near, near, enhanced=en), True), 1 + p['num_0'])
    check('169 only precise' + T, shot(together('aw01a10', '169', near, near, enhanced=en)), 1)
    check('169 far, down and a rival do not count' + T, shot(together('aw01a10', '169', near, far, foe_, down, enhanced=en), True), 1)
    p = num('402' + e)
    for count, want in (0, 0), (1, 1), (2, 2), (4, 2):
        check(f'402 with {count}' + T, shot(together('aw01a10', '402', *[near] * count, enhanced=en)), 1 + p['num_0'] * want)
    p = num('404' + e)
    for mates, want in ((), 'num_0'), ((far,), 'num_0'), ((near,), 'num_1'):
        s = together('aw01a10', '404', *mates, enhanced=en)
        check(f'404 {want}' + T, shot(s), 1 + p[want])
        check(f'404 faster {want}' + T, s.handling.wanted(clock[0])['incFireSpeed@add@Perk404@kinetic'], p[want])
    p = num('632' + e)
    check('632 alone he lacks nobody' + T, shot(together('aw01a10', '632', enhanced=en, mission=False)), 1 + p['num_0'])
    check('632 alone in an activity for three' + T, shot(together('aw01a10', '632', enhanced=en)), 1)
    check('632 two of three' + T, shot(together('aw01a10', '632', near, enhanced=en)), 1)
    s = together('aw01a10', '632', near, far, enhanced=en)
    check('632 full, also far away' + T, shot(s), 1 + p['num_0'])
    fallen = together('aw03a04', '632', s)
    s.arrived = True
    for _ in range(6):
        fallen.perks.fell()
    check('632 somebody is down, at most so often' + T, shot(s), 1 + p['num_0'] + p['num_1'] * p['num_2'])
    clock[0] += perks.MOURNS
    check('632 over' + T, shot(s), 1 + p['num_0'])
    p = num('633' + e)
    check('633 not full' + T, shot(together('aw01a10', '633', near, enhanced=en)), 1)
    check('633 all shields' + T, shot(together('aw01a10', '633', near, far, enhanced=en)), 1 + p['num_0'] + p['num_1'])
    check('633 half of them' + T, shot(together('aw01a10', '633', near, mate(shield=0.0), enhanced=en)), 1 + p['num_0'] + p['num_1'] / 2)
    p = num('323' + e)
    check('323 all alive' + T, shot(together('aw01a10', '323', near, enhanced=en)), 1 + p['num_0'])
    check('323 one is down' + T, shot(together('aw01a10', '323', near, down, enhanced=en)), 1)
    p = num('192' + e)
    healed = []
    for mates in (), (near,), (near, mate(12.0)), (far, foe_):
        s = together('aw01a10', '192', *mates, enhanced=en)
        s.combat.full['hp'], s.combat.heal = 1000.0, healed.append
        kill(s)
    check('192 for each within its metres' + T, [round(one) for one in healed] == [50, 75 if en else 50], True)
for perk in ('215', '291', '640'):
    p, s = num(perk), together('aw01a10', perk)
    s.arrived = True
    killer = together('aw03a04', '101', s)
    killer.perks.share()
    check(f'{perk} the kill of a teammate', shot(s), 1 + p['num_0'])
    s.position = (40.0, 0.0, 0.0)
    killer.perks.share()
    check(f'{perk} not from far away', shot(s), 1 + p['num_0'])
s = together('aw01a10', '612')
s.arrived = True
together('aw03a04', '101', s).perks.share()
check('612 is for his own weapons only', shot(s), 1)
check('in the open world his fireteam', len(together('aw01a10', '402', near, near, mission=False).perks.company()), 1)
check('or anyone', len(together('aw01a10', '169', near, near, mission=False).perks.company(anyone=True)), 2)
s = together('aw01a10', '632', near, near)
s.strikes.gameplay = 1050103
check('a raid is for six: three are not full', s.perks.full(), False)
s.crew.others = lambda: [near] * 5
check('six are', s.perks.full(), True)
check('the resonance of one is not the perk', len(perks.perks({'perkList': ['633resonance']})), 0)

# ---- aiming (State.Handle: 41 through the sights, 40 the weapon up, 42 down) ----
def aims(s, command=perks.SIGHTS, *how):
    s.cs_State__Handle(s.avatar_id.decode() if isinstance(s.avatar_id, bytes) else s.avatar_id, command, *how)


for e in ('', 'et1'):
    T, p = ' enhanced' if e else '', num('126' + e)
    s = fight('aw01a10', '126', enhanced=bool(e))
    clock[0] += 9
    check('126 from the hip' + T, shot(s, True), 1)
    aims(s)
    check('126 at once' + T, shot(s, True), 1)
    check('126 after two seconds' + T, shot(s, True, dt=2.1), 1 + p['num_2'])
    check('126 the next shot begins again' + T, shot(s, True), 1)
    check('126 not for the body' + T, shot(s, dt=2.1), 1)
    aims(s, perks.LOWERS)
    aims(s)
    check('126 down and up again' + T, shot(s, True, dt=1.5), 1)
s = fight('aw01a10', '126')
aims(s, perks.RAISES, {'isAuto': True})
check('the weapon goes up by itself: that is not aiming', s.perks.aims is None, True)
aims(s, perks.RAISES, {'isAuto': False})
check('in third person he can aim, too', s.perks.aims is not None, True)
for odd in (None, 5, 'x', []):
    aims(s, perks.RAISES, odd)
aims(s, perks.LOWERS)
check('and stops', s.perks.aims is None, True)
aims(s)
s.perks.reset()
check('in another place he does not aim yet', s.perks.aims is None, True)

s = fight('aw08s04')
p = num('aw08s04')
got = [shot(s) for _ in range(7)]
check('08s04 the first', got[0], 1)
check('08s04 grows', got[1], 1 + p['num_1'] / 4)
check('08s04 most', got[6], 1 + p['num_1'])
aims(s)
clock[0] += 5
got = [shot(s, True) for _ in range(7)]
check('08s04 aimed: the first, the other one is over', got[0], 1)
check('08s04 aimed: most', got[6], 1 + p['num_4'])
check('08s04 aimed: not for the body', shot(s), 1)
found = s.exotics.hands()
check('08s04 precision', found['advPrecision@add@Exotic@kinetic'], p['num_5'])
aims(s, perks.LOWERS)
[shot(s) for _ in range(5)]
check('08s04 both at once', shot(s, True), 1 + p['num_1'] + p['num_4'])
check('08s04 loads faster', s.exotics.hands()['reloadTime@multi@Exotic@kinetic'], -p['num_2'])
s.perks.reloaded('kinetic')
check('08s04 over with the magazine', shot(s), 1)
s = cat('aw08s04', 'ctaw08s04')
shot(s)
kill(s)
check('ctaw08s04 a kill: at once the most', shot(s), 1 + p['num_1'])
s = cat('aw08s04', 'ctaw08s04_02')
[shot(s) for _ in range(5)]
s.perks.reloaded('kinetic')
check('ctaw08s04_02 stays', shot(s), 1 + p['num_1'])
p, s = num('e209'), fight('aw08s06', 'e209')
check('e209 healthy', shot(s), 1)
s.monsters[M] = s.full[M] * (p['num_0'] - 0.05)
check('e209 weak', shot(s), 1 + p['extraRatio'])
aims(s)
check('e209 only from the hip', shot(s), 1)
done()
