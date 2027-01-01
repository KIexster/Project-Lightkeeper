"""The mines of the Front Lines fight "Trap Removal" (docs/frontlines.md, "The tasks"), the same for all who are there.

Two kinds stand in its level script. A mine with a laser (TripMine) goes off when somebody touches the beam or shoots at it; the client draws the beam to
the end that the server names. A mine in the ground (DeadBombMine) warns first, and then it goes off. Who shoots it is rid of it, if he is far enough away."""
import math
import time

import combat
import missions
import mines
import steps

NONE, ACTIVE, BROKEN, PRE_ACTIVE = 0, 2, 3, 4  # UConst.SceneEntityStatus
WIRE, GROUND = "TripMine", "DeadBombMine"
LOOKS = {WIRE: {"charid": mines.MODEL, **mines.PROPS}, GROUND: {"charid": "s3027", "prefabID": "Fallendilei", "camp": 3}}  # as in a strike and in a race
HEALTH = 100.0  # one hit is enough
BLAST = {WIRE: mines.BLAST, GROUND: 10.0}  # metres; the second is explodeRange of the prefab, as in a race (races.py)
# Ours: how near one may come to a mine in the ground, how long it warns, and how long one sees it afterwards; how far a beam goes that points up
NEAR, WARNS, GONE, UP = 4.0, 1.0, 1.0, 4.0
LONGEST = 12.0  # metres; ours


class Mines:
    def __init__(self, front, script):
        self.front, self.script, self.things = front, script, steps.level(script)
        self.now = time.monotonic()  # when it was looked at last
        self.live = {}  # key -> (kind, place, where its beam ends or None)
        self.warned, self.after = {}, []  # key -> when it goes off; [(when, session, space, entity)] of those that are no more
        self.shown = {}  # session -> (space, {entity: key})

    def lay(self, group, floor):
        """Those of a group of the script are there from now on. floor: how high the ground is there, for the beams."""
        import frontlines
        parent = next(key for key, thing in self.things.items() if thing["Type"] == "EmptyEntity" and thing["Edit"]["editName"] == group)
        for key, thing in self.things.items():
            if thing["Type"] in LOOKS and thing["Edit"].get("parent") == parent:
                place = tuple(frontlines.spot(self.script, thing))
                self.live[key] = thing["Type"], place, self.beam(key, thing, place, floor) if thing["Type"] == WIRE else None

    def rotation(self, thing):
        x, _, z = thing["Edit"].get("localDirection") or (0.0, 0.0, 0.0)
        return [x, missions.turn(self.things, thing), z]

    def beam(self, key, thing, place, floor):
        """Where the beam of a mine ends."""
        down, turn, _ = map(math.radians, self.rotation(thing))
        length = UP if down <= 0 else min(LONGEST, max(1.0, (place[1] - floor) / math.sin(down)))
        way = math.sin(turn) * math.cos(down), -math.sin(down), math.cos(turn) * math.cos(down)
        return tuple(a + length * b for a, b in zip(place, way))

    def tick(self, now):
        self.now = now
        self.show()
        for one in self.standing():
            x, y, z = one.position
            for key, (kind, place, end) in list(self.live.items()):
                if kind == WIRE and any(mines.beside((x, y + up, z), place, end) < mines.WIDE for up in mines.BODY):
                    self.explode(key)
                elif kind == GROUND and key not in self.warned and math.dist((x, y, z), place) < NEAR:
                    self.warned[key] = now + WARNS
                    self.tell(key, {"Status_state": PRE_ACTIVE})
        for key in [key for key, when in self.warned.items() if now >= when]:
            self.explode(key)
        for last in [last for last in self.after if now >= last[0]]:
            self.after.remove(last)
            _, one, space, eid = last
            if one.space_id == space:
                one.remove_entity(eid)

    def standing(self):
        return [lines.session for lines in self.front.people if lines.joined and lines.there() and lines.session.position and not lines.session.combat.dead]

    def show(self):
        """Everybody has those that are there."""
        for lines in self.front.people:
            one = lines.session
            if not lines.there():
                continue
            if self.shown.get(one, (None,))[0] != one.space_id:
                self.shown[one] = one.space_id, {}
            there = self.shown[one][1]
            for key in self.live.keys() - set(there.values()):
                kind, place, end = self.live[key]
                known = {name: value for name, value in self.things[key]["Property"].items() if name in ("shapeArgs", "shapeOffset", "useTripRay")} if kind == WIRE else {}
                eid = one.create_in_space(kind, {
                    **known, "entityKey": key, "instanceID": key, "belongEtsName": self.script, "rotation": self.rotation(self.things[key]), **LOOKS[kind], "createTime": time.time(), "hp": HEALTH, "maxhp": HEALTH,
                    **({"infaredEndpoint": list(end)} if end else {"Status_state": PRE_ACTIVE if key in self.warned else NONE})}, place)
                there[eid] = key

    def tell(self, key, props):
        for one, (space, there) in self.shown.items():
            for eid in [eid for eid, known in there.items() if known == key and one.space_id == space]:
                one.set_props(eid, props)

    def hit(self, session, eid):
        """Somebody has shot at something. Whether it was a mine."""
        space, there = self.shown.get(session, (None, {}))
        if space != session.space_id or eid not in there:
            return False
        self.explode(there[eid])
        return True

    def explode(self, key):
        """It goes off for everybody, and hurts who is near."""
        kind, place, _ = self.live.pop(key)
        self.warned.pop(key, None)
        self.tell(key, {"hp": 0.0, "Status_state": BROKEN})
        when = self.now + GONE
        for one, (space, there) in self.shown.items():
            for eid in [eid for eid, known in there.items() if known == key]:
                del there[eid]
                self.after.append((when, one, space, eid))
        for one in self.standing():
            x, y, z = one.position
            away, full = math.dist((x, y + mines.BODY[1], z), place), one.combat.full
            if away < BLAST[kind]:
                whole = full["shield"] / combat.SHIELD_RATE + full["hp"] / combat.HEALTH_RATE
                one.combat.wound(None, mines.SHARE * (1 - away / BLAST[kind] / 2) * whole, None)

    def end(self):
        for one, (space, there) in self.shown.items():
            if one.space_id == space:
                for eid in there:
                    one.remove_entity(eid)
        for _, one, space, eid in self.after:
            if one.space_id == space:
                one.remove_entity(eid)
        self.live, self.warned, self.after, self.shown = {}, {}, [], {}
