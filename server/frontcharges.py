"""The traps of the Bracus in the Front Lines (docs/frontlines.md, "The bosses"): four devices that break shields. A fallen Decurion leaves a bomb, and carried into the
container of a device it sets that off. If the Bracus stands there when it explodes, his shield is gone: "Wait for the right moment".

Ours: everybody has bombs of his own, and one that was for nothing lies where it was; the seconds, and how far an explosion reaches."""
import math

import frontbatteries
import steps
import strikes

FORM = "10020"  # SkillLiteTransformData, who carries a bomb of the Cabal: GuideUIMgrEntity of the script shows him the containers
BOMB, INTO = "o3951", 10031  # the model ("Cabal control core") and the button (InteractData, "Cabal drill, put in the ball")
BOOM = "me20847"  # BaseModel: "Cabal explosive barrel, explosion"
DELAY, SHOWN = 3.0, 3.0  # seconds from the warning to the explosion, and until nothing is left of it
REACH = 9.0  # metres
STAY = 8.0  # seconds that he stands at a device before he goes to the next one
NEAR = frontbatteries.NEAR


class Charges:
    def __init__(self, plan):
        import fights
        self.plan, self.keys = plan, {fights.name(thing): key for key, thing in steps.level(plan.script).items()}
        self.spots = {}  # the key of a fallen Decurion -> where his bomb lies
        self.there = {}  # session -> (space, {entity: the key of the Decurion}, {entity: number of the container})
        self.held = {}  # session -> (space, the bomb in his hands, the slot of his own weapon)
        self.lit = {}  # number of a device -> (when it explodes, {session: (space, the area)})
        self.smoke = []  # (when it goes, {session: (space, the area)}) of those that have exploded
        self.now, self.at, self.since = 0.0, 0, None  # at: the device to which he goes; since when he is there

    def spot(self, number, name="交互容器"):
        import frontlines  # which needs fronttasks.py itself
        return frontlines.spot(self.plan.script, steps.level(self.plan.script)[self.keys[f"{name}{number + 1}"]])

    def lies(self, key, spot):
        self.spots.setdefault(key, tuple(spot))

    def people(self):
        return [lines.session for lines in self.plan.front.people if lines.there()]

    def walk(self, captain):
        """He goes from one device to the next, and stands still while one of them is lit there."""
        if self.at in self.lit:
            self.since = self.now
        elif self.since is not None and self.now - self.since >= STAY:
            self.at, self.since = (self.at + 1) % 4, None
        if self.since is None and captain.run([self.plan.point(f"bbp2-{self.at + 1}"), list(self.spot(self.at, "触发器"))]):
            self.since = self.now

    def tick(self, now):
        self.now = now
        for one in [one for one, (space, *_) in self.held.items() if one.combat.dead or space != one.space_id]:
            self.drop(one)
        for one in self.people():
            self.show(one)
        for number, (when, areas) in list(self.lit.items()):
            if now >= when:
                self.explode(number, areas)
        for old in [old for old in self.smoke if now >= old[0]]:
            self.smoke.remove(old)
            self.sweep(old[1])

    def show(self, one):
        things = steps.level(self.plan.script)
        if self.there.get(one, (None,))[0] != one.space_id:
            self.there[one] = one.space_id, {}, {}
            for number in range(4):
                self.there[one][2][one.create_in_space("InteractSubmitorEntity", {
                    **self.plan.ids(things, self.keys[f"交互容器{number + 1}"]), "charid": "s3127", "Status_state": strikes.READY, "Interact_open": 1,
                    **strikes.usable(INTO, 0, (4, ""), transformsLiteExit=[int(FORM)])}, self.spot(number))] = number
        _, bombs, _ = self.there[one]
        for key, (x, y, z) in self.spots.items():
            if key not in bombs.values():
                bombs[one.create_in_space("InteractWeaponEntity", {
                    "charid": BOMB, "belongEtsName": self.plan.script, "GuideUI_visible": 1, "GuideUI_style": 1, "GuideUI_offset": [0, 1.0, 0],
                    **strikes.usable(84, 0, None, pickUpLiteTransformID=int(FORM))}, (x, y + 0.5, z))] = key

    def use(self, session, eid):
        space, bombs, containers = self.there.get(session, (None, {}, {}))
        if space != session.space_id or not session.position:
            return
        if eid in bombs and session not in self.held and strikes.HAND not in session.ammo and math.dist(session.position, self.spots[bombs[eid]]) <= NEAR:
            if own := strikes.arm(session, FORM, eid, {"belongEtsName": self.plan.script, "entityType": "InteractWeaponEntity", "entityKey": ""}):
                self.held[session] = space, eid, own
                session.set_props(eid, {"visible": False, "GuideUI_visible": 0})
        elif eid in containers and session in self.held and containers[eid] not in self.lit and math.dist(session.position, self.spot(containers[eid])) <= NEAR:
            self.drop(session)
            self.light(containers[eid])

    def light(self, number):
        things, areas = steps.level(self.plan.script), {}
        for one in self.people():
            areas[one] = one.space_id, one.create_in_space("ExplodeArea", {
                **self.plan.ids(things, self.keys[f"范围预警&爆炸{number + 1}"]), "explodeDelay": DELAY, "explodeEffect": BOOM}, self.spot(number))
        self.lit[number] = self.now + DELAY, areas

    def explode(self, number, areas):
        del self.lit[number]
        for one, (space, eid) in areas.items():
            if one.space_id == space:
                one.set_props(eid, {"active": True})
        self.smoke.append((self.now + SHOWN, areas))
        boss = self.plan.captain.enemy
        if boss and boss.pos and math.dist(boss.pos, self.spot(number)) <= REACH:
            self.plan.breaks()

    def drop(self, session):
        """His hands are empty, and the bomb lies where it was."""
        if session not in self.held:
            return
        space, eid, own = self.held.pop(session)
        if space == session.space_id:
            session.set_props(eid, {"Interact_carryOwnerID": "", "visible": True, "GuideUI_visible": 1})
        strikes.disarm(session, FORM, own)

    def sweep(self, areas):
        for one, (space, eid) in areas.items():
            if one.space_id == space:
                one.remove_entity(eid)

    def leaves(self, session):
        """He does not take part any more, or goes."""
        self.drop(session)

    def end(self):
        """Returns what has just exploded, as Plan.scenery: that goes with the next part, or nobody would see the explosion that matters."""
        for one in list(self.held):
            self.drop(one)
        for _, areas in self.lit.values():
            self.sweep(areas)
        left = {}
        for _, areas in self.smoke:
            for one, (space, eid) in areas.items():
                if one.space_id == space:
                    left.setdefault(one, (space, []))[1].append(eid)
        for one, (space, *kinds) in self.there.items():
            for eid in [eid for kind in kinds for eid in kind] if one.space_id == space else ():
                one.remove_entity(eid)
        self.there, self.lit, self.smoke = {}, {}, []
        return left
