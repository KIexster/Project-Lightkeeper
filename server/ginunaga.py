"""Ginunaga, the first part of the raid Elivagar (dungeon 200501; 200504 is the harder form). docs/elivagar.md

In the trench some carry the Eye of Njorun from one candelabrum to the next, as far as a gate with three wishing runes. Who goes through an open gate first is
in the mirage from then on. There the light of a brazier protects, as long as it burns, and only there one sees which rune opens the next gate. After the
fourth gate everybody goes to the palace in the middle.

From two guides (https://www.youtube.com/watch?v=4FTX_r0pMEQ 1:00, https://www.youtube.com/watch?v=xDHfDMYw6LA 0:40): all of that. From the client: the places, the
things and the texts. Ours is marked below, above all how fast it burns and what one player alone does, because live always had six."""
import math
import random

import time

import combat
import crota
import deathsingers
import missions
import orbs
import zauul

GUARDIAN = "GH2_Wishseeker_Cabal_Incendior_MagmaThrower_Head"  # the marked one, whose death unlocks a candelabrum
DROWNER = "Wishseeker_Cabal_Incendior_MagmaThrower_Elite"  # the marked one in the mirage, who leaves an orb
PIERCING, SPREAD = "Wishseeker_Cabal_Psion_SniperRifle_Shinka_PEN", "Wishseeker_Cabal_Centurion_BFG_Shinka_AOE"
# Those of the mirage stand there under the name of what they are
NAMED = {"原生怪左": "Wishseeker_Cabal_Legionary_SlugRifle_Normal", "原生怪右": "Wishseeker_Cabal_Legionary_SlugRifle_Normal",
         "左侧狗": "Wishseeker_Cabal_WarBeast_Default_Normal", "右侧狗": "Wishseeker_Cabal_WarBeast_Default_Normal",
         "左刀哥": "Wishseeker_Cabal_Gladiator_Cleaver_Elite", "右刀哥": "Wishseeker_Cabal_Gladiator_Cleaver_Elite",
         "左霰弹": "Wishseeker_Cabal_Legionary_ShotGun_Normal", "右霰弹": "Wishseeker_Cabal_Legionary_ShotGun_Normal",
         "盾哥": "Wishseeker_Cabal_Phalanx_SlugRifle_Elite", "干扰怪1": "Wishseeker_Cabal_Psion_SniperRifle_Normal"}
GATES = 4
# Status_state (UConst.SceneEntityStatus): bits that go together
OFF, ON, OPENING, SHOWS, USABLE = 1, 2, 80, 256, 1048576
LAYER = 3090  # BuffInfo, RaidSeductionMiscEnum.LV1_ENTER_INSIDE_BUFF_NORMAL: up to ten
# MessageData
NEXT, LAST, DONE, LOW, FED, GUARDED, DROWNS, STARVED, BURST, DRAGGED, APPEARS = (
    "gt02006", "gt02007", "gt02008", "gt02037", "gt02038", "gt02039", "gt02040", "gt02027", "gt02033", "gt02048", "gt02051")

DEADLY = 10  # layers (both guides)
# All of these are ours. For (one, two or three, more) players: seconds until a full brazier is out; enemies at a candelabrum; at once in the mirage
BURNS, CROWD, ABOUT = (180.0, 130.0, 100.0), (4, 7, 11), (3, 4, 6)
EVERY, FADES = 4.0, 1.0  # seconds from one layer to the next outside of the light, and in the light until one of them is gone
SMALL, LARGE = 6.0, 20.0  # metres: how far the light reaches from a brazier that is nearly out, and from a full one
WISH = 50.0  # of a hundred: what one orb adds
FIRST, AGAIN, MORE = 5.0, 9.0, 6.0  # seconds until a Drowner comes, until the next one after him, and between two others
PUT, NEAR, DOORWAY = 3.5, 3.0, 5.0  # metres: an orb is in the brazier; he takes a purple orb; he goes through a gate
GROWS = 20.0  # seconds until a purple orb is there again
HURTS, BLAST = 0.4, 8.0  # the share of his health that a wrong rune costs who is that near to the gate
STAYS = 6.0  # seconds that one player alone still sees the rune before he is back in the trench
WAITS = 60.0  # seconds after the first one is on the platform until it goes down without the others. Ours
DEEP = -22.0  # the height below which one has fallen: both places lie above it
OFTEN = 0.25
SYMBOLS = {1: "the first", 2: "the second", 3: "the third"}


