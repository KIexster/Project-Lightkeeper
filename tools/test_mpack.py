# test_mpack.py: round-trip coverage for the small msgpack subset used by server/mpack.py.
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'server'))
import mpack  # noqa: E402


class MpackTest(unittest.TestCase):
    def round_trip(self, value, expected=None):
        decoded = mpack.unpack(mpack.pack(value))
        self.assertEqual(decoded, value if expected is None else expected)

    def test_nil_bool_and_float(self):
        for value in (None, True, False, 0.0, -1.25, 1234567.890123):
            with self.subTest(value=value):
                self.round_trip(value)

    def test_integer_boundaries(self):
        values = (
            -2 ** 63, -(2 ** 32), -(2 ** 31), -(2 ** 16), -(2 ** 8),
            -33, -32, -1, 0, 127, 128, 255, 256, 65535, 65536,
            2 ** 32 - 1, 2 ** 32, 2 ** 63 - 1,
        )
        for value in values:
            with self.subTest(value=value):
                self.round_trip(value)

    def test_text_boundaries(self):
        for length in (0, 31, 32, 255, 256, 65535, 65536):
            with self.subTest(length=length):
                self.round_trip("x" * length)

    def test_binary_boundaries(self):
        for length in (0, 31, 32, 255, 256, 65535, 65536):
            with self.subTest(length=length):
                self.round_trip(bytes((i & 255) for i in range(length)))

    def test_array_boundaries(self):
        for length in (15, 16):
            with self.subTest(length=length):
                self.round_trip(list(range(length)))

    def test_map_boundaries(self):
        for length in (15, 16):
            value = {str(i): i for i in range(length)}
            with self.subTest(length=length):
                self.round_trip(value)

    def test_nested_values(self):
        value = {
            "none": None,
            "bool": [True, False],
            "array": [0, 127, 128, 65536, {"text": "nested", "bytes": b"\0\1\2"}],
            "dict": {str(i): [i, -i] for i in range(16)},
        }
        self.round_trip(value)


if __name__ == '__main__':
    unittest.main()
