"""The sword of the Bridge and the Deathsingers in Crota's End. docs/crota.md

The Deathsingers, for a team or one player: the runes, the locks, the Chalice, the choir. This is the harder form (200607):

A Knight with a rune over his head leaves it when he dies. Who carries it sees the same rune at a lock, among others, and shoots it: the lock opens.
The first lock is that of the Chalice. Behind three others, in rooms, there are Wizards of the choir, whom only a sword hurts. After them Ir Yut can be hurt.

From the level script: the Knights, the runes, the locks with three runes each, the doors, the rooms and who is in them. From videos and the wiki
(issue 358): the order, and that all three Wizards have to die within ten seconds, by three players with three swords. Ours: a team that is too small for
that has fewer rooms at once, one player alone has one after the other without a clock. A mark shows the lock, and a wrong rune costs nothing.

In the normal form (200603) each of the four chains of the Chalice has one rune, and its Knight; each room has only the right rune."""
import itertools
import math
import random
import re
import time

import combat
import crota
import lines
import missions
import strikes

KNIGHT, SINGER = "CE_Hive_Knight_Cleaver_RuneKnight_Head", "CE_Hive_Wizard_Default_lv3_Elite"
CHAIN, SHOT, RUNE, DOOR = "HiveRuneChain", "HiveRuneDestructible", "HiveCollectRune", "FilterDoor"  # their Type in the level script
SMALL = ("符文锁链左1", "符文锁链左2", "符文锁链右1", "符文锁链右2")  # the chains around the Chalice; each of the others belongs to a room
BIG = re.compile(r"过滤门大\d$")  # and their doors
GUARD = "守卫圣杯合唱巫师"  # the Wizard beside the Chalice
ROOMS = 3  # how many of the seven rooms he has to open
AT, WIDE = 5.0, 16.0  # metres from a chain to its runes, and to its doors
PICK = 84  # InteractData: the button of things that one picks up. The client has no number for the runes
CUT = 0.25  # of a Wizard's or shielded Knight's health: what a light blow of the sword costs it
LONGEST = 1800.0  # seconds, then it goes on without the choir: nobody is stuck
MARK = {"GuideUI_visible": 1, "GuideUI_style": 1, "GuideUI_offset": [0, 2.0, 0]}


def locks(things):
    """The gate of the Chalice and the seven rooms, as {"chains", "shots", "doors", "singer"} with keys of the level script."""
    def all_of(kind):
        return {key: tuple(missions.place(thing)) for key, thing in things.items() if thing["Type"] == kind}

    chains, shots, doors = all_of(CHAIN), all_of(SHOT), all_of(DOOR)
    singers = {key: tuple(missions.place(thing)) for key, thing in things.items() if thing.get("PrefabID") == SINGER and crota.name(thing) != GUARD}
    found = [[key for key in chains if crota.name(things[key]) in SMALL]] + [[key] for key in chains if crota.name(things[key]) not in SMALL]
    whose = {key: min(chains, key=lambda chain: math.dist(chains[chain], spot)) for key, spot in (shots | doors).items()}
    whose |= {key: found[0][0] for key in doors if BIG.match(crota.name(things[key]))}
    out = []
    for group in found:
        spot = chains[group[0]]
        out.append({"chains": group, "spot": spot,
                    "shots": [key for key in shots if whose[key] in group and math.dist(shots[key], chains[whose[key]]) < AT],
                    "doors": [key for key in doors if whose[key] in group and math.dist(doors[key], chains[whose[key]]) < (WIDE if len(group) == 1 else 2 * WIDE)],
                    "singer": None if len(group) > 1 else min(singers, key=lambda key: math.dist(singers[key], spot))})
    return out


CLOCK = "irYutDamage"
# How long one can hurt her. In a live run "Defeat Ir Yut." stood on the left for 30 to 50 seconds (docs/crota.md). Ours: one alone has 120, two have 60
WINDOW = 40.0
# MessageData: "The Shield Singers' song has abated. Ir Yut is about to become vulnerable.", "Ir Yut is vulnerable.", "Ir Yut summons shades to protect her.",
# "Ir Yut summons the Shield Singers again."
ABATED, VULNERABLE, SHADES, AGAIN = "gt02060", "gt02061", "gt02062", "gt02063"
SOON = 3.0  # seconds from "about to become vulnerable" until she is. Ours
ZEALOT = re.compile("_Shinka_IMP")  # "Defeat the Shinka Zealots." (the client's words): they begin each further round
DEATHSONG, SINGS = "gt02064", 10.0  # "The Shield Singers chant the Deathsong.", and its seconds (videos)
INSIDE = 12.0  # metres from the Wizard's place: who is so near is in the room. Ours


