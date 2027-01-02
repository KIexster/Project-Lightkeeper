"""Who stands where in a mission that nobody has written (server/missions.py): python -I tools/test_missions.py [TABLES]
It needs runtime/levels, too."""
import collections
import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
import coliseum  # noqa: E402
import missions  # noqa: E402

FEW = 80  # so many of the listed enemies may be missing in all of these missions together: those that no group can take


def check(name, got, want):
    simfight.check(name, float(got), float(want))


missions.fits, real = lambda kind, name: True if kind in name else False if "only" in name else None, missions.fits
found = missions.spread({"Thrall": 25}, {1: "Thrall 1", 2: "Thrall 2", 3: "4-1", 4: "only Wizards"})
check("those for it are filled first", [len(found[group]) for group in (1, 2)] == [missions.MOST] * 2, True)
check("the rest stands where the name says nothing", [len(found[group]) for group in (3, 4)] == [25 - 2 * missions.MOST, 0], True)
check("if no name fits, any group will do", sum(map(len, missions.spread({"Ogre": 3}, {4: "only Wizards"}).values())), 3)
missions.fits = real

found = missions.spread({"Acolyte": 9, "Vandal": 18}, {1: "rif", 2: "侍僧", 3: "neutral"})  # both fit into 1, only Acolytes into 2
check("who can stand elsewhere makes room", [len(found[group]) for group in (1, 2, 3)] == [9, 9, 9], True)
check("and nobody stands where he does not fit", "Vandal" not in found[2], True)

forms = {key: [f"Sword_Boss_{key}"] for key in "BDCA"} | {"x": ["Thrall"] * 3, "y": ["Centurion_Boss"]}
spots = dict.fromkeys(forms, (0.0, 0.0, 0.0))
line = [(turn, 1, 10.0 * turn, 0, key) for turn, key in enumerate("yBDxCA")]
order = missions.staged(line, forms, spots)
check("one boss in four stages: they come as A, B, C, D", "".join(key for *_, key in order) == "yABxCD", True)
check("each at the turn of one of them", [one[:-1] for one in order] == [one[:-1] for one in line], True)
check("two far away from each other are two bosses", missions.staged(line, forms, {**spots, "A": (99.0, 0.0, 0.0)}) == line, True)
last = [step for step in missions.plan(604601) if "enemies" in step][-1]
check("the great sword at the end of M11 comes while Zauul lives (test_lethe.py)", [one[0][-6:] for _, (one,), _ in last["wards"]] == ["Boss_A", "Boss_B"], True)

# These bring their enemies while they run, as often as it takes: test_zauul.py, test_ginunaga.py and test_njorun.py look at them
RUNNING = {"gladsheim", "ginunaga", "njorun"}
missing = {}
for dungeon in missions.dungeons(missions.KINDS + missions.TEAMS):
    plan = missions.plan(dungeon) if dungeon not in missions.WRITTEN and dungeon not in missions.STRIKES else []
    who = collections.Counter(enemy[0] for step in plan for enemy in (*step.get("enemies", ()), *step.get("around", ()), *(
        enemy for _, group, *_ in (*step.get("help", ()), *step.get("wards", ())) for enemy in group), *step.get("beyond", {}).get("crew", ()), *filter(None, [step.get("beyond", {}).get("soul"), step.get("champion")]), *step.get("throne", {}).get("begin", ()), *step.get("throne", {}).get("stop", ()), *(
        enemy for group in (*step.get("song", {}).values(), *step.get("passage", {}).get("groups", ())) for enemy in group)))
    if swords := next((step["crossing"] for step in plan if "crossing" in step), None):  # they come as often as it takes (deathsingers.Crossing)
        who.update(dict.fromkeys({enemy[0] for kind in ("bearers", "guards") for enemy in swords[kind]}, 99))
    if dungeon == 210801:  # those of the abandoned place do not come, and the marked Minotaurs as often as it takes (torches.py, test_torches.py)
        who.update(missions.listed(dungeon))
    if dungeon == 210601:  # the rooms wake in waves, and those with containers come as often as it takes (monitor.py, test_monitor.py)
        who.update(enemy[0] for step in plan if "base" in step for _, group in step["waves"] for enemy in group)
        who.update(kind for kind in missions.listed(dungeon) if "_Servitor_" in kind or "_HeavyShank_" in kind)
    if dungeon == 998501:  # the arena at the end brings them in its phases (coliseum.py, test_coliseum.py)
        things = missions.script(dungeon)
        who.update(things[key]["PrefabID"] for name, key in coliseum.named(things).items() if things[key].get("PrefabID") and name.startswith(
            tuple(one for phase in coliseum.PHASES for group in phase for one in group)))
    left = {kind: number for kind, number in (collections.Counter(missions.listed(dungeon)) - who).items() if not missions.EXTRAS.search(kind)}
    if plan and left and not any(step.keys() & RUNNING for step in plan):
        missing[dungeon] = sum(left.values())
    check(f"{dungeon}: somebody in each fight", all(step["enemies"] for step in plan if "enemies" in step), True)
print(f"{sum(missing.values())} enemies of the lists are missing:", missing)
check("nearly nobody is missing", sum(missing.values()) <= FEW, True)
simfight.done()
