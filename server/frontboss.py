"""Bosses of the Front Lines whom others protect (docs/frontlines.md, "The bosses"): now and then nothing hurts the boss, until his guards are defeated.

What there is to do and who stands where is what the level scripts say. At how much of his health it changes is from two videos for the Devil Shank
(https://www.youtube.com/watch?v=u1m2nNmid2k) and the Bracus (https://www.youtube.com/watch?v=qzflwEFQHBk), and ours for the others, as is which guards come first."""
import collections
import re
import time
import typing

import fights
import frontbeams
import frontbombs
import frontcannons
import frontcharges
import fugitive
import missions
import steps
from fronttasks import Plan, Step


class Part(typing.NamedTuple):
    step: Step
    until: float = 0.0  # as much of his health is left when the next part begins
    guards: str = ""  # what the names of those are like who protect him: the part is over when they are dead
    bomb: str = ""  # or who leaves a bomb for the shield generator (step.shoot): the part is over when that is broken
    cell: str = ""  # or who leaves the Power Cell for the dome: the part is over when that is open
    cannon: typing.Any = None  # or his shield, until a weapon of this kind hits him (frontcannons.Kind)
    cranium: str = ""  # or who leaves the Arc Cranium for the nodes (step.shoot): the part is over when those are broken
    charges: str = ""  # or who leaves the bombs for the devices that break his shield (frontcharges.py): the part is over when one of them has
    at: str = ""  # where those come who have something for this part, if not where the script has them
    to: tuple = ()  # the points (MonsterAIPath, MonsterBubbleBox) over which he goes meanwhile
    before: bool = False  # he is not there yet: he comes when everything has been destroyed (step.shoot)


FIRST, SECOND, HALF = 2 / 3, 1 / 3, 0.5  # measured at the bars in the videos: the Devil Shank 66 % and 33 %, the Bracus 50 %


DEVIL = Part(Step("WXSeSgb9LgZ4MqrKbfKPg5", ("魔鬼炮舰", "怪物初始.*")), until=FIRST), Part(
    Step("7HkdQvbPeMDiSFRgH9M8xi", ("增援怪物A.",), beam="连线特效[123]"), guards="魔眼[123]", to=("前往左侧",)), Part(
    Step("9jtBmquZRt29ka8rkcuGne"), until=SECOND), Part(
    Step("tyJPhh3SFQH7rUgeaxY45m", ("增援怪物B.",), beam="连线特效[456]"), guards="魔眼[456]", to=("前往右侧",)), Part(
    Step("wJXGM8oQqSo3spkXhoyGib"))
GUROM = Part(Step("VP9i7GiU6FsbojX3rqs9mf", ("巨塔 格尔'奥姆", "刷怪笼1-.")), until=FIRST), Part(
    Step("AoUxhJAx3hV2vS3sgConBW", ("刷怪笼4-.",), shoot=("护罩生成装置1",)), bomb="军团士兵1?", to=("BB-boss2",)), Part(
    Step("REBTLE47mfZJiX9DNsf62o", ("刷怪笼2-.",)), until=SECOND), Part(
    Step("zeuXoXj7snREzUsDtE9UqB", ("刷怪笼3-.",), shoot=("护罩生成装置2",)), bomb="警戒者[12]", to=("BB1-boss5", "BB1-boss4")), Part(
    Step("4z5zkNipb2vLJvhTnsLhfU", ("刷怪笼-.*",)))
KIIROS = Part(Step("UesyWFaFdnR3TsyNB6uBNZ", ("基瑞奥斯-6", "0-.", "狙击手")), cell="侦察机掉球[13]"), Part(
    Step("tMGRD4Ksr8K8xpZuCDbixG", ("1-.",)), cannon=frontcannons.SCORCH), Part(
    Step("QCTbpymA3PN33Fu6DWLN52", ("重型侦察机掉球.*", "2-.", "3-.")))
URUSIUS = Part(Step("NSsRSWmpq7yYtewAJTWkb2", ("boss-.*", "刷怪笼1-[01].*")), until=FIRST), Part(
    Step("FtLsoqUMKTyqXCQHY2xnkF", ("刷怪笼1-[2-4].*",), shoot=("L1vex节点[1-3]",)), cranium="米诺陶[12]"), Part(
    Step("Y7UxWMMexRgxERbyj4zbr9", ("刷怪笼2-.*",)), until=SECOND), Part(
    Step("YxsP6raPvMxwTeuDvomRfb", ("刷怪笼3-.*",), shoot=("L1vex节点[4-8]",), beam="连线特效管理器2"), cranium="米诺陶[34]", at="bb-中转", to=("bb-二阶段boss15",)), Part(
    Step("xzuGXmKysboZCR4Ma82TmX", ("刷怪笼4-.*",)))
