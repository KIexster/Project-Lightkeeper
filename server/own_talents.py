"""The six talents of a new character's own ("talents" in character.json, docs/new-characters.md), for one whose passive has a bar (nourish.py).

Without them he borrows those of his kit, which speak of abilities that he may not have. With them nothing of those is left: the Talent Tree has his names
and texts, and what each of them does is one or more of EFFECTS. All of it is done by the server; the client only shows them. Made for Antonio, whose six
names the client still has in his old skills, without what they did (docs/antonio.md)."""
import math

COUNT = 6
LIKE = 1975  # the row of SkillInfo that they are like, as those of Osiris
# {what it changes: {number: (least, most, what it is if left out)}}. All OURS
EFFECTS = {
    "threads": {"stronger": (0, 2, 0), "feeds": (0, 50, 0)},  # of "thread": damage and healing; what each hit puts into the bar besides
    "marked": {"harm": (0, 1, 0), "longer": (0, 20, 0)},  # everything that he does hurts who has his nanites around him; seconds that they stay longer
    "swarm": {"bounces": (0, 4, 0), "stronger": (0, 1, 0)},  # enemies more; how much harder each one is hit than the one before
    "wild": {"overshield": (0, 5000, 0), "seconds": (1, 60, 8), "guard": (0, 0.9, 0)},  # out of control: as it begins, and as long as it lasts
    "kills": {"energy": (0, 1, 0), "bar": (0, 200, 0)},  # with an ability, or of who has his nanites: a share of the first ability, and into the bar
    "blows": {"swarm": (0, 50, 0), "kill": (0, 0.5, 0), "most": (0, 1, 0.4)},  # of "roam": whether each that hits sends a swarm on, with so many
    # times the damage of one, the share of the Super that a kill in it gives back, and how much at most in one Super
}


def check(said, parts):
    """What character.json says about them, complete; ValueError says what is wrong."""
    if said is None:
        return []
    if "bar" not in parts.get("passive", {}):
        raise ValueError("talents are for a character whose passive has a bar")
    if not isinstance(said, list) or len(said) != COUNT:
        raise ValueError(f"talents has to be a list of {COUNT}")
    made = []
    for n, one in enumerate(said, 1):
        if not isinstance(one, dict) or one.keys() != {"name", "text", "does"}:
            raise ValueError(f"talent {n}: it has name, text and does")
        for field, most in ("name", 40), ("text", 2000):
            if not isinstance(one[field], str) or not 1 <= len(one[field].strip()) <= most:
                raise ValueError(f"talent {n}: {field} has to be a text of 1 to {most} letters")
        if not isinstance(one["does"], dict) or not one["does"] or one["does"].keys() - EFFECTS.keys():
            raise ValueError(f"talent {n}: does has to have one of {', '.join(EFFECTS)}")
        does = {}
        for what, numbers in one["does"].items():
            if not isinstance(numbers, dict) or numbers.keys() - EFFECTS[what].keys():
                raise ValueError(f"talent {n}: {what} can only have {', '.join(EFFECTS[what])}")
            for field, (least, most, usual) in EFFECTS[what].items():
                value = numbers.get(field, usual)
                if type(value) not in (int, float) or not math.isfinite(value) or not least <= value <= most:
                    raise ValueError(f"talent {n}: {field} of {what} has to be a number from {least} to {most}")
                does.setdefault(what, {})[field] = value
        made.append({"name": one["name"].strip(), "text": one["text"].strip(), "does": does})
    return made


def number(n, which):
    """That of the skill that stands for one of them, 1 to 6, of character n: Osiris has 113001 to 113006."""
    return n * 1000 + which


def skills(role):
    """Those numbers, for the one who has talents of his own."""
    import roster  # which imports this module
    return {number(roster.number(role), which) for which, _ in enumerate(roster.talents(role), 1)}


