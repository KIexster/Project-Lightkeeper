"""An enemy of a Front Lines fight who flees from one place to the next (docs/frontlines.md, "The tasks"). It knows nothing of a certain fight: what
he is, where he goes and how much health he keeps are said by the one who uses it (fronttransport.py)."""
import math

import camps
import enemies

CLOSE = 1.0  # metres: he is there


class Fugitive:
    def __init__(self, front, prefab):
        self.front, self.prefab = front, prefab
        self.eid = self.health = None  # as he is now; which part of his health he has
        self.group = self.enemy = None  # the same, while he lives

    def look(self, alive, least=0.0, immune=False):
        """Each tick: whether he is there. He keeps his health when he comes once more, after a blink or because whoever had him is gone.
        least: the part of his health that no hit takes; immune: whether nothing hurts him at all."""
        self.group, self.enemy = next(((group, enemy) for group in self.front.crowds for enemy in group.members
                                       if enemy.prefab_id == self.prefab and enemy in alive), (None, None))
        if not self.enemy:
            return False
        owner, eid = self.group.owner, self.enemy.eid
        full = owner.full[eid]
        if eid != self.eid:
            self.eid = eid
            if self.health is not None:
                owner.monsters[eid] = self.health * full
                owner.set_props(eid, {"hp": self.health * full})
        self.health = owner.monsters[eid] / full
        self.keep(least, immune)
        return True

    def keep(self, least, immune):
        self.enemy.least = least * self.group.owner.full[self.eid]
        if self.enemy.immune != immune:
            self.group.owner.strikes.protect(self.enemy, immune)

    def coming(self):
        """Whether he is still in one of the waves."""
        return any(self.prefab in prefabs for wave in self.front.waiting for prefabs, _ in wave)

    def run(self, way):
        """He runs there, and stays at the last point. To be called each tick until it says that he is there."""
        end = list(way[-1])
        if math.dist(self.enemy.pos, end) < CLOSE:
            return True
        if not self.enemy.way:
            self.enemy.post = self.group.points[0] = end  # so nothing keeps him on his way, and he does not go back afterwards
            self.group.owner.enemies.walk(self.enemy, [list(point) for point in way], enemies.RUN)
        return False

    def blink(self, spot):
        """He is somewhere else at once."""
        theirs, old = self.group.owner.enemies, self.group
        if old in theirs.groups:
            theirs.remove(old)
            theirs.groups.remove(old)
        camps.Camps.over(old)
        self.front.crowds[self.front.crowds.index(old)] = self.bring([self.prefab], spot, old.props)

    def bring(self, prefabs, spot, props={}):
        """A group that is there at once, whoever else is. It belongs to one of those who fight."""
        lines = next(one for one in self.front.people if one.takes_part() and one.there())
        group = lines.session.enemies.come(None, prefabs, spot, enemies.direction(spot, lines.session.position), None, props)
        lines.session.camps.share(group, lines.field)
        return group

    def near(self, sessions, spot, far):
        """Whether one of them is there, or so near to him that he sees him coming."""
        return any(one.position and (math.dist(one.position, spot) < far or math.dist(one.position, self.enemy.pos) < far / 2) for one in sessions)
