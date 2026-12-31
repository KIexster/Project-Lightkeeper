"""Telesto, the exotic fusion rifle that was never given out (server/telesto.py): python -I tools/test_telesto.py

Needs your own runtime/tables, see simfight.py, and runtime/opmap.json (Prepare makes both)."""
import os
import sys
import types
import unittest
from unittest.mock import patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
from simfight import combat, gate  # noqa: E402
import hotfix  # noqa: E402
import osiris  # noqa: E402
import prologue  # noqa: E402
import pvp  # noqa: E402
import rewards  # noqa: E402
import telesto  # noqa: E402

M = b"M" * 16
common = next(k for k, v in combat.table("BasePrefab/MonsterPrefab").items() if v.get("numericTier", 1) == 1 and v.get("DifficultyTemplate"))


@unittest.skipUnless(hotfix.opnames(), "Prepare makes runtime/opmap.json")
class Telesto(unittest.TestCase):
    def armed(self, role="h103", weapon=telesto.WEAPON):
        """Somebody with it in his hands, and an enemy in front of him."""
        s = simfight.session(role)
        s.combat.props()
        s.weapons = {"U": {"weaponID": weapon, "perkList": [], "level": 1}, "V": {"weaponID": "aw03a04", "perkList": [], "level": 1}}
        s.slot, s.ammo = "kinetic", {"kinetic": ["U", weapon, 10, 100], "energy": ["V", "aw03a04", 1, 500]}
        s.perks.reset()
        foe = types.SimpleNamespace(prefab_id=common, pos=[5.0, 0.0, 0.0], walker=None, eid=M, immune=False)
        s.monsters[M] = s.full[M] = 1e6
        s.places[M] = foe.pos
        s.enemies.find = {M: foe}.get
        s.dealt = []
        s.damage = lambda monster, hit, amount, weak=False, how=None, **more: s.dealt.append((amount, how, more.get("blast")))
        s.abilities.first(role, weapon)
        return s

    def does(self, s, command, data):
        s.cs_SkillLite__HandleTotalSkillLiteEventFromRPC(s.avatar_id, [(s.avatar_id.decode(), command, data)])

    def lands(self, s, number, **more):
        self.does(s, prologue.CMD_HIT, {prologue.KEY_ID: number, 16: [{prologue.KEY_TARGET_ID: M.decode(), prologue.KEY_HIT_POS: [5.0, 1.0, 0.0]}], **more})

    def goes_off(self, s, number):
        self.does(s, prologue.CMD_EFFECT, {prologue.KEY_ID: number, prologue.KEY_SOURCE: 5, 11: telesto.BLAST})

    def test_the_weapon_is_whole(self):
        """Everything that its rows name is in the tables."""
        gun, item = combat.table("WeaponData")[telesto.WEAPON], gate.game_table("ItemData")[str(telesto.ITEM)]
        self.assertEqual((gun["itemID"], gun["gunType"], gun["energyType"]), (telesto.ITEM, 4, 1))
        self.assertEqual((item["itemType"], item["quality"], item["isPublish"]), (300, 6, True))
        self.assertIn(str(gun["bulletID"]), gate.game_table("BulletData"))
        self.assertIn(gun["fixPerkPropID"], gate.game_table("FixPerkData"))
        self.assertIn(gun["AccPerk"][0][0], gate.game_table("PerkDropData"))
        perk = gate.game_table("PerkItemData")[telesto.WEAPON]["perkProperty"][0]
        self.assertEqual(gate.game_table("PerkProData")[perk]["customParam"], str(telesto.PASSIVE))
        self.assertNotIn("featurePerk", gun)  # it has no catalyst
        self.assertEqual(combat.magazine(telesto.WEAPON)[0], 10)

    def test_the_others_are_as_they_were(self):
        for table in ("WeaponData", "ItemData", "RewardDrop"):
            with patch.object(telesto, "on", lambda: False):
                before = telesto.add(table, {"1": {"x": 1}})
            self.assertEqual(before, {"1": {"x": 1}})
        self.assertEqual(combat.table("WeaponData")[telesto.LIKE]["elementType"], 1)

    def test_who_can_carry_it(self):
        self.assertEqual({role for role, data in gate.game_table("RoleData").items() if role[0] == "h" and data.get("isFormal")
                          and 4 in data["primarySlotGunType"]}, {"h103", "h205", "h311"})

    def test_it_comes_out_of_engrams(self):
        pools = gate.game_table("RewardDrop")
        self.assertEqual({key for key, picks in pools.items() if any(p.get("itemID") == telesto.ITEM for p in picks.values())},
                         {key for key, picks in pools.items() if any(p.get("itemID") == telesto.LIKE_ITEM for p in picks.values())})
        pool = pools["Weapon_Exotic_all"].values()
        self.assertEqual(*(next(p["weight"] for p in pool if p["itemID"] == item) for item in (telesto.ITEM, telesto.LIKE_ITEM)))
        found = rewards.new_weapon(telesto.ITEM, 60)
        self.assertEqual((found["weaponID"], found["level"], found["perkList"]), (telesto.WEAPON, 60, ["e180"]))

    def test_its_skill_is_there_while_he_holds_it(self):
        for role in ("h103", "h311"):  # Tariq's passive skills are apart
            s = self.armed(role)
            s.guids = {s.avatar_id: 7}
            s.abilities.inborn.tick()
            self.assertGreater(s.abilities.known["SkillLite_skillData"][telesto.PASSIVE]["cid"], 0, role)
            s.abilities.hold("aw03a04")
            self.assertNotIn(telesto.PASSIVE, s.abilities.known["SkillLite_skillData"])
            s.abilities.hold(telesto.WEAPON)
            self.assertEqual(s.abilities.known["SkillLite_skillData"][telesto.PASSIVE]["cid"], 0, role)  # it begins again
            s.abilities.inborn.tick()
            self.assertGreater(s.abilities.known["SkillLite_skillData"][telesto.PASSIVE]["cid"], 0, role)

    def test_what_a_hit_costs(self):
        """The projectile itself does next to nothing, its explosion all the rest."""
        s = self.armed()
        self.lands(s, 21)
        self.goes_off(s, 22)
        self.lands(s, 22)
        self.lands(s, 22)
        (direct, how, blast), (explosion, whose, burst), _ = s.dealt
        self.assertEqual((how, whose, blast, burst), (telesto.WEAPON, telesto.WEAPON, False, True))
        self.assertAlmostEqual(explosion / direct, 177.84 / 4.56, places=3)

    def fires(self, s, volley, first, shots):
        for n in range(shots):
            self.does(s, prologue.CMD_SKILL, {prologue.KEY_SHOT: first + n, 57: 3, prologue.KEY_ID: volley, **({prologue.KEY_LAST: 1} if n == shots - 1 else {})})

    def test_a_volley_is_one_bullet(self):
        """As the client counts it (decBulletOnecePerTime), for every fusion rifle; not for the burst of a pulse rifle."""
        for weapon, shots, left in ((telesto.WEAPON, 7, 8), ("aw04c01", 6, 8), ("aw04s02", 1, 8), ("aw02c01", 3, 4)):
            s = self.armed(weapon=weapon)
            self.fires(s, 31, 1, shots)
            self.fires(s, 61, 1 + shots, shots)
            self.assertEqual(s.ammo["kinetic"][2], left, weapon)

    def test_a_volley_that_was_broken_off(self):
        s = self.armed()
        self.does(s, prologue.CMD_SKILL, {prologue.KEY_SHOT: 1, 57: 3, prologue.KEY_ID: 31})
        self.fires(s, 61, 2, 7)
        self.assertEqual(s.ammo["kinetic"][2], 8)

    def test_the_same_spell_of_another_weapon(self):
        s = self.armed(weapon="aw04s02")
        self.goes_off(s, 22)
        self.lands(s, 22)
        self.assertEqual(s.dealt, [])

    def test_players(self):
        self.assertEqual(pvp.costs(telesto.WEAPON, {}, 10.0), (2.75, False))
        self.assertEqual(pvp.costs(telesto.WEAPON, {}, 10.0, True), (107.25, False))

    def test_its_story(self):
        """In every language that one can choose, and in both tables that have it"""
        self.assertEqual({*telesto.STORIES}, {*osiris.LANGUAGES} - {"en"})
        self.assertEqual({row["descLore"] for name in ("ItemData", "WeaponItemData") for _, _, row in telesto.ROWS[name]}, {telesto.STORY})
        for story in (telesto.STORY, *telesto.STORIES.values()):
            self.assertFalse({*story} & {*"{}<>#\n"})  # signs that mean something to the client

    def test_what_the_client_gets(self):
        self.assertEqual(len(telesto.for_client()), 9)  # four rows, its list of the weapons once more, and the story in four languages
        with patch.dict(os.environ, {"DRGATE_PREPARE": "1"}):
            self.assertEqual(telesto.for_client(), [])


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
