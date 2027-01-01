"""What an open server reads beforehand (server/warm.py): python -I tools/test_warm.py"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import gate  # noqa: E402,F401  (first: the others need it whole)
import warm  # noqa: E402


class Warm(unittest.IsolatedAsyncioTestCase):
    async def test_reads_all_and_keeps_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            os.mkdir(os.path.join(folder, "more"))
            for name, size in ("a.json", 3 << 20), ("more/b.json", 5), ("c.json", 0):
                with open(os.path.join(folder, name), "wb") as f:
                    f.write(bytes(size))
            self.assertEqual(warm.read([folder, os.path.join(folder, "not there")]), (3 << 20) + 5)

    async def test_says_so(self):
        said, before = [], warm.read
        self.addCleanup(setattr, warm, "read", before)
        warm.read = lambda folders: 7 << 20
        await warm.up(said.append)
        self.assertIn("7 MB", said[0])


if __name__ == "__main__":
    unittest.main()
