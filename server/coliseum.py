"""The strike "Coliseum" (dungeon 998501, level script `Strike5`): its way, and the last fight, a War Beast in the arena of the Cabal and its tamer.

The way is that of the general plan, with what the client has for it besides:
- Two of the launch pads have to be charged with power cells that one rolls into a slot (powercells.py): three cells lie before the first one, one
  before the one to the last arena.
- The objective of each part, and the lines of who comes along and of the commentator (game_Strike_Strike5_Strike05_part1 to 6).
Ours: where each text and each line begins.


Not yet compared with a video: https://www.youtube.com/watch?v=nfdtbH1aLUo What is known is from the client:
- The commentator's lines (DialogData, game_Strike_Strike5_Strike05_part7_1 to 10) say what happens: the champion and his War Beast are welcomed,
  the beast begins, "The War Beast stepped into a trap! Let's see if the Lightbearer can seize the opportunity!", "The Beast Tamer has joined the
  Combat!", and each of the two falls by itself.
- CabalTrap.OnEnterTrigger tells the server (ReqEntityEnterClientRadar) when that beast, and nobody else, steps into one of the three traps.
- The beast has five weak spots of its own, the legs and the tail (MonsterWeakSpotData, Strike5Boss_WeakSpot_*), which are shut at first.
- A trap draws in whom the server names as its `trapTargetID`, a beast only while it is stunned (CabalTrap._TryStart).
- The level script names who stands on the terraces in which phase, on the left, on the right and in the middle, and a round of War Beasts.
Ours are the numbers below: when a phase begins, how long a trap holds the beast, and that its weak spots are open just then."""
import math
import re
import time

import combat
import fights
import missions
import shields
import walker

SCRIPT = "Strike5"
LINE = "game_Strike_Strike5_Strike05_part7_"
WELCOME, BEGINS, TRAPPED, BEAST_FALLS, TAMER_FALLS, JOINS, ENDS = (LINE + str(number) for number in (1, 2, 3, 4, 5, 8, 10))
BEAST, TAMER, CAGE = "战兽", "驯兽大师", "Strike5BOSS战牢笼模型"
DOOR, BACK, CENTRE = "阶段复活点-7", "阶段复活点-8", "入场雷达"  # the way in; where he comes back; the middle of the arena
TASK = "TID_ETS_Strike5_NOD.{}.Data.bbList.0.nodeDesc".format
BREAK, FIND, CONTEST = TASK("5uyoz7wiUekZ2csjhuP8LA"), TASK("TNBhoUR5vEae2HYUm6spce"), TASK("xAhArbRP5fDd2zYtTvPg44")
CHARGE, EXPLORE, HEAD = TASK("ov5CwwGFtcrnAWGAQUBhnV"), TASK("DqcQRf2ywGZhgNkAAVtHR2"), TASK("UhH3TDPNpXUtrpuLivV2V2")
CHAMPION = "TID_ETS_Strike5.Boss_NOD.dpH2geAMbhfyMKEN83UZJd.Data.bbList.0.nodeDesc"  # "Defeat the defending champion."
PART = "阶段复活点-{}".format  # where one comes back in each part. The first ones have other names
PARTS = {PART(3): FIND, PART(5): CONTEST, PART(6): EXPLORE, PART(7): HEAD}  # what there is to do from there on
SAID = "game_Strike_Strike5_Strike05_part{}".format
SKY, ARENA, LAST = (f"卡巴尔喷射弹射板-{name}" for name in ("去浮空岛", "去竞技场", "去BOSS"))  # the launch pads at the end of a part
# launch pad -> (the cells and their holders, the slot, what one hears before and when it is charged)
CELLS = {SKY: ([("真电池球1", "Strike5推球起点1"), ("真电池球2", "Strike5推球起点2"), ("真电池球3", "Strike5推球起点3")], "Strike5推球终点1", "3_1", "3_2"),
         LAST: ([("真电池球", "Strike5推球起点4")], "Strike5推球终点2", "6_1", None)}
EFFECT = "充能成功特效"  # "charged": one beside each slot
ROLLS = 420.0  # seconds, then the pad works although it is not charged. Ours
CLOSE = 45.0  # metres between a cell and those who guard it
SPOTS = "Strike5Boss_WeakSpot_"
TRAP = re.compile(r"陷阱\d$")
SHUT, OPEN = 1, 2  # Status_state (UConst.SceneEntityStatus: NOT_ACTIVE, ACTIVE) of a trap and of the cage
FAR = 90.0  # metres from the middle; the other fights of the strike have traps, too
# Who comes in a phase, group by group. "Phase 3, first round of beasts", then left, right and middle, and those that take their place
PHASES = [("阶段一-",)], [("阶段二-",)], [("阶段三-一轮狗-",), ("阶段三-左场-", "阶段三-右场-", "阶段三-中场-"),
                                         ("阶段三-左场补-", "阶段三-右场补-", "阶段三-中场补-")]
# what the two have left when the second and the third phase begin: 1 is both unhurt, 0.5 one of them
SECOND, THIRD = 0.75, 0.4
FEW = 3  # when no more of a group are left, the next one comes
HOLDS, RESTS = 8.0, 25.0  # seconds that a trap holds the beast, and until the trap is open again


