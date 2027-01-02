"""Abilities of new characters (roster.py, docs/new-characters.md): put together from those of the game, with rules from character.json on top.

The client only has the code of the game's own skills, so the button always is one of those: what one sees and what it hits by itself comes from there.
What else happens is up to the server. Two things can be done here:
- an ability of another character ("use") keeps the rules of that one's kit, but not his talents, passive or Weapon Mastery;
- a rule ("rules") says when something happens, and what: {"when": "cast", "do": "field", "radius": 6, "seconds": 15, "guard": 0.5}."""
import math

import abilities
import kits
import own_talents
import roster
import threads

PASSIVE = "passive"  # the fourth part: only rules, for what he does with his weapons
LEAD = 0.08  # seconds that a hit of ours is sent early: the server counts in steps of 0.1, and the picture of it needs 0.05 more. Measured
PLACES = {"first": "activeSkill_1", "second": "activeSkill_2", "super": "superAbility", "melee": "activeSkill_3"}
BUTTONS = PLACES["first"], PLACES["second"], PLACES["melee"]  # where an ability can be that the game has on another button (roster.moved)
WHEN = "cast", "hit", "kill"
WEAPON = "shot", "kill", "weak"  # of the passive: a hit, whoever falls to a weapon, and only to a hit of a weak point
AT = "self", "target", "ahead"
CURVE = "@104_a1_02"  # how what a rule does grows with the level of its ability: like the numbers of the game (as for Osiris)
AHEAD, EVERY, REST = 10.0, 0.5, 1.2  # metres; seconds between two looks who is in a field, and how long it still counts after one
SHARES = "guard", "harm", "guns", "pace", "reloads", "rate"  # Traits.favor. harm: with everything, guns: only with weapons
TRAIL, PIECE, CHEST = 0.05, 0.15, 1.2  # OURS: seconds between two pictures of what flies, and how long each is there; metres over the ground
# do: {what it needs or can have: (least, most, what it is if left out; None: it has to be there)}
METRES, SECONDS, SHARE = (0.5, 30.0, 6.0), (0.1, 60.0, None), (0.0, 0.9, 0.0)
DAMAGE, HEALTH = (0.0, 5000.0, None), (0.0, 5000.0, 0.0)
DO = {
    "blast": {"damage": DAMAGE, "radius": METRES, "visualScale": (0.25, 2.0, 1.0)},  # hurts everybody there
    "pull": {"radius": METRES},  # brings them together
    "hold": {"radius": METRES, "seconds": SECONDS},  # they can do nothing
    "heal": {"amount": (0.0, 5000.0, None)},
    "overshield": {"amount": (0.0, 5000.0, None), "seconds": SECONDS},
    "energy": {"share": (0.0, 1.0, None)},  # of one use of the ability "of"
    "boost": {"seconds": SECONDS, **dict.fromkeys(SHARES, SHARE)},  # for himself
    "field": {"radius": METRES, "seconds": SECONDS, "every": (0.2, 10.0, 1.0), "damage": HEALTH, "heal": HEALTH, "lingers": (0.0, 30.0, 0.0), **dict.fromkeys(SHARES, SHARE)},
    # field, shares: for who is in it, and so many seconds longer once he has left it
    "throw": {"damage": DAMAGE, "speed": (5.0, 100.0, 30.0), "range": (2.0, 60.0, 25.0), "width": (0.2, 5.0, 1.5), "delay": (0.0, 2.0, 0.2)},
    # after so many seconds something flies out of his hand, to the first one on the line that he looks along, or as far as it goes. The rules for "hit" follow
    "thread": {"mark": (0.0, 30.0, 0.0), "damage": HEALTH, "heal": HEALTH, "seconds": SECONDS, "every": (0.2, 5.0, 0.3), "range": (2.0, 60.0, 25.0), "angle": (5.0, 180.0, 60.0),
               "most": (1.0, 8.0, 3.0), "repair": (1.0, 30.0, 5.0), "stacks": (1.0, 10.0, 5.0)},
    # "look" joins his right hand to whoever is in front of him, enemies and allies apart (most of each, angle: the whole cone), and again and again something goes
    # along it: damage for an enemy; for an ally one more "stack" of healing each second, for "repair" seconds from the last one.
    # after: all of it begins so many seconds after the button. hand, eye: where "look" begins, if not at the hand that the client knows of:
    # metres to his right, up and ahead from his feet, and the same for who plays in first person
    "ricochet": {"bounces": (1.0, 8.0, 3.0), "radius": (1.0, 30.0, 12.0), "damage": DAMAGE, "speed": (5.0, 100.0, 25.0), "overshield": HEALTH,
                 "seconds": (0.1, 60.0, 6.0)},  # from who was hit on to the next one, each of them once; overshield: for him, for each hit, the first one too
    "reload": {"share": (0.0, 1.0, 1.0)},  # bullets go from the reserve into the weapon in his hand: this share of its magazine
    "swarm": {"damage": DAMAGE, "every": (0.2, 5.0, 0.5), "uses": (0.0, 100.0, 10.0), "bounces": (0.0, 5.0, 1.0), "radius": (1.0, 30.0, 12.0), "speed": (5.0, 100.0, 40.0)},
    # on with one use and off with the next one: what he hits with a weapon gets nanites besides, if his passive has a bar (nourish.py)
    "bubble": {"seconds": SECONDS, "life": (1.0, 100000.0, None)},  # the round barrier of Jolder's Super: it stops bullets
}
SHOWN = {"after": (0.0, 10.0, 0.0), "rise": (0.0, 10.0, 0.0), "size": (0.1, 5.0, 1.0)}  # of "look": seconds until it is seen, metres over the spot, and how big
MOST = 8  # rules of one ability


