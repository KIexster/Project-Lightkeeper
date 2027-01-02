"""Robots play whole missions, strikes and raids against the real server code, to find faults before a player does. No game and no network: the players
are sessions of the gate that have logged in, the ticker is the real one, and waiting costs no time because the clock is simulated. Nothing is saved.

    python -I tools/robots.py                       a minute, always the same courses and accidents (seed 1)
    python -I tools/robots.py --seed 7 --part 0/4   a quarter of all courses: start four of them at the same time
    python -I tools/robots.py --only 1300301,45001  these alone. --calm: without accidents. --tail: the last words of the log at each fault

A robot goes where the step wants it, shoots at what is there, uses things, sees the films to their end, dies now and then and gets up again. With more
than one of them, somebody comes late, leaves by the door, or loses the connection and mostly comes back. What it finds: errors in the server's code,
with the place, and steps in which nothing went on for a while (`--steps`; that is often only something that a robot cannot do, so it is a hint and no
fault). The exit code is 1 if there were errors."""
import argparse
import asyncio
import collections
import os
import random
import re
import subprocess
import sys
import time
import traceback
import types

options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
options.add_argument("--tables", help="another folder with the tables of your copy")
options.add_argument("--seconds", type=float, default=55)
options.add_argument("--seed", type=int, default=1)
options.add_argument("--part", default="0/1")
options.add_argument("--only", default="")
options.add_argument("--players", type=int, help="1 to 6, else 1 to 3 in turn")
options.add_argument("--calm", action="store_true")
options.add_argument("--steps", action="store_true")
options.add_argument("--tail", action="store_true")
wanted = options.parse_args()
if sys.flags.hash_randomization:  # so that the same seed is the same run
    sys.exit(subprocess.run([sys.executable, "-s", "-P", __file__, *sys.argv[1:]], env={**os.environ, "PYTHONHASHSEED": "0"}).returncode)
os.environ["DRGATE_OSIRIS"] = "1"  # he is one of them, too
sys.argv[1:] = [wanted.tables] if wanted.tables else []  # simfight reads it, too
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
from simfight import clock  # noqa: E402
import abilities  # noqa: E402
import combat  # noqa: E402
import crota  # noqa: E402
import gate  # noqa: E402
import kits  # noqa: E402
import missions  # noqa: E402
import prologue  # noqa: E402
import simulation  # noqa: E402
import remnants  # noqa: E402
import overload  # noqa: E402
import rewards  # noqa: E402
import strikes  # noqa: E402

BEGUN = time.time() // 86400 * 86400 - clock[0]  # every run of a day is the same
simfight.Time.time = lambda self: BEGUN + clock[0]  # the two clocks go together
simulation.time = simfight.Time()  # it came after simfight
remnants.time = simfight.Time()  # it came after simfight
overload.time = simfight.Time()  # it came after simfight
FIRST = 7_000_000_000  # the characters, as in simplayers.py
ROLES = sorted({*kits.KITS, "h113", "h311"})
WEAPONS = sorted(combat.table("WeaponData"))
HITS, SPELL, PLACE = 16, 11, 22  # USkillLiteContextKey
SPELLS = sorted({spell for name in os.listdir(simfight.SERVER) if name.startswith(("kits", "cn_", "osiris"))  # those that our code knows by number
                 for spell in map(int, re.findall(r"(?<![\w.])(\d{3,4})(?![\w.])", open(os.path.join(simfight.SERVER, name), encoding="utf-8").read()))})
HEARD = {"OnTeleportIn": "loads", "Dungeon.Succeed": "won", "Dungeon.Failed": "lost", "OnKickout": "won"}  # the first mission ends with a new login
PVP = 5, 9, 10, 11  # DungeonData.dungeonType of the maps for player fights
STANDS, GIVES_UP, ENDS = 90.0, 400.0, 2400.0  # seconds in one step until it is skipped, without steps until we stop, and of a course at most


class Loop(asyncio.SelectorEventLoop):
    """Waiting costs no time: the clock goes on to what is next."""
    def __init__(self):
        super().__init__()
        select = self._selector.select

        def jump(timeout=None):
            if timeout:
                clock[0] += min(timeout, 1.0)
            return select(0)
        self._selector.select = jump

    def time(self):
        return clock[0]


