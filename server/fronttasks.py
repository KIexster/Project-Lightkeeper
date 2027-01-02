"""What there is to do in a fight of the Front Lines besides defeating everybody (docs/frontlines.md, "The tasks").

The game's own texts name the task of every fight (the nodes of its level script, TID_ETS_<script>_NOD), and what it needs stands in the level
script. In which order things happen is what the texts say. So far there are places to hold, things to destroy, terminals that switch off lasers, and
batteries for a barrier (frontbatteries.py)."""
import itertools
import math
import re
import time
import typing

import braziers
import contracts
import fights
import frontbatteries
import frontfuses
import frontbeams
import missions
import steps
import strikes

CONTEST, DISABLED = 2, 0  # UConst.OccupyStatus: enemies are there as well; Status_enabled
FLASH = 22  # TaskTypeEnum.FlashEventTask: in the open world the client shows an objective of the Front Lines only with this type, while Task_specialTopTask is the same
AWHILE = 2.0  # seconds
GUARDS, TASK, DONE = range(3)
RAY_ON, VOLTAGE, EVERY = 2, 150.0, 0.5  # Status_state; what a laser costs, how often (seconds): ours, like the high voltage of a strike (courses.py)
NEAR = 6.0  # metres from a terminal; ours, the client shows the button from 3
# What the texts of a fight are, as the keys of its nodes. guards: first those who are there; without it the place can be taken at once. task: to hold it.
# after: the others only come when he has it, and last: the last of them. Without these two they come while he takes it
HOLDS = {
    "JSM_Frontline_station_04": {"guards": "2ikvnVRZLwLBgtVh5RfzRY", "task": "UFonaT5uDhvyyUENgJU5QG"},
    "JSM_Frontline_station_06": {"guards": "ksKyvX7F2TwtjL4q2YfyxR", "task": "G8R5dxZfsWrqNdGoF9efFm"},
    "JSM_Frontline_campus_02": {"guards": "oFVU9yZoTmLNsgtRnRwGye", "task": "twRMH8VxSrWfe4yNQ3fbqm"},
    "RedSea_Frontline_curse_02_new": {"task": "rHQNopPwKyvpSmi87gaELA", "after": "Vchitpd3CKtHLvnY3tw9eS", "last": "Y6iSX8xU6TYsYN8hJTDvu6"}}


class Step(typing.NamedTuple):
    """A part of a fight. It is over when all of its enemies are defeated, what has to break is broken, the place is taken and the terminal is used."""
    text: str  # the node with the text
    foes: tuple = ()  # its waves: each is what the names of the groups are like
    shoot: tuple = ()  # what has to be destroyed, one row after the other: the names, with that of the group they are in
    hold: str = ""  # the name of a place to take
    look: str = ""  # what else there is to see (SceneModelEffect): what the names are like
    use: str = ""  # the name of a terminal that can be used when the enemies are defeated
    off: str = ""  # the lasers that it switches off: what their names are like. They are on from the beginning of the fight
    beam: str = ""  # what the beams are like that go from a Servitor to what it protects (frontbeams.py)
    battery: str = ""  # its Servitor comes at the group with this name, and leaves a battery that has to be carried to the barrier
    again: bool = False  # the same ones as before
    fuse: str = ""  # with `battery`: what is left is an explosive, this is where it goes, and then it can be shot (frontfuses.py)
    leader: tuple = ()  # (prefab, the name of a group): he comes instead of the first one of it