RITUAL, CLIMB = "RhLfjNLkyvZeek68TJB6j2", "平台[左右][123]|平台中"
VATHAAL = Part(Step("YM6xm2EzdDdmrB4uxMyD5U", ("凡塔尔 煽动者", "巫师初始[左右]", "护卫[左右]")), until=0.6), *(part for side in "左右中" for part in (
    Part(Step(RITUAL, (f"侍僧法阵{side}", f"自爆法阵{side}"), hold=f"邪魔族占领点{side}")), Part(Step(RITUAL, shoot=(f"水晶{side}.",))))), Part(
    Step("VpddeicK6X8XD5kGEA6JUo", ("护卫占点[左右]",), hold="邪魔族占领点空中", look=CLIMB)), Part(
    Step("TE8rmsa5Fs3L8NGJDg7oJk"), cannon=frontcannons.SWORD), Part(
    Step("jhVWUgeT3QKBHsCDfujzxD", ("护卫最终[左右中]",)))
BRACUS = Part(Step("RhLfjNLkyvZeek68TJB6j2", ("刷怪笼[23]",), shoot=("卡巴尔炸药桶",), look="装置"), before=True), Part(
    Step("YM6xm2EzdDdmrB4uxMyD5U", ("方阵长，戈尔图格", "刷怪笼1?")), until=HALF), Part(
    Step("VpddeicK6X8XD5kGEA6JUo", ("掉球[1-4]",), look="交球陷阱[1-4]"), charges="十夫长[1-4]"), Part(
    Step("MxqXbHAHHCjdtBP6mnU6tE"))
DECURIONS = "DB5WdASJJ6GcyCe2ySVpwB"  # the node with "Defeat the Decurion to acquire a Cabal bomb."
COMES = "JY3wrQ2R6MutSuEMMZK2a6"  # "Event Started": in the video when the Bracus comes
RAYS = 8  # so many hits of the ray break a node, as with the lenses of a strike (courses.ARMS). Ours
BROKEN = {"JSM_Frontline_campus_Boss_01": "DEV4X68pjCzqpoABoURaBb", "JSM_Frontline_icefield_Boss_01": "uVfrT5Vv6jPK3FZQARv8mT",
          "RedSea_Frontline_curse_Boss_new": "3kMJ3TfVDVVxVoFugHHdK9"}  # the nodes with "The boss's shield is broken."
BOSSES = {"JSM_Frontline_campus_Boss_01": ("Destination_FlashPoint_Fallen_PrimeServitor_Default_Boss", KIIROS),
          "JSM_Frontline_icefield_Boss_01": ("Destination_FlashPoint_Hive_Knight_Boomer_Boss", VATHAAL),
          "RedSea_Frontline_human_Boss_01": ("Destination_FlashPoint_Vex_Minotaur_SlapRifle_Boss", URUSIUS),
          "RedSea_Frontline_curse_Boss_new": ("Destination_FlashPoint_Cabal_Colossus_SlugLauncher_Boss_2", BRACUS),
          "RedSea_Frontline_cabal_Boss_01": ("Destination_FlashPoint_Cabal_Colossus_SlugLauncher_Boss", GUROM),
          "JSM_Frontline_station_Boss_01": ("Destination_FlashPoint_Fallen_HeavyShank_Turret_Boss", DEVIL)}