class Wish(orbs.Orb):
    """What a Dream Drowner leaves. It belongs into the brazier."""
    def __init__(self, fight, spot):
        self.fight = fight
        super().__init__(fight.session, 3, tuple(spot), lambda enemy: False)

    def fly(self, spot):
        super().fly(spot)
        if self.eid and math.dist(spot, self.fight.brazier) < PUT:
            self.fight.feed(self)

    def land(self, spot=None, enemy=None):
        if self.eid:  # not if it has just gone into the brazier
            super().land(spot, enemy)


def crews(plan, things):
    """Who comes in the trench: {(gate, candelabrum): [enemy, ...]}, those at the gate under the number 0. The general plan (missions.plan) knows who stands
    at each place, the level script says what the places belong to."""
    known = combat.table("BasePrefab/MonsterPrefab")
    everybody = [enemy for step in plan for enemy in [*step.get("enemies", ()), *(one for _, more, *_ in step.get("help", ()) for one in more)]]
    stands = {(int(found[1]), int(found[2])): missions.place(things[key]) for found, key in zauul.named(things, r"Raid烛台(\d)-(\d)").items()}
    gates = {int(found[1]): missions.place(things[key]) for found, key in zauul.named(things, r"外场大门(\d)").items()}
    there = {place: [] for place in stands} | {(gate, 0): [] for gate in gates}
    for prefab, spot, *yaw in everybody:
        other = prefab.replace("Common_", "Wishseeker_")
        if spot[2] > 0 or "Shinka" in prefab or "Head" in prefab:  # the mirage is on the other side of the map; the rest comes by name
            continue
        place = min([*((math.dist(spot, at), name) for name, at in stands.items() if name[1] > 1), *((math.dist(spot, at), (gate, 0)) for gate, at in gates.items())])
        if place[0] < 60:
            there[place[1]].append((place[0], (other if other in known else prefab, tuple(spot), *yaw)))
    return {place: [enemy for _, enemy in sorted(group, key=lambda one: one[0])] for place, group in there.items()}


