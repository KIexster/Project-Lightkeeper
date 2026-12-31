"""Telesto, the exotic fusion rifle that was never given out (server/telesto.py): python -I tools/test_telesto.py

Needs your own runtime/tables, see simfight.py, and runtime/opmap.json (Prepare makes both)."""
import os
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path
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
import telesto_icon  # noqa: E402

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

    def goes_off(self, s, number, projectile=5):
        self.does(s, prologue.CMD_EFFECT, {prologue.KEY_ID: number, prologue.KEY_SOURCE: projectile, 11: telesto.BLAST})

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
        self.assertEqual(gun["featurePerk"], telesto.CATALYST)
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

    # ---- its catalyst ----
    def refined(self, nodes=3):
        s = self.armed()
        s.avatar["catalysts"] = {telesto.WEAPON: {"1": nodes}} if nodes else {}
        s.show_ammo = lambda *a, **more: None
        return s

    def sticks(self, s, volley, first, on):
        """A volley as the client tells of it (recorded). on: the enemy whom each projectile hits, or None."""
        for n, whom in enumerate(on):
            self.does(s, prologue.CMD_SKILL, {prologue.KEY_SHOT: first + n, 57: 3, prologue.KEY_ID: volley, **({prologue.KEY_LAST: 1} if n == len(on) - 1 else {})})
            number = volley + 10 + 2 * n
            self.does(s, prologue.CMD_EFFECT, {prologue.KEY_BULLET: telesto.BULLET, prologue.KEY_SOURCE: volley, prologue.KEY_ID: number})
            if whom:
                self.does(s, prologue.CMD_HIT, {prologue.KEY_ID: number, 71: 1, 16: [{prologue.KEY_TARGET_ID: whom.decode(), prologue.KEY_HIT_POS: [5.0, 1.0, 0.0]}]})

    def blasts(self, s, volley, first, many=7):
        """The projectiles of a volley (sticks) go off."""
        s.dealt.clear()
        for n in range(many):
            self.goes_off(s, first + 2 * n, volley + 10 + 2 * n)
            self.lands(s, first + 2 * n)
        return [amount for amount, _, _ in s.dealt]

    def test_a_whole_volley_costs_nothing(self):
        for nodes, on, left in ((3, [M] * 7, 10), (1, [M] * 7, 10), (0, [M] * 7, 9), (3, [M] * 6 + [None], 9)):
            s = self.refined(nodes)
            self.sticks(s, 31, 1, on)
            self.assertEqual((s.ammo["kinetic"][2], s.ammo["kinetic"][3]), (left, 100), (nodes, on))

    def test_two_volleys_are_not_one(self):
        s = self.refined()
        self.sticks(s, 31, 1, [M] * 4 + [None] * 3)
        self.sticks(s, 61, 8, [M] * 3 + [None] * 4)
        self.assertEqual(s.ammo["kinetic"][2], 8)

    def test_its_last_explosion(self):
        s = self.refined(1)
        self.sticks(s, 31, 1, [M] * 7)
        *others, last = self.blasts(s, 31, 101)
        self.assertEqual(len({*others}), 1)
        self.assertAlmostEqual(last / others[0], 1.5)
        self.sticks(s, 61, 8, [M] * 6 + [None])
        self.assertEqual(len({*self.blasts(s, 61, 201)}), 1)  # of a volley that was not whole
        s = self.refined(0)
        self.sticks(s, 31, 1, [M] * 7)
        self.assertEqual(len({*self.blasts(s, 31, 101)}), 1)

    def test_the_first_go_off_before_the_last_land(self):
        """The order that was recorded in the game, twice in a row"""
        s = self.refined(1)
        for volley in 1, 101:
            s.dealt.clear()
            for step in (0, 1, -1, -2, 2, 3, -3, 4, -4, -5, 5, 6, -6, -7):  # n: one lands; -n: the nth goes off
                number = volley + 2 + 2 * step if step >= 0 else volley + 50 - 2 * step
                if step >= 0:
                    self.does(s, prologue.CMD_EFFECT, {prologue.KEY_BULLET: telesto.BULLET, prologue.KEY_SOURCE: volley, prologue.KEY_ID: number})
                else:
                    self.goes_off(s, number, volley - 2 * step)
                self.lands(s, number)
            *others, last = [amount for amount, _, blast in s.dealt if blast]
            self.assertEqual((len(others), len({*others})), (6, 1))
            self.assertAlmostEqual(last / others[0], 1.5)

    def test_who_dies_goes_off(self):
        """places: he, one who dies of it, one near that one only, and one far away"""
        for nodes, hurt in ((1, set()), (2, {b"a"}), (3, {b"a", b"b"})):
            s = self.refined(nodes)
            s.places = {M: (0.0, 0.0, 0.0), b"a": (4.0, 0.0, 0.0), b"b": (10.0, 0.0, 0.0), b"c": (40.0, 0.0, 0.0)}
            s.monsters = {M: 0.0, b"a": 1.0, b"b": 1e6, b"c": 1e6}
            hits = []

            def damage(monster, hit, amount, weak=False, how=None, **more):
                hits.append((monster, amount, how))
                s.monsters[monster] = max(0.0, s.monsters[monster] - amount)
            s.damage = damage
            with patch.object(type(s.nine.gifts), "alive", lambda gifts: [one for one, hp in s.monsters.items() if hp > 0]):
                s.perks.killed(M, types.SimpleNamespace(prefab_id=common, pos=[0.0, 0.0, 0.0], eid=M), False, telesto.WEAPON)
            self.assertEqual({monster for monster, _, _ in hits}, hurt, nodes)
            self.assertEqual({how for _, _, how in hits} - {None}, set())  # so it does not count as a hit of the rifle
            if hits:
                shot = combat.weapon(telesto.WEAPON)[1]["maxExplosiveDamageMonster"] * combat.better(s.weapons["U"])
                self.assertAlmostEqual(hits[0][1] / shot, {2: 1.0, 3: 1.5}[nodes])

    def test_the_catalyst_is_whole(self):
        """The item, how one gets it, and everything that its nodes name"""
        chip, row = gate.game_table("ItemData")[str(telesto.CHIP)], gate.game_table("WeaponCatalystData")[telesto.WEAPON]
        self.assertEqual((row["itemID"], chip["name"]), (telesto.CHIP, telesto.CHIP_NAME))
        bits = [key for key, one in gate.game_table("ItemData").items() if one.get("bitSetIndex") == telesto.CHIP_BIT]
        self.assertEqual(bits, [str(telesto.CHIP)])
        recipes = {key for key, one in gate.game_table("ItemComposeData").items() if one["composeItemID"] == telesto.CHIP}
        self.assertEqual(recipes, {str(telesto.RECIPE)})
        for number, nodes in gate.game_table("WeaponCatalystNodeData").items():
            self.assertEqual(len(row[f"perks{number}"]), len(nodes))
            for perk in row[f"perks{number}"]:
                found = gate.game_table("PerkItemData")[perk]
                self.assertEqual(found["perkID"], perk)
                for entry in found["perkProperty"]:
                    self.assertIn(gate.game_table("PerkProData")[entry]["customParam"], gate.game_table("ParamReviseData"))

    def test_its_other_nodes(self):
        s = self.refined(0)
        plain = s.fittings.extra("U", True, 3)
        s.avatar["catalysts"] = {telesto.WEAPON: {"1": 3, "2": 2, "3": 2, "4": 3}}
        self.assertTrue(s.catalysts.whole(telesto.WEAPON))
        self.assertAlmostEqual(s.fittings.extra("U", True, 3) - plain, 0.48)  # the damage of its explosions
        self.assertTrue({"addonHitRange@add@Partctaw04s01_a2@kinetic", "prepareTime@add@Partctaw04s01_a4@kinetic"} <= {*s.fittings.hands()})

    def test_the_words_of_the_catalyst(self):
        english = {telesto.CHIP_NAME, telesto.CHIP_TEXT, telesto.GRIP, *telesto.GRIPS}
        self.assertEqual({*telesto.WORDS}, {*telesto.STORIES})
        for language, words in telesto.WORDS.items():
            self.assertEqual({*words}, english, language)
            for text in (*words, *words.values()):
                self.assertFalse({*text} & {*"{}<>#\n"})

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
        self.assertEqual({row["descLore"] for name in ("ItemData", "WeaponItemData") for _, key, row in telesto.ROWS[name] if key == telesto.ITEM}, {telesto.STORY})
        for story in (telesto.STORY, *telesto.STORIES.values()):
            self.assertFalse({*story} & {*"{}<>#\n"})  # signs that mean something to the client

    def test_the_icon_of_the_catalyst(self):
        """The player's own, if he has one: the tool that writes it, the loader that reads it and the row of the item agree."""
        def icon():
            return next(row for _, key, row in telesto.rows()["ItemData"] if key == telesto.CHIP).get("icon")
        with tempfile.TemporaryDirectory() as folder, patch.object(telesto, "ICON", os.path.join(folder, "icon.dat")):
            self.assertIsNone(icon())  # that of Jotunn's
            with open(telesto.ICON, "wb"):
                self.assertEqual(icon(), telesto.ICON_PLACE)
        source = (Path(__file__).resolve().parent.parent / "loader" / "src" / "portrait.c").read_text(encoding="utf-8")
        line = next(line for line in source.splitlines() if telesto.ICON_PLACE in line)
        self.assertIn('"telesto\\\\icon.dat", "TIC1"', line)
        self.assertEqual(tuple(map(int, re.findall(r", (\d+) }", line))), telesto_icon.SIZES)

    def test_what_the_client_gets(self):
        self.assertEqual(len(telesto.for_client()), 22)  # 17 rows, its list of the weapons once more, and the texts in four languages
        with patch.dict(os.environ, {"DRGATE_PREPARE": "1"}):
            self.assertEqual(telesto.for_client(), [])


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
