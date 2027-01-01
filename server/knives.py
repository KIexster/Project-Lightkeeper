"""What a new character throws with Blazing Shot (docs/new-characters.md, "release"): tells the loader where each of the six goes (own_knives.c), and lets him pick them up again.

The client shoots six bullets, one every 0.1 seconds, and says where each hits. They keep their damage, but are as fast as the knives (hotfix.unseen_shots). The knives that one
sees leave his hand all at once with the first of them, and each is there when its bullet hits. knife-hand.osm is in his hand until "release" seconds of first.dat, knife.osm flies.
With "pickup" they lie at the feet of who was hit afterwards, and each that he walks over gives back a share of what the ability costs."""
import asyncio
import math
import time

import roster

BULLETS = 1475, 1622, 1623, 1624, 1625, 1855  # the effects of Blazing Shot, in their order (docs/jaren.md)
EVERY, SPEED = 0.1, 60.0  # seconds between two bullets, and metres a second: of the bullets and of the knives. SPEED is ours
HEARD, SHORTEST = 0.04, 0.05  # seconds: so long after the first bullet the loader knows of it, and what a knife takes at least. Ours
CHEST, HAND, FAR = 1.1, 1.4, 25.0  # metres: where an enemy is hit, how high the hand is, and how far one goes that has no target. Ours
AIMED = 0.9  # the cosine of how far from the way of the bullet the middle of its target can be. Ours
GONE = 3.0  # seconds: longer than any of them flies. Ours
FALLS, RESTS = 0.3, 1.0  # seconds: from the hit to the ground (own_knives.c has the same), and how long one lies before he can have it. Ours
STEP, MOST = 2.5, 12  # metres up or down that he can be from one that he picks up, and how many there are at once: as many as the loader takes. Ours
PICKUP = {"seconds": (1.0, 60.0, 10.0), "share": (0.0, 1.0, 1 / 6), "radius": (0.5, 5.0, 2.0)}  # least, most, usual
KEY_FROM, KEY_WAY, KEY_POS = 106, 107, 27  # USkillLiteContextKey.LogicContextKeyCode
thrown_by = {}  # avatar_id -> [Throw], the last one at the end
_number = 0  # of what was said last: the loader asks for another one


class Knife:
    def __init__(self, throw, place, goal, enemy, feet):
        self.name = int(throw.when * 1000) % 100000000 * 10 + place
        self.throw, self.place, self.enemy = throw, place, enemy
        self.takes = max(SHORTEST, math.dist(throw.start, goal) / SPEED + place * EVERY - HEARD)
        self.goes(goal, feet)

    def goes(self, goal, feet):
        """feet: where who is hit there stands, or None: it does not stay. They lie around him, each pointing another way."""
        self.goal, self.lies = tuple(goal), None
        if feet and self.throw.pickup:
            turn = math.radians(self.place * 60 + 25)
            if self.throw.one:  # on the side of who has thrown it, or the body would hide it
                turn = math.atan2(self.throw.start[0] - goal[0], self.throw.start[2] - goal[2])
            away = 0.8 + 0.2 * (self.place % 3)  # so that his body does not hide them
            self.lies = goal[0] + math.sin(turn) * away, feet[1], goal[2] + math.cos(turn) * away, turn

    @property
    def there(self):
        return self.throw.when + self.takes + FALLS

    def line(self):
        return " ".join([f"{self.name} {self.place} {self.takes:.2f}", *(f"{value:.3f}" for value in (*self.goal, *(self.lies or ())))])


class Throw:
    def __init__(self, session, start):
        self.when, self.space, self.start, self.pickup, self.given = time.monotonic(), session.spaceno, start, first(session).get("pickup"), 0.0
        self.one = single(session)
        self.knives = {}


def first(session):
    return (roster.everybody().get(session.characters.role) or {}).get("parts", {}).get("first") or {}


def single(session):
    return first(session).get("singleKnife", False)


def release(session):
    """Seconds of first.dat until it leaves his hand, or None: he throws nothing."""
    return first(session).get("release")


