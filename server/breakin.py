"""The first part of the raid "Gauntlet: Onslaught", "Break In" (dungeon 200101): over the drawbridge into the outpost of the Eclipse Monolith.
Read off a video like fulminator.py (docs/missions.md). There six players shared the tasks; here one does all of them, one after the other."""
import math

import courses
import menace
import tabernacle

# Texts by their number, as in rescue.py
MONOLITH, CAPTURE, BREAKER, BARRIER, BREAKOUT = "2931382293", "319608571", "2583396080", "3018862237", "3792387158"  # the titles
HEAD, PREPARE, FEND, SERVITORS, CAPTAIN, KEY, CONSOLE = (
    "574994542", "3628662733", "3584128416", "76969456", "43374130", "1451786171", "3876427719")
BRIDGE, REMAINING, DESTROY, FINAL, DEEPER = "3676501182", "2370873734", "1936035939", "3903005453", "167678055"
DREG, WRETCH, SHANK, SNIPER, VANDAL, STRONG, OFFICER, WELDER, BLADE = (
    "Common_Fallen_Dreg_Pistol_Normal", "Common_Fallen_Wretch_Spear_Normal", "Common_Fallen_Shank_Pistol_Normal", "Common_Fallen_Shank_Sniper_Elite",
    "Common_Fallen_Vandal_Rifle_Normal", "Common_Fallen_Vandal_Rifle_Elite", "Common_Fallen_Captain_Rifle_Elite",
    "Common_Fallen_Captain_MoltenWelder_Elite", "Common_Fallen_Captain_Blade_Elite")
GREAT, DRONES = "Common_Fallen_HeavyShank_Turret_Head", "Common_Fallen_HeavyShank_Shinka_AOE"  # the large one; a Spread champion
CLOSED, OPEN, KEYED = 1, 2, 4  # Status_state (UConst.SceneEntityStatus). A FilterDoor with 1 is not there, with 2 it is closed, else the key opens it
ACTIVE = "gt01102"  # MessageData: the drawbridge console is activated
CHARGED, MOST = 2216, 10  # BuffInfo "Raid1 battery": what the harder form does to who carries the battery or stands on an altar; its stacks
LIES, LETHAL = 10, 1e9  # seconds until the battery that lies there kills a team, as in the video; more than anybody bears
LET_GO = "Put the battery down before 10 (the round button beside its card). Take it again when the number is low."  # ours
INSIDE, BEFORE = 190.0, 183.0  # x. The doors stand at 185 and are 3 to 5 thick: they shut when all are further than the first, and who then walks up to
# one from inside is still inside. Who is not as far as the second is in front of them
DOORS = "对岸中间门", "对岸左侧门（新）", "对岸右侧门（新）"  # the middle one, and those at the sides, which lead out to the altars
SHUT = "The doors are shut until both circuit breakers are gone."  # ours
CRYSTAL = "s4389"  # BaseModel: that of the crystals of the raid


class Load:
    """The harder form (200103), from https://www.youtube.com/watch?v=MoVkISMbXNk (1:53 to 3:38): who carries the battery gets a stack each second, and so does
    who stands on an altar. With more than ten he dies. Without it they go down again. Lying on the ground it kills the team after a while."""
    def __init__(self, acts):
        self.acts, self.session = acts, acts.session
        self.stacks, self.lies = {}, 0  # player -> how many; for how long it has been lying there
        self.turn, self.line = 0, tabernacle.Line(self.session, "raidBattery", "Battery")

    def watch(self):
        """A step begins."""
        self.turn += 1
        self.lies = 0
        self.line.tell(LET_GO if "brings" in self.acts.step else None)
        self.next(self.turn)

    def next(self, turn):
        self.session.later(1.0, self.session.step, lambda: self.beat(turn))

    def charges(self, who, alone):
        """Alone one stands on the altars one after the other, and only the battery counts."""
        acts, step = self.acts, self.acts.step
        return bool(acts.own and acts.carrier is who or not alone and "paired" in step and who.position and any(
            math.dist(who.position, altar) < step["range"] for altar in (step["at"], step["paired"])))

    def beat(self, turn):
        if turn != self.turn or self.acts.load is not self:
            return
        acts, members = self.acts, self.session.crew.members()
        for who in members:
            had = self.stacks.get(who, 0)
            now = 0 if who.combat.dead else had + 1 if self.charges(who, not members[1:]) else max(0, had - 1)
            if now > MOST:
                who.combat.wound(None, LETHAL, None)
                now = 0 if who.combat.dead else MOST  # just after a hit or a revive nothing hurts him
            self.show(who, now)
        self.lies = self.lies + 1 if acts.laid else 0
        if self.lies > LIES and members[1:]:  # who is alone may wait until he can take it again
            self.lies, acts.fell = 0, True
            acts.put_down()
            acts.carrier = next(iter(self.session.crew.standing()), self.session)
            self.session.crew.wipe()
            return
        self.next(turn)

    def show(self, who, number):
        if number != self.stacks.get(who, 0):
            who.leviathan.buff(who.avatar_id, CHARGED, number)
        self.stacks[who] = number

    def dead(self, who):
        self.show(who, 0)
        self.stacks.pop(who)

    def leave(self):
        self.turn += 1
        self.line.tell(None)
        for who in list(self.stacks):
            self.dead(who)


