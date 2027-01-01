"""What the moderators are told about changed games (server/watch.py): python -I tools/test_watch.py"""
import os
import sys
import unittest
from unittest import mock

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from simfight import gate  # noqa: E402

import combat  # noqa: E402
import players  # noqa: E402
import prologue  # noqa: E402
import rewards  # noqa: E402
import watch  # noqa: E402


class Watched(unittest.TestCase):
    def setUp(self):
        gate.DB.data.update(players={one: {"name": name, "salt": "", "pass": "", "recovery": "", "keys": [], "first": 0} for one, name in (("a", "Ana"), ("b", "Ben"))}, watch={}, reports=[])
        gate.DB.data["avatars"] = {"7": {"roleid": "7", "name": "Nova", "owner": "a"}}
        self.ana, self.ben = players.Player("a"), players.Player("b")
        for patch in (mock.patch.object(gate.DB, "soon"), mock.patch.object(gate.DB, "save"), mock.patch.dict(players.here, {"a": self.ana}, clear=True)):
            patch.start()
            self.addCleanup(patch.stop)

    def list(self):
        return players.command({"do": "reports"}, players.HOST)["reports"]

    def shoot(self, guest, weapon, each, seconds=60, faster=0.0, form=None, lag=0.0):
        """One shot after the other, `each` seconds apart. lag: they arrive together, every so many seconds."""
        now = [100.0]
        session = mock.Mock(guest=guest, ammo={"energy": ["W", weapon, 10, 500]})
        session.abilities.form, session.handling.sent = form, {"incFireSpeed@add@Arms@energy": faster, "incFireSpeed@add@Arms@kinetic": 50.0, "reloadTime@add@Arms@energy": 9.0}
        one = watch.Watch(session)
        with mock.patch.object(watch.time, "monotonic", lambda: now[0]):
            for n in range(int(seconds / each)):
                at = 100 + n * each
                now[0] = at if not lag else 100 + (at - 100) // lag * lag + lag
                one.shot("energy")

    def test_as_fast_as_the_web_says(self):
        fury = next(k for k, row in combat.table("WeaponData").items() if row.get("itemID") == 30002103)
        self.assertEqual(round(watch.pace(fury) * 60), 390)

    def test_every_weapon_at_its_own_speed(self):
        guns = [k for k, row in combat.table("WeaponData").items() if row.get("itemID") and combat.weapon(k)[0]]
        self.assertGreater(len(guns), 100)
        for weapon in guns:
            for lag in 0.0, 8.0:
                self.shoot(self.ana, weapon, 1 / watch.pace(weapon), lag=lag)
            self.shoot(self.ana, weapon, 1 / watch.pace(weapon) / 2, faster=1.0)  # with perks twice as fast
        self.assertEqual(self.list(), [])

    def test_fires_too_fast(self):
        sniper = next(k for k, row in combat.table("WeaponData").items() if row.get("gunType") == 10 and row.get("itemID"))
        self.shoot(self.ana, sniper, 1 / watch.pace(sniper) / 5, form={})  # no Super
        row, = self.list()
        self.assertEqual((row["who"], row["account"], row["by"]), ("Nova", "Ana", "the server"))
        self.assertIn("than the weapon can", row["why"])
        self.assertAlmostEqual(gate.DB.data["watch"]["a"]["fire"]["worst"], watch.pace(sniper) * 60 * 5, delta=40)
        times = gate.DB.data["watch"]["a"]["fire"]["times"]
        self.assertTrue(1 <= times <= 20, times)  # one each time and not one for each bullet
        gate.DB.data["watch"] = {}
        self.shoot(self.ana, sniper, 1 / watch.pace(sniper) / 5, form={"keepEnergy": 5})
        self.assertEqual(self.list(), [])

    def test_empty_magazine(self):
        session = mock.Mock(guest=self.ana, ammo={"energy": ["W", "aw10a03", 4, 20]}, magazine=lambda slot: 4)
        session.abilities.form = None
        one = watch.Watch(session)
        for _ in range(10):  # a few too many each time, and then he has reloaded
            for loaded in 4, 3, 2, 1, *[0] * 14:
                session.ammo["energy"][2] = loaded
                one.spends("energy")
        self.assertEqual(self.list(), [])
        for _ in range(30):
            one.spends("energy")
        row, = self.list()
        self.assertIn("empty magazine: 2 times", row["why"])

    def test_too_far_away(self):
        one = watch.Watch(mock.Mock(guest=self.ana, position=(0.0, 0.0, 0.0)))
        for _ in range(20):
            for away in 240.0, 900.0, 900.0, 900.0, 900.0:  # a sniper rifle, and some late hits after a journey
                one.reaches("aw10a03", (away, 0.0, 0.0))
        one.session.arrived = False  # carried away in the middle of a burst
        for _ in range(20):
            one.reaches("aw10a03", (0.0, 0.0, 900.0))
        one.session.arrived = True
        self.assertEqual(self.list(), [])
        for _ in range(5):
            one.reaches("aw10a03", (0.0, 0.0, 900.0))
        row, = self.list()
        self.assertIn("at worst 900", row["why"])

    def test_nowhere(self):
        session, now = mock.Mock(guest=self.ana, position=None), [5.0]
        one = watch.Watch(session)
        for _ in range(20):
            one.reaches("aw10a03", (0.0, 0.0, 900.0))  # he has no place yet
        self.assertEqual(self.list(), [])
        with mock.patch.object(watch.time, "monotonic", lambda: now[0]):
            for n in range(150):
                now[0] = 5.0 + n / 10
                one.nowhere()
        row, = self.list()
        self.assertIn("cannot be: 2 times", row["why"])

    def test_not_the_host(self):
        self.shoot(players.HOST, "aw10a03", 0.01)
        self.shoot(None, "aw10a03", 0.01)
        self.assertEqual(gate.DB.data["watch"], {})

    def test_claims(self):
        one = watch.Watch(mock.Mock(guest=self.ana))
        most = prologue.MOST_PELLETS, prologue.MOST_BURSTS
        for pellets, bursts in ((None, None), ({"m": [[0]] * most[0]}, [[["x", 10], []]]), ({"m": 5}, {})):
            one.hits(pellets, bursts, *most)
        self.assertEqual(self.list(), [])
        one.hits({"m": [[0]] * 500}, None, *most)
        one.hits(None, [[["x", 10 ** 6], []]], *most)
        self.assertIn("2 times, at worst 1000000", self.list()[0]["why"])

    def test_put_out(self):
        with mock.patch.dict(players.paused, clear=True):
            players.too_much(self.ana, "x")
        self.assertIn("was put out", self.list()[0]["why"])

    def test_leaves_room_for_the_players(self):
        gate.DB.data["reports"] = [{"time": n, "by": "B", "by id": "1", "who": "W", "account": "Ben", "why": "", "lines": []} for n in range(50)]
        for kind in watch.KINDS:
            for player in (self.ana, self.ben):
                watch.seen(player, kind)
        found = self.list()
        self.assertEqual((len(found), sum(one["by"] == "the server" for one in found)), (20, watch.SHOWN))
        self.assertEqual([one["time"] for one in found], sorted(one["time"] for one in found))
        self.assertIn("more hits than one shot", players.spoken("/reports", players.HOST))

    def test_gifts(self):
        gate.DB.data["players"]["b"]["role"] = "moderator"
        gate.DB.data["acts"] = []
        wish = {"do": "give", "who": "Ana", "item": "2200001", "number": 3}
        with mock.patch.dict(players.here, {"b": self.ben}):
            self.assertIn("error", players.command(wish, self.ben))  # a moderator may not
            weapon = next(str(item) for item, (_, bag, _) in rewards.items().items() if bag == rewards.WEAPON)
            for bad in {"item": "6"}, {"item": "x"}, {"item": None}, {"number": 0}, {"number": True}, {"number": 10 ** 9}, {"item": weapon, "number": 21}, {"character": "Nobody"}:
                self.assertIn("error", players.command({**wish, **bad}, players.HOST), bad)
            self.assertNotIn("letters", gate.DB.data["avatars"]["7"])
            gate.DB.data["players"]["b"]["role"] = "admin"
            self.assertEqual(players.command(wish, self.ben), {"done": True})
        letter, = gate.DB.data["avatars"]["7"]["letters"].values()
        self.assertEqual(letter["items"], {"2200001": 3})
        self.assertTrue(letter["from"])
        self.assertEqual([(one["by"], one["do"], one["who"]) for one in gate.DB.data["acts"]], [("Ben", "give", "Ana")])

    def test_a_gift_cannot_be_hidden(self):
        gate.DB.data["acts"] = []
        ask = lambda **wish: players.command({"who": "Ana", **wish}, players.HOST)
        with mock.patch.multiple(players, ACTS=5, UNOPENED=3):
            ask(do="give", item="2200001")
            for _ in range(5):
                ask(do="mute"), ask(do="unmute")
            done = [one["do"] for one in gate.DB.data["acts"]]
            self.assertEqual((done.count("give"), len(done)), (1, 6))  # the mutes have only pushed out each other
            ask(do="give", item="2200001"), ask(do="give", item="2200001")
            self.assertIn("error", ask(do="give", item="2200001"))  # enough of them wait
            avatar = gate.DB.data["avatars"]["7"]
            avatar["mail"] = {next(iter(avatar["letters"])): {"sent": 1, "states": ["rewarded"]}}
            self.assertEqual(ask(do="give", item="2200001"), {"done": True})

    def test_for_an_admin_on_discord(self):
        gate.DB.data["acts"] = []
        gate.DB.data["players"]["b"]["role"] = "admin"
        self.assertIn("error", players.command({"do": "invite", "for": "boss 30"}, players.HOST))  # only the host himself
        self.assertIn("error", players.command({"do": "ban", "who": "Ben", "for": "boss 30"}, players.HOST))  # an admin
        self.assertEqual(players.command({"do": "mute", "who": "Ana", "for": "boss 30"}, players.HOST), {"done": True})
        self.assertEqual(gate.DB.data["acts"][0]["by"], "Discord: boss 30")


if __name__ == "__main__":
    unittest.main()
