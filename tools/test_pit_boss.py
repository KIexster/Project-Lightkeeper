"""The Pit: what Umbliks does to the player, and that his health bar follows his shield. Without a client."""
import math
import os
import sys
from types import SimpleNamespace

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from simfight import check, clock, done, session
import combat
import strikes

BOSS = strikes.BOSS
SLAM, BEAM = (strikes.Boss.SKILLS + skill for skill in (strikes.Boss.SLAM, strikes.Boss.BEAM))
s = session()
s.dungeon, s.arrived, s.position, s.yaw = 300301, True, (10.5, -337.0, -0.5), 0.0
s.strikes.gameplay, s.strikes.level = 1300201, strikes.level(strikes.COURSES[300301]["script"])
s.set_props(s.avatar_id, s.combat.props())
s.combat.life = dict(s.combat.full)
s.abilities.first("h104", 0)
calls, slots, buffs = [], {}, {}


def set_attr(eid, path, value, oper=None):
    if path[0] == "Slot_slotData":
        slots[path[1]] = value
    elif path[0].startswith("BuffLite_"):
        buffs[path[0]] = value


s.set_attr, s.entity_call = set_attr, lambda method, *args, **kwargs: calls.append((method, *args))
blows = combat.skills(BOSS, s.combat.scene, s.combat.level, (SLAM, BEAM))
enemy = SimpleNamespace(eid=b"B" * 16, prefab_id=BOSS, pos=(0.5, -331.2, -0.5), yaw=0.0, blows=blows, immune=False, camp=None)
s.enemies.find = lambda eid: enemy if eid == enemy.eid else None
s.combat.harder = lambda enemy: 1.0

# ---- the beam takes the abilities for a while ----
frame, seconds = next(iter(blows[BEAM].silences.items()))
hit = [{"targetID": s.avatar_id.decode()}]
s.combat.struck(enemy.eid, BEAM, frame, [{"targetID": "somebody else"}])
check("it has not hit him", len(slots), 0)
s.combat.struck(enemy.eid, BEAM, frame, hit)
check("two abilities and the Super", sorted({s.abilities.place(s.abilities.known["Slot_slotData"][kind]["skillID"]) for kind in slots}) ==
      ["activeSkill_1", "activeSkill_2", "superAbility"], True)
check("are disabled", all(slots.values()), True)
check("the client shows why", buffs["BuffLite_syncBuffData"]["buffID"], combat.SUPPRESSION)
clock[0] += seconds - 0.5
s.combat.struck(enemy.eid, BEAM, frame, hit)
clock[0] += 1.0
s.abilities.tick(clock[0])
check("another hit makes it longer", all(slots.values()), True)
clock[0] += seconds
s.abilities.tick(clock[0])
check("it is over", any(slots.values()) or any(buffs.values()), False)
s.combat.struck(enemy.eid, BEAM, frame, hit)
s.combat.arrive()
check("a new place ends it", any(slots.values()) or any(buffs.values()), False)

# ---- he breaks the floor ----
clock[0] += 10
s.combat.life, before = dict(s.combat.full), sum(s.combat.full.values())
calls.clear()
[(wait, area)] = blows[SLAM].areas
check("before the floor breaks", 3 < wait < 4, True)
s.combat.beside(enemy, SLAM, area)
lost = 1 - sum(s.combat.life.values()) / before
print(f"it costs {lost:.0%} of his health")
check("it hurts, and he survives it", 0.05 < lost < 0.8, True)
[(state, args)] = [call[1:] for call in calls if call[0] == "State.HandleFromRPC"]
check("he is thrown", state, combat.KNOCKED)
x, y, z = args["velocity"]
check("away from him and up", x > 5 and y > 5 and abs(z) < 1e-6, True)
check("as fast as it says", math.hypot(x, y, z), area["throws"])
calls.clear()
s.position = (40.0, -337.0, -0.5)
s.combat.beside(enemy, SLAM, area)
check("not from so far away", len(calls), 0)

# ---- the white outline of his health bar: the client only looks at a change inside of the map ----
inside = {}
s.set_attr = lambda eid, path, value, oper=None: inside.update({path[0]: value})
for on in (True, False):
    s.strikes.protect(enemy, on)
    check("the bar is told", inside["protectedParts"], int(on))

# ---- the lightning on the lid ----
run, gone = s.strikes, []
run.gone, run.things = lambda *names: gone.extend(names), {"场景对象管理器": b"M" * 16}
run.boss = SimpleNamespace(flee=lambda: None)
run.flee()
check("the lightning goes with the lid", "电流1" in gone, True)
done()
