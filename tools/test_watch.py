"""What the moderators are told about changed games (server/watch.py): python -I tools/test_watch.py"""
import os
import sys
import unittest
from unittest import mock

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from simfight import gate  # noqa: E402

import players  # noqa: E402
import prologue  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()
