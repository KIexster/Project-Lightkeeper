"""Hvergelmir, the last part of the raid Elivagar, with Njorun (dungeon 200503; 200506 is the harder form). docs/elivagar.md

The team stands on six plates and is divided. In one room a brazier protects, and shows a rune. In the other one somebody goes into the illusion, and another
one carries the Eye to the candelabra until three with that rune burn. Then the two rooms change their parts. After that comes a slide, and Njorun in the hall:
she fights, her nine tentacles have to go, she pulls everybody to the middle, and then she can be hurt.

From three guides (A https://www.youtube.com/watch?v=4FTX_r0pMEQ 9:45, B https://www.youtube.com/watch?v=xDHfDMYw6LA 14:00, and C only about this fight and its
harder form, https://www.youtube.com/watch?v=Pv6MQ_5gDXE 3:00 to 31:00): all of that. From the client: the places,
the things and the texts. Ours is marked below, above all what one player alone does, because live always had six."""
import math
import random
import time

import combat
import crota
import deathsingers
import ginunaga
import missions
import orbs
import strikes
import walker
import zauul

BOSS = "GH2_Cabal_Ahamkara_Boss"
HEAD = "GH2_Ahamkara_WS_CoreHead"  # her weak spot is her face (guide A 14:22)
PAIR, FLOWER = "GH2_Cabal_Ahamkara_Tentacle_Multi_Slim_Base", "GH2_Cabal_Ahamkara_Tentacle_Multi_Pro_Base"  # the tentacles of a room, and those of the hall
BLUE, RED = "GH2_Ahamkara_Multi_WS_Correct", "GH2_Ahamkara_Multi_WS_Wrong"  # MonsterWeakSpotData: one of each for every tentacle, 1 to 9
EYES = {PAIR: (3, 5), FLOWER: tuple(range(1, 10))}  # those of a room are made of the tentacles 3 and 5 (MonsterMultiEntityData)
SOLDIER, SNIPER = "Common_Cabal_Legionary_SlugRifle_Normal", "Common_Cabal_Psion_SniperRifle_Elite"
PIERCING, RAPID = "Common_Cabal_Psion_SniperRifle_Shinka_PEN", "Common_Cabal_Colossus_HeavySlugThrower_Shinka_ROF"
BEAST, CENTURION = "Common_Cabal_WarBeast_Default_Normal", "Common_Cabal_Centurion_BFG_Elite"  # guide C 7:21
HARD = 200506
OFF, ON, SHOWS, USABLE = ginunaga.OFF, ginunaga.ON, ginunaga.SHOWS, ginunaga.USABLE
DEADLY = ginunaga.DEADLY
# MessageData
LOW, FED, STARVED, BURST, DRAGGED, ESCAPES, APPEARS, PREY, FADES_AWAY, WEAK, RETURNS, UNLEASHES = (
    "gt02037", "gt02038", "gt02027", "gt02033", "gt02048", "gt02050", "gt02051", "gt02053", "gt02054", "gt02032", "gt02056", "gt02047")
ENTER, PLACE = 9, 28  # InteractData: what the button says, "Activate" and "Place"

RIGHT = 3  # of the six candelabra (both guides)
# All of these are ours. For (one, two or three, more) players: seconds until a full brazier is out; soldiers at once in a room; seconds to hurt her
BURNS, CROWD, WINDOW = (240.0, 200.0, 150.0), (3, 4, 6), (150.0, 90.0, 60.0)
EVERY, FADES = 4.0, 1.0  # seconds from one layer to the next outside of the light, and in the light until one of them is gone
SMALL, LARGE = 5.0, 16.0  # metres: the light of a brazier that is nearly out, and of a full one
WISH, STAYS = 100.0, 6.0  # an orb makes the brazier full again (guide C 7:40); seconds that one player alone sees the rune before he is in the other room
READY = 3.0  # seconds that they have to stand on the plates
LIMBS, AGAIN, SHOTS = 4.0, 40.0, 25.0  # seconds: the tentacles of a room come, come again after they are gone; the next snipers
PLATE, NEAR, DOME, WHIRL = 5.5, 4.0, 9.0, 25.0  # metres: a plate; beside a candelabrum; the light domes of the hall; so far she pulls. The plate: client
PULLS, COSTS = 5.0, 0.3  # seconds until she pulls; and the share of his health that it costs
DIVES = 3  # times that she goes down and comes up beside the players, before her tentacles come (guide C 17:40 to 20:21: "three times, I believe")
SWIMS, BELOW_FOR, LANDS, WAVE, HITS = 7.0, 3.0, 1.5, 14.0, 0.5  # ours: seconds between two dives, under water, until the shock wave; its metres; the share of his health
GLOW, MOVES = 5.0, 12.0  # the harder form: metres around a light in the illusion, and seconds until another one is lit
FLOWERS = 4  # of her nine tentacles have a blue eye at first
STAND, SCREAMS = 0.1, 4.0  # at this share of her health she screams, and nothing hurts her for so many seconds (the seconds are ours)
SLIDE, CROSSES, FLIES = 60.0, 170.0, 14.0  # seconds after which one is put in the hall in any case; the height at the end of the slide; seconds of the last flight
TOUCH, SPARED = 0.7, 2.0  # of his health: what a tentacle on the slide costs (damageRatio in the level script); seconds until the next one counts, ours:
# the client reports the same one again after 0.5 s (RaidSeductionDamageTentacle.canTrigger), and two of them kill
LOWEST = {"rooms": 628.0, "illusion": 530.0, "hall": -6.0}  # metres: who is below has fallen
BELOW = -80.0  # where she is while nobody sees her
OFTEN = 0.25
SYMBOLS = ginunaga.SYMBOLS
RITUAL = "Begin the summoning ritual to lure out Njorun."


