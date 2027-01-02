"""The guns on the deck of the train (GPChargeCannonEntity, server/train.py) and the ship that one shoots down with them. docs/train.md.

The client turns the gun, fires and says when a shell has hit the ship (OnHitGP2SpaceShip), but only if that is there and open. The server gives
the player the seat, counts the hits and sends the ship away.

On live each shot needs a cannonball (Shells): "To damage the ship, we kill the mini-bosses inside to get cannonballs, load them into the cannons"
(https://www.youtube.com/watch?v=WiX-lpDrxtE, 4:22 to 5:57). The ship has a health bar of its own there, which goes down in three steps."""
import math
import time

import missions
import strikes
import walker

FORM = "10047"  # SkillLiteTransformData: he sits at the gun, the fire button is skill 2590
USE = 1014  # InteractData, what the button says: that of the Scorch Cannon, ours
THERE = 256 + 2  # Status_state: SHOW and ACTIVE (UConst.SceneEntityStatus). Each section of four bits is a state of its own
OPEN, PLACE = 80, 1 << 44  # Openning; PLACE_HOLDER_2 to 5 are the places A to D of the ship. At D it is beside the third gun
AWAY = 1.0  # seconds: hits that are closer together are one. Ours
BALL, LOOKS = "10048", "CabalPEBall"  # SkillLiteTransformData: he carries it, slowly; SunshinePrefabData
TAKE, INSERT = 41, 154  # InteractData: "Take" and "Insert"; ours
LEFT = {2: 0.27, 1: 0.08}  # hits that are still missing -> what the bar of the ship showed in the video
TOUGH = 1000.0  # the health of that bar: only its share is seen
REACH = 6.0  # metres from a ball or the loader; the client shows the button from nearer
SILENT = 10.0  # seconds without a word from who has the ball or the seat: his connection is gone, and the others need it. Ours
LOST = 60.0  # seconds that a ball lies where somebody has let go of it; then it is where it fell first. Ours


class Gun:
    def __init__(self, session, acts, gun, ship, hits):
        self.session, self.acts, self.key, self.ship, self.hits = session, acts, gun, ship, hits
        self.own, self.last = None, 0.0
        self.holder = session  # who sits at it: any of the players (crew.py)
        self.eid = acts.set(gun, THERE, **strikes.usable(USE, 0, None), GuideUI_visible=1)
        acts.set(ship, 5 * PLACE + OPEN + THERE)

    def use(self, eid, who=None):
        if eid == self.eid and not self.own:
            self.holder = who = who or self.session
            self.own = strikes.arm(who, FORM, eid, {"belongEtsName": missions.script(self.session.dungeon)[self.key]["script"],
                                                             "entityType": "GPChargeCannonEntity", "entityKey": self.key}, loaded=True)
            if self.own:
                who.ammo[strikes.HAND][2:] = [1, 0]  # without a bullet the skill cannot be used; firing does not take it
                who.show_ammo(strikes.HAND)

    def hit(self, eid, who=None):
        """Says whether that was the last one."""
        now = time.monotonic()
        if eid != self.eid or not self.own or self.holder is not (who or self.session) or self.hits <= 0 or now - self.last < AWAY:
            return False
        self.hits, self.last = self.hits - 1, now
        return self.hits == 0

    def rise(self):
        """His hands are empty again, and he can take the seat once more."""
        if self.own:
            strikes.disarm(self.holder, FORM, self.own)
            self.own = None
            if self.eid in self.session.guids:
                self.session.set_props(self.eid, {"Interact_carryOwnerID": ""})

    def over(self):
        self.rise()
        if self.eid in self.session.guids:
            self.acts.set(self.key, THERE)
            self.session.set_props(self.eid, {"Interact_cfgs": [], "GuideUI_visible": 0})
            self.acts.set(self.ship, 2 * PLACE + THERE)  # it flies off, closed

    def begin(self):
        """acts.gun is this by now."""

    def leave(self):
        """They have left the place."""
        self.rise()

    def busy(self, who):
        return bool(self.own) and self.holder is who

    def loads(self, eid, who):
        """Whether he has put into it what he carries."""
        return False

    def gone(self, enemy):
        """An enemy is dead."""

    def lets_go(self, who):
        """He puts down what he carries."""

    def dead(self, who):
        """He has died, or left."""
        if self.holder is who:
            self.rise()


class Ball:
    """A cannonball: it lies somewhere, or somebody carries it."""
    def __init__(self, gun, spot):
        self.gun, self.session, self.home = gun, gun.session, spot
        self.eid, self.own, self.holder, self.until = None, None, None, math.inf
        self.lie(spot)

    def lie(self, spot):
        self.remove()
        self.spot, self.until = spot, math.inf if spot == self.home else time.monotonic() + LOST
        things = missions.script(self.session.dungeon)
        self.eid = self.session.create_in_space(things[self.gun.shells["ball"]]["Type"], {
            **missions.ids(things, self.gun.shells["ball"]), "sunshinePrefabID": LOOKS, "GuideUI_visible": 1, "GuideUI_style": 1,
            "GuideUI_offset": [0, 1.0, 0], **strikes.usable(TAKE, 0, None, pickUpLiteTransformID=int(BALL))}, spot)

    def take(self, who):
        if self.own or not who.position or math.dist(who.position, self.spot) > REACH:
            return
        key = self.gun.shells["ball"]
        self.own = strikes.arm(who, BALL, self.eid, {"belongEtsName": missions.script(self.session.dungeon)[key]["script"],
                                                    "entityType": "InteractWeaponEntity", "entityKey": key}, drops=True)
        if self.own:
            self.holder, self.until = who, math.inf
            self.session.set_props(self.eid, {"visible": False, "GuideUI_visible": 0})

    def remove(self):
        if self.own:
            strikes.disarm(self.holder, BALL, self.own)
            self.own = self.holder = None
        if self.eid in self.session.guids:
            self.session.remove_entity(self.eid)
        self.eid = None


