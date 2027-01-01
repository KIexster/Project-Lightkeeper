"""The icons of the perks of the weapon in his hands, and another weapon in the bag: python -I tools/test_glances.py

Needs your own runtime/tables, see simfight.py."""
import math
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import clock, combat, done  # noqa: E402
import abilities  # noqa: E402
import glances  # noqa: E402
import perks  # noqa: E402

ITEMS = combat.table("PerkItemData")
GUN, OTHER, SWORD, EXOTIC = "aw01a09", "aw03a04", "aw12a05", "aw12s02"


def check(name, got, want):
    simfight.check(name if got == want else f"{name} ({got}, not {want})", int(got == want), 1)


def session(first=GUN, mine=(), second=SWORD, others=()):
    clock[0] += 1000
    s = simfight.session()
    s.combat.props()
    s.guids[s.avatar_id] = 1
    s.position = (0.0, 0.0, 0.0)
    s.weapons = {uid: {"uid": uid, "weaponID": weapon, "perkList": [name for name in names if "resonance" not in name], "level": 1, "enhanceLevel": 0,
                       "resonancePerk": {1: [name for name in names if "resonance" in name]}}
                 for uid, weapon, names in (("A", first, mine), ("B", second, others), ("C", GUN, ()), ("D", EXOTIC, ()), ("E", SWORD, ()))}
    s.slot = "kinetic"
    s.equipped = {"kinetic": ("A", first), "energy": ("B", second)}
    s.perks.reset()
    s.ammo = {slot: [uid, weapon, *combat.magazine(weapon)] for slot, (uid, weapon) in s.equipped.items()}
    s.abilities.first(s.characters.role, first)
    s.perks.stowed["A"] = clock[0]
    s.perks.swap("kinetic")
    return s


def icons(s):
    s.perks.tick()
    s.buffs.tick(clock[0])
    s.glances.tick(clock[0])
    return {buff: count for buff, (count, _) in s.glances.shown.items()}


# ---- every line can be asked, whatever he does, and names a perk that there is ----
for table, slot in ((glances.SHOWS, "kinetic"), (glances.SHOWS, "energy"), (glances.LENDS, "kinetic"), (glances.PAIRS, "kinetic")):
    for perk, lines in table.items():
        base = perks.SUFFIX.sub("", perk)
        check(f"{perk} is one", perk in ITEMS, True)
        for first in (GUN, SWORD):
            whole = f"{base}et1" if f"{base}et1" in ITEMS else base
            names = [whole, perk] if perk != base else [whole]
            s = session(first, names if table is glances.SHOWS else (), SWORD, names)
            if slot == "energy":
                s.slot = slot
                s.perks.swap(slot)
            s.perks.tick()
            s.glances.tick(clock[0])
            for uid in "AB":
                s.perks.loaded[uid] = clock[0]
                for name in (base, perk):
                    s.perks.grown[uid, name] = [2, clock[0] + 9]
                    s.perks.until[uid, name] = clock[0] + 9
            s.glances.tick(clock[0])

# ---- alone in the Training Ground, as in the picture ----
s = session(mine=("633et1", "633resonance02", "627et1", "ot105"))
shown = icons(s)
check("Trinklieder alone", shown.get(1378), 1)
check("its second resonance", shown.get(3285), 1)
check("Synesthesia not before he reloads", shown.get(1883), None)
s.perks.loaded["A"] = clock[0]
check("Synesthesia", icons(s).get(1883), 1)
s.perks.loads["A"]["kills"] = 1
check("until the first kill", icons(s).get(1883), None)
check("the client has it", s.buffs.on.get((s.avatar_id, 1378)), math.inf)
s.slot = "energy"
s.perks.swap("energy")
check("not with the other weapon", icons(s).get(1378), None)
s.slot = "kinetic"
s.perks.swap("kinetic")
icons(s)
s.buffs.reset()
icons(s)
check("the client makes him anew", (s.avatar_id, 1378) in s.buffs.on, True)
s.combat.dead = True
check("the dead have none", icons(s), {})

# ---- stacks with a time ----
s = session(mine=("101",))
check("Rampage: none", icons(s).get(545), None)
s.perks.grow("A", "101")
s.perks.grow("A", "101")
check("two", icons(s).get(545), 2)
clock[0] += 60
check("over", icons(s).get(545), None)
s = session(second=GUN, others=("ot105",))
s.slot = "energy"
s.perks.swap("energy")
s.perks.loaded["B"] = clock[0]
check("the energy slot has its own", icons(s).get(2543), 1)

