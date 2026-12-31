"""The banner of a Pack in an activity, without the game: python -I tools/test_banner.py"""
import os
import sys
import types
import unittest

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
from simfight import clock, session  # noqa: E402
import banner  # noqa: E402

ROWS = {"100": {"1": 1}, "500": {"1": 1, "2": 6}, "400": {"1": 3, "2": 7}, "600": {"1": 4}, "200": {"1": 5}, "300": {"1": 2, "2": 5}}
BUFFS = {number: {step: {"hangarLevel": least} for step, least in steps.items()} for number, steps in ROWS.items()}
SIZES = {"1": {"levelLimit": [1, 3], "flagScale": 1.11}, "2": {"levelLimit": [4, 6], "flagScale": 1.44}, "3": {"levelLimit": [7, 0], "flagScale": 1.78}}
BASE, PLACE = b"B" * 16, (10.0, 0.0, 10.0)


class Banners(unittest.TestCase):
    def setUp(self):
        table = banner.combat.table
        banner.combat.table = lambda name: {"ClanNewBuffData": BUFFS, "ClanFlagSizeData": SIZES}.get(name) or table(name)
        self.addCleanup(setattr, banner.combat, "table", table)
        self.host, self.guest = (self.player(number) for number in (1, 2))
        for one in (self.host, self.guest):
            one.crew = types.SimpleNamespace(lead=self.host, members=lambda: [self.host, self.guest])
        self.sent, self.flag = {}, self.host.banner
        self.host.set_props = lambda eid, props: self.sent.setdefault(eid, {}).update(props)
        self.flag.eid, self.flag.place = BASE, PLACE

    def player(self, number, level=1):
        one = session()
        one.avatar_id, one.position = b"%016d" % number, PLACE
        one.avatar["roleid"], one.avatar["name"] = str(number), f"P{number}"
        one.pack = {"id": f"pack{number}", "name": f"Pack {number}", "hangar": level}
        one.clan = types.SimpleNamespace(state=lambda: one.pack)
        one.combat.full = {"hp": 100.0, "shield": 100.0}
        one.combat.life = {"hp": 50.0, "shield": 0.0}
        one.brought, one.more_ammo = [], lambda kind: one.brought.append(kind)
        return one

    def plant(self, who, offset=(1.0, 0.0, 0.0), direction=0.5):
        who.cs_ReqInsertFlag(BASE, offset, direction)
        return self.flag.pack

    def test_bonuses_grow_with_the_hangar(self):
        self.assertEqual(banner.bonuses(1), {100: 1, 500: 1})
        self.assertEqual(banner.bonuses(5), {100: 1, 200: 1, 300: 2, 400: 1, 500: 1, 600: 1})
        self.assertEqual(banner.bonuses(7), {100: 1, 200: 1, 300: 2, 400: 2, 500: 2, 600: 1})
        self.assertEqual([banner.scale(level) for level in (1, 4, 6, 7, 9)], [1.11, 1.44, 1.44, 1.78, 1.78])

    def test_plant(self):
        self.assertEqual(self.plant(self.guest), "pack2")
        shown = self.sent[BASE]
        self.assertEqual((shown["state"], shown["insertFlagGuildName"], shown["insertFlagAvatarName"], shown["buffs"]), (1, "Pack 2", "P2", {100: {"id": 100, "level": 1}, 500: {"id": 500, "level": 1}}))
        self.assertTrue(shown["hasInsertFlag"] and shown["insertFlagTime"])
        for one in (self.host, self.guest):
            self.assertEqual(one.traits.favored("harm"), 0.02)

    def test_refused(self):
        for offset, direction in ((None, 0.0), ((1, 2), 0.0), ((99.0, 0.0, 0.0), 0.0), ((1.0, "x", 0.0), 0.0), ((float("nan"), 0.0, 0.0), 0.0), ((0, 0, 0), None),
                                  ((0, 0, 0), float("inf"))):
            self.assertIsNone(self.plant(self.host, offset, direction))
        self.host.combat.dead = True
        self.assertIsNone(self.plant(self.host))
        self.host.combat.dead = False
        self.host.position = (50.0, 0.0, 10.0)
        self.assertIsNone(self.plant(self.host))
        self.host.position, self.host.pack = PLACE, None
        self.assertIsNone(self.plant(self.host))
        self.guest.cs_ReqInsertFlag(b"X" * 16, (0, 0, 0), 0.0)
        self.assertIsNone(self.flag.pack)

    def test_another_pack_takes_the_place(self):
        self.plant(self.host)
        clock[0] += 5
        self.assertEqual(self.plant(self.guest), "pack1")  # not higher
        self.guest.pack["hangar"] = 4
        self.assertEqual(self.plant(self.guest), "pack2")
        self.host.pack["hangar"] = 7
        self.assertEqual(self.plant(self.host), "pack2")  # still protected
        clock[0] += 3.1
        self.assertEqual(self.plant(self.host), "pack1")
        self.host.pack["hangar"] = 9
        clock[0] += 5
        self.plant(self.host)
        self.assertEqual(self.flag.level, 7)  # one's own stays

    def test_supply_once(self):
        self.guest.cs_ReqAcquireFlagBuff(BASE)
        self.assertEqual(self.guest.brought, [])  # there is no banner
        self.plant(self.host)
        self.guest.position = (90.0, 0.0, 0.0)
        self.guest.cs_ReqAcquireFlagBuff(BASE)
        self.assertEqual(self.guest.brought, [])
        self.guest.position = PLACE
        for _ in range(3):
            self.guest.cs_ReqAcquireFlagBuff(BASE)
        self.assertEqual((self.guest.brought, self.sent[BASE]["acquireAvatarIds"]), ([3], [self.guest.avatar_id.decode()]))

    def test_the_others_get_an_overshield(self):
        self.plant(self.host)
        self.flag.fallen(self.host)
        self.assertEqual(self.guest.overshield.now, 0)  # the Hangar is not that far
        self.flag.has = banner.bonuses(5)
        self.flag.fallen(self.host)
        self.assertEqual((self.host.overshield.now, self.guest.overshield.now), (0, 50.0))
        self.assertEqual(self.flag.heavy(), 1.2)

    def test_it_ends(self):
        self.plant(self.host)
        self.flag.tick(clock[0] + 1)
        self.flag.clear()
        clock[0] += 60
        self.assertEqual((self.guest.traits.favored("harm"), self.flag.heavy()), (0, 1.0))


if __name__ == "__main__":
    unittest.main()
