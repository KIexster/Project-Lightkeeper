"""START SOLO (server/doubles.py) without the game: python -I tools/test_doubles.py. Needs your own runtime/tables, see simfight.py."""
import json
import os
import sys
import time
import unittest
from unittest.mock import patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
import simfight  # noqa: E402
import bots  # noqa: E402
import characters  # noqa: E402
import combat  # noqa: E402
import doubles  # noqa: E402
import gate  # noqa: E402
import matches  # noqa: E402
import relics  # noqa: E402
import strikes  # noqa: E402

PIT, RANDOM, RACE, RUMBLE = 1300201, 1300001, 2200101, 1100101


def player():
    """Somebody who has all characters with their first weapons."""
    one = simfight.session()
    one.avatar.setdefault("name", "P")
    for role, data in characters.everybody().items():
        one.relics.levels[role] = {place: int(place in relics.AT_FIRST) for place in relics.FIELDS}
        one.characters.equips[role] = {slot: f"{role} {slot}" for slot in ("kinetic", "energy")}
        for slot, weapon in (("kinetic", "Slot1Weapon"), ("energy", "Slot2Weapon")):
            one.weapons[f"{role} {slot}"] = gate.weapon_record(f"{role} {slot}", data[weapon], 0)
    return one


class Solo(unittest.TestCase):
    def setUp(self):
        self.one = player()
        self.me, self.props = self.one.strikes, {}
        self.one.set_props = lambda eid, props: self.props.update(props)
        self.one.set_map = lambda eid, name, value: self.props.__setitem__(name, dict(value))
        self.one.set_attr = lambda eid, path, value, *kind: self.props.setdefault(path[0], {}).__setitem__(path[-1], value)
        self.gone = []

        def start(strike, others=()):
            self.gone.append((strike, [bot.role for bot in self.me.company]))
            yield 0.0
        self.me.start = start

    def begin(self, strike=PIT):
        self.me.match(strike, False, solo=True)
        next(self.me.plan)
        next(self.me.plan)
        return self.me.room

    def test_the_room_has_his_own_characters(self):
        room = self.begin()
        self.assertEqual(len(room.bots), matches.size(PIT) - 1)
        drawn = [bot.role for bot in room.bots]
        self.assertEqual(len(set(drawn)), len(drawn))
        self.assertNotIn(self.one.characters.role, drawn)
        self.assertEqual(set(self.props["Match_roleDict"]), {self.one.avatar_id.decode(), *(bot.eid.decode() for bot in room.bots)})
        self.assertEqual([self.props["Match_roleDict"][bot.eid.decode()]["uid"] for bot in room.bots], [""] * len(drawn))

    def test_another_one_for_a_bot_and_off(self):
        room, role = self.begin(), self.one.characters.role
        bot = room.bots[0].eid.decode()
        self.one.solo_said(json.dumps({"bot": bot, "role": role}))  # also the one that he is himself
        self.assertEqual(self.props["Match_roleDict"][bot]["roleID"], role)
        self.one.solo_said(json.dumps({"bot": bot, "role": "h999"}))
        self.assertEqual(room.bots[0].role, role)
        self.assertEqual(self.gone, [])
        self.one.cs_Gameplay__ChoseRoleOperate(b"", 1)
        list(self.me.plan)
        self.assertEqual(self.gone, [(PIT, [one.role for one in room.bots])])
        self.assertIsNone(self.me.room)

    def test_the_clock(self):
        room = self.begin()
        self.one.cs_Match__PauseChoseRoleTimer(b"", True)
        room.paused -= 100
        room.until -= 100
        self.assertFalse(room.over)
        self.one.cs_Match__PauseChoseRoleTimer(b"", False)
        self.assertAlmostEqual(self.props["Match_confirmTime"], time.time(), delta=2)
        self.assertFalse(room.over)
        room.until -= doubles.CHOICE + 1
        self.assertTrue(room.over)

    def test_the_door(self):
        self.begin()
        self.one.cs_Match__QuitOnRoleChose(b"")
        self.assertIsNone(self.me.room)
        self.assertIsNone(self.me.plan)
        self.assertEqual(self.gone, [])

    def test_names(self):
        self.one.solo_said(json.dumps({"names": {"h102": "Ikora", "h103": 3}, "start": PIT}))
        next(self.me.plan)
        self.assertEqual(self.me.room.title("h102"), "[Bot]Ikora")
        self.assertIsNone(self.me.room.title("h103"))

    def test_where_the_button_is(self):
        places = doubles.places()
        self.assertIn(PIT, places)
        self.assertIn(RANDOM, places)
        for one in places:
            self.assertFalse(strikes.game(one), one)
        self.assertNotIn("lightkeeper:places", json.dumps(doubles.filled(doubles.tree(), "1,2")))

    def test_start_matchmaking_is_as_before(self):
        self.me.match(PIT, True)
        next(self.me.plan)
        self.assertIsNone(self.me.room)


class Build(unittest.TestCase):
    def setUp(self):
        self.one = player()
        self.bot = doubles.Double(self.one, "[Bot]Marlow")

    def packed(self, role):
        self.bot.become(role)
        return self.bot.pack()

    def test_everybody_can_come(self):
        self.assertGreater(len(doubles.unlocked(self.one)), 20)
        for role in doubles.unlocked(self.one):
            own = self.packed(role)
            self.assertEqual(own.gun, doubles.weapon_of(self.one, role)["weaponID"])
            every, (least, most), rest = own.pace
            self.assertTrue(every > 0 and 1 <= least <= most and rest >= 0, (role, own.pace))
            self.assertGreater(own.health["hp"], 0)
            bot = bots.Bot(self.one, own.name, own.role, None, (0.0, 0.0, 0.0), 0.0, own)
            self.assertEqual(bot.avatar_id, own.eid)
            self.assertEqual(bot.others.public["Equip_showWeaponItems"]["kinetic"]["weaponID"], own.gun)
            self.assertEqual(bot.others.public["Dress_dressData"], self.one.wardrobe.look(role))

    def test_a_better_weapon_hits_harder(self):
        role = next(role for role in doubles.unlocked(self.one) if role != self.one.characters.role)
        weapon = doubles.weapon_of(self.one, role)
        weak = self.packed(role).force("", 5.0)
        with patch.object(combat, "better", lambda one: 3.0 * (one["weaponID"] == weapon["weaponID"])):
            strong = self.packed(role).force("", 5.0)
        self.assertGreater(strong, weak)


if __name__ == "__main__":
    unittest.main()