def aimed(session, data):
    """Whom a single knife is for: [eid], or nobody. The client marks him (hotfix.one_lock) and does not say who it is, but its bullet flies straight to him. Where the
    player looks, we do not know as long as the button is held."""
    start, way = data.get(KEY_FROM), data.get(KEY_WAY)
    if not start or not way:
        return []
    near = []
    for group in session.enemies.near():
        for enemy in group.members:
            to = [a - b for a, b in zip((enemy.pos[0], enemy.pos[1] + CHEST, enemy.pos[2]), start)]
            if session.monsters.get(enemy.eid, 0) > 0 and (far := math.hypot(*to)):
                near.append((sum(a * b for a, b in zip(to, way)) / far, enemy.eid))
    return [max(near)[1]] if near and max(near)[0] > AIMED else []


def said():
    global _number
    _number += 1


def thrown(session, marked, data):
    """The first bullet (Abilities.spell). marked: whom he has marked, as far as we can tell; the bullets go to them in turn."""
    if release(session) is None:
        return
    there = {enemy.eid: enemy.pos for group in session.enemies.near() for enemy in group.members}
    goals = [((x, y + CHEST, z), one, there[one]) for one in marked if one in there for x, y, z in [there[one]]]
    start, way = data.get(KEY_FROM), data.get(KEY_WAY)
    if not goals:
        if not start or not way:
            return
        goals = [(tuple(a + b * FAR for a, b in zip(start, way)), None, None)]
    if not start:
        start = (session.position[0], session.position[1] + HAND, session.position[2]) if session.position else goals[0][0]
    throw = Throw(session, tuple(start))
    for n in range(1 if single(session) else len(BULLETS)):
        goal, one, feet = goals[n % len(goals)]
        throw.knives[n] = Knife(throw, n, goal, one, feet)
    throws = thrown_by.setdefault(session.avatar_id, [])
    throws.append(throw)
    while sum(len(one.knives) for one in throws) > MOST:
        throws.pop(0)
    said()


def hit(session, spell, enemy, what):
    """One of the bullets has hit (Abilities.hit): there its knife goes."""
    throws = thrown_by.get(session.avatar_id)
    if spell in BULLETS and throws and (at := what.get(KEY_POS)) and len(at) == 3 and all(math.isfinite(one) for one in at):
        if knife := throws[-1].knives.get(BULLETS.index(spell)):
            knife.goes(at, session.places.get(enemy) or (knife.throw.pickup and knife.lies))
            said()


def tick(session, now, refund):
    """Ten times a second (Abilities.tick). refund(share): the ability gets back so much of what one use costs."""
    throws = thrown_by.get(session.avatar_id)
    if not throws:
        return
    before = sum(len(one.knives) for one in throws)
    gone = session.combat.dead or release(session) is None
    for throw in throws:
        if gone or throw.space != session.spaceno:
            throw.knives.clear()
        for place, knife in list(throw.knives.items()):
            if not knife.lies:
                if now > throw.when + GONE:
                    del throw.knives[place]
                continue
            x, y, z, _ = knife.lies
            at = session.position
            if now > knife.there + throw.pickup["seconds"]:
                del throw.knives[place]
            elif now > knife.there + RESTS and at and math.hypot(x - at[0], z - at[2]) < throw.pickup["radius"] and abs(y - at[1]) < STEP:
                del throw.knives[place]
                share = min(throw.pickup["share"], 1.0 - throw.given)  # one throw gives back one use at most
                throw.given += share
                refund(share)
                if throw.pickup["look"]:
                    session.traits.scenery.flash(throw.pickup["look"], (at[0], at[1] + CHEST, at[2]))
    throws[:] = [one for one in throws if one.knives]
    if not throws:
        del thrown_by[session.avatar_id]
    if sum(len(one.knives) for one in throws) != before:
        said()


def now(session):
    """"h903 0.200", and for each knife a line: its number, its place in the fan, the seconds that it takes, where to, and if it stays, where it lies and which way it points."""
    if session is None or (leaves := release(session)) is None:
        return ""
    return "\n".join([f"{session.characters.role} {leaves:.3f}", *(knife.line() for throw in thrown_by.get(session.avatar_id, ()) for knife in throw.knives.values())])


async def who_plays(was, wait=5):
    """The number of now() and now(), as soon as the number is not was, or after some seconds, as in clips.who_plays."""
    import gate
    end = time.monotonic() + wait
    while str(_number) == was and time.monotonic() < end:
        await asyncio.sleep(0.02)
    role = await gate.who_plays(None, 0)
    there = [s for s in gate.GateUdp.here.sessions.values() if not s.over and getattr(s, "avatar", None) and s.characters.role == role] if role else []
    return f"{_number} {now(there[-1] if there else None)}"