def clear_clock(session):
    """Only once: she dies, and then the next step begins. The client reports an error for a line that is not there. The guests get it from the host (Crew.set)."""
    if CLOCK in session.crew.lines:
        session.set_attr(session.avatar_id, ["Task_taskUIControlNodes", CLOCK], None)


def tell(session, message):
    for player in session.crew.members():
        player.entity_call("ShowTipsByMessageID", message, eid=player.avatar_id)


class Rounds:
    """Ir Yut's fight. One can hurt her for some time. At half health two shades protect her, and the time goes on. When it is over and she lives, she
    summons the Shield Singers again: first two Shinka Zealots, then the runes, the swords and the Wizards once more. That goes on until she is dead."""
    def __init__(self, acts):
        self.acts, self.session, self.step, self.boss = acts, acts.session, acts.step, acts.session.fight[0]
        self.vulnerable, self.turn, self.zealots = False, 0, set()
        self.open()

    @property
    def over(self):
        session = self.session
        return (session.acts is not self.acts or self.acts.step is not self.step or session.fight[:1] != [self.boss]
                or session.monsters.get(self.boss, 0) <= 0 or session.strikes.over)

    def shield(self):
        """She cannot be hurt while they sing, and while a shade is there."""
        self.session.strikes.protect(self.session.enemies.find(self.boss), not self.vulnerable or bool(self.acts.guards))

    def open(self):
        session = self.session
        self.vulnerable, self.turn = True, self.turn + 1
        self.shield()
        tell(session, VULNERABLE)
        seconds, turn = WINDOW * max(3 / len(session.crew.members()), 1.0), self.turn
        strikes.objective(session, CLOCK, Song.TITLE, "Defeat Ir Yut before the Shield Singers return.", 0, 1, False, seconds=seconds)
        session.later(seconds, session.step, lambda: self.turn == turn and self.close())

    def close(self):
        """The time is over."""
        if self.over:
            return
        session = self.session
        clear_clock(session)
        self.vulnerable = False
        self.shield()
        tell(session, AGAIN)
        before = set(session.helpers)
        session.reinforce(self.step["zealots"])
        self.zealots = set(session.helpers) - before
        self.acts.duel = Song(session, self.step["choir"], self)
        turn = self.turn
        session.later(LONGEST, session.step, lambda: self.turn == turn and self.silent())

    def gone(self, monster):
        """An enemy is dead. Returns whether he was the last of those with whom the round begins."""
        if monster not in self.zealots:
            return False
        self.zealots.discard(monster)
        return not self.zealots

    def silent(self):
        """The Wizards are dead."""
        if self.over or self.vulnerable:
            return
        song, self.acts.duel = self.acts.duel, None
        if song:
            song.leave()
        self.turn += 1
        turn = self.turn
        tell(self.session, ABATED)
        self.session.later(SOON, self.session.step, lambda: self.turn == turn and not self.over and self.open())


def story(plan, things):
    """The fights without those who belong to the song, and the song before Ir Yut's fight."""
    plan = crota.ir_yut(plan, things)
    boss = next(at for at, step in enumerate(plan) if step.get("enemies") and step["enemies"][0][0] == crota.WIZARD)
    crew = {kind: [enemy for step in plan for enemy in step.get("enemies", ()) if enemy[0] == kind] or [  # the list of the normal form leaves them out
        (kind, tuple(missions.place(thing)), missions.turn(things, thing)) for thing in things.values() if thing.get("PrefabID") == kind] for kind in (KNIGHT, crota.BEARER)}
    zealots = [enemy for step in plan for enemy in step.get("enemies", ()) if ZEALOT.search(enemy[0])]
    steps = []
    for step in plan[:boss]:
        if "enemies" in step:
            left = [enemy for enemy in step["enemies"] if enemy[0] not in crew]
            if not left:
                steps.pop()  # the way to them
                continue
            step = {**step, "enemies": left}
        steps.append(step)
    way = steps.pop()  # to Ir Yut
    steps.append({"hold": LONGEST, "text": missions.GO, "at": locks(things)[0]["spot"], "waves": [], "lines": (),
                  "unmarked": True, "song": crew})
    return [*steps, way, {**plan[boss], "choir": crew, "zealots": zealots}, *plan[boss + 1:]]