# ---- just drawn ----
s = session(mine=("ot100",))
check("Wartime", icons(s).get(1846), 1)
found = s.handling.wanted(clock[0])
check("steadier", found.get("stabilityCoe@add@Perkot100@kinetic"), 10)
check("no guard for a gun", "advDefenseLasts@add@Perkot100@kinetic" in found, False)
clock[0] += 5.1
check("Wartime is over", icons(s).get(1846), None)
s = session(SWORD, ("ot100",))
check("a sword guards better", s.handling.wanted(clock[0]).get("advDefenseLasts@add@Perkot100@kinetic"), 20)


# ---- another weapon in the slot ----
def kit(s):
    return sorted(row["skillID"] for row in s.abilities.known["Slot_slotData"].values())


def wants(weapon):
    return {int(skill) for skill in abilities.shots(weapon)}


for slot in ("kinetic", "energy"):
    for first, uid in ((SWORD, "D"), (EXOTIC, "E"), (SWORD, "C"), (GUN, "D")):
        s = session(first, ("101",), first, ("101",))
        s.slot = slot
        s.perks.swap(slot)
        s.abilities.hold(first)
        old = s.ammo[slot][0]
        s.perks.grow(old, "101")
        s.take(slot, uid)
        weapon = s.weapons[uid]["weaponID"]
        has = {int(row["skillID"]) for row in s.abilities.known["SkillLite_skillData"].values()}
        check(f"{first} -> {weapon} in {slot}: the skills of the new one", wants(weapon) <= has, True)
        check(f"{first} -> {weapon} in {slot}: none of the old one", has & (wants(first) - wants(weapon)), set())
        check(f"{first} -> {weapon} in {slot}: nothing counted for the old one", (old, "101") in s.perks.grown, False)
        check(f"{first} -> {weapon} in {slot}: no icon of it", icons(s).get(545), None)
        check(f"{first} -> {weapon} in {slot}: in his hands", s.perks.hand, uid)
# every exotic weapon, and one of each other kind that has other skills: from and to both a gun and a sword
ROWS = combat.table("WeaponData")
kinds = {(row.get("gunType"), *abilities.shots(name)): name for name, row in ROWS.items() if name.startswith("aw")}
several = sorted({*kinds.values(), *(name for name in combat.table("WeaponExoticResonanceData") if name in ROWS)})
check("there are some", len(several) > 30, True)
for weapon in several:
    for slot in ("kinetic", "energy"):
        for first, then in ((weapon, SWORD), (weapon, GUN), (SWORD, weapon), (EXOTIC, weapon), (GUN, weapon)):
            s = session(first, (), first)
            s.slot = slot
            s.perks.swap(slot)
            s.abilities.hold(first)
            s.weapons["E"]["weaponID"] = then
            s.take(slot, "E")
            has = {int(row["skillID"]) for row in s.abilities.known["SkillLite_skillData"].values()}
            check(f"{first} -> {then} in {slot}", (wants(then) <= has, has & (wants(first) - wants(then)), s.ammo[slot][:2]), (True, set(), ["E", then]))
            check(f"{first} -> {then} in {slot}: whose perks", s.perks.of(s.perks.hand) is s.perks.of("E"), True)
s = session(SWORD, (), GUN)
before = kit(s)
s.take("energy", "D")
check("the one that is away changes nothing in his hands", kit(s), before)

s = session(GUN, (), SWORD)
s.weapons["C"]["perkList"] = ["ot100"]
s.take("kinetic", "C")
check("one from the bag is drawn", icons(s).get(1846), 1)
s.ammo, s.slot = {}, "kinetic"  # in Haven
s.take("kinetic", "D")
check("in Haven he has its skills, too", wants(EXOTIC) <= {int(row["skillID"]) for row in s.abilities.known["SkillLite_skillData"].values()}, True)

# ---- another perk on the same weapon ----
s = session(mine=("101", "ot100"))
s.perks.grow("A", "101")
check("before", set(icons(s)) >= {545, 1846}, True)
s.weapons["A"]["perkList"] = ["ot100"]
check("its perk is gone", icons(s).get(545), None)
check("and its count", ("A", "101") in s.perks.grown, False)
done()
