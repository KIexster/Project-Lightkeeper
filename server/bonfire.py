"""The bonfire in the Wolf Den on Christmas Eve and New Year's Eve (docs/clan.md): people meet there, a board counts down to midnight, then there are fireworks.

The client has all of it (FestivalBonfireEntity), with a line of its own: "The Den Bonfire is burning bright, and everyone's begun to gather." It shows what the
properties say, and the server only sets them. What the live server sent is not known, only when the two evenings
were, and that there were fireworks at the countdown. The places are ours."""
import datetime
import time

import haven

ENTITY, MODEL, SIT = "FestivalBonfireEntity", "ch9001", 208  # BaseModel: a bonfire of the clans; InteractData "New Year's bonfire"
PANEL = "ClanHouseFestivalBonfire"  # PanelJumpLogic: one sits down at it
SEATED = 6400016  # DressData "sit": on the ground. Ours
EVES = (12, 24), (12, 31)
CLOSED, READY, PREHEAT, COUNTDOWN, LAST, FIREWORKS, FIREWORKS_END, BEFORE_END, END = range(9)  # UConst.FestivalBonfireTimeStage
OUT, SMALL, BURNS, BIG, SMALLER = 1, 2, 3, 4, 5  # UConst.FestivalBonfireFlameState
# When a stage begins, in seconds from midnight, and how the fire burns then. Which flame belongs to which stage is from the client. On live it went from 20:00 to
# 01:00 (Weekly Patch Notes 1218, December 2025); the steps in between are ours, and so is the clock: that of the computer that the server runs on
PLAN = ((-14400, READY, OUT), (-13500, PREHEAT, SMALL), (-3600, COUNTDOWN, BURNS), (-60, LAST, BURNS), (0, FIREWORKS, BIG), (900, FIREWORKS_END, BIG),
        (1800, BEFORE_END, SMALLER), (3300, END, OUT))
OVER = 3600
PLACE = (-36.5, 1.05, 28.2)  # ours, as all places here: on the square, right in front of where one comes in
BOARD, SIZE = [0.0, 4.2, 0.0], 3.0  # the board: over the fire, and how large
ROCKETS = ["e32184", "e32185", "e32186", "e32187", "e32188", "e32189"]  # BaseModel "fireworks 1" to "6"
SKY = [(-10.7, 13.0, -4.5), (-4.0, 17.0, 6.2), (2.1, 20.0, 18.1), (1.8, 17.0, 29.5), (0.8, 13.0, 42.1)]  # where they burst: over the roofs that one sees from there


def midnight(now):
    """The midnight of an evening with a bonfire, if it is one or has just been one."""
    day = datetime.datetime.fromtimestamp(now)
    for eve in day, day - datetime.timedelta(days=1):
        if (eve.month, eve.day) in EVES:
            end = datetime.datetime(eve.year, eve.month, eve.day) + datetime.timedelta(days=1)
            if PLAN[0][0] <= now - end.timestamp() < OVER:
                return end.timestamp()


def stage(now):
    """What there is to see: {the properties that change}, or None without a bonfire."""
    end = midnight(now)
    if end is None:
        return None
    which = max(i for i, one in enumerate(PLAN) if one[0] <= now - end)
    until = PLAN[which + 1][0] if which + 1 < len(PLAN) else OVER  # to the board the client adds the last minute itself (CountdownTick)
    return {"stage": PLAN[which][1], "bonfireFlameState": PLAN[which][2], "curStageEndTime": end + until}


class Bonfire:
    """The one that a session's player sees. All see the same: it goes by the clock."""
    def __init__(self, session):
        self.session = session
        self.leave()

    def leave(self):
        self.eid, self.shown = None, {}

    def tick(self):
        here = self.session.den.data and stage(time.time())
        if not here:
            if self.eid:
                self.session.remove_entity(self.eid)
                self.leave()
            return
        if not self.eid:
            self.eid = self.session.create_in_space(ENTITY, {
                "charid": MODEL, "createTime": time.time(), "rotation": [0.0, 0.0, 0.0], **haven.usable(SIT, PANEL), "Status_state": haven.READY, **here,
                "actID": SEATED, "radius": 2.5, "randomRadius": 6.0, "randomTimeMin": 0.5, "randomTimeMax": 2.0, "interactEffectOffset": [0.0, 1.0, 0.0],
                "scoreboardOffset": BOARD, "scoreboardScale": SIZE, "fireworksConf": [{"pos": list(one), "effectList": ROCKETS} for one in SKY]}, PLACE)
        elif new := {name: value for name, value in here.items() if self.shown.get(name) != value}:
            self.session.set_props(self.eid, dict(sorted(new.items())))  # the end of the stage, then the stage
        self.shown = here
