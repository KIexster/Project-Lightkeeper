"""The passive of a new character with a bar of his own (docs/new-characters.md, "bar"), and the ability that lives on it ("do": "swarm").

Made for Nourish and Nanotech Creation of Antonio, as far as the client still says what they did (docs/antonio.md): a bar from 0 to 150 in the slot of his passive, with
steps at 50, 100 and 150 (active, restless, out of control), and an ability that is switched on and off: while it is on, whoever he hits with a weapon gets nanites
besides, at most every half second, and only while there are 10 in the bar. All numbers that are not in this sentence are Ours."""
import math
import re

import threads

SLOT, LIKE = 90, 221  # kits.PASSIVE_SLOT; Gwynn's passive: whose row and class his are like
TABLE, LIKE_BAR = "SkillLite/CustomLE/PassiveArgs", 111  # how the client shows the bar of each character; that of Antonio is there
SIGNS = "SkillLite/BuffInfo"
BY_THE_AIM, OFF, ON = 16, "switch_heal", "switch_damage"  # CrossHairPrgType.Skill_519: two dots beside the crosshair, and which of them is chosen
ACTIVE, RESTLESS = 1 / 3, 2 / 3  # of the bar
SHOWS_RESTLESS, SHOWS_WILD = 3379, 3380  # rows of BuffInfo that the client still has for these two, with a picture each
COARSE = 2.0  # the client is told when it has changed by so much
# what character.json can say: (least, most, what it is if left out)
BAR = {"most": (10, 1000, 150), "fills": (0, 100, 5), "falls": (1, 200, 10), "kill": (0, 200, 15), "thread": (0, 100, 3)}
# fills: each second by itself, up to restless; falls: each second when it is out of control; kill, thread: for whoever he kills, and for each hit of his threads


def check(said, name):
    if not isinstance(said, dict) or said.keys() - {*BAR, "icon"}:
        raise ValueError(f"{name}: bar can only have icon, {', '.join(BAR)}")
    for field, (least, most, usual) in BAR.items():
        if type(value := said.get(field, usual)) not in (int, float) or not least <= value <= most:
            raise ValueError(f"{name}: {field} of bar has to be a number from {least} to {most}")
    if not isinstance(said.get("icon", ""), str) or not re.fullmatch(r"\w{0,40}", said.get("icon", "")):
        raise ValueError(f"{name}: icon of bar has to be the name of a picture of the game")
    return {"icon": said.get("icon") or "118", **{field: said.get(field, usual) for field, (_, _, usual) in BAR.items()}}


def row(n, bar):
    """Of the client's PassiveArgs: three parts, one for each step."""
    return LIKE_BAR, n, {"PassivePrgID": n, "icon": bar["icon"], "slotID": SLOT, "progressSegmentRatio": (34.0, 33.0, 33.0)}


def signs(drawn):
    """Of the client's BuffInfo: the two notices with pictures of his own (hotfix.notice_picture). drawn: {kind: picture} (roster_pictures.SKILLS). Their own rows
    change: nothing else in the game has them, and the client shows nothing for a row with a new number. With two characters like him the pictures are those of the last one."""
    return [(like, like, {"BuffIcon": drawn[kind]}) for like, kind in ((SHOWS_RESTLESS, "restless"), (SHOWS_WILD, "wild")) if kind in drawn]


