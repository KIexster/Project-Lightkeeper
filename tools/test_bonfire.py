"""The bonfire of the two evenings (server/bonfire.py): when it is there, and what the client gets. python -I tools/test_bonfire.py"""
import datetime
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import gate  # noqa: E402,F401 - first: the others need it
import bonfire  # noqa: E402


def at(*when):
    return datetime.datetime(*when).timestamp()


class Test(unittest.TestCase):
    def test_when(self):
        for when, wanted in (((2026, 12, 31, 21, 59), None), ((2026, 12, 31, 22), bonfire.READY), ((2026, 12, 31, 22, 45), bonfire.PREHEAT),
                             ((2026, 12, 31, 23, 58), bonfire.COUNTDOWN), ((2026, 12, 31, 23, 59, 30), bonfire.LAST), ((2027, 1, 1), bonfire.FIREWORKS),
                             ((2027, 1, 1, 0, 12), bonfire.FIREWORKS_END), ((2027, 1, 1, 0, 20), bonfire.BEFORE_END), ((2027, 1, 1, 0, 31), bonfire.END),
                             ((2027, 1, 1, 0, 40), None), ((2026, 12, 24, 23), bonfire.COUNTDOWN), ((2026, 12, 30, 23), None), ((2026, 12, 31, 0, 5), None)):
            with self.subTest(when=when):
                self.assertEqual((bonfire.stage(at(*when)) or {}).get("stage"), wanted)

    def test_the_board_counts_to_midnight(self):
        """The client adds a minute to what is left of the stage COUNTDOWN, so that ends a minute before midnight."""
        self.assertEqual(bonfire.stage(at(2026, 12, 31, 23, 10))["curStageEndTime"], at(2026, 12, 31, 23, 59))
        self.assertEqual(bonfire.stage(at(2026, 12, 31, 23, 59, 30))["curStageEndTime"], at(2027, 1, 1))

    def test_what_the_client_gets(self):
        told, now = [], [at(2026, 12, 31, 21)]
        session = types.SimpleNamespace(den=types.SimpleNamespace(data=b"den"), remove_entity=lambda eid: told.append("gone"),
                                        create_in_space=lambda cls, props, place: told.append((cls, props["stage"])) or b"fire",
                                        set_props=lambda eid, props: told.append(props))
        real, bonfire.time = bonfire.time, types.SimpleNamespace(time=lambda: now[0])
        self.addCleanup(setattr, bonfire, "time", real)
        fire = bonfire.Bonfire(session)
        fire.tick()
        self.assertEqual(told, [])
        now[0] = at(2026, 12, 31, 23, 58)
        fire.tick(), fire.tick()
        self.assertEqual(told, [(bonfire.ENTITY, bonfire.COUNTDOWN)])
        now[0] = at(2026, 12, 31, 23, 59)
        fire.tick()
        self.assertEqual(told[1:], [{"stage": bonfire.LAST, "curStageEndTime": at(2027, 1, 1)}])
        now[0] = at(2027, 1, 1)
        fire.tick()
        self.assertEqual((told[2]["stage"], told[2]["bonfireFlameState"]), (bonfire.FIREWORKS, bonfire.BIG))
        session.den.data = None  # he goes somewhere else
        fire.leave(), fire.tick()
        self.assertEqual(len(told), 3)
        session.den.data = b"den"
        fire.tick()
        now[0] = at(2027, 1, 1, 1)
        fire.tick(), fire.tick()
        self.assertEqual(told[3:], [(bonfire.ENTITY, bonfire.FIREWORKS), "gone"])


if __name__ == "__main__":
    unittest.main()
