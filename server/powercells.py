"""Power cells as big as a player, which one rolls into a slot to charge a launch pad (MovingBall, in the strike "Coliseum": "Use power cells to charge
the portal.", "That portal also seems to require recharge, Wolf.").

From the client and the level script:
- A cell sits fast in its holder (MovingBallStartPoint) while that is NOT_ACTIVE, and comes loose when it is ACTIVE.
- Whoever has pushed it last works out where it rolls and says so twenty times a second (MovingBall.DoPosSync, ReqSyncByClient). The server names that
  player (`lastPushAvatarId`) and passes it on (RespSyncByClient), as with the football (football.py).
- The slot (MovingBallEndPoint) draws in what it has as `trapTargetID` (CabalTrap._StartEnfoceMove).
- A pad throws nobody while it is not ACTIVE (ParabolaLauncherPad.active).
- "Due to the low number of real players, the mechanic is completed in advance."
Ours: that a cell comes loose when those who guard it are dead, that as many cells are needed as there are players, and when one is lost."""
import math
import time

import timers

LOCKED, LOOSE, EMPTY = 256 + 1, 256 + 2, 256 + 3  # Status_state of a holder: SHOW, and NOT_ACTIVE, ACTIVE or BROKEN
DEAD, WORKS = 1, 2  # of the launch pad
NEAR, HIGH = 3.0, 4.0  # metres: the radius of the slot (`shapeArgs`); the cell itself is not low
DEEP = 12.0  # metres below the slot: there is no ground any more. Ours
LOST = 60.0  # seconds that a cell lies somewhere until it is back in its holder: it can be stuck. Ours
BESIDE = 15.0  # metres: while somebody is so near to it, it stays: he may be fighting. Ours
GONE = -1  # courses.GONE
DRAWN = 2.0  # seconds until the slot has drawn a cell in
FEW = "TID_ETS_Strike5_NOD.8iRDs8A5E5WzwYmyz7ewk2.Data.content"  # "Due to the low number of real players, ..."


class Power:
    """The cells for one launch pad. cells: {key of a cell: key of its holder}; slot, pad: their keys; shows: effects when it is charged."""
    def __init__(self, acts, cells, slot, pad, shows=(), line=None):
        import missions
        self.acts, self.session, self.cells, self.slot, self.pad = acts, acts.session, dict(cells), slot, pad
        self.shows, self.line = shows, line
        things = missions.script(self.session.dungeon)
        self.home = {cell: tuple(missions.place(things[cell])) for cell in self.cells}
        self.goal = tuple(missions.place(things[slot]))
        self.loose, self.inside = {}, set()  # cell -> when it has moved for the last time, or None if it is still at home
        self.pushes, self.pusher, self.spot = {}, {}, {}
        self.drawing = None  # the cell that the slot draws in
        self.done = self.over = False
        self.works(DEAD)
        acts.set(slot, LOOSE)
        for cell, holder in self.cells.items():
            acts.set(holder, LOCKED)
            self.lay(cell)

    def works(self, state):
        if eid := self.session.pads.get(self.pad):
            self.session.set_props(eid, {"Status_state": state})

    def lay(self, cell):
        """A new one in its holder."""
        self.acts.set(cell, GONE)
        self.acts.set(cell, LOOSE, lastPushAvatarId="", lastPushFrameIndex=0, isPause=False)
        self.pushes[cell], self.pusher[cell] = 0, None

    def free(self, cells):
        """Those who guard these are dead."""
        for cell in cells:
            if cell in self.cells and cell not in self.loose and not self.over:
                self.loose[cell] = None
                self.acts.set(self.cells[cell], LOOSE)

    @property
    def needed(self):
        return max(1, min(len(self.cells), len(self.session.crew.members())))

    def cell(self, eid):
        return next((cell for cell in self.loose if self.acts.scene.get(cell) == eid), None)

    def moved(self, eid, state, who):
        """The client of who has pushed a cell last says where it is."""
        cell = self.cell(eid)
        if cell is None or cell in self.inside or self.over:
            return
        place = state.get("pos") or ()
        if len(place) != 3 or not all(isinstance(x, (int, float)) and math.isfinite(x) for x in place):
            return
        me = who.avatar_id.decode()
        if state.get("isPush"):
            self.pushes[cell] += 1
            self.pusher[cell] = me
            self.session.set_props(eid, {"lastPushFrameIndex": self.pushes[cell], "lastPushAvatarId": me})
        elif self.pusher[cell] != me:  # somebody else has it by now
            return
        self.session.entity_call("RespSyncByClient", me, {**state, "frame": self.pushes[cell]}, eid=eid)
        if self.loose[cell] is None:
            timers.later(self.session, LOST, lambda: self.look(cell))
        self.loose[cell], self.spot[cell] = time.monotonic(), tuple(place)
        if math.dist(place[::2], self.goal[::2]) < NEAR and abs(place[1] - self.goal[1]) < HIGH:
            self.takes(cell, eid)
        elif place[1] < self.goal[1] - DEEP:
            self.again(cell)

    def look(self, cell):
        """Whether it lies somewhere and nobody gets it on."""
        if self.acts is not self.session.acts or self.over or cell in self.inside or self.loose.get(cell) is None:
            return
        if self.acts.near(self.spot[cell], BESIDE):
            self.loose[cell] = time.monotonic()
        rest = self.loose[cell] + LOST - time.monotonic()
        if rest > 0:
            timers.later(self.session, rest, lambda: self.look(cell))
        else:
            self.again(cell)

    def again(self, cell):
        """It has fallen down, or is stuck."""
        self.loose[cell] = None
        self.lay(cell)

    def takes(self, cell, eid):
        """It is in the slot."""
        self.inside.add(cell)
        self.drawing = cell
        self.session.set_props(eid, {"lastPushAvatarId": "", "isPause": True})
        self.acts.set(self.cells[cell], EMPTY)
        self.acts.set(self.slot, {"trapTargetID": eid.decode()})
        timers.later(self.session, DRAWN, lambda: self.drawn(cell))
        if len(self.inside) >= self.needed and not self.done:
            self.done = True
            timers.later(self.session, DRAWN, self.charged)

    def drawn(self, cell):
        if self.acts is self.session.acts:
            if self.drawing == cell:  # else the next one is on its way in
                self.acts.set(self.slot, {"trapTargetID": ""})
            self.acts.set(cell, GONE)

    def charged(self):
        if self.acts is not self.session.acts or self.over:
            return
        if len(self.inside) < len(self.cells):
            for one in self.session.crew.members():
                one.entity_call("ShowTips", FEW, {}, eid=one.avatar_id)
        if self.line:
            self.session.say(self.line)
        self.end()
        if "charges" in self.acts.step:
            self.session.held()

    def end(self):
        """The pad works from now on: it is charged, or it took them too long."""
        if not self.over:
            self.over = True
            self.works(WORKS)
            for key in self.shows:
                self.acts.set(key, None)
