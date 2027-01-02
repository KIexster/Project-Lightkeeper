"""Bots for the empty places of a team (docs/bots.md).

A bot is no session: he has no client, and can never be the host. He belongs to the mission (Crew.bots of the host) and stays when only the player of the
host goes. For the clients he is an entity of the class Avatar, as another player is (others.py); as a Robot he has no body.

He walks where the player he follows has walked, so he needs no knowledge of the place. How he follows, looks and is called is ours: what the live bots
did was in their server.

The search fills a team up with them (matches.Party.fill). DRGATE_BOTS=2: so many come into any strike, to look at them."""
import base64
import collections
import itertools
import math
import os
import random
import time
import types

import botposes
import botthrows
import combat
import enemies
import gate
import races

SIZE = 3  # of a team, if nobody says anything else
GAP, APART = 2.5, 1.5  # metres between the player and the first bot, and from one bot to the next
STEP = 0.5  # metres that the player goes until his place is worth remembering
JUMP = 8.0  # metres between two of his places: that was no walking, he has been taken somewhere
LOST = 40.0  # metres of way that a bot may be behind. After that he is put next to the player
HURRY, SLOWEST, EAGER = 9.0, 1.5, 4.0  # metres per second: faster than a player, to catch up, and the last steps. How much faster he is for each metre
BEHIND, NEXT = 12.0, 0.5  # metres of way that he may be behind while he stands and shoots; then he runs until he is so near to his place again
RAISES = 0.3  # seconds from his last step, or from when he sees an enemy, to his first shot: the weapon has to come up
LOWERS = 2.0  # seconds after which a bot takes his weapon down
PACE = 0.3  # seconds without a step after which he stands
STILL = 0.2  # metres per second: faster than that is no standing
SPRINTS, JOGS = 6.0, 5.0  # metres per second: from the first on he sprints, and goes on with it down to the second
EYES, CHEST = 1.6, 1.0  # metres above the ground: where his weapon is, and where he aims
AHEAD = 0.5  # metres in front of him: the muzzle. Recorded: 1.5 to 1.8 metres from his feet
HEALTH = {"hp": 250.0, "shield": 500.0}  # as the bots of the races
BACK = {"hp": 50.0, "shield": 125.0}  # what comes back in a second, as for a player without anything (combat.py)
CAMP = 2  # that of the players
RANGE = 45.0  # metres: whom he shoots at is not farther away
HITS, MISS = 0.4, 1.5  # the share of his shots that hit, and how many metres the others go past
SHOTS, REST = (5, 9), (0.8, 1.8)  # how many shots he fires one after the other, and the seconds until he fires again
WEAPONS = {"emptyhand": "aw00000", "kinetic": "aw01c02", "energy": "aw15c01"}
TRIGGER = 100001  # the skill of every weapon (WeaponData.weaponSkillLiteID): without it the client shows no shot of his
TRIGGERS = TRIGGER, 100002, 100003, 100009  # those of the weapons of the characters: a bow and the like have their own
FIRE, FIRED = 316, 317  # states of who shoots
HIT_NOTHING = 5  # BulletStateEnum.HITEMPTY
AT_HIM, SPEED = 0.35, 60.0  # the share of the shots at a bot that hit him, and metres per second that they fly
BESIDE, PICKS = 15.0, (4.0, 8.0)  # metres from the player that an enemy sees: it can go for a bot there, too. Seconds until it chooses again
RISES = 20.0  # seconds after which he gets up by himself, if nobody has helped him
FACE = {"dataVersion": [1], "face": ["fh01"], "hairColor": [105], "faceColor": [10201], "hair": ["hch00"]}


def names(count, taken=()):
    """Bots who are free: [(name, character, body)]."""
    return [one[:3] for one in races.BOTS if one[0] not in taken][:count]


def ready(name):
    """What the window with READY shows of one. He is ready at once."""
    return {"uid": 0, "name": name, "teamLevel": 1, "camp": CAMP, "confirmState": 1, "chapterLevel": 1, "season_level": 1, "plaqueID": 0, "curTitle": 0,
            "curRankTitle": {}, "guildBrief": "", "psRank": 0, "troveRank": 0}


