"""The bonus of the Download center, the ranks of the Black Market and the levels of M.I.N.D. (server/bonuses.py, mind.py). python -I tools/test_bonuses.py. Needs your own
runtime/tables, see simfight.py."""
import json
import os
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
import bonuses  # noqa: E402
import characters  # noqa: E402
import gate  # noqa: E402
import mind  # noqa: E402

GLIMMER, COINS, LUMIA = "2000001", "2500025", "2200001"


class Bonuses(unittest.TestCase):
    def setUp(self):
        self.s = s = simfight.session()
        s.set_attr, s.set_props, s.entity_call = Mock(), Mock(), Mock()
        s.rewards.props({"Backpack_weaponData": {}, "Role_roleData": {}})
        s.avatar["items"] = {}

    def items(self, item):
        return self.s.avatar["items"].get(item, 0)

    def again(self):
        """The player comes back with what was saved."""
        self.s.avatar = json.loads(json.dumps(self.s.avatar))
        return self.s.bonuses.props()

    def test_download_once(self):
        s = self.s
        self.assertIs(s.bonuses.props()[bonuses.TAKEN], False)
        s.cs_Space__TakeDownloadReward(None)
        s.set_props.assert_any_call(s.avatar_id, {bonuses.TAKEN: True})
        self.assertEqual(self.items(LUMIA), 30)
        self.assertIs(self.again()[bonuses.TAKEN], True)
        s.cs_Space__TakeDownloadReward(None)
        self.assertEqual(self.items(LUMIA), 30)

    def test_a_new_character_has_rank_1(self):
        s = self.s
        self.assertEqual(s.bonuses.props()[bonuses.AFFECTION], {"level": 1, "exp": 0, "levelReward": {}})
        s.cs_BlackMarketer__ReceiveAffectionLevelRewardList(None, [1, 2, 3])
        s.set_attr.assert_any_call(s.avatar_id, [bonuses.AFFECTION, "levelReward", 1], True)
        had = self.items(COINS)
        self.assertGreater(had, 0)
        self.assertEqual(self.again()[bonuses.AFFECTION]["levelReward"], {1: True})
        s.cs_BlackMarketer__ReceiveAffectionLevelRewardList(None, [1, 2, 3])
        self.assertEqual(self.items(COINS), had)

    def test_an_imported_character(self):
        s = self.s
        s.avatar["kept"] = {bonuses.AFFECTION: characters.pack({"level": 12, "exp": 340, "levelReward": {1: True, 2: True, 3: True, 4: False}, "more": 5})}
        s.cs_BlackMarketer__ReceiveAffectionLevelRewardList(None, [1, 3])
        self.assertEqual(self.items(COINS), 0)
        s.cs_BlackMarketer__ReceiveAffectionLevelRewardList(None, [3, 4, 12, 13])
        self.assertEqual(self.items(GLIMMER), 15000)
        self.assertEqual(self.again()[bonuses.AFFECTION], {"level": 12, "exp": 340, "levelReward": dict.fromkeys((1, 2, 3, 4, 12), True), "more": 5})

    def test_nonsense(self):
        s = self.s
        for levels in (None, 1, "1", [], ["1"], [0, -1, 99], [[1]]):
            s.cs_BlackMarketer__ReceiveAffectionLevelRewardList(None, levels)
        s.cs_BlackMarketer__ReceiveAffectionLevelRewardList(None)
        self.assertFalse(s.avatar["items"])
        s.set_props.assert_not_called()

    # ---- M.I.N.D. ----
    def bits(self, name):
        return [call.args[2] for call in self.s.entity_call.call_args_list if call.args[:2] == ("Narrative.BitsetAutoSyncFunc", name)]

    def test_mind_level_1(self):
        s = self.s
        self.assertEqual(s.bonuses.props()["Narrative_level"], 1)
        s.cs_Narrative__ReceiveNarrativeLevelReward(None, [1, 2])
        self.assertEqual(self.items("5000004"), 3)
        self.assertEqual(self.bits("levelRewardRecord"), [1])
        self.again()
        s.cs_Narrative__ReceiveNarrativeLevelReward(None, [1])
        for levels in (None, 1, ["1"], [0, -1, 99], [[1]]):
            s.cs_Narrative__ReceiveNarrativeLevelReward(None, levels)
        self.assertEqual(self.items("5000004"), 3)

    def test_mind_xp(self):
        s, table = self.s, {"30001": {"giveExp": 500, "unlockCond": 1}, "30002": {"giveExp": 500, "unlockCond": 1}, "50101": {"giveExp": 10, "unlockCond": 2},
                            "10001": {"unlockCond": 3}}
        real, open_ = gate.game_table, {1}
        s.conditions.unlocked = lambda number: number in open_
        with patch.object(gate, "game_table", lambda name: table if name == "NarrativeKeywordData" else real(name)):
            s.bonuses.mind.check()
            s.set_props.assert_called_with(s.avatar_id, {"Narrative_level": 2, "Narrative_exp": 0, "Narrative_totalExp": 1000})
            open_.add(2)
            s.bonuses.mind.check()
            s.set_props.assert_called_with(s.avatar_id, {"Narrative_level": 2, "Narrative_exp": 10, "Narrative_totalExp": 1010})
            self.assertEqual(self.bits("unlockKeywords"), [30001, 30002, 50101])
            s.cs_Narrative__ReceiveNarrativeLevelReward(None, [1, 2])
            # he comes back: the client hears of everything again, and nothing is lost if a condition is not met any more
            s.entity_call.reset_mock()
            s.bonuses.mind, s.conditions.unlocked = mind.Mind(s), lambda number: False
            self.assertEqual(self.again()["Narrative_totalExp"], 1010)
            s.bonuses.mind.check()
            self.assertEqual(self.bits("unlockKeywords"), [30001, 30002, 50101])
            self.assertEqual(self.bits("levelRewardRecord"), [1, 2])


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
