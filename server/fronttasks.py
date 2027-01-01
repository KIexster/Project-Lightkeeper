"""What there is to do in a fight of the Front Lines besides defeating everybody (docs/frontlines.md, "The tasks").

The game's own texts name the task of every fight (the nodes of its level script, TID_ETS_<script>_NOD), and what it needs stands in the level
script. In which order things happen is what the texts say. So far only the places to hold are done."""
import itertools
import math
import time

import contracts
import missions
import steps
import strikes

CONTEST, DISABLED = 2, 0  # UConst.OccupyStatus: enemies are there as well; Status_enabled
FLASH = 22  # TaskTypeEnum.FlashEventTask: in the open world the client shows an objective of the Front Lines only with this type, while Task_specialTopTask is the same
AWHILE = 2.0  # seconds
GUARDS, TASK, DONE = range(3)
# What the texts of a fight are, as the keys of its nodes. guards: first those who are there; without it the place can be taken at once. task: to hold it.
# after: the others only come when he has it, and last: the last of them. Without these two they come while he takes it
HOLDS = {
    "JSM_Frontline_station_04": {"guards": "2ikvnVRZLwLBgtVh5RfzRY", "task": "UFonaT5uDhvyyUENgJU5QG"},
    "JSM_Frontline_station_06": {"guards": "ksKyvX7F2TwtjL4q2YfyxR", "task": "G8R5dxZfsWrqNdGoF9efFm"},
    "JSM_Frontline_campus_02": {"guards": "oFVU9yZoTmLNsgtRnRwGye", "task": "twRMH8VxSrWfe4yNQ3fbqm"},
    "RedSea_Frontline_curse_02_new": {"task": "rHQNopPwKyvpSmi87gaELA", "after": "Vchitpd3CKtHLvnY3tw9eS", "last": "Y6iSX8xU6TYsYN8hJTDvu6"}}
numbers = itertools.count(1)


def of(lines, script):
    """The task of this fight, or None: then it is won when everybody is defeated. lines: the FrontLines of one who is in it."""
    if script not in HOLDS:
        return None
    found = next(((key, thing) for key, thing in steps.level(script).items() if thing["Type"] == "OccupyPointPVE"), None)
    return Hold(lines.front, script, *found) if found else None


def follow(session, on):
    """Whether his screen shows the task of the fight or his quest."""
    session.set_props(session.avatar_id, {"Task_specialTopTask": FLASH * bool(on)})


class Place(contracts.Point):
    """A place that the players of a Front have to hold together. Nobody gets on while enemies stand in it: the client has a text for that
    ("Defeat the combatants near the capture point.")."""
    def __init__(self, task, spot, radius):
        super().__init__(task, None, spot, contracts.HOLD, task, radius)
        self.blocked = False

    def screens(self):
        return [(one, eid) for one, (eid, space) in self.trove.made.items() if one.space_id == space]

    def now(self):
        """What somebody who comes later has to know: who holds it at this moment, and whether it goes on. Otherwise the next one to leave is
        taken out of a list that his client does not have."""
        status = CONTEST if self.blocked else contracts.NOBODY if self.since is None else contracts.OCCUPYING
        return {"entityIDList": [one.avatar_id.decode() for one in self.listed], "statusCode": status,
                "CProgress_rate": 100.0 / self.seconds if status == contracts.OCCUPYING else 0.0}

    def tick(self, now, foes=()):
        there = [one for one in self.crew.standing() if one.position and math.dist(one.position, self.spot) < self.radius]
        blocked = bool(there) and any(math.dist(place, self.spot) < self.radius for place in foes) and self.done(now) < self.seconds
        if blocked:
            if not self.blocked:
                self.held, self.since = self.done(now), None
                self.say({"CProgress_rate": 0.0, "CProgress_point": 100.0 * self.held / self.seconds})
            self.among(there)
            if not self.blocked:
                self.say({"statusCode": CONTEST})
            self.blocked = True
            return False
        if self.blocked:
            self.blocked = False
            if not there:
                self.among([])
                self.say({"statusCode": contracts.NOBODY})
        return super().tick(now)