class Body:
    """His health: what Combat is for a player, as far as others ask for it."""
    def __init__(self, bot):
        self.bot, self.dead, self.ghost, self.hurt = bot, False, None, 0.0  # ghost: where he lies; hurt: when something has hit him last
        self.life, self.full = dict(bot.health), dict(bot.health)
        self.rises, self.told, self.killer = math.inf, set(), ""  # when he gets up by himself; the clients that know that he is dead; and who it was

    def show(self, **life):
        self.life.update(life)
        self.bot.others.public.update(life)
        for one in self.bot.seen_by():
            one.set_props(self.bot.avatar_id, life)

    def wound(self, enemy, damage):
        """As Combat.wound: the shield catches it first."""
        now = time.monotonic()
        if self.dead or now < self.hurt or damage <= 0:
            return
        self.lose(damage * (self.bot.own.harder(self.bot, enemy) if self.bot.own else self.bot.host.combat.harder(enemy)), enemy.eid.decode(), now)
        if self.dead:
            self.bot.log(f"bots: {enemy.prefab_id} has killed {self.bot.avatar['name']}")
            for one in self.bot.host.crew.members():
                one.perks.happened("a teammate is down")  # perks.FELL
            self.bot.beaten()

    def lose(self, damage, killer, now):
        self.hurt = now
        caught = min(self.life["shield"], damage * combat.SHIELD_RATE)
        self.show(shield=self.life["shield"] - caught, hp=max(0.0, self.life["hp"] - (damage - caught / combat.SHIELD_RATE) * combat.HEALTH_RATE))
        if self.life["hp"] <= 0 and not self.bot.falls(killer):
            self.dead, self.ghost, self.rises, self.killer = True, self.bot.position, now + self.bot.sleeps, killer
            self.told.clear()
            self.bot.strikes.deaths += 1
            self.bot.shots, self.bot.speed = 0, 0.0
            self.bot.way.clear()

    def tick(self, now, seconds):
        if self.dead:
            spot = self.ghost or self.bot.position
            for one in self.bot.seen_by():  # also somebody who has come later
                if one.avatar_id not in self.told:
                    self.told.add(one.avatar_id)
                    one.entity_call("State.HandleFromRPC", combat.STATE_DIE, {
                        "fromEntityID": self.killer, "fallDead": False, "rebornPosition": list(spot), "ghostUseServerPos": list(spot),
                        "type": 0, "dir": 0, "zone": "", "elementType": 0}, eid=self.bot.avatar_id)
            return
        more = {name: min(self.full[name], self.life[name] + BACK[name] * seconds)
                for name, after in (("hp", combat.HEALTH_AFTER), ("shield", combat.SHIELD_AFTER)) if self.life[name] < self.full[name] and now - self.hurt > after}
        if more:
            self.show(**more)

    def stand_up(self, yaw):
        if self.dead:
            self.dead, self.rises, self.hurt = False, math.inf, time.monotonic() + combat.SAFE
            self.show(**self.full)
            for one in self.bot.seen_by():
                one.entity_call("State.HandleFromRPC", combat.STATE_REBORN, {"direction": yaw, "pitchAngle": 0.0}, eid=self.bot.avatar_id)


