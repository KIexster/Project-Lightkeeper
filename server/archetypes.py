"""Every character can carry the other weapons of his archetypes, not only the two kinds that the game gives him (docs/upgrades.md). OURS.

The archetype of a kind of weapon is GunTypeData.weaponRole (Rapid-Fire and so on), and weaponRoleSlot says whether it is a Power weapon. What
somebody can carry is in RoleData: primarySlotGunType and heavySlotGunType. Each place keeps the archetype that it has: Wolf gets the other
Rapid-Fire Primary weapons and the other Spread Power weapons."""
import gate
import osiris

PLACES = {"primarySlotGunType": False, "heavySlotGunType": True}  # field of RoleData: whether these are Power weapons


def kinds(own, power, guns):
    """His own kinds of weapon first, as the client shows the icon of the first one, and then the others of the same archetype."""
    of = {guns.get(str(kind), {}).get("weaponRole") for kind in own} - {None}
    return [*own, *sorted(int(kind) for kind, gun in guns.items()
                          if gun.get("weaponRole") in of and gun.get("weaponRoleSlot") is power and int(kind) not in own)]


def add(name, table):
    """RoleData as it is with this, for the server (gate.game_table). Not Osiris, whose weapons are a choice of their own (docs/osiris.md)."""
    if name != "RoleData":
        return table
    guns = gate.game_table("GunTypeData")
    return {role: {**data, **{place: kinds(data[place], power, guns) for place, power in PLACES.items() if place in data}}
            if role[0] == "h" and data.get("isFormal") and role != osiris.ROLE else data for role, data in table.items()}


def for_client():
    """The same for the client (hotfix.rows)."""
    return {"RoleData": [(role, role, {place: data[place] for place in PLACES if place in data})
                         for role, data in gate.game_table("RoleData").items() if role[0] == "h" and data.get("isFormal") and role != osiris.ROLE]}
