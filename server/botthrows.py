"""The abilities of the bots: Ikora's Twin Satellites and Wolf's flames, the two characters that they play, against players (Throws) and against enemies
(Hunts). In the PvP modes where they are somebody else they throw nothing.

What a client says of these two was recorded on 2026-12-31 with the real buttons, and the clients of the players hear the same of a bot. How much it costs,
how far it reaches and how long it recharges is from SkillLiteParamData. When a bot throws, how well he aims and that the server
says whom it hits is ours: a bot has no client to report it."""
import base64
import collections
import math
import random

import combat
import gate
import lasting

CAST, CASTED = 304, 305  # states of who uses an ability
NEAR, FAR = 5.0, 22.0  # metres to his opponent
FIRST = (4.0, 20.0)  # seconds after he has seen the first one
LATE = (2.0, 12.0)  # seconds that he keeps it although it has recharged
RESTS = (0.3, 0.8)  # seconds until he shoots again
AIMS = 0.5  # the share of them that go where they should
OFF, PAST = 2.0, (2.0, 5.0)  # metres: so far off are those, and so far beyond their reach the others land
CHEST = 1.0

# number: that of its skill. name: its numbers. begins: seconds until it leaves his hand. ends: until he has his weapon again. speed: metres per second.
# parts: its effects that fly, and what goes off at the end of each. homes: it follows whom it is thrown at
Throw = collections.namedtuple("Throw", "skill cost around recharge begins ends speed parts homes lasts")
THROWS = {
    "h102": Throw(42, "102_a2_02", "102_a2_01", "102_a2_03", 0.4, 1.1, 17.0, ((923, 924), (927, 928)), True, None),
    "h308": Throw(1792, "308_a2_03", "308_a2_02", "308_a2_01", 0.6, 1.4, 40.0, ((1142, 1143),), False, lasting.FLAMES),
}
READIES, LEAVES = 888, 2068  # effects in Wolf's hand before it flies


def skills(role):
    """What the clients have to know that he has, or they do not show it."""
    throw = THROWS.get(role)
    return {throw.skill: {"skillID": throw.skill, "enable": True, "button": 0, "servercid": 0, "cid": 0, "args": {}}} if throw else {}


