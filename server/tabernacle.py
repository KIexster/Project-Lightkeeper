"""The last part of the raid "Gauntlet: Onslaught", "Issakis's Tabernacle" (dungeon 200301): Issakis, a Walker, and two rooms from where one sees
what he is about to do. Read off a video like fulminator.py (docs/missions.md). Six players shared the tasks there; here one does all of them."""
import asyncio
import math

import combat
import courses
import missions
import strikes

# Texts by their number, as in rescue.py
OPENING, RIOT, INFILTRATE, INTEL, DISCERN, TABERNACLE = "1142505571", "2808974878", "848305048", "2579764925", "2099092910", "211062060"  # the titles
ALIVE, CANNONS, BRIGAND, OVERSEERS, MINIONS, WEAK, FOCUS = (
    "355322411", "3739907040", "2780094495", "397926213", "2822460979", "4122621820", "2870226834")
DREG, SHANK, SNIPER, VANDAL, STRONG, WELDER, SERVITOR, BLADE = (
    "Common_Fallen_Dreg_Pistol_Normal", "Common_Fallen_Shank_Pistol_Normal", "Common_Fallen_Shank_Sniper_Normal", "Common_Fallen_Vandal_Rifle_Normal",
    "Common_Fallen_Vandal_Rifle_Elite", "Common_Fallen_Captain_MoltenWelder_Elite", "Common_Fallen_Servitor_Default_Elite",
    "Common_Fallen_Captain_Blade_Elite")
HALF = 0.44  # so much of the bar of Issakis was left after his first weakness
SPOT = 0.05  # so much of it are the hits on his weak spots
# The screen of each control room is a picture of him from the front, and draws only the half that is on its side: {spot: its number in `partStates` of the
# RaidHopeScreen}. Found by trying all numbers in the game (docs/raids.md)
SCREENS = {"A": ("Raid显示屏-左边", {"RC": 1, "RT": 2, "RF": 5, "RM": 6, "RB": 7, "TOP": 11}),
           "B": ("Raid显示屏-右边", {"LT": 3, "LC": 4, "LF": 8, "LM": 9, "LB": 10, "TOP": 11})}
SHOWN = 1  # what its part is set to (UConst.Raid3BossWeakStateEnum)
HALL, READ, READS = "Go through the hall to the other control room.", "Remember what the screen shows.", 4.0  # ours
SPOTS = "LF", "LM", "LB", "RF", "RM", "RB", "LC", "RC", "TOP", "LT", "RT"  # MonsterWeakSpotData: those of his legs and his body
POSITIONS = dict(zip(SPOTS, ("right front leg", "right middle leg", "right rear leg", "left front leg", "left middle leg", "left rear leg",
                             "right arm", "left arm", "back", "tail on the right", "tail on the left")))  # as one sees him from the front: the keys are from his side
NODE = "issakisIntel"


def reading(spots):
    """What is told when a screen is free. Ours, in place of the ping of the live game"""
    first, *second = [POSITIONS[spot] for spot in spots]
    return f"Seen from the front: {first} and {second[0]}." if second else f"Seen from the front: {first}. Go through the hall to the other screen."


def targets(spots):
    """What is told in the arena."""
    spots = [POSITIONS[spot] for spot in spots]
    return f"Hit both weak spots: {spots[0]} and {spots[1]}." if spots[1:] else f"Hit the weak spot: {spots[0]}."


class Line:
    """A line on the left of the screen whose text changes. For the whole team: the guests have each line of the host (Crew.set)."""
    def __init__(self, session, name, title="Issakis"):
        self.session, self.name, self.title, self.node, self.texts = session, name, title, None, 0

    def tell(self, text):
        if self.node:  # the client reports an error for a line that is not there
            self.session.set_attr(self.session.avatar_id, ["Task_taskUIControlNodes", self.node], None)
        self.node = None
        if text:
            self.texts += 1  # the client does not show another text in the same node
            self.node = f"{self.name}{self.texts}"
            strikes.objective(self.session, self.node, self.title, text, 0, 1, False)