class Boss(Plan):
    def __init__(self, front, script, race):
        prefab, self.parts = BOSSES[script]
        self.captain = fugitive.Fugitive(front, prefab)
        self.guards = {}  # the key in the script of those who protect him now, or have the bomb -> where they are
        self.came = {}  # the same key -> (prefab, where he came)
        self.fallen = set()  # the keys of those of them who are dead
        self.bombs, self.there = None, False  # there: whether he is where he goes in this part
        self.charges = None
        self.cannons, self.struck = None, False  # struck: one of them has hit him
        self.burnt = collections.Counter()  # key of a node -> how often the ray has hit it
        super().__init__(front, script, race, [part.step for part in self.parts])
        if any(part.cell for part in self.parts):
            self.batteries = frontcannons.Cell(self)

    @property
    def part(self):
        return self.parts[self.number]

    @property
    def later(self):
        """Whether he is still to come (Fights.fight)."""
        return not self.full and self.part.before

    @property
    def goal(self):
        """Where the players have to go now."""
        if self.place and not self.taken:
            return tuple(self.place.spot)
        if not self.full and self.part.step.shoot and self.row and not self.part.cranium and not self.part.bomb:
            import frontlines
            return tuple(frontlines.spot(self.script, next(thing for key, thing in self.row.items() if key not in self.broken)))
        return tuple(self.captain.enemy.pos) if self.captain.enemy else None

    def point(self, name):
        thing = next(thing for thing in steps.level(self.script).values() if fights.name(thing) == name)
        return list(thing["Property"]["nodeList"][-1]["Property"]["node"]) if thing["Type"] == "MonsterAIPath" else list(missions.place(thing))

    def go_on(self):
        """Those of a part who have not come yet come with the next one."""
        first, comes, self.there, self.guards = self.number < 0, self.number >= 0 and self.part.before, False, {}
        late = [] if first else [group for wave in self.front.waiting for group in wave]
        super().go_on()
        if first:  # he comes before the others: frontlines.py knows him by that
            self.front.waiting = [[group for wave in self.front.waiting for group in wave]]
            return
        groups = [*(group for wave in self.front.waiting for group in wave), *late]
        if comes:  # from now on the fight is over with the first of the groups (Fights.fight)
            his = next(group for group in groups if self.captain.prefab in group[0])
            groups.remove(his)
            self.front.crowds.insert(0, self.captain.bring(*his, self.names(*his)))
            self.say(COMES)
        self.front.waiting, self.front.coming = [groups] if groups else [], bool(groups)
        self.help()

    def help(self):
        """Those who protect him in this part come, or who has what it needs. In the first part they come after him."""
        if who := self.part.guards or self.part.bomb or self.part.cell or self.part.cranium or self.part.charges:
            if self.part.charges:
                self.say(DECURIONS)
            import frontlines
            self.guards = {key: tuple(self.point(self.part.at)) if self.part.at else frontlines.spot(self.script, thing) for key, thing in steps.level(self.script).items()
                           if thing["Type"] == "Monster" and re.fullmatch(who, fights.name(thing))}
            things = steps.level(self.script)
            self.came = {key: (things[key]["PrefabID"], tuple(place)) for key, place in self.guards.items()}
            self.front.crowds += [self.captain.bring([things[key]["PrefabID"]], place, {"belongEtsName": self.script, "entityKey": key, "instanceID": key})
                                  for key, place in self.guards.items()]

    def names(self, prefabs, place):
        """The properties by which the client knows an enemy of the script. Of those who have something to do here several are alike and come at the same place:
        when they come once more, each is one who is not there."""
        there = {group.props.get("entityKey") for group in self.front.crowds}
        for key, (prefab, spot) in self.came.items():
            if key in self.guards and key not in there and key not in self.fallen and list(prefabs) == [prefab] and tuple(place) == spot:
                return {"belongEtsName": self.script, "entityKey": key, "instanceID": key}
        return frontbeams.names(self.script, prefabs, place)

    def living(self, alive):
        """{key: enemy} of his guards, and whether one comes once more because whoever had him is gone."""
        there = {group.props["entityKey"]: enemy for group in self.front.crowds for enemy in group.members if enemy in alive and group.props.get("entityKey") in self.guards}
        coming = any(self.names(*group).get("entityKey") in self.guards for wave in self.front.waiting for group in wave)
        if not coming:
            self.fallen |= {*self.guards} - {*there}
        return there, coming

    def protected(self, alive):
        """Whether something still protects him. Who has the bomb leaves it where he dies."""
        if self.part.cannon:
            self.cannons = self.cannons or frontcannons.Cannons(self, self.part.cannon)
            return not self.struck
        if self.part.step.hold:  # first the place, and then what comes out of the ground there
            self.show()
            self.holding(self.now, [enemy for enemy in alive if enemy is not self.captain.enemy])  # nothing can hurt him now, so he would be in the way for good
            return not self.taken
        there, coming = self.living(alive)
        if self.part.guards:
            return bool(there) or coming
        for key, enemy in there.items():
            self.guards[key] = tuple(enemy.pos or self.guards[key])
        dead = [] if coming else [key for key in self.guards if key not in there]
        if self.part.charges:
            self.show()
            self.charges = self.charges or frontcharges.Charges(self)
            for key in dead:
                self.charges.lies(key, self.came[key][1])
            self.charges.tick(self.now)
            self.charges.walk(self.captain)
            return not self.struck
        if self.part.cell:
            if dead and not self.batteries.home and self.batteries.left:
                import frontlines
                self.batteries.lies(self.guards[dead[0]], frontlines.spot(self.script, steps.level(self.script)[dead[0]]))
            return bool(self.batteries.left)
        if self.part.step.shoot and not self.part.cranium and not self.part.bomb:
            self.show()
            return self.row is not None
        if self.part.cranium:
            self.show()
            if dead and not self.cannons:
                self.cannons = frontcannons.Cannons(self, frontcannons.CRANIUM, self.came[dead[0]][1], 1)  # where he came from: a Minotaur can die inside a rock
            return self.row is not None
        if not self.bombs and dead:
            self.bombs = frontbombs.Bombs(self, self.guards[dead[0]])
        self.show()
        if self.bombs and self.row is not None:
            self.bombs.tick(time.monotonic())
        return self.row is not None

    def tick(self, now, alive, waiting, coming=False):
        part, self.now = self.part, now
        if part.before:
            self.show()
            if self.row is None:
                self.go_on()
            self.tell(self.steps[self.number].text)
            return True
        helpers = bool(part.guards or part.bomb or part.cell or part.cranium or part.charges)
        guarded = bool(helpers or part.cannon or part.step.hold or part.step.shoot)
        if self.batteries:
            self.batteries.tick()
        if self.cannons:
            self.cannons.tick()
        if self.captain.look(alive, self.part.until, guarded):
            if guarded:
                if helpers and not self.guards:
                    self.help()
                    return True  # they are not among the living of this tick
                if self.part.step.beam:
                    self.links.show(self.part.step.beam)
                self.there = self.there or not self.part.to or self.captain.run([self.point(name) for name in self.part.to])
                if not self.protected(alive):
                    self.go_on()
            elif self.part.until and self.captain.health <= self.part.until + 0.001:
                self.go_on()
                self.captain.keep(self.part.until, True)
        self.tell(self.steps[self.number].text)
        return True

    # ---- the bomb ----
    def hit(self, session, eid):
        """A shot does nothing to a generator, but it is ours. One of a Scorch Cannon breaks his shield, and hurts him from then on."""
        if not self.full and self.part.cannon and not self.struck and self.cannons and self.cannons.fires(session) and session.parts.get(eid, (eid,))[0] == self.captain.eid:
            self.breaks()
        if session.space_id != self.targets.get(session, (None,))[0] or eid not in self.targets[session][1]:
            return False
        if not self.part.cranium and not self.part.bomb:
            return super().hit(session, eid)
        if self.part.cranium and self.cannons and self.cannons.fires(session):  # nothing else breaks a node: effectSkillList in the script
            key = self.targets[session][1][eid]
            self.burnt[key] += 1
            if self.burnt[key] >= RAYS:
                super().hit(session, eid)
        return True

    def breaks(self):
        """His shield."""
        self.struck = True
        self.say(BROKEN[self.script])

    def say(self, node):
        """A message of the script, for all who take part."""
        for lines in self.front.people:
            if lines.takes_part() and lines.there():
                lines.session.entity_call("ShowTips", f"TID_ETS_{self.script}_NOD.{node}.Data.content", {}, eid=lines.session.avatar_id)

    def blast(self, session, eid):
        """His bomb has hit something. Whether it was the generator."""
        return super().hit(session, eid)

    def use(self, session, eid):
        for things in self.bombs, self.batteries, self.cannons, self.charges:
            if things:
                things.use(session, eid)

    def leaves(self, session):
        for things in self.bombs, self.batteries, self.cannons, self.charges:
            if things:
                things.leaves(session)

    def puts_down(self, session):
        for things in self.cannons, self.charges:
            if things:
                things.drop(session)

    def end(self):
        super().end()
        super().clear()  # what clear() has left
        if self.cannons:
            self.cannons.end()

    def clear(self):
        super().clear()
        if self.charges:
            self.scenery, self.charges = self.charges.end(), None
        if self.bombs:
            self.bombs.end()
            self.bombs = None
        if self.cannons and self.cannons.kind == frontcannons.CRANIUM:  # the next one lies somewhere else
            self.cannons.end()
            self.cannons = None