# Fights that go step by step. Which groups and things belong together is what their numbers say. Ours: where a text leaves it open (docs/frontlines.md)
PLANS = {
    "RedSea_Frontline_human_04": (  # "Beacon Sabotage": three times enemies and then a beacon
        Step("2ED6efos3QyQtidqpmFd9h", ("斯芬克斯1|刷怪笼1-.",)), Step("UG3QGWyPDaToyDmy4zY3hJ", shoot=("可破坏物1",)),
        Step("kc3Y9RWmpv8xgBVu45fjpb", ("斯芬克斯2|刷怪笼2-.",)), Step("BEbWecck7rMWYDJeFbQNrN", shoot=("可破坏物2",)),
        Step("mYJv8W4a8ZgwKB3PwePtHB", ("斯芬克斯3|刷怪笼3-.",)), Step("8TUdCR8CJqSGodTUGxAwGV", shoot=("可破坏物3",)),
        Step("RSis8BTiMgHcfWQLsH8ged", ("前线米诺陶|刷怪笼4-1",))),
    "RedSea_Frontline_human_03": (  # "Conflux Shutdown"
        Step("dPY9N586m3HzobGgvDjFmN", ("刷怪笼0",)),
        Step("nzKgLDXXSqHJxwvcTyA8UP", ("刷怪笼1-.", "刷怪笼2-."), hold="通用PVE占领点1", look="场景模型特效-装置[12]"),
        Step("nzKgLDXXSqHJxwvcTyA8UP", ("刷怪笼3-.", "刷怪笼4-."), hold="通用PVE占领点2", look="场景模型特效-装置[12]"),
        Step("8hVnRP4uB8bN9HqvZCfSRA", shoot=("可破坏物",)),
        Step("wYFzyTT24orMe3Va8FxTbB", ("前线米诺陶|刷怪笼5-1",))),
    # "Illegal Detainment": https://www.youtube.com/watch?v=e3JI-HdeK-o. Vex and Cabal around a cage of light; when the Sphinx is dead it is gone, and
    # the Juggernaut who was in it fights. Ours: with which group the Sphinx comes (the script does not name it), and the waves
    "RedSea_Frontline_curse_03": (
        Step("rHQNopPwKyvpSmi87gaELA", ("VEX0-[15]|卡巴尔0-1", "VEX0-[234]"), look="罩子", leader=("Common_Vex_Sphinx_HyperBeam_Head", "VEX0-5")),
        Step("Vchitpd3CKtHLvnY3tw9eS", ("前线巨灵兵", "卡巴尔补怪"))),
    # "Eye for an Eye": https://www.youtube.com/watch?v=2NWIMkeyarg. The guards, and twice an Incendior with an explosive for a tank. Ours: who comes with them
    "RedSea_Frontline_curse_01_new": (
        Step("rHQNopPwKyvpSmi87gaELA", ("卡巴尔0-.", "卡巴尔1-1"), look="油罐[12]"),
        Step("7mfpycSNbkfywmjMC7KGM7", ("火枪兵|掉落怪", "卡巴尔补怪|卡巴尔2-1"), ("目标炸药1",), look="油罐[12]", battery="火枪兵", fuse="公共事件交球"),
        Step("Vchitpd3CKtHLvnY3tw9eS", ("掉落怪1|卡巴尔补怪1",), ("目标炸药2",), look="油罐2|油罐3_broken", battery="掉落怪1", fuse="公共事件交球1",
             leader=("Wishseeker_Cabal_Incendior_MagmaThrower_Head", "掉落怪1"))),
    "JSM_Frontline_icefield_02": (  # "Teleportation Ritual"
        Step("TH7EK8CkUDCcbEEzX2WfHL", ("侍僧初始.|初始骑士.", "怪物第一波|尖啸者中")),
        Step("axWqr9jCb8P7SmVcGPSxkf", ("怪物第二波|尖啸者左", "怪物第三波|尖啸者右")),
        Step("G3qXrB9heECUGo3TwpuHHM", ("骚扰小怪|巫师",), ("第一排/水晶.", "第二排/水晶.", "第三排/水晶.")),
        Step("r3aZ8jwXgFkbPjDTK799dc", ("Head欧格|欧格[左右]侧|欧格中央", "前线虫瘤_1|欧格半血补怪."))),
    "JSM_Frontline_icefield_06": (  # "Summoning Ritual"
        Step("SXR42YnkmgcViXE5jfFp53", ("侍僧.|巫师.|Hive初始.",), ("第一排/水晶.", "第二排/水晶.", "第三排/水晶.")),
        Step("HRkSyovLbuVEh4QtKEHQfN", ("前线邪卫",))),
    "JSM_Frontline_icefield_05": (  # "Laser Lockdown". Ours: which terminal has which lasers, but for the front door. So everyone can get to the next one
        Step("KpjXrKjbmxgKjsnMFUYfGh", ("敌人初始|外部魔眼",), beam="连线外部"), Step("remysyTy8Y3WyGg6zgRSqS", use="外部交互物", off="激光正门.*"),
        Step("NWDCFQtHRPQZ9a5eHqtnum", ("敌人下层|下层魔眼",), beam="连线下层", use="下层交互物", off="激光一楼.*"),
        Step("NWDCFQtHRPQZ9a5eHqtnum", ("hive|左侧魔眼",), beam="连线左侧", use="左侧交互物", off="激光二楼门.*"),
        Step("NWDCFQtHRPQZ9a5eHqtnum", ("敌人二层|二层魔眼",), beam="连线二楼", use="二层交互物", off="激光二楼窗户")),
    # Seven batteries for the barrier of the first: https://www.youtube.com/watch?v=D0QefPeLWog ("Barriers deactivated: 1/7"). The second has the same
    # text. Ours: who comes with which, and that after the three Servitors that are called "drops a ball" the same ones come again, alone
    "JSM_Frontline_icefield_01": (  # "Research Center Break-in"
        Step("rHQNopPwKyvpSmi87gaELA", ("初始掉球魔眼|敌人初始|hive初始",), battery="魔眼"),
        Step("rHQNopPwKyvpSmi87gaELA", ("掉球魔眼A|魔眼护卫队",), battery="魔眼"),
        Step("rHQNopPwKyvpSmi87gaELA", ("掉球魔眼B|球补充",), battery="魔眼"),
        *(Step("rHQNopPwKyvpSmi87gaELA", (name,), battery="魔眼", again=True) for name in ("掉球魔眼A", "掉球魔眼B") * 2),
        Step("Vchitpd3CKtHLvnY3tw9eS", ("前线队长|劫匪[12]", "护卫队[左右]"))),
    "JSM_Frontline_station_03": (  # "Take the Initiative"
        Step("5HJWkpZQHcgYE59zd399J5", ("掉球魔眼Elite|1-1",), battery="掉球魔眼Elite"),
        Step("5HJWkpZQHcgYE59zd399J5", ("掉球魔眼A|2-1",), battery="掉球魔眼A"),
        Step("5HJWkpZQHcgYE59zd399J5", ("掉球魔眼B|2-2",), battery="掉球魔眼B"),
        *(Step("5HJWkpZQHcgYE59zd399J5", (name,), battery=name, again=True) for name in ("掉球魔眼A", "掉球魔眼B") * 2),
        Step("mcTj5Y2RLFYfQqAiKkb5rh", ("前线队长", "3-1")))}
