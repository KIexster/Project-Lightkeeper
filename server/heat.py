"""The heatwaves of the operation "Thundering Rails" (train.py): every few seconds the thermal weapons of a warship, or those of the deck, burn whoever is
not behind cover.
From a video (https://www.youtube.com/watch?v=WiX-lpDrxtE, "when a heatwave appears, you hide and wait for it to pass before continuing on", "another
heatwave is coming, but not from the ship, from the front"): where they come, and how often (measured in pictures that are 4.7 seconds apart).
From the client: the messages (MessageData gp09001 and gp09004), what one sees (BuffInfo 3400, "GP2-3 heatwave, screen effect") and the places that are safe
(MovingFireEntity "safe area", each with buff 2489, "GP2-3 immune to burning").
Ours: how large those places are, how long a wave lasts and what it costs."""
import math
import time

import timers

SEEN = 3400  # BuffInfo
LASTS, EVERY = 4.0, 0.5  # seconds of a wave, and between two looks
COSTS = 60.0  # every time: who never hides loses most of his shield in one wave
WIDE, HIGH = 4.0, 5.0  # metres around the middle of a safe place
FIRST = 6.0  # seconds until the first one
HIDE = "TID_ETS_GauntletPrimary_Dream_train_NOD.PURnBU6SE5Mv6j3fSjRoTd.Data.bbList.0.style3_promptText"  # "Hide behind cover to avoid the heatwave."


class Heat:
    """what: "message", "pace" (seconds from one wave to the next), "between" (from where to where along the train), "safe" [places]."""
    def __init__(self, acts, what):
        self.acts, self.session, self.what = acts, acts.session, what
        self.next, self.told, self.burning = time.monotonic() + FIRST, False, set()

    def begin(self):
        """acts.blaze is this by now."""
        for one in self.session.crew.members():
            one.entity_call("ShowTipsByMessageID", self.what["message"], eid=one.avatar_id)
        self.look()

    def exposed(self, one):
        """Whether the heat reaches him."""
        x, y, z = one.position
        low, high = self.what["between"]
        return low < z < high and not any(math.hypot(x - a, z - c) < WIDE and abs(y - b) < HIGH for a, b, c in self.what["safe"])

    def look(self):
        if self.acts.blaze is not self or self.acts is not self.session.acts:
            return
        now = time.monotonic()
        if now >= self.next + LASTS:
            self.next += self.what["pace"]
        hot = {one for one in self.session.crew.standing() if one.position and self.exposed(one)} if now >= self.next else set()
        if hot and not self.told:
            self.told = True
            for one in self.session.crew.members():
                one.entity_call("ShowTips", HIDE, {}, eid=one.avatar_id)
        self.show(hot)
        for one in hot:
            one.combat.wound(None, COSTS, None)
        timers.later(self.session, EVERY, self.look)  # the next step can be one with the same heat

    def show(self, hot):
        for one in hot ^ self.burning:
            one.leviathan.buff(one.avatar_id, SEEN, int(one in hot))
        self.burning = hot

    def leave(self):
        self.show(set())