# The harder form (200303): the Overseers cannot be hurt, but by who has taken a blue orb. The names are those of the client's BuffInfo, the seconds from
# two videos (docs/raids.md): 10 to 15 for the orb, a minute until he can take another orb or a Scorch Cannon
SHIELD, OSMOSIS, TIRED, EYE = 2649, 2650, 2654, "GH1_WeekOne_Fallen_SpiderEye_Default_Normal"
LASTS, TIRES, TAKE = 15.0, 60.0, 41  # InteractData: "Take"
ORB = "Take the blue orb: only its holder can hurt the Overseers."  # ours


class Orbs:
    """The blue orbs, who has one and who has had one, and the Overseers that are protected from everybody else."""
    def __init__(self, acts):
        self.acts, self.session = acts, acts.session
        self.places, self.there = [], {}  # of the step: (key of the button, key of the light, place); button -> (its light, its place in the list)
        self.holds_it, self.tired = {}, {}  # players -> the timer that ends it
        self.eyes, self.line = [], Line(self.session, "issakisOrbs")

    def lay(self, places):
        """A step begins."""
        if places != self.places:
            self.clear()
            self.places = places
            for number in range(len(places)):
                self.put(number)
        self.eyes = [eid for eid in self.session.fight if (enemy := self.session.enemies.find(eid)) and enemy.prefab_id == EYE]
        for eid in self.eyes:
            self.session.leviathan.buff(eid, SHIELD)
        self.line.tell(ORB if self.eyes else None)
        if self.eyes:
            self.session.later(1.0, self.session.step, self.watch)

    def watch(self):
        """The line goes with the last of them."""
        if any(self.session.monsters.get(eid, 0) > 0 for eid in self.eyes):
            self.session.later(1.0, self.session.step, self.watch)
        else:
            self.line.tell(None)

    def put(self, number):
        """One of the orbs is there."""
        script, (button, light, spot) = missions.script(self.session.dungeon), self.places[number]
        eid = self.session.create_in_space("InteractEntity", {
            **missions.ids(script, button), "charid": script[button]["Property"]["charid"], "Interact_enable": 1, **strikes.usable(TAKE, 0, None)}, spot)
        self.there[eid] = self.session.create_in_space("SceneEffect", {
            **missions.ids(script, light), "sceneEffectIDStr": script[light]["Property"]["sceneEffectIDStr"]}, spot), number

    def again(self, places, number):
        """One that was taken comes back, if the team is still where it was."""
        if self.acts.orbs is self and places is self.places and number not in [one for _, one in self.there.values()]:
            self.put(number)

    def remove(self, eid):
        for one in (eid, self.there.pop(eid)[0]):
            if one in self.session.guids:
                self.session.remove_entity(one)

    def clear(self):
        for eid in list(self.there):
            self.remove(eid)

    def full(self, who):
        """Whether he can take neither an orb nor a Scorch Cannon."""
        return who in self.holds_it or who in self.tired

    def use(self, eid, who):
        if eid not in self.there or self.full(who) or who.combat.dead or self.acts.busy(who):
            return
        number = self.there[eid][1]
        self.remove(eid)
        who.leviathan.buff(who.avatar_id, OSMOSIS, seconds=LASTS)
        loop = asyncio.get_running_loop()
        self.holds_it[who] = loop.call_later(LASTS, self.spend, who)
        loop.call_later(LASTS, self.again, self.places, number)

    def spend(self, who, tires=True):
        """It is over: now he is full of ether."""
        if timer := self.holds_it.pop(who, None):
            timer.cancel()
            who.leviathan.buff(who.avatar_id, OSMOSIS, 0)
            if tires:
                self.tire(who)

    def tire(self, who):
        """For a minute. Not for one who is alone: in the live game others take the next one."""
        if len(self.session.crew.members()) > 1 and who not in self.tired and who in self.session.crew.members():
            who.leviathan.buff(who.avatar_id, TIRED, seconds=TIRES)
            self.tired[who] = asyncio.get_running_loop().call_later(TIRES, self.rest, who)

    def rest(self, who):
        if timer := self.tired.pop(who, None):
            timer.cancel()
            who.leviathan.buff(who.avatar_id, TIRED, 0)

    def holds(self, monster, who):
        """Whether this hit does nothing. A bot helps whoever has the orb."""
        return monster in self.eyes and who not in self.holds_it and (who in self.session.crew.members() or not self.holds_it)

    def dead(self, who):
        """He is dead, or he leaves: then he takes no sign home."""
        self.spend(who, who.combat.dead)
        if not who.combat.dead:
            self.rest(who)

    def leave(self):
        self.clear()
        self.line.tell(None)
        for who in list(self.holds_it):
            self.holds_it.pop(who).cancel()
            who.leviathan.buff(who.avatar_id, OSMOSIS, 0)
        for who in list(self.tired):
            self.rest(who)