class Sword:
    """The Bridge and the Deathsingers. One Enlightened player at a time carries the relic."""

    def lay(self, spot, safe=None):
        """safe: where the script has the one who left it. If nobody takes it for some time, it lies there: he may have died where nobody gets to. Ours"""
        self.sword = eid = self.session.create_in_space("InteractWeaponEntity", {
            **missions.ids(self.script, self.relic), "sunshinePrefabID": crota.RELIC, **MARK,
            **strikes.usable(crota.TAKE, 0, None, pickUpLiteTransformID=int(crota.FORM))}, spot)
        if safe:
            self.session.later(LIES, self.session.step, lambda: self.fetch(eid, safe))

    def fetch(self, eid, safe):
        if self.sword == eid and not self.own:
            self.session.remove_entity(eid)
            self.lay(safe)

    def take(self, who):
        if self.own or who not in self.cup.lit or self.cup.light and self.cup.who is who:
            return False
        self.holder = who
        self.own = strikes.arm(who, crota.FORM, self.sword, {"belongEtsName": self.script[self.relic]["script"],
                                                            "entityType": "InteractWeaponEntity", "entityKey": self.relic}, loaded=True)
        if self.own:
            self.session.set_props(self.sword, {"visible": False, "GuideUI_visible": 0})
        return bool(self.own)

    def strike(self, monster, hit, skill, who):
        """A blow with the sword."""
        if not self.own or self.holder is not who:
            return
        if self.holds(monster):  # without a hit: `struck` lets it through
            who.damage(monster, {}, CUT * crota.BLOWS[skill] * self.session.full[monster], how=skill)
        else:
            who.damage(monster, hit, crota.CUTS * crota.BLOWS[skill] * combat.growth(who.combat.level).get("baseHp", [100.0])[0], how=skill)

    def drop(self):
        """The sword and the light are gone."""
        eid, own, self.sword, self.own = self.sword, self.own, None, None
        if own:
            strikes.disarm(self.holder, crota.FORM, own)
        if eid in self.session.guids:
            self.session.remove_entity(eid)
        if own:
            self.cup.dim(self.holder)

    def bring(self, enemy):
        """Somebody comes. Returns who."""
        before = set(self.session.helpers)
        self.session.reinforce([enemy])
        return next((one for one in self.session.helpers if one not in before), None)

    def win(self, who):
        """There is no clash here."""

    lose = win


numbers = itertools.count(1)  # of the texts
SWORDS, ALONE, KNIGHTS = 5, 2, 45.0  # the Bridge: swords for a whole team, for one player alone (ours); seconds between two Knights for the totems (ours)
LIES = 90.0  # seconds that a sword lies where its bearer fell
GROWS, FADES = 3.0, 10.0  # seconds until the whole bridge is there, and until it is gone, if nobody keeps the plate. Ours
SAVE = 205  # InteractData: Interact_Save_Sword (UConst.HiveCrotaMiscEnum)


class Blade(Sword):
    """One of the swords of the Bridge."""
    def __init__(self, bridge, relic, spot, safe=None):
        self.session, self.script, self.cup, self.relic, self.home = bridge.session, bridge.script, bridge.cup, relic, safe or spot
        self.sword = self.own = self.guard = None  # guard: the Gatekeeper that came for it
        self.false = False  # it kills who carries it across (swordsigns.Signs)
        self.holder, self.ready = bridge.session, False  # ready: he is dead, and it can go to a pedestal
        self.lay(spot, safe)

    def holds(self, monster):
        enemy = self.session.enemies.find(monster)
        return enemy and enemy.prefab_id == crota.GATEKEEPER

    def back(self):
        """Who had it is dead: it lies where the one came from who left it."""
        self.drop()
        self.lay(self.home)


class Told:
    """What stands on the left of the screen in a part of the raid: each player sees what he can do next. Ours"""
    NODE, TITLE, told = lines.ALONE + "Swords", "The Bridge", None  # told: player -> what he sees

    def watch(self):
        """What they have and what is there change in many places, so this looks by itself."""
        if self.told is None:
            self.told, self.nodes = {}, {}  # nodes: player -> the node of his line
        totems = self.session.acts.totems
        for player in () if totems and totems.line else self.session.crew.members():  # the newest line hides the others, and that one is about their lives
            text, done, total = self.next(player)
            if self.told.get(player) != (text, done):
                self.hush(player)
                self.told[player], self.nodes[player] = (text, done), f"{self.NODE}{next(numbers)}"  # the client does not show another text in the same node
                player.crew.later(strikes.objective, player, self.nodes[player], self.TITLE, text, done, total)
        self.session.later(0.5, self.session.step, self.watch)

    def again(self):
        """Another line has hidden these, and the client does not show them again by itself when it goes."""
        if self.told:
            self.told.clear()

    def hush(self, player):
        """His line goes."""
        if node := self.nodes.pop(player, None):
            player.crew.later(player.set_attr, player.avatar_id, ["Task_taskUIControlNodes", node], None)

    def quiet(self):
        for player in self.session.crew.members():
            self.hush(player)