class Throws:
    """Those of all bots of a match."""
    value = "PVPVal"

    def __init__(self, squad):
        self.squad, self.later = squad, []  # (when, what, with what): what is in the air

    # ---- what is not the same against enemies ----
    @property
    def voice(self):
        return self.squad.voice

    def foes(self, bot):
        """Whom he can hurt."""
        return self.squad.opponents(bot)

    def place(self, one):
        return one.position

    def sees(self, bot, one):
        return self.squad.sees(bot, one)

    def ground(self, x, z):
        return self.squad.ground.heights.get((round(x), round(z)))

    def hurts(self, now, bot, one, throw):
        if one.others.pvp.hurt(bot, self.number(throw.cost) * bot.force, "", False, throw.skill) and throw.lasts and not one.combat.dead:
            one.others.pvp.ails.add(bot, throw.lasts)

    # ---- a throw ----
    def number(self, name):
        return combat.table("SkillLiteParamData").get(name, {}).get(self.value, 0.0)

    def clear(self):
        """The round or the match is over: nothing goes off any more, and who is still throwing takes his weapon again."""
        later, self.later = self.later, []
        for when, what, *rest in later:
            if what == self.ends:
                what(when, *rest)

    def tick(self, now):
        due = sorted((one for one in self.later if one[0] <= now), key=lambda one: one[0])
        self.later = [one for one in self.later if one[0] > now]
        for _, what, *rest in due:
            what(now, *rest)

    def tells(self, bot, *events):
        me = bot.avatar_id.decode()
        self.voice.tells(bot, "SkillLite.HandleTotalSkillLiteEventFromRPC", [[me, *event] for event in events])

    def effect(self, bot, parent, number_, spell, **more):
        me = bot.avatar_id.decode()
        return 2, {3: parent, 2: me, 50: me, 1: number_, 11: spell, 202: 1, **{int(key[1:]): value for key, value in more.items()}}

    def begins(self, bot, whom, now):
        """He throws if he can, instead of shooting."""
        throw = THROWS.get(bot.characters.role)
        if not throw or not self.number(throw.cost):
            return False
        if bot.charged is None:
            bot.charged = now + random.uniform(*FIRST)
        if now < bot.charged or not NEAR < math.dist(bot.position, self.place(whom)) < FAR:
            return False
        bot.charged = now + self.number(throw.recharge) + random.uniform(*LATE)
        bot.again, bot.fired = now + throw.ends + random.uniform(*RESTS), now
        bot.dodged, bot.to, bot.throwing = now, None, now + throw.ends  # he stands while he throws
        cast, bot.bullet = bot.bullet + 2, bot.bullet + 2 + 8
        self.voice.tells(bot, "State.HandleFromRPC", CAST, {"fireType": 51, "skillID": throw.skill})
        self.tells(bot, (1, {10: throw.skill, 1: cast, 202: True}), (5, {57: 1, 1: cast}))
        self.later += [(now + 0.15, self.step, bot, 2, cast), (now + throw.begins - 0.1, self.step, bot, 3, cast),
                       (now + throw.begins, self.flies, bot, whom, throw, cast), (now + throw.ends, self.ends, bot, cast)]
        return True

    def step(self, now, bot, which, cast):
        if not bot.combat.dead:
            self.tells(bot, (5, {57: which, 1: cast}))

    def ends(self, now, bot, cast):
        if not bot.combat.dead:
            self.tells(bot, (5, {57: 5, 1: cast}))
            self.voice.tells(bot, "State.HandleFromRPC", CASTED)
            self.tells(bot, (15, {1: cast}))

    def flies(self, now, bot, whom, throw, cast):
        """It leaves his hand, unless he has fallen before. From then on it is on its way, whatever becomes of him."""
        if bot.combat.dead or not self.place(whom):  # or that one has just left
            return
        if not throw.homes:
            self.tells(bot, self.effect(bot, cast, cast + 2, READIES), self.effect(bot, cast + 2, cast + 4, LEAVES), (11, {1: cast + 4}), (11, {1: cast + 2}))
        for index, (flying, bursts) in enumerate(throw.parts):
            right, body = random.random() < AIMS, cast + 2 + 2 * index if throw.homes else cast + 6
            spot = self.near(self.place(whom), random.uniform(0, OFF) if right else self.number(throw.around) + random.uniform(*PAST))
            x, y, z = bot.position
            hand = [x, y + CHEST + 0.4, z]
            away = max(math.dist(hand, spot), 0.1)
            self.tells(bot, self.effect(bot, cast, body, flying, _68=1, _106=hand, _107=[(b - a) / away for a, b in zip(hand, spot)], _70=0,
                                        _83=base64.b64encode(gate.object_id()).decode()))
            self.later.append((now + away / throw.speed, self.bursts, bot, whom if right and throw.homes else None, throw, body, bursts, hand, spot))

    def near(self, position, off):
        """A place so far away from him, on the ground if it is known there."""
        turn = random.uniform(0, math.tau)
        x, y, z = position[0] + math.sin(turn) * off, position[1], position[2] + math.cos(turn) * off
        height = self.ground(x, z)
        return [x, (height if height is not None and abs(height - y) < 3.0 else y) + CHEST, z]

    def bursts(self, now, bot, whom, throw, body, spell, hand, spot):
        if whom and whom in self.foes(bot) and math.dist(self.place(whom), spot) < FAR and self.sees(bot, whom):
            x, y, z = self.place(whom)
            spot = [x, y + CHEST, z]  # it has followed him, but not through a wall
        away = max(math.dist(hand, spot), 0.1)
        way = [(b - a) / away for a, b in zip(hand, spot)]
        blast = body + 4 if throw.homes else body + 2
        self.tells(bot, (11, {1: body, 7: spot, 4: {7: spot, 42: way}}),
                   self.effect(bot, body, blast, spell, _4={7: spot, 8: spot, 6: [0.0, 1.0, 0.0], 42: way}), (11, {1: blast}))
        for one in self.foes(bot):
            x, y, z = self.place(one)
            if math.dist((x, y + CHEST, z), spot) <= self.number(throw.around):
                self.hurts(now, bot, one, throw)


class Hunts(Throws):
    """Those of the bots in a team (bots.Bots), against enemies. Ours: the numbers of the first level of the ability, and that they grow with the weapon of
    the player whom he follows, as his shots do. RobotExtraRatio: only six numbers of abilities have it, these two among them, and Robot is the client's
    name for a bot. So the bots of live most likely had them, and hit so much harder; that it is meant so is our reading. Against players we leave it out."""
    value = "PVEVal"

    @property
    def voice(self):
        return self.squad

    def foes(self, bot):
        return [one for group in self.squad.session.enemies.near() for one in group.members if self.squad.open(one)]

    def place(self, one):
        return one.pos

    def sees(self, bot, one):
        return True  # Bots.open has looked

    def ground(self, x, z):
        return None  # not known: as high as the enemy

    def hurts(self, now, bot, one, throw):
        if not self.squad.open(one):  # the end of one before it in the same blast has taken it along
            return
        grown = bot.own.skilled() if bot.own else self.squad.grown()
        extra = combat.table("SkillLiteParamData").get(throw.cost, {}).get("RobotExtraRatio", 1.0)
        self.squad.hit(bot, one, self.number(throw.cost) * extra * grown)
        if throw.lasts:
            kind = throw.lasts
            for number in range(1, int(self.number(kind.lasts) / kind.every) + 1):
                self.later.append((now + number * kind.every, self.burns, bot, one, self.number(kind.cost) * grown))

    def burns(self, now, bot, one, amount):
        if one in self.foes(bot):
            self.squad.hit(bot, one, amount)