def check(rules, name, moments=WHEN):
    """The rules of an ability, complete; ValueError says what is wrong."""
    if not isinstance(rules, list) or len(rules) > MOST:
        raise ValueError(f"{name}: rules have to be a list of at most {MOST}")
    made = []
    for n, rule in enumerate(rules, 1):
        where = f"{name}, rule {n}"
        if not isinstance(rule, dict) or rule.get("when") not in moments or not isinstance(rule.get("do"), str) or rule["do"] not in DO:
            raise ValueError(f"{where}: when has to be one of {', '.join(moments)}, and do one of {', '.join(DO)}")
        fields, extra = DO[rule["do"]], {"at", "look", "of", "near"} | ({"hand", "eye"} if rule["do"] == "thread" else set())
        if unknown := rule.keys() - {"when", "do", "again"} - fields.keys() - extra - SHOWN.keys():
            raise ValueError(f"{where}: unknown: {', '.join(sorted(unknown))}")
        done = {"when": rule["when"], "do": rule["do"], "at": rule.get("at", "self" if rule["when"] == "cast" else "target"), "look": rule.get("look"),
                "of": rule.get("of", "first" if name == PASSIVE else name), "again": rule.get("again", 0.0)}
        if done["at"] not in AT or done["at"] == "target" and rule["when"] == "cast":
            raise ValueError(f"{where}: at has to be one of {', '.join(AT)}, and a cast has no target")
        if done["do"] in ("throw", "thread") and rule["when"] != "cast":
            raise ValueError(f"{where}: a {done['do']} begins with a cast")
        if done["do"] == "ricochet" and rule["when"] == "cast":
            raise ValueError(f"{where}: a ricochet begins at somebody who was hit")
        if done["look"] is not None and not isinstance(done["look"], str) or done["of"] not in PLACES:
            raise ValueError(f"{where}: look has to be the name of an effect, and of one of {', '.join(PLACES)}")
        for field in extra & rule.keys() & {"hand", "eye"}:
            if not isinstance(rule[field], list) or len(rule[field]) != 3 or any(type(one) not in (int, float) or not -3 <= one <= 3 for one in rule[field]):
                raise ValueError(f"{where}: {field} has to be three numbers from -3 to 3: metres to his right, up and ahead")
            done[field] = [float(one) for one in rule[field]]
        for field, (least, most, usual) in {**fields, **SHOWN, "again": (0.0, 600.0, 0.0), "near": (0.0, 50.0, 0.0)}.items():
            value = rule.get(field, usual)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not least <= value <= most:
                raise ValueError(f"{where}: {field} has to be a number from {least:g} to {most:g}")
            done[field] = float(value)
        if done.get("mark") and done["look"] != threads.NANITES:
            raise ValueError(f"{where}: mark needs \"look\": \"{threads.NANITES}\"")
        made.append(done)
    return made


