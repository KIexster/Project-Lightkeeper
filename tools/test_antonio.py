"""Antonio (server/antonio.py): his rows, that he fights like Gwynn with levels of his own, and which body the loader shows. No game needed.

python -I tools/test_antonio.py"""
import asyncio
import json
import os
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

os.environ["DRGATE_ANTONIO"] = "1"
os.environ.pop("DRGATE_OSIRIS", None)
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
import abilities  # noqa: E402
import antonio  # noqa: E402
import characters  # noqa: E402
import gate  # noqa: E402
import hotfix  # noqa: E402
import osiris  # noqa: E402
import relics  # noqa: E402

HERS, HIS, SUPER = antonio.LIKE, antonio.ROLE, 220


def hero(role, trait=(), talent=()):
    s = simfight.session(role)
    s.calls = []
    s.set_attr = lambda eid, path, value: s.calls.append((path, value))
    s.set_props = lambda eid, props: s.calls.append(props)
    s.artifacts.places = lambda r: {}
    levels = {**{[*relics.TRAITS][n - 1]: 1 for n in trait}, **{[*relics.TALENTS][n - 1]: 1 for n in talent}}
    s.avatar["roles"] = {role: {"primeLevel": 0, "reliquaryData": {"levelData": {str(place): 1 for place in levels}}}}
    s.relics.levels = {role: {**{place: int(place in relics.AT_FIRST) for place in relics.FIELDS}, **levels}}
    s.combat.props()
    s.weapons = {"W": {"weaponID": antonio.GUNS[0], "level": 60, "enhanceLevel": 0}}
    s.slot, s.ammo = "kinetic", {"kinetic": ["W", antonio.GUNS[0], 40, 100]}
    s.traits.reset()
    s.known = s.abilities.first(role, antonio.GUNS[0])
    return s


def plain(made):
    """Without the times, which are never the same."""
    return json.loads(json.dumps(made, default=str), object_hook=lambda row: {key: value for key, value in row.items() if key != "refreshTime"})


class AntonioTests(unittest.TestCase):
    def test_who_he_is(self):
        row, hers, moves = (gate.game_table("RoleData")[role] for role in (HIS, HERS, antonio.MOVES))
        self.assertEqual((row["name"], row["roleId"], row["reliquary"], row["elementType"], row["faction"]), ("Antonio", "h111", 111, 3, 1))
        self.assertEqual(row["charid"], moves["charid"])  # the body that own_body.c knows
        self.assertEqual(row["bodyType"], moves["bodyType"])
        self.assertEqual({name for name in row if "anim" in name.lower() and row[name] != moves.get(name)}, set())
        self.assertEqual(row["breakThroughTier"], hers["breakThroughTier"])  # his steps cost what those of Void do
        self.assertIn(HIS, characters.everybody())
        for name, kinds in (("Slot1Weapon", "primarySlotGunType"), ("Slot2Weapon", "heavySlotGunType")):
            self.assertIn(gate.game_table("WeaponData")[row[name]]["gunType"], row[kinds])
        for item in antonio.SELF, antonio.CRYSTAL, antonio.CONDENSATE:
            self.assertEqual(gate.game_table("ItemData")[str(item)]["itemID"], item)
        self.assertEqual(relics.crystal(HIS), antonio.CRYSTAL)

    def test_nothing_of_the_game_is_replaced(self):
        for name, rows in antonio.for_client(gate.game_table).items():
            with open(os.path.join(gate.TABLES, name + ".json"), encoding="utf-8") as file:
                table = json.load(file)
            for like, key, _ in rows:
                self.assertIn(str(like), table)
                self.assertNotIn(str(key), table, name)

    def test_off(self):
        with mock.patch.dict(os.environ, {"DRGATE_ANTONIO": "0"}):
            self.assertNotIn(HIS, gate.game_table("RoleData"))
            self.assertNotIn("111", gate.game_table("ReliquaryData"))
        self.assertIn(HIS, gate.game_table("RoleData"))

    def test_fights_like_gwynn(self):
        self.assertEqual(abilities.of(HIS), abilities.of(HERS))
        for more in {}, {"trait": (1, 2, 3)}, {"trait": (1, 2, 3), "talent": (1, 2, 3, 4, 5, 6)}:
            his, hers = hero(HIS, **more), hero(HERS, **more)
            self.assertEqual(plain(his.known), plain(hers.known))
            self.assertIs(type(his.traits.kit), type(hers.traits.kit))
            self.assertTrue(his.traits.usable)
            self.assertEqual(his.traits.role, HERS)  # and it stays so: usable does not begin anew each time
            self.assertEqual([his.traits.talent(HERS, n) for n in range(1, 7)], [hers.traits.talent(HERS, n) for n in range(1, 7)])
            self.assertEqual([his.talents.has(HERS, n) for n in range(1, 7)], [n in more.get("talent", ()) for n in range(1, 7)])

    def test_his_levels_are_his(self):
        """Gwynn's talents do not count for him."""
        s = hero(HIS)
        s.avatar["roles"][HERS] = {"reliquaryData": {"levelData": {str(place): 1 for place in relics.TALENTS}}}
        s.relics.levels[HERS] = dict.fromkeys(relics.FIELDS, 1)
        self.assertFalse(any(s.talents.has(HERS, n) or s.traits.talent(HERS, n) for n in range(1, 7)))

    def test_body_of_the_super(self):
        s = hero(HIS)
        s.over = False
        there = SimpleNamespace(sessions={1: s})

        def shown():
            async def who(was, wait):
                return s.characters.role
            with mock.patch.object(gate, "who_plays", who), mock.patch.object(gate.GateUdp, "here", there):
                return asyncio.run(osiris.who_plays("", 0))
        self.assertEqual(shown(), "h111")
        s.abilities.enter(abilities.form(SUPER))
        self.assertIn({"SuperAbility_transformID": abilities.form(SUPER)["TransformID"]}, s.calls)
        self.assertEqual(shown(), "h111-super")
        s.abilities.leaving = True
        self.assertEqual(shown(), "h111")
        s.characters.role = HERS
        s.abilities.leaving = False
        self.assertFalse(shown().endswith("-super"))  # her own Super changes nothing

    @unittest.skipUnless(hotfix.opnames(), "Prepare makes runtime/opmap.json")
    def test_for_the_client(self):
        new = antonio.for_client(gate.game_table)
        made, rows = hotfix.rows(new), sum(map(len, new.values()))
        marks = [code for code in made if hotfix.MARKER.encode() in code]
        self.assertEqual((len(made), len(marks)), (rows + 1 + 2, 2))  # the items, and both ends of the character screen
        self.assertTrue(all(b"h111" in code and b"h113" in code for code in marks))
        with mock.patch.dict(os.environ, {"DRGATE_OSIRIS": "1"}):  # one mark for both, or the later one would take away what the first has written
            self.assertFalse(any(hotfix.MARKER.encode() in code for code in hotfix.rows(new)))
            self.assertTrue(any(hotfix.MARKER.encode() in code for code in hotfix.rows(osiris.for_client(gate.game_table))))


if __name__ == "__main__":
    unittest.main()
