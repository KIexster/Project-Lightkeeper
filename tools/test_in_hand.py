"""Which weapon a perk counts for, the one in his hands or the one put away: python -I tools/test_in_hand.py [table]

Needs your own runtime/tables, see simfight.py. With "table" it also prints the class of each perk as measured here."""
import collections
import os
import random
import re
import sys
import types

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
TABLE = "table" in sys.argv and not sys.argv.remove("table")
import simfight  # noqa: E402
from simfight import clock, combat, done  # noqa: E402
import glances  # noqa: E402
import perks  # noqa: E402

ITEMS = combat.table("PerkItemData")
GUN, HEAVY, SWORD = "aw01a09", "aw16a01", "aw12a05"
if HEAVY not in combat.table("WeaponData"):
    HEAVY = next(one for one, row in combat.table("WeaponData").items() if row.get("ammoType") == 3 and re.fullmatch(r"aw\d\da\d\d", one))
FOES = tuple(bytes([65 + number]) * 16 for number in range(4))
COMMON = next(one for one, row in combat.table("BasePrefab/MonsterPrefab").items() if row.get("numericTier", 1) == 1 and row.get("DifficultyTemplate"))


def check(name, got, want):
    simfight.check(name if got == want else f"{name} ({got}, not {want})", int(got == want), 1)


def session(mine=(), others=(), first=GUN, second=HEAVY):
    """A in his hands, B put away."""
    random.seed(1)
    clock[0] = 1e6
    s = simfight.session()
    s.combat.props()
    s.guids[s.avatar_id] = 1
    s.weapons = {uid: {"uid": uid, "weaponID": weapon, "perkList": [name for name in names if "resonance" not in name], "level": 1, "enhanceLevel": 0,
                       "resonancePerk": {1: [name for name in names if "resonance" in name]}}
                 for uid, weapon, names in (("A", first, mine), ("B", second, others), ("C", GUN, ()))}
    s.slot, s.equipped = "kinetic", {"kinetic": ("A", first), "energy": ("B", second)}
    s.perks.reset()
    s.ammo = {slot: [uid, weapon, *combat.magazine(weapon)] for slot, (uid, weapon) in s.equipped.items()}
    s.abilities.first(s.characters.role, first)
    s.foes = {}
    for one in FOES:
        s.foes[one] = types.SimpleNamespace(prefab_id=COMMON, pos=[5.0, 0.0, 0.0], walker=None, eid=one, immune=False)
        s.monsters[one] = s.full[one] = 1e6
        s.places[one] = s.foes[one].pos
    s.enemies.find = s.foes.get
    s.combat.strength = lambda mine_, blast, prefab, hit, share=1.0, closed=(): (100.0 * share, bool(hit.get("weak")))
    s.dealt = []
    s.damage = lambda monster, hit, amount, weak=False, how=None, **more: s.dealt.append(amount * s.perks.exposed(monster))
    s.perks.swap("kinetic")
    return s


def draw(s, slot):
    s.slot = slot
    s.perks.swap(slot)


def shot(s, weak=True):
    """What one shot of the weapon in his hands does to the first enemy."""
    clock[0] += 0.2
    s.perks.fire(s.slot)
    s.ammo[s.slot][2] = max(0, s.ammo[s.slot][2] - 1)
    s.dealt = []
    s.abilities.hit(None, FOES[0], {})
    s.shoot(FOES[0], {"weak": weak, combat.KEY_HIT_POS: [5.0, 0.0, 0.0]}, False)
    return round(s.dealt[0], 2) if s.dealt else 0.0


def busy(s):
    """What can wake a perk, all with the weapon in his hands."""
    for number in range(8):
        shot(s, weak=number < 6)
    for one in FOES[1:]:
        s.perks.killed(one, s.foes[one], True, s.ammo[s.slot][1])
    s.perks.hurt(0.35)
    s.perks.mended()
    s.perks.broken()
    for _ in range(3):
        clock[0] += 0.1
        s.perks.tick()
        s.upgrades.tick(clock[0])
        s.mythics.tick(clock[0])
        s.arms.tick(clock[0])