def rows(n, talents):
    """(the rows of SkillInfo, the fields of ReliquaryData). What comes after the sixth talent of a few characters (halo) is not there for these."""
    if not talents:
        return [], {}
    made = [(LIKE, number(n, i), {"SkillID": number(n, i), "SkillName": one["name"], "tipTitle": one["name"], "tipDesc": one["text"], "detailedDesc": one["text"],
                                  "TEXT_TOKEN": {}, "ALL_TEXT_TOKEN": {}, "tipsTitleID": None}) for i, one in enumerate(talents, 1)]
    return made, {**{f"talent_{i}": str(number(n, i)) for i in range(1, COUNT + 1)}, **{f"halo_{i}": None for i in range(7)}, "haloTargetID": None}


class Gifted:
    """What they do. Goes before nourish.Fed."""
    def begin(self):
        super().begin()
        self.won = 0.0  # how much of this Super kills have given back

    def gift(self, what):
        """The numbers of an effect, if he has unlocked a talent with it; otherwise None."""
        import roster  # which imports this module
        owner = self.traits.owner
        for n, one in enumerate(roster.talents(owner), 1):
            if what in one["does"] and self.traits.usable and self.traits.talent(owner, n):
                return one["does"][what]
        return None

    def infested(self, monster):
        """Whether his nanites are around this enemy."""
        import threads
        mark = threads.marked.get(self.session.avatar_id, {}).get(monster)
        return bool(mark) and self.now <= mark[2]

    def always(self, monster):
        more = self.gift("marked") if self.infested(monster) else None
        return super().always(monster) + (more["harm"] if more else 0.0)

    @property
    def guard(self):
        more = self.gift("wild") if self.wild else None
        return more["guard"] if more else 0.0

    def do_thread(self, rule, spot, skill, key):
        if not rule["after"]:  # with that it comes here once more
            if more := self.gift("threads"):
                rule = {**rule, **{name: rule[name] * (1 + more["stronger"]) for name in ("damage", "heal")}}
            if rule["mark"] and (more := self.gift("marked")):
                rule = {**rule, "mark": rule["mark"] + more["longer"]}
        super().do_thread(rule, spot, skill, key)

    def drew(self, count):
        super().drew(count)
        if count and (more := self.gift("threads")):
            self.feed(more["feeds"] * count)

    def feed(self, more):
        was = self.wild
        super().feed(more)
        if self.wild and not was and (gift := self.gift("wild")) and gift["overshield"]:
            self.traits.shield(self.grown(gift["overshield"], self.swarms()[1]), gift["seconds"])

    def swarms(self):
        """(the rule of his swarms, the ability that it belongs to), whether it is on or not."""
        for place, rules in self.rules.items():
            for rule in rules:
                if rule["do"] == "swarm":
                    return rule, next((one for one in self.skills.own if self.place(one) == place), None)
        return None, None

    def farther(self):
        more = self.gift("swarm")
        return super().farther() + (int(more["bounces"]) if more else 0)

    def harder(self, before):
        more = self.gift("swarm")
        return super().harder(before) * (1 + more["stronger"] if more else 1.0) ** before

    def killed(self, monster, how):
        infested = self.infested(monster)
        super().killed(monster, how)
        if (isinstance(how, int) or infested) and (more := self.gift("kills")):
            self.feed(more["bar"])
            self.do_energy({"of": "first", "share": more["energy"]}, None, None, None)
        if self.skills.form and not self.skills.leaving and (more := self.gift("blows")):
            share = min(more["kill"], more["most"] - self.won)
            if share > 0:
                self.won += share
                self.skills.prolong(share)

    def blown(self, hit):
        """A blow of his Super has hit these: nanites go on from there to somebody else, or to the same one if he is alone."""
        super().blown(hit)
        rule, skill = self.swarms()
        if not hit or not rule or not (more := self.gift("blows")) or not more["swarm"]:
            return
        rule = {**rule, "damage": rule["damage"] * more["swarm"]}
        first = next(iter(hit))
        if found := self.near(hit[first], rule["radius"], list(hit), 1):
            self.launch(rule, skill, found[0], self.farther(), hit[first], (first,))
        elif still := next((one for one in hit if self.spot(one)), None):  # from his hand
            self.launch(rule, skill, still, 0)

    def tick(self, now):
        super().tick(now)
        if self.won and not self.skills.form:
            self.won = 0.0