class Made:
    """Goes before the class of the kit (of): that one goes on as it is."""
    def begin(self):
        super().begin()
        self.guests = {}  # ability -> the kit whose rules it has
        self.rules = {}  # ability -> its rules
        for name, one in self.parts.items():
            if name == PASSIVE:
                self.rules[PASSIVE] = one["rules"]
                continue
            self.rules[PLACES[name]] = one["rules"]
            if one["use"] != self.role:
                self.guests[PLACES[name]] = self.guest(one["use"], PLACES[name], PLACES[one.get("take", name)])

    def guest(self, whose, here, there):
        """here: where the character has the ability, there: where its owner has it, whose rules ask for that."""
        # It keeps the energy of its passive for itself: its rules count with it, and the client has no button for it (Kit.show)
        made = kits.KITS.get(whose, kits.Kit)(As(self.traits, whose))
        made.there = there
        if here != there:
            made.place = lambda skill: there if (place := self.place(skill)) == here else place
        return made

    def said(self, place, what, usual):
        """What character.json says of the ability that is there."""
        return next((one.get(what, usual) for name, one in self.parts.items() if PLACES.get(name) == place), usual)

    def plain(self, place):
        """Whether what the kit does besides, when this one is used, stays away."""
        return self.said(place, "plain", False)

    # ---- the rules of an ability that is of somebody else ----
    def cast(self, skill, place):
        if self.said(place, "blank", False):  # it is all ours: nothing of the kit comes with it
            space = self.session.spaceno

            def impact():
                if not self.fight.dead and self.session.spaceno == space and self.traits.kit is self:
                    self.happens("cast", skill, place, None)
            if delay := self.said(place, "impactDelay", 0.0):
                self.later(max(0.0, delay - LEAD), impact)
            else:
                impact()
            return
        games = roster.games(skill)  # the rules of a kit know the numbers of the game
        if guest := self.guests.get(place):
            guest.casts[games] += 1
            if not self.plain(place):
                guest.cast(games, guest.there)
        else:
            self.casts[games] += games != skill
            if not self.plain(place):
                super().cast(games, place)
        self.happens("cast", skill, place, None)

    def blow(self, skill):
        if self.said(PLACES["super"], "blank", False):
            return
        if guest := self.guests.get(PLACES["super"]):
            guest.blow(skill)
        else:
            super().blow(skill)

    def ability(self, monster, skill, spell):
        place, games = self.place(skill), roster.games(skill)
        guest = self.guests.get(place)
        return self.said(place, "power", 1.0) * (guest.ability(monster, games, spell) if guest else super().ability(monster, games, spell))

    def landed(self, monster, skill, spell, base):
        place = self.place(skill)
        if guest := self.guests.get(place):
            guest.last = self.now
            guest.landed(monster, roster.games(skill), spell, base)
        else:
            super().landed(monster, roster.games(skill), spell, base)
        self.happens("hit", skill, place, self.spot(monster), monster)

    def killed(self, monster, how):
        super().killed(monster, roster.games(how))
        place = self.place(how) if isinstance(how, int) else None
        if guest := self.guests.get(place):
            guest.killed(monster, roster.games(how))
        if place:
            self.happens("kill", how, place, self.spot(monster), monster)
        elif isinstance(how, str):  # a weapon
            for when in ("kill", "weak") if self.traits.weak else ("kill",):
                self.happens(when, None, PASSIVE, self.spot(monster), monster)

    def struck(self, monster, weapon, weak, amount, pellets):
        super().struck(monster, weapon, weak, amount, pellets)
        self.happens("shot", None, PASSIVE, self.spot(monster), monster)

    def placed(self, skill, spot, yaw):
        for one in self.guests.values():
            one.placed(skill, spot, yaw)
        super().placed(skill, spot, yaw)

    def absorb(self, damage):
        for one in self.guests.values():  # what it puts up catches hits, such as the dome of Jolder's Super
            damage = one.absorb(damage)
        return super().absorb(damage)

    def tick(self, now):
        super().tick(now)
        for one in self.guests.values():
            one.tick(now)

    # ---- our own rules ----
    def happens(self, when, skill, place, target, monster=None):
        if self.deep:  # what a rule does is no reason for another one
            return
        for n, rule in enumerate(self.rules.get(place, ())):
            spot = {"self": lambda: self.session.position, "ahead": lambda: self.before(AHEAD), "target": lambda: target}[rule["at"]]()
            if rule["when"] == when and spot is not None and (not rule["near"] or self.near(self.session.position, rule["near"])) and (not rule["again"] or self.cooled(("rule", place, n), rule["again"])):
                if rule["do"] == "ricochet":
                    self.ricochet(rule, monster, skill)
                    continue
                getattr(self, "do_" + rule["do"])(rule, tuple(spot), skill, (place, n))
                if rule["look"] and rule["do"] not in ("field", "bubble", "throw", "thread"):
                    Made.picture(self, rule, spot)

    def picture(self, rule, spot):
        """Its picture. One that comes later is where he is by then, if it is about him."""
        space, size = self.session.spaceno, rule.get("visualScale", 1.0) * rule["size"]

        def seen():
            if self.session.spaceno == space and not self.fight.dead:
                x, y, z = self.session.position if rule["at"] == "self" else spot
                self.scenery.flash(rule["look"], (x, y + rule["rise"], z), size=size)
        if rule["after"]:
            self.later(rule["after"], seen)
        else:
            self.scenery.flash(rule["look"], (spot[0], spot[1] + rule["rise"], spot[2]), size=size)

    def grown(self, amount, skill):
        """A number of a rule at the level of its ability."""
        if skill is None:  # the passive has no levels
            return amount
        first = abilities.number(CURVE, 1)
        return amount * abilities.number(CURVE, self.session.relics.level(skill)) / first if first else amount

    def flies(self, look, start, end, speed):
        """Something is seen on its way from one place to the other. Returns how many seconds it takes."""
        takes = math.dist(start, end) / speed
        yaw = math.atan2(end[0] - start[0], end[2] - start[2])  # a knife flies with its point first
        for n in range(int(takes / TRAIL) + 1 if look else 0):
            part = min(1.0, n * TRAIL / takes) if takes else 1.0
            at = tuple(a + (b - a) * part for a, b in zip(start, end))
            self.later(n * TRAIL, lambda at=at: self.scenery.flash(look, at, PIECE, yaw=yaw))
        return takes

    def do_throw(self, rule, spot, skill, key):
        def lets_go():
            x, y, z = self.session.position
            start, end = (x, y + CHEST, z), self.before(rule["range"])
            found = [one for one in self.ahead(rule["range"], rule["width"]) if self.spot(one)]
            goal = min(found, key=lambda one: math.dist(self.spot(one), start), default=None)
            x, y, z = self.spot(goal) if goal else end

            def there():
                if goal and (now := self.spot(goal)):
                    self.strike(goal, self.grown(rule["damage"], skill), skill, skill)
                    self.happens("hit", skill, key[0], now, goal)
            self.later(self.flies(rule["look"], start, (x, y + CHEST, z), rule["speed"]), there)
        self.later(rule["delay"], lets_go)

    def ricochet(self, rule, monster, skill):
        """What he has thrown flies on from this enemy to the nearest one that it has not hit. One throw does so once, however many it hits at first."""
        if not self.once(("ricochet", id(rule)), skill):
            return
        hit, high = [monster], lambda spot: (spot[0], spot[1] + CHEST, spot[2])

        def shield():
            if rule["overshield"]:
                self.traits.shield(self.grown(rule["overshield"], skill), rule["seconds"])

        def on(spot):
            if len(hit) > rule["bounces"] or not (found := self.near(spot, rule["radius"], hit, 1)):
                return
            goal, start = found[0], high(spot)
            hit.append(goal)
            end = high(self.spot(goal))
            takes = self.flies(rule["look"], start, end, rule["speed"])

            def there():
                now = self.spot(goal) or spot  # who is gone by then is not hit, but it flies on from there
                self.strike(goal, self.grown(rule["damage"], skill), skill, skill)
                shield()
                on(tuple(now))
            self.later(takes, there)
        shield()
        on(tuple(self.spot(monster)))

    def do_blast(self, rule, spot, skill, key):
        self.blast(spot, rule["radius"], self.grown(rule["damage"], skill), skill, skill)

    def do_pull(self, rule, spot, skill, key):
        self.draw(spot, rule["radius"])

    def do_hold(self, rule, spot, skill, key):
        for monster in self.near(spot, rule["radius"]):
            self.hold(monster, rule["seconds"])

    def do_heal(self, rule, spot, skill, key):
        self.heal(self.grown(rule["amount"], skill))

    def do_overshield(self, rule, spot, skill, key):
        self.traits.shield(self.grown(rule["amount"], skill), rule["seconds"])

    def do_energy(self, rule, spot, skill, key):
        of = next((one for one in self.skills.own if self.place(one) == PLACES[rule["of"]]), None)
        if of:
            self.skills.refund(of, rule["share"])

    def do_reload(self, rule, spot, skill, key):
        self.refill(rule["share"])

    def do_boost(self, rule, spot, skill, key):
        self.traits.favor(key, rule["seconds"], **{name: rule[name] for name in SHARES if rule[name]})

    def do_field(self, rule, spot, skill, key):
        until = self.now + rule["seconds"]
        self.fields = [one for one in self.fields if getattr(one[3], "key", None) != key]  # the next one takes the place of the last
        shares = {name: rule[name] for name in SHARES if rule[name]}

        def inside():
            for one in self.party(rule["radius"], spot):
                one.favor(key, max(rule["lingers"], min(REST, max(0.0, until - self.now))), **shares)

        def works():
            if rule["damage"]:
                self.blast(spot, rule["radius"], self.grown(rule["damage"], skill), skill, skill)
            if rule["heal"]:
                for one in self.party(rule["radius"], spot):
                    one.session.combat.heal(self.grown(rule["heal"], skill))
        inside.key = works.key = key
        if shares:
            inside()
            self.every(EVERY, rule["seconds"], inside)
        if rule["damage"] or rule["heal"]:
            self.every(rule["every"], rule["seconds"], works)
        if rule["look"]:
            self.scenery.effect(key, rule["look"], spot, rule["seconds"])

    def cone(self, rule, all_of):
        """Who of them, [(who, where)], is in front of him, the nearest first. He looks along the ground, so how high they are only counts for how far."""
        here, yaw, found = self.session.position, self.session.yaw, []
        for who, spot in all_of:
            x, z = spot[0] - here[0], spot[2] - here[2]
            aside = abs((math.atan2(x, z) - yaw + math.pi) % (2 * math.pi) - math.pi) if x or z else 0.0
            if (away := math.dist(here, spot)) <= rule["range"] and aside <= math.radians(rule["angle"]) / 2:
                found.append((away, who))
        return [who for _, who in sorted(found, key=lambda one: one[0])[:int(rule["most"])]]

    def do_thread(self, rule, spot, skill, key):
        if rule["after"]:  # not before his hands are out
            place = self.session.spaceno
            self.later(rule["after"], lambda: self.fight.dead or self.session.spaceno != place or self.traits.kit is not self or
                       self.do_thread({**rule, "after": 0.0}, spot, skill, key))
            return
        begins = rule.get("eye") if getattr(self.session, "first_person", False) and "eye" in rule else rule.get("hand")
        until, space, tied, mending = self.now + rule["seconds"], self.session.spaceno, {}, {}
        for one in [one for one in self.fields if getattr(one[3], "key", None) == key]:  # the next one takes the place of the last
            self.fields.remove(one)
            getattr(one[3], "over", lambda: None)()

        def gone():
            return self.fight.dead or self.session.spaceno != space or self.traits.kit is not self

        def untie(whom=None):
            for who in list(tied) if whom is None else [who for who in whom if who in tied]:
                if not tied.pop(who):
                    continue
                if rule["look"] == threads.NANITES:
                    threads.untie(self.session, key, who)
                else:
                    self.scenery.link(f"{key[0]}_{key[1]}_{who.decode()}", "", who, 0.0)

        def pulse():
            if gone() or self.now >= until - 0.01:
                if rule["mark"] and not gone():
                    for enemy in [enemy for enemy in self.foes() if enemy.eid in tied]:
                        threads.mark(self.session, enemy.eid, lambda enemy=enemy: enemy.pos if self.session.spaceno == space and
                                     any(one.eid == enemy.eid for one in self.foes()) else None, rule["mark"])
                untie()
                return
            enemies = self.cone(rule, [(enemy.eid, enemy.pos) for enemy in self.foes()])
            allies = self.allies(rule["range"])
            friends = self.cone(rule, [(one, one.session.position) for one in allies])
            if rule["heal"] and not self.allies(math.inf):  # OURS: who plays alone mends himself, if there is an enemy to draw on
                mended = [self.traits] if enemies else []
            else:
                mended = friends if rule["heal"] else []
            now = [*enemies, *[one.session.avatar_id for one in friends if rule["heal"]]]
            untie([who for who in tied if who not in now])
            where = {enemy.eid: lambda enemy=enemy: enemy.pos for enemy in self.foes()} | {one.session.avatar_id: lambda one=one: one.session.position for one in friends}
            for who in now:
                if who not in tied:
                    tied[who] = bool(rule["look"])
                    if rule["look"] == threads.NANITES:
                        threads.tie(self.session, key, who, where[who], until - self.now)
                    elif rule["look"]:
                        self.scenery.link(f"{key[0]}_{key[1]}_{who.decode()}", rule["look"], who, until - self.now, **({"begins": begins} if begins else {}))
            for who in enemies if rule["damage"] else ():
                self.strike(who, self.grown(rule["damage"], skill), skill, skill)
            self.drew(len(enemies))
            for one in mended:
                count, last = mending.get(one.session.avatar_id, (0, 0.0))[:2]
                mending[one.session.avatar_id] = (min(int(rule["stacks"]), (count if last > self.now else 0) + 1), self.now + rule["repair"], one)

        def mend():
            for who, (count, last, one) in list(mending.items()):
                if last + 0.01 < self.now or self.session.spaceno != space or one.session.combat.dead:
                    del mending[who]
                else:
                    one.session.combat.heal(self.grown(rule["heal"], skill) * count)
        pulse.key = mend.key = key
        pulse.over = untie
        pulse()
        self.every(rule["every"], rule["seconds"] + rule["every"], pulse)  # once more at the end, to untie everybody
        if rule["heal"]:
            self.every(1.0, rule["seconds"] + rule["repair"], mend)

    def drew(self, count):
        """So many enemies have lost something to his threads."""

    def blown(self, hit):
        """A blow of his Super (roaming.py) has hit these: {enemy: where he was}."""

    def do_swarm(self, rule, spot, skill, key):
        """Only with a bar (nourish.Fed)."""

    def do_bubble(self, rule, spot, skill, key):
        self.barrier(key, 1, spot, rule["seconds"], self.grown(rule["life"], skill), "e07327")


class As:
    """The traits of the player as the kit of somebody else sees them: its own character, without any talent, trait or step of his."""
    mastery = prime = 0

    def __init__(self, traits, role):
        vars(self).update(real=traits, role=role)

    def __getattr__(self, name):
        return getattr(self.real, name)

    def __setattr__(self, name, value):  # what a kit keeps there is his
        setattr(self.real, name, value)

    def level(self, place):
        return 0

    def talent(self, role, which):
        return False

    trait = talent


def of(traits, parts):
    """The kit of a character whose abilities are put together. parts: {"super": {"use": "h204", "rules": [...], "cooldown": None}}"""
    if "bar" in parts.get(PASSIVE, {}):  # his own passive, so nothing of that of the kit's character, and no spirits
        import nourish  # which needs this module
        gifts = (own_talents.Gifted,) if roster.talents(traits.owner) else ()
        return type("Fed", (*gifts, nourish.Fed, Made, kits.Kit), {"parts": parts})(traits)
    kit = kits.KITS.get(traits.role, kits.Kit)
    return type(kit.__name__, (Made, kit), {"parts": parts})(traits)