class Gatekeepers(Told):
    """The last of them on the Bridge. Whoever touches the Chalice makes the whole team Enlightened, and then everybody can take a sword."""
    def __init__(self, session, cup, spot, relics, guards):
        self.session, self.script = session, missions.script(session.dungeon)
        self.cup = crota.Chalice(session, cup)
        self.cup.lay(spot)
        self.blades = [Blade(self, relic, tuple(missions.place(self.script[relic]))) for relic in relics[:max(1, len(session.crew.members()))]]
        self.left = {self.bring(guard) for guard in guards}
        self.total = len(self.left)
        self.watch()

    def next(self, player):
        text = ("Kill the last Gatekeepers. Only a sword hurts them." if self.held_by(player) else "Take a sword from a pedestal." if player in self.cup.lit else
                "Touch the Chalice. It gives its light to the whole team.")
        return text, self.total - len(self.left), self.total

    bring = Sword.bring
    win = lose = Sword.win

    def held_by(self, who):
        return next((blade for blade in self.blades if blade.own and blade.holder is who), None)

    def use(self, eid, who):
        if self.held_by(who) or who.combat.dead:
            return
        if eid == self.cup.eid:  # nobody carries this one
            for one in self.session.crew.standing():
                if one not in self.cup.lit:
                    self.cup.lit.append(one)
                    one.leviathan.buff(one.avatar_id, crota.LIGHT)
        for blade in self.blades:
            if eid == blade.sword:
                blade.take(who)

    def holds(self, monster):
        return self.blades[0].holds(monster) if self.blades else False

    def strike(self, monster, hit, skill, who):
        if blade := self.held_by(who):
            blade.strike(monster, hit, skill, who)

    def gone(self, enemy):
        if enemy.eid in self.left:
            self.left.discard(enemy.eid)
            if not self.left:
                self.session.held()

    def dead(self, who):
        if blade := self.held_by(who):
            blade.back()
        elif who in self.cup.lit:
            self.cup.dim(who)

    def leave(self):
        for blade in self.blades:
            blade.drop()
        self.cup.leave()
        self.quiet()


class Plate:
    """Somebody has to stay on the plate, on this side or over there (`moreUnitPosList` in the script), or the bridge goes, piece by piece, and comes again
    when somebody is there (https://www.youtube.com/watch?v=5_eodwoVrUU 5:08, dVvSBWIhogE 17:09). The client draws that and lets them fall
    (HiveGroupBridge). Who is alone, or the only one still on his feet, cannot keep it and cross, so then it stays. That and the seconds are ours."""
    def __init__(self, session, bridge, spots, range):
        self.session, self.bridge, self.spots, self.range = session, bridge, spots, range
        self.held, self.since, self.had = True, time.time(), 0.0  # since when it grows or goes, and how much of it was there then

    def there(self):
        """How much of it, 0 to 1."""
        passed = time.time() - self.since
        return min(1.0, self.had + passed / GROWS) if self.held else max(0.0, self.had - passed / FADES)

    def tick(self):
        up = self.session.crew.standing()
        held = len(up) < 2 or any(who.position and math.dist(who.position, spot) < self.range for who in up for spot in self.spots)
        if held != self.held:
            self.had, self.held, self.since = self.there(), held, time.time()
            self.session.acts.set(self.bridge, {**crota.BRIDGE, "beginChangeProgress": self.had, "maxChangeTime": GROWS if held else FADES,
                                                "enterActiveTime": self.since if held else 0.0, "leaveActiveTime": 0.0 if held else self.since})

    def leave(self):
        """The swords are over there: now it stays."""
        if (eid := self.session.acts.scene.get(self.bridge)) in self.session.guids:
            self.session.set_props(eid, {**crota.BRIDGE, "beginChangeProgress": self.there(), "maxChangeTime": GROWS, "enterActiveTime": time.time()})


