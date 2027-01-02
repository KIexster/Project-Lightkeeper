"""A Super in which a new character goes where he likes ("roam" in character.json, docs/new-characters.md): Nova Warp of Destiny 2 is the model for it.

As long as it lasts he walks, runs and jumps as always. The fire button gathers a blast, the longer he holds it the more, which goes off around him when he
lets go. The button of the first ability takes him a few metres on in an instant, and each of both takes a share of the Super. The client has a form for it
as for the game's own Supers that last (roster.roams), with two blank skills: of the blast only the button is the client's, and the step has the movement of
the client, with what stops him at a wall (hotfix.blank_skill). All that they do beyond that is here; Abilities hands over the presses."""
import math
import time

import clips
import roster
import threads
import timers

# field: (least, most, what it is if left out). seconds: how long all of it lasts. charge: until the blast is a full one, which has damage and radius; waits: how
# long a full one can be held before it goes off by itself; tap: how much of both there is at once. blast, blink: the share of the Super that one of them
# takes; again: seconds between two steps; metres: how far one takes him; camera: how many metres
# it is behind him meanwhile, 1.9 is that of every day and 4.5 that of the Super of Gwynn; speed, walk: metres a second when he runs, and
# while he strikes; to the sides and back it is about 0.8 of the second. All OURS
NUMBERS = {"seconds": (3, 60, 15), "charge": (0, 3, 0.8), "waits": (0, 5, 3), "tap": (0, 1, 0.4), "damage": (0, 5000, 900), "radius": (0.5, 30, 8),
           "blast": (0, 1, 0.12), "blink": (0, 1, 0.05), "again": (0.2, 10, 1), "metres": (1, 12, 5.6), "camera": (1.9, 12, 4.5),
           "speed": (4, 25, 7.2), "walk": (2, 20, 4.75)}
# Pictures of the client (BaseModel), those of Ikora, who is a Voidwalker: while it gathers, the blast, and where a step begins and ends
LOOKS = {"gathers": "e102a1_xuli", "look": "e102s1_boom", "leaves": "e102_jump_flash_before", "arrives": "e102_jump_flash_after"}
# What takes him on: a step of our own (roster.BLANKS), or a movement that the game has, which goes as far as it likes: 2204 is the dash of Osiris in his
# Super, 217 Voidstep of Umeko, 218 Gwynn's, 950 Siorra's, 1895 Jaren's
STEP_OURS = 9005
STEPS = STEP_OURS, 2204, 217, 218, 950, 1895
GLIDE, STEP = 0.25, 0.35  # seconds: our own step moves him so long, as the dash of Osiris does; until he is there and stands. Ours
GATHERS = 0.25  # seconds: a tap gathers so long too, or there is nothing to see of it. Ours
LATE = 0.5  # seconds after the client's own end of a blast, when it has not said that he let go: it goes off anyway. Ours

# "blows": what a tap of the fire button does instead of a small blast, one after the other, each with its clip (super-blow-1.dat and so on). field: as above.
# hits: seconds until it lands; next: until the one after it can begin; damage; reach: metres, and angle: degrees of the cone ahead of him, in which it hits
# everybody; cost: its share of the Super. look: an effect of the game on the ground where it lands, size: of it, and lead: seconds
# that it begins before the blow lands, for one that takes a while to be seen. All OURS
BLOW = {"hits": (0.05, 2, 0.25), "next": (0.1, 3, 0.45), "damage": (0, 5000, 1200), "reach": (1, 12, 5), "angle": (10, 360, 110), "cost": (0, 1, 0.02), "size": (0.1, 5, 1), "lead": (0, 2, 0)}
BLOWS = 5  # at most
TAP = 0.22  # seconds: who holds the button longer gathers a blast
CHAIN = 0.9  # seconds after a blow could have been followed by the next one: then he begins with the first again
CLOSE = 2.5  # metres: who is so near is hit wherever he stands
SWARMS = 0.7  # seconds: how long nanites stay around whom a blow has hit (threads.mark)


def blows(said, name):
    if not isinstance(said, list) or len(said) > BLOWS or not all(isinstance(one, dict) for one in said):
        raise ValueError(f"{name}: blows of roam has to be a list of {BLOWS} at most")
    made = []
    for one in said:
        if more := one.keys() - {*BLOW, "look"}:
            raise ValueError(f"{name}: a blow of roam knows no {', '.join(sorted(more))}")
        for field, (least, most, usual) in BLOW.items():
            if type(value := one.get(field, usual)) not in (int, float) or not least <= value <= most:
                raise ValueError(f"{name}: {field} of a blow has to be a number from {least} to {most}")
        if not isinstance(one.get("look", ""), str):
            raise ValueError(f"{name}: look of a blow has to be the name of an effect")
        made.append({field: float(one.get(field, usual)) for field, (_, _, usual) in BLOW.items()} | {"look": one.get("look", "")})
        if made[-1]["next"] < made[-1]["hits"]:
            raise ValueError(f"{name}: a blow has to land before the next one")
    return made


