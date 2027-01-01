"""The passcodes of the prison: a big screen shows a sign, and of the terminals below it only the one whose own screen shows the same is right
(docs/strikes.md, "Passcodes"). A step of a course with the key `code` has one."""
import itertools
import math
import random
import time

import missions
import strikes

# Status_state (UConst.SceneEntityStatus): the client shows a sign when it is RIGHT or WAITS
RIGHT, WRONG, WAITS = 2, 3, 4
IDENTIFYING, UNIDENTIFIED = 5, 7  # of a terminal: the ring around its button is blue or red
OUTSIDE, INSIDE = (1, 2, 3, 4), (2, 3, 4, 5)  # UConst.GraphicTagType: a sign is one of these with one of those in it
INNER, OUTER, WHOLE = 1, 2, 3  # UConst.HalfPatternFlagEnum: what of it the screen of a terminal shows
DARK, BRIGHT = 0, 11  # halfFlag of the big screen: which of the two parts shine
INTERACT = 99  # InteractData: "Interact"
NEARER = 1.0  # metres: where the level script puts it, the sign is behind the big screen; ours
MISMATCH = "gt01206"  # MessageData: only the raid has one
WINDOW, NODE, NODES = 30.0, "controlRoomCode", itertools.count(1)  # local interval between the two correct halves in The Menace Above
EACH = 2.0  # seconds from one of the nodes below the big screen to the next, in the harder form; ours. At the end the client itself waits for five more
TITLE, ORDER = "Passcode", "Enter the two signs in the order in which they appear on the big screen."
SECOND = "Enter the second sign before the time runs out."
AGAIN = 3.0  # seconds until a terminal that was wrong can be used again; ours


