"""Run with python -I tools/test_cordon_bests.py. Uses synthetic scores and no game files."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
with patch.dict(sys.modules, {name: Mock() for name in ("combat", "gate", "season")}):
    import cordon


class Modifiers(unittest.TestCase):
    def setUp(self):
        self.game = cordon.Cordon(Mock(full={1: 1000}, monsters={1: 499}))
        self.game.session.strikes.cordon = True
        self.game.session.crew.lead.cordon = self.game
        self.stage = {"challengeAffixNum": 3}
        self.enterContext(patch.object(cordon, "stage", return_value=self.stage))

    def test_movement(self):
        self.game.with_ = {"challengeAffixs": [1101]}
        for hp, factor in ((500, 1), (499, 1.3), (1, 1.3), (0, 1), (800, 1)):
            self.game.session.monsters[1] = hp
            self.assertEqual(self.game.pace(1), factor)
        self.game.session.monsters[1] = 100
        self.game.session.strikes.cordon = False
        self.assertEqual(self.game.pace(1), 1)

    def test_coating_and_resistance(self):
        self.game.with_ = {"challengeAffixs": [1111, 1104]}
        self.assertEqual(self.game.taken(1, 60, True), 42)
        self.assertEqual(self.game.taken(1, 60, False), 50)
        self.assertEqual(self.game.taken(1, 10, False), 10)
        self.stage["challengeAffixNum"] = 1
        self.assertEqual(self.game.taken(1, 100, True), 70)
        self.assertEqual(self.game.taken(1, 100, False), 100)
        self.game.with_ = {"challengeAffixs": [1112]}
        self.assertEqual(self.game.taken(1, 100, True), 40)
        self.stage["challengeAffixNum"] = 0
        self.assertEqual(self.game.taken(1, 100, True), 100)


class Score(unittest.TestCase):
    """The two whole runs of a recording: stage 1, modifiers worth 5 times as much, six minutes until the score falls."""
    def setUp(self):
        self.session = Mock(story=[{"enemies": [("common", 0, 0)] * 2 + [("elite", 0, 0), ("boss", 0, 0)]}, {"go": "there"}])
        self.session.strikes.cordon, self.session.strikes.started = True, 1000.0
        self.game = cordon.Cordon(self.session)
        self.session.crew = Mock(lead=Mock(cordon=self.game))
        self.game.with_ = {"challengeAffixs": [1131], "decAffixs": [3003]}
        tables = {"BasePrefab/MonsterPrefab": {"common": {"numericTier": 1}, "elite": {"numericTier": 2}, "boss": {"numericTier": 6}},
                  "PrestigeModifierData": {"1131": {"scoreRatio": 1.0}, "3003": {"scoreRatio": 4.0}}}
        self.enterContext(patch.object(cordon.combat, "table", side_effect=lambda name: tables[name]))
        self.enterContext(patch.object(cordon, "conf", return_value={"PreTotalScore": 102000, "TimePenalty": {"360": 70, "480": 210}}))
        self.enterContext(patch.object(cordon, "stage", return_value={"levelScoreRatio": 0.1, "challengeAffixNum": 1, "decAffixNum": 1}))
        self.clock = self.enterContext(patch.object(cordon.time, "time", return_value=1100.0))

    def test_by_rank(self):
        scores = []
        for prefab in ("common", "elite", "boss", "common"):
            before = self.game.count()
            self.game.beaten(prefab)
            scores.append(self.game.count() - before)
        self.assertAlmostEqual(scores[1] / scores[0], 6, delta=0.1)
        self.assertAlmostEqual(scores[2] / scores[0], 300, delta=2)
        self.assertEqual(self.game.count(), 55650)

    def test_late(self):
        self.game.beaten("elite")
        before = self.game.count()
        self.clock.return_value = 1361.0
        self.assertEqual(self.game.count(), before - 350)
        self.game.beaten("boss")
        self.assertEqual(self.game.count(), before - 350)
        self.clock.return_value = 1481.0
        self.assertEqual(self.game.late(), 120 * 350 + 1050)
        self.assertEqual(self.game.count(), 0)

    def test_elsewhere(self):
        self.session.strikes.cordon = False
        self.game.beaten("boss")
        self.assertEqual(self.game.earned, 0)


class PersonalBests(unittest.TestCase):
    def setUp(self):
        self.session = Mock(avatar={})
        self.session.characters.role = "one"
        self.game = self.session.cordon = cordon.Cordon(self.session)
        self.session.crew = Mock(lead=self.session, members=lambda: [self.session])
        type(self.session.crew).down = property(lambda _, one=self.session: one.combat.dead)
        cordon.gate.SEASON = 7
        cordon.period = Mock(return_value=1)
        cordon.grades = Mock(return_value=[100, 200, 300])
        cordon.combat.table.return_value = {}
        cordon.gate.DB.save.reset_mock()

    def finish(self, score, tower=1, level=1):
        self.game.wish = tower, level
        self.game.count = Mock(return_value=score)
        return self.game.won()

    def test_next_cycle_opens_stages_without_awarding_a_clear(self):
        state = self.game.state()
        del state["season"]  # older saves
        state["paid"] = [1]
        state["towers"]["1"].update(passed=22, open=23, first=[1], roles={"one": 22}, stars={"one": 22})
        state["towers"]["2"].update(passed=3, open=7)
        levels = {"1": {"11": {"periodSettleLevel": 5}}, "2": {"3": {"periodSettleLevel": 2}}}
        cordon.period.return_value = 2
        with patch.object(cordon.combat, "table", side_effect=lambda name: levels if name == "RealmStrikeLevelData" else {}):
            new = self.game.state()
        self.assertEqual(new["paid"], [])
        for tower, start in (("1", 5), ("2", 2)):
            self.assertEqual(new["towers"][tower], {"open": start, "passed": 0, "first": [], "roles": {}, "stars": {}})
        self.session.avatar = json.loads(json.dumps(self.session.avatar))
        self.assertEqual(self.game.state()["towers"]["1"]["open"], 5)

    def test_season_and_missed_cycle(self):
        state = self.game.state()
        state["towers"]["1"].update(passed=9, open=10)
        state["towers"]["2"]["open"] = 6
        with patch.object(cordon, "stage", return_value={"periodSettleLevel": 5, "seasonSettleLevel": 1}):
            self.assertEqual(cordon.opening(state, 1, 2), 5)
            self.assertEqual(cordon.opening(state, 2, 2), 1)
            self.assertEqual(cordon.opening(state, 1, 3), 1)
            with patch.object(cordon.gate, "SEASON", 8):
                self.assertEqual(cordon.opening(state, 1, 2), 1)

    def test_existing_save_and_relogin(self):
        tower = self.game.state()["towers"]["1"]
        tower["passed"] = 2
        self.assertTrue(self.finish(210))
        cordon.gate.DB.save.assert_called_once()
        self.session.avatar = json.loads(json.dumps(self.session.avatar))
        self.game = cordon.Cordon(self.session)
        self.session.characters.role = "two"
        for score in (100, 210):
            self.finish(score)
            self.assertEqual(self.game.state()["towers"]["1"]["best"]["1"], {"score": 210, "role": "one"})
        self.finish(300)
        self.assertEqual(self.game.state()["towers"]["1"]["best"]["1"], {"score": 300, "role": "two"})
        self.assertNotIn("best", self.game.levels()[1])

    def test_stages_that_open(self):
        rows = {"B": {"normal": 0}, "A": {"normal": 1}, "S": {"normal": 2}}
        with patch.object(cordon.combat, "table", side_effect=lambda name: rows if name == "RealmStrikePassUnlockData" else {}):
            for score, opened in ((100, 1), (200, 2), (300, 3), (100, 3)):
                self.finish(score)
                self.assertEqual(self.game.state()["towers"]["1"]["open"], opened)

    def test_failed_run(self):
        self.assertFalse(self.finish(99))
        self.assertNotIn("best", self.game.state()["towers"]["1"])
        cordon.gate.DB.save.assert_not_called()

    def test_towers_stages_and_cycles(self):
        self.finish(120)
        self.finish(250, tower=2)
        self.finish(320, level=12)
        towers = self.game.state()["towers"]
        self.assertEqual(towers["1"]["best"]["1"]["score"], 120)
        self.assertEqual(towers["1"]["best"]["12"]["score"], 320)
        self.assertEqual(towers["2"]["best"]["1"]["score"], 250)
        cordon.period.return_value = 2
        for tower in self.game.state()["towers"].values():
            self.assertNotIn("best", tower)


if __name__ == "__main__":
    unittest.main()
