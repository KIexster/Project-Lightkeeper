"""What the moderators are told about changed games (server/watch.py): python -I tools/test_watch.py"""
import os
import sys
import unittest
from unittest import mock

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from simfight import gate  # noqa: E402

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

    def shoot(self, guest, each, seconds=25):
        now, one = [100.0], watch.Watch(mock.Mock(guest=guest))
        with mock.patch.object(watch.time, "monotonic", lambda: now[0]):
            one.since = now[0]
            while now[0] < 100 + seconds:
                one.shot()
                now[0] += each

    def test_fires_too_fast(self):
        self.shoot(self.ana, 60 / 900)  # a fast automatic rifle
        self.assertEqual(self.list(), [])
        self.shoot(self.ana, 0.01)
        row, = self.list()
        self.assertEqual((row["who"], row["account"], row["by"]), ("Nova", "Ana", "the server"))
        self.assertIn("2 times", row["why"])
        self.assertIn("at worst 1", row["why"])

    def test_not_the_host(self):
        self.shoot(players.HOST, 0.01)
        self.shoot(None, 0.01)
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
        self.assertEqual([(one["by"], one["do"], one["who"]) for one in gate.DB.data["acts"]], [("Ben", "give", "Ana")])

    def test_for_an_admin_on_discord(self):
        gate.DB.data["acts"] = []
        gate.DB.data["players"]["b"]["role"] = "admin"
        self.assertIn("error", players.command({"do": "invite", "for": "boss 30"}, players.HOST))  # only the host himself
        self.assertIn("error", players.command({"do": "ban", "who": "Ben", "for": "boss 30"}, players.HOST))  # an admin
        self.assertEqual(players.command({"do": "mute", "who": "Ana", "for": "boss 30"}, players.HOST), {"done": True})
        self.assertEqual(gate.DB.data["acts"][0]["by"], "Discord: boss 30")


if __name__ == "__main__":
    unittest.main()