class Faults:
    """Which errors there were, how often, and where."""
    def __init__(self):
        self.found, self.where, self.now = collections.Counter(), {}, ""
        self.words = collections.deque(maxlen=14)

    def log(self, text):
        """The server's log. What it catches itself is in there as well."""
        if "Traceback" in text:
            self.note(text)
        self.words.append(text[:170])

    def note(self, text):
        places = re.findall(r'File ".*?([\w.]+)", line (\d+), in (\S+)', text)
        # the ids differ every time
        last = re.sub(r"b'[^']+'|'o\d+_\d+'", "an id", text.strip().split("\n")[-1])[:160]
        fault = last, " < ".join(f"{file}:{line} {name}" for file, line, name in places[-4:][::-1])
        if fault not in self.found and wanted.tail:
            print("----", *fault, *self.words, sep="\n  ")
        self.found[fault] += 1
        self.where.setdefault(fault, self.now)

    def guarded(self, what, *args):
        try:
            return what(*args)
        except Exception:
            self.note(traceback.format_exc())


faults = Faults()
gate.LOGF = faults.log
robots = {}  # number -> Robot


class Session(gate.GateSession):
    """One whose client is a robot. The server makes a new one of the same kind when a host leaves (Crew.step_out)."""
    @property
    def robot(self):
        return robots.get(self.prefix[5])

    def send(self, *args, **kwargs):
        pass

    send_raw = flush = send

    def heard(self, name, value):
        """What the client acts on by itself."""
        robot = self.robot
        if not robot or self.crew.empty or self.over:
            return
        if name == "loads":
            robot.loads = clock[0] + robot.dice.uniform(0.5, 6)
        elif name == "film" and value:
            robot.film = clock[0] + robot.dice.uniform(0.5, 20), value
        elif name in ("won", "lost"):
            robot.result = name

    def entity_call(self, name, *args, **kwargs):
        super().entity_call(name, *args, **kwargs)
        if name in HEARD:
            self.heard(HEARD[name], None)

    def set_attr(self, eid, path, value, *args, **kwargs):
        super().set_attr(eid, path, value, *args, **kwargs)
        if path[-1] == "movieID":
            self.heard("film", value)


gate.GateSession = Session