def named(things):
    """What is in the arena: its name -> its key in the level script."""
    names = {key: (thing.get("Edit") or {}).get("editName") or key for key, thing in things.items() if missions.place(thing)}
    x, _, z = missions.place(next(things[key] for key, name in names.items() if name == TAMER))
    return {name: key for key, name in names.items() if abs(missions.place(things[key])[0] - x) < FAR and abs(missions.place(things[key])[2] - z) < FAR}


def traps(things, names):
    """Only the traps that the final arena opens, not the cage or earlier traps."""
    return [key for name, key in names.items() if TRAP.match(name) and things[key]["Type"] == "CabalTrap"]


def enemy(things, key):
    return things[key]["PrefabID"], tuple(missions.place(things[key])), missions.turn(things, things[key])


def nearest(things, name, spot):
    """The thing of that name that is next to a place: some names are there twice."""
    return min((key for key, thing in things.items() if fights.name(thing) == name), key=lambda key: math.dist(missions.place(things[key]), spot))


def way(plan, things):
    """The general plan up to the last arena: in the right order, with the power cells, the objectives and what one hears."""
    keys = {}
    for key, thing in things.items():
        keys.setdefault(fights.name(thing), key)
    spot = {name: tuple(missions.place(things[key])) for name, key in keys.items() if missions.place(things[key])}

    def pad(steps, name):
        return [number for number, step in enumerate(steps) if "go" in step and math.dist(step["at"], spot[name]) < 1.0]
    steps = [dict(step) for step in plan]
    first, *again = pad(steps, ARENA)
    if again:  # the plan comes back from the arena into the cave before it, which no pad leads to
        start = next(number for number in range(first + 1, again[0]) if "go" in steps[number] and math.dist(steps[number]["at"], spot[ARENA]) < 60.0)
        steps = steps[:first] + steps[start:again[0]] + steps[first:start] + steps[again[0] + 1:]
    for name, (cells, slot, before, line) in CELLS.items():
        end = pad(steps, name)[0]
        begin = max(number for number in range(end) if "back" in steps[number])
        steps[begin]["power"] = ([(keys[cell], keys[holder]) for cell, holder in cells], keys[slot], keys[name],
                                 (nearest(things, EFFECT, spot[slot]),), line and SAID(line))
        fought = [number for number in range(begin, end) if "fight" in steps[number]]
        for cell, holder in cells:
            guards = [number for number in fought if min(math.dist(enemy[1], spot[holder]) for enemy in steps[number]["enemies"]) < CLOSE] or fought
            closest = min(guards, key=lambda number: min(math.dist(enemy[1], spot[holder]) for enemy in steps[number]["enemies"]))
            steps[closest + 1].setdefault("frees", []).append(keys[cell])
        steps.insert(end, {"hold": ROLLS, "text": CHARGE, "at": spot[slot], "waves": [], "charges": True, "frees": [keys[cell] for cell, _ in cells],
                           "lines": [(0.5, SAID(before))], "floor": spot[slot][1] - missions.FALL})
    text, parts = BREAK, {spot[name]: task for name, task in PARTS.items()}
    heard = {spot[PART(number)]: SAID(line) for number, line in ((5, "5_1"), (6, "4_1"))}
    for number, step in enumerate(steps):
        place = step["back"][0] if "back" in step else None
        text = parts.get(place, text)
        if step.get("go") == missions.GO:
            step["go"] = text
        elif "fight" in step and text == CONTEST:
            step["fight"] = CONTEST
        if place in heard:
            step["lines"] = [(1.0, heard[place])]
        for word, line in ("Colossus", "5_2"), ("Hydra", "5_3"):
            if number and text == CONTEST and "go" in step and any(word in enemy[0] for enemy in steps[number - 1].get("enemies", ())):
                step.setdefault("lines", [(1.0, SAID(line))])
    steps[1]["lines"] = [(1.0, SAID("1_1"))]
    return steps


def story(plan, things):
    """The course of the strike (missions.plan) with this fight at its end."""
    plan = way(plan, things)
    here = named(things)
    door = next(key for key, thing in things.items() if (thing.get("Edit") or {}).get("editName") == DOOR)
    last = next(number for number, step in enumerate(plan) if "back" in step and step["back"][0] == tuple(missions.place(things[door])))
    back = tuple(missions.place(things[here[BACK]])), math.radians(missions.turn(things, things[here[BACK]]))
    floor = back[0][1] - missions.FALL
    return plan[:last + 1] + [
        {"go": HEAD, "at": back[0], "range": 9, "back": back, "floor": floor},
        {"go": HEAD, "at": tuple(missions.place(things[here[BEAST]])), "range": 45.0, "lines": [(0.5, WELCOME)], "floor": floor,
         "sets": [(here[CAGE], SHUT), *((key, OPEN) for key in traps(things, here))]},
        {"fight": CHAMPION, "enemies": [enemy(things, here[BEAST])], "arena": True, "lines": [(0.5, BEGINS)]}]


