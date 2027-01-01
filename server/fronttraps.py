"""The fight "Trap Removal" of the Front Lines (10020201, docs/frontlines.md, "The tasks"): a Captain who lays traps, and flees through them.

Its texts name three parts: "Defeat the Captain laying traps.", "Pursue the Captain and remove the traps along your path." and "Chase and defeat the
fleeing Captain." The script has his way (the end of the room, a platform, a second one, the last room), two points that make him go on, three groups of
mines and lasers, and a terminal before the last room. Ours: how much health he loses first, how near one has to come, that nothing hurts him while
he flees, and when each group of traps is there."""
import frontmines
from fronttasks import Step
from fronttransport import CAPTAIN, FLEES, Chase  # noqa: F401

SCRIPT = "JSM_Frontline_station_01"
LAYS, CHASE, LAST = range(3)
STEPS = (
    Step("rrrYpqRMhn7rS4dHEAXgg4", ("前线队长|初始刷怪笼.1", "初始刷怪笼.2"), look="堕落者地标"),
    Step("9jgHm5GPSbQDYGaErhFbJZ", ("狙击点刷怪笼.",), off="激光正门."),  # they go out as he flees, so that nobody is shut in
    Step("y6MEDCy3R9R3EDAewRCPuE", ("目标房间刷怪笼[上下]层",), use="交互物", off="激光后方"))
WAY = "前往初始房间", "前往房间末端", "跳台起点", "跳台终点"  # MonsterAIPath: through the first room and up to the first platform
PLATFORM, SECOND, ROOM = "跳台终点", "第二跳台", "前往目标房间"
RADARS = {PLATFORM: "中间台", SECOND: "末尾台"}  # SpaceRadar: who comes here makes him go on
TRAPS = {LAYS: ("陷阱初始组", 19.6), PLATFORM: ("陷阱跳台组", 21.8), SECOND: ("陷阱目标房间组", 27.6)}  # the group, and how high its floor is
NEAR = 8.0  # metres from these points, or half of that from him


class Traps(Chase):
    def __init__(self, front, race):
        self.mines = frontmines.Mines(front, SCRIPT)
        super().__init__(front, SCRIPT, race, STEPS)
        self.mines.lay(*TRAPS[LAYS])

    @property
    def goal(self):
        """Where the players have to go now."""
        if self.number == CHASE:
            return self.spot(RADARS[self.at or PLATFORM])
        return self.spot("前线队长") if self.number < CHASE else tuple(self.points(ROOM)[0])

    def tick(self, now, alive, waiting, coming=False):
        self.show()
        self.lasers()
        self.mines.tick(now)
        if self.number == LAST and not self.used:
            self.terminal()
        if self.captain.look(alive, FLEES if self.number < LAST else 0.0, self.number == CHASE):
            self.follow()
        elif not self.captain.coming():
            self.over()
        if not self.full:
            self.tell(self.steps[self.number].text)
        return True

    def follow(self):
        """What he does."""
        captain = self.captain
        if self.number == LAYS and captain.health <= FLEES:
            self.go_on()
            self.switch_off(STEPS[CHASE].off)
            self.mines.lay(*TRAPS[PLATFORM])
            captain.keep(FLEES, True)
        elif self.number == CHASE and self.at is None:
            if captain.run([self.points(name)[0] for name in WAY]):
                self.at = PLATFORM
        elif self.number == CHASE and captain.near(self.standing(), self.spot(RADARS[self.at]), NEAR):
            if self.at == SECOND:
                self.go_on()
                captain.keep(0.0, False)
                captain.blink(self.points(ROOM)[0])
            else:
                self.at = SECOND
                self.mines.lay(*TRAPS[SECOND])
                captain.blink(self.points(SECOND)[0])

    def hit(self, session, eid):
        return super().hit(session, eid) or self.mines.hit(session, eid)

    def end(self):
        super().end()
        self.mines.end()