class Robot:
    """One player and his client."""
    def __init__(self, udp, number, dice):
        self.udp, self.number, self.dice = udp, number, dice
        self.sent, self.flying = 100, []  # the numbers of what he does; his spells that have not landed yet
        self.result, self.away = None, None  # away: until when he has no connection
        robots[number] = self
        self.join()

    def join(self):
        """He logs in, for the first time or again."""
        self.key = object()
        self.udp.sessions[self.key] = session = Session(self.udp, ("127.0.0.1", 1000 + self.number), bytes([127, 0, 0, 1, 0, self.number]))
        session.entity_id, self.film, self.loads, self.away = b"A" * 11 + bytes([64 + self.number]), None, clock[0] + 0.3, None
        faults.guarded(session.avatar_login, FIRST + self.number)
        faults.guarded(self.choose, session)

    def choose(self, session):
        """Two weapons with perks that they can have."""
        for turn in range(2):
            weapon, uid = self.dice.choice(WEAPONS), f"robot{self.number}{turn}"
            perks = [self.dice.choice(group) for group in perk_groups(weapon)]
            session.weapons[uid] = {**gate.weapon_record(uid, weapon, int(BEGUN + clock[0])), "level": self.dice.choice((1, 30, 60)),
                                    "perkList": perks, "perkLevel": [self.dice.choice((1, 3, 5)) for _ in perks]}
            session.rewards.put_on(uid, session.characters.role)

    @property
    def session(self):
        return self.udp.sessions.get(self.key)

    def says(self, method, *args, about=None):
        """A message of his client. about: the thing it is about, if not the player himself."""
        session = self.session
        if session and not session.over and not session.crew.empty:
            session.last_seen = clock[0]
            faults.guarded(getattr(session, method), about or session.avatar_id, *args)

    def loses(self):
        """The connection, or his game has crashed."""
        self.away = clock[0] + self.dice.choice((20, 45, 90, 200, 1e9))

    def turn(self):
        """A tenth of a second."""
        if self.away:
            if clock[0] > self.away:
                self.join()
            return
        session = self.session
        if not session or session.over:
            return self.join()
        session.last_seen = clock[0]
        if self.loads:
            if clock[0] >= self.loads:
                self.loads = None
                self.says("cs_Space__OnTeleportDone")
                self.says("cs_Space__OnTeleportDoneSec")
        elif self.film:
            if clock[0] >= self.film[0]:
                film, self.film = self.film[1], None
                self.says("cs_Movie__PlayMontageOver", film)
        elif session.combat.dead:
            if self.dice.random() < 0.05:
                self.says("cs_Revive__Revive")
        elif session.arrived and session.position:
            faults.guarded(self.play, session)

    def play(self, session):
        """He goes where the mission wants him, and shoots at the enemies."""
        dice, lead = self.dice, session.crew.lead
        alive = [eid for eid, hp in lead.monsters.items() if hp > 0 and eid in lead.places]
        spot = self.raid(session, lead, alive) or aim(lead)
        alive = [eid for eid in alive if eid in lead.places]  # his sword may have killed one
        if alive and (spot is None or dice.random() < 0.3):
            x, y, z = lead.places[dice.choice(alive)]
            spot = x + dice.uniform(-5, 5), y, z + dice.uniform(-5, 5)
        if spot and dice.random() < 0.35:
            session.position, session.landed = tuple(float(one) for one in spot[:3]), True
            session.gets_somewhere()
        if lead.spoken and dice.random() < 0.02:
            self.says("cs_Dialog__FinishDialog", lead.spoken)
        acts = lead.acts
        wanted_now = [*(acts.code.right if acts.code else ()), *acts.gathers, *(eid for eid in (acts.cell, acts.key) if eid), *(one.eid for one in acts.slag), *acts.cannons]
        things = wanted_now if wanted_now and dice.random() < 0.7 else [eid for eid in lead.in_space if eid not in lead.monsters]
        if things and dice.random() < 0.08:
            thing = dice.choice(things)
            self.says("cs_Interact__OnInteractEnd", 0, about=thing)
            if dice.random() < 0.3:
                self.says("cs_Finish", about=thing)
        for orb in acts.slag:  # what he has thrown comes down somewhere, mostly where it belongs
            if orb.holder is session and acts.simulation and acts.simulation.goal and dice.random() < 0.3:
                self.says("cs_MissileEntity__CalibrationEntityPosition", [*acts.simulation.goal], about=orb.eid)
            elif orb.holder is session and dice.random() < 0.1:
                self.says("cs_MissileEntity__OnHitScene", dice.choice([*acts.spots.values(), session.position]), about=orb.eid)
        if session.ammo and (session.slot not in session.ammo or dice.random() < 0.01):  # another weapon into his hands
            session.slot = dice.choice([*session.ammo])
        self.fight(session, lead, alive)
        how = session.ammo[session.slot][1] if session.slot in session.ammo else None
        for eid in dice.sample(alive, min(4, len(alive))):
            for _ in range(3 if dice.random() < 0.25 else 0):
                if eid in lead.places:
                    hit, shield = {combat.KEY_HIT_POS: [*lead.places[eid]]}, lead.shields.shinkas.get(eid)
                    if shield and shield.now > 0 and shield.spots:  # only these can be hurt
                        hit[combat.KEY_HIT_PART] = dice.choice([name for name, left in shield.spots.items() if left > 0] or [*shield.spots])
                    if lead.acts.open and eid in lead.fight[:1]:
                        hit[combat.KEY_HIT_PART] = lead.acts.open
                    session.damage(eid, hit, lead.full.get(eid, 100.0) * dice.choice((0.05, 0.3, 0.7)), dice.random() < 0.3, how=how)
        if acts.things and dice.random() < 0.2:
            acts.hit(dice.choice([*acts.things]), dice.choice((None, lambda kind: 500.0)), session)
        if session.rewards.ground and dice.random() < 0.2:
            self.says("cs_SpaceDrop__PickDrops", [dice.choice([*session.rewards.ground])])
        if not wanted.calm and dice.random() < 0.01:
            session.combat.wound(None, dice.choice((20.0, 100.0, 1e9)), None)


    # ---- the raids and the train ----
    def uses(self, thing, often=0.1):
        if thing and self.dice.random() < often:
            self.says("cs_Interact__OnInteractEnd", 0, about=thing)

    def raid(self, session, lead, alive):
        """What is to be done with the Chalice, the runes, the relic, the totems and the gun (crota.py, deathsingers.py, guns.py). Returns where he wants
        to be for that, or None."""
        acts, dice, me = lead.acts, self.dice, session
        if acts.gun:
            self.uses(acts.gun.eid)
            balls = getattr(acts.gun, "balls", ())
            if any(ball.own and ball.holder is me for ball in balls):  # to the loader with it, or he lets go of it on his way
                self.uses(acts.gun.loader, 0.3)
                if dice.random() < 0.01:
                    self.says("cs_InteractAvatar__ExitTransform")
                if not acts.gun.loaded:
                    return acts.gun.spot
            for ball in balls:
                if not ball.own:
                    self.uses(ball.eid, 0.3)
                    if dice.random() < 0.5:
                        return ball.spot
            if acts.gun.holder is me and acts.gun.own and dice.random() < 0.1:
                self.says("cs_OnHitGP2SpaceShip", about=acts.gun.eid)
        if acts.simulation and any(eye.own and eye.holder is me for eye in acts.simulation.eyes) and dice.random() < 0.5:
            return acts.simulation.goal
        if acts.remnants and (orbs := acts.remnants.waiting()):
            return dice.choice(orbs).spot
        duel, cup = acts.duel, acts.altar or acts.duel and acts.duel.cup
        if cup and (not cup.light or cup.who is not me and dice.random() < 0.1):  # he takes it, or it is handed to him
            self.uses(cup.eid)
        if acts.altar and acts.altar.usable and cup.who is me:
            self.uses(acts.altar.podium)
        if getattr(acts.altar, "button", None) and not acts.altar.on and me in acts.altar.lit:
            self.uses(acts.altar.button)
        if acts.altar and acts.altar.shots and (me not in acts.altar.lit or len(lead.crew.members()) == 1 or dice.random() < 0.05) and dice.random() < 0.1:
            acts.hit(dice.choice([eid for eid, (_, right) in acts.altar.shots.items() if right or dice.random() < 0.1] or [*acts.altar.shots]), None, me)
        if acts.totems and acts.totems.since:  # a Knight stands at one of them
            return acts.totems.places[next(iter(acts.totems.since))][0]
        if not duel:
            return None
        for sword in getattr(duel, "swords", None) or getattr(duel, "blades", None) or [duel]:
            self.uses(getattr(sword, "sword", None))
        for room in getattr(duel, "rooms", ()):  # the choir
            self.uses(room.rune)
            if room.holding and (duel.ready() or dice.random() < 0.01) and dice.random() < 0.1:
                acts.hit(next((eid for eid, rune in room.shots.items() if rune == room.index or dice.random() < 0.2), None), None, me)
        if duel.held_by(me) if hasattr(duel, "held_by") else duel.own and duel.holder is me:
            foe = next((eid for eid in alive if duel.holds(eid)), None) or next(iter(alive), None)
            if foe and dice.random() < 0.2:
                blow = self.new()
                self.skill(prologue.CMD_START, id=blow, skill=dice.choice([*crota.BLOWS]))
                self.skill(prologue.CMD_HIT, id=blow, hits=self.hits(lead, [foe]))
            if getattr(duel, "clash", 0) and dice.random() < 0.05:
                self.says(dice.choice(("cs_CrotaQTESuccess", "cs_CrotaQTESuccess", "cs_CrotaQTEFail")))
            if portal := getattr(duel, "portal", None):
                if me in portal.inside and portal.right:
                    return portal.spots[portal.right if dice.random() < 0.9 else dice.choice(portal.doors)]
                return lead.places.get(duel.boss)
        elif (portal := getattr(duel, "portal", None)) and me in duel.cup.lit and not duel.own and me not in portal.inside:
            return portal.spots[crota.OUTER]
        elif portal and me in portal.inside:
            return next((lead.places[eid] for eid in portal.there if eid in alive), portal.spots[portal.right] if portal.right else None)
        return None

    # ---- what the client says about shots and abilities (prologue.py, cs_SkillLite__HandleTotalSkillLiteEventFromRPC) ----
    def skill(self, command, **data):
        session = self.session
        names = {"id": prologue.KEY_ID, "shot": prologue.KEY_SHOT, "hits": HITS, "skill": prologue.KEY_SKILL, "phase": prologue.KEY_PHASE, "source": prologue.KEY_SOURCE,
                 "spell": SPELL, "spot": PLACE}
        self.says("cs_SkillLite__HandleTotalSkillLiteEventFromRPC", [[session.avatar_id.decode(), command, {names[name]: value for name, value in data.items()}]])

    def new(self):
        self.sent += 1
        return self.sent

    def hits(self, lead, those):
        found = []
        for eid in those:
            if eid in lead.places:
                hit = {prologue.KEY_TARGET_ID: eid.decode(), combat.KEY_HIT_POS: [*lead.places[eid]]}
                if lead.acts.open and eid in lead.fight[:1] and self.dice.random() < 0.8:  # the weak spot that is open
                    found.append({**hit, combat.KEY_HIT_PART: lead.acts.open})
                    continue
                spots = combat.weak_spots(lead.enemies.find(eid).prefab_id) if lead.enemies.find(eid) else {}
                if spots and self.dice.random() < 0.4:
                    hit[combat.KEY_HIT_PART] = self.dice.choice([*spots])
                found.append(hit)
        return found

    def fight(self, session, lead, alive):
        dice = self.dice
        if session.slot in session.ammo and dice.random() < 0.3:
            shot, ammo = self.new(), session.ammo[session.slot]
            self.skill(prologue.CMD_SKILL, id=shot, shot=shot)
            if alive:
                self.skill(prologue.CMD_HIT, id=shot, hits=self.hits(lead, [dice.choice(alive)]))
            if ammo[2] <= 0:
                self.says("cs_Weapon__OnReloadEnd", session.slot)
        if dice.random() < 0.02:
            own = [skill for skill in session.abilities.own if isinstance(skill, int)]
            for slot in session.abilities.known.get("Slot_slotData", {}).values() if dice.random() < 0.5 else ():
                slot["curEnergy"] = slot.get("maxEnergy", 100)
            if own:
                cast = self.new()
                self.skill(prologue.CMD_START, id=cast, skill=dice.choice(own))
                for phase in (2, 3):
                    self.skill(prologue.CMD_SKILL, id=cast, phase=phase)
                spell, spot = self.new(), dice.choice([lead.places[eid] for eid in alive if eid in lead.places] or [session.position])
                self.skill(prologue.CMD_EFFECT, id=spell, source=cast, spell=dice.choice(SPELLS), spot=[*spot])
                self.flying = [*self.flying[-4:], spell]
                self.skill(prologue.CMD_SKILL, id=cast, phase=5)
        if self.flying and alive and dice.random() < 0.05:
            self.skill(prologue.CMD_HIT, id=dice.choice(self.flying), hits=self.hits(lead, dice.sample(alive, min(3, len(alive)))))


