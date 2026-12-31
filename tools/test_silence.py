"""When the server closes the session of a client that says nothing (server/gate.py), without the game: python -I tools/test_silence.py. Needs your own
runtime/tables, see simfight.py."""
import asyncio
import os
import sys
import types
import unittest
from unittest.mock import patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
import simfight  # noqa: E402
import gate  # noqa: E402


class Silence(unittest.TestCase):
    def setUp(self):
        self.me = simfight.session()
        self.me.avatar_id, self.me.arrived, self.me.settled = b"a" * 16, True, True

    def after(self, seconds):
        return self.me.gone(self.me.last_seen + seconds)

    def test_who_plays(self):
        self.assertEqual([self.after(seconds) for seconds in (1, 119, 121)], [False, False, True])

    def test_who_loads_a_place_has_more_time(self):
        for arrived, settled in ((False, False), (True, False)):
            self.me.arrived, self.me.settled = arrived, settled
            self.assertEqual([self.after(seconds) for seconds in (121, 599, 601)], [False, False, True])

    def test_who_has_no_character_yet(self):
        self.me.avatar_id = None
        self.me.arrived = self.me.settled = False
        self.assertTrue(self.after(121))

    def test_the_server_closes_only_one_of_them(self):
        """The loop itself, with two clients that have been silent for three minutes."""
        proto = gate.GateUdp.__new__(gate.GateUdp)
        other = simfight.session()
        other.avatar_id, other.arrived, other.settled = b"b" * 16, False, False
        proto.sessions = {1: self.me, 2: other}
        proto.transport = types.SimpleNamespace(sendto=lambda *args: None)
        for one in proto.sessions.values():
            one.proto, one.last_seen = proto, gate.time.monotonic() - 180

        async def some_time():
            task = asyncio.get_running_loop().create_task(proto.ticker())
            await asyncio.sleep(0.35)
            task.cancel()
        with patch.object(gate.DB, "due", 0):
            asyncio.run(some_time())
        self.assertEqual([*proto.sessions], [2])


if __name__ == "__main__":
    unittest.main()
