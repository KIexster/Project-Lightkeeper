"""The hourly copies of the save (server/keep.py): python -I tools/test_keep.py. The names and keys in here are made up."""
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import keep  # noqa: E402

START = time.mktime((2026, 12, 1, 0, 30, 0, 0, 0, -1))


class Copies(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.save, self.key = os.path.join(box.name, "gate_db.json"), os.path.join(box.name, "door.key")
        self.place = keep.folder(self.save, box.name)
        self.runtime = box.name
        self.write(self.key, "key")

    def write(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def read(self, path):
        with open(path, encoding="utf-8") as f:
            return f.read()

    def hours(self, count):
        for hour in range(count):
            self.write(self.save, f"save {hour}")
            self.assertTrue(keep.copy(self.save, self.key, self.place, START + hour * 3600))

    def test_where(self):
        self.assertTrue(self.place.endswith(os.path.join("saves", "backups", "gate_db")))
        second = keep.folder(os.path.join(self.runtime, "saves", "Year 2.json"), self.runtime)
        self.assertTrue(second.endswith(os.path.join("saves", "backups", "Year 2")))
        self.assertIsNone(keep.folder(os.path.join(self.runtime, "elsewhere", "x.json"), self.runtime))

    def test_a_copy_with_its_key(self):
        self.write(self.save, "one")
        made = keep.copy(self.save, self.key, self.place, START)
        self.assertEqual((self.read(made), self.read(made[:-5] + ".key")), ("one", "key"))
        self.assertEqual(os.path.basename(made), "2026-12-01 00.30.00 (hourly).json")

    def test_with_the_friends(self):
        social = os.path.join(self.runtime, "social", "gate_db.json")
        self.write(self.save, "one")
        self.write(social, "friends")
        made = keep.copy(self.save, self.key, self.place, START)
        self.assertEqual(self.read(made[:-5] + ".social"), "friends")
        self.assertIsNone(keep.copy(self.save, self.key, self.place, START + 3600))
        self.write(social, "more friends")  # only they have changed
        self.assertTrue(keep.copy(self.save, self.key, self.place, START + 7200))
        self.hours(24 * 12)
        self.assertEqual(len([name for name in os.listdir(self.place) if name.endswith(".social")]), len(keep.ours(self.place)))

    def test_nothing_new(self):
        self.write(self.save, "one")
        keep.copy(self.save, self.key, self.place, START)
        self.assertIsNone(keep.copy(self.save, self.key, self.place, START + 3600))
        self.assertEqual(len(os.listdir(self.place)), 2)

    def test_what_stays(self):
        self.hours(24 * 12)
        names = keep.ours(self.place)
        self.assertEqual(names[:24], [time.strftime("%Y-%m-%d %H.%M.%S", time.localtime(START + h * 3600)) + keep.MARK for h in range(287, 263, -1)])
        self.assertEqual([name[:16] for name in names[24:]], [f"2026-12-{day:02} 23.30" for day in range(11, 4, -1)])
        self.assertEqual(sorted(os.listdir(self.place)), sorted(name + end for name in names for end in (".json", ".key")))

    def test_those_of_the_player_are_not_ours(self):
        for name in "2020-01-01 00.00.00.json", "2020-01-01 00.00.00 (2).json", "mine (hourly).json", "2020-01-01 00.00.00 (hourly) x.json", "2020-01-01 00.00.00.key":
            self.write(os.path.join(self.place, name), "mine")
        self.hours(60)
        self.assertEqual(sum(self.read(os.path.join(self.place, name)) == "mine" for name in os.listdir(self.place)), 5)


if __name__ == "__main__":
    unittest.main()