class Crossing(Gatekeepers):
    """The Bridge. A bearer leaves a sword when he dies. An Enlightened player carries it across. Only it hurts the Gatekeeper that comes for it over
    there, and then it goes on a pedestal, in this form on any. So often until all swords are there."""
    def __init__(self, session, plate, cup, relics, far, bearers, knights, guards, stands):
        self.session, self.script, self.relics, self.far = session, missions.script(session.dungeon), relics, far
        self.plate = Plate(session, **plate)
        self.bearers, self.knights, self.guards, self.stands = bearers, knights, guards, list(stands)
        self.cup = crota.Chalice(session, cup)
        self.cup.lay()
        team = len(session.crew.members())
        self.count = ALONE if team < 2 else min(SWORDS, team)
        self.came = self.placed = self.fallen = 0
        self.blades, self.coming, self.across, self.lying = [], set(), set(), []  # across: who has come over, and may walk about there
        for key in self.stands:
            session.acts.set(key, {})
        self.safe = {}  # a bearer -> where the script has him
        self.more()
        self.watch()
        if team > 1:
            self.knight()

    def watch(self):
        self.plate.tick()
        super().watch()

    def next(self, player):
        if not self.plate.held:
            text = "The bridge goes! One of you has to stay on the plate, on this side or over there."
        elif blade := self.held_by(player):
            text = ("Place the sword on the marked pedestal." if blade.ready else "Kill the Gatekeeper. Only the sword hurts him." if blade.guard else
                    "Carry the sword across the bridge.")
        elif any(blade.sword and not blade.own for blade in self.blades):
            text = "Take the sword." if player in self.cup.lit else "Lift the Chalice, wait for its light, then take the sword."
        else:
            text = "Kill the Knight who carries a sword." if self.coming else "Keep the Knights away from the totems."
        return text, self.placed, self.count

    def more(self):
        """As many swords at once as there are players who can carry one. Alone, a Knight for the totems comes with each: nobody else could stop him."""
        players = self.session.crew.standing()
        while self.came < self.count and len(self.coming) + len(self.blades) < max(1, len(players)):
            guard = self.bearers[self.came % len(self.bearers)]
            self.coming.add(eid := self.bring(guard))
            self.safe[eid] = tuple(guard[1])
            if len(self.session.crew.members()) < 2:
                self.bring(self.knights[self.came % len(self.knights)])
            self.came += 1

    def knight(self):
        """One more goes to the totems. Not if all but one have left: then they come with the bearers only (more)."""
        if len(self.session.crew.members()) > 1:
            self.bring(random.choice(self.knights))
        self.session.later(KNIGHTS, self.session.step, self.knight)

    def use(self, eid, who):
        if blade := self.held_by(who):
            if blade.ready and eid == self.session.acts.scene.get(self.stands[0]):
                self.place(blade)
            return
        for blade in self.blades:
            if eid == blade.sword:
                blade.take(who)
                return
        self.cup.use(eid, who)

    def place(self, blade):
        """It stays there."""
        session, key = self.session, self.stands.pop(0)
        self.blades.remove(blade)
        blade.drop()
        session.acts.set(key, crota.GONE)  # a button that the player sees already stays on his screen until its thing is gone
        session.acts.set(key, {})
        self.lying.append(session.create_in_space("InteractWeaponEntity", {
            **missions.ids(self.script, blade.relic), "sunshinePrefabID": crota.RELIC}, missions.place(self.script[key])))
        self.placed += 1
        if self.placed == self.count:
            session.held()
            return
        self.offer()
        self.more()

    def offer(self):
        """The next pedestal has its button from when one of the swords can go there."""
        if any(blade.ready for blade in self.blades):
            self.session.acts.set(self.stands[0], {**MARK, **strikes.usable(SAVE, 0, None)})

    def gone(self, enemy):
        if enemy.eid in self.coming:
            self.coming.discard(enemy.eid)
            self.blades.append(Blade(self, self.relics[self.fallen % len(self.relics)], tuple(enemy.pos), self.safe.pop(enemy.eid)))
            self.fallen += 1
        for blade in self.blades:
            if blade.guard == enemy.eid:
                blade.ready = True
                self.offer()

    def dead(self, who):
        if self.cup.who is who:
            self.cup.back()
        self.across.discard(who)
        super().dead(who)
        self.more()

    def beyond(self, who, back):
        """Whether he is on the far half."""
        return math.dist(who.position, self.far) < math.dist(who.position, back[0])

    def turned_back(self, who, back):
        """Who comes to the far half needs the sword, the Chalice or its light, until he has been over there."""
        if who.combat.dead or not who.arrived:
            return False
        if not self.beyond(who, back):
            self.across.discard(who)
            return False
        blade = self.held_by(who)
        if who not in self.across and not blade and who not in self.cup.lit and not (self.cup.light and self.cup.who is who):
            who.combat.fall(*back)
            return True
        if math.dist(who.position, self.far) < crota.NEAR:
            self.across.add(who)
            if blade and not blade.guard:
                blade.guard = self.bring(self.guards[self.placed % len(self.guards)])
        return False

    def leave(self):
        super().leave()
        self.plate.leave()
        for eid in self.lying:
            if eid in self.session.guids:
                self.session.remove_entity(eid)


class Room:
    """A lock on the way, and the rune for it: that of the Chalice, or that of a room with a Wizard."""
    def __init__(self, lock, index):
        self.lock, self.index = lock, index
        self.knight = self.rune = self.key = None  # the one who brings the rune, the rune that lies there, and its key in the script
        self.holding, self.carrier = False, None  # whether somebody carries it, and the session of who has it or had it last
        self.shots = {}  # what one can shoot at the lock: entity -> the rune it shows
        self.singer = None  # the Wizard, when the room is open


