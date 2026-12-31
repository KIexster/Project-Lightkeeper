"""The server stands still, and the links stay alive (gate.Heart), without the game: python -I tools/test_heart.py. Needs your own runtime/tables, see
simfight.py."""
import asyncio
import os
import socket
import struct
import sys
import time
import unittest
from unittest.mock import patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
import simfight  # noqa: E402
import gate  # noqa: E402

PREFIX = bytes([34, 86, 93, 193]) + struct.pack(">H", 4501)


class Heartbeat(unittest.TestCase):
    def play(self, still, over=False):
        """A client and the real gate over loopback; the server stands still for some seconds. What came in that time: [(when, bytes)]."""
        client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(client.close)
        client.bind(("127.0.0.1", 0))
        client.setblocking(False)

        async def run():
            transport, proto = await asyncio.get_running_loop().create_datagram_endpoint(gate.GateUdp, sock=gate.udp_socket("127.0.0.1", 0))
            me = simfight.session()
            me.proto, me.addr, me.prefix, me.rcv_nxt, me.over = proto, client.getsockname(), PREFIX, 7, over
            me.last_seen = me.last_tx = time.monotonic()
            proto.sessions[me.addr, PREFIX] = me
            with patch.object(me, "keepalive", lambda: None):  # only the thread speaks
                await asyncio.sleep(0.4)
                before, state = time.monotonic(), (me.last_tx, me.rcv_nxt, dict(me.snd_buf))
                time.sleep(still)
                self.assertEqual((me.last_tx, me.rcv_nxt, dict(me.snd_buf)), state)
                got = self.read(client)
                await asyncio.sleep(1.2)
                self.read(client)  # one may have been on its way
                await asyncio.sleep(1.2)
                after = self.read(client)
            transport.close()
            await asyncio.sleep(0.1)
            proto.heart.join(2)
            self.assertFalse(proto.heart.is_alive())
            self.assertGreater(time.monotonic(), before)
            return me, got, after
        with patch.object(gate.DB, "due", 0), patch.object(gate, "time", time):  # simfight has a clock of its own, which stands still
            return asyncio.run(run())

    @staticmethod
    def read(client):
        got = []
        while True:
            try:
                got.append(client.recv(2048))
            except BlockingIOError:
                return got

    def test_it_speaks_while_the_server_stands_still(self):
        me, got, after = self.play(4)
        self.assertGreaterEqual(len(got), 3)
        for one in got:
            self.assertEqual(one[:6], PREFIX)
            conv, cmd, _, _, _, sn, una, size = struct.unpack("<IBBHIIII", one[6:30])
            self.assertEqual((conv, cmd, sn, una, size, len(one)), (gate.CONV_C, gate.ACK, 6, 7, 0, 30))  # what keepalive() sends
        self.assertEqual(after, [])  # the server is back

    def test_an_error_does_not_end_it(self):
        pump, turns = gate.Heart.pump, []

        def broken(heart):
            turns.append(1)
            if len(turns) == 1:
                raise RuntimeError("broken")
            pump(heart)
        with patch.object(gate.Heart, "pump", broken):
            self.assertGreaterEqual(len(self.play(4)[1]), 2)

    def test_not_for_a_short_moment(self):
        self.assertEqual(self.play(0.8)[1:], ([], []))

    def test_not_to_who_has_been_replaced(self):
        self.assertEqual(self.play(3, over=True)[1:], ([], []))


if __name__ == "__main__":
    unittest.main()