def state(s):
    """How hard and how the weapon in his hands hits at this moment, without changing anything that lasts."""
    now, enemy = clock[0], s.foes[FOES[0]]
    hits = [round(s.perks.stronger(FOES[0], enemy, weak, blast, 5.0), 4) for weak in (False, True) for blast in (False, True)]
    handling = {key: value for key, value in s.handling.wanted(now).items() if key.endswith((f"@{s.slot}", "@entity")) and value}
    return hits, handling, s.ammo[s.slot][2]


def fit(perk):
    base = perks.SUFFIX.sub("", perk)
    whole = f"{base}et1" if f"{base}et1" in ITEMS else base
    return [whole, perk] if perk != base else [whole]


# ---- each perk, measured ----
ALL = sorted(perk for perk in ITEMS if re.fullmatch(r"(ot)?\d+(resonance\d*)?", perk))
lends, feeds, sleeps, lasts = set(), set(), set(), set()
plain = session()
busy(plain)
bare = state(plain)
for second in (HEAVY, GUN, SWORD):
    def drawn(names, work, again=False):
        """B after he has done all that with A (work), or after B has done it and was put away for a second (again)."""
        s = session((), names, GUN, second)
        if again:
            draw(s, "energy")
        busy(s) if work else None
        if again:
            draw(s, "kinetic")
            clock[0] += 1.0
        draw(s, "energy")
        s.ammo["energy"][2] = s.perks.size("B") - 1
        return state(s)[:2]
    def after(names):
        """A after B has done it all, has been loaded from what lies there and was emptied."""
        s = session((), names, GUN, second)
        draw(s, "energy")
        s.perks.picked("energy")
        busy(s)
        s.ammo["energy"][2:] = 0, 0
        draw(s, "kinetic")
        return state(s)[:2]
    for perk in ALL:
        names = fit(perk)
        s = session((), names, GUN, second)
        busy(s)
        if state(s) != bare:
            lends.add(perk)
        if after(names) != after(()):
            feeds.add(perk)
        quiet = drawn(names, False)
        if drawn(names, True) != quiet:
            sleeps.add(perk)
        if drawn(names, True, again=True) != quiet:
            lasts.add(perk)

# What the text of a perk says of the other weapon, and what of one that is away. Everything else counts for its own weapon, in his hands
check("the other one has something of it at once", lends, {"121resonance02"})
check("the other one has something of it after it was used", {perks.SUFFIX.sub("", perk) for perk in feeds}, {"369", "398", "617", "625"})
woken = {perks.SUFFIX.sub("", perk) for perk in sleeps}
check("it wakes while away", woken, {"612", "284", "285"})
check("the first because the client has it on the server, the others by how he is", [perk for perk in sorted(woken) if perks.stowed(perk)], ["612"])
for perk in ("121", "132", "345", "380", "396resonance", "398", "ot107", "612", "617", "624", "625", "ctaw01s01_01"):
    check(f"{perk}: works in the holster", perks.stowed(perk), True)
for perk in ("101", "215", "291", "638", "640", "646", "658", "ot106", "ot108resonance01"):
    check(f"{perk}: only in his hands", perks.stowed(perk), False)

# ---- woken in his hands it goes on by its own time, and is seen only with its weapon ----
def icons(s):
    s.perks.tick()
    s.glances.tick(clock[0])
    return {buff: count for buff, (count, _) in s.glances.shown.items()}


s = session(others=("101",))
draw(s, "energy")
s.perks.grow("B", "101", 3)
check("Rampage", icons(s).get(545), 3)
draw(s, "kinetic")
check("put away: not seen", icons(s).get(545), None)
check("and nothing for the other one", state(s)[0], [1.0] * 4)
clock[0] += 1.0
draw(s, "energy")
check("back in time: still three", icons(s).get(545), 3)
draw(s, "kinetic")
clock[0] += 4.0
draw(s, "energy")
check("back too late: none", icons(s).get(545), None)
s = session(others=("165",), second=GUN)
draw(s, "energy")
s.perks.grow("B", "165")
draw(s, "kinetic")
draw(s, "energy")
check("165 says that it ends when it is put away", s.perks.stacks("B", "165", clock[0]), 0)


