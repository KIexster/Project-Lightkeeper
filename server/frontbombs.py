"""Bombs of the Cabal in a Front Lines fight (docs/frontlines.md, "The bosses"): one of them leaves one, and thrown at a shield generator it breaks that.

It is the slag of the strikes (orbs.Slag): the client throws it and says what it hits. Ours: everybody has a bomb of his own, so nobody has to wait for
another one's, and one that hits nothing is back after the time of orbs.py."""
import math

import orbs
import strikes

NEAR = 6.0  # metres from a bomb; ours, the client shows the button from 4


class Bomb(orbs.Slag):
    def lie(self, spot):
        self.spot = spot
        super().lie(spot)


class Bombs:
    def __init__(self, plan, spot):
        self.plan, self.spot, self.there = plan, tuple(spot), {}  # session -> (space, his bomb)

    def of(self, session):
        """His bomb, or None."""
        space, bomb = self.there.get(session, (None, None))
        return bomb if space == session.space_id else None

    def tick(self, now):
        import frontlines  # which needs this file itself
        for lines in self.plan.front.people:
            one = lines.session
            if not lines.there():
                continue
            if not (bomb := self.of(one)):
                bomb = Bomb(one, 0, self.spot, lambda thing, one=one: self.plan.blast(one, thing))
                self.there[one] = one.space_id, bomb
            bomb.spots = {eid: frontlines.spot(self.plan.script, self.plan.row[key]) for eid, key in self.plan.targets.get(one, (None, {}))[1].items() if key in (self.plan.row or ())}
            if bomb.own and one.combat.dead:
                bomb.lie(self.spot)
            bomb.tick(now)

    def use(self, session, eid):
        bomb = self.of(session)
        if bomb and bomb.eid == eid and strikes.HAND not in session.ammo and session.position and math.dist(session.position, bomb.spot) <= NEAR:
            bomb.take()

    def leaves(self, session):
        """He does not take part any more, or goes: his hands are empty. If he comes back there is one for him."""
        if bomb := self.of(session):
            bomb.remove()
        self.there.pop(session, None)

    def end(self):
        for one in list(self.there):
            self.leaves(one)