def perk_groups(weapon):
    """What its perks are drawn from: [[perk]]."""
    for key, _ in combat.table("WeaponData")[weapon].get("AccPerk") or ():
        if those := [one["perkID"] for one in rewards.entry("PerkDropData", key).get("PerkDropGroup") or () if "perkID" in one]:
            yield those


def aim(lead):
    """Where the step of this mission wants somebody."""
    if 0 <= lead.step < len(lead.story):
        step = lead.story[lead.step]
        return step.get("at") if {"go", "hold"} & step.keys() else None
    course, number = lead.strikes.course, lead.strikes.step
    if course and 0 <= number < len(course["steps"]) and "go" in course["steps"][number]:
        return lead.strikes.level.position(course["steps"][number]["go"])
    return None


class Course:
    """One mission or strike from its beginning to its end."""
    def __init__(self, kind, number, count, dice):
        self.kind, self.number, self.dice = kind, number, dice
        self.udp, self.stood, self.accidents = gate.GateUdp(), [], collections.Counter()
        self.udp.transport = types.SimpleNamespace(sendto=lambda *args: None)
        robots.clear()
        self.all = [Robot(self.udp, number, dice) for number in range(1, count + 1)]
        self.late = self.all[-1] if count == 3 and not wanted.calm else None
        self.in_it = [one for one in self.all if one is not self.late]

    async def wait(self, seconds):
        for _ in range(round(seconds * 10)):
            for one in self.all:
                one.turn()
            await asyncio.sleep(0.1)

    def lead(self):
        """The session in which the mission runs, if there is still one."""
        return next((one.session.crew.lead for one in self.in_it if one.session and one.session.dungeon), None)

    def begin(self):
        first, *others = [one.session for one in self.in_it]
        if self.kind == "strike":
            first.strikes.enter(self.number, others)
        else:
            first.enter_dungeon(self.number)
            if others:
                first.crew.take(others, first.position, first.yaw, {"dungeon": first.dungeon})

    def comes_late(self, lead):
        if self.late.session.arrived and (self.kind != "strike" or faults.guarded(lead.strikes.open)):
            if self.kind == "strike":
                faults.guarded(lead.strikes.bring, self.late.session)
            else:
                faults.guarded(lead.crew.late, self.late.session, {"dungeon": lead.dungeon})
            self.in_it.append(self.late)
            self.late = None
            self.accidents["late"] += 1

    def accident(self):
        who, what = self.dice.choice(self.in_it), self.dice.choice(("lost", "door"))
        if who.away or not who.session or not who.session.dungeon:
            return
        if what == "lost":
            who.loses()
        else:
            who.says("cs_Dungeon__OnPlayerExitDungeon")
        self.accidents[what] += 1

    async def play(self):
        ticker = asyncio.get_running_loop().create_task(self.udp.ticker())
        await self.wait(1)
        faults.guarded(self.begin)
        begun = since = clock[0]
        last = None
        while clock[0] < min(begun + ENDS, since + GIVES_UP) and (lead := self.lead()) and not any(one.result for one in self.all):
            await self.wait(1)
            at = lead.step, lead.strikes.step
            faults.now = f"{self.kind} {self.number}, {len(self.all)} players, step {max(at)}, {dict(self.accidents)}"
            if self.late and clock[0] > begun + 25:
                self.comes_late(self.lead() or lead)
            if not wanted.calm and len(self.all) > 1 and self.dice.random() < 0.02:
                self.accident()
            if at != last:
                last, since = at, clock[0]
            elif all(one.away or not one.session or one.session.crew.lead is not lead for one in self.in_it):
                since = clock[0]  # nobody is there
            elif clock[0] > since + STANDS * (4 if lead.story[lead.step:] and lead.story[lead.step].keys() & {"song", "choir", "swords"} else 1) and lead is self.lead() and 0 <= lead.step < len(lead.story):
                self.stood.append((lead.step, *sorted(lead.story[lead.step].keys() - {"at", "range", "floor", "land", "quest", "back"})))
                faults.guarded(lead.next_step)
                since = clock[0]
        self.seconds, self.step, self.won = clock[0] - begun, last, any(one.result for one in self.all)
        self.won |= self.lead() is None  # a mission ends with the way home
        await self.wait(12)
        for one in self.all:
            if one.session and one.session.dungeon:
                one.says("cs_Dungeon__OnPlayerExitDungeon")
        await self.wait(5)
        faults.now += ", at the end"
        ticker.cancel()