CORE = "neck"  # his energy core
CRYSTAL = "s4389"  # BaseModel: that of the crystals of the raid


# Ground waves in the two core phases (#360). Timing, damage and height above the checkpoint are ours.
EVERY, WARNING, DAMAGE = 12.0, 1.25, 150.0
JUMP = "Arc wave! Jump now!"
AHEAD = 0.8  # seconds from that line to the wave: a jump is in the air from 0.1 to 1.05 seconds after the button, so he has up to 0.65 to react
# The harder form: three in a row, and tall ones from the first round on (docs/raids.md). The seconds between them are ours: a jump takes one
ROW, NEXT, TALL = 3, 1.5, 5.0


def announce(number, row, seconds, tell, later, hit):
    """First that a wave comes, then when to jump, then the wave."""
    which = "Arc wave" if row == 1 else f"Arc wave {number} of {row}"

    def jump():
        tell(which + "! Jump now!")
        later(AHEAD, lambda: hit(number))

    tell(which + " is coming.")
    later(seconds - AHEAD, jump)


WINDOW, CLOCK = 120.0, "issakisCore"  # seconds per damage phase, local timing for solo play


def clear_clock(session):
    """Only once: he dies, and then the next step begins. The client reports an error for a line that is not there."""
    if session.acts.issakis_clock:
        session.acts.issakis_clock = False
        session.set_attr(session.avatar_id, ["Task_taskUIControlNodes", CLOCK], None)


def waves(acts, boss):
    """While the core is exposed, warn the team before each ground hit. A jump or high ground avoids it."""
    session, step = acts.session, acts.step
    row = step.get("row", 1)

    def fighting():
        return (session.acts is acts and acts.step is step and session.fight[:1] == [boss]
                and session.monsters.get(boss, 0) > 0 and acts.left != boss)

    def warn():
        if fighting():
            announce(1, row, WARNING, tell, later, hit)

    def tell(text):
        if fighting():
            session.show_fight(text)

    def later(seconds, what):
        session.later(seconds, session.step, lambda: fighting() and what())

    def hit(number):
        if fighting():
            sweep(session, step["back"][0][1] + step["wave"])
            if number < row:
                announce(number + 1, row, NEXT, tell, later, hit)
                return
            session.show_fight(step["fight"])
            session.later(EVERY - WARNING, session.step, warn)

    def close():
        if not fighting():
            return
        acts.left = boss
        session.strikes.protect(session.enemies.find(boss), True)
        if "until" in step:
            # Carry any health above the usual transition into both steps of the second phase.
            acts.issakis_extra = max(0.0, session.monsters[boss] / session.full[boss] - step["until"])
            session.held()
        else:
            clear_clock(session)
            session.crew.wipe()
            session.strikes.lost()

    text = "Damage the core before it closes." if "until" in step else "Defeat Issakis before the core closes."
    strikes.objective(session, CLOCK, "Issakis", text, 0, 1, False, seconds=WINDOW)
    acts.issakis_clock = True
    session.later(WINDOW, session.step, close)
    session.later(EVERY - WARNING, session.step, warn)


LANDS, CLOSE, TOLD = 4.0, 8.0, "issakisWave"  # seconds until he lands, and metres around him where nobody survives that (the platform). Ours
LOOKS_OUT = "Issakis is about to land there. Get off the platform!"


