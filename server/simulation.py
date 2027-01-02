"""The "simulations" of the operation "Incomplete Domain" (dungeon 210801, torches.py): marked Minotaurs leave an Eye of Njorun each, which goes into a
brazier, or later at the core of Halimedron; and "Gaze into the Abyss".
From a video (https://www.youtube.com/watch?v=GrQLDlpNkV8, its captions: "Kill the marked boss, send the drop orbs to the center, and repeat", "Gaze into
the Abyss: try not to let it reach 10 stacks, or you'll die", "when you defeat the mini-boss, a safe zone appears for a certain amount of time, and you
can reset there"): that, ten Eyes for each brazier, two and then four for the core, and a stack every five seconds.
From the level script: the braziers, that an Eye is handed over as soon as one is there (immediatelySubmit), that a brazier gives a buff around it, and the sparks.
Ours: how large and how long a safe zone is, how many Minotaurs there are at a time, that an Eye counts more and the gaze grows more slowly for few
players, and that a spark takes the gaze away. Nobody says what a spark does."""
import math
import time

import deathsingers
import orbs

KINDS = ("Common_Vex_Minotaur_LaserRifle_Head",) * 3 + ("Common_Vex_Minotaur_TorchHammer_Head",)  # as many of each as the list of the dungeon has
GAZE, MOST, EVERY, SLOWER = 1100018, 10, 5.0, 2.0  # BuffInfo; stacks; seconds for one more; so many times that for one who is alone
SAFE, WIDE, WARM = 25.0, 7.0, 9.0  # seconds that a safe zone is there, its radius, and how near to a brazier one is safe, in metres
SHOWS = {"sceneEffectIDStr": "me17004", "charid": "s3127", "isDoor": False}  # the bubble on the pillars of the Leviathan
PUT, CORE = 3.5, 4.0  # metres: an Eye is in the brazier, or has hit the core
SPARK, AGAIN = 3.0, 30.0  # metres; seconds until it is there again
RETURNS = 8.0  # seconds from the death of a marked one to the next
STRAY = 90.0  # metres: who is farther away when a part begins is brought to the others
ACTIVE = 2  # Status_state
TAKE, BRING, THROW, SAVE = (  # ours: the line under the objective of the game
    "Defeat a marked Minotaur. It leaves an Eye of Njorun.", "Take the Eye of Njorun to the brazier.", "Throw the Eye of Njorun at Halimedron.",
    "Leave the gaze: go into a safe zone!")


class Eye(orbs.Orb):
    """What a marked one leaves. Where it lies it stays."""
    def __init__(self, owner, spot):
        self.owner = owner
        super().__init__(owner.session, 3, spot, owner.hits)

    def fly(self, spot):
        super().fly(spot)
        if self.flies and self.owner.at_goal(spot):
            self.owner.placed(self)

    def land(self, spot=None, enemy=None):
        if spot and self.owner.at_goal(spot) or enemy and self.hit(enemy):
            self.owner.placed(self)
        else:
            self.lie((spot[0], spot[1] - orbs.HIGHER, spot[2]) if spot else self.home)