class Fed:
    """Goes before roster_kit.Made."""
    def begin(self):
        import roster  # which imports this module
        super().begin()
        self.bar = self.parts["passive"]["bar"]
        self.own = roster.number(self.traits.owner) * roster.COPY + roster.BLANKS["bar"]
        self.own_energies = {self.own: (SLOT, 0.0)}
        self.amounts = {self.own: 0.0}
        self.wild, self.swarm = False, None  # out of control; (rule, skill) while the ability is on
        self.drawn_on = roster.pictures().get(self.traits.owner, {}).get("secondon")
        self.looked, self.aim = self.now, [None, None, 0.0]  # [since when the client knows it, what it shows, when it is told again]

    @property
    def share_of(self):
        return self.amounts[self.own] / self.bar["most"]

    def slots(self):
        now = self.amounts[self.own]
        return {SLOT: (self.own, now if now in (0.0, self.bar["most"]) else (now + 1e-6) // COARSE * COARSE, float(self.bar["most"]))}

    def full(self, skill=None):
        return float(self.bar["most"]) if skill in (None, self.own) else super().full(skill)

    def feed(self, more):
        """Once it is full it is out of control, until it has come down to restless; nothing goes into it meanwhile."""
        if not self.wild:
            self.gain(more, self.own)
            self.wild = self.amounts[self.own] >= self.bar["most"]

    def tick(self, now):
        super().tick(now)
        passed, self.looked = min(1.0, max(0.0, now - self.looked)), now
        calm = self.bar["most"] * RESTLESS
        if self.wild:
            self.gain(-self.bar["falls"] * passed, self.own)
            self.wild = self.amounts[self.own] > calm
        elif self.amounts[self.own] < calm:
            self.gain(min(self.bar["fills"] * passed, calm - self.amounts[self.own]), self.own)
        self.display()

    def display(self):
        """The two dots. In a new place the client has forgotten them, and may not have its crosshair yet: once more a bit later."""
        s = self.session
        if s.avatar_id not in s.guids or not any(rule["do"] == "swarm" for rules in self.rules.values() for rule in rules):
            return
        wanted = ON if self.swarm else OFF
        if self.aim[0] is not s.buffs.on:
            self.aim = [s.buffs.on, None, self.now + 4.0]
        elif self.aim[2] < self.now:
            self.aim[1:] = None, math.inf
        if self.aim[1] != wanted:
            import hotfix  # which needs gate
            self.aim[1] = wanted
            hotfix.send(s, hotfix.by_the_aim(BY_THE_AIM, wanted))

    def notices(self):
        found, me = super().notices(), self.session.avatar_id
        if self.wild or self.share_of >= RESTLESS:
            found[me, SHOWS_WILD if self.wild else SHOWS_RESTLESS] = 1, math.inf, 1
        return found

    def pictures(self):
        """While his ability is on its button has another one."""
        return {**super().pictures(), **({self.swarm[1]: self.drawn_on} if self.swarm and self.drawn_on else {})}

    def silence(self):
        import hotfix
        super().silence()
        self.swarm = None
        hotfix.send(self.session, hotfix.by_the_aim(BY_THE_AIM))

    def drew(self, count):
        self.feed(self.bar["thread"] * count)

    def killed(self, monster, how):
        super().killed(monster, how)
        self.feed(self.bar["kill"])

    def do_swarm(self, rule, spot, skill, key):
        self.swarm = None if self.swarm else (rule, skill)
        self.display()

    def struck(self, monster, weapon, weak, amount, pellets):
        super().struck(monster, weapon, weak, amount, pellets)
        if not self.swarm:
            return
        rule, skill = self.swarm
        if not self.wild and self.amounts[self.own] < rule["uses"] - 1e-6 or not self.cooled("swarm", rule["every"] * (0.5 if self.wild else 1.0)):
            return
        bounces = (rule["bounces"] if self.wild or self.share_of >= RESTLESS else 0) + self.wild
        if not self.wild:
            self.gain(-rule["uses"], self.own)
        self.launch(rule, skill, monster, int(bounces) + self.farther())

    def farther(self):
        """How many enemies more a swarm goes on to (own_talents.py)."""
        return 0

    def harder(self, before):
        """How much harder it hits the one after so many others."""
        return 1.0

    def launch(self, rule, skill, monster, bounces, start=None, hit=()):
        """Nanites fly to this enemy, and from there on to the next one."""
        if not (goal := self.spot(monster)):
            return
        x, y, z = start or self.session.position
        takes, space = max(0.12, math.dist((x, y, z), goal) / rule["speed"]), self.session.spaceno
        threads.dart(self.session, lambda: self.spot(monster) or goal, start, takes)

        def there():
            if self.fight.dead or self.session.spaceno != space or self.traits.kit is not self:
                return
            at = self.spot(monster) or goal
            if self.spot(monster):
                self.strike(monster, self.grown(rule["damage"] * self.harder(len(hit)), skill), skill, skill)
            done = (*hit, monster)
            if bounces and (found := self.near(at, rule["radius"], list(done), 1)):
                self.launch(rule, skill, found[0], bounces - 1, tuple(at), done)
        self.later(takes, there)
