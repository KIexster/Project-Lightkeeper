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
import prologue  # noqa: E402


class Turns(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.turns, self.came, self.told = gate.Turns(), [], []
        self.turns.PAUSE, self.turns.TELL = 0.05, 0.12

    def one(self, name):
        session = type("Session", (), {"over": False, "ended": False})()
        session.entity_call = lambda method, place, speed: self.told.append((name, method, place))
        session.ask = lambda: self.turns.take(session, lambda: self.came.append((name, time.monotonic())))
        return session

    def names(self):
        return [name for name, _ in self.came]

    async def test_one_after_the_other(self):
        those = [self.one(n) for n in range(6)]
        those[0].ask()
        for one in those[1:]:
            one.ask()
            one.ask()  # twice is once
        self.assertEqual(self.names(), [0])  # who finds nobody before him comes in at once
        await asyncio.sleep(0.8)
        self.assertEqual(self.names(), [0, 1, 2, 3, 4, 5])
        gaps = [b[1] - a[1] for a, b in zip(self.came, self.came[1:])]
        self.assertGreater(min(gaps), 0.02)
        self.assertFalse(self.turns.waiting)
        later = self.one("later")
        later.ask()
        self.assertEqual(self.names()[-1], "later")

    async def test_who_waits_long_sees_how_many_are_before_him(self):
        self.turns.TELL = 0.2  # four pauses
        for n in range(12):
            self.one(n).ask()
        self.assertIn((11, "AccountQueue.Wait", 10), self.told)
        self.assertFalse([name for name, *_ in self.told if name < 5])  # the next ones see nothing of it
        await asyncio.sleep(1.2)
        places = [place for name, _, place in self.told if name == 11]
        self.assertGreaterEqual(len(places), 3)
        self.assertEqual(places, sorted(places, reverse=True))
        self.assertLess(places[-1], 4)
        self.assertEqual(self.names(), list(range(12)))
        count = len(self.told)
        await asyncio.sleep(0.3)
        self.assertEqual(len(self.told), count)  # and nothing once he is in

    async def test_who_has_left_does_not_come(self):
        those = [self.one(n) for n in range(4)]
        for one in those:
            one.ask()
        those[1].over = those[2].ended = True
        await asyncio.sleep(0.4)
        self.assertEqual(self.names(), [0, 3])

    async def test_leave_queue(self):
        session = gate.GateSession.__new__(gate.GateSession)
        gate.TURNS.waiting[session] = None
        session.cs_ClientLogout(b"", -1)
        self.assertFalse(gate.TURNS.waiting)
        session.cs_ClientLogout(b"", -1)  # and without a queue

    async def test_one_that_goes_wrong_does_not_hold_up_the_rest(self):
        asyncio.get_running_loop().set_exception_handler(lambda *args: None)
        self.one(0).ask()
        bad = self.one("bad")
        self.turns.take(bad, lambda: 1 / 0)
        self.one(2).ask()
        await asyncio.sleep(0.3)
        self.assertEqual(self.names(), [0, 2])

    async def test_his_client_hears_in_time(self):
        self.assertLess(gate.Turns.TELL * 2, 15)  # LoginManager.AddServerCBTimeOutTimer

    async def test_who_waits_is_not_dropped(self):
        session = gate.GateSession.__new__(gate.GateSession)
        session.avatar_id, session.over, session.addr = None, False, types.SimpleNamespace(guest=True)
        self.assertEqual(session.patience, gate.SILENT_NEW)
        gate.TURNS.waiting[session] = None
        self.addCleanup(gate.TURNS.waiting.pop, session)
        self.assertGreater(session.patience, 60)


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


class Left(unittest.IsolatedAsyncioTestCase):
    async def test_the_story_does_not_go_on_for_who_has_left(self):
        """It made enemies for a place that he was no longer in: an error in the server's log for each."""
        for ended, count in ((False, 1), (True, 0)):
            did = []
            one = types.SimpleNamespace(step=3, ended=False)
            prologue.Prologue.later(one, 0.02, 3, lambda: did.append(1))
            one.ended = ended
            await asyncio.sleep(0.06)
            self.assertEqual(len(did), count)


if __name__ == "__main__":
    unittest.main()