class Simulation(deathsingers.Told):
    """That of one step. It belongs to the team, as everything in courses.Acts.
    what: "marked" [where they come], "sparks" [keys], "need" (how many Eyes, 0: it is only about the gaze), then "candle" (its key), "shows" [what burns
    when it is done], "crowds" [[enemy]] that come meanwhile and "message"; or "then": the objective when the core has been hit often enough."""
    NODE, TITLE = "simulation", "Incomplete Domain"

    def __init__(self, acts, what, text):
        self.acts, self.session, self.what, self.text = acts, acts.session, what, text
        self.need, self.count, self.came, self.crowds = what["need"], 0, 0, list(what.get("crowds", ()))
        self.marked, self.eyes, self.zones, self.gaze, self.sparks = {}, [], {}, {}, {}  # marked: enemy -> where he came; zones: entity -> (place, until)
        self.grows = time.monotonic() + self.pace()

    def begin(self):
        """acts.simulation is this by now."""
        session = self.session
        if "candle" in self.what:
            self.acts.set(self.what["candle"], ACTIVE)
        elif self.need:
            self.shield(True)
        for key in self.what["sparks"]:
            self.acts.set(key, ACTIVE)
            self.sparks[key] = 0.0
        if self.need:
            self.mark()
            self.watch()
        for number in range(min(2, len(session.crew.members()))):
            self.comes(number)
        session.later(2.0, session.step, self.gather)
        self.look()

    def pace(self):
        return EVERY * (SLOWER if len(self.session.crew.members()) < 2 else 1.0)

    @property
    def worth(self):
        """How many an Eye counts for a brazier."""
        return max(1, 4 - len(self.session.crew.members())) if "candle" in self.what else 1

    @property
    def goal(self):
        """Where the Eyes belong."""
        import missions
        if "candle" in self.what:
            return tuple(missions.place(missions.script(self.session.dungeon)[self.what["candle"]]))
        return self.session.places.get(next(iter(self.session.fight), None))

    def at_goal(self, spot):
        x, y, z = self.goal or (0.0, math.inf, 0.0)
        return self.count < self.need and math.hypot(spot[0] - x, spot[2] - z) < (PUT if "candle" in self.what else CORE) and abs(spot[1] - y) < 2 * CORE

    def hits(self, enemy):
        return self.count < self.need and "candle" not in self.what and enemy in self.session.fight[:1]

    def mark(self):
        """The objective of the game, with a mark at each of the Minotaurs."""
        import prologue
        self.session.end_node()
        self.session.start_node(prologue.NODE_KILL_MONSTER, self.session.quest, self.text, killType=2, num=self.need,
                                prefabIDs=self.session.shields.kinds(set(KINDS)))

    def watch(self):
        if self.acts.simulation is self and self.count < self.need:
            super().watch()

    def next(self, player):
        mine = any(eye.own and eye.holder is player for eye in self.eyes)
        text = SAVE if self.gaze.get(player, 0) >= MOST - 3 else TAKE if not self.eyes else BRING if "candle" in self.what else THROW
        return THROW if mine and "candle" not in self.what and text != SAVE else text, self.count, self.need

    # ---- the marked ones, and what they leave ----
    def comes(self, number):
        """The next one, in turn at each of the places."""
        session, spots = self.session, self.what["marked"]
        if self.acts.simulation is self:
            spot, before = spots[self.came % len(spots)], set(session.helpers)
            session.reinforce([(KINDS[self.came % len(KINDS)], tuple(spot), 0.0)])
            self.came += 1
            self.marked.update(dict.fromkeys(set(session.helpers) - before, number))

    def gone(self, enemy):
        """One of them is dead."""
        if enemy.eid not in self.marked:
            return
        number, spot, session = self.marked.pop(enemy.eid), tuple(enemy.pos), self.session
        self.zones[session.create_in_space("SceneModelEffect", dict(SHOWS), spot)] = spot, time.monotonic() + SAFE
        if self.count < self.need:
            self.eyes.append(Eye(self, spot))
            self.acts.slag.append(self.eyes[-1])
        session.later(RETURNS, session.step, lambda: self.comes(number))

    def drop(self, eye):
        self.eyes.remove(eye)
        if eye in self.acts.slag:
            self.acts.slag.remove(eye)
        eye.remove()

    def placed(self, eye):
        """It is where it belongs."""
        if eye not in self.eyes:
            return
        self.drop(eye)
        self.count = min(self.need, self.count + self.worth)
        if self.crowds and self.count * (len(self.what["crowds"]) + 1) >= self.need * (len(self.what["crowds"]) - len(self.crowds) + 1):
            self.session.reinforce(self.crowds.pop(0))
        if self.count == self.need:
            self.finished()

    def finished(self):
        session = self.session
        self.quiet()
        for one in list(self.eyes):
            self.drop(one)
        if "message" in self.what:
            deathsingers.tell(session, self.what["message"])
        if "candle" in self.what:
            for key in self.what["shows"]:
                self.acts.set(key, None)
            session.later(2.0, session.step, session.held)
        else:
            self.shield(False)
            session.show_fight(self.what["then"])

    def shield(self, on):
        """Whether nothing hurts Halimedron."""
        for eid in self.session.fight[:1]:
            if self.session.monsters.get(eid, 0) > 0:
                self.session.strikes.protect(self.session.enemies.find(eid), on)

    # ---- the gaze ----
    def gather(self):
        """Whoever is still far behind comes to the others."""
        if self.acts.simulation is self and self.session.back:
            for one in self.session.crew.standing():
                if one.position and math.dist(one.position, self.session.back[0]) > STRAY:
                    one.teleport(*self.session.back)

    def safe(self, one):
        """Whether he is in a safe zone, or beside the brazier."""
        return any(math.dist(one.position, spot) < WIDE for spot, _ in self.zones.values()) or "candle" in self.what and math.dist(one.position, self.goal) < WARM

    def see(self, one, stacks):
        if stacks != self.gaze.get(one, 0):
            self.gaze[one] = stacks
            one.leviathan.buff(one.avatar_id, GAZE, stacks)

    def look(self):
        """Five times a second."""
        session, now = self.session, time.monotonic()
        if self.acts.simulation is not self:
            return
        for eid, (_, until) in list(self.zones.items()):
            if now > until:
                del self.zones[eid]
                session.remove_entity(eid)
        standing = [one for one in session.crew.standing() if one.position]
        for eye in list(self.eyes):
            if eye not in self.eyes:  # the one before it has filled the brazier, and then none of them is left
                continue
            eye.tick(now)
            if eye.own and "candle" in self.what and eye.holder.position and self.at_goal(eye.holder.position):
                self.placed(eye)
        for key, when in self.sparks.items():
            if when and now > when:
                self.acts.set(key, ACTIVE)
                self.sparks[key] = when = 0.0
            x, y, z = self.place(key)
            if not when and (near := [one for one in standing if math.dist(one.position, (x, y, z)) < SPARK]):
                self.acts.set(key, -1)
                self.sparks[key] = now + AGAIN
                for one in near:
                    self.see(one, 0)
        grows = now > self.grows
        if grows:
            self.grows = now + self.pace()
        for one in session.crew.members():
            if one not in standing or self.safe(one):
                self.see(one, 0)
            elif grows:
                self.see(one, self.gaze.get(one, 0) + 1)
                if self.gaze[one] >= MOST:
                    self.see(one, 0)
                    one.combat.fall(*session.back)
        session.later(0.2, session.step, self.look)

    def place(self, key):
        import missions
        return missions.place(missions.script(self.session.dungeon)[key])

    def leave(self):
        """The step is over."""
        self.quiet()
        for eye in list(self.eyes):
            self.drop(eye)
        for eid in self.zones:
            if eid in self.session.guids:
                self.session.remove_entity(eid)
        for key in self.sparks:
            self.acts.set(key, -1)
        for one in self.gaze:
            self.see(one, 0)
        self.zones, self.marked = {}, {}

    def quiet(self):
        if self.told is not None:
            super().quiet()
