"""What the server does without some of the level scripts: Shifting Gates stays shut, and the log says why. And how near to a pond one can fish.
python -I tools/test_missing_levels.py. Needs your own runtime/tables and runtime/levels, see simfight.py."""
import math
import os
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402, F401
import combat  # noqa: E402
import fishing  # noqa: E402
import gate  # noqa: E402
import missions  # noqa: E402
import quests  # noqa: E402
import trove  # noqa: E402

MATCH = next(int(key) for key, rule in combat.table("ActivityRuleData").items() if 490101 in (rule.get("dungeonList") or []))
SURROUNDED = {"gamePlayID": next(int(key) for key, rule in combat.table("ActivityRuleData").items() if rule.get("dungeonList") == [601301])}


class Missing(unittest.TestCase):
    def setUp(self):
        missions.lacks.cache_clear()
        self.addCleanup(missions.lacks.cache_clear)

    def test_whole(self):
        self.assertEqual(trove.dungeon(MATCH), 490101)

    def test_without_one(self):
        exists = os.path.exists
        for name in (*missions.names(490101), trove.ENEMIES):
            missions.lacks.cache_clear()
            with self.subTest(name), patch.object(gate, "LOGF") as log, \
                    patch.object(missions.os.path, "exists", lambda path: name + ".json" not in str(path) and exists(path)):
                self.assertIsNone(trove.dungeon(MATCH))
                self.assertIsNone(trove.dungeon(MATCH))
                log.assert_called_once()
                self.assertIn(name, log.call_args.args[0])

    def test_the_player_is_told(self):
        exists, s = os.path.exists, simfight.session()
        s.entity_call = Mock()
        with patch.object(gate, "LOGF"):
            for name, start in ((missions.names(490101)[0], lambda: s.strikes.match(MATCH)), (trove.ENEMIES, lambda: s.strikes.match(MATCH)),
                                ("M3", lambda: s.quests.pass_mission(10153, SURROUNDED))):
                missions.lacks.cache_clear()
                s.entity_call.reset_mock()
                with self.subTest(name), patch.object(s.quests, "finish"), patch.object(s.quests, "active", return_value={"10153": {"node": "x"}}), \
                        patch.object(missions.os.path, "exists", lambda path: name + ".json" not in str(path) and exists(path)):
                    start()
                    s.entity_call.assert_any_call("ShowTips", missions.INCOMPLETE, {}, eid=s.avatar_id)
            missions.lacks.cache_clear()
            s.entity_call.reset_mock()
            with patch.object(s.quests, "finish"), patch.object(s.quests, "active", return_value={"10153": {"node": "x"}}):
                s.quests.pass_mission(10153, SURROUNDED)
            self.assertNotIn("ShowTips", [call.args[0] for call in s.entity_call.call_args_list])


class WorldMap(unittest.TestCase):
    def test_the_page_on_the_map_starts_the_mission(self):
        """RadarMapComponent.TryStartDestMission: Task.TryTeleport, and no trip to Haven."""
        for quest, dungeon in ((10153, 601301), (10181, None)):
            s = simfight.session()
            node = next(key for key, one in quests.script(quest)["NodeData"].items() if one["Type"] == "TaskGamePlaySuccess")
            s.avatar["quests"] = {str(quest): {"node": node, "done": []}}
            dungeon = dungeon or s.quests.dungeon_of(s.quests.node(quest)["Param"])
            with self.subTest(quest), patch.object(s, "enter_dungeon") as enter, patch.object(s, "enter_space") as space:
                self.assertTrue(dungeon)
                s.cs_Task__TryTeleport(s.avatar_id, quest, node)
                enter.assert_called_once_with(dungeon)
                space.assert_not_called()


class Ponds(unittest.TestCase):
    def test_from_the_marker(self):
        """The map brings the player to the marker of a pond, and there he can fish."""
        markers = [row for row in combat.table("DestinationMapData").values() if row.get("fishPondId") in fishing.WATER]
        self.assertEqual(len(markers), len(fishing.WATER))
        for row in markers:
            height, places, around = fishing.WATER[row["fishPondId"]]
            self.assertLessEqual(min(math.dist(row["Position"], (x, height, z)) for x, z in places) - around, fishing.NEAR)


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
