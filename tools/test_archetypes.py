"""The other weapons of an archetype (server/archetypes.py): python -I tools/test_archetypes.py

Needs your own runtime/tables, see simfight.py."""
import os
import sys
import unittest
from unittest.mock import patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import combat, gate  # noqa: E402
import archetypes  # noqa: E402
import hotfix  # noqa: E402
import osiris  # noqa: E402

PRIMARY, POWER = archetypes.PLACES


class Archetypes(unittest.TestCase):
    def setUp(self):
        self.roles, self.guns = gate.game_table("RoleData"), gate.game_table("GunTypeData")

    def test_who_carries_what(self):
        for role, primary, power in (("h305", [6, 1, 2], [20, 16]), ("h308", [1, 2, 6], [13, 15]), ("h104", [3, 8, 11], [10, 5]),
                                     ("h204", [6, 1, 2], [12, 9]), ("h311", [7, 4], [13, 15]), ("h102", [14], [15, 13])):
            self.assertEqual((role, self.roles[role][PRIMARY], self.roles[role][POWER]), (role, primary, power))

    def test_everybody_keeps_his_own(self):
        """What he begins with is still for him, comes first, and all the rest has its archetype and goes into the same place."""
        weapons = gate.game_table("WeaponData")
        for role, data in self.roles.items():
            if role[0] != "h" or not data.get("isFormal"):
                continue
            for place, first, energy in ((PRIMARY, "Slot1Weapon", 1), (POWER, "Slot2Weapon", 2)):
                self.assertEqual(data[place][0], weapons[data[first]]["gunType"], role)
                self.assertEqual(len({self.guns[str(kind)]["weaponRole"] for kind in data[place]}), 1, role)
                for kind in data[place]:
                    slots = {gun["energyType"] for weapon, gun in weapons.items() if weapon.startswith(f"aw{kind:02d}") and gun.get("gunType") == kind}
                    self.assertEqual(slots, {energy}, (role, kind))

    def test_only_the_characters(self):
        self.assertEqual(self.roles["t305"][PRIMARY], [6])

    def test_not_osiris(self):
        with patch.dict(os.environ, {"DRGATE_OSIRIS": "1"}):
            self.assertEqual(gate.game_table("RoleData")[osiris.ROLE][POWER], [5])
            self.assertNotIn(osiris.ROLE, [key for _, key, _ in archetypes.for_client()["RoleData"]])

    def test_he_puts_it_on(self):
        s = simfight.session("h305")
        gear = s.characters.props("r", "h305")
        s.characters.ready({**gear, **s.rewards.props(gear)})
        gun = next(weapon for weapon, data in combat.table("WeaponData").items() if weapon.startswith("aw16") and data.get("gunType") == 16)
        s.relics.measure = lambda role: None
        s.weapons["found"] = gate.weapon_record("found", gun, 0)
        s.rewards.put_on("found", "h305")
        self.assertEqual(s.characters.equips["h305"]["energy"], "found")
        self.assertEqual(s.equipped["energy"], ("found", gun))

    @unittest.skipUnless(hotfix.opnames(), "Prepare makes runtime/opmap.json")
    def test_what_the_client_gets(self):
        new = archetypes.for_client()
        self.assertEqual(dict(new["RoleData"][0][2]), {place: self.roles[new["RoleData"][0][1]][place] for place in archetypes.PLACES})
        self.assertEqual(len(hotfix.rows(new)), len(new["RoleData"]))


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