class Ginunaga(deathsingers.Told):
    """The whole of it. It is in the place of crota.Duel (courses.Acts.duel) and answers the same questions. It belongs to the team of the host."""
    TITLE = "Ginunaga"
    cup = None

    def __init__(self, session, crews):
        self.session, self.script, self.crews = session, missions.script(session.dungeon), crews
        things = self.script
        self.keys = {crota.name(thing): key for key, thing in things.items()}
        self.stands = {(int(found[1]), int(found[2])): key for found, key in zauul.named(things, r"Raid烛台(\d)-(\d)").items()}
        self.places = {place: tuple(missions.place(things[key])) for place, key in self.stands.items()}
        self.eye = next(key for key, thing in things.items() if thing["Type"] == zauul.EYE)
        self.returns = [(tuple(missions.place(thing)), math.radians(missions.turn(things, thing))) for thing in things.values() if thing["Type"] == "RebornPoint"]
        self.purple = {key: tuple(missions.place(thing)) for key, thing in things.items() if thing["Type"] == "CollectBuffArea"}
        self.grows = {}  # a purple orb that somebody has taken -> when it is there again
        self.layers, self.since = {}, {}  # player -> how many he has; since when he is where he is, in the light or not
        self.inside = []  # who is in the mirage
        self.orb, self.wishes, self.runes, self.target = None, [], {}, None  # runes: entity of the gate -> which one it shows
        self.phase, self.gate, self.opened, self.at = "trench", 1, None, 1
        self.lamp, self.fuel, self.burning, self.told_low = None, 0.0, False, False
        self.rune, self.shown, self.drowner, self.left, self.close, self.mirage = None, False, None, set(), False, set()
        self.turn = self.lamps = 0  # an old timer does nothing: how often something has begun, and another brazier
        self.last = time.monotonic()
        self.boards = None  # since when somebody is on the last platform
        acts = session.acts
        for place, key in self.stands.items():
            acts.set(key, {"Status_state": OFF})
        for gate in range(1, GATES + 1):
            acts.set(self.keys[f"外场大门{gate}"], None)
        for number in range(1, 4):
            acts.set(self.keys[f"终场门{number}"], None)
        acts.set(self.keys["终场移动平台"], None)
        for key in self.purple:
            acts.set(key, {"Status_state": ON})
        self.begin(1)
        session.later(OFTEN, session.step, self.tick)
        session.later(OFTEN, session.step, self.watch)

    def count(self):
        return len([place for place in self.stands if place[0] == self.gate])

    def data(self, **props):
        self.session.set_props(self.session.strikes.data, props)

    def entity(self, name):
        return self.session.acts.scene.get(self.keys[name])

    def soon(self, seconds, what):
        """Unless something else has begun by then."""
        turn = self.turn
        self.session.later(seconds, self.session.step, lambda: self.turn == turn and what())

    # ---- the trench ----
    def begin(self, gate):
        """The Eye is in the first candelabrum in front of this gate."""
        self.turn += 1
        self.phase, self.gate, self.opened, self.target, self.left, self.close, self.shown = "trench", gate, None, None, set(), False, False
        self.rune = random.choice((1, 2, 3)) if gate == 1 or not self.alone else self.rune
        if self.orb:
            self.orb.remove()
        self.orb = zauul.Eye(self, self.above(1))
        self.hand()
        self.data(currentDoorID=self.entity(f"外场大门{gate}").decode(), disableDungeonUI=False)
        self.rest(1)

    def hand(self):
        """The client's messages about these come here (gate.thrown, courses.Acts.use)."""
        self.session.acts.slag = [one for one in (self.orb, *self.wishes) if one]

    @property
    def alone(self):
        return len(self.session.crew.members()) < 2

    def above(self, number):
        x, y, z = self.places[self.gate, number]
        return x, y + 1.0, z

    def rest(self, number):
        """The Eye is in this candelabrum now."""
        acts, self.at, self.opened = self.session.acts, number, None
        for (gate, other), key in self.stands.items():
            if gate == self.gate:
                acts.set(key, {"Status_state": zauul.LIT if other == number else zauul.LOCKED, "fragmentID": ""})
        eid = acts.scene[self.stands[self.gate, number]]
        self.orb.rest(self.above(number), eid)
        self.session.set_props(eid, {"fragmentID": self.orb.eid.decode()})
        self.data(candlelabrumID=eid.decode())
        if number < self.count():
            self.guarded(number + 1)
        else:
            self.at_gate()

    def group(self, place):
        return self.crews.get(place, [])[:CROWD[zauul.size(self.session)]]

    def guarded(self, number):
        """The next one is locked until the marked guardian is dead."""
        spots = [tuple(missions.place(self.script[key])) for key in zauul.named(self.script, rf"刷怪笼-锁台怪{self.gate}-.*普通").values()]
        self.target = self.bring((GUARDIAN, min(spots, key=lambda spot: math.dist(spot, self.places[self.gate, number])), 0.0))
        self.mark(self.target)
        self.session.reinforce(self.group((self.gate, number)))
        if number == 2:
            deathsingers.tell(self.session, GUARDED)

    bring = deathsingers.Sword.bring

    def mark(self, one):
        self.session.later(1.0, self.session.step, lambda: one in self.session.guids and self.session.set_props(one, deathsingers.MARK))

    def at_gate(self):
        """The Eye is in the last one: first those who guard the gate, then the runes."""
        deathsingers.tell(self.session, LAST)
        before = set(self.session.helpers)
        self.session.reinforce([(PIERCING, tuple(missions.place(self.script[self.keys[f"刷怪笼-守门怪{self.gate}普通"]])), 0.0), *self.group((self.gate, 0))])
        self.left = set(self.session.helpers) - before

    def show_runes(self):
        """They are on the gate now, and the right one is where somebody can see it."""
        self.close = True
        acts = self.session.acts
        for number, rune in enumerate(random.sample((1, 2, 3), 3), 1):
            self.runes[acts.set(self.keys[f"门{self.gate}投掷目标{number}"], {"runeIndex": rune})] = rune
        if self.gate == 1:
            acts.set(self.keys["教学显示图案灯柱火盆"], {"Status_state": SHOWS, "runeIndex": self.rune})
        elif not self.alone:
            self.reveal()

    def reveal(self):
        """Above the brazier, for those in the mirage."""
        self.shown = True
        self.light()
        for player in self.inside:
            player.entity_call("ShowTipsByMessageID", APPEARS, eid=player.avatar_id)

    def passes(self, spot):
        """The Eye is there. Says whether that was the end of its flight."""
        if self.phase != "trench":
            return False
        if self.opened and math.dist(spot, self.above(self.opened)) < zauul.PUT:
            self.rest(self.opened)
            return True
        return False

    def hits(self, thing):
        """The Eye has hit something. Says whether it is used up."""
        if thing not in self.runes or self.phase != "trench":
            return False
        right = self.runes[thing] == self.rune
        self.session.entity_call("OnHitByBall", right, False, eid=thing)
        if right:
            self.open_gate()
            return True
        deathsingers.tell(self.session, BURST)
        spot = missions.place(self.script[self.keys[f"外场大门{self.gate}"]])
        for player in self.session.crew.standing():
            if player not in self.inside and player.position and math.dist(player.position, spot) < BLAST:
                player.combat.wound(None, HURTS * player.combat.full["hp"], None)
        return False  # it lies there, and is back in its candelabrum when its time is over

    def open_gate(self):
        acts, key = self.session.acts, self.keys[f"外场大门{self.gate}"]
        self.turn += 1
        self.phase, self.close = "open", False
        self.session.later(0.1, self.session.step, self.lose_orb)
        for eid in self.runes:
            self.session.later(1.5, self.session.step, lambda eid=eid: eid in self.session.guids and self.session.remove_entity(eid))
        for number in range(1, 4):
            acts.scene.pop(self.keys[f"门{self.gate}投掷目标{number}"], None)
        self.runes = {}
        if self.gate == 1:
            acts.set(self.keys["教学显示图案灯柱火盆"], crota.GONE)
        acts.set(key, {"Status_state": OPENING, "changeStatusTime": time.time()})
        self.data(finishDoorID=acts.scene[key].decode())
        self.shown = False
        if self.gate == GATES:
            return self.soon(3.0, self.palace)
        if self.inside and not self.alone:
            self.move()

    def lose_orb(self):
        if self.orb and self.phase != "trench":
            self.orb.remove()
            self.orb = None
            self.hand()

    def through(self):
        """Who goes through the open gate first is in the mirage. Ours: never more than half of the team, so that somebody is left here."""
        spot = missions.place(self.script[self.keys[f"外场大门{self.gate}"]])
        out = [player for player in self.session.crew.standing() if player not in self.inside and player.position]
        first = min(out, key=lambda player: math.dist(player.position, spot), default=None)
        if not first or math.dist(first.position, spot) > DOORWAY:
            return
        team = len(self.session.crew.members())
        gate = self.gate + 1
        if self.alone:
            self.phase, self.turn = "mirage", self.turn + 1
            self.gate, self.rune = gate, random.choice((1, 2, 3))
            self.move()
            self.enter(first)
        else:
            if len(self.inside) < team // 2:
                if not self.inside:
                    self.move()
                self.enter(first)
            self.begin(gate)

    # ---- the mirage ----
    @property
    def brazier(self):
        return tuple(missions.place(self.script[self.keys[self.lamp_name]])) if self.lamp else (0.0, -1e6, 0.0)

    @property
    def lamp_name(self):
        return f"灯柱{self.lamp}塞球火盆"

    def at_lamp(self):
        """Where one comes out beside the brazier."""
        own = self.script[self.keys[self.lamp_name]]["Property"]
        return tuple(own["bindTeleportPos"]), own.get("bindTeleportYaw", 0.0)

    def enter(self, who):
        self.inside.append(who)
        self.layers[who], self.since[who] = 0, self.last
        who.teleport(*self.at_lamp())
        for player in self.session.crew.members():
            if player is not who:
                player.entity_call("ShowTipsByMessageID", DRAGGED, eid=player.avatar_id)

    def move(self):
        """Another brazier burns. The first one is that of the level script, and then it goes on to the one on the left or on the right."""
        if self.lamp:
            self.session.acts.set(self.keys[self.lamp_name], {"Status_state": OFF})
            self.guide(False)
        self.lamp = (self.lamp - 1 + random.choice((1, -1))) % 5 + 1 if self.lamp else 1
        self.fuel, self.burning, self.told_low = 100.0, True, False
        self.light()
        self.guide(True)
        self.clear_mirage()
        self.lamps += 1
        self.later_here(FIRST, self.drown)
        self.later_here(1.0, self.crowd)

    def later_here(self, seconds, what):
        """Unless another brazier burns by then."""
        number = self.lamps
        self.session.later(seconds, self.session.step, lambda: self.lamps == number and self.burning and what())

    def guide(self, on):
        self.session.acts.set(self.keys[f"指引Entity{self.lamp}"], {"GuideUI_visible": 1 if on else 0, "GuideUI_style": 1})
        self.session.acts.set(self.keys[f"灯柱{self.lamp}叫车特效"], None if on else crota.GONE)

    def light(self):
        """What the client shows of the brazier: it counts down by itself."""
        seconds = BURNS[zauul.size(self.session)]
        state = ON + USABLE + (SHOWS if self.shown else 0)
        eid = self.session.acts.set(self.keys[self.lamp_name], {
            "Status_state": state, "runeIndex": self.rune or 0, "CProgress_minPoint": 0.0, "CProgress_maxPoint": 100.0, "CProgress_point": self.fuel,
            "CProgress_refreshTime": time.time(), "CProgress_rate": -100.0 / seconds if self.burning else 0.0})
        self.data(currentLampID=eid.decode())

    def crowd(self):
        """Others come, as long as there are not too many."""
        here = [one for one in self.mirage if self.session.monsters.get(one, 0) > 0]
        room = ABOUT[zauul.size(self.session)] - len(here)
        names = [name for name in NAMED if f"灯柱{self.lamp}{name}" in self.keys]
        for name in random.sample(names, max(0, min(room, 2, len(names)))):
            self.mirage.add(self.bring((NAMED[name], tuple(missions.place(self.script[self.keys[f"灯柱{self.lamp}{name}"]])), 0.0)))
        self.later_here(MORE, self.crowd)

    def drown(self):
        """The marked one comes."""
        places = list(zauul.named(self.script, rf"灯柱{self.lamp}机制怪\d").values())
        self.drowner = self.bring((DROWNER, tuple(missions.place(self.script[random.choice(places)])), 0.0))
        self.mirage.add(self.drowner)
        self.mark(self.drowner)
        for player in self.inside:
            player.entity_call("ShowTipsByMessageID", DROWNS, eid=player.avatar_id)

    def feed(self, wish):
        """An orb is in the brazier."""
        if wish not in self.wishes:
            return
        self.wishes.remove(wish)
        wish.remove()
        self.hand()
        self.fuel, self.told_low = min(100.0, self.fuel + WISH), False
        for player in self.inside:
            player.entity_call("ShowTipsByMessageID", FED, eid=player.avatar_id)
        if self.phase == "mirage" and not self.shown:  # one player alone: he has done his part here
            self.burning = False
            self.reveal()
            self.clear_mirage()
            return self.soon(STAYS, self.back_to_trench)
        self.light()

    def back_to_trench(self):
        """One player alone goes on in the trench. He still knows the rune, and the brazier waits for him."""
        out, self.inside = self.inside, []
        self.begin(self.gate)
        for who in out:
            self.drop_layers(who)
            if not who.combat.dead:
                who.teleport(*self.back_of(who))

    def clear_mirage(self):
        """Nobody and nothing of it is left."""
        for wish in self.wishes:
            wish.remove()
        for one in self.mirage:
            if self.session.monsters.get(one, 0) > 0:
                self.session.remove_entity(one)
                if one in self.session.helpers:
                    self.session.helpers.remove(one)
        self.wishes, self.mirage, self.drowner = [], set(), None
        self.hand()

    def reach(self):
        """How far the light goes."""
        return SMALL + (LARGE - SMALL) * self.fuel / 100.0

    def burn(self, now, passed):
        """It burns down, and who is outside of its light gets one layer after the other."""
        if self.burning:
            self.fuel -= 100.0 * passed / BURNS[zauul.size(self.session)]
            if self.fuel < 25.0 and not self.told_low:
                self.told_low = True
                deathsingers.tell(self.session, LOW)
            if self.fuel <= 0:
                return self.starve()
        lit, light = self.brazier, self.reach()
        for who in self.inside:
            if who.combat.dead or not who.position:
                continue
            outside = math.dist(who.position, lit) > light and self.burning
            layers, since = self.layers.get(who, 0), self.since.get(who, now)
            taken = next((key for key, spot in self.purple.items() if layers and key not in self.grows and math.dist(spot, who.position) < NEAR), None)
            if taken:
                self.grows[taken] = now + GROWS
                self.session.acts.set(taken, {"Status_state": OFF})
                self.layer(who, 0, now)
            elif now - since >= (EVERY if outside else FADES):
                if outside or layers:
                    self.layer(who, layers + (1 if outside else -1), now)
                else:
                    self.since[who] = now

    def layer(self, who, count, now):
        if count != self.layers.get(who, 0):
            who.leviathan.buff(who.avatar_id, LAYER, count)
        self.layers[who], self.since[who] = count, now
        if count >= DEADLY:
            who.combat.fall(*self.back_of(who))
            self.drop_layers(who)

    def drop_layers(self, who):
        if self.layers.pop(who, 0):
            who.leviathan.buff(who.avatar_id, LAYER, 0)

    def starve(self):
        """The brazier is out: everybody dies, and it goes on where they were."""
        session = self.session
        deathsingers.tell(session, STARVED)
        for player in session.crew.standing():
            player.combat.fall(*self.back_of(player))
        for player in list(self.layers):
            self.drop_layers(player)
        self.fuel, self.told_low = 100.0, False
        self.light()

    # ---- the palace ----
    def palace(self):
        """Everybody is in the mirage, and the way is to the middle."""
        session, acts = self.session, self.session.acts
        self.phase, self.burning = "palace", False
        self.clear()
        self.mirage, self.drowner = set(), None
        for wish in self.wishes:
            wish.remove()
        self.wishes = []
        self.hand()
        for who in list(self.layers):
            self.drop_layers(who)
        if self.lamp:
            acts.set(self.keys[self.lamp_name], {"Status_state": OFF})
            self.guide(False)
        else:
            self.lamp = 1
        start = self.at_lamp()
        acts.set(self.keys["终场火盆"], {"Status_state": ON, "CProgress_point": 100.0, "CProgress_rate": 0.0, "CProgress_refreshTime": time.time()})
        self.data(disableDungeonUI=True)
        self.door = min((1, 2, 3), key=lambda number: math.dist(missions.place(self.script[self.keys[f"终场门{number}"]]), start[0]))
        acts.set(self.keys[f"指引Entity门{self.door}"], {"GuideUI_visible": 1, "GuideUI_style": 1})
        for who in session.crew.members():
            if who not in self.inside:
                self.inside.append(who)
                if not who.combat.dead:
                    who.teleport(*start)
        kinds = [PIERCING, "Wishseeker_Cabal_Legionary_SlugRifle_Normal", "Wishseeker_Cabal_Phalanx_SlugRifle_Elite", "Wishseeker_Cabal_Legionary_SlugRifle_Normal"]
        x, y, z = missions.place(self.script[self.keys[f"终场守门{self.door}-1"]])
        self.left = self.come([(kind, (x + 3 * (i % 2), y, z + 3 * (i // 2)), 0.0) for i, kind in enumerate(kinds[:2 + zauul.size(session)])])

    def come(self, enemies):
        before = set(self.session.helpers)
        self.session.reinforce(enemies)
        return set(self.session.helpers) - before

    def hall(self):
        """The guards are dead: the door opens, and inside are the last ones."""
        self.phase = "hall"
        acts, kind = self.session.acts, zauul.size(self.session)
        acts.set(self.keys[f"终场门{self.door}"], {"Status_state": OPENING})
        acts.set(self.keys[f"指引Entity门{self.door}"], crota.GONE)
        places = [tuple(missions.place(self.script[self.keys[f"终场刷怪笼{self.door}-{number}"]])) for number in range(3, 10)]
        # Two Spread champions and some big ones (guide B). How many others: ours
        kinds = ([SPREAD, "Wishseeker_Cabal_Gladiator_Cleaver_Elite", "Wishseeker_Cabal_Legionary_ShotGun_Normal", SPREAD, "Wishseeker_Cabal_Colossus_SlugLauncher_Elite",
                  "Wishseeker_Cabal_Legionary_ShotGun_Normal", "Wishseeker_Cabal_Gladiator_Cleaver_Elite"])[:(3, 5, 7)[kind]]
        self.left = self.come([(one, spot, 0.0) for one, spot in zip(kinds, places)])

    def sink(self):
        """All are on the platform: it goes down to the chest."""
        self.phase = "sinks"
        self.turn += 1
        key = self.keys["终场移动平台"]
        deathsingers.tell(self.session, DONE)
        self.session.acts.set(self.keys["终场火盆"], crota.GONE)
        self.session.acts.move(key)
        self.soon(self.script[key]["MovingEnt"]["moveTotalTime"] + 1.0, self.end)

    def end(self):
        """Who is not down there is put there."""
        spot = tuple(missions.place(self.script[self.keys["阶段复活点20"]]))
        self.session.back = spot, math.pi / 2
        for who in self.session.crew.members():
            if who.combat.dead:
                who.combat.back = self.session.back
            elif who.position and who.position[1] > spot[1] + 8.0:
                who.teleport(*self.session.back)
        self.session.held()

    def on_platform(self, who):
        x, y, z = missions.place(self.script[self.keys["终场移动平台"]])
        return bool(who.position) and math.hypot(who.position[0] - x, who.position[2] - z) < 9.0

    # ---- all the time ----
    def back_of(self, who):
        """Where he comes back."""
        if self.phase in ("hall", "sinks"):
            x, y, z = missions.place(self.script[self.keys[f"终场门{self.door}"]])
            return (x, y + 0.3, z), 0.0
        if who in self.inside:
            return self.at_lamp()
        if (self.gate, self.at) == (1, 1):
            spot = missions.place(self.script[self.keys["阶段复活点0"]])
            return tuple(spot), 0.0
        return min(self.returns, key=lambda one: math.dist(one[0], self.places[self.gate, self.at]))

    def tick(self):
        """Four times a second."""
        session, now = self.session, time.monotonic()
        if session.acts.duel is not self:
            return
        passed, self.last = now - self.last, now
        team = session.crew.members()
        for who in [one for one in self.inside if one not in team]:  # he has left the game
            self.inside.remove(who)
            self.layers.pop(who, None)
        if self.phase in ("trench", "open") and team and all(who in self.inside for who in team):  # those of the trench have left the game
            who = self.inside.pop()
            self.drop_layers(who)
            if not who.combat.dead:
                who.teleport(*self.back_of(who))
        for key in [key for key, until in self.grows.items() if now > until]:
            del self.grows[key]
            session.acts.set(key, {"Status_state": ON})
        for who in team:
            if who.combat.dead:
                who.combat.back = self.back_of(who)
            elif who.position and who.position[1] < DEEP and self.phase != "sinks":
                who.teleport(*self.back_of(who))
        if self.orb:
            self.orb.tick(now)
            who = self.orb.holder
            if self.orb.own and self.phase == "trench" and self.opened and who.position and math.dist(who.position, self.places[self.gate, self.opened]) < zauul.PUT:
                self.rest(self.opened)
        for wish in list(self.wishes):
            wish.tick(now)
            if wish.own and wish.holder.position and math.dist(wish.holder.position, self.brazier) < PUT:
                self.feed(wish)
        if self.phase == "open":
            self.through()
        elif self.phase == "hall" and not self.left:
            up = session.crew.standing()
            on = [who for who in up if self.on_platform(who)]
            self.boards = (self.boards or now) if on else None
            if on and (len(on) == len(up) or now - self.boards > WAITS):  # end() fetches the others
                self.sink()
        if self.inside and self.lamp and self.phase in ("trench", "open", "mirage"):
            self.burn(now, passed)
        session.later(OFTEN, session.step, self.tick)

    def watch(self):
        if self.session.acts.duel is self:
            super().watch()

    def next(self, player):
        """The texts of the mission, and ours where it has none."""
        if self.phase == "palace":
            return "Head to the palace in the center of the mirage and defeat the combatants within.", 0, 1
        if self.phase in ("hall", "sinks"):
            return ("Head to the palace in the center of the mirage and defeat the combatants within." if self.left else "Ascend the platform and leave the mirage."), 0, 1
        if player in self.inside:
            if self.shown:
                return f"Reveal the correct wishing rune to the Lightbearer in the trench. It is {SYMBOLS[self.rune]} one.", self.gate - 1, GATES
            if self.layers.get(player, 0) > 2:
                return "Get back into the light of the brazier! Purple orbs clear the corruption.", self.gate - 1, GATES
            return "Collect wishes from Dream Drowners to light the Wishfire Brazier.", self.gate - 1, GATES
        done = self.gate - 1
        if self.phase == "open":
            return "Follow the trench and proceed forward.", self.gate, GATES
        if self.close:
            text = "Use the Eye of Njorun to hit the correct wishing rune and open the door."
            if self.gate > 1 and not [one for one in self.inside if one in self.session.crew.members()]:  # nobody is there to say it
                text += f" It is {SYMBOLS[self.rune]} one."
            return text, done, GATES
        if self.target:
            return "Defeat the Dream-drowned Incendior.", done, GATES
        if self.left:
            return "Defeat the Cabal guarding the door.", done, GATES
        return "Place the Eye of Njorun into the candelabrum." if self.orb and self.orb.own else "Pass the Eye of Njorun to draw power from the candelabrum.", done, GATES

    # ---- what courses.Acts asks ----
    def use(self, eid, who):
        if who.combat.dead:
            return
        scene = self.session.acts.scene
        if self.orb and self.orb.own and self.orb.holder is who and self.opened and eid == scene.get(self.stands[self.gate, self.opened]):
            self.rest(self.opened)
        elif self.lamp and eid == scene.get(self.keys[self.lamp_name]):
            for wish in [one for one in self.wishes if one.own and one.holder is who]:
                self.feed(wish)

    def strike(self, monster, hit, skill, who):
        """There is no sword here."""

    win = lose = strike

    def holds(self, monster):
        """Nobody here is protected by it."""
        return False

    def gone(self, enemy):
        if enemy.eid == self.target:
            self.target, self.opened = None, self.at + 1
            deathsingers.tell(self.session, NEXT)
            self.session.acts.set(self.stands[self.gate, self.opened], {"Status_state": zauul.UNLOCKED})
        elif enemy.eid == self.drowner:
            self.drowner = None
            self.wishes.append(Wish(self, enemy.pos))
            self.hand()
            self.later_here(AGAIN, self.drown)
        elif enemy.eid in self.left:
            self.left.discard(enemy.eid)
            if not self.left:
                if self.phase == "trench":
                    self.soon(1.0, self.show_runes)
                elif self.phase == "palace":
                    self.soon(1.0, self.hall)
        self.mirage.discard(enemy.eid)

    def clear(self):
        """Nobody else is left."""
        self.left, self.target = set(), None
        for monster in list(self.session.helpers):
            if self.session.monsters.get(monster, 0) > 0:
                self.session.remove_entity(monster)
        self.session.helpers = []

    def dead(self, who):
        """Who carried something has died, or left: it lies there."""
        for orb in (self.orb, *self.wishes):
            if orb and orb.own and orb.holder is who:
                orb.lie(tuple(who.position or orb.home))
        self.drop_layers(who)

    def leave(self):
        for orb in (self.orb, *self.wishes):
            if orb:
                orb.remove()
        self.session.acts.slag = []
        for who in list(self.layers):
            self.drop_layers(who)
        self.quiet()


def story(plan, things):
    """One thing in place of the two hundred steps of the general plan."""
    start = plan[0]
    spot = next(tuple(missions.place(things[key])) for key in zauul.named(things, "阶段复活点0").values())
    return [start, {**start, "go": "Enter the depths of the Boneyard.", "quest": "The Trench", "at": spot, "range": 12.0, "back": start["back"], "floor": -60.0},
            {"quest": "The Trench", "hold": 86400.0, "text": "Enter the depths of the Boneyard.", "at": spot, "waves": [], "unmarked": True, "back": (spot, 0.0),
             "floor": -60.0, "ginunaga": {"crews": crews(plan, things)}}]
