"""What a refined mod and the Mod Echo do (server/weaponry.py): python -I tools/test_mods.py

Needs your own runtime/tables, see simfight.py."""
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import check, combat, done, gate  # noqa: E402
import handling  # noqa: E402
import rewards  # noqa: E402
import weaponry  # noqa: E402

GUN = "aw01a01" if "aw01a01" in combat.table("WeaponData") else next(iter(combat.table("WeaponData")))
LINES, NAMES = combat.table("WeaponModuleAttrData"), combat.table("AttributeData")


def line(name):
    """One of the lines that a mod can have, with this attribute."""
    return next((int(key), row["eachValue"]) for key, row in sorted(LINES.items()) if NAMES.get(str(row["attrID"]), {}).get("var") == name)


def armed(level, *names):
    """Somebody whose weapon has one mod with these lines, refined so far, and what his client has been told."""
    s = simfight.session()
    s.combat.props()
    mod = {"id": 0, "skillValues": [], "refining": level, "attr": {line(name)[0]: 1 for name in names}, "usingWeapon": ["U"]}
    s.avatar["mods"] = {"M": mod}
    s.weapons = {"U": {"uid": "U", "weaponID": GUN, "perkList": [], "level": 1, "moduleDict": {"1": "M"}},
                 "V": {"uid": "V", "weaponID": GUN, "perkList": [], "level": 1, "moduleDict": {}}}
    size = combat.magazine(GUN)[0]
    s.slot, s.ammo = "kinetic", {"kinetic": ["U", GUN, size, 100], "energy": ["V", GUN, size, 100]}
    s.perks.reset()
    s.client = {}

    def set_attr(eid, path, value, oper=None):
        if path[0] == handling.ATTR:
            s.client.pop(path[1], None) if value is None else s.client.update({path[1]: value})
    s.set_attr = set_attr
    s.handling.tick()
    return s


def near(what, found, wanted):
    check(f"{what}: {found} is {wanted}", abs(found - wanted) < 0.0002, True)


# ---- the lines count as often as the mod is refined ----
check("refined", rewards.refined({"refining": 16, "attr": {"5009023": 1, 1208011: 1}}) == {5009023: 16, 1208011: 16}, True)

# ---- in his hands ----
for level in (1, 16):
    s = armed(level, "reloadTime", "switchInTime", "stabilityCoe")
    for name, how in (("reloadTime", "multi"), ("switchInTime", "multi"), ("stabilityCoe", "add")):
        near(f"{name} +{level}", s.client.get(f"{name}@{how}@Mods@kinetic", 0), line(name)[1] * level)
    check("only this weapon", any("@Mods@energy" in key for key in s.client), False)
del s.weapons["U"]["moduleDict"]["1"]
s.handling.tick()
check("without the mod", any("@Mods@" in key for key in s.client), False)
check("damage is the server's", any("@Mods@" in key for key in armed(16, "weaponHitIncDamage").client), False)
for name in weaponry.HANDS:
    check(f"known: {name}", any(row.get("var") == name for row in NAMES.values()), True)

# ---- damage ----
MONSTER = next(iter(combat.table("BasePrefab/MonsterPrefab")))


def strength(s, away=0.0):
    x, y, z = s.position
    return s.combat.strength(s.weapons["U"], False, MONSTER, {combat.KEY_HIT_POS: (x + away, y, z)})[0]


s = armed(16)
plain = strength(s)
for level, row in combat.table("WeaponPerkEchoData").items():
    s.weapons["U"]["perkEchoLevel"] = int(level)
    near(f"Mod Echo {level}", strength(s) / plain, 1 + row["damageAdd"])
s.weapons["U"]["perkEchoLevel"] = 0
near("no Mod Echo", strength(s), plain)

bullet = combat.weapon(GUN)[1]
if bullet.get("hitRange", 0) < bullet.get("maxDecayRange", 0):
    far, least = bullet["maxDecayRange"] + 1, bullet.get("minDamageRatio", 1.0)
    near("from far away", strength(armed(16, "minDamageRatio"), far) / strength(armed(16), far), min(1.0, least + 16 * line("minDamageRatio")[1]) / least)

# ---- a new login ----
s = armed(16)
s.avatar["mods"]["M"]["attr"] = {str(line("reloadTime")[0]): 1}
gear = {"Backpack_weaponData": {}, "Role_roleData": {}}
found = s.rewards.props(gear)["Backpack_weaponModuleData"]["M"]["attr"]
check("a mod from before", found == {line("reloadTime")[0]: 16}, True)
done()