class Eye(orbs.Orb):
    """What one carries to the candelabra."""
    def __init__(self, fight, home):
        super().__init__(fight.session, 3, home, lambda enemy: False)


class Limbs:
    """Tentacles with an eye each. The blue ones have to go first, then the red ones turn blue. Who shoots a red one dies."""
    def __init__(self, fight, prefab, key, blue):
        self.fight, self.session, self.prefab = fight, fight.session, prefab
        self.eid = fight.bring((prefab, tuple(missions.place(fight.script[key])), missions.turn(fight.script, fight.script[key])))
        spots, full = combat.weak_spots(prefab), self.session.full.get(self.eid, 0.0)
        self.eyes = {number: spots[f"{BLUE}{number}"]["healthRate"] * full for number in EYES[prefab]}
        self.blue = set(random.sample(EYES[prefab], blue))
        self.session.later(1.0, self.session.step, self.show)  # the client needs its model first

    def show(self):
        for number in self.eyes:
            self.state(BLUE if number in self.blue else RED, number, walker.OPEN)

    def state(self, kind, number, state):
        if self.eid in self.session.monsters:
            self.session.set_attr(self.eid, ["WeakSpot_weakSpotData", f"{kind}{number}", "state"], state)

    def hit(self, spot, amount, who):
        """Somebody has shot at them."""
        kind, number = (spot[:-1], int(spot[-1])) if spot else (None, 0)
        if number not in self.eyes:
            return
        if kind == RED and number not in self.blue:
            return who.combat.fall(*self.fight.back_of(who))
        if kind != BLUE or number not in self.blue:
            return
        self.eyes[number] -= amount
        if self.eyes[number] > 0:
            return
        del self.eyes[number]
        self.blue.discard(number)
        self.state(BLUE, number, walker.BROKEN)
        if not self.eyes:
            return self.fight.severed(self)
        if not self.blue:
            self.blue = set(self.eyes)
            for other in self.eyes:
                self.state(RED, other, walker.BROKEN)
            self.show()

    def remove(self):
        if self.session.monsters.get(self.eid, 0) > 0:
            self.session.remove_entity(self.eid)
        if self.eid in self.session.helpers:
            self.session.helpers.remove(self.eid)


class Room:
    """One of the two rooms, as the level script has it. Both have everything, so each can be the one or the other."""
    def __init__(self, script, number):
        keys = {crota.name(thing): key for key, thing in script.items()}
        x, y, z = missions.place(script[keys[f"房间{number}起始坐标"]])
        self.start = (x, y + 0.3, z), math.pi  # one looks into the room from there
        self.lamp = min((keys[f"GH2第三关定制灯柱{i}"] for i in (1, 2)), key=lambda key: math.dist(missions.place(script[key]), (x, y, z)))
        self.light = tuple(missions.place(script[self.lamp]))
        self.stands = [keys[f"GH2第三关定制烛台{number}-{i}"] for i in range(1, 7)]
        self.places = {key: tuple(missions.place(script[key])) for key in self.stands}
        self.middle = tuple(missions.place(script[keys[f"续buff区域球{number}"]]))  # where the orbs lie
        self.soldiers = [(kind, tuple(missions.place(script[keys[f"房间{number}刷怪笼{name}"]])), 0.0) for name, kind in {
            "中远程": CENTURION, "左远程": SOLDIER, "右远程": SOLDIER, "左近战": BEAST, "右近战": BEAST, "中远程E": SOLDIER}.items()]  # near and far: client; who: guide C 7:21
        self.snipers = [tuple(missions.place(script[keys[f"房间{number}刷怪笼{name}"]])) for name in ("左狙击E1", "右狙击E1", "左狙击E", "右狙击E")]
        self.piercing = tuple(missions.place(script[keys[f"进化军团士兵_{number}"]]))
        self.rapid = tuple(missions.place(script[keys[f"进化装甲兵_{number}"]]))
        self.limbs, self.sky = keys[f"尼奥伦机制触手{number}"], keys[f"GH2阿罕卡拉撕裂天空{number}"]


