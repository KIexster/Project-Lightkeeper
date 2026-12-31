"""Which level scripts the quests name (server/quests.py), for DRGATE_LEVELS: python -I tools/test_quest_levels.py [TABLES]"""
import os
import sys
import tempfile
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
import combat  # noqa: E402
import enemies  # noqa: E402
import gate  # noqa: E402
import quests  # noqa: E402


def check(name, got, want):
    simfight.check(name, float(got), float(want))


steps = {"a": {"Param": {"bb_ets": "Course", "nodeTitle": "text", "name": "nobody", "ets_switch": [{"entity": ["key"], "name": "Switch", "nodeKeys": []}],
                         "ets_spacenos": [{"ets_list": [{"ets": "Place", "delay_time": 3}], "spaceno": 1002}], "target": {"entity": [], "name": ""}}},
         "b": {"Param": None}}
real, table = quests.script, combat.table
quests.script = lambda quest: {"1": {"NodeData": steps}, "2": {"NodeData": {"c": {"Param": {"bb_ets": "Unreleased"}}}}}.get(quest)
combat.table = lambda name: {"1": {"Formal": 1}, "2": {"Formal": 0}, "3": {"Formal": 1}, "_reload_all": True}
check("those of the released quests, each once", quests.scripts() == ["Course", "Place", "Switch"], True)
quests.script, combat.table = real, table
if quests.script(10001):
    check("the quests of the game name some", len(quests.scripts()) > 100, True)

# What the scripts of the quests name comes in the same round, if tools/prepare.py has saved them meanwhile
session, said, asked = simfight.session(), [], []
crew = enemies.Enemies(session)
session.log = said.append
session.create_in_space = lambda kind, props, place: asked.append(props["belongEtsName"])
session.quests.load = lambda quest: None
session.quests.needs = lambda again=False: ["Known", "Late"] if again else ["Known"]
session.position = 0.0, 0.0, 0.0
crew.scripts, crew.asked = ["Known", [10001], [10002]], {"Known"}
for _ in range(9):
    if crew.asked:
        crew.load_level(0.0)
check("each level script once, those that come later at the end", asked == ["Known", "Late"], True)
check("it says when the scripts of the quests are there, and when all is", [line.split(": ")[1][:21] for line in said] == ["the client has the sc", "the client has loaded"], True)

# tools/prepare.py only wants what is missing (DRGATE_MISSING)
with tempfile.TemporaryDirectory() as folder:
    levels, there = os.path.join(folder, "levels"), (enemies.LEVELS, gate.TABLES, combat.table, combat.named)
    os.makedirs(os.path.join(folder, "SunshineData", "MonsterSkillData")), os.makedirs(levels)
    for path in ("levels/Known", "levels/" + enemies.ANCHOR, "taskData_10001", "SunshineData/MonsterSkillData/Slash"):
        open(os.path.join(folder, path + ".json"), "w").close()
    enemies.LEVELS, gate.TABLES, combat.table = levels, folder, lambda name: {"Dreg": {}, "Captain": {}}
    combat.named = lambda name: (("Slash",), ()) if name == "Dreg" else (("Slash",), ("Shot",))
    enemies.MISSING = "scripts"
    left = [name for name in ("Known", "Late", enemies.ANCHOR, enemies.CONVERSATIONS, [10001], [10001, 10002], "Dreg", "Captain") if not crew.has(name)]
    check("what is there is not loaded again", left == ["Late", enemies.ANCHOR, enemies.CONVERSATIONS, [10001, 10002], "Captain"], True)
    enemies.MISSING = "skills"
    check("a skill is gone: all enemies are shown", not crew.has("Dreg") and crew.has("Known"), True)
    said.clear(), asked.clear()
    crew.scripts, crew.asked = [], {"Known"}
    session.quests.needs = lambda again=False: ["Known", "Late", "Later"]
    open(os.path.join(levels, "Late.json"), "w").close()
    for _ in range(9):
        if crew.asked:
            crew.load_level(0.0)
    check("nor what the scripts of the quests name later", asked == ["Later"], True)
    enemies.MISSING = None
    enemies.LEVELS, gate.TABLES, combat.table, combat.named = there
simfight.done()