def courses():
    """All that have a beginning and an end. Front Lines and the games with rules of their own have their own tests."""
    places = combat.table("DungeonData")
    found = [("mission", number) for number in missions.dungeons() if prologue.story_of(number) and places[str(number)].get("dungeonType") not in PVP]
    one = simfight.session().strikes
    for name, rule in combat.table("ActivityRuleData").items():
        if rule.get("gameplayType") in missions.TEAMS and not strikes.game(int(name)) and one.known(int(name)):
            found.append(("strike", int(name)))
    return found


def main():
    begun, (part, parts) = time.time(), map(int, wanted.part.split("/"))
    loop = Loop()
    asyncio.set_event_loop(loop)
    loop.set_exception_handler(lambda _, what: faults.note("".join(traceback.format_exception(what["exception"])) if what.get("exception") else what["message"]))
    todo = sorted(courses())
    random.Random(wanted.seed).shuffle(todo)
    if wanted.only:
        todo = [one for one in todo if str(one[1]) in wanted.only.split(",")]
    played, accidents = [], collections.Counter()
    for turn, (kind, number) in enumerate(todo[part::parts]):
        if time.time() > begun + wanted.seconds:
            break
        dice = random.Random(f"{wanted.seed} {number}")
        random.seed(dice.random())  # that of the server
        those = {str(FIRST + one): {"name": f"Sim{one}", "roleid": str(FIRST + one), "role": dice.choice(ROLES), "teamLevel": 60} for one in range(1, 7)}
        gate.DB.avatars = lambda *args, those=those: those
        course = Course(kind, number, wanted.players or 1 + (turn + wanted.seed) % 3, dice)
        loop.run_until_complete(course.play())
        played.append(course)
        accidents.update(course.accidents)
    print(f"{len(played)} of {len(todo[part::parts])} courses in {time.time() - begun:.0f} s, {sum(one.won for one in played)} to the end, accidents {dict(accidents)}, "
          f"{len(faults.found)} faults")
    if wanted.steps:
        for one in played:
            if one.stood or not one.won:
                print(f"  {one.kind} {one.number}, {len(one.all)} players, {one.seconds:.0f} s: {'end' if one.won else f'stopped in {one.step}'}; stood in {one.stood}"[:600])
    for (what, where), times in faults.found.most_common():
        print(f"FAULT {times}x {what}\n  {where}\n  first in {faults.where[what, where]}")
    return bool(faults.found)


if __name__ == "__main__":
    sys.exit(main())