class Bot:
    """Has what the server asks of a player who is seen by others, and what a match needs of him."""
    bot, over, arrived, settled, landed = True, False, True, True, True
    sleeps = RISES
    gun = WEAPONS["kinetic"]  # what he shoots with
    snd_nxt, snd_buf = 0, ()  # who helps him waits until both have acknowledged it (revive.py): he has no connection

    def __init__(self, host, name, role, body, position, yaw, own=None):
        """own: a character of the player, with all that he has given him (doubles.Double)."""
        self.own, self.health = own, own.health if own else HEALTH
        self.host, self.crew, self.role = host, types.SimpleNamespace(lead=host), role  # host: the session of the mission
        self.avatar_id = own.eid if own else base64.b64encode(gate.object_id())
        self.avatar = {"name": name, "roleid": self.avatar_id.decode()}
        self.position, self.yaw = tuple(position), yaw
        self.combat = Body(self)
        self.sparrow = types.SimpleNamespace(eid=None, ridden=None, seen=None, spot=None)
        self.strikes = types.SimpleNamespace(deaths=0)  # which death of his it is (revive.py)
        self.way, self.speed = collections.deque(), 0.0
        self.waits = True  # he has not walked since he was put somewhere
        self.whom, self.shots, self.again = None, 0, 0.0  # the enemy he shoots at, how many shots are left of these, and when he can fire again
        self.stepped, self.fired, self.bullet, self.flies = -9.0, -9.0, 1, False  # when he took his last step and fired; the number of his last shot, and whether something of it is still to end
        self.burst, self.shown, self.flown = None, 0, []  # the number of the shots that belong together, how many he has fired at all, and the bullets in the air: (number, id if it hits nothing)
        self.late, self.pitch = False, 0.0  # whether he has to catch up before he shoots again; how far down he looks
        self.stands = 0.0  # until when he stands to shoot (raiders.py)
        self.posed, self.pace, self.sprints = 0.0, 0.0, False
        self.sway = sum(name.encode()) % 60 / 10.0
        self.steps = self.sway / 6.0  # how far he is in his steps, and in his breath: not in step with the others
        self.others = types.SimpleNamespace(body=b"", revive=types.SimpleNamespace(by=None), pvp=types.SimpleNamespace(camp=host.others.pvp.camp), public={
            **self.health, "maxhp": self.health["hp"], "maxshield": self.health["shield"], "name": name, "uid": 0, "charid": body, "camp": CAMP, "level": 1,
            "Role_roleID": role, "Reliquary_nowReliquaryID": int(role[1:]), "Weapon_usingSlot": "kinetic",
            "Equip_showWeaponItems": {slot: {"weaponID": weapon, "dyeColor": 0} for slot, weapon in WEAPONS.items()},
            "Equip_weaponUid": {slot: f"{weapon}_{slot}" for slot, weapon in WEAPONS.items()},
            "Dress_dressData": {"vehicle": 0, "teleportEffect": 0, "ghost": 6110002, "helmet": 0, "roleDress": 0, "reliquary": 0},
            "Head_faceID": "fh01", "Head_faceCreateData": FACE,
            "SkillLite_skillData": {TRIGGER: {"skillID": TRIGGER, "enable": True, "button": 0, "servercid": 0, "cid": 0, "args": {}}, **botthrows.skills(role)}})
        if own:
            self.arms(own)
        self.characters, self.charged = types.SimpleNamespace(role=role), None  # when he can throw again (botthrows.py)
        self.throwing = 0.0  # until when he stands because of a throw

    def arms(self, own):
        """He looks like a character of the player, and has the weapons of that one."""
        self.gun = own.gun
        weapons = {"emptyhand": WEAPONS["emptyhand"], "kinetic": own.gun, "energy": own.weapons.get("energy", {}).get("weaponID") or WEAPONS["energy"]}
        skill, public = combat.table("WeaponData").get(own.gun, {}).get("weaponSkillLiteID", TRIGGER), self.others.public
        public.update(own.looks, Equip_weaponUid={slot: f"{weapon}_{slot}" for slot, weapon in weapons.items()}, Equip_showWeaponItems={
            slot: {"weaponID": weapon, "dyeColor": own.weapons.get(slot, {}).get("dyeColor", 0)} for slot, weapon in weapons.items()})
        public["SkillLite_skillData"][skill] = {**public["SkillLite_skillData"][TRIGGER], "skillID": skill}

    dungeon, offline, spaceno, space_id = (property(lambda self, name=name: getattr(self.host, name, None)) for name in ("dungeon", "offline", "spaceno", "space_id"))

    def seen_by(self):
        return [one for one in self.host.crew.members() if one.others.shown.get(self.avatar_id) is self and one.arrived and one.settled]

    def log(self, text):
        self.host.log(text)

    def beaten(self):
        """An enemy has killed him."""

    def entity_call(self, *args, **more):
        """He has no client."""

    def set_props(self, *args):
        """He has no client."""

    def teleport(self, position, yaw):
        self.put(position, yaw)

    def falls(self, killer):
        """True: he is not dead yet, although he has no health left."""
        return False

    def face(self, spot):
        x, y, z = self.position
        self.yaw = math.atan2(spot[0] - x, spot[2] - z)
        self.pitch = math.atan2(y + EYES - spot[1] - CHEST, max(1.0, math.hypot(spot[0] - x, spot[2] - z)))

    def pose(self, now):
        """How his body moves (botposes.py). He gets on in his steps as far as he gets on the ground."""
        seconds, self.posed = min(PACE, now - self.posed), now
        if self.speed > STILL:
            self.stepped, self.pace = now, self.speed
        if now - self.stepped < PACE:
            self.sprints = self.pace > (JOGS if self.sprints else SPRINTS)
            run = botposes.run(self.sprints, self.role, self.gun)
            self.steps = (self.steps + self.pace * seconds / run.metres) % 1.0
            self.others.body = run.body(self.steps, self.role, self.gun)
        elif self.whom or self.shots or now < self.stands or now - self.fired < LOWERS:
            self.others.body = botposes.aims(now + self.sway, self.pitch, self.role, self.gun)
        else:
            self.others.body = botposes.stands(self.role, self.gun)

    def behind(self):
        """How much of the way he still has to go, in metres."""
        return sum(math.dist(a, b) for a, b in itertools.pairwise((self.position, *self.way)))

    def walk(self, gap, seconds):
        """On along the way of the player, until only the gap is left."""
        left = self.behind() - gap
        room = max(0.0, min(left, min(HURRY, max(SLOWEST, left * EAGER)) * seconds))
        self.speed = room / seconds if seconds > 0 else 0.0
        while room > 0 and self.way:
            self.waits = False
            to = self.way[0]
            away = math.dist(self.position, to)
            if math.dist(self.position[::2], to[::2]) > 0.01:
                self.yaw = math.atan2(to[0] - self.position[0], to[2] - self.position[2])
            if away <= room:
                self.position = self.way.popleft()
                room -= away
            else:
                self.position, room = tuple(a + (b - a) * room / away for a, b in zip(self.position, to)), 0.0

    def put(self, position, yaw):
        self.position, self.yaw, self.speed = tuple(position), yaw, 0.0
        self.way.clear()
        self.waits, self.late = True, False


