"""python -I tools/test_quest_stand.py: whoever is taken to somebody stands in front of him and looks at him (server/quests.py, stand), without the game."""
import math
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402  (first: it puts server/ on the path)
import gate  # noqa: E402
import quests  # noqa: E402
from simfight import check  # noqa: E402

QUEST, HAVEN = 10154, 1001
KEVARRH = "NewHaven_npcLayout_YhBUrHtZ6C95j5defHeyeQ"
if KEVARRH not in quests.characters():
    sys.exit("No table of the characters (NpcEtsExportData): tools/prepare.py makes it from your own copy of the game.")
s = simfight.session("h308")
his = quests.characters()[KEVARRH]
s.quests.spot = lambda quest: his["position"]
place, yaw = s.quests.stand(QUEST, HAVEN)
check("not inside Kevarrh", math.dist(place, his["position"]), quests.BEFORE)
looks = math.radians(gate.looks(his, HAVEN))
check("where he looks", (place[0] - his["position"][0]) * math.sin(looks) + (place[2] - his["position"][2]) * math.cos(looks), quests.BEFORE)
check("and looking at him", math.dist((place[0] + quests.BEFORE * math.sin(yaw), place[2] + quests.BEFORE * math.cos(yaw)), his["position"][::2]), 0.0, 0.001)
s.quests.spot = lambda quest: (12.0, 500.0, 7.0)
check("another place stays as it is", s.quests.stand(QUEST, HAVEN) == ((12.0, 500.0, 7.0), 0.0), True)
s.quests.spot = lambda quest: None
check("and so does none", s.quests.stand(QUEST, HAVEN) == (None, 0.0), True)
simfight.done()