class Shut:
    """The harder form: those who are inside on the other side cannot get out before both circuit breakers are gone (the same video, 5:04). Who comes back from
    the dead does so outside, and has to get in again: so the doors are only shut while all who stand are inside."""
    def __init__(self, acts, doors):
        self.acts, self.session, self.doors, self.shut = acts, acts.session, doors, False
        self.line = tabernacle.Line(self.session, "raidShut", "Break In")
        self.next()

    def next(self):
        self.session.later(1.0, self.session.step, self.beat)

    def beat(self):
        if self.acts.shut is not self or self.session.acts is not self.acts:
            return
        here = self.session.crew.standing()
        inside = bool(here) and all(one.position and one.position[0] > (BEFORE if self.shut else INSIDE) for one in here)
        if inside != self.shut:
            self.turn(inside)
        self.next()

    def turn(self, shut):
        self.shut = shut
        for door in self.doors:
            if shut:
                self.acts.set(door, courses.GONE)  # it rises as soon as it has a state: a closed one is a new one
            self.acts.set(door, None if shut else OPEN)
        self.line.tell(SHUT if shut else None)

    def leave(self, stays=True):
        """The step is over. stays: he is still in the mission."""
        if self.shut and stays:
            self.turn(False)
        self.line.tell(None)


def story(dungeon):
    """For missions.plan."""
    c = courses.Script(dungeon, MONOLITH)
    if not c.things:
        return []

    def around(*groups):
        return [enemy for group in groups for enemy in c.group(*(group if isinstance(group, tuple) else (group,)))]

    def back(number):
        return f"复活点 (阶段){number}"
    here, there = c.back(back(10)), c.back(back(13))
    guard = [
        c.way(HEAD, back(0), 10, "出生点"),
        c.way(HEAD, back(10), 9, back(0)),
        c.stay(PREPARE, back(10), 8, back=here),
        c.fight(FEND, ("A1初始表演怪（左）-近战", WRETCH, WRETCH, WRETCH), ("A1初始表演怪（右）-近战", WRETCH, WRETCH, WRETCH), ("A1魔眼前高台怪（左）", SNIPER, SNIPER),
                ("A1魔眼前高台怪（右）", SNIPER, SNIPER), back=here)]
    c.title = CAPTURE
    side = "本岸-祭坛魔眼"
    shore = [
        c.fight(SERVITORS, side + "（左）", side + "（右）", ("A2祭坛魔眼小怪（左）", SHANK, SHANK, SHANK), ("A2祭坛魔眼小怪（右）", SHANK, SHANK, SHANK),
                ("A2祭坛魔眼勇士（左）", OFFICER), ("A2祭坛魔眼勇士（右）", OFFICER), back=here,
                sets=c.sets(**{"祭坛-本岸左": CLOSED, "祭坛-本岸右": CLOSED, "卷帘桥": CLOSED, "扫描门-本岸": KEYED, "扫描门-对岸": KEYED})),
        c.fight(CAPTAIN, "密钥掉落队长-左（新）", "密钥掉落队长-右（新）", ("A2密钥队长小弟（左）弱", VANDAL, VANDAL), ("A2密钥队长小弟（右）弱", VANDAL, VANDAL), back=here,
                message="gt01103"),
        c.pick(KEY, "左侧密钥", back(10), message="gt01104"),
        c.way(CONSOLE, "祭坛1复活点 (特殊)", 5, back(10), around=around(("A3针对祭坛怪物（左）高压2人", WELDER, VANDAL), ("A3针对祭坛怪物（左）低压", SHANK, SHANK))),
        c.way(CONSOLE, "祭坛3复活点 (特殊)", 5, back(10), around=around(("A3针对祭坛怪物（右）高压2人", WELDER, VANDAL), ("A3针对祭坛怪物（右）低压", SHANK, SHANK)),
              message=ACTIVE, sets=c.sets(**{"祭坛-本岸左": OPEN}))]
    shore[-1]["paired"] = shore[-2]["at"]
    harder = "电池" in c.by
    c.title = BARRIER
    shore += [c.way(BRIDGE, "扫描门-对岸", 8, back(10), message=ACTIVE, sets=c.sets(**{"祭坛-本岸右": OPEN, "卷帘桥": OPEN}),
                    around=around(("A4密钥后近战怪物（左）2人", BLADE, WRETCH), ("A4密钥后近战怪物（右）2人", BLADE, WRETCH)))]
    if harder:  # the battery goes across, and opens the door in the middle of the other side
        # The door rises as soon as it has a state (RaidHopeDoor), so a closed one is a new one
        for name, state in (("对岸中间门", courses.GONE), ("对岸中间门", None), ("电池底座1", None), ("电池底座2", None), ("电池罩子", None), ("移动模型", None)):  # the last one: its socket
            shore[0]["sets"] += c.sets(**{name: state})
        for altar in shore[-3:-1]:
            altar["burns"] = True
        over = shore.pop()
        shore += [c.fetch(menace.CELL, "电池", back(10), message=ACTIVE, burns=True, sets=[*over["sets"], *c.sets(**{"电池罩子": courses.GONE})]),
                  c.way(menace.INSERT, "充能装置", 5, back(10), brings=True, burns=True, around=over["around"])]
    c.title = CAPTURE
    side = "对岸-祭坛魔眼"
    outpost = [
        c.fight(REMAINING, ("B1对岸门前怪", DREG, DREG, DREG), ("B1狙击怪（左）", SNIPER, SNIPER), ("B1狙击怪（右）", SNIPER, SNIPER),
                        ("B2对岸冲脸怪（左）低压", DREG, DREG, DREG),
                ("B2对岸冲脸怪（右）低压", DREG, DREG, DREG), back=there, loses=True,
                sets=c.sets(**{"祭坛-对岸左": CLOSED, "祭坛-对岸右": CLOSED, "Raid门（新）": None, **(
                    {"对岸中间门": OPEN, "移动模型": courses.GONE} if harder else {})})),
        c.fight(SERVITORS, side + "（左）", side + "（右）", ("B3祭坛初始怪物（左侧）", VANDAL, VANDAL, STRONG),
                        ("B3祭坛初始怪物（右侧）", VANDAL, VANDAL, STRONG), back=there),
        c.way(CONSOLE, "祭坛5复活点 (特殊)", 5, back(13), around=around(("B3针对祭坛怪物（左侧）低压", SHANK, SHANK), ("B3祭坛初始怪物（左侧）Elite", WELDER))),
        c.way(CONSOLE, "祭坛4复活点 (特殊)", 5, back(13), around=around(("B3针对祭坛怪物（右侧）低压", SHANK, SHANK), ("B3祭坛初始怪物（右侧）Elite", WELDER)),
              message=ACTIVE, sets=c.sets(**{"祭坛-对岸左": OPEN}))]
    outpost[-1]["paired"] = outpost[-2]["at"]
    # Heavy Shanks: one large and two champions in the last fight (https://www.youtube.com/watch?v=R-v2oYW-b1I&t=744s). In the harder form these come in the
    # second round (MoVkISMbXNk, 8:43 to 9:25) and nobody has to beat them there; at the end there are two large ones, and champions (KHZuWgxXDvw, 18:06).
    # Which of them stands where is ours
    last = [("B2中间精英2人Head", GREAT), ("B4-1-结束前卡点大怪（左）", DRONES), ("B4-1-结束前卡点勇士（右）", DRONES)]
    c.title = BREAKER
    rounds = []
    for index, core in enumerate(("能量核心01", "能量核心02", "能量核心03")):
        # A fresh key and crossing for each circuit breaker (#360). Bring the team back before raising the bridge.
        rounds.extend([{**shore[0], **({"take": here} if index else {})}, *shore[1:]])
        rounds.append(outpost[0])
        if index == 2:
            rounds.extend(outpost[1:])
        both = [core, core.replace("0", "")] if harder else [core]  # two in each round, one in the middle and one beside it
        rounds.append(c.smash(DESTROY, OFFICER, CRYSTAL, *both, back=there, **({"shuts": [c.keys[name] for name in DOORS]} if harder else {}),
                              **({"message": ACTIVE, "sets": c.sets(**{"祭坛-对岸右": OPEN})} if index == 2 else {}),
                              around=around("火箭筒队长（左）", "火箭筒队长（右）", ("B2中间精英2人", OFFICER, OFFICER), *(last if harder and index == 1 else ()),
                                            ("B2斜坡怪物（左侧）低压", VANDAL, VANDAL), ("B2斜坡怪物（右侧）低压", VANDAL, VANDAL))))
    c.title = BREAKOUT
    if harder:
        last = [("B4-1-结束前卡点大怪（左）", GREAT), ("B4-1-结束前卡点大怪（右）", GREAT), ("B2中间精英2人", DRONES), ("B4-1-结束前卡点怪（左）", DRONES)]
    end = [c.fight(FINAL, ("B4-1-结束前卡点怪（左）", STRONG, STRONG, SHANK), ("B4-1-结束前卡点怪（右）", STRONG, STRONG, SHANK), *last, back=there)]
    c.title = CAPTURE
    return [*guard, *rounds, *end, c.way(DEEPER, "LV1普通宝箱", 9, back(13), sets=c.sets(**{"Raid门（新）": OPEN}))]