numbers = itertools.count(1)


def of(lines, script, race="Fallen"):
    """The task of this fight, or None: then it is won when everybody is defeated. lines: the FrontLines of one who is in it."""
    if script == "JSM_Frontline_campus_03" and steps.level(script):
        import fronttransport  # which needs this file itself
        return fronttransport.Transport(lines.front, race)
    if script == "JSM_Frontline_station_01" and steps.level(script):
        import fronttraps
        return fronttraps.Traps(lines.front, race)
    import frontboss  # which needs this file itself
    if script in frontboss.BOSSES and steps.level(script):
        return frontboss.Boss(lines.front, script, race)
    if script in PLANS and steps.level(script):
        return Plan(lines.front, script, race)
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

    def hit(self, session, eid):
        return False

    def use(self, session, eid):
        pass

    def leaves(self, session):
        pass

    def touched(self, session, eid):
        pass

    def puts_down(self, session):
        pass


class Plan(Hold):
    """A fight that goes step by step (PLANS)."""
    goal = None  # where the players have to go, if it is not the place of the fight

    def __init__(self, front, script, race, plan=None):
        self.front, self.script, self.race, self.steps = front, script, race, plan or PLANS[script]
        self.made, self.told, self.changed, self.asked, self.place = {}, {}, {}, set(), None
        self.key = self.thing = None
        self.scenery = {}  # session -> (space, [entities])
        self.rays = {key: thing for key, thing in steps.level(script).items() if thing["Type"] == "GroupingRayTrap" and any(
            step.off and re.fullmatch(step.off, fights.name(thing)) for step in self.steps)}  # those that are on
        self.beams, self.again = {}, {}  # session -> (space, {entity: key}); session -> when a laser can hurt him once more
        self.panels, self.used = {}, True  # session -> (space, the terminal)
        self.links = frontbeams.Beams(self)
        self.batteries = (frontfuses.Fuses if any(step.fuse for step in self.steps) else frontbatteries.Batteries)(self) if any(step.battery for step in self.steps) else None
        self.number, self.broken, self.targets = -1, set(), {}  # targets: session -> (space, {entity: its key in the script})
        self.go_on()

    @property
    def full(self):
        return self.number >= len(self.steps)

    def go_on(self):
        import frontlines  # which needs this file itself
        self.clear()
        self.number += 1
        if self.full:
            return
        step, things = self.steps[self.number], steps.level(self.script)
        self.front.waiting = [list(wave) for pattern in step.foes if (wave := frontlines.groups(self.script, self.race, pattern))]
        self.rows = [row for pattern in step.shoot if (row := {key: thing for key, thing in things.items() if fights.fits(things, thing, pattern)})]
        if step.hold:
            self.key, self.thing = next((key, thing) for key, thing in things.items() if fights.name(thing) == step.hold)
        if step.leader:
            prefab, name = step.leader
            place = frontbatteries.spot_of(self, name)
            self.front.waiting = [[([prefab, *prefabs[1:]] if spot == place else prefabs, spot) for prefabs, spot in wave] for wave in self.front.waiting]
        self.used = not step.use
        if step.battery:
            spot = frontbatteries.spot_of(self, step.battery)
            self.front.waiting = [[(prefabs, spot if any(self.batteries.who in prefab for prefab in prefabs) else place) for prefabs, place in wave] for wave in self.front.waiting]
            self.batteries.begin(spot)

    def holding(self, now, alive):
        """The place of this step, if it has one that is not taken yet."""
        if self.steps[self.number].hold and not self.taken:
            self.build()
            if self.place.tick(now, [enemy.pos for enemy in alive if getattr(enemy, "pos", None)]):  # it says so only once
                self.taken = True
                self.place.say({"Status_enabled": DISABLED, "GuideUI_visible": 0})

    def tick(self, now, alive, waiting, coming=False):
        step = self.steps[self.number]
        self.holding(now, alive)
        self.show()
        self.lasers()
        if step.beam:
            self.links.show(step.beam)
        if self.batteries:
            self.batteries.tick(alive, waiting or coming)
        if not self.used and not (alive or waiting or coming):
            self.terminal()
        if (not self.batteries or self.batteries.done) and (not step.fuse or self.batteries.placed) and self.used and (self.taken or not step.hold) and self.row is None and not (alive or waiting or coming):
            self.go_on()
        if not self.full:
            self.tell(self.steps[self.number].text)
        return True

    @property
    def row(self):
        """What has to be destroyed now."""
        if not self.full and self.steps[self.number].fuse and not self.batteries.placed:
            return None
        return next((row for row in self.rows if not self.broken.issuperset(row)), None)

    def show(self):
        """What has to be destroyed, for everybody who is there and does not have it yet."""
        import frontlines
        things, step = steps.level(self.script), self.steps[self.number]
        for lines in self.front.people:
            one = lines.session
            if step.look and lines.there() and self.scenery.get(one, (None,))[0] != one.space_id:
                self.scenery[one] = one.space_id, [one.create_in_space("SceneModelEffect", self.sight(key, thing), frontlines.spot(self.script, thing))
                    for key, thing in things.items() if thing["Type"] == "SceneModelEffect" and re.fullmatch(step.look, fights.name(thing))]
            if not lines.there() or self.row is None:
                continue
            if self.targets.get(one, (None,))[0] != one.space_id:
                self.targets[one] = one.space_id, {}
            there = self.targets[one][1]
            for key, thing in self.row.items():
                if key in self.broken or key in there.values():
                    continue
                props = {**fights.looks(self.script, thing), "belongEtsName": self.script, "entityKey": key, "instanceID": key, "createTime": time.time(),
                         "rotation": thing["Edit"].get("localDirection") or [0.0, 0.0, 0.0], "GuideUI_visible": 1, "GuideUI_style": 1,
                         "GuideUI_offset": [0, 1.0, 0], "maxhp": 1.0, "hp": 1.0, "camp": 3}
                there[one.create_in_space("Destructible", props, frontlines.spot(self.script, thing))] = key

    def sight(self, key, thing):
        """The properties of something that is only there to be seen, or is in the way (SceneModelEffect)."""
        return {**{name: thing["Property"][name] for name in (*braziers.SHOWS, "materialIDOnCreate") if thing["Property"].get(name) not in (None, "")}, "belongEtsName": self.script,
                "entityKey": key, "instanceID": key, "createTime": time.time(), "rotation": thing["Edit"].get("localDirection") or [0.0, 0.0, 0.0]}

    def ids(self, things, key):
        x, _, z = things[key]["Edit"].get("localDirection") or (0.0, 0.0, 0.0)
        return {"entityKey": key, "instanceID": key, "belongEtsName": self.script, "createTime": time.time(),
                "rotation": [x, missions.turn(things, things[key]), z], "scale": things[key]["Edit"].get("localScale") or 1.0}

    def lasers(self):
        """Those that are still on, for everybody who is there and does not have them yet."""
        import frontlines
        things = steps.level(self.script)
        for lines in self.front.people if self.rays else ():
            one = lines.session
            if lines.there() and self.beams.get(one, (None,))[0] != one.space_id:
                self.beams[one] = one.space_id, {one.create_in_space("GroupingRayTrap", {
                    **self.ids(things, key), "sunshinePrefabID": "FallenGroupRayTrapProto", "Status_state": RAY_ON}, frontlines.spot(self.script, thing)): key
                    for key, thing in self.rays.items()}

    def leaves(self, session):
        """He does not take part any more."""
        if self.batteries:
            self.batteries.leaves(session)

    def touched(self, session, eid):
        """A laser has touched him. The client says it all the time while he is in it."""
        space, there = self.beams.get(session, (None, {}))
        now = time.monotonic()
        if space == session.space_id and eid in there and now >= self.again.get(session, 0.0):
            self.again[session] = now + EVERY
            session.combat.wound(None, VOLTAGE, None)

    def terminal(self):
        """The terminal of this step, for everybody who is there and does not have it yet."""
        import frontlines
        things, step = steps.level(self.script), self.steps[self.number]
        key, thing = next((key, thing) for key, thing in things.items() if fights.name(thing) == step.use)
        for lines in self.front.people:
            one = lines.session
            if lines.there() and self.panels.get(one, (None,))[0] != one.space_id:
                self.panels[one] = one.space_id, one.create_in_space("InteractEntity", {
                    **self.ids(things, key), "charid": thing["Property"]["charid"], "materialIDOnCreate": "sm70332", "Status_state": strikes.READY, "Interact_enable": 1,
                    "GuideUI_visible": 1, "GuideUI_style": 1, "GuideUI_offset": [0, 1.5, 0],
                    **strikes.usable(thing["Interact"]["textMultiInteracts"], 0, None)}, frontlines.spot(self.script, thing))

    def use(self, session, eid):
        if self.batteries:
            self.batteries.use(session, eid)
        if self.full or self.used or self.panels.get(session) != (session.space_id, eid):
            return
        import frontlines
        step = self.steps[self.number]
        thing = next(thing for thing in steps.level(self.script).values() if fights.name(thing) == step.use)
        if not session.position or math.dist(session.position, frontlines.spot(self.script, thing)) > NEAR:
            return
        self.used = True
        self.switch_off(step.off)

    def switch_off(self, pattern):
        """Lasers with such a name, for everybody."""
        gone = {key for key, ray in self.rays.items() if re.fullmatch(pattern, fights.name(ray))}
        self.rays = {key: ray for key, ray in self.rays.items() if key not in gone}
        for one, (space, there) in self.beams.items():
            for eid in [eid for eid, key in there.items() if key in gone]:
                del there[eid]
                if one.space_id == space:
                    one.remove_entity(eid)

    def hit(self, session, eid):
        space, there = self.targets.get(session, (None, {}))
        if space != session.space_id or eid not in there:
            return False
        key = there[eid]
        self.broken.add(key)
        for one, (space, theirs) in self.targets.items():
            for eid in [eid for eid, known in theirs.items() if known == key]:
                del theirs[eid]
                if one.space_id == space:
                    one.set_props(eid, {"hp": 0.0, "Status_state": fights.BROKEN})
                    one.remove_entity(eid)
        return True

    def clear(self):
        """What belongs to a step that is over."""
        self.links.clear()
        for one, (space, there) in self.targets.items():
            if one.space_id == space:
                for eid in there:
                    one.remove_entity(eid)
        for one, (space, there) in self.scenery.items():
            if one.space_id == space:
                for eid in there:
                    one.remove_entity(eid)
        self.scenery = {}
        for one, (space, eid) in self.panels.items():
            if one.space_id == space:
                one.remove_entity(eid)
        self.panels = {}
        for one, (eid, space) in self.made.items():
            if one.space_id == space:
                one.remove_entity(eid)
        self.targets, self.made, self.rows, self.place, self.taken = {}, {}, [], None, False

    def end(self):
        super().end()
        self.clear()
        if self.batteries:
            self.batteries.end()
        for one, (space, there) in self.beams.items():
            if one.space_id == space:
                for eid in there:
                    one.remove_entity(eid)
        self.beams = {}
