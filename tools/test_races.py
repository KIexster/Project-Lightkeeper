"""What a race tells the quests and the Triumphs (server/races.py), without the game: python -I tools/test_races.py. Needs your own runtime/tables, see
simfight.py."""
import os
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
import simfight  # noqa: E402
import races  # noqa: E402
import sparrow  # noqa: E402
import triumphs  # noqa: E402

NITRO = 12105  # "Use nitrogen to accelerate 50 times"
LEFT, FULL_SPEED = 17531, 17530  # "in first place with 3 units of nitrogen left"; 15 seconds


class Race(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        clock = patch.object(races, "time", Mock(monotonic=lambda: self.now, time=lambda: self.now + 1e9))
        clock.start()
        self.addCleanup(clock.stop)
        self.me = me = simfight.session()
        self.race = race = me.race
        self.told = []
        me.season.happened = lambda event, number=1, **facts: self.told.append((event, facts))
        self.racer = Mock(seconds=0.0, laps=1, at=3, item=1, hits={races.FREEZE: 0, races.STUN: 0}, level=None, eid=me.avatar_id)
        race.racers, race.data, race.stage = {me.avatar_id: self.racer}, b"data", races.RACING
        race.fill, race.speed, race.refill = Mock(), Mock(), Mock()

    def single(self):
        return [name for event, facts in self.told if event == "CustomEnumTrigger" for name in facts]

    def says(self, **counts):
        self.me.cs_TargetListen__TriggerCustomEnumDict(self.me.avatar_id, counts)

    def faster(self):
        self.says(sparrowRacingBoostNum=1)

    def test_nitro(self):
        self.faster()
        self.says()  # nothing new
        self.says(sparrowRacingBoostNum=2)
        self.assertEqual(self.single(), ["sparrowRacingBoostNum"] * 3)
        self.assertEqual(self.race.did["sparrowRacingBoostNum"], 3)

    def test_going_faster_is_no_nitro(self):
        """A belt does that, too: only what the client reports counts."""
        self.me.cs_State__Handle(self.me.avatar_id, sparrow.SPEEDS_UP)
        self.assertEqual(self.single(), [])

    def test_only_in_a_race(self):
        self.race.stage = races.COUNTDOWN
        self.faster()
        self.race.leave()  # somewhere else, on his Sparrow
        self.faster()
        self.assertEqual(self.single(), [])

    def test_nitro_left_counts_for_the_first_only(self):
        other = Mock(seconds=80.0)
        self.race.racers[b"bot"] = other
        self.says(sparrowRacingBoostTimeWithFirst=3)  # not there yet
        self.racer.seconds = 90.0
        self.says(sparrowRacingBoostTimeWithFirst=3)  # the second
        self.assertEqual(self.told, [])
        other.seconds = 95.0
        self.says(sparrowRacingBoostTimeWithFirst=3)
        self.assertEqual(self.told, [("CustomEnumTrigger", {"sparrowRacingBoostTimeWithFirst": 3})])

    def test_nonsense(self):
        self.says(sparrowRacingBoostNum=10 ** 9, sparrowRacingMaxSpeedTime="15", sparrowRacingCup=1, sparrowRacingRank=1)
        self.says(sparrowRacingBoostNum=-1, sparrowRacingMaxSpeedTime=None)
        for counts in None, 5, ["sparrowRacingBoostNum"]:
            self.me.cs_TargetListen__TriggerCustomEnumDict(self.me.avatar_id, counts)
        self.assertEqual(self.told, [])

    def test_bottles_enemies_and_corners(self):
        me = self.me.avatar_id.decode()
        self.me.list_append = Mock()
        self.race.pick(b"group", me, 0)
        self.race.pick(b"group", me, 0)  # it is gone
        self.race.pick(b"group", "a bot", 1)
        self.race.killed()
        self.race.level = Mock(things={"out": {"Edit": {"editName": races.OUT + "1"}}})
        self.race.corner = True
        self.race.point("out")
        self.assertEqual(self.single(), ["sparrowRacingPickBottle", "sparrowRacingHitEnemy", "sparrowRacingFlawlessTurn"])

    def test_the_finish_has_the_numbers_of_the_race(self):
        for _ in range(8):
            self.faster()
        with patch.object(self.race, "rule", return_value=3), patch.object(self.me.rewards, "give", return_value={}):
            for name in "go_to", "result":
                setattr(self.race, name, Mock(return_value={}))
            self.racer.seconds = 140.0
            self.race.won(1, self.racer)
            facts = next(facts for event, facts in self.told if event == "GamePlaySucceed")
            self.assertEqual([facts.get(name) for name in ("sparrowRacingBoostNum", "sparrowRacingFinishTime", "sparrowRacingRank", "sparrowRacingPickBottle")],
                             [8, 140.0, 1, None])
            self.told.clear()
            self.racer.seconds = 0.0  # too late: he has not been at the finish
            self.race.won(1, self.racer)
            self.assertFalse([name for _, facts in self.told for name in facts if name.startswith("sparrowRacing")])

    @unittest.skipUnless(triumphs.table(), "needs the tables")
    def test_the_triumph(self):
        del self.me.season.happened
        self.faster()
        self.faster()
        self.assertEqual(self.me.triumphs.count(NITRO), 2)
        self.racer.seconds = 90.0
        self.says(sparrowRacingBoostTimeWithFirst=3, sparrowRacingMaxSpeedTime=15)
        self.assertEqual([self.me.triumphs.count(number) for number in (LEFT, FULL_SPEED)], [3, 15])


if __name__ == "__main__":
    unittest.main()