class Stage:
    """Issakis stands on a platform at the side until his circuit breakers there are broken, and sends his waves from there. Nothing hurts him meanwhile, but he shoots.
    From a video (docs/raids.md); when he lands and how often a wave comes is ours."""
    def __init__(self, acts, prefab, spot, yaw, wave, row=1):
        self.acts, self.session, self.prefab, self.spot, self.yaw, self.wave, self.row = acts, acts.session, prefab, spot, yaw, wave, row
        self.tell = Line(self.session, TOLD).tell
        self.boss, self.turn = None, 0  # turn: how many steps have had him there, or how often they began

    def goes_on(self):
        """To be called when a step with him begins, also once more: the timers belong to it."""
        self.turn += 1
        self.tell(None)
        if self.boss:
            self.later(EVERY - WARNING, self.warn)
        else:
            self.tell(LOOKS_OUT)
            self.later(LANDS, self.land)

    def later(self, seconds, what):
        turn = self.turn
        self.session.later(seconds, self.session.step, lambda: self.session.acts is self.acts and self.acts.stage is self and self.turn == turn and what())

    def land(self):
        self.tell(None)
        session, before = self.session, set(self.session.helpers)
        for player in session.crew.standing():
            if player.position and math.dist(player.position[::2], self.spot[::2]) < CLOSE:
                player.combat.fall(*self.acts.step["back"])
        session.reinforce([(self.prefab, self.spot, self.yaw)])
        for self.boss in set(session.helpers) - before:
            session.helpers.remove(self.boss)  # he stays for the next step
            enemy = session.enemies.find(self.boss)
            enemy.stands = True
            session.set_map(self.boss, "protectedParts", dict.fromkeys(("all", "body", *combat.weak_spots(self.prefab)), 1))  # not `immune`: he shoots
        self.later(EVERY - WARNING, self.warn)

    def warn(self):
        announce(1, self.row, WARNING, self.tell, self.later, self.hit)

    def hit(self, number):
        sweep(self.session, self.acts.step["back"][0][1] + self.wave)
        if number < self.row:
            announce(number + 1, self.row, NEXT, self.tell, self.later, self.hit)
            return
        self.tell(None)
        self.later(EVERY - WARNING, self.warn)

    def leave(self):
        self.tell(None)
        if self.boss in self.session.guids:
            self.session.remove_entity(self.boss)
        self.boss = None


def sweep(session, high):
    """A wave hits everybody who stands lower than that."""
    for player in session.crew.standing():
        if player.landed and player.position and player.position[1] < high:
            player.combat.wound(None, DAMAGE, None)


