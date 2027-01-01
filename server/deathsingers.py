"""The sword of the Bridge and the Deathsingers in Crota's End. docs/crota.md

The Deathsingers, for a team or one player: the runes, the locks, the Chalice, the choir. This is the harder form (200607):

A Knight with a rune over his head leaves it when he dies. Who carries it sees the same rune at a lock, among others, and shoots it: the lock opens.
The first lock is that of the Chalice. Behind three others, in rooms, there are Wizards of the choir, whom only a sword hurts. After them Ir Yut can be hurt.

From the level script: the Knights, the runes, the locks with three runes each, the doors, the rooms and who is in them. From videos and the wiki
(issue 358): the order. In the live game all three Wizards have to die within ten seconds, by three players with three swords. Ours: one Wizard comes
after the other without a clock, one player at a time has a rune or the sword, a mark shows him the lock, and a wrong rune costs nothing.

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


class Song(Sword, Told):
    """For the team of a session. It is in the place of crota.Duel (courses.Acts.duel), and answers the same questions."""
    TITLE = "The Deathsingers"

    def __init__(self, session, crew, rounds=None):
        """rounds: she sings again, in the middle of Ir Yut's fight. The gate of the Chalice is still open then."""
        self.session, self.script, self.rounds = session, missions.script(session.dungeon), rounds
        self.cup = crota.Chalice(session, next(key for key, thing in self.script.items() if thing["Type"] == crota.CUP))
        gate, *rooms = locks(self.script)
        if rounds:  # a room with somebody in it stays as it is
            spots = [player.position for player in session.crew.members() if player.position is not None]
            rooms = [room for room in rooms if all(math.dist(missions.place(self.script[room["singer"]]), spot) > INSIDE for spot in spots)]
        self.rooms = [*([] if rounds else [gate]), *random.sample(rooms, min(ROOMS, len(rooms)))]  # in this order
        self.knights, self.bearers = random.sample(crew[KNIGHT], len(crew[KNIGHT])), list(crew[crota.BEARER])
        self.relic = next(key for key, thing in self.script.items() if thing.get("PrefabID") == crota.RELIC)
        self.left = False  # its lines look by themselves, and Ir Yut's fight goes on after it
        self.index, self.rune, self.key, self.holding = 0, None, None, False  # which rune it is, the thing, its key, whether he carries it
        self.shots = {}  # what he can shoot at the lock: entity -> the rune it shows
        self.singer = None  # the Wizard of the room that is open
        self.sword = self.own = None  # as in crota.Duel
        self.carrier = self.holder = session  # the sessions of those who have the rune and the sword, or had them last
        for lock in rooms if rounds else [gate, *rooms]:
            for key in (*lock["chains"], *lock["doors"]):
                session.acts.set(key, crota.OPENED if key in lock["doors"] else None)
        # The normal form: each chain at the gate has a rune of its own, {the key of the rune: which one}. They show all the time
        signs = gate["shots"] if not rounds and len(gate["shots"]) == len(gate["chains"]) else []
        self.signs = dict(zip(signs, random.sample(crota.RUNES, len(signs))))
        for key, rune in self.signs.items():
            crota.show_rune(session.acts, key, rune, False)
        self.total = self.locked()
        if rounds:
            self.cup.lay()
        if not rounds or not rounds.zealots:
            self.call()
        self.watch()

    def locked(self):
        return len(self.rooms) + max(0, len(self.signs) - 1)

    def watch(self):
        if not self.left:
            super().watch()

    def next(self, player):
        if self.rounds and self.rounds.zealots:
            return "Defeat the Shinka Zealots.", len(self.rounds.step["zealots"]) - len(self.rounds.zealots), len(self.rounds.step["zealots"])
        if self.holding and self.carrier is player:
            text = "Shoot your rune at the marked lock."
        elif self.own and self.holder is player:
            text = "Kill the Wizard of the choir. Only the sword hurts her."
        elif self.rune and not self.holding:
            text = "Take the rune."
        elif self.singer and self.sword and not self.own:
            text = "Take the sword." if player in self.cup.lit else "Lift the Chalice, wait for its light, then take the sword."
        elif self.singer and not self.sword:
            text = "Kill the Knight who carries a sword."
        else:
            text = "Kill the Knight with the rune." if self.rooms and not self.rune and not self.singer else "Protect the one who carries it."
        return text, self.total - self.locked() - bool(self.singer), self.total

    # ---- the rune ----
    def call(self):
        """The next Knight with a rune."""
        self.index = random.choice(list(self.signs.values()) or crota.RUNES)
        knight = self.knights.pop(0)
        self.knights.append(knight)
        self.bring(knight)

    def lay_rune(self, spot):
        near = {key: missions.place(thing) for key, thing in self.script.items() if thing["Type"] == RUNE}
        self.key = min(near, key=lambda key: math.dist(near[key], spot))
        self.rune, self.holding = self.session.create_in_space(RUNE, {
            **missions.ids(self.script, self.key), "runeIndex": self.index, "carryOwnerID": "", **MARK,
            **strikes.usable(PICK, 0, None)}, near[self.key]), False

    def reveal(self):
        """He carries it: the lock shows its runes, and a mark."""
        lock = self.rooms[0]
        if self.signs:
            for key, rune in self.signs.items():
                self.shots[crota.show_rune(self.session.acts, key, rune, rune == self.index)] = rune
            return
        places = random.sample(lock["shots"], min(3, len(lock["shots"])))
        others = random.sample([rune for rune in crota.RUNES if rune != self.index], len(places) - 1)
        for key, rune in zip(places, [self.index, *others]):
            eid = crota.show_rune(self.session.acts, key, rune, rune == self.index)
            self.shots[eid] = rune

    def hide(self):
        for key in self.rooms[0]["shots"]:
            self.session.acts.set(key, {"GuideUI_visible": 0} if key in self.signs else crota.GONE)
        self.shots = {}

    def shot(self, thing):
        """He has hit something. Returns whether it is such a rune."""
        if thing not in self.shots:
            return False
        if self.shots[thing] != self.index:
            self.session.entity_call("RuneHitFailure", eid=thing)
            return True
        opened = next((key for key, rune in self.signs.items() if rune == self.index), None)
        self.signs.pop(opened, None)
        self.hide()
        self.spend()
        if opened:
            spots = {key: missions.place(self.script[key]) for key in (opened, *self.rooms[0]["chains"])}
            self.session.acts.set(min(self.rooms[0]["chains"], key=lambda key: math.dist(spots[key], spots[opened])), crota.GONE)
        if self.signs:
            self.call()
            return True
        lock = self.rooms.pop(0)
        for key in (*lock["chains"], *lock["doors"]):
            self.session.acts.set(key, crota.GONE)
        if lock["singer"]:
            thing = self.script[lock["singer"]]
            self.singer = self.bring((SINGER, tuple(missions.place(thing)), missions.turn(self.script, thing)))
            self.arm()
        else:
            self.cup.lay()
            self.call()
        return True

    def spend(self):
        """The rune is used up."""
        if self.rune in self.session.guids:
            self.session.remove_entity(self.rune)
        self.rune, self.holding = None, False

    # ---- the sword ----
    def arm(self):
        """Somebody with a sword comes, as long as there is a Wizard for it."""
        if self.singer and not self.sword:
            bearer = self.bearers.pop(0)
            self.bearers.append(bearer)
            self.safe = tuple(bearer[1])
            self.bring(bearer)

    def gone(self, enemy):
        """An enemy is dead."""
        if self.rounds and self.rounds.gone(enemy.eid):
            self.call()
        elif enemy.prefab_id == KNIGHT and not self.rune and not self.singer and self.rooms:
            self.lay_rune(tuple(enemy.pos))
        elif enemy.prefab_id == crota.BEARER and self.singer and not self.sword:
            self.lay(tuple(enemy.pos), self.safe)
        elif enemy.eid == self.singer:
            self.singer = None
            self.drop()
            if len(self.rooms) > 0:
                self.call()
            elif self.rounds:
                self.session.later(1.5, self.session.step, self.rounds.silent)
            else:
                tell(self.session, ABATED)
                self.session.later(1.5, self.session.step, self.session.held)

    def use(self, eid, who):
        """One of them takes the rune, the Chalice or the sword."""
        session = self.session
        if self.own and self.holder is who:
            return
        if eid == self.rune and not self.holding:
            self.holding, self.carrier = True, who
            session.set_props(eid, {"carryOwnerID": who.avatar_id.decode(), "GuideUI_visible": 0})
            self.reveal()
        elif eid == self.sword:
            if self.take(who) and self.singer:
                session.set_props(self.singer, {"GuideUI_visible": 1})
        else:
            self.cup.use(eid, who)

    def holds(self, monster):
        """Whether only a sword hurts it."""
        return monster == self.singer

    def dead(self, who):
        """One of them has died, or has left. What he had in his hands they have to get once more; what is open stays open."""
        if self.cup.who is who:
            self.cup.back()
        self.cup.dim(who)
        if self.own and self.holder is who:
            self.drop()
            self.arm()
        if self.holding and self.carrier is who:
            self.hide()
            spot = missions.place(self.script[self.key])
            self.spend()
            self.lay_rune(spot)

    def leave(self):
        self.drop()
        self.spend()
        self.cup.leave()
        self.quiet()
        self.left = True