class Arena:
    """This fight, for a session's player."""
    def __init__(self, session, acts):
        self.session, self.acts, self.things = session, acts, missions.script(session.dungeon)
        self.names = named(self.things)
        self.traps = traps(self.things, self.names)
        self.beast, self.tamer = session.fight[0], None
        self.phase, self.groups = 0, []  # and who has yet to come
        self.held, self.broken = None, set()  # the trap that has the beast; its weak spots that are none any more
        self.bears = {}  # how much more each of them takes
        self.closed = {}  # traps that have closed
        acts.set(self.names[CAGE], OPEN)
        self.next()

    def left(self, monster, hp):
        """What the two have left together, now that this one has so much."""
        full, now = self.session.full, {**self.session.monsters, monster: hp}
        return sum(1.0 if eid is None else now.get(eid, 0.0) / full.get(eid, 1.0) for eid in (self.beast, self.tamer)) / 2

    def next(self):
        self.groups += PHASES[self.phase]
        self.phase += 1
        if self.phase == 2:
            self.join()
        self.fill()

    def join(self):
        """The tamer comes. From here on the fight is over when both are dead."""
        session = self.session
        self.tamer = session.enter([enemy(self.things, self.names[TAMER])])[0]
        session.fight.append(self.tamer)
        self.acts.bar(self.tamer)
        session.say(JOINS)

    def fill(self):
        """The next group, if there are only a few left of the last one."""
        session = self.session
        if self.groups and sum(session.monsters.get(eid, 0) > 0 for eid in session.helpers) <= FEW:
            begins = self.groups.pop(0)
            session.reinforce([enemy(self.things, key) for name, key in sorted(self.names.items()) if name.startswith(begins)])

    def hurt(self, monster, hp):
        """One of the two has only so much health left, perhaps none."""
        while self.phase < len(PHASES) and self.left(monster, hp) <= (SECOND, THIRD)[self.phase - 1]:
            self.next()

    def gone(self, monster):
        """Somebody is dead."""
        if monster == self.beast:
            self.session.say(BEAST_FALLS)
        elif monster == self.tamer:
            self.session.say(TAMER_FALLS)
        if not any(self.session.monsters.get(eid, 0) > 0 for eid in (self.beast, self.tamer)):
            self.groups.clear()
            self.session.say(ENDS)
        self.fill()

    # ---- the traps ----
    def steps_in(self, trap, who):
        """The client says that somebody is in a trap."""
        session = self.session
        key = next((key for key in self.traps if key in self.acts.scene and self.acts.scene[key] == trap), None)
        if key is None or key in self.closed or who != self.beast or self.held or session.monsters.get(self.beast, 0) <= 0:
            return
        beast = session.enemies.find(self.beast)
        self.closed[key], self.held, beast.dazed = True, key, time.monotonic() + HOLDS
        beast.strike = []  # a blow that comes after this is an error for the client
        session.enemies.stop(beast, True)
        session.entity_call("State.HandleFromRPC", shields.DAZED, {}, eid=self.beast)
        self.acts.set(key, {"trapTargetID": self.beast.decode()})  # after that, or the client does not draw it in
        self.show(walker.OPEN)
        session.say(TRAPPED)
        session.later(HOLDS, session.step, self.free)
        session.later(RESTS, session.step, lambda: self.closed.pop(key, None) and self.acts.set(key, OPEN))

    def free(self):
        self.acts.set(self.held, {"trapTargetID": "", "Status_state": SHUT})
        self.held = None
        if self.session.monsters.get(self.beast, 0) > 0:
            self.session.enemies.find(self.beast).dazed = 0.0
            self.session.entity_call("State.HandleFromRPC", shields.AWAKE, {}, eid=self.beast)
            self.show(walker.SHUT)

    def spots(self):
        """Its legs and its tail. It has one like that of any War Beast besides."""
        return {name: spot for name, spot in combat.weak_spots(self.session.enemies.find(self.beast).prefab_id).items() if name.startswith(SPOTS)}

    def show(self, state):
        for name in self.spots().keys() - self.broken:
            self.session.set_attr(self.beast, ["WeakSpot_weakSpotData", name, "state"], state)

    def shut(self):
        """The weak spots of the beast where a hit is like any other."""
        return self.broken if self.held else self.spots().keys()

    def struck(self, name, amount):
        """What a hit costs the beast. name: the weak spot that it has hit, or None."""
        spot = self.spots().get(name)
        if not spot or name in self.shut():
            return amount
        amount *= 1 + spot["hitRatio"]
        self.bears[name] = self.bears.get(name, spot["healthRate"] * self.session.full[self.beast]) - amount
        if self.bears[name] <= 0:
            self.broken.add(name)
            self.session.set_attr(self.beast, ["WeakSpot_weakSpotData", name, "state"], walker.BROKEN)
        return amount


class Handlers:
    def cs_ReqEntityEnterClientRadar(self, eid, who, *rest):
        """CabalTrap: somebody has stepped into it."""
        if self.acts.arena:
            self.acts.arena.steps_in(eid, who.encode() if isinstance(who, str) else who)
