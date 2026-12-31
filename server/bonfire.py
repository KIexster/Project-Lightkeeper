"""The bonfire in the Wolf Den on Christmas Eve and New Year's Eve (docs/clan.md): people meet there, a board counts down to midnight, then there are fireworks.

The client has all of it (FestivalBonfireEntity): it shows what its properties say, and the server only sets them. What the live server sent is not known, only
that there was a bonfire on both evenings, with fireworks at the countdown. Places and times are ours."""
import datetime
import time

import haven

ENTITY, MODEL, SIT = "FestivalBonfireEntity", "ch9001", 208  # BaseModel: a bonfire of the clans; InteractData "New Year's bonfire"
PANEL = "ClanHouseFestivalBonfire"  # PanelJumpLogic: one sits down at it
SEATED = haven.SEATED  # DressData. Ours: as on a bench
EVES = (12, 24), (12, 31)
CLOSED, READY, PREHEAT, COUNTDOWN, LAST, FIREWORKS, FIREWORKS_END, BEFORE_END, END = range(9)  # UConst.FestivalBonfireTimeStage
OUT, SMALL, BURNS, BIG, SMALLER = 1, 2, 3, 4, 5  # UConst.FestivalBonfireFlameState
# When a stage begins, in seconds from midnight, and how the fire burns then. Which flame belongs to which stage is from the client, the times are ours, in the
# time of the computer that the server runs on
PLAN = ((-7200, READY, OUT), (-5400, PREHEAT, SMALL), (-3600, COUNTDOWN, BURNS), (-60, LAST, BURNS), (0, FIREWORKS, BIG), (600, FIREWORKS_END, BIG),
        (900, BEFORE_END, SMALLER), (1800, END, OUT))
OVER = 2100
PLACE, BOARD = (-34.5, 1.1, 24.1), (0.0, 5.0, 0.0)  # ours: in front of where one comes in; the board over it
ROCKETS = ["e32184", "e32185", "e32186", "e32187", "e32188", "e32189"]  # BaseModel "fireworks 1" to "6"
FROM = ((-14.0, 25.0, 6.0), (0.0, 30.0, 14.0), (14.0, 25.0, 6.0))  # where they burst, from the fire. Ours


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
    until = PLAN[which + 1][0] if which + 1 < len(PLAN) else OVER
    if PLAN[which][1] == COUNTDOWN:
        until = 0  # the board counts to midnight, not to its own last minute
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
            at = [[PLACE[i] + one[i] for i in range(3)] for one in FROM]
            self.eid = self.session.create_in_space(ENTITY, {
                "charid": MODEL, "createTime": time.time(), "rotation": [0.0, 0.0, 0.0], **haven.usable(SIT, PANEL), "Status_state": haven.READY, **here,
                "actID": SEATED, "radius": 2.5, "randomRadius": 6.0, "randomTimeMin": 1.0, "randomTimeMax": 4.0, "interactEffectOffset": [0.0, 1.0, 0.0],
                "scoreboardOffset": list(BOARD), "scoreboardScale": 1.0, "fireworksConf": [{"pos": one, "effectList": ROCKETS} for one in at]}, PLACE)
        elif new := {name: value for name, value in here.items() if self.shown.get(name) != value}:
            self.session.set_props(self.eid, dict(sorted(new.items())))  # the end of the stage, then the stage
        self.shown = here