class Relic(Sword):
    """One of the swords of the choir."""
    def __init__(self, song, relic, spot, safe):
        self.session, self.script, self.cup, self.song, self.relic = song.session, song.script, song.cup, song, relic
        self.sword = self.own = None
        self.holder = song.session
        self.lay(spot, safe)

    def holds(self, monster):
        return self.song.holds(monster)


class Song(Told):
    """For the team of a session. It is in the place of crota.Duel (courses.Acts.duel), and answers the same questions.

    The rooms come in rounds of `together`: one alone has one after the other. A team has as many at once as it can, up to three. In the harder form the
    first open door begins the Deathsong: ten seconds later all Wizards of the round have to be dead, or the team dies. Who carries a rune cannot take a
    sword there, so a room needs two players."""
    TITLE = "The Deathsingers"
    bring, win, lose = Sword.bring, Sword.win, Sword.lose

    def __init__(self, session, crew, rounds=None):
        """rounds: she sings again, in the middle of Ir Yut's fight. The gate of the Chalice is still open then."""
        self.session, self.script, self.rounds = session, missions.script(session.dungeon), rounds
        self.cup = crota.Chalice(session, next(key for key, thing in self.script.items() if thing["Type"] == crota.CUP))
        gate, *rooms = locks(self.script)
        self.hard = len(rooms[0]["shots"]) > 1
        if rounds:  # a room with somebody in it stays as it is
            spots = [player.position for player in session.crew.members() if player.position is not None]
            rooms = [room for room in rooms if all(math.dist(missions.place(self.script[room["singer"]]), spot) > INSIDE for spot in spots)]
        self.gate, self.locks = None if rounds else gate, random.sample(rooms, min(ROOMS, len(rooms)))  # those that are still to come
        self.knights, self.bearers = random.sample(crew[KNIGHT], len(crew[KNIGHT])), list(crew[crota.BEARER])
        self.relics = itertools.cycle([key for key, thing in self.script.items() if thing.get("PrefabID") == crota.RELIC])
        self.rooms = []  # of this round, until its Wizard is dead
        self.swords, self.coming = [], {}  # coming: a bearer -> where the script has him
        self.clocked, self.song = False, None  # whether the next open door begins the Deathsong, and the line with its clock
        self.round = 0
        self.left = False  # its lines look by themselves, and Ir Yut's fight goes on after it
        for lock in rooms if rounds else [gate, *rooms]:
            self.shut(lock)
        # The normal form: each chain at the gate has a rune of its own, {the key of the rune: which one}. They show all the time
        signs = gate["shots"] if not rounds and len(gate["shots"]) == len(gate["chains"]) else []
        self.signs = dict(zip(signs, random.sample(crota.RUNES, len(signs))))
        for key, rune in self.signs.items():
            crota.show_rune(session.acts, key, rune, False)
        self.total = len(self.locks) + (0 if rounds else max(1, len(self.signs)))
        if rounds:
            self.cup.lay()
        if not rounds or not rounds.zealots:
            self.call()
        self.watch()

    def shut(self, lock):
        for key in (*lock["chains"], *lock["doors"]):
            self.session.acts.set(key, crota.OPENED if key in lock["doors"] else None)

    def locked(self):
        """How many locks and Wizards there are still."""
        return len(self.locks) + len(self.rooms) + max(0, len(self.signs) - 1)

    @property
    def at_gate(self):
        return bool(self.rooms) and self.rooms[0].lock is self.gate

    # ---- what each of them sees on the left ----
    def watch(self):
        if not self.left:
            self.unstick()
            if self.song:  # the clock is for all, and the newest line hides the others
                self.session.later(0.5, self.session.step, self.watch)
            else:
                super().watch()

    def unstick(self):
        """Those who could take the runes have left, and all others have a sword: one of them goes, and its bearer comes again."""
        team = self.session.crew.members()
        if self.clocked and self.swords and all(self.held_by(one) for one in team) and not any(room.singer for room in self.rooms):
            self.used(self.held_by(team[-1]))
            self.arm()

    def next(self, player):
        if self.rounds and self.rounds.zealots:
            return "Defeat the Shinka Zealots.", len(self.rounds.step["zealots"]) - len(self.rounds.zealots), len(self.rounds.step["zealots"])
        runes = [room for room in self.rooms if room.rune and not room.holding]
        knights = any(room.knight for room in self.rooms)
        singers = any(room.singer for room in self.rooms)
        lying = any(sword.sword and not sword.own for sword in self.swords)
        if self.carries(player):
            text = "Shoot your rune at the marked lock." if self.ready() else "Find the marked lock. Shoot only when every rune and sword has somebody."
        elif self.held_by(player):
            text = "Kill the Wizard of the choir. Only the sword hurts her." if singers else "Go with somebody who has a rune. Your sword is for the Wizard."
        elif runes:
            text = "Take the rune."
        elif lying:
            text = "Take the sword." if player in self.cup.lit else "Lift the Chalice, wait for its light, then take the sword."
        elif self.coming:
            text = "Kill the Knight who carries a sword."
        else:
            text = "Kill the Knight with the rune." if knights else "Protect the one who carries it."
        return text, self.total - self.locked(), self.total

    def carries(self, who):
        return next((room for room in self.rooms if room.holding and room.carrier is who), None)

    def held_by(self, who):
        return next((sword for sword in self.swords if sword.own and sword.holder is who), None)

    def ready(self):
        """Whether the team can begin the Deathsong: every rune and every sword has somebody."""
        return not self.clocked or all(room.holding for room in self.rooms) and sum(bool(sword.own) for sword in self.swords) >= len(self.rooms)

    # ---- the runes ----
    def together(self):
        """How many rooms at once. In the harder form each needs somebody with the rune and somebody with the sword."""
        team = len(self.session.crew.members())
        return max(1, min(ROOMS, team // 2 if self.hard else team))

    def call(self):
        """The next Knights with runes: one for the gate, or for a chain of it, or one for each room of the next round."""
        if self.gate:
            locks_, runes = [self.gate], [random.choice(list(self.signs.values()) or crota.RUNES)]
        else:
            locks_, self.locks = self.locks[:self.together()], self.locks[self.together():]
            runes = random.sample(crota.RUNES, len(locks_))
        self.rooms = [Room(lock, rune) for lock, rune in zip(locks_, runes)]
        self.round += 1
        self.clocked = self.hard and len(self.rooms) > 1
        for room in self.rooms:
            knight = self.knights.pop(0)
            self.knights.append(knight)
            room.knight = self.bring(knight)
        self.arm()

    def lay_rune(self, room, spot):
        taken = {one.key for one in self.rooms if one.rune}
        near = {key: missions.place(thing) for key, thing in self.script.items() if thing["Type"] == RUNE and key not in taken}
        room.key = min(near, key=lambda key: math.dist(near[key], spot))
        room.rune, room.holding = self.session.create_in_space(RUNE, {
            **missions.ids(self.script, room.key), "runeIndex": room.index, "carryOwnerID": "", **MARK,
            **strikes.usable(PICK, 0, None)}, near[room.key]), False

    def reveal(self, room):
        """Somebody carries it: the lock shows its runes, and a mark."""
        if self.at_gate and self.signs:
            for key, rune in self.signs.items():
                room.shots[crota.show_rune(self.session.acts, key, rune, rune == room.index)] = rune
            return
        places = random.sample(room.lock["shots"], min(3, len(room.lock["shots"])))
        mine = {one.index for one in self.rooms}  # no rune is at two doors. In the live game one is, now and then
        others = random.sample([rune for rune in crota.RUNES if rune not in mine], len(places) - 1)
        for key, rune in zip(places, [room.index, *others]):
            room.shots[crota.show_rune(self.session.acts, key, rune, rune == room.index)] = rune

    def hide(self, room):
        for key in room.lock["shots"]:
            self.session.acts.set(key, {"GuideUI_visible": 0} if key in self.signs else crota.GONE)
        room.shots = {}

    def shot(self, thing):
        """Somebody has hit something. Returns whether it is such a rune."""
        room = next((room for room in self.rooms if thing in room.shots), None)
        if not room:
            return False
        if room.shots[thing] != room.index:
            self.session.entity_call("RuneHitFailure", eid=thing)
            return True
        chain = next((key for key, rune in self.signs.items() if rune == room.index), None) if self.at_gate else None
        self.signs.pop(chain, None)
        self.hide(room)
        self.spend(room)
        if chain:
            spots = {key: missions.place(self.script[key]) for key in (chain, *room.lock["chains"])}
            self.session.acts.set(min(room.lock["chains"], key=lambda key: math.dist(spots[key], spots[chain])), crota.GONE)
        if self.signs:
            self.call()
            return True
        for key in (*room.lock["chains"], *room.lock["doors"]):
            self.session.acts.set(key, crota.GONE)
        if room.lock["singer"]:
            thing = self.script[room.lock["singer"]]
            room.singer = self.bring((SINGER, tuple(missions.place(thing)), missions.turn(self.script, thing)))
            self.arm()
            self.chant()
        else:
            self.gate, self.rooms = None, []
            self.cup.lay()
            self.call()
        return True

    def spend(self, room):
        """The rune is used up."""
        if room.rune in self.session.guids:
            self.session.remove_entity(room.rune)
        room.rune, room.holding = None, False

    # ---- the Deathsong ----
    def chant(self):
        """The first door is open. Who is left of a team that has become too small has no clock."""
        session = self.session
        if not self.clocked or self.song or len(session.crew.members()) < 2 * len(self.rooms):
            return
        tell(session, DEATHSONG)
        self.song, turn = f"Deathsong{next(numbers)}", self.round
        strikes.objective(session, self.song, self.TITLE, "Kill all Wizards of the choir before the Deathsong ends.", 0, 1, False, seconds=SINGS)
        session.later(SINGS, session.step, lambda: self.round == turn and self.sung())

    def still(self):
        """The clock goes."""
        if self.song:
            self.session.set_attr(self.session.avatar_id, ["Task_taskUIControlNodes", self.song], None)
            self.song = None
            self.again()

    def sung(self):
        """The Deathsong is over and a Wizard lives: the team dies, and these rooms are shut again."""
        session = self.session
        if self.left or not self.song or not self.rooms:
            return
        self.still()
        session.crew.wipe()
        if self.left:  # that was the last time they could come back
            return
        for room in self.rooms:
            self.spend(room)
            self.hide(room)
            for eid in (room.singer, room.knight):
                if eid in session.helpers:
                    session.helpers.remove(eid)
                if session.monsters.pop(eid, 0) > 0 or eid in session.guids:
                    session.remove_entity(eid)
            self.shut(room.lock)
        self.locks = [*(room.lock for room in self.rooms), *self.locks]
        self.call()

    # ---- the swords ----
    def arm(self):
        """Who carries a sword comes: one for each Wizard that one can reach, and with the Deathsong before the doors are open."""
        wanted = len(self.rooms) if self.clocked else sum(bool(room.singer) for room in self.rooms)
        while not self.at_gate and len(self.swords) + len(self.coming) < wanted:
            bearer = self.bearers.pop(0)
            self.bearers.append(bearer)
            self.coming[self.bring(bearer)] = tuple(bearer[1])

    def strike(self, monster, hit, skill, who):
        if sword := self.held_by(who):
            sword.strike(monster, hit, skill, who)

    def used(self, sword):
        """She is dead, and with her the sword and the light."""
        sword.drop()
        self.swords.remove(sword)

    def gone(self, enemy):
        """An enemy is dead."""
        if self.rounds and self.rounds.gone(enemy.eid):
            self.call()
            return
        for room in self.rooms:
            if enemy.eid == room.knight:
                room.knight = None
                self.lay_rune(room, tuple(enemy.pos))
                return
            if enemy.eid == room.singer:
                self.dies(room)
                return
        if safe := self.coming.pop(enemy.eid, None):
            self.swords.append(Relic(self, next(self.relics), tuple(enemy.pos), safe))

    def dies(self, room):
        """A Wizard is dead. Her sword goes: that of the player who is nearest to her."""
        session, spot = self.session, missions.place(self.script[room.lock["singer"]])
        self.rooms.remove(room)
        held = [sword for sword in self.swords if sword.own] or self.swords
        if held:
            self.used(min(held, key=lambda sword: math.dist(sword.holder.position, spot) if sword.holder.position else math.inf))
        if self.rooms:
            return
        self.still()
        if self.locks:
            self.call()
        elif self.rounds:
            session.later(1.5, session.step, self.rounds.silent)
        else:
            tell(session, ABATED)
            session.later(1.5, session.step, session.held)

    def use(self, eid, who):
        """One of them takes a rune, the Chalice or a sword. Nobody has a rune and a sword."""
        if self.held_by(who):
            return
        for room in self.rooms:
            if eid == room.rune and not room.holding:
                if not self.carries(who):
                    room.holding, room.carrier = True, who
                    self.session.set_props(eid, {"carryOwnerID": who.avatar_id.decode(), "GuideUI_visible": 0})
                    self.reveal(room)
                return
        for sword in self.swords:
            if eid == sword.sword:
                if not self.carries(who) and sword.take(who):
                    for room in self.rooms:
                        if room.singer:
                            self.session.set_props(room.singer, {"GuideUI_visible": 1})
                return
        self.cup.use(eid, who)

    def holds(self, monster):
        """Whether only a sword hurts it."""
        return monster is not None and any(room.singer == monster for room in self.rooms)

    def dead(self, who):
        """One of them has died, or has left. What he had in his hands they have to get once more; what is open stays open."""
        if self.cup.who is who:
            self.cup.back()
        self.cup.dim(who)
        if sword := self.held_by(who):
            self.used(sword)
            self.arm()
        if room := self.carries(who):
            self.hide(room)
            spot = missions.place(self.script[room.key])
            self.spend(room)
            self.lay_rune(room, spot)

    def leave(self):
        self.left = True
        self.still()
        for sword in self.swords:
            sword.drop()
        for room in self.rooms:
            self.spend(room)
        self.cup.leave()
        self.quiet()
