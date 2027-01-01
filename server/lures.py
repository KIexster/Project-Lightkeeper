"""Enemies go for what somebody has summoned (docs/upgrades.md): the Illusions of Estela and the Clones of Ning Fei. NPCLogicPrefab says of both that
enemies do not ignore them (ignoredByMonster), and how much health they have (maxhp).

The client says whom a bullet has hit, but for a thing of ours it does so only sometimes. So what has not been said when the bullet must be there is
chance, as for the bots (bots.py). That, and how an enemy chooses, is ours."""
import math
import random
import time
import types

import bots
import combat
import enemies


class Lure:
    """One of them, with what the server asks of somebody whom an enemy goes for."""
    def __init__(self, owner, key, sight):
        self.owner, self.key, self.sight = owner, key, sight
        self.avatar_id, self.yaw = sight.name, 0.0
        self.combat = types.SimpleNamespace(dead=False, wound=self.wound)

    @property
    def position(self):
        return self.sight.spot

    @property
    def there(self):
        return self.owner.traits.scenery.all.get(self.key) is self.sight and self.sight.life > 0

    def wound(self, enemy, damage, skill=None):
        if self.there and damage > 0:
            self.owner.traits.scenery.shot(self.key, enemy, damage, skill, self.owner)


class Lures:
    """Those that the enemies of a session can go for."""
    def __init__(self, session):
        self.session = session
        self.known = {}  # the name of one -> Lure
        self.goes = {}  # enemy -> [Lure or None, until when]
        self.flying = []  # (when, the number of the bullet or None, enemy, Lure, damage, skill)

    def look(self):
        """Who is there now."""
        there = {}
        for owner in (self.session, *self.session.others.seen()):
            for key, sight in owner.traits.scenery.all.items():
                if sight.lure and sight.life > 0 and sight.name:
                    known = self.known.get(sight.name)
                    there[sight.name] = known if known and known.sight is sight else Lure(owner, key, sight)
        self.known = there

    def bait(self, enemy):
        """Whom of them this enemy goes for, if it does."""
        one, _ = self.goes.get(enemy.eid, (None, 0.0))
        return one if one and one.there else None

    def taunted(self, among):
        """{enemy: who forces it to go for him}: so many of the nearest, as the kit says."""
        forced = {}
        for one in self.known.values():
            most, far = one.owner.traits.kit.taunts(one.key)
            near = sorted((math.dist(enemy.pos, one.position), n) for n, enemy in enumerate(among) if enemy.eid not in forced)
            forced.update((among[n].eid, one) for away, n in near[:most] if away <= far)
        return forced

    def tick(self, now):
        self.look()
        if self.known and self.session.position:
            among = [enemy for group in self.session.enemies.near() if group.alert for enemy in group.members if self.session.monsters.get(enemy.eid, 0) > 0]
            forced = self.taunted(among)
            for enemy in among:
                self.choose(enemy, forced.get(enemy.eid), now)
        elif self.goes:
            for eid in list(self.goes):
                self.leave(eid)
        due, self.flying = [shot for shot in self.flying if shot[0] <= now], [shot for shot in self.flying if shot[0] > now]
        for _, number, enemy, one, damage, skill in due:
            if number is None or self.session.combat.caught(number):  # else the client has said what it hit
                one.combat.wound(enemy, damage, skill)

    def choose(self, enemy, forced, now):
        """Whom it goes for: who taunts it; else the nearest of the player and these, or any of those who are about as near."""
        before, until = self.goes.get(enemy.eid, (None, 0.0))
        there = before and before.there
        if enemy.strike or enemy.led or forced is before and there or not forced and now < until and (there or not before):
            return
        who = enemy.whom or self.session
        those = [forced] if forced else [who, *self.known.values()]
        near = min(math.dist(enemy.pos, one.position) for one in those)
        one = random.choice([one for one in those if math.dist(enemy.pos, one.position) <= near * enemies.NEARER + 1.0])
        self.goes[enemy.eid] = [None if one is who else one, now + random.uniform(*bots.PICKS)]
        if self.goes[enemy.eid][0] is not before:
            self.turn(enemy)

    def leave(self, eid):
        had, _ = self.goes.pop(eid)
        enemy = had and self.session.enemies.find(eid)
        if enemy and eid in self.session.guids:
            self.turn(enemy)

    def turn(self, enemy):
        """The client shows at whom it looks."""
        self.session.set_props(enemy.eid, {"targetID": self.session.enemies.target(enemy).avatar_id.decode()})

    def fly(self, seconds, number, enemy, one, damage, skill):
        self.flying.append((time.monotonic() + seconds, number, enemy, one, damage, skill))

    def shot_at(self, enemy, damage, skill, number=None):
        """An enemy has shot. Whether it was at one of these."""
        one = self.bait(enemy)
        if one and random.random() < bots.AT_HIM:
            self.fly(math.dist(enemy.pos, one.position) / bots.SPEED, number, enemy, one, damage, skill)
        return bool(one)

    def struck(self, enemy, skill, blow):
        """An enemy strikes at one of them, or beams. Whether it does."""
        one = self.bait(enemy)
        other = {frame["frameId"] for _, frame in blow.areas} | {frame["frameId"] for _, frame in blow.parts if frame["Type"] in combat.BULLETS}
        damage = max((cost for frame, cost in blow.damage.items() if frame not in other), default=0.0)
        if one and damage:
            self.fly(blow.seconds / 2, None, enemy, one, damage, skill)
        return bool(one)

    def near(self, enemy, costs, skill=None):
        """Something goes off. costs: what it does to somebody there."""
        for one in list(self.known.values()):
            one.combat.wound(enemy, costs(one.position), skill)