class Bots:
    """Those of one mission. In the crew of its host."""
    def __init__(self, session):
        self.session, self.here, self.size = session, [], SIZE
        self.leader, self.last, self.then = None, None, None  # whom they follow, his last place, and when that was
        self.asked, self.wanted = False, 0  # whether those who were to come have come, and how many the search has found
        self.own = []  # the characters of the player who take the places first (doubles.Double)
        self.mind = None  # those of a PvP match, who play for themselves (pvpbots.Squad)
        self.flying = []  # shots at bots: when they arrive, the enemy, the bot, what it costs
        self.throws = botthrows.Hunts(self)

    def fill(self, count, size=SIZE):
        """So many bots come, but not more than there are empty places."""
        self.size = size
        count, taken = max(0, min(count, self.empty())), {bot.avatar["name"] for bot in self.here}
        own, self.own = self.own[:count], []
        for name, role, body, one in [*((one.name, one.role, None, one) for one in own), *((*other, None) for other in names(count - len(own), taken))]:
            self.here.append(Bot(self.session, name, role, body, *self.beside(len(self.here) + 1), one))
            self.session.log(f"bots: {name} comes along")

    def empty(self):
        return self.size - len(self.session.crew.members()) - len(self.here)

    def leave(self):
        """The mission is over, or the host is on his way to another one."""
        self.mind, self.own = None, []
        self.throws.later = []
        self.here, self.flying, self.leader, self.last, self.then, self.asked, self.wanted = [], [], None, None, None, False, 0

    def pass_on(self, new):
        """Somebody else is the host from now on (Crew.pass_on). new: his Bots."""
        self.throws.clear()  # what is in the air is gone
        for name in "here", "size", "asked", "wanted", "mind", "own":
            setattr(new, name, getattr(self, name))
        for bot in new.here:
            bot.host = bot.crew.lead = new.session
        self.leave()

    def beside(self, number):
        import crew  # it needs this module
        one = self.leader or self.session
        return crew.beside(one.position, one.yaw, len(self.session.crew.members()) + number - 1), one.yaw

    def tick(self, now):
        import matches  # it has this module
        me = self.session
        if me.crew.host or not getattr(me, "dungeon", None):  # it has none at all until he is in his first place
            return
        if self.mind:
            self.mind.tick(now)
            return
        if me.trove.match:  # its bots are those of the match (raiders.py). The enemies that this player has go for them, too
            self.lures(now)
            return
        if not self.asked and me.arrived and me.settled and me.strikes.gameplay:
            self.asked = True
            if me.strikes.game in (me.strikes.ironbar, me.trove):  # the match has its own
                return
            self.fill(int(os.environ.get("DRGATE_BOTS") or self.wanted), matches.size(me.strikes.gameplay))
        while self.here and self.empty() < 0:  # a player has come: a bot makes room for him
            self.session.log(f"bots: {self.here.pop().avatar['name']} makes room")
        if self.here:
            self.suffer(now)
            self.follow(now)
            self.fight(now)

    # ---- being hurt ----
    @property
    def there(self):
        """Those whom enemies can go for."""
        match = self.session.trove.match
        return [bot for bot in match.squad.here if bot.trove.sector == self.session.trove.sector] if match else self.here

    def bait(self, enemy):
        """The bot that this enemy goes for, if it does."""
        return next((bot for bot in self.there if bot is enemy.bait and not bot.combat.dead), None)

    def lure(self, enemy, now):
        """Whom the enemy goes for: the player that it sees, or a bot next to him. The nearest of them, and any of those who are about as near."""
        import camps  # it needs enemies, which has gate
        who = enemy.whom or self.session
        if camps.of(enemy) and not self.session.trove.match or enemy.strike or enemy.led or now < enemy.picks and (self.bait(enemy) or enemy.bait is None and not who.combat.dead):
            return
        before, enemy.picks = enemy.bait, now + random.uniform(*PICKS)
        those = [bot for bot in self.there if not bot.combat.dead and math.dist(bot.position, who.position) < BESIDE] if enemy.in_sight else []
        those += [who] * (not who.combat.dead or not those)
        near = min(math.dist(enemy.pos, one.position) for one in those)
        one = random.choice([one for one in those if math.dist(enemy.pos, one.position) <= near * enemies.NEARER + 1.0])
        enemy.bait = one if one is not who else None
        if enemy.bait is not before:
            self.session.set_props(enemy.eid, {"targetID": one.avatar_id.decode()})

    def lures(self, now):
        """Enemies choose whom they go for, and their shots arrive."""
        for group in self.session.enemies.near():
            for enemy in group.members if group.alert else ():
                for one in (enemy, *enemy.parts):
                    self.lure(one, now)
        due, self.flying = [shot for shot in self.flying if shot[0] <= now], [shot for shot in self.flying if shot[0] > now]
        for _, enemy, bot, damage in due:
            if bot in self.there and enemy.eid in self.session.monsters:
                bot.combat.wound(enemy, damage)

    def suffer(self, now):
        """They are shot at, get better, and get up."""
        self.lures(now)
        seconds = min(1.0, now - self.then) if self.then is not None else 0.0
        for number, bot in enumerate(self.here):
            bot.combat.tick(now, seconds)
            if now >= bot.combat.rises and not bot.others.revive.by:
                bot.put(*self.beside(number + 1))
                bot.combat.stand_up(bot.yaw)

    def shot_at(self, enemy, damage):
        """An enemy has shot. Whether it hits a player his client says; for a bot it is chance."""
        if (bot := self.bait(enemy)) and random.random() < AT_HIM:
            self.flying.append((time.monotonic() + math.dist(enemy.pos, bot.position) / SPEED, enemy, bot, damage))

    def struck(self, enemy, blow):
        """An enemy strikes at him, or beams. Bullets and what reaches everybody around it are for shot_at and near."""
        other = {frame["frameId"] for _, frame in blow.areas} | {frame["frameId"] for _, frame in blow.parts if frame["Type"] in combat.BULLETS}
        damage = max((cost for frame, cost in blow.damage.items() if frame not in other), default=0.0)
        if damage and (bot := self.bait(enemy)):
            self.flying.append((time.monotonic() + blow.seconds / 2, enemy, bot, damage))

    def near(self, enemy, costs):
        """Something goes off. costs: what it does to somebody there."""
        for bot in self.there:
            bot.combat.wound(enemy, costs(bot.position))

    def follow(self, now):
        """They go after the first one of the team who is on his feet."""
        there = [one for one in self.session.crew.members() if one.arrived and one.settled and one.position]
        leader = next((one for one in there if not one.combat.dead), None)
        seconds, self.then = min(1.0, now - self.then) if self.then is not None else 0.0, now
        if not leader:
            for bot in self.here:
                bot.speed = 0.0
        else:
            spot = tuple(leader.position)
            if leader is not self.leader or self.last is None or math.dist(self.last, spot) > JUMP:
                self.leader, self.last = leader, spot
                self.gather()
            elif leader.landed and math.dist(self.last, spot) >= STEP:
                falls = self.last[1] - spot[1] > math.dist(self.last[::2], spot[::2])  # steeper than one walks, and there is no ground yet
                self.last = spot
                for bot in self.here:
                    if not falls:
                        bot.way.append(spot)
                    elif bot.way:
                        bot.way[-1] = spot
            for number, bot in enumerate(self.here):
                if bot.combat.dead:
                    bot.way.clear()
                    continue
                if bot.behind() > LOST:
                    bot.put(*self.beside(number + 1))
                gap = GAP + APART * number
                bot.late = bot.behind() > (gap + NEXT if bot.late else BEHIND)
                bot.walk(gap, 0.0 if now < bot.throwing or bot.whom and not bot.late else seconds)  # he catches up afterwards
                if bot.waits and leader.landed:  # the player was still in the air when the bot was put beside him, and the client leaves a bot there
                    bot.position = bot.position[0], leader.position[1], bot.position[2]
        for bot in self.here:
            bot.pose(now)
        for one in there:
            for bot in self.here:
                if one.others.shown.get(bot.avatar_id) is bot and not bot.combat.dead:  # else he would stand
                    one.others.place(bot, bot.speed)

    # ---- shooting ----
    def target(self, bot):
        """The nearest enemy who fights and sees somebody of the team. Who is seen by a player next to the bot can most likely be seen by the bot, too:
        whether there is a wall in between the server does not know."""
        me = self.session
        those = [one for group in me.enemies.near() if group.alert for one in group.members if self.open(one)]
        return min((one for one in those if math.dist(one.pos, bot.position) < RANGE), key=lambda one: math.dist(one.pos, bot.position), default=None)

    def open(self, enemy):
        """Whether somebody else than a player can hurt it now."""
        me, shinka = self.session, self.session.shields.shinkas.get(enemy.eid)
        return (me.monsters.get(enemy.eid, 0) > 0 and any(flags & enemies.IN_SIGHT for flags in enemy.eyes.values()) and not enemy.immune and not enemy.arrival
                and not (shinka and shinka.now > 0) and not me.guarded(enemy.eid) and not me.mutated.holds(enemy.eid))

    def fight(self, now):
        self.throws.tick(now)
        for bot in self.here:
            if bot.flies:
                self.lands(bot)
            if bot.combat.dead or bot.late:  # who runs does not shoot
                bot.whom, bot.shots = None, 0
                continue
            if bot.whom and not self.open(bot.whom):  # on to the next one, or else after the player again
                bot.whom, bot.shots, bot.again = self.target(bot), 0, max(bot.again, now + RAISES)
            if bot.whom and bot.speed < STILL:
                bot.face(bot.whom.pos)
            if now < bot.again:
                continue
            before, bot.whom = bot.whom, self.target(bot)
            enemy = bot.whom
            if not enemy:
                bot.shots = 0
                continue
            if bot.speed >= STILL or not before:  # he stops, turns to it and raises his weapon
                bot.shots, bot.again = 0, now + RAISES
                continue
            bot.face(enemy.pos)
            if not bot.shots and self.throws.begins(bot, enemy, now):
                continue
            pace = bot.own.pace if bot.own else (combat.weapon(bot.gun)[0]["intervalTime"], SHOTS, 0.0)
            if not bot.shots:
                bot.shots = random.randint(*pace[1])
            bot.shots -= 1
            bot.fired = now
            bot.again = now + (pace[0] - 0.05 if bot.shots else max(pace[2], random.uniform(*REST)))
            hits = random.random() < HITS
            self.shows(bot, enemy.pos, enemy.eid if hits else None)
            if hits:
                self.hit(bot, enemy, self.strength(bot, enemy))

    def tells(self, bot, name, *args):
        for one in self.session.crew.members():
            if one.others.shown.get(bot.avatar_id) is bot and one.arrived and one.settled:
                one.entity_call(name, *args, eid=bot.avatar_id)

    def shows(self, bot, spot, eid=None):
        """What the client of a player says of a shot, recorded on 2026-12-30. The shots of one burst belong together: it begins once and ends once, or else
        the flash and the sound begin anew with each. The numbers are those of USkillLiteContextKey: 1 the number of the burst and of the bullet, 210 how many
        shots he has fired, 33 the muzzle. eid: whom it hits.

        The bullet itself the others see only with calls of its own, OnBulletEmitArgsChanged...: they leave out the events with a bullet of somebody else."""
        me, gun = bot.avatar_id.decode(), combat.table("WeaponData").get(bot.gun, {})
        skill, bot.flies = gun.get("weaponSkillLiteID", TRIGGER), True
        if bot.burst is None:
            bot.bullet += 2
            bot.burst = bot.bullet
            begins = {1: bot.burst} if skill in TRIGGERS else {10: skill, 1: bot.burst, 202: True}  # recorded with the cannon of Arsenal Unleashed
            self.tells(bot, "State.HandleFromRPC", FIRE, {"fireType": 0, "skillID": skill, "prepareTime": 0.0})
            self.tells(bot, "SkillLite.HandleTotalSkillLiteEventFromRPC", [[me, 1, begins], [5, {57: 1, 1: bot.burst}]])
        bot.bullet, bot.shown = bot.bullet + 2, bot.shown + 1
        x, y, z = bot.position
        to = [spot[0], spot[1] + CHEST, spot[2]]
        if not eid:
            to = [at + random.uniform(-MISS, MISS) for at in to]
        muzzle = [x + math.sin(bot.yaw) * AHEAD, y + EYES, z + math.cos(bot.yaw) * AHEAD]
        away = max(math.dist(muzzle, to), 0.1)
        way = [(b - a) / away for a, b in zip(muzzle, to)]
        kind = gun.get("bulletID", 1003)
        self.tells(bot, "SkillLite.HandleTotalSkillLiteEventFromRPC", [[me, 5, {210: bot.shown, 247: 1, 57: 3, 1: bot.burst}],
                                                                       [2, {14: kind, 3: bot.burst, 1: bot.bullet, 207: {33: muzzle}}]])
        flown = None
        if skill in TRIGGERS:
            data, flown = combat.table("BulletData").get(str(kind), {}), base64.b64encode(gate.object_id()).decode()
            self.tells(bot, "SkillLite.OnBulletEmitArgsChangedSPCreate", flown,
                       [bot.burst, muzzle, kind, way, data.get("fireRange", 130.0), data.get("bulletSpeed", 900.0), 0, 0, 0, 0, 0])
            if eid:  # b10: the bone that nearly all recorded hits name
                self.tells(bot, "SkillLite.OnBulletEmitArgsChangedHIT", flown, [to, [-at for at in way], "b10", 0, eid.decode(), 0, 0, 0, 0])
        bot.flown.append((bot.bullet, None if eid else flown))

    def lands(self, bot):
        """A moment later: the end of that shot, and after the last one that of the burst."""
        me = bot.avatar_id.decode()
        for number, flown in bot.flown:
            self.tells(bot, "SkillLite.HandleTotalSkillLiteEventFromRPC", [[me, 15, {1: number}]])
            if flown:
                self.tells(bot, "SkillLite.OnBulletEmitArgsChangedState", flown, HIT_NOTHING)
        bot.flown = []
        if bot.shots and not bot.combat.dead and combat.table("WeaponData").get(bot.gun, {}).get("weaponSkillLiteID", TRIGGER) in TRIGGERS:
            return
        self.tells(bot, "SkillLite.HandleTotalSkillLiteEventFromRPC", [[me, 5, {57: 4, 1: bot.burst}]])
        self.tells(bot, "State.HandleFromRPC", FIRED, {})
        bot.burst, bot.flies = None, False

    def grown(self):
        """How much harder he hits because of the level of the weapon that the player has whom he follows."""
        one = self.leader or self.session
        uid, *_ = one.ammo.get(one.slot) or (None,)
        return combat.better({**one.weapons.get(uid, {}), "weaponID": WEAPONS["kinetic"]})

    def strength(self, bot, enemy):
        """What one shot of his costs: as much as with a rifle of the level that the weapon of the player has whom he follows."""
        if bot.own:
            return bot.own.strength(enemy, math.dist(bot.position, enemy.pos))
        bullet = combat.weapon(WEAPONS["kinetic"])[1]
        near, far, away = bullet.get("hitRange", 0.0), bullet.get("maxDecayRange", 0.0), math.dist(bot.position, enemy.pos)
        least = bullet.get("minDamageRatio", 1.0)
        fades = max(least, 1 - (away - near) * (1 - least) / (far - near)) if near < far and away > near else 1.0
        return bullet.get("maxHitDamageMonster", 25.0) * self.grown() * fades

    def hit(self, bot, enemy, amount):
        """Of Prologue.damage only what is of the whole mission. What is of the one who shoots, his perks, bounties and ammunition, a bot does not have, and
        the players get no more of it than of the kill of a real teammate."""
        me, eid = self.session, enemy.eid
        hp, spot = me.monsters[eid], {combat.KEY_HIT_POS: [enemy.pos[0], enemy.pos[1] + 1.0, enemy.pos[2]]}
        if enemy.walker:
            amount = enemy.walker.hit(None, amount)
        amount = me.acts.struck(eid, enemy, spot, amount, bot)
        amount = me.shields.wear(eid, amount)
        hp = me.monsters[eid] = me.acts.hurt(eid, max(0.0, hp - me.leviathan.spare(eid, hp, amount)))
        me.set_props(eid, {"hp": hp})
        me.half_dead(eid, hp)
        if hp <= 0:
            self.session.log(f"bots: {bot.avatar['name']} has killed {enemy.prefab_id}")
            me.enemy_dies(eid, enemy, bot.avatar_id)

    def gather(self):
        """All of them next to the player: at the beginning, and when he has been taken somewhere."""
        for number, bot in enumerate(self.here, 1):
            if not bot.combat.dead:  # he lies where he is until somebody helps him, or until he gets up by himself
                bot.put(*self.beside(number))
