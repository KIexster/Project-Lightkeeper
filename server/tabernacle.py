"""The last part of the raid "Gauntlet: Onslaught", "Issakis's Tabernacle" (dungeon 200301): Issakis, a Walker, and two rooms from where one sees
what he is about to do. Read off a video like fulminator.py (docs/missions.md). Six players shared the tasks there; here one does all of them."""
import math

import combat
import courses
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
SPOT = 0.05  # so much of it is the hit on his weak spot
SPOTS = "LF", "LM", "LB", "RF", "RM", "RB", "LC", "RC", "TOP", "LT", "RT"  # MonsterWeakSpotData: those of his legs and his body
POSITIONS = dict(zip(SPOTS, ("left front leg", "left middle leg", "left rear leg", "right front leg", "right middle leg",
                             "right rear leg", "left side", "right side", "top", "upper left", "upper right")))
NODE = "issakisIntel"


def intel(session, target):
    """Relay the control room reading to everyone: the guests have each line of the host (Crew.set). Keep the clue through the return trip."""
    if target:
        strikes.objective(session, NODE, "Issakis", f"Locate the weak spot on the {POSITIONS[target]} ({target}).", 0, 1, False)
    else:
        session.set_attr(session.avatar_id, ["Task_taskUIControlNodes", NODE], None)


CORE = "neck"  # his energy core
CRYSTAL = "s4389"  # BaseModel: that of the crystals of the raid


# Ground waves in the two core phases (#360). Timing, damage and height above the checkpoint are ours.
EVERY, WARNING, DAMAGE = 12.0, 1.25, 150.0
JUMP = "Arc wave! Jump now!"


WINDOW, CLOCK = 120.0, "issakisCore"  # seconds per damage phase, local timing for solo play


def clear_clock(session):
    """Only once: he dies, and then the next step begins. The client reports an error for a line that is not there."""
    if session.acts.issakis_clock:
        session.acts.issakis_clock = False
        session.set_attr(session.avatar_id, ["Task_taskUIControlNodes", CLOCK], None)


def waves(acts, boss):
    """While the core is exposed, warn the team before each ground hit. A jump or high ground avoids it."""
    session, step = acts.session, acts.step

    def fighting():
        return (session.acts is acts and acts.step is step and session.fight[:1] == [boss]
                and session.monsters.get(boss, 0) > 0 and acts.left != boss)

    def warn():
        if fighting():
            session.show_fight(JUMP)
            session.later(WARNING, session.step, hit)

    def hit():
        if fighting():
            sweep(session, step["back"][0][1] + step["wave"])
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
    def __init__(self, acts, prefab, spot, yaw, wave):
        self.acts, self.session, self.prefab, self.spot, self.yaw, self.wave = acts, acts.session, prefab, spot, yaw, wave
        self.told, self.texts = None, 0  # the node of the line on the left of the screen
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

    def tell(self, text):
        """For all of them: the guests have each line of the host (Crew.set)."""
        if self.told:  # the client reports an error for a line that is not there
            self.session.set_attr(self.session.avatar_id, ["Task_taskUIControlNodes", self.told], None)
        self.told = None
        if text:
            self.texts += 1  # the client does not show another text in the same node
            self.told = f"{TOLD}{self.texts}"
            strikes.objective(self.session, self.told, "Issakis", text, 0, 1, False)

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
        self.tell(JUMP)
        self.later(WARNING, self.hit)

    def hit(self):
        self.tell(None)
        sweep(self.session, self.acts.step["back"][0][1] + self.wave)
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

    def around(*groups):
        return [enemy for group in groups for enemy in c.group(*(group if isinstance(group, tuple) else (group,)))]
    issakis, arena = "至高监狱长", c.back("开局之后的阶段复活点")

    def turn(number, side, room, brigand, boss):
        """One of the two rounds. side: the portal, room: where it leads"""
        top, high = (1.0, 2.0) if number == 1 else (HALF, 5.0)  # high: how high his waves go
        there, wave = c.back(f"{room}房间特殊复活区域"), "一二"[number - 1]
        c.title = OPENING
        crowd = [("M1_初始中场_第一轮左边1", DREG, DREG), ("M1_初始中场_第一轮右边1", DREG, DREG), ("M1_初始中场_第一轮左边2", VANDAL, VANDAL),
                 ("M1_初始中场_第一轮右边2", VANDAL, VANDAL)] if number == 1 else [
                 ("M1_初始中场_第二轮左精英", WELDER), ("M1_初始中场_第二轮右精英", WELDER), ("M3_左dreg", DREG, DREG), ("M3_右dreg", DREG, DREG)]
        steps = [c.fight(ALIVE, *crowd, ("M2_左勇士", STRONG), ("M2_右勇士", STRONG), back=arena)]
        c.title = RIOT
        for at, beside in enumerate("左右"):
            stage = c.by[issakis]["PrefabID"], c.spot(f"BOSS脚底辐特效-{beside}边"), 1.5708 - at * 3.1416, high
            steps += [
                c.fight(CANNONS, f"{beside}侧-火箭筒队长{number}", (f"M4_{beside}队长小弟1-第{wave}轮", VANDAL, SHANK), (f"M4_{beside}队长魔眼{number}", SERVITOR),
                        back=arena, stage=stage),
                c.smash(ALIVE, STRONG, CRYSTAL, f"核心-{beside}1", f"核心-{beside}2", back=arena, stage=stage, around=around(
                    (f"M4_{beside}填充小怪", SHANK, SHANK), (f"M4_{beside}sniper1", SNIPER), *([(f"M5_跳跃期间出怪{number}", BLADE)] if at else [])))]
        c.title = INFILTRATE
        steps += [
            c.fight(BRIGAND, brigand, ("M6_左守卫小弟", STRONG, STRONG) if number == 1 else ("M6_右守卫小弟", STRONG, STRONG), ("M6_左地面手枪", VANDAL, VANDAL),
                    ("M6_右地面手枪", VANDAL, VANDAL), back=arena),
            c.way(BRIGAND, side, 5, "开局之后的阶段复活点")]
        c.title = INTEL
        steps += [
            c.fight(OVERSEERS, *(f"上场{room}房间监视眼0{n}" for n in (1, 2)), take=there, back=there),
            c.fight(MINIONS, boss, (f"{room}房间常驻怪-左", VANDAL, VANDAL), (f"{room}房间常驻怪-右", VANDAL, VANDAL), back=there)]
        c.crossing(steps, 6, side, "左-传送台特效" if number == 1 else "右-传送台特效", radius=5)
        monitor = "Raid显示屏-左边" if number == 1 else "Raid显示屏-右边"
        steps[-1].update(intel=SPOTS, sets=c.sets(**{monitor: courses.THERE}))
        c.title = DISCERN
        steps += [c.fight(WEAK, issakis, take=arena, back=arena, starts=top, until=top - SPOT, weak=SPOTS, issakis=number,
                          sets=c.sets(**{monitor: courses.GONE}))]
        c.title = TABERNACLE
        return [*steps, c.fight(FOCUS, issakis, back=arena, starts=top - SPOT, core=CORE, issakis=number, wave=high,
                                message="gt01310", **({"until": HALF} if number == 1 else {}))]
    return [
        c.way(ALIVE, "开局之后的阶段复活点", 14, "初始复活点"),
        *turn(1, "外场传送台-左", "A", "进化劫掠者_1", "O.W.E.L. 惩教副长_1"), *turn(2, "外场传送台-右", "B", "进化劫掠者_2", "O.W.E.L. 惩教副长_2")]
