"""The fight "Stop the Transport" of the Front Lines (10020303, docs/frontlines.md, "The tasks"): a Captain at a device of the Fallen, who flees.

The texts of its level script name four parts: "Defeat the Captain operating the device.", "Chase the retreating Captain.", "Defeat the Heavy Shank
defending the Captain." and "Eliminate the Captain." The script has the places that he flees to ("to the middle", "to the end") and a point before each
of them that sets off a blink. Ours: how much health he loses at the device, how near one has to come, and that nothing hurts him in between."""
import math

import fights
import fugitive
import missions
import steps
from fronttasks import Plan, Step

SCRIPT = "JSM_Frontline_campus_03"
CAPTAIN, SHANK = "Destination_FlashPoint_Fallen_Captain_Rifle_MiniBoss", "Common_Fallen_HeavyShank_Turret_Head"
DEVICE, CHASE, SHANKS, LAST = range(4)
STEPS = (
    Step("wujzy3EW2fkjHThrwYUxrE", ("前线队长|列队.*",), look="堕落者地标"),
    Step("AHHoGECAkCiqGotyZMhWfL", ("1-.",)),
    Step("4cghefrpd5WhEhcLE3aypM", ("重型侦察机[左右]|2-.",)),
    Step("EDx2PweJXnEvpnCJpEwXnn"))
UP, MIDDLE, END = "运输路径", "前往中央", "前往末尾"  # MonsterAIPath: the way up to the device, which he takes down again; where he flees to
BLINKS = {MIDDLE: "闪现触发器1", END: "闪现触发器2"}  # SpaceRadar: who comes here makes him go on
FLEES = 0.6  # of his health is left when he flees from the device
NEAR = 20.0  # metres from these points, or half of that from him. The first one is 17 from where he stands, on the platform above him


class Chase(Plan):
    """A fight with a Captain who flees (fugitive.py), for this one and for "Trap Removal" (fronttraps.py)."""
    def __init__(self, front, script, race, plan):
        self.things = {fights.name(thing): thing for thing in steps.level(script).values()}
        self.captain = fugitive.Fugitive(front, CAPTAIN)
        self.at = None  # where he has fled to
        super().__init__(front, script, race, plan)

    def points(self, name):
        return [list(each["Property"]["node"]) for each in self.things[name]["Property"]["nodeList"]]

    def spot(self, name):
        return tuple(missions.place(self.things[name]))

    def go_on(self):
        """Those of a step who have not come yet come with the next one: he does not wait for them."""
        late = [group for wave in self.front.waiting for group in wave] if self.number >= 0 else []
        super().go_on()
        if late and not self.full:
            self.front.waiting = [[*(self.front.waiting or [[]])[0], *late]]
        self.front.coming = self.number > 0 and bool(self.front.waiting)  # as soon as there is room, however many of the others live

    def over(self):
        """He is dead, and the others flee."""
        self.front.people[0].remove()
        self.clear()
        self.number = len(self.steps)


class Transport(Chase):
    def __init__(self, front, race):
        super().__init__(front, SCRIPT, race, STEPS)

    @property
    def goal(self):
        """Where the players have to go now."""
        if self.number == CHASE:
            return self.spot(BLINKS[self.at or MIDDLE])
        return self.spot("前线队长") if self.number < CHASE else tuple(self.points(END)[0])

    def go_on(self):
        super().go_on()
        if self.number == SHANKS:  # the text names them, so they come at once
            wave, = self.front.waiting
            self.front.crowds += [self.captain.bring(*group) for group in wave if SHANK in group[0]]
            self.front.waiting = [[group for group in wave if SHANK not in group[0]]]

    def tick(self, now, alive, waiting, coming=False):
        self.show()
        if self.captain.look(alive, FLEES if self.number < SHANKS else 0.0, self.number in (CHASE, SHANKS)):
            self.follow(alive)
        elif not self.captain.coming():
            self.over()
        if not self.full:
            self.tell(self.steps[self.number].text)
        return True

    def follow(self, alive):
        """What he does."""
        captain = self.captain
        if self.number == DEVICE and captain.health <= FLEES:
            self.go_on()
            captain.keep(FLEES, True)
        elif self.number == CHASE and self.at is None:
            middle, up = self.points(MIDDLE)[0], self.points(UP)
            high = math.dist(captain.enemy.pos, up[-1]) < math.dist(captain.enemy.pos, middle) / 2  # he is still at the device
            if captain.run([*(up[::-1][1:] if high else ()), middle]):
                self.at = MIDDLE
        elif self.number == CHASE and captain.near(self.standing(), self.spot(BLINKS[self.at]), NEAR):
            if self.at == END:
                self.go_on()
            else:
                self.at = END
                captain.blink(self.points(END)[0])
        elif self.number == SHANKS and not any(enemy.prefab_id == SHANK for enemy in alive):
            self.go_on()
