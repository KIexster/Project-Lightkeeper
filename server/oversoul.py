"""The Oversoul of Crota's End (200604, 200608): it comes while Crota can be hurt, and only who is Enlightened can hurt it.

From videos of the live game (2027-01-01; docs/crota.md): it comes some seconds after his shield has broken, with a line that counts down
(https://www.youtube.com/watch?v=r_6nHJKGqe8 16:17, https://www.youtube.com/watch?v=dVvSBWIhogE 39:19). If it is still there at the end, the team dies.
If Crota flees before that, it does not matter any more. The client shows its line for 30 seconds (measured in the game), so that is how long it takes.
Ours: when it comes, and that one player alone has longer, because he has to fill the
Chalice himself first. Crota's shield stays down meanwhile, and the whole time to hurt him begins again when the Oversoul is dead."""
import functools
import time

import lines
import strikes

COMES, KILLS, ALONE = 5.0, 30.0, 60.0  # seconds after he can be hurt; until it kills them; the same for one player alone
OPEN = COMES + KILLS  # so long Crota can be hurt. Ours
FLEES = 0.15  # so much of his bar is left when he goes, in three videos of the live game (docs/crota.md)
MESSAGE, NODE = "gt02074", lines.ALONE + "Oversoul"  # MessageData: "The Oversoul has appeared."
SHOOT, FILL = "Shoot the Oversoul!", "Only the Chalice's light hurts the Oversoul. Fill it!"  # each in a node of its own: the client keeps the text of a node


class Oversoul:
    """For the team of a duel (crota.Duel). who: its prefab, its place and where it looks."""
    def __init__(self, duel, who):
        self.duel, self.session, self.who = duel, duel.session, who
        self.eid, self.ends, self.seconds, self.told = None, 0.0, 0.0, {}  # told: player -> the text of his line

    def after(self, seconds):
        """Crota can be hurt in so many seconds."""
        self.session.later(seconds + COMES, self.session.step, self.come)

    def come(self):
        session, duel = self.session, self.duel
        if self.eid or session.acts.duel is not duel or session.monsters.get(duel.boss, 0) <= 0:
            return
        before = set(session.helpers)
        session.reinforce([self.who])
        self.eid = next((eid for eid in session.helpers if eid not in before), None)
        if not self.eid:
            return
        self.seconds = KILLS if len(session.crew.standing()) > 1 else ALONE
        self.ends = time.monotonic() + self.seconds
        if self.seconds == ALONE:
            duel.open()
        for player in session.crew.members():
            player.entity_call("ShowTipsByMessageID", MESSAGE, eid=player.avatar_id)
        self.watch(self.eid)

    def watch(self, eid):
        """How long it still takes, twice a second."""
        if eid != self.eid:
            return
        session, boss = self.session, self.duel.boss
        if session.monsters.get(boss, 0) <= FLEES * session.full.get(boss, 0):
            self.leave()
            return
        left = self.ends - time.monotonic()
        if left <= 0:
            self.leave()
            session.crew.wipe()
            if self.seconds == ALONE:
                self.duel.rise()
            return
        for player in session.crew.members():
            self.tell(player, SHOOT if player in self.duel.cup.lit else FILL, left)
        session.later(0.5, session.step, functools.partial(self.watch, eid))

    def tell(self, player, text, left):
        """The client counts the seconds by itself."""
        if self.told.get(player) != text:
            self.quiet(player)
            self.told[player] = text
            player.crew.later(functools.partial(strikes.objective, player, NODE + text[0], "The Oversoul", text, 0, 1, False, seconds=left))

    def quiet(self, player):
        if text := self.told.pop(player, None):
            player.crew.later(player.set_attr, player.avatar_id, ["Task_taskUIControlNodes", NODE + text[0]], None)

    def shuts(self, monster, who):
        """Whether what he does to it does nothing."""
        return monster == self.eid and who not in self.duel.cup.lit

    def gone(self, eid):
        """It is dead."""
        if eid != self.eid:
            return
        if self.seconds == ALONE:
            self.duel.open(OPEN)
        self.hush()

    def hush(self):
        self.eid = None
        if not self.told:
            return
        for player in [*self.told]:
            self.quiet(player)
        if self.session.monsters.get(self.duel.boss, 0) > 0:  # the client does not show the line before this one again by itself
            self.session.tell_again()

    def leave(self):
        """It goes: the team is dead, or Crota has fled."""
        if eid := self.eid:
            self.hush()
            if eid in self.session.helpers:
                self.session.helpers.remove(eid)
            self.session.remove_entity(eid)