class Code:
    """One that is still to be entered. screens: the names of the big one and of the sign on it, terminals: (its name, that of its own
    screen) of each. halves: every terminal shows only a part, and two of them make the sign.

    nodes: the harder form of The Menace Above (https://www.youtube.com/watch?v=MoVkISMbXNk 12:49-15:37, https://www.youtube.com/watch?v=KHZuWgxXDvw
    19:07-20:54). The parts appear one after the other on so many nodes, two at the gate and four in a control room, and have to be entered in that order.
    A part out of turn is as bad as a wrong one, and so is waiting for too long after the first. Of the four nodes two belong to the other control room.
    Here one team goes into both rooms, one after the other, so the other side always enters its own in time."""
    def __init__(self, session, screens, terminals, halves=False, *, lethal=False, nodes=0):
        self.timer, self.nodes, self.node = None, nodes, None  # node: of the line on the left of the screen
        self.order = []  # the terminals, as they have to be used
        self.lethal = lethal  # the two control rooms of The Menace Above
        self.session, self.halves, self.things = session, halves, missions.script(session.dungeon)
        self.by = {thing["Edit"].get("editName"): key for key, thing in self.things.items()}
        if halves:
            some = len(terminals) // 2
            signs = [(sign, 0, OUTER) for sign in random.sample(OUTSIDE, some)] + [(0, sign, INNER) for sign in random.sample(INSIDE, some)]
            right, sign = {signs[0], signs[-1]}, (signs[0][0], signs[-1][1])
        else:
            signs = [(*sign, WHOLE) for sign in random.sample([*itertools.product(OUTSIDE, INSIDE)], len(terminals))]
            right, sign = {signs[0]}, signs[0][:2]
        turns = sorted(random.sample(range(nodes), 2)) if nodes else []  # when his own two appear
        random.shuffle(turns)
        random.shuffle(signs)
        self.all, self.done, self.wrong, self.taken = [], False, set(), set()
        back, front = screens
        self.back = self.put(back, None, Status_state=WAITS)
        now = time.time()
        clock = {"inHardMode": True, "teachScreen": nodes == 2, "loopShowDt": EACH, "randomGraphicTagIdx": turns[0], "randomGraphicPointTagIdx": turns[1],
                 "graphicTagShowTime": now + turns[0] * EACH, "graphicPointTagShowTime": now + turns[1] * EACH} if nodes else {}
        self.sign = self.put(front, self.nearer(front, [name for name, _ in terminals]), graphicTag=sign[0], graphicPointTag=sign[1],
                             halfFlag=DARK, Status_state=WAITS, **clock)
        self.terminals = {}  # entity id -> the entity id of its screen
        self.right = set()  # those that are still to be used
        for (name, screen), one in zip(terminals, signs):
            shown = self.put(screen, None, graphicTag=one[0], graphicPointTag=one[1], halfPatternFlag=one[2], Status_state=WAITS)
            eid = self.put(name, None, Status_state=IDENTIFYING, **strikes.usable(INTERACT, 0, None))
            self.terminals[eid] = shown
            if one in right:
                self.right.add(eid)
                if nodes:
                    self.order.append((turns[one[2] == INNER], eid, 10 if one[2] == INNER else 1))  # the last: what of halfFlag shines then
        self.order.sort()
        if nodes:
            self.tell(TITLE, ORDER)

    def tell(self, title=None, text=None, seconds=0.0):
        """The line on the left, for all (Crew.set). Each one has a node of its own: the client does not show what changes in one that is there."""
        if self.node:
            self.session.set_attr(self.session.avatar_id, ["Task_taskUIControlNodes", self.node], None)
        self.node = f"{NODE}{next(NODES)}" if text else None
        if text:
            strikes.objective(self.session, self.node, title, text, len(self.taken), 2, seconds=seconds)

    def early(self, eid):
        """It is right, but not yet."""
        return bool(self.order) and eid in self.right and eid != next(one for _, one, _ in self.order if one in self.right)

    def nearer(self, name, others):
        """A little nearer to those who look at it from the terminals."""
        spot = missions.place(self.things[self.by[name]])
        middle = [sum(axis) / len(others) for axis in zip(*(missions.place(self.things[self.by[other]]) for other in others))]
        far = math.dist(spot[::2], middle[::2])
        return [a + (b - a) / far * NEARER * (axis != 1) for axis, (a, b) in enumerate(zip(spot, middle))]

    def put(self, name, spot, **props):
        key = self.by[name]
        thing = self.things[key]
        eid = self.session.create_in_space(thing["Type"], {
            **missions.ids(self.things, key), "charid": thing["Property"]["charid"], **props}, spot or missions.place(thing))
        self.all.append(eid)
        return eid

    def use(self, eid):
        """He enters what this one shows. Whether the passcode is complete now."""
        if eid not in self.terminals or self.done:
            return False
        session, screen = self.session, self.terminals[eid]
        if eid in self.right and eid not in self.wrong and not self.early(eid):
            self.right.discard(eid)
            self.taken.add(eid)
            session.set_props(screen, {"Status_state": RIGHT, "acceptCounts": 2})
            self.done = not self.right
            if self.lethal and self.halves and not self.done:
                self.timer = object()
                if self.nodes:
                    session.set_props(self.sign, {"halfFlag": self.order[0][2]})
                    self.tell(TITLE, SECOND, WINDOW)
                else:
                    self.tell("Control room", "Match the other half before the code resets.", WINDOW)
                session.later(WINDOW, session.step, lambda token=self.timer: self.expire(token))
            if self.done:
                self.stop()
                session.set_props(self.back, {"Status_state": RIGHT})
                session.set_props(self.sign, {"Status_state": RIGHT, "halfFlag": BRIGHT, "acceptCounts": 2})
        elif eid not in self.wrong and eid not in self.taken:
            self.wrong.add(eid)
            session.set_props(screen, {"Status_state": WRONG})
            session.set_props(eid, {"Status_state": UNIDENTIFIED})
            if self.halves:
                session.entity_call("ShowTipsByMessageID", MISMATCH, eid=session.avatar_id)
            session.later(AGAIN, session.step, lambda: self.clear(eid, screen))
            if self.nodes:
                self.again()
            if self.lethal:
                session.crew.wipe()
        return self.done

    def clear(self, eid, screen):
        self.wrong.discard(eid)
        if screen in self.session.guids:
            self.session.set_props(screen, {"Status_state": WAITS})
            self.session.set_props(eid, {"Status_state": IDENTIFYING})

    def stop(self):
        self.timer = None
        self.tell()

    def expire(self, token):
        """An incomplete pair has to be entered again. The teaching gate has no clock."""
        if self.timer is not token or self.session.acts.code is not self:
            return
        self.again()
        if self.nodes:
            self.session.crew.wipe()

    def again(self):
        """From the start, with the same signs."""
        self.stop()
        for eid in self.taken:
            self.session.set_props(self.terminals[eid], {"Status_state": WAITS, "acceptCounts": 0})
        self.right.update(self.taken)
        self.taken.clear()
        if self.nodes:
            self.session.set_props(self.sign, {"halfFlag": DARK})
            self.tell(TITLE, ORDER)

    def remove(self):
        self.stop()
        for eid in self.all:
            if eid in self.session.guids:
                self.session.remove_entity(eid)