def check(said, name="super"):
    """What character.json says about it, complete; ValueError says what is wrong."""
    if not isinstance(said, dict) or said.keys() - {*NUMBERS, *LOOKS, "step", "blows"}:
        raise ValueError(f"{name}: roam can only have step, blows, {', '.join((*NUMBERS, *LOOKS))}")
    made = {}
    for field, (least, most, usual) in NUMBERS.items():
        value = said.get(field, usual)
        if type(value) not in (int, float) or not least <= value <= most:
            raise ValueError(f"{name}: {field} of roam has to be a number from {least} to {most}")
        made[field] = float(value)
    for field, usual in LOOKS.items():
        if not isinstance(said.get(field, usual), str):
            raise ValueError(f"{name}: {field} of roam has to be the name of an effect")
        made[field] = said.get(field, usual)
    if type(step := said.get("step", STEPS[0])) is not int or step not in STEPS:
        raise ValueError(f"{name}: step of roam has to be one of {', '.join(map(str, STEPS))}")
    return made | {"step": step, "blows": blows(said.get("blows", []), name)}


class Roam:
    """That of a session's player."""
    def __init__(self, skills):
        self.skills, self.session = skills, skills.session
        self.began = None  # since when he gathers
        self.let = None  # when he let go: the blast goes off as soon as there is something to see of it
        self.lands = None  # when the step is over
        self.steps = 0.0  # until then the next end of a skill is that of a step
        self.gathers = False  # whether he shows that he gathers: with blows not before TAP
        self.blow = -1  # the last blow
        self.free = 0.0  # when the next one can begin
        self.again = False  # he has asked for it already
        self.lands_at = 0.0  # when the last one hits
        self.turn = 0  # what belongs to another one than this is over
        self.since = None  # since when he is in it

    @property
    def on(self):
        """What character.json says, while he is in it."""
        form = self.skills.form
        if not form or form["TransformID"] <= roster.FORMS or form.get("tmpUseWeapon"):
            return None
        return roster.parts(self.session.characters.role).get("super", {}).get("roam")

    def press(self, skill):
        """He uses one of the two. Whether it was one of them."""
        if not (said := self.on):
            return False
        now = time.monotonic()
        if roster.games(skill) == roster.BLANKS["blast"]:
            if self.skills.leaving:
                return True
            if self.began is not None:  # he pressed again, so he has let go of the last one, whether the client said so or not
                self.lets_go(said, now)
            self.began, self.gathers = now, False
            if not said["blows"]:
                self.gather(said)
        elif roster.games(skill) == said["step"]:
            if self.began is not None:  # the client has room for one of them at a time
                if self.gathers:
                    self.blast(said, now)
                self.began = None
            self.lands = self.steps = now + STEP
            clips.move(self.session, "super-blink")
            self.picture(said["leaves"])
            self.skills.prolong(-said["blink"])
        else:
            return False
        return True

    def over(self):
        """The client says that a skill is over, not which one (State.Handle 305): for the blast he has let go of the button, or held it as long as he can."""
        now = time.monotonic()
        if now < self.steps:
            self.steps = 0.0
        elif (said := self.on) and self.began is not None and self.let is None:
            if not self.gathers:
                self.lets_go(said, now)
                return
            self.let = now
            self.goes_off(said, now)

    def gather(self, said):
        self.gathers = True
        clips.move(self.session, "super-charge")
        self.picture(said["gathers"])

    def lets_go(self, said, now):
        """He has let go of the button: of a blast, or it was only a tap, which is a blow."""
        if self.gathers:
            self.blast(said, now)
        else:
            self.began = None
            self.swing(said, now)

    def swing(self, said, now):
        """The next blow, or as soon as the last one allows it."""
        if now < self.free:
            self.again = True
            return
        self.blow = self.blow + 1 if now < self.free + CHAIN and self.blow + 1 < len(said["blows"]) else 0
        one, self.again = said["blows"][self.blow], False
        self.free, self.lands_at = now + one["next"], now + one["hits"]
        clips.move(self.session, f"super-blow-{self.blow + 1}")
        turn, place = self.turn, self.session.spaceno

        def same():
            return self.turn == turn and self.session.spaceno == place
        timers.later(self.session, one["hits"], lambda: same() and self.land(one))
        if one["look"]:
            timers.later(self.session, max(0.0, one["hits"] - one["lead"]), lambda: same() and self.shows(one))
        timers.later(self.session, one["next"], lambda: same() and self.again and self.on and not self.skills.leaving and self.swing(self.on, max(time.monotonic(), self.free)))

    def shows(self, one):
        session = self.session
        (x, y, z), far = session.position, min(2.5, one["reach"] / 2)
        session.traits.kit.scenery.flash(one["look"], (x + far * math.sin(session.yaw), y + 0.3, z + far * math.cos(session.yaw)), size=one["size"])

    def off(self, spot):
        """How far away that is, and how many degrees from where he looks."""
        (x, y, z), yaw = self.session.position, self.session.yaw
        return math.dist((x, y, z), spot), abs(math.degrees(math.remainder(math.atan2(spot[0] - x, spot[2] - z) - yaw, math.tau)))

    def land(self, one):
        """It hits whoever is in front of him."""
        kit, session = self.session.traits.kit, self.session
        if not self.skills.form:
            return
        skill, self.lands_at = self.skills.form["skillID"], 0.0
        foes = {enemy.eid: enemy for enemy in kit.foes()}
        hit = kit.cone({"range": one["reach"], "angle": one["angle"], "most": len(foes)}, [(eid, enemy.pos) for eid, enemy in foes.items()])
        hit += [eid for eid in kit.near(session.position, min(CLOSE, one["reach"])) if eid not in hit]
        for eid in hit:
            kit.strike(eid, kit.grown(one["damage"], skill), skill, skill)
        kit.blown({eid: tuple(foes[eid].pos) for eid in hit})
        place = session.spaceno
        for eid in hit[:threads.MOST]:
            threads.mark(session, eid, lambda enemy=foes[eid]: enemy.pos if session.spaceno == place else None, SWARMS)  # also if it has killed him
        near = "" if hit or not foes else "; the nearest at {:.1f} m, {:.0f} degrees aside".format(*self.off(min((e.pos for e in foes.values()), key=lambda p: math.dist(p, session.position))))
        session.log(f"Super: blow {self.blow + 1}, {len(hit)} hit{near}")
        self.skills.prolong(-one["cost"])

    def goes_off(self, said, now):
        if self.let is not None and now >= self.began + min(GATHERS, said["charge"]):
            self.blast(said, self.let)

    def picture(self, look):
        self.session.traits.kit.scenery.flash(look, self.session.position)

    def tick(self, now):
        if not (said := self.on):
            self.clear()
            return
        if self.since is None:
            self.since = now
        if self.lands is not None and now >= self.lands:
            self.lands = None
            self.picture(said["arrives"])
        if self.began is not None and not self.gathers:
            if now >= self.skills.until:  # the Super is over, and he had only just pressed
                self.began = None
            elif now >= max(self.began + TAP, self.free):
                self.gather(said)
        if self.began is not None and self.gathers:
            if self.let is None and now >= min(self.skills.until, self.began + said["charge"] + said["waits"] + LATE):  # the Super is over, or nothing was heard
                self.let = now
            self.goes_off(said, now)

    @property
    def busy(self):
        """What he has begun still comes, also if the time is over meanwhile."""
        return self.began is not None or time.monotonic() < self.lands_at

    def blast(self, said, let):
        """It goes off. let: when he let go, which says how much he has gathered."""
        full = min(1.0, max(0.0, let - self.began) / said["charge"]) if said["charge"] else 1.0
        much = said["tap"] + (1 - said["tap"]) * full
        self.began = self.let = None
        kit, skill = self.session.traits.kit, self.skills.form["skillID"]  # the level is that of the Super
        self.session.traits.blow(skill)  # super-shot.dat
        hit = kit.blast(self.session.position, said["radius"] * much, kit.grown(said["damage"] * much, skill), skill, skill)
        self.picture(said["look"])
        self.session.log(f"Super: blast of {much:.0%}, {len(hit)} hit")
        self.skills.prolong(-said["blast"])

    def clear(self):
        if self.began is not None and self.gathers:
            clips.drop(self.session, "super-charge")  # its last pose would stay (own_clip.c)
        self.began = self.let = self.lands = None
        self.steps = self.free = self.lands_at = 0.0
        self.gathers, self.blow, self.again = False, -1, False
        self.turn += 1
        if self.since is not None:
            seconds, self.since = round(time.monotonic() - self.since), None
            if seconds > 0:
                self.session.handbook.diaries.happened("RosterCorrupted", seconds, {})  # for his diary (roster_story.py)