class Shells(Gun):
    """The gun of the train as on live: who brings a cannonball falls, somebody carries the ball to the loader, and then one can fire once.
    shells: "ball", "loader", "bar" (keys of the script), "bringers" [[enemies]] in turn, "texts" (to fetch one, to load it, to fire)."""
    def __init__(self, session, acts, gun, ship, hits, shells):
        super().__init__(session, acts, gun, ship, hits)
        self.shells, self.balls, self.bringers, self.came, self.text = shells, [], set(), 0, None
        self.loaded = self.closed = False
        self.spot = tuple(missions.place(missions.script(session.dungeon)[shells["loader"]]))
        self.loader = acts.set(shells["loader"], strikes.READY, sunshinePrefabID=missions.script(session.dungeon)[shells["loader"]]["PrefabID"],
                               Interact_open=1, **strikes.usable(INSERT, 0, (4, ""), transformsLiteExit=[int(BALL)]))
        self.bar = acts.set(shells["bar"], THERE, maxhp=TOUGH, hp=TOUGH, camp=3)
        self.ready(False)

    def begin(self):
        """acts.gun is this by now."""
        session = self.session
        session.later(1.5, session.step, lambda: self.bar in session.guids and session.entity_call(
            "SetMonsterHpUI", walker.BAR, 0, [1], [self.bar.decode()], eid=session.avatar_id))
        session.later(1.0, session.step, self.look)

    def ready(self, loaded):
        """Whether there is a ball in the gun."""
        self.loaded = loaded
        self.session.set_props(self.eid, {"GuideUI_visible": int(loaded), **(strikes.usable(USE, 0, None) if loaded else {"Interact_cfgs": []})})

    # ---- who brings them ----
    @property
    def wanted(self):
        """So many balls are of use at a time: nobody fights for one that is not needed any more."""
        return min(self.hits, 2 if len(self.session.crew.members()) > 1 else 1)

    def look(self):
        """Twice a second."""
        session = self.session
        if self.acts.gun is not self or self.closed:
            return
        self.bringers = {eid for eid in self.bringers if session.monsters.get(eid, 0) > 0}
        now = time.monotonic()
        for ball in self.balls:
            if ball.own and now - ball.holder.last_seen > SILENT:
                self.lets_go(ball.holder)
            elif not ball.own and now > ball.until:
                ball.lie(ball.home)
        if self.own and now - self.holder.last_seen > SILENT:
            self.rise()
        while len(self.bringers) + len(self.balls) + self.loaded < self.wanted and self.shells["bringers"]:
            before, crowd = set(session.helpers), self.shells["bringers"][self.came % len(self.shells["bringers"])]
            self.came += 1
            session.reinforce(crowd)
            came = [eid for eid in session.helpers if eid not in before]
            if not came:
                break
            self.bringers.add(came[0])  # the first one of each crowd has the ball
        self.tell()
        session.later(0.5, session.step, self.look)

    def tell(self):
        """The objective of the game, for what is to be done next."""
        import prologue
        fetch, load, fire = self.shells["texts"]
        text, at = (fire, missions.place(missions.script(self.session.dungeon)[self.key])) if self.loaded else (
            load, self.spot) if self.balls else (fetch, self.shells["bringers"][0][0][1])
        if text != self.text:
            self.text = text
            self.session.end_node()
            self.session.start_node(prologue.NODE_TARGET_POS, self.session.quest, text, **prologue.target(at, 1))

    def gone(self, enemy):
        if enemy.eid in self.bringers and not self.closed:
            self.bringers.discard(enemy.eid)
            self.balls.append(Ball(self, tuple(enemy.pos)))

    # ---- what the players do ----
    def busy(self, who):
        return super().busy(who) or any(ball.own and ball.holder is who for ball in self.balls)

    def use(self, eid, who=None):
        who = who or self.session
        for ball in self.balls:
            if eid == ball.eid:
                return ball.take(who)
        if self.loaded:
            super().use(eid, who)

    def loads(self, eid, who):
        ball = next((ball for ball in self.balls if ball.own and ball.holder is who), None)
        if eid != self.loader or not ball or self.loaded or self.closed or not who.position or math.dist(who.position, self.spot) > REACH:
            return False
        self.balls.remove(ball)
        ball.remove()
        self.ready(True)
        self.tell()
        return True

    def hit(self, eid, who=None):
        before = self.hits
        last = self.loaded and super().hit(eid, who)
        if self.hits < before:
            self.session.set_props(self.bar, {"hp": TOUGH * LEFT.get(self.hits, self.hits / (self.hits + 1))})
            self.rise()
            self.ready(False)
        return last

    def lets_go(self, who):
        for ball in self.balls:
            if ball.own and ball.holder is who:
                spot = who.combat.ghost if who.combat.dead else who.position if who.landed else who.took_off or who.position
                ball.lie(tuple(spot) if spot else ball.home)

    def dead(self, who):
        super().dead(who)
        for ball in self.balls:
            if ball.own and ball.holder is who:
                ball.lie(ball.home)

    def leave(self):
        self.closed = True
        super().leave()
        self.empty()

    def empty(self):
        for ball in self.balls:
            ball.remove()
        self.balls = []

    def over(self):
        self.closed = True
        super().over()
        self.empty()
        for key in (self.shells["loader"], self.shells["bar"]):
            self.acts.set(key, -1)
