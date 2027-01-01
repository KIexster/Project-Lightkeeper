"""Many come in at once (gate.Turns), and nothing of who has left stays in memory because of a timer (haven.Haven.leave)."""
import asyncio
import os
import sys
import time
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import gate  # noqa: E402
import haven  # noqa: E402


class Turns(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.turns, self.came = gate.Turns(), []
        self.turns.PAUSE, self.turns.LONGEST = 0.05, 2

    def one(self, name):
        class Session:
            over = ended = False
        session = Session()
        session.ask = lambda: self.turns.take(session, lambda: self.came.append((name, time.monotonic())))
        return session

    async def test_one_after_the_other(self):
        those = [self.one(n) for n in range(6)]
        those[0].ask()
        for one in those[1:]:
            one.ask()
            one.ask()  # twice is once
        self.assertEqual([name for name, _ in self.came], [0])  # who finds nobody before him comes in at once
        await asyncio.sleep(0.6)
        self.assertEqual([name for name, _ in self.came], [0, 1, 2, 3, 4, 5])
        gaps = [b[1] - a[1] for a, b in zip(self.came, self.came[1:])]
        self.assertGreater(min(gaps), 0.02)
        self.assertFalse(self.turns.waiting)

    async def test_who_has_left_does_not_come(self):
        those = [self.one(n) for n in range(4)]
        for one in those:
            one.ask()
        those[1].over = those[2].ended = True
        await asyncio.sleep(0.4)
        self.assertEqual([name for name, _ in self.came], [0, 3])

    async def test_very_many_do_not_wait_for_ever(self):
        self.turns.PAUSE, self.turns.LONGEST = 1, 0.3
        for n in range(200):
            self.one(n).ask()
        self.assertLess(self.turns.free - time.monotonic(), 3)

    async def test_who_waits_is_not_dropped(self):
        session = gate.GateSession.__new__(gate.GateSession)
        session.avatar_id, session.over, session.addr = None, False, types.SimpleNamespace(guest=True)
        self.assertEqual(session.patience, gate.SILENT_NEW)
        gate.TURNS.waiting.add(session)
        self.addCleanup(gate.TURNS.waiting.discard, session)
        self.assertGreater(session.patience, gate.Turns.LONGEST * 3)


class Birds(unittest.IsolatedAsyncioTestCase):
    async def test_they_end_with_him(self):
        session = types.SimpleNamespace(space_id="here", set_props=lambda *args: None)
        there = haven.Haven(session)
        there.play(b"birds", {"randomMin": 60, "randomMax": 120}, "here")
        timer, = there.flights.values()
        self.assertFalse(timer.cancelled())
        there.leave()
        self.assertTrue(timer.cancelled())
        self.assertFalse(there.flights)


if __name__ == "__main__":
    unittest.main()
