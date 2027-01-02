"""Batteries in two fights of the Front Lines (docs/frontlines.md, "The tasks"): "Transport the battery and overload the Fallen barrier".

A Servitor leaves a battery. One player carries it to the barrier, as an orb in a strike (strikes.arm); with the last one the barrier is gone for everybody."""
import math
import re
import time

import fights
import steps
import strikes

NEAR = 6.0  # metres from a battery or the barrier; ours, the client shows the button from 3
FAR, HIGH = 20.0, 2.0  # metres from where the Servitor came: if it dies further away or higher up, the battery lies there
MESSAGES = [f"de{number:05}" for number in range(6, 13)]  # MessageData: "Barriers deactivated: 1/7" to "Barrier deactivated"
DOOR, SOCKET = "特效门", "屏障交互点"


class Batteries:
    who, socket = "_Servitor_", SOCKET  # who leaves one, and where it goes

    @property
    def form(self):
        """What its carrier is for the client."""
        return strikes.CARRY

    def __init__(self, plan):
        self.plan, self.things = plan, {fights.name(thing): (key, thing) for key, thing in steps.level(plan.script).items()}
        self.left = sum(step.battery != "" for step in plan.steps)  # how many the barrier still needs
        self.walls = {}  # session -> (space, the barrier, where the batteries go)
        self.home = self.last = self.spot = None  # where the Servitor came; where it was last; where the battery lies
        self.shown = {}  # session -> (space, the battery)
        self.holder = self.own = None  # who carries it; the slot of his own weapon

    def place(self, name):
        import frontlines  # which needs fronttasks.py itself
        return frontlines.spot(self.plan.script, self.things[name][1])

    def begin(self, spot):
        """A step with a Servitor, who comes here."""
        self.home, self.last, self.spot = tuple(spot), None, None

    def tick(self, alive, coming):
        """coming: whether somebody of this step is not there yet."""
        self.wall()
        if not self.home:
            return
        if self.holder and (self.holder.combat.dead or self.holder.space_id != self.holder.filled):
            self.put_back()
        if not self.spot:
            if servitor := next((enemy for enemy in alive if self.who in enemy.prefab_id), None):
                self.last = tuple(servitor.pos or self.home)
            elif not coming:
                self.spot = self.falls()
        if self.spot:
            self.show()

    def falls(self):
        """Where the battery lies: where the Servitor was, if everybody can get there."""
        boss = self.place("前线队长")
        if not self.last or not self.near_home(self.last) or math.dist(self.last, boss) < math.dist(self.place(SOCKET), boss):
            return self.home
        return self.last

    def near_home(self, spot):
        return math.dist(spot, self.home) <= FAR and abs(spot[1] - self.home[1]) <= HIGH

    def there(self):
        return [lines.session for lines in self.plan.front.people if lines.there()]

    def wall(self):
        """The barrier, for everybody who is there and does not have it yet."""
        for one in self.there() if self.left else ():
            if self.walls.get(one, (None,))[0] != one.space_id:
                (door, thing), (socket, other) = self.things[DOOR], self.things[SOCKET]
                things = steps.level(self.plan.script)
                self.walls[one] = one.space_id, one.create_in_space("EffectDoor", {
                    **self.plan.ids(things, door), "rotation": thing["Edit"].get("localDirection") or [0.0, 0.0, 0.0], "charid": thing["Property"]["charid"], "Status_state": strikes.SHUT},
                    self.place(DOOR)), one.create_in_space("InteractSubmitorEntity", {
                        **self.plan.ids(things, socket), **strikes.TERMINAL, "Status_state": strikes.READY, "Interact_open": 1}, self.place(SOCKET))

    def show(self):
        """The battery, for everybody who does not have it yet."""
        x, y, z = self.spot
        for one in self.there():
            if self.shown.get(one, (None,))[0] != one.space_id:
                self.shown[one] = one.space_id, one.create_in_space("InteractWeaponEntity", {
                    **self.looks(), "belongEtsName": self.plan.script, "createTime": time.time(), "GuideUI_visible": int(not self.holder), "GuideUI_style": 1,
                    "GuideUI_offset": [0, 1.0, 0], "visible": not self.holder}, (x, y + 0.5, z))

    def looks(self):
        return strikes.ORB

    def taken(self):
        """Somebody has it in his hands."""

    def set_down(self):
        """It is where it has to be."""
        self.left -= 1
        for one in self.there():
            one.entity_call("ScreenNotify", MESSAGES[-1 - self.left], eid=one.avatar_id)
        if not self.left:
            self.open()

    def tell(self, props):
        for one, (space, eid) in self.shown.items():
            if one.space_id == space:
                one.set_props(eid, props)

    def near(self, session, spot):
        return session.position and math.dist(session.position, spot) <= NEAR

    def use(self, session, eid):
        space, wall, socket = self.walls.get(session, (None, None, None))
        if self.spot and not self.holder and self.shown.get(session) == (session.space_id, eid) and self.near(session, self.spot) and strikes.HAND not in session.ammo:
            own = strikes.arm(session, self.form, eid, {"belongEtsName": self.plan.script, "entityType": "InteractWeaponEntity", "entityKey": ""})
            if own:
                self.holder, self.own = session, own
                self.taken()
                self.tell({"visible": False, "GuideUI_visible": 0})
        elif self.holder is session and (space, socket) == (session.space_id, eid) and self.near(session, self.place(self.socket)):
            self.empty_hands()
            self.over()
            self.set_down()

    def empty_hands(self):
        if self.holder:
            strikes.disarm(self.holder, self.form, self.own)
            self.holder = self.own = None

    def put_back(self):
        """He has died or gone: the battery lies where it was."""
        if self.holder:
            eid = self.shown.get(self.holder, (None, None))[1]
            if eid and self.holder.space_id == self.shown[self.holder][0]:
                self.holder.set_props(eid, {"Interact_carryOwnerID": ""})
            self.empty_hands()
            self.tell({"visible": True, "GuideUI_visible": 1})

    def leaves(self, session):
        if session is self.holder:
            self.put_back()

    @property
    def done(self):
        """Nothing to carry in this step, or not any more."""
        return self.home is None

    def over(self):
        for one, (space, eid) in self.shown.items():
            if one.space_id == space:
                one.remove_entity(eid)
        self.shown, self.home, self.last, self.spot = {}, None, None, None

    def open(self):
        for one, (space, door, socket) in self.walls.items():
            if one.space_id == space:
                one.set_props(door, {"Status_state": strikes.OPEN})
                one.set_props(socket, {"Status_state": strikes.DONE, "Interact_open": 0})

    def end(self):
        self.empty_hands()
        self.over()
        for one, (space, *there) in self.walls.items():
            if one.space_id == space:
                for eid in there:
                    one.remove_entity(eid)
        self.walls = {}


def spot_of(plan, pattern):
    """Where the group with this name is in the level script: there the Servitor of a step comes."""
    import frontlines
    return next(frontlines.spot(plan.script, thing) for thing in steps.level(plan.script).values() if re.fullmatch(pattern, fights.name(thing)))
