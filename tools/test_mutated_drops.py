"""Run with python -I tools/test_mutated_drops.py. Uses synthetic reward and activity tables."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
deps = "anomaly archive artifacts combat emanare enchant gate legacy leviathan playercard strikes trove"
with patch.dict(sys.modules, {name: Mock() for name in deps.split()}):
    import mutated
    import rewards


class OwnerDrops(unittest.TestCase):
    def setUp(self):
        self.session = Mock(avatar={}, dungeon=10)
        self.session.strikes.gameplay = 1
        mutated.strikes.course.return_value = 10
        mutated.strikes.rules.return_value = {"enableMutatedShield": True}
        self.params = {"dropID": "pool"}
        tables = {"MutatedShieldGameplayData": {"1": {"mutatedShieldParams": [self.params]}}}
        mutated.combat.table = tables.get
        self.tables = {"RewardDrop": {"pool": {"a": {"itemID": 42}, "b": {"itemID": 99, "weight": 0}}},
                       "RewardDetail": {"reward": {"a": {"dropID": "42"}}}}
        rewards.gate.game_table.side_effect = self.tables.get
        self.loot = self.session.rewards = rewards.Rewards.__new__(rewards.Rewards)
        self.loot.lay, self.loot.give = Mock(), Mock()
        self.game = mutated.Mutated(self.session)
        self.enemy = Mock(eid=2, pos=[1, 2, 3])
        self.game.on[2] = [0, 100]

    def test_broken_shield_after_card_completion(self):
        self.game.ready = True
        self.game.killed(self.enemy, "gun")
        self.loot.lay.assert_called_once_with(42, self.enemy.pos)
        self.loot.give.assert_not_called()

    def test_direct_reward_without_card(self):
        self.params["dropID"] = "reward"
        self.game.killed(self.enemy, None)
        self.loot.give.assert_called_once_with("reward")
        self.loot.lay.assert_not_called()

    def test_unrelated_or_missing(self):
        self.game.killed(Mock(eid=3), None)
        self.session.dungeon = 11
        self.game.killed(self.enemy, None)
        self.session.dungeon = 10
        for value in (None, [], "unknown"):
            self.params["dropID"] = value
            self.game.killed(self.enemy, None)
        self.loot.lay.assert_not_called()
        self.loot.give.assert_not_called()


if __name__ == "__main__":
    unittest.main()