# ---- the same perk on both ----
def kill(s):
    s.perks.killed(FOES[1], s.foes[FOES[1]], False, s.ammo[s.slot][1])


s = session(("101",), ("101",), GUN, GUN)
kill(s)
check("a kill counts for the one that did it", [s.perks.stacks(uid, "101", clock[0]) for uid in "AB"], [1, 0])
s = session(("612",), ("612",), GUN, GUN)
kill(s)
check("612: for both, once each", [s.perks.stacks(uid, "612", clock[0]) for uid in "AB"], [1, 1])
draw(s, "energy")
kill(s)
draw(s, "kinetic")
check("and over the swap", [s.perks.stacks(uid, "612", clock[0]) for uid in "AB"], [2, 2])
s = session(("640",), ("640",), GUN, GUN)
kill(s)
check("640: the one in his hands", [s.perks.stacks(uid, "640", clock[0]) for uid in "AB"], [1, 0])
both, one = session(("398",), ("398",)), session((), ("398",))
for each in (both, one):
    each.perks.picked("energy")
check("398 on both: 40 % once, its buff does not stack", state(both)[0], state(one)[0])
check("for either weapon", [round(one.mythics.count[uid, "heavy"]) for uid in "AB"], [40, 40])
check("and seen with either", [icons(one).get(2739), draw(one, "energy"), icons(one).get(2739)], [1, None, 1])
both, one = session(("369",), ("369",), GUN, GUN), session(("369",), (), GUN, GUN)
for each in (both, one):
    for _ in range(5):
        shot(each, weak=False)
    draw(each, "energy")
    for _ in range(5 * (each is both)):
        shot(each, weak=False)
check("369 on both: 50 % once", shot(both, False), shot(one, False))
check("seen with the other one as well", icons(one).get(1909), 1)

# ---- perks that feed each other ----
for mine, others, where in ((("617", "625"), (), "the main one"), ((), ("617", "625"), "the heavy one"), (("617", "625"), ("617", "625"), "both, once")):
    s = session(mine, others)
    s.ammo["energy"][2:] = 0, 0
    check(f"617 and 625 on {where}: the main one is stronger", round(state(s)[0][0], 2), 2.05)
    check(f"617 and 625 on {where}: seen", [icons(s).get(1355), icons(s).get(1325)], [3, 1])
    draw(s, "energy")
    check(f"617 and 625 on {where}: nothing for the heavy one", [round(state(s)[0][0], 2), icons(s).get(1355), icons(s).get(1325)], [1.0, None, None])
s = session(("625", "625resonance02"))
draw(s, "energy")
s.ammo["energy"][2] = 0
draw(s, "kinetic")
check("625: eight seconds after the heavy magazine is empty", round(state(s)[0][0], 2), 1.6)
clock[0] += 8.1
s.ammo["kinetic"][2] = 1
s.upgrades.tick(clock[0])
check("625resonance02: a new magazine with as much", [s.ammo["kinetic"][2], round(state(s)[0][0], 2)], [combat.magazine(GUN)[0], 1.6])
for mine, others in ((("624",), ()), ((), ("624",))):
    s = session(mine, others)
    draw(s, "energy")
    shot(s)
    draw(s, "kinetic")
    check("624: after a precise hit of the heavy one the main one hits harder, precisely", [shot(s), shot(s, False)], [145.0, 100.0])
s = session(("213",), ("213",), GUN, GUN)
for _ in range(3):
    shot(s, False)
draw(s, "energy")
check("213: the three shots of one are not those of the other", shot(s, False), 100.0)
draw(s, "kinetic")
check("whose fourth is still to come", shot(s, False) > 200, True)

if TABLE:
    for name, found in (("for the other weapon at once", lends), ("for the other weapon, after it was used", feeds),
                        ("wakes while away", sleeps), ("goes on after a swap", lasts)):
        print(name, len(found), " ".join(sorted(found)))
done()
