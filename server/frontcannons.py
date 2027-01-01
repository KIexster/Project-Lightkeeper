"""Weapons that a fight of the Front Lines lends (docs/frontlines.md, "The bosses"): the Scorch Cannons of Kiiros-6, with the Power Cell that opens the dome over them, 
the Arc Cranium of Urusius, and the swords of Vathaal.

Ours: everybody has his own, so nobody has to wait for another one's."""
import math
import typing

import combat
import frontbatteries
import steps
import strikes



class Kind(typing.NamedTuple):
    form: str  # SkillLiteTransformData
    looks: str  # SunshinePrefabData
    button: int  # InteractData
    high: float  # of its mark


SCORCH = Kind("10004", "shandianhuojiantong", 1014, 1.0)
CRANIUM = Kind("10009", "LaserPrism", 70, 2.4)
SWORD = Kind("10005", "Pe_SwordRelic", 204, 2.0)
DOME = "罩子"
NEAR = 6.0  # metres; ours, the client shows the button from 3


class Cell(frontbatteries.Batteries):
    """One Power Cell, and a dome in place of the door."""
    def __init__(self, plan):
        super().__init__(plan)
        self.left = 1

    def lies(self, place, home):
        """Who had it has died here; he came there. Ours: too far away, or too high up, it lies where he came."""
        near = math.dist(place, home) <= frontbatteries.FAR and abs(place[1] - home[1]) <= frontbatteries.HIGH
        self.home = self.spot = tuple(place if near else home)

    def tick(self, alive=(), coming=True):
        super().tick(alive, coming)

    def wall(self):
        things = steps.level(self.plan.script)
        for one in self.there() if self.left else ():
            if self.walls.get(one, (None,))[0] != one.space_id:
                (dome, thing), (socket, _) = self.things[DOME], self.things[frontbatteries.SOCKET]
                self.walls[one] = one.space_id, one.create_in_space("SceneModelEffect", self.plan.sight(dome, thing), self.place(DOME)), one.create_in_space(
                    "InteractSubmitorEntity", {**self.plan.ids(things, socket), **strikes.TERMINAL, "Status_state": strikes.READY, "Interact_open": 1}, self.place(frontbatteries.SOCKET))

    def open(self):
        for one, (space, dome, socket) in self.walls.items():
            if one.space_id == space:
                one.remove_entity(dome)
                one.set_props(socket, {"Status_state": strikes.DONE, "Interact_open": 0})


class Cannons:
    def __init__(self, plan, kind=SCORCH, at=None, most=None):
        """at: where they lie, if not where the script has them; most: no more than so many."""
        self.plan, self.kind, self.at = plan, kind, at
        self.keys = [key for key, thing in steps.level(plan.script).items() if thing.get("PrefabID") == kind.looks][:most]
        self.there = {}  # session -> (space, {entity: key})
        self.held = {}  # session -> (space, the entity that he has in his hands, the slot of his own weapon)

    def spot(self, key):
        import frontlines  # which needs fronttasks.py itself
        return self.at or frontlines.spot(self.plan.script, steps.level(self.plan.script)[key])

    def model(self, thing):
        known = thing["Property"].get("charid")
        return {"charid": known} if known else {}

    def tick(self):
        things = steps.level(self.plan.script)
        for lines in self.plan.front.people:
            one = lines.session
            if one in self.held and (one.combat.dead or self.held[one][0] != one.space_id or sum(one.ammo.get(strikes.HAND, (0, 0, 0, 0))[2:]) <= 0):  # empty: it is full when he takes it again
                self.drop(one)
            if lines.there() and self.there.get(one, (None,))[0] != one.space_id:
                self.there[one] = one.space_id, {one.create_in_space("InteractWeaponEntity", {
                    **self.plan.ids(things, key), "sunshinePrefabID": self.kind.looks, **self.model(things[key]), "GuideUI_visible": 1, "GuideUI_style": 1,
                    "GuideUI_offset": [0, self.kind.high, 0], **strikes.usable(self.kind.button, 0, None, pickUpLiteTransformID=int(self.kind.form))}, self.spot(key)): key for key in self.keys}

    def use(self, session, eid):
        space, there = self.there.get(session, (None, {}))
        if space != session.space_id or eid not in there or session in self.held or strikes.HAND in session.ammo or not session.position:
            return
        if math.dist(session.position, self.spot(there[eid])) > NEAR:
            return
        own = strikes.arm(session, self.kind.form, eid, {"belongEtsName": self.plan.script, "entityType": "InteractWeaponEntity", "entityKey": there[eid]}, loaded=True)
        if own:
            self.held[session] = space, eid, own
            session.set_props(eid, {"visible": False, "GuideUI_visible": 0})

    def fires(self, session):
        """Whether what he has hit something with is one of them."""
        if session not in self.held or session.slot != strikes.HAND:
            return False
        own = combat.table("SkillLiteTransformData")["Data"][self.kind.form]["ReplaceSkills"]  # the blows of a sword are skills of the form
        return session.frontlines.armed or str(session.frontlines.skill) in map(str, own)

    def record(self, session):
        """It is as good as the best weapon that he wears: on level 1 it would do next to nothing to a boss of his level. Ours."""
        worn = [session.weapons[uid].get("level", 1) for uid, _ in session.equipped.values() if uid in session.weapons]
        return {"level": max(worn, default=1)} if session in self.held else {}

    def drop(self, session):
        """He has his own weapon in his hands again, and it lies where it was."""
        if session in self.held:
            space, eid, own = self.held.pop(session)
            strikes.disarm(session, self.kind.form, own)
            if space == session.space_id:
                session.set_props(eid, {"visible": True, "GuideUI_visible": 1, "Interact_carryOwnerID": ""})

    def leaves(self, session):
        self.drop(session)

    def end(self):
        for one in list(self.held):
            self.drop(one)
        for one, (space, there) in self.there.items():
            if one.space_id == space:
                for eid in there:
                    one.remove_entity(eid)
        self.there = {}
