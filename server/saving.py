"""How the files that have things of all players are saved: the characters (gate.GateDb) and friends, groups and whispers (friends.Store)."""
import os
import time

import gate

MORE = []  # the files besides gate.DB


class Saving:
    """One file with things of all players, written whole: GateDb and friends.Store. While it is written nobody gets an answer: 1 ms for one player, 145 ms for
    twenty with 4,000 artifacts each, 549 ms for 300 accounts with 1,000. So an open server takes at most a tenth of its time for it (soon). It is always all
    of one moment: if the server is killed, everybody is back at the same second, and nobody has half a reward."""
    SLOW = 0.05  # OURS: from here on it goes into the log (docs/save-plan.md)
    calm = False  # with players from outside every save waits a little (soon)
    due = None  # when what may wait is saved
    cost = 0  # seconds that the last one took
    told = slow = 0  # when the next line about a failed save, or a slow one, may come

    def save(self):
        self.soon() if self.calm else self.write()

    def soon(self):
        """For what is no loss if the server stops now, and comes by the hundred: one save a second later for all of it. The client says of
        every new artifact that he has seen it; with a save for each (70 ms with 4,204 artifacts) its pings waited behind them for
        half a minute, and it said "Network unstable" (error 11250)."""
        self.due = self.due or time.monotonic() + max(1, 10 * self.cost)

    def write(self):
        start = time.monotonic()
        self.due = start + 5  # again, if it does not work now: the disk is full, or something holds the file
        try:
            if self.replace():
                self.due = None
        finally:
            self.cost = time.monotonic() - start
            if self.cost > self.SLOW and time.monotonic() >= self.slow:
                self.slow = time.monotonic() + 600
                gate.LOGF(f"SLOW SAVE: {os.path.basename(os.path.dirname(self.path))}/{os.path.basename(self.path)} took {self.cost * 1000:.0f} ms (docs/save-plan.md)")

    def attempt(self):
        """For the ticker, without which the server stands still for everybody, and for the end of the server: an error only goes into the log."""
        try:
            self.write()
        except Exception as e:
            self.warn(f"{type(e).__name__}: {e}")

    def warn(self, why):
        if time.monotonic() >= self.told:
            self.told = time.monotonic() + 60
            gate.LOGF(f"NOTHING WAS SAVED, the server tries it again every 5 s: {why}")

    def replace(self):
        """Writes the file. Whatever goes wrong, the save before this one stays as it is. True if it is done."""
        raise NotImplementedError
