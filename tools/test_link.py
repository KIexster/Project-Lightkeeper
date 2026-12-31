"""What the client sends in pieces (server/gate.py, KCP segments and their groups)."""
import os
import struct
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
sys.dont_write_bytecode = True
import gate  # noqa: E402

CONV = bytes.fromhex("7e1b9fa8")


def pieces(cmd, group, segment, count):
    """As the client sends a large segment: `count` pieces of one length, and mostly one that is all of them XORed. The low digit of cmd is how many there are."""
    size = -(-len(segment) // count)
    parts = [segment[i * size:(i + 1) * size].ljust(size, b"\0") for i in range(count)]
    spare = bytes(size)
    for part in parts:
        spare = bytes(a ^ b for a, b in zip(spare, part))
    return [CONV + struct.pack("<BHH", cmd, group, 0x80 | i) + part for i, part in enumerate([*parts, spare][:cmd & 0x0F])]


class Pieces(unittest.TestCase):
    def setUp(self):
        self.one = gate.GateSession(types.SimpleNamespace(sessions={}), ("127.0.0.1", 1), bytes([127, 0, 0, 1, 0, 1]))
        self.heard, self.sent = [], []
        self.one.message, self.one.send_raw, self.one.log = self.heard.append, self.sent.append, lambda *args: None

    def test_a_message_in_pieces(self):
        """0x82 and 0x83 were not known: no answer, and the client gave up the connection after 15 tries."""
        for number, (cmd, count, length) in enumerate(((0x82, 2, 740), (0x83, 2, 864), (0x84, 3, 1000), (0x85, 4, 1300), (0x87, 6, 1300))):
            with self.subTest(hex(cmd)):
                text = os.urandom(length)
                segment = CONV + struct.pack("<BBHIIII", gate.PUSH, 0, 128, 5, number, 0, length) + text
                for piece in pieces(cmd, number + 1, segment, count):
                    self.one.datagram(piece)
                self.assertEqual(self.heard[number:], [text])
                self.assertTrue(self.sent)


if __name__ == "__main__":
    unittest.main()