class Njorun(deathsingers.Told):
    """The whole of it. It is in the place of crota.Duel (courses.Acts.duel) and answers the same questions. It belongs to the team of the host."""
    TITLE = "Hvergelmir"
    cup = None
    bring = deathsingers.Sword.bring
    layer, drop_layers = ginunaga.Ginunaga.layer, ginunaga.Ginunaga.drop_layers
    mark = ginunaga.Ginunaga.mark

    def __init__(self, session):
        self.session, self.script, self.boss = session, missions.script(session.dungeon), session.fight[0]
        self.keys = {crota.name(thing): key for key, thing in self.script.items()}
        self.rooms = Room(self.script, 1), Room(self.script, 2)
        self.plates = [self.keys[f"开场占领点{number}"] for number in range(1, 7)]
        self.domes = [self.keys[f"输出buff区域{number}"] for number in range(1, 7)]
        self.hall = self.at("通用复活点"), math.pi / 2
        self.middle = tuple(missions.place(next(thing for thing in self.script.values() if thing.get("PrefabID") == BOSS)))
        self.layers, self.since = {}, {}  # player -> how many he has; since when he is where he is, in the light or not
        self.sides = {}  # player -> his room, 0 or 1
        self.visits = 0  # how often somebody went into the illusion
        self.touches = {}  # when a tentacle of the slide had somebody
        self.sliding, self.crossed = {}, {}  # who is on the slide: since when; and since when he is past its end
        self.turn, self.half, self.reveals = 0, 0, 0  # an old timer does nothing; how often a rune has been found; the room with the brazier
        self.ready, self.screamed, self.ends = None, False, math.inf
        self.forget()
        self.hide()
        self.phase = "plates"
        for key in self.plates:
            session.acts.set(key, ON, unitType=3, Interact_num=1, Interact_cfgs=[], prefabShaderDataList=[], CProgress_refreshTime=time.time())
        self.last = time.monotonic()
        session.later(OFTEN, session.step, self.tick)
        session.later(OFTEN, session.step, self.watch)

    def forget(self):
        """Nothing of the rooms is there."""
        self.wishes, self.eye, self.ball, self.inside, self.limbs = [], None, None, None, {}
        self.fuel, self.burning, self.told_low = 100.0, False, False
        self.rune, self.shown, self.searching = 0, False, False
        self.runes, self.lit, self.stand = {}, set(), None  # candelabrum -> its rune; those that burn; the one where he stands with the Eye
        self.piercing, self.champion, self.beasts, self.glow = None, None, set(), 0

    def at(self, name):
        return tuple(missions.place(self.script[self.keys[name]]))

    def data(self, **props):
        if self.session.strikes.data:
            self.session.set_props(self.session.strikes.data, props)

    def soon(self, seconds, what):
        """Unless something else has begun by then."""
        turn = self.turn
        self.session.later(seconds, self.session.step, lambda: self.turn == turn and what())

    def say(self, message, players):
        for player in players:
            player.entity_call("ShowTipsByMessageID", message, eid=player.avatar_id)

    @property
    def alone(self):
        return len(self.session.crew.members()) < 2

    @property
    def enemy(self):
        return self.session.enemies.find(self.boss)

    def on_side(self, side):
        return [who for who in self.session.crew.members() if self.sides.get(who) == side]

    @property
    def light_room(self):
        return self.rooms[self.reveals]

    @property
    def search_room(self):
        return self.rooms[1 - self.reveals]

    # ---- the plates ----
    def standing(self):
        """Who stands on which plate."""
        found = {}
        for who in self.session.crew.standing():
            key = next((key for key in self.plates if who.position and math.dist(who.position, missions.place(self.script[key])) < PLATE and key not in found.values()), None)
            if key:
                found[who] = key
        return found

    def gather(self, now):
        found, up = self.standing(), self.session.crew.standing()
        if not up or len(found) < len(up):
            self.ready = None
        elif self.ready is None:
            self.ready = now
        elif now - self.ready >= READY:
            self.sides = {who: int(missions.place(self.script[key])[0] > 0) for who, key in found.items()}
            for key in self.plates:
                self.session.acts.set(key, crota.GONE)
            self.reveals = random.choice((0, 1))
            self.begin()

    # ---- the rooms ----
    def divide(self):
        """Everybody has a room, and each room has somebody. One alone is where there is something to do. Returns who has to change his place."""
        team, before = self.session.crew.members(), dict(self.sides)
        self.sides = {who: self.sides[who] for who in team if who in self.sides}
        for who in team:
            self.sides.setdefault(who, int(len(self.on_side(0)) > len(self.on_side(1))))
        if len(team) == 1:
            self.sides[team[0]] = 1 - self.reveals if self.shown else self.reveals
        elif team:
            for side in (0, 1):
                if not self.on_side(side):
                    others = [who for who in team if not (self.eye and self.eye.own and self.eye.holder is who)]
                    self.sides[others[-1]] = side
        return [who for who in team if before.get(who) != self.sides[who]]

    def begin(self):
        """One has the brazier, the other one the candelabra."""
        self.turn += 1
        self.clear()
        self.phase = "rooms"
        self.forget()
        self.divide()
        acts = self.session.acts
        self.rune = random.choice((1, 2, 3))
        self.shuffle()
        for key in self.search_room.stands:
            acts.set(key, {"Status_state": OFF}, Interact_enable=1, **strikes.usable(PLACE, 0, None))
        for key in self.light_room.stands:
            acts.set(key, crota.GONE)
        acts.set(self.search_room.lamp, {"Status_state": OFF})
        acts.set(self.light_room.sky, {"Status_state": ON, "activeTime": crota.NOW})  # that is how one knows this room (guide B 15:42)
        acts.set(self.search_room.sky, crota.GONE)
        self.burning = True
        self.light()
        self.data(disableDungeonUI=False)
        for who in self.session.crew.members():
            self.drop_layers(who)
            if who.combat.dead:
                who.combat.back = self.back_of(who)
            else:
                who.teleport(*self.back_of(who))
        self.come([(SNIPER, spot, 0.0) for spot in random.sample(self.light_room.snipers, 2)])  # at first nobody else is there (guide C 5:27, 26:20)
        if not self.alone:
            self.search()
        self.soon(LIMBS, lambda: self.grow(self.light_room))

    def shuffle(self):
        """Which rune each of the candelabra has that do not burn yet."""
        rest = [key for key in self.search_room.stands if key not in self.lit]
        right = RIGHT - len(self.lit)
        runes = [self.rune] * right + random.choices([rune for rune in SYMBOLS if rune != self.rune], k=len(rest) - right)
        random.shuffle(runes)
        self.runes.update(zip(rest, runes))

    def soldiers(self, room, snipers=0):
        many = CROWD[zauul.size(self.session)]
        return random.sample(room.soldiers, many) + [(SNIPER, spot, 0.0) for spot in random.sample(room.snipers, snipers)]

    def come(self, enemies):
        before = set(self.session.helpers)
        self.session.reinforce(enemies)
        return set(self.session.helpers) - before

    def grow(self, room):
        """The two tentacles of the room with the brazier, if somebody is there."""
        side = self.rooms.index(room)
        if self.phase != "rooms" or side in self.limbs:
            return
        if self.on_side(side):
            self.limbs[side] = Limbs(self, PAIR, room.limbs, 1)
        else:
            self.soon(LIMBS, lambda: self.grow(room))

    def severed(self, limbs):
        """All eyes are gone."""
        limbs.remove()
        if self.phase == "tail":
            self.limbs = {}
            return self.pull()
        for side in [side for side, one in self.limbs.items() if one is limbs]:
            del self.limbs[side]
            if not self.shown:
                self.drop()
            self.soon(AGAIN, lambda side=side: self.grow(self.rooms[side]))

    # ---- the room with the brazier ----
    def drop(self):
        """An orb for the brazier lies there: the first one when the two tentacles are gone (guide C 6:01, 26:20), the next ones when the champion is dead (7:40)."""
        if not self.wishes:
            self.wishes.append(ginunaga.Wish(self, self.light_room.middle))
            self.hand()

    @property
    def brazier(self):
        """ginunaga.Wish asks where it belongs."""
        return self.light_room.light

    def light(self):
        """What the client shows of the brazier: it counts down by itself."""
        eid = self.session.acts.set(self.light_room.lamp, {
            "Status_state": ON + USABLE + (SHOWS if self.shown else 0), "runeIndex": self.rune, "CProgress_minPoint": 0.0, "CProgress_maxPoint": 100.0,
            "CProgress_point": self.fuel, "CProgress_refreshTime": time.time(),
            "CProgress_rate": -100.0 / BURNS[zauul.size(self.session)] if self.burning else 0.0})
        self.data(currentLampID=eid.decode())

    def reach(self):
        """How far the light goes. The client makes it smaller with the square of what is left (RaidSeductionLv3Lamp.GetScaleByPoint)."""
        return SMALL + (LARGE - SMALL) * (self.fuel / 100.0) ** 2

    def feed(self, wish):
        """An orb is in the brazier. The first one brings the rune, and each brings the champion and others (guide B 17:42)."""
        if wish not in self.wishes:
            return
        self.wishes.remove(wish)
        wish.remove()
        self.hand()
        self.fuel, self.told_low = min(100.0, self.fuel + WISH), False
        room, kind = self.light_room, zauul.size(self.session)
        self.say(FED, self.on_side(self.reveals))
        if not self.shown:
            self.shown = True
            self.say(APPEARS, self.on_side(self.reveals))
            if self.ball:  # now it gets big
                self.close_ball()
                self.open_ball(self.ball_spot)
        if self.alone:  # he goes on in the other room, and the fire waits. Ours
            self.burning = False
            self.soon(STAYS, self.other_room)
        else:
            self.come(self.soldiers(room, 1 + (kind > 1)))
            if self.session.monsters.get(self.piercing, 0) <= 0:
                self.piercing = self.bring((PIERCING, room.piercing, 0.0))
        self.light()

    def other_room(self):
        for who in self.divide():
            self.drop_layers(who)
            if not who.combat.dead:
                who.teleport(*self.back_of(who))
        self.search()

    def burn(self, now, passed):
        if self.burning:
            self.fuel -= 100.0 * passed / BURNS[zauul.size(self.session)]
            if self.fuel < 25.0 and not self.told_low:
                self.told_low = True
                self.say(LOW, self.session.crew.members())
            if self.fuel <= 0:
                return self.starve()
        for who in self.on_side(self.reveals):
            self.rot(who, self.burning and math.dist(who.position, self.brazier) > self.reach() if who.position else False, now)

    def rot(self, who, outside, now):
        """One layer after the other outside of the light, and they go in it."""
        if who.combat.dead:
            return
        layers, since = self.layers.get(who, 0), self.since.setdefault(who, now)
        if now - since >= (EVERY if outside else FADES):
            if outside or layers:
                self.layer(who, layers + (1 if outside else -1), now)
            else:
                self.since[who] = now

    def starve(self):
        """The brazier is out: everybody dies, and this half begins anew."""
        self.say(STARVED, self.session.crew.members())
        for who in self.session.crew.standing():
            who.combat.fall(*self.back_of(who))
        self.begin()

    # ---- the other room ----
    def search(self):
        """The champion comes, with others. What he leaves leads into the illusion."""
        if self.searching:
            return
        room, self.searching = self.search_room, True
        self.come(self.soldiers(room))
        self.champion = self.bring((RAPID, room.rapid, 0.0))
        self.mark(self.champion)
        self.soon(SHOTS, self.shoot)

    def shoot(self):
        """Snipers at the sides, again and again (guide B 21:41)."""
        room = self.search_room
        here = [one for one in self.session.helpers if self.session.monsters.get(one, 0) > 0 and self.session.enemies.find(one).prefab_id == SNIPER
                and math.dist(self.session.enemies.find(one).pos, room.middle) < 80.0]
        if not here:
            self.come([(SNIPER, spot, 0.0) for spot in random.sample(room.snipers, 1 + (zauul.size(self.session) > 1))])
        self.soon(SHOTS, self.shoot)

    def open_ball(self, spot):
        """The orb of the illusion is there. It is small, and nobody can use it, until the rune is above the brazier (guide C 12:00)."""
        self.ball = self.session.create_in_space("InteractEntity", {
            "charid": orbs.LOOKS[3], "scale": 3.0 if self.shown else 1.0, "Interact_enable": int(self.shown), "GuideUI_visible": 1, "GuideUI_template": "GH2Ball", **strikes.usable(ENTER, 0, None)},
            (spot[0], spot[1] + 1.5, spot[2]))
        self.ball_spot = tuple(spot)

    def close_ball(self):
        if self.ball in self.session.guids:
            self.session.remove_entity(self.ball)
        self.ball = None

    def lay_eye(self):
        if not self.eye:
            self.eye = Eye(self, self.search_room.middle)
            self.hand()

    def enter(self, who):
        """He is in the illusion, alone."""
        self.close_ball()
        self.inside = who
        x, y, z = self.at("内场区域buff2")
        who.teleport((x, y + 0.5, z + 8.0), math.pi)
        self.say(DRAGGED, [one for one in self.session.crew.members() if one is not who])
        self.lay_eye()
        self.visits += 1
        self.soon(6.0, lambda visit=self.visits: self.bother(visit))

    def bother(self, visit):
        """Some come to him there (guide B 21:01). In the harder form another light is lit, too."""
        if self.inside and visit == self.visits:  # not for somebody who was there before
            self.beasts = {one for one in self.beasts if self.session.monsters.get(one, 0) > 0}
            if len(self.beasts) < 2:
                self.beasts |= self.come([(BEAST, self.at(f"球内刷怪{random.randint(1, 5)}"), 0.0)])
            self.soon(12.0, lambda: self.bother(visit))

    def out(self):
        """Nobody is in the illusion any more. Says who was."""
        who, self.inside = self.inside, None
        for one in self.beasts:
            if self.session.monsters.get(one, 0) > 0:
                self.session.remove_entity(one)
                self.session.helpers.remove(one)
        self.beasts = set()
        return who

    def look(self):
        """The one in the illusion sees the rune of the candelabrum where the other one stands with the Eye."""
        holder = self.eye.holder if self.eye and self.eye.own else None
        near = [(math.dist(holder.position, spot), key) for key, spot in self.search_room.places.items() if key not in self.lit] if holder and holder.position else []
        stand = min(near)[1] if near and min(near)[0] < NEAR else None
        if self.inside and self.session.dungeon == HARD and not self.bright():
            stand = None
        if stand != self.stand:
            self.stand = stand
            # the rune is a thing of its own each time: the client hides none that is there
            self.session.acts.set(self.keys["GH2第三关定制内场符文"], crota.GONE)
            if stand:
                self.session.acts.set(self.keys["GH2第三关定制内场符文"], {"runeIndex": self.runes[stand]})

    def bright(self):
        """The harder form: he sees the rune only while he stands in a light (guide C 12:21). One of the three is lit, and then another one."""
        number = 1 + int(time.monotonic() / MOVES) % 3
        if number != self.glow:
            for other in (1, 2, 3):
                self.session.acts.set(self.keys[f"内场区域buff特效{other}"], None if other == number else crota.GONE)
            self.glow = number
        return bool(self.inside.position) and math.dist(self.inside.position, self.at(f"内场区域buff{number}")) < GLOW

    def ignite(self, key, who):
        """The Eye goes into a candelabrum. A wrong one kills who reads the runes, and there is another rune then (guide C 9:41). Without him it kills who did it."""
        self.eye.lie(self.eye.home)
        if self.runes[key] != self.rune:
            self.say(BURST, self.on_side(1 - self.reveals))
            self.rune = random.choice([rune for rune in SYMBOLS if rune != self.rune])
            self.shuffle()
            self.light()
            victim = self.inside or who
            return victim.combat.fall(*self.back_of(victim))
        self.lit.add(key)
        self.session.acts.set(key, {"Status_state": ON})
        self.look()
        if len(self.lit) == RIGHT:
            self.solved()

    def solved(self):
        """That was the third one."""
        self.half += 1
        self.turn += 1
        self.burning = False
        self.eye.remove()
        self.eye = None
        self.hand()
        if self.half < 2 and not self.alone:
            self.reveals = 1 - self.reveals
            return self.soon(3.0, self.begin)
        self.say(FADES_AWAY, self.session.crew.members())
        self.soon(3.0, self.slide)

    # ---- the slide ----
    def slide(self):
        """A tunnel with tentacles leads down to the hall."""
        acts = self.session.acts
        self.turn += 1
        self.clear()
        self.forget()
        for room in self.rooms:
            for key in (room.lamp, room.sky, *room.stands):
                acts.set(key, crota.GONE)
        self.phase = "slide"
        self.data(disableDungeonUI=True)
        for name in ("定向加速区域", "垂直缓冲区域", "抛物线弹射板"):
            acts.set(self.keys[name], {"Status_state": ON})
        for number in range(1, 7):
            acts.set(self.keys[f"隧道触手{number}"], None)
            acts.set(self.keys[f"GH2第三关造成伤害触手{number}"], None)
        self.sliding, self.crossed = dict.fromkeys(self.session.crew.members(), time.monotonic()), {}
        for who in self.sliding:
            self.drop_layers(who)
            if not who.combat.dead:
                who.teleport(*self.back_of(who))

    def touched(self, thing, who):
        """The client says that a tentacle of the slide has him."""
        if self.phase == "slide" and who in self.sliding and thing in [self.session.acts.scene.get(self.keys[f"GH2第三关造成伤害触手{number}"]) for number in range(1, 7)]:
            now = time.monotonic()
            if now - self.touches.get(who, -SPARED) < SPARED:
                return
            self.touches[who] = now
            who.combat.wound(None, TOUCH * who.combat.full["hp"], None)

    def slides(self, now):
        """Who is past the end flies into the hall by himself. If not, he is put there."""
        team = self.session.crew.members()
        for who in team:
            if who not in self.sliding and who not in self.crossed:
                self.sliding[who] = now
        for who in list(self.sliding):
            if who not in team:
                del self.sliding[who]
                continue
            if who.combat.dead or not who.position:
                continue
            if who.position[1] < CROSSES:
                self.crossed.setdefault(who, now)
            if who.position[1] < 20.0:
                del self.sliding[who]
            elif now - self.sliding[who] > SLIDE or now - self.crossed.get(who, now) > FLIES:
                self.crossed.setdefault(who, now)
                del self.sliding[who]
                who.teleport(*self.hall)
        if team and not self.sliding:
            self.hunt()

    # ---- the hall ----
    def hide(self):
        """She is not there."""
        boss = self.enemy
        boss.led = boss.marches = True
        self.session.enemies.stop(boss)
        self.session.strikes.protect(boss, True)
        self.session.enemies.put(boss, (self.middle[0], BELOW, self.middle[2]))

    def rise(self, spot=None):
        """She comes out of the water."""
        boss = self.enemy
        self.session.enemies.put(boss, spot or self.middle)
        boss.led = boss.marches = False
        self.session.strikes.protect(boss, False)

    def hunt(self):
        """She fights, and she can be hurt already (guide B 24:01). The light domes protect."""
        self.turn += 1
        self.phase = "hunt"
        for name in ("定向加速区域", "垂直缓冲区域", "抛物线弹射板", *(f"{kind}{number}" for kind in ("隧道触手", "GH2第三关造成伤害触手") for number in range(1, 7))):
            self.session.acts.set(self.keys[name], crota.GONE)
        for key in self.domes:
            self.session.acts.set(key, {"Status_state": ON, "CProgress_point": 100.0, "CProgress_maxPoint": 100.0, "CProgress_rate": 0.0})
        self.say(PREY, self.session.crew.members())
        self.rise()
        self.dives = 0
        self.soon(SWIMS, self.dive)

    def dive(self):
        """She goes down, and comes up where most of them are now. Who goes on is away from there (guide C 17:40)."""
        up = [one.position for one in self.session.crew.standing() if one.position]
        crowd = max(up, key=lambda spot: sum(math.dist(spot, other) < WAVE for other in up), default=self.middle)
        self.hide()
        self.soon(BELOW_FOR, lambda: self.breach((crowd[0], self.middle[1], crowd[2])))

    def breach(self, spot):
        self.rise(spot)
        self.soon(LANDS, lambda: self.wave(spot))

    def wave(self, spot):
        """The shock wave around her."""
        self.dives += 1
        for who in self.session.crew.standing():
            if who.position and math.hypot(who.position[0] - spot[0], who.position[2] - spot[2]) < WAVE:
                who.combat.wound(None, HITS * who.combat.full["hp"], None)
        self.soon(SWIMS, self.dive if self.dives < DIVES else self.tail)

    def tail(self):
        """Her nine tentacles, like a flower."""
        self.turn += 1
        self.phase = "tail"
        self.hide()
        self.limbs = {None: Limbs(self, FLOWER, self.keys["尼奥伦的尾部"], FLOWERS)}

    def pull(self):
        """All are gone: who is near the middle then is pulled to it, and thrown out."""
        self.turn += 1
        self.phase = "pull"
        self.say(UNLEASHES, self.session.crew.members())
        self.soon(PULLS, self.whirl)

    def whirl(self):
        for who in self.session.crew.standing():
            if who.position and math.hypot(who.position[0] - self.middle[0], who.position[2] - self.middle[2]) < WHIRL:
                who.combat.wound(None, COSTS * who.combat.full["hp"], None)
                if not who.combat.dead:
                    x, y, z = missions.place(self.script[random.choice(self.domes)])
                    who.teleport((x, y + 0.3, z), math.atan2(-x, -z))
        self.turn += 1
        self.phase = "weak"
        self.rise()
        self.session.acts.unlock(self.boss, (HEAD,))
        self.say(WEAK, self.session.crew.members())
        for who in list(self.layers):
            self.drop_layers(who)
        self.ends = time.monotonic() + WINDOW[zauul.size(self.session)]
        self.soon(WINDOW[zauul.size(self.session)], self.returns)

    def returns(self):
        """The time is over, and she lives: back into the rooms. What she has lost stays lost."""
        if self.screamed:  # that is her last stand
            return
        self.say(RETURNS, self.session.crew.members())
        self.session.set_attr(self.boss, ["WeakSpot_weakSpotData", HEAD, "state"], walker.BROKEN)
        for key in self.domes:
            self.session.acts.set(key, crota.GONE)
        self.hide()
        self.half, self.reveals = 0, random.choice((0, 1))
        self.begin()

    def cost(self, monster, hit, amount, who=None):
        """What a hit costs: nothing for a tentacle, its eyes have their own health. None: as always."""
        limbs = next((one for one in self.limbs.values() if one.eid == monster), None)
        if limbs:
            if hit:
                limbs.hit(combat.spot(limbs.prefab, hit.get(combat.KEY_HIT_PART)), amount, who or self.session)
            return 0.0
        if monster != self.boss or not hit or self.screamed:
            return None
        spare = max(0.0, self.session.monsters.get(monster, 0) - STAND * self.session.full[monster])
        if amount < spare:
            return None
        if self.phase == "weak":
            self.scream()
        return spare

    def scream(self):
        """She is nearly dead. For a moment nothing hurts her, and then she stays there until the end (guide A 14:41, guide B 26:01)."""
        self.screamed = True
        boss = self.enemy
        self.session.later(0.1, self.session.step, lambda: self.session.strikes.protect(boss, True))  # the hit itself still counts
        self.session.later(SCREAMS, self.session.step, lambda: self.session.acts.duel is self and self.session.strikes.protect(boss, False))

    # ---- all the time ----
    def hand(self):
        """The client's messages about these come here (gate.thrown, courses.Acts.use)."""
        self.session.acts.slag = [one for one in (self.eye, *self.wishes) if one]

    def back_of(self, who):
        """Where he comes back."""
        if self.phase == "rooms":
            return self.rooms[self.sides.get(who, 0)].start
        if self.phase == "slide" and who in self.sliding:
            x, y, z = self.at("垂直缓冲区域")
            return (x, y + 3.0, z), math.pi / 2
        return self.hall

    def fallen(self, who):
        low = LOWEST["illusion" if who is self.inside else "rooms" if self.phase == "rooms" else "hall"]
        return self.phase != "slide" and who.position[1] < low

    def tick(self):
        """Four times a second."""
        session, now = self.session, time.monotonic()
        if session.acts.duel is not self or session.monsters.get(self.boss, 0) <= 0:
            return
        passed, self.last = now - self.last, now
        team = session.crew.members()
        for who in [one for one in self.layers if one not in team]:
            self.layers.pop(who)
        if self.phase == "rooms" and team:
            self.moves(team)
        for who in team:
            if who.combat.dead:
                who.combat.back = self.back_of(who)
            elif who.position and self.fallen(who):
                if who is self.inside:
                    self.again()
                who.teleport(*self.back_of(who))
        for orb in (self.eye, *self.wishes):
            if orb:
                orb.tick(now)
        for wish in list(self.wishes):
            if wish.own and wish.holder.position and math.dist(wish.holder.position, self.brazier) < ginunaga.PUT:
                self.feed(wish)
        if self.phase == "plates":
            self.gather(now)
        elif self.phase == "rooms":
            self.look()
            self.burn(now, passed)
        elif self.phase == "slide":
            self.slides(now)
        elif self.phase in ("hunt", "tail", "pull"):
            for who in session.crew.standing():
                self.rot(who, bool(who.position) and min(math.dist(who.position, missions.place(self.script[key])) for key in self.domes) > DOME, now)
        session.later(OFTEN, session.step, self.tick)

    def moves(self, team):
        """Somebody has come, or has left the game."""
        if self.inside and (self.inside not in team or len(self.on_side(1 - self.reveals)) < 2):
            who = self.out()
            if who in team and not who.combat.dead:
                who.teleport(*self.back_of(who))
        waits = len(team) == 1 and self.shown and not self.burning  # he still looks at the rune (feed)
        if len(team) == 1 and self.shown and self.burning:
            self.burning = False
            self.light()
        if not waits:
            for who in self.divide():
                self.drop_layers(who)
                if not who.combat.dead:
                    who.teleport(*self.back_of(who))
        if len(team) > 1:  # until now he was alone
            self.search()
        if len(self.on_side(1 - self.reveals)) == 1 and self.ball:  # nobody is left for the illusion
            self.close_ball()
            self.lay_eye()

    def again(self):
        """He is out of the illusion, and the big orb is there again."""
        self.out()
        if self.phase == "rooms" and len(self.on_side(1 - self.reveals)) > 1:
            self.open_ball(self.ball_spot)

    def watch(self):
        if self.session.acts.duel is self:
            super().watch()

    def next(self, player):
        """The texts of the mission, and ours where it has none."""
        if self.phase == "plates":
            return RITUAL + " Each of you stands on a plate.", len(self.standing()), max(1, len(self.session.crew.standing()))
        if self.phase == "slide":
            return "Avoid Njorun's tentacles and return to the nest.", 0, 1
        if self.phase == "hunt":
            return "Wait for Njorun's true form to appear. The domes of light clear the corruption.", 0, 1
        if self.phase == "tail":
            return "Destroy Njorun's tentacles. Only shoot the blue eyes, a red one kills you.", 0, 1
        if self.phase == "pull":
            return "Get away from the middle!", 0, 1
        if self.phase == "weak":
            return "Eliminate Njorun's true form.", 0, 1
        return self.in_room(player)

    def in_room(self, player):
        done = len(self.lit)
        if self.sides.get(player) == self.reveals:
            if self.layers.get(player, 0) > 2:
                return "Get back into the light of the brazier!", done, RIGHT
            if self.shown:
                return f"Reveal the synapse in Njorun's illusion to your allies. It is {SYMBOLS[self.rune]} rune.", done, RIGHT
            return ("Ignite the brazier to reveal the synapse in Njorun's illusion." if self.wishes else "Destroy Njorun's tentacles. Only shoot the blue eye, the red one kills you."), done, RIGHT
        known = f" You need {SYMBOLS[self.rune]} rune." if self.shown and not self.on_side(self.reveals) else ""
        if player is self.inside:
            seen = f" This one has {SYMBOLS[self.runes[self.stand]]} rune." if self.stand else ""
            return "Tell the bearer of the Eye whether the rune is the right one." + seen, done, RIGHT
        if self.ball and not self.shown:
            return "Wait for Njorun's power to condense and take shape.", done, RIGHT
        if self.ball:
            return "Enter the Eye of Njorun to view the true thoughts.", done, RIGHT
        if self.eye:
            if self.stand and not self.inside and len(self.on_side(1 - self.reveals)) < 2:  # nobody can look for him
                return f"This candelabrum has {SYMBOLS[self.runes[self.stand]]} rune." + known, done, RIGHT
            return ("Ignite the candelabrum that mirrors true thought to dispel the illusion." if self.eye.own else "Take the Eye to the candelabra.") + known, done, RIGHT
        return "Defeat the Cabal corrupted by Njorun's power." + known, done, RIGHT

    # ---- what courses.Acts asks ----
    def use(self, eid, who):
        if who.combat.dead or self.phase != "rooms":
            return
        scene = self.session.acts.scene
        if self.ball and eid == self.ball:
            if self.shown and self.sides.get(who) == 1 - self.reveals:
                self.enter(who)
        elif self.eye and self.eye.own and self.eye.holder is who:
            key = next((key for key in self.runes if key not in self.lit and eid == scene.get(key)), None)
            if key:
                self.ignite(key, who)
        elif eid == scene.get(self.light_room.lamp):
            for wish in [one for one in self.wishes if one.own and one.holder is who]:
                self.feed(wish)

    def strike(self, monster, hit, skill, who):
        """There is no sword here."""

    win = lose = strike

    def holds(self, monster):
        return False

    def gone(self, enemy):
        if enemy.eid == self.boss:
            self.turn += 1
            self.clear()
            for key in self.domes:
                self.session.acts.set(key, crota.GONE)
            for who in list(self.layers):
                self.drop_layers(who)
        elif self.phase != "rooms":
            return
        elif enemy.eid == self.champion:
            self.champion = None
            if len(self.on_side(1 - self.reveals)) > 1:
                self.open_ball(enemy.pos)
            else:
                self.lay_eye()
        elif enemy.eid == self.piercing:
            self.piercing = None
            self.drop()

    def clear(self):
        """Nobody and nothing is left but her."""
        for limbs in self.limbs.values():
            limbs.remove()
        self.limbs = {}
        for orb in (self.eye, *self.wishes):
            if orb:
                orb.remove()
        self.eye, self.wishes = None, []
        self.hand()
        self.close_ball()
        for name in ("GH2第三关定制内场符文", "内场区域buff特效1", "内场区域buff特效2", "内场区域buff特效3"):
            self.session.acts.set(self.keys[name], crota.GONE)
        for monster in list(self.session.helpers):
            if self.session.monsters.get(monster, 0) > 0:
                self.session.remove_entity(monster)
        self.session.helpers = []

    def dead(self, who):
        """Who carried something has died, or left: it lies there. Who was in the illusion is out of it."""
        for orb in (self.eye, *self.wishes):
            if orb and orb.own and orb.holder is who:
                orb.lie(tuple(who.position or orb.home))
        if who is self.inside:
            self.again()
        self.drop_layers(who)

    def leave(self):
        self.turn += 1
        self.clear()
        for who in list(self.layers):
            self.drop_layers(who)
        self.quiet()


def story(plan, things):
    """One fight in place of the general plan, which did not know her: the game's list has her name with "Test" at its end."""
    def at(name):
        return next(tuple(missions.place(thing)) for thing in things.values() if crota.name(thing) == name)
    boss = next(tuple(missions.place(thing)) for thing in things.values() if thing.get("PrefabID") == BOSS)
    back = at("通用复活点"), math.pi / 2
    fight = {key: value for key, value in next(step for step in plan if "enemies" in step).items() if key not in ("help", "until", "starts")}
    return [plan[0], {"go": RITUAL, "at": at("开场占领点2"), "range": 25.0, "back": back, "floor": -60.0},
            {**fight, "enemies": [(BOSS, boss, 270.0)], "back": back, "floor": -60.0, "njorun": {}}]