def story(dungeon):
    """For missions.plan."""
    c = courses.Script(dungeon, OPENING)
    if not c.things:
        return []
    c.called({f"上场{room}房间监视眼0{n}": f"{room}房间监视之眼{n}" for room in "AB" for n in (1, 2)})  # in the harder form, 200303

    def around(*groups):
        return [enemy for group in groups for enemy in c.group(*(group if isinstance(group, tuple) else (group,)))]
    harder = "中场挑战交互物左" in c.by
    here = [(c.keys[f"中场挑战交互物{side}"], c.keys[f"挑战交互物特效{side}"], c.spot(f"中场挑战交互物{side}")) for side in "左右"] if harder else []

    def orbs(room=None):
        """They lie where the level script has them. In a control room there is one, too, which is ours: there the whole team comes at once, and who is alone has to
        go through both."""
        if not harder:
            return {}
        if room is None:
            return {"orbs": here}
        (x, y, z), yaw = c.back(f"{room}房间特殊复活区域")
        return {"orbs": [(*here["AB".index(room)][:2], (x + 2 * math.sin(yaw), y + 1, z + 2 * math.cos(yaw)))]}

    def eyes(*names):
        return names if harder else ()
    issakis, arena = "至高监狱长", c.back("开局之后的阶段复活点")
    middle = (issakis, "BOSS脚底辐特效-中间"),  # where the level script has him himself is behind a wall: he jumps out from there

    def turn(number, side, *rooms):
        """One of the two rounds. side: the portal through which they go, rooms: first the one where it leads, then the other. In each a screen shows one
        weak spot, and both have to be hit. In the live game two players go in at the same time, and a long hall joins the rooms: who is alone takes it."""
        top, high = (1.0, 2.0) if number == 1 else (HALF, TALL)  # high: how high his waves go
        if harder:
            high = TALL
        row = ROW if harder else 1
        wave = "一二"[number - 1]
        c.title = OPENING
        crowd = [("M1_初始中场_第一轮左边1", DREG, DREG), ("M1_初始中场_第一轮右边1", DREG, DREG), ("M1_初始中场_第一轮左边2", VANDAL, VANDAL),
                 ("M1_初始中场_第一轮右边2", VANDAL, VANDAL)] if number == 1 else [
                 ("M1_初始中场_第二轮左精英", WELDER), ("M1_初始中场_第二轮右精英", WELDER), ("M3_左dreg", DREG, DREG), ("M3_右dreg", DREG, DREG)]
        steps = [c.fight(ALIVE, *crowd, ("M2_左勇士", STRONG), ("M2_右勇士", STRONG), back=arena)]
        if harder and number == 1:
            steps[0]["sets"] = c.sets(**{f"挑战Buff台子{side}": None for side in "左右"})
        c.title = RIOT
        for at, beside in enumerate("左右"):
            stage = c.by[issakis]["PrefabID"], c.spot(f"BOSS脚底辐特效-{beside}边"), 1.5708 - at * 3.1416, high, row
            steps += [
                c.fight(CANNONS, f"{beside}侧-火箭筒队长{number}", (f"M4_{beside}队长小弟1-第{wave}轮", VANDAL, SHANK), (f"M4_{beside}队长魔眼{number}", SERVITOR),
                        *eyes(f"{beside}跳监视之眼1", f"{beside}跳监视之眼2"), back=arena, stage=stage, **orbs()),
                c.smash(ALIVE, STRONG, CRYSTAL, f"核心-{beside}1", f"核心-{beside}2", back=arena, stage=stage, around=around(
                    (f"M4_{beside}填充小怪", SHANK, SHANK), (f"M4_{beside}sniper1", SNIPER), *([(f"M5_跳跃期间出怪{number}", BLADE)] if at else [])), **orbs())]
        c.title = INFILTRATE
        steps += [
            c.fight(BRIGAND, "进化劫掠者_1", "进化劫掠者_2", ("M6_左守卫小弟", STRONG), ("M6_右守卫小弟", STRONG), ("M6_左地面手枪", VANDAL, VANDAL),
                    ("M6_右地面手枪", VANDAL, VANDAL), *eyes(*[f"中场监视之眼{n}" for n in ((1, 4) if number == 1 else (2, 3, 5))]), back=arena, **orbs()),
            c.way(BRIGAND, side, 5, "开局之后的阶段复活点", **orbs())]
        c.title = INTEL
        for room in rooms:
            there = c.back(f"{room}房间特殊复活区域")
            steps += [
                c.fight(OVERSEERS, *(f"上场{room}房间监视眼0{n}" for n in (1, 2)), back=there, **orbs(room),
                        **({"take": there} if room == rooms[0] else {})),
                c.fight(MINIONS, f"O.W.E.L. 惩教副长_{'AB'.index(room) + 1}", (f"{room}房间常驻怪-左", VANDAL, VANDAL), (f"{room}房间常驻怪-右", VANDAL, VANDAL),
                        back=there)]
            screen, parts = SCREENS[room]
            reads = {"intel": (room, c.keys[screen], parts), "sets": c.sets(**{screen: courses.THERE}), "back": there}
            steps += [
                c.way(HALL, f"{rooms[1]}房间特殊复活区域", 14, **reads) if room == rooms[0] else
                c.stay(READ, f"{room}房间特殊复活区域", READS, **reads)]
        c.crossing(steps, 6, side, "左-传送台特效" if number == 1 else "右-传送台特效", radius=5)
        c.title = DISCERN
        steps += [c.fight(WEAK, middle, take=arena, back=arena, starts=top, until=top - SPOT, weak=SPOTS, issakis=number,
                          sets=c.sets(**{screen: courses.GONE for screen, _ in SCREENS.values()}))]
        c.title = TABERNACLE
        return [*steps, c.fight(FOCUS, middle, back=arena, starts=top - SPOT, core=CORE, issakis=number, wave=high, row=row,
                                message="gt01310", **({"until": HALF} if number == 1 else {}))]
    return [
        c.way(ALIVE, "开局之后的阶段复活点", 14, "初始复活点"),
        *turn(1, "外场传送台-左", "A", "B"), *turn(2, "外场传送台-右", "B", "A")]
