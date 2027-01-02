"""A Super in which a new character goes where he likes ("roam" in character.json, docs/new-characters.md): Nova Warp of Destiny 2 is the model for it.

As long as it lasts he walks, runs and jumps as always. The fire button gathers a blast, the longer he holds it the more, which goes off around him when he
lets go. The button of the first ability takes him a few metres on in an instant, and each of both takes a share of the Super. The client has a form for it
as for the game's own Supers that last (roster.roams), with two blank skills: of the blast only the button is the client's, and the step has the movement of
the client, with what stops him at a wall (hotfix.blank_skill). All that they do beyond that is here; Abilities hands over the presses."""
import time

import clips
import roster

# field: (least, most, what it is if left out). seconds: how long all of it lasts. charge: until the blast is a full one, which has damage and radius; waits: how
# long a full one can be held before it goes off by itself; tap: how much of both there is at once. blast, blink: the share of the Super that one of them
# takes; again: seconds between two steps; metres: how far one takes him; camera: how many metres
# it is behind him meanwhile, 1.9 is that of every day and 4.5 that of the Super of Gwynn. All OURS
NUMBERS = {"seconds": (3, 60, 15), "charge": (0, 3, 0.8), "waits": (0, 5, 3), "tap": (0, 1, 0.4), "damage": (0, 5000, 900), "radius": (0.5, 30, 8),
           "blast": (0, 1, 0.12), "blink": (0, 1, 0.05), "again": (0.2, 10, 1), "metres": (1, 12, 5.6), "camera": (1.9, 12, 4.5)}
# Pictures of the client (BaseModel), those of Ikora, who is a Voidwalker: while it gathers, the blast, and where a step begins and ends
LOOKS = {"gathers": "e102a1_xuli", "look": "e102s1_boom", "leaves": "e102_jump_flash_before", "arrives": "e102_jump_flash_after"}
# What takes him on: a step of our own (roster.BLANKS), or a movement that the game has, which goes as far as it likes: 2204 is the dash of Osiris in his
# Super, 217 Voidstep of Umeko, 218 Gwynn's, 950 Siorra's, 1895 Jaren's
STEP_OURS = 9005
STEPS = STEP_OURS, 2204, 217, 218, 950, 1895
GLIDE, STEP = 0.25, 0.35  # seconds: our own step moves him so long, as the dash of Osiris does; until he is there and stands. Ours
GATHERS = 0.25  # seconds: a tap gathers so long too, or there is nothing to see of it. Ours
LATE = 0.5  # seconds after the client's own end of a blast, when it has not said that he let go: it goes off anyway. Ours


def check(said, name="super"):
    """What character.json says about it, complete; ValueError says what is wrong."""
    if not isinstance(said, dict) or said.keys() - {*NUMBERS, *LOOKS, "step"}:
        raise ValueError(f"{name}: roam can only have step, {', '.join((*NUMBERS, *LOOKS))}")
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
    return made | {"step": step}


class Roam:
    """That of a session's player."""
    def __init__(self, skills):
        self.skills, self.session = skills, skills.session
        self.began = None  # since when he gathers
        self.let = None  # when he let go: the blast goes off as soon as there is something to see of it
        self.lands = None  # when the step is over
        self.steps = 0.0  # until then the next end of a skill is that of a step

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
                self.blast(said, now)
            self.began = now
            clips.move(self.session, "super-charge")
            self.picture(said["gathers"])
        elif roster.games(skill) == said["step"]:
            if self.began is not None:  # the client has room for one of them at a time
                self.blast(said, now)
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
            self.let = now
            self.goes_off(said, now)

    def goes_off(self, said, now):
        if self.let is not None and now >= self.began + min(GATHERS, said["charge"]):
            self.blast(said, self.let)

    def picture(self, look):
        self.session.traits.kit.scenery.flash(look, self.session.position)

    def tick(self, now):
        if not (said := self.on):
            self.clear()
            return
        if self.lands is not None and now >= self.lands:
            self.lands = None
            self.picture(said["arrives"])
        if self.began is not None:
            if self.let is None and now >= min(self.skills.until, self.began + said["charge"] + said["waits"] + LATE):  # the Super is over, or nothing was heard
                self.let = now
            self.goes_off(said, now)

    @property
    def busy(self):
        """What he has begun still comes, also if the time is over meanwhile."""
        return self.began is not None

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
        if self.began is not None:
            clips.drop(self.session, "super-charge")  # its last pose would stay (own_clip.c)
        self.began = self.let = self.lands = None
        self.steps = 0.0