class Hold:
    """Guards, a place to hold, and those who come to help them."""
    session = None  # contracts.Point asks for one; here it is for everybody

    def __init__(self, front, script, key, thing):
        self.front, self.script, self.key, self.thing = front, script, key, thing
        self.texts = HOLDS[script]
        self.state = GUARDS if "guards" in self.texts else TASK
        self.made, self.told = {}, {}  # session -> (the entity of the place, in which space); session -> (the node with the text, which text)
        self.changed = {}  # session -> when his text was changed
        self.asked = set()  # whose screen was asked to show the task in place of his quest
        self.place = None

    def standing(self):
        return [one.session for one in self.front.people if one.takes_part() and one.there() and not one.session.combat.dead]

    @property
    def full(self):
        return self.state == DONE

    def tick(self, now, alive, waiting, coming=False):
        """Whether the next wave may come. alive: the enemies that are there. waiting: whether others will come. coming: a part of this wave
        still has to."""
        if self.state == GUARDS and not alive and not coming:
            self.state = TASK
        if self.state == TASK:
            self.build()
            if self.place.tick(now, [enemy.pos for enemy in alive if getattr(enemy, "pos", None)]):
                self.state = DONE
                self.place.say({"Status_enabled": DISABLED, "GuideUI_visible": 0})
        self.tell(self.text(waiting))
        return self.state == DONE or self.state == TASK and "after" not in self.texts

    def text(self, waiting):
        if self.state == GUARDS:
            return self.texts["guards"]
        if self.state == TASK or "after" not in self.texts:
            return self.texts["task"]
        return self.texts["after" if waiting else "last"]

    def build(self):
        """The place, for everybody who is there and does not have it yet."""
        import frontlines  # which needs this file itself
        spot = frontlines.spot(self.script, self.thing)
        if self.place is None:
            self.place = Place(self, spot, contracts.reach(self.thing))
        for lines in self.front.people:
            one = lines.session
            if not lines.there() or self.made.get(one, (None, None))[1] == one.space_id:
                continue
            x, _, z = self.thing["Edit"].get("localDirection") or (0.0, 0.0, 0.0)
            known = contracts.empty(self.thing["Property"])
            known.setdefault("charid", contracts.NOTHING)  # one of them has no model of its own, and the client makes nothing without one
            done = 100.0 * min(1.0, self.place.done(time.monotonic()) / self.place.seconds)
            eid = one.create_in_space("OccupyPointPVE", {
                **known, "entityKey": self.key, "instanceID": self.key, "belongEtsName": self.script,
                "rotation": [x, missions.turn(steps.level(self.script), self.thing), z], "scale": self.thing["Edit"].get("localScale") or 1.0,
                "unitType": 3, "Interact_num": 1, "Interact_cfgs": [], "prefabShaderDataList": [], "Status_state": 2, "Status_enabled": 1,
                "CProgress_refreshTime": time.time(), "CProgress_point": done, **self.place.now(), "GuideUI_template": "Occupation",
                "GuideUI_avatars": [one.avatar_id.decode()], "GuideUI_offset": [0, 1.0, 0], "GuideUI_style": -1, "GuideUI_visible": 1,
                "GuideUI_stamp": time.time()}, spot)
            self.made[one] = eid, one.space_id

    def tell(self, key):
        """The task on the left of the screen, for those who take part."""
        here = [one.session for one in self.front.people if one.takes_part() and one.there()]
        for one in self.asked - set(here):
            self.asked.discard(one)
            follow(one, False)
        for one in [one for one, (_, text) in self.told.items() if one not in here or text != key]:
            self.close(one)
        for one in here:
            if one not in self.told:
                node = f"frontline{next(numbers)}"
                self.told[one] = node, key
                self.changed[one] = time.monotonic()
                if one not in self.asked:  # only once: he may choose his quest again
                    self.asked.add(one)
                    follow(one, True)
                title, text = (f"TID_ETS_{self.script}_NOD.{key}.Data.{name}" for name in ("nodeTitle", "bbList.0.0.nodeDesc"))
                strikes.objective(one, node, title, text, 0, 1, False, kind=FLASH)

    def choose(self, one, on):
        """He wants to see the task or his quest. The client also says "the quest" by itself when one text goes and the next one comes: that is not
        his wish."""
        if one in self.told and (on or time.monotonic() - self.changed.get(one, -math.inf) > AWHILE):
            follow(one, on)

    def close(self, one):
        node, _ = self.told.pop(one)
        one.set_attr(one.avatar_id, ["Task_taskUIControlNodes", node], None)

    def end(self):
        """The fight is over, won or given up."""
        for one in list(self.told):
            self.close(one)
        for one in self.asked:
            follow(one, False)
        self.asked.clear()
        for one, (eid, space) in self.made.items():
            if one.space_id == space:
                one.remove_entity(eid)
        self.made = {}
