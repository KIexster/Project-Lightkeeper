"""States that the client shows: the icon with its time, and how somebody looks (invisible, on fire). The server counts what they do elsewhere; without
these two properties nobody sees that they hold (docs/upgrades.md). Which there are and what each looks like is in the client's SkillLite/BuffInfo."""
import time

SYNC, DETAIL = "BuffLite_syncBuffData", "BuffLite_detailBuffData"
FIRST = 700000  # OURS: our numbers for them begin here, so that they are not those of abilities.burn and osiris_fight.py
VEILED, SHORT, CORRUPT, TAUNT, SPOTLIGHT = 1406, 2127, 1483, 1489, 2875  # Siorra: invisible, the same for a moment, the marks, her first talent
ABLAZE = 733  # in the flames of Partridge Sky
EXIT_STEALTH = 121  # StateCmdType: what the client says when a shot or an ability has ended the invisibility there
UNSEEN = "Invisible"  # AvatarStateEnum. In this state the client makes the body and the weapons transparent, takes the player off the radar and tells us
# of every enemy that it cannot see him (NonPlayerPerceptionComponent.IsEntityInSight). A buff does not do that by itself
# buff: how he looks then. Rows of Material, for the body and for the weapons. OURS: there is none for Siorra, this is that of Umeko's Void
HIDES = {VEILED: "sm_310p_yinshen"}


class Buffs:
    """Those that a session's player has or gives."""
    def __init__(self, session):
        self.session = session
        self.on = {}  # (who, buff) -> until when
        self.unseen = False  # whether the client has the player in the state Invisible

    def reset(self):
        """The client makes the player anew, without them."""
        self.on, self.unseen = {}, False

    def vanish(self, look):
        """The player is invisible from now on. look: HIDES; None: he is not any more."""
        if bool(look) == self.unseen:
            return
        self.unseen, me = bool(look), self.session.avatar_id
        # InvisibleEnum: who did it, effects, those of the third person, those of the screen (the buff has its own), the two materials, brighter when he walks
        what = [UNSEEN, {"guid": 1, "stateEffArgs": [me.decode(), "", "", "", look, look, False]}] if look else [UNSEEN]
        for one in (self.session, *self.session.others.watching()):
            one.entity_call("State.EnterStateFromRPC" if look else "State.LeaveStateFromRPC", *what, eid=me)

    def told(self, command):
        """The client says what the player does. A shot or an ability ends the invisibility there, whether it hits or not (InvisibleState)."""
        if command == EXIT_STEALTH and self.unseen:
            self.unseen = False
            self.session.traits.seen()

    def show(self, who, buff, seconds, count=1, most=1, every=0.0):
        """who: the player or an enemy. The same one again begins anew."""
        s = self.session
        if who not in s.guids or seconds <= 0:
            return
        self.clear(who, buff)
        if buff in HIDES and who == s.avatar_id:
            self.vanish(HIDES[buff])
        cid, now = FIRST + buff, time.time()
        self.on[who, buff] = time.monotonic() + seconds
        s.set_attr(who, [SYNC, cid], {"cid": cid, "buffID": buff, "buffLevel": 1, "stackNum": count, "casterID": s.avatar_id.decode()})
        s.set_attr(who, [DETAIL, cid], {
            "cid": cid, "maxStackNum": most, "startTime": now, "endTime": now + seconds, "duration": float(seconds), "effectInterval": float(every),
            "targetID": who.decode()})

    def hide(self, who, buff):
        self.clear(who, buff)
        if buff in HIDES and who == self.session.avatar_id:
            self.vanish(None)

    def clear(self, who, buff):
        if self.on.pop((who, buff), None) is not None and who in self.session.guids:
            for name in (SYNC, DETAIL):  # in this order: the client looks at the second when the first goes
                self.session.set_attr(who, [name, FIRST + buff], None)

    def tick(self, now):
        for (who, buff), until in list(self.on.items()):
            if now >= until:
                self.hide(who, buff)
