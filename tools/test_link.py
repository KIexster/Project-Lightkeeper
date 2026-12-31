"""What the client sends in pieces (server/gate.py, KCP segments and their groups)."""
import base64
import os
import struct
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
sys.dont_write_bytecode = True
import gate  # noqa: E402

CONV = bytes.fromhex("7e1b9fa8")
# Three pieces as the game sent them: 780 characters by chance, which our own test had asked it for. They are encrypted, so only the length is known
REAL = [base64.b64decode(piece) for piece in (
    "PhuPqILfAQCAAD4bj6hRAIAAJaqsC0gAAAAlAQAAxwIAAJUEOCe41AsLWiGyvqybHVq5oG8rFz01+U2kbPGFRNLp2Y4nRCYuEa7+OfKu03hPDmYt/V5FGBJwYMjJtNg/LI+ROhBlRAZN"
    "bitCNvNXDiVEImk5cQ/JSErjfRXb6X0/RNgKF0UHvB83WxFTYDc3Q5i4aFOXhnQpQDSLbiEGHFfft6WMpgC9ulqkKZb5L/mYiNB77nCFb1p5VQ/g/SO/19qgHp+kNDKCriv+NrkRzKW3"
    "WuxXX+fPZgXbaHOqiCHavaNMKIKB16oGdnweluLibmPmNjJCSUQp0dlJiTTao/A+cnskULWzxOes/EskFAQAIQ2QFKDvIhUDFmJdqBni2i2ARpOXHQQr9DiiSonSORwfviP5/O/LC+li"
    "zp3Zewg9SpfEgemjZHAqWCikLpCClJeXlMXYhYjOQFySMSUl6ecrq1fwKWaX50hYS/j2pmTEqLf0hqkNwIUI",
    "PhuPqILfAQCBACBKpTZ/xoq6KLp6jMrSzO0zxHXZTMPwghvJXQ1s7CJbdGMm/Zh+m3ExVACd01khRD2wHXycX7EifG+9ick9bnGhU4CJGKy/LbGLezVnpVzpbGq93ZhyZG++rLjyIFzo"
    "MwMocEnTrz5SYtYrDOJ/eqY1E9FwIbwBuyxn+gEmKCNjKiRlifQDDoSRf1UjRK6UdlRqpmU/vTvM5Fx2q37jzWwMsBKR7KQgjpDpP4bX3ad2uF1W6EMstAefQJmtPS8PMKFRfR6uktBC"
    "Fr2FWTebErlcTCv1VyfE8jR0LIVpWe/4UROkcCtPDb8kPJkKzzW/etvgs/aXDgt+fqSAeed1RtFj02ocK4K78Biqpg+7H1NUcL+l02N21Dhyp51JssEKceHmY2Cg5ZSStfdLrXXkRO1k"
    "bWSZeWF+Fr9Pqc3HDm2/C6QDKGvAehTOssg789vJzq/SepF2W1z3j29o4f1zOCochq0g5dzc7c+UJ/25ZCUA",
    "PhuPqILfAQCCAB5RKp4uxgq6DRDWh4LSzO0WxXXZi8Hwgo7NZSrUOClQLkKUQzTlhiuI9G+2xGQUvXAUcY0ZG2PLpeGaze8Tf99fanIny9TwI9emhmsivU6ZDKJ0aUBNSOAvlqiXZFql"
    "XShqRrqEoRsWQL8Sfe22MuzWbsSryME+//Rt7UQhlDxUcTU26cM0TRwpFwa0wtq9NmDhyEQ5oWwTU/n6DX5edzaomYRow124BkCS0fZSsv0P7VK2FWCTY90/XgYJCR2NnoqvS6e/XnX1"
    "TFHSBtBUdLyHJFhf3wYeT5c4BAfojkX+J2+65smtY9zCCqtIhnGWqwKpOsJNrftADN+kKVLGgjbPLyE4P4a70RU6sq9UPUZXZt34e3qUDhXy4Q7er8UhhdlEKely3IiNC9SyUZovTwQG"
    "o/lAAmlDXCiLKCRkah2VU4ynBvtC7oNZJg3jdlMHjvNAS7RTsrvcJDiYyJvk32JEzVXWQ7gYRXhgoVS0pKAI")]


def pieces(group, segment, count):
    """As the client sends a large segment: `count` pieces of one length, and a spare one that is all of them XORed."""
    size = -(-len(segment) // count)
    parts = [segment[i * size:(i + 1) * size].ljust(size, b"\0") for i in range(count)]
    spare = bytes(size)
    for part in parts:
        spare = bytes(a ^ b for a, b in zip(spare, part))
    return [CONV + struct.pack(">H", 0x8000 | len(segment)) + struct.pack("<HH", group, 0x80 | i) + part for i, part in enumerate([*parts, spare])]


class Pieces(unittest.TestCase):
    def setUp(self):
        self.one = gate.GateSession(types.SimpleNamespace(sessions={}), ("127.0.0.1", 1), bytes([127, 0, 0, 1, 0, 1]))
        self.heard, self.sent = [], []
        self.one.message, self.one.send_raw, self.one.log = self.heard.append, self.sent.append, lambda *args: None
        self.number = 0

    def says(self, length, count, order=lambda those: those):
        """The client says so much; returns whether the server has got it, and has answered."""
        text = os.urandom(length)
        segment = CONV + struct.pack("<BBHIIII", gate.PUSH, 0, 128, 5, self.number, 0, length) + text
        self.number += 1
        self.sent.clear()
        for piece in order(pieces(self.number, segment, count)):
            self.one.datagram(piece)
        return self.heard[self.number - 1:] == [text] and bool(self.sent)

    def test_the_head_of_a_real_piece(self):
        """The first bytes of three pieces of one message, as the game sent them: 711 bytes and the 24 before them."""
        for number, text in enumerate(("82df01008000", "82df01008100", "82df01008200")):
            self.assertEqual(pieces(1, bytes(735), 2)[number][4:10].hex(), text)
        self.assertEqual({len(piece) for piece in pieces(1, bytes(735), 2)}, {378})

    def test_real_pieces(self):
        """All of them, and any two of them, give the same message."""
        for lost in range(4):
            self.setUp()
            self.one.rcv_nxt = 72  # its number
            for i, piece in enumerate(REAL):
                if i != lost:
                    self.one.datagram(piece)
            self.assertEqual([len(text) for text in self.heard], [711])
            first = self.heard[0] if not lost else first
            self.assertEqual((self.heard[0], self.one.rcv_nxt), (first, 73))

    def test_a_message_in_pieces(self):
        """The server read the length as a command and looked for the number in the wrong place: no answer, and the client gave up after 15 tries."""
        for length, count in ((711, 2), (864, 2), (1000, 2), (1300, 2), (1300, 3), (1380, 4)):
            with self.subTest(length=length, count=count):
                self.assertTrue(self.says(length, count))

    def test_one_is_lost(self):
        for lost in range(3):
            with self.subTest(lost=lost):
                self.assertTrue(self.says(900, 2, lambda those: those[:lost] + those[lost + 1:]))

    def test_the_wrong_way_round(self):
        self.assertTrue(self.says(900, 3, lambda those: those[::-1]))

    def test_two_are_lost(self):
        self.assertFalse(self.says(900, 3, lambda those: those[2:]))


if __name__ == "__main__":
    unittest.main()
