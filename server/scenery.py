"""What is seen of a kit (kits.py): barriers, Illusions, clones, drones, spirits, flames. The client draws none of them by itself: it waits for the server
to create them, as it does with the enemies (docs/upgrades.md). These are the ways, all of them the client's own:
- a barrier has a row of SkillLite/SkillShieldInfo. Most have a class of their own there (ClientType), which draws them; the client makes these by itself,
  as the drones. The others are a SummonedShieldEntity. It stops the bullets of enemies in the client and lets those of the
  player through; the client then says that the bullet has hit the barrier, and it shows its cracks by its health;
- an Illusion is an entity of the class that its row of BasePrefab/NPCLogicPrefab names;
- drones and Void Spirits are made by the client itself, from the property Summon_summoneds of their owner;
- an area on the ground is a spell of the kind MagicFieldSpell. The client makes it from the property MagicField_magicfields, with its effects, its sounds
  and its end;
- any other spell, such as a projectile or an explosion, begins with the command CMD_NEW_SPELL. The client flies it and says whom it hits;
- where the client has no spell, there is an effect: in the world, on somebody, between two of them or on its way to the player.

What such a spell does is counted in the kits, so that what the client says of its hits does not count (made).

The other players in the same place see them, too, but whoever comes later does not see what is there already."""
import copy
import math
import time

import gate

LOCAL = "Summon_summoneds"
OWN = "Summon_summonedDict"  # those that are entities. Only there the client looks whether he has one: Rossi's sixth talent, Estela's Super
FIELDS = "MagicField_magicfields"
FIELD = -100  # magicFieldID: "a spell" (SPELL_MAGIC_FIELD). Which one is in logicClassID
NEW_SPELL = 2  # a command of HandleTotalSkillLiteEventFromRPC
# What is in it, and in what the client says of a spell (LogicContextKey)
KEY_ID, KEY_SOURCE, KEY_NORMAL, KEY_POSITION, KEY_SPELL, KEY_TARGET, KEY_TARGET_SPOT = 1, 3, 6, 7, 11, 21, 22
KEY_DIRECTION, KEY_CASTER, KEY_CAST_SPOT, KEY_CAST_DIRECTION = 42, 50, 106, 107
MOST = 256  # so many of our spells are remembered
RISE = 0.35  # OURS: metres over the ground of an area. It is flat, and where the floor is not, too much of it would be under it
CHEST = 1.0  # OURS: metres over the ground where a spell begins and what it is meant to hit
CLONE = 10141  # SkillLite/BuffInfo: the body of a Clone of Ning Fei
PIECE, OVERLAP = 2.0, 0.6  # OURS: seconds of an effect that lasts, and how long it is there together with the next piece
# Barriers whose owner the client has to know. It looks for him in the Summon component, so in Summon_ownerID and not in ownerID. The dome of Jolder's Super
# (SkillShield1) says at its end that the Super (229) is over, but only to its owner: without him the client never lets her use it again. The Gale Barrier of
# Tariq (110) goes with him.
OWNED = {1, 106, 110}
# Rows whose ClientType is a class that only the client makes (OfflineObjMgr). As a SummonedShieldEntity they would be a plain wall
DRAWN = {1, 2, 3, 48, 49, 51, 103, 106, 109, 110, 115}
OURS = 2  # camp: that of a player. The client knows no 1, and in any other a barrier is red, as that of an enemy


class Sight:
    """One of them. until: when it goes away by itself."""
    def __init__(self, way, name, until, spot):
        self.way, self.name, self.until, self.spot = way, name, until, spot
        self.life = self.most = 0.0  # of a barrier
        self.caught = None  # what happens when somebody shoots at it: (enemy, damage, skill, whose bullet it was)
        self.end = None  # the effect with which it breaks
        self.look, self.again = None, math.inf  # of an effect: what it is, and when its next piece is due
        self.seen = []  # the sessions that have it
        self.lure = False  # whether enemies go for it (lures.py)
        self.summon = False  # whether it is a Summon of his. OURS: all that have a body of their own


class Shelter:
    """A barrier that a bullet has hit, in the place of the player (combat.hit)."""
    def __init__(self, session, owner, key):
        self.session, self.owner, self.key = session, owner, key

    def wound(self, enemy, damage, skill):
        self.owner.shot(self.key, enemy, damage, skill, self.session)


class Scenery:
    def __init__(self, session):
        self.session = session
        self.all = {}  # key -> Sight
        self.states = {}  # (who, state) -> [its number, until when]
        self.number = 0
        self.running = set()  # the effects of the player that we have begun and not ended
        self.spells = {}  # the numbers of the spells that are ours, and of what the client has made of them

    # ---- who sees it ----
    @property
    def there(self):
        s = self.session
        return getattr(s, "avatar_id", None) in s.guids and s.arrived and hasattr(s, "space_id")

    def everybody(self):
        return [self.session, *self.session.others.watching()] if self.there else []

    def name(self, what):
        self.number += 1
        return f"{what}_{self.session.avatar_id.decode()}_{self.number}"

    @property
    def summons(self):
        """How many of his own are on the field."""
        return sum(one.summon for one in self.all.values())

    def summoned(self, key, make):
        new = key not in self.all  # one that only moves or gets stronger does not come again
        one = make()
        one.summon = True
        if new:
            self.session.feats.summoned()
        return one

    # ---- the ways ----
    def put(self, key, way, name, spot, seconds):
        self.gone(key)
        one = self.all[key] = Sight(way, name, time.monotonic() + seconds, tuple(float(value) for value in spot))
        one.seen = self.everybody()
        return one

    def effect(self, key, look, spot, seconds, size=1.0, end=None, yaw=0.0):
        """A picture in the world. look: a row of BaseModel."""
        one = self.put(key, "effect", self.name("kit"), spot, seconds)
        one.end, one.look = end, (look, yaw, size)
        self.play(one, time.monotonic())
        return one

    def play(self, one, now):
        """The next piece of an effect. The client ends one only when its time is over: ClearEffectByServer and ClearEffectInWorldByServer look for it at the
        body of the player, where those of the world are not. So a long one is made of pieces, and what is gone gets no other one."""
        (look, yaw, size), left = one.look, one.until - now
        last = left <= PIECE + OVERLAP
        one.again = math.inf if last else now + PIECE
        one.seen = self.everybody()
        for who in one.seen:
            who.entity_call("SFX.PlayEffectInWorldByServer", one.name, look, list(one.spot), [0.0, math.degrees(yaw), 0.0],
                            float(left if last else PIECE + OVERLAP), [float(size)] * 3, eid=self.session.avatar_id)

    def flash(self, look, spot, seconds=2.0, size=1.0):
        """One that nobody has to remember."""
        for who in self.everybody():
            who.entity_call("SFX.PlayEffectInWorldByServer", self.name("kit"), look, [float(value) for value in spot], [0.0, 0.0, 0.0], float(seconds),
                            [float(size)] * 3, eid=self.session.avatar_id)

    def entity(self, key, cls, props, spot, seconds, yaw=0.0):
        me, now = self.session.avatar_id.decode(), time.time()
        if cls != "SummonedShieldEntity":  # its owner and its time: the client looks for them there, and shows what is left on the HUD. keepTime stops the clock
            props = {"Summon_ownerID": me, "Summon_directOwnerID": me, "Summon_ownerKind": 1, "Summon_startTime": now, "Summon_duration": float(seconds),
                     "Summon_overTime": now + seconds, "Summon_keepTime": 0.0, **props}
        one = self.put(key, "entity", None, spot, seconds)
        props = {"level": 1, "ownerID": me, "directOwnerID": me, "ownerKind": 1, "camp": OURS, "startTime": now, "duration": float(seconds),
                 "overTime": now + seconds, "keepTime": float(seconds), "rotation": [0.0, math.degrees(yaw), 0.0], **props}
        for who in one.seen:
            one.name = who.create_in_space(cls, copy.deepcopy(props), list(one.spot), one.name)
            if who is self.session and self.session.avatar_id in who.guids:
                who.set_attr(self.session.avatar_id, [OWN, one.name.decode()], props.get("prefabID") or f"shield{props['skillShieldID']}")
        return one

    def barrier(self, key, shield, spot, seconds, life, caught, yaw=0.0, end=None):
        """shield: a row of SkillShieldInfo. life: what it catches; infinite if nothing but its time ends it."""
        full, props = float(life) if math.isfinite(life) else 9999.0, {}
        if shield in DRAWN:
            one = self.put(key, "local", self.name("kit"), spot, seconds)
            now, me = time.time(), self.session.avatar_id
            for who in one.seen:
                who.set_attr(me, [LOCAL, one.name], {
                    "uid": one.name, "prefabID": f"shield{shield}", "ownerID": me.decode(), "charID": "p99039", "pos": list(one.spot), "direction": float(yaw),
                    "camp": OURS, "level": 1, "startTime": now, "overTime": now + seconds, "keepTime": float(seconds), "duration": float(seconds), "hp": full,
                    "maxhp": full, "customArgs": {"skillShieldID": shield}})
            one.life, one.most, one.caught, one.end = life, life, caught, end
            return one
        if shield in OWNED:
            me, now = self.session.avatar_id.decode(), time.time()
            props = {"Summon_ownerID": me, "Summon_directOwnerID": me, "Summon_ownerKind": 1, "Summon_startTime": now, "Summon_duration": float(seconds),
                     "Summon_overTime": now + seconds, "Summon_keepTime": float(seconds)}
        one = self.entity(key, "SummonedShieldEntity", {"skillShieldID": shield, "hp": full, "maxhp": full, **props}, spot, seconds, yaw)
        one.life, one.most, one.caught, one.end = life, life, caught, end
        return one

    def summon(self, key, prefab, spot, seconds, level=1, yaw=0.0):
        """prefab: a row of NPCLogicPrefab."""
        row = gate.game_table("BasePrefab/NPCLogicPrefab").get(prefab)
        if not row:
            return self.summoned(key, lambda: self.put(key, "nothing", None, spot, seconds))
        life = self.lasting(prefab) or 1000.0
        one = self.summoned(key, lambda: self.entity(key, row["Type"], {
            "prefabID": prefab, "charid": row["Property"]["charid"], "scale": row["Property"]["scale"], "name": "", "level": level, "hp": life,
            "maxhp": life, "finalValue": {"maxHP": life}}, spot, seconds, yaw))
        return self.exposed(key, one, prefab)

    def lasting(self, prefab):
        """The health of something that is summoned."""
        life = gate.game_table("BasePrefab/NPCLogicPrefab").get(prefab, {}).get("Property", {}).get("maxhp", 0)
        return float(self.session.abilities.number(life) if isinstance(life, str) else life)

    def exposed(self, key, one, prefab):
        """Enemies can go for it, if its kit says so and its row does not say that they ignore it."""
        row = gate.game_table("BasePrefab/NPCLogicPrefab").get(prefab, {})
        if self.session.traits.kit.draws_fire(key) and not row.get("ignoredByMonster", True):
            one.life = one.most = self.lasting(prefab)
            one.lure = one.life > 0
        return one

    def local(self, key, prefab, spot, seconds, level=1, yaw=0.0):
        """The same for those that the client makes by itself."""
        row, now, me = gate.game_table("BasePrefab/NPCLogicPrefab").get(prefab), time.time(), self.session.avatar_id
        if not row:
            return self.summoned(key, lambda: self.put(key, "nothing", None, spot, seconds))
        one = self.summoned(key, lambda: self.put(key, "local", self.name("kit"), spot, seconds))
        for who in one.seen:
            who.set_attr(me, [LOCAL, one.name], {
                "uid": one.name, "prefabID": prefab, "ownerID": me.decode(), "charID": row["Property"]["charid"], "pos": list(one.spot), "direction": float(yaw),
                "camp": OURS, "level": level, "startTime": now, "overTime": now + seconds, "keepTime": float(seconds), "hp": 200.0, "maxhp": 200.0,
                "customArgs": {}})
        return one

    def clone(self, key, spot, seconds, yaw=0.0):
        """Somebody who looks as he does, made of Arc."""
        import enemies  # it needs gate
        one = self.summoned(key, lambda: self.put(key, "entity", None, spot, seconds))
        cid, life = 11900000 + 2 * next(self.session.combat.numbers), {"hp": self.lasting("npc305"), "maxhp": self.lasting("npc305")}
        for who in one.seen:
            one.name = who.create_in_space("Avatar", {**copy.deepcopy(self.session.others.public), "name": "", "uid": 1, **life}, list(one.spot), one.name)
            who.call("update_aoi_info", gate.pb_field(1, enemies.position_info(who.guids[one.name], list(one.spot), yaw, 0.0)), quiet=True)
            self.mark(who, one.name, cid, CLONE, -1.0, 1, 1)
        return self.exposed(key, one, "npc305")

    # ---- what a summon does ----
    def order(self, key, method, *args):
        """Calls a method of one that is an entity, for everybody who sees it."""
        one = self.all.get(key)
        for who in one.seen if one and one.way == "entity" else ():
            if one.name in who.in_space:
                who.entity_call(method, *args, eid=one.name)

    def have(self, key, props):
        one = self.all.get(key)
        for who in one.seen if one and one.way == "entity" else ():
            if one.name in who.in_space:
                who.set_props(one.name, props)

    def moves(self, key, skill, target, later):
        """It uses a skill: the client shows how, and what it does is up to us. It is over after a second."""
        one = self.all.get(key)
        if one and one.name:
            name, self.number = one.name.decode(), self.number + 1
            number, what = 9500000 + 2 * self.number, "SkillLite.HandleTotalSkillLiteEventFromRPC"
            self.order(key, what, [[name, 1, {10: skill, 1: number, 202: True, 21: target}]])
            later(1.0, lambda: self.order(key, what, [[name, 15, {1: number}]]))

    def does(self, *events):
        """Effects of the player himself that only we begin."""
        me = self.session.avatar_id
        for command, data in events:
            if command == gate.prologue.CMD_EFFECT:
                self.running.add(data[1])
            elif command == 10:
                self.running.discard(data[1])
        for who in self.everybody():
            who.entity_call("SkillLite.HandleTotalSkillLiteEventFromRPC", [[me.decode(), *event] for event in events], eid=me)

    def field(self, key, spell, spot, seconds, yaw=0.0):
        """An area on the ground. spell: a row of SkillSpell of the kind MagicFieldSpell; how large it is and what it looks like is in there."""
        one, me = self.put(key, "field", self.name("field"), spot, seconds), self.session.avatar_id
        number, (x, y, z) = 11900000 + 2 * next(self.session.combat.numbers), one.spot
        self.know(number)
        for who in one.seen:
            who.set_attr(me, [FIELDS, one.name], {
                "uid": one.name, "magicFieldID": FIELD, "logicClassID": spell, "logicContextID": number, "logicArgs": {}, "logicEntities": [],
                "ownerID": me.decode(), "camp": OURS, "pos": [x, y + RISE, z], "direction": float(yaw), "normal": [0.0, 1.0, 0.0], "range": 1.0, "scale": 1.0,
                "isWarning": False, "endInElapse": False, "attachedPlatform": "", "createTime": time.time(), "extraData": {}, "exCustomData": {}})
        return one

    def spell(self, spell, start, end=None, target=None):
        """A projectile or an explosion of the client. start: where it begins, on the ground; end: where it goes; target: at whom."""
        if not self.there:
            return
        me, number = self.session.avatar_id, 11900000 + 2 * next(self.session.combat.numbers)
        start = [float(start[0]), float(start[1]) + CHEST, float(start[2])]
        end = [float(end[0]), float(end[1]) + CHEST, float(end[2])] if end else start
        far = math.dist(start, end)
        way = [(b - a) / far for a, b in zip(start, end)] if far > 0.01 else [0.0, 0.0, 1.0]
        what = {KEY_SPELL: spell, KEY_ID: number, KEY_SOURCE: 0, KEY_POSITION: start, KEY_NORMAL: [0.0, 1.0, 0.0], KEY_TARGET: (target or me).decode(),
                KEY_TARGET_SPOT: end, KEY_DIRECTION: way, KEY_CASTER: me.decode(), KEY_CAST_SPOT: start, KEY_CAST_DIRECTION: way}
        self.know(number)
        for who in self.everybody():
            who.entity_call("SkillLite.HandleTotalSkillLiteEventFromRPC", [[me.decode(), NEW_SPELL, dict(what)]], eid=me)

    def know(self, number):
        self.spells[number] = True
        while len(self.spells) > MOST:
            del self.spells[next(iter(self.spells))]

    def made(self, data):
        """Whether what the client says (HandleTotalSkillLiteEventFromRPC) is about a spell of ours, or about one that has come from it."""
        if not isinstance(data, dict) or not self.spells:
            return False
        number, source = data.get(KEY_ID), data.get(KEY_SOURCE)
        if isinstance(source, int) and source in self.spells and isinstance(number, int):
            self.know(number)
        return isinstance(number, int) and number in self.spells

    def on(self, who, look, size=1.0):
        """An effect on somebody, with its sound. who: his id, or several."""
        who, me = [who] if isinstance(who, bytes) else list(who), self.session.avatar_id
        for one in self.everybody() if who else ():
            one.entity_call("SFX.PlayEffectId", [each.decode() for each in who], look,
                            {"indexByID": True, "casterID": me.decode(), "scale": float(size)}, False, eid=me)

    def link(self, those, look, seconds=0.6):
        """Lightning and the like from each of those to the next one."""
        those, me = [each.decode() for each in those if each], self.session.avatar_id
        for one in self.everybody() if len(those) > 1 else ():
            one.entity_call("SFX.PlayLinkEffectsByServer", self.name("link"), look, [0.0, 0.0, 0.0], those, float(seconds), True, me.decode(), True, "b_pelvis",
                            eid=me)

    def fly(self, look, spot, seconds=0.5):
        """An effect that goes from there to the player. Only he sees it: the client has it for nobody else."""
        if self.there and spot:
            self.session.entity_call("SFX.PlayFlyingEffectToPlayer", look, [float(spot[0]), float(spot[1]) + CHEST, float(spot[2])], float(seconds), [],
                                     eid=self.session.avatar_id)

    # ---- states ----
    def mark(self, session, who, cid, state, seconds, count, most):
        now = time.time()
        session.set_attr(who, ["BuffLite_syncBuffData", cid], {
            "cid": cid, "buffID": state, "buffLevel": 1, "stackNum": count, "casterID": self.session.avatar_id.decode()})
        session.set_attr(who, ["BuffLite_detailBuffData", cid], {
            "cid": cid, "maxStackNum": most, "casterCamp": 2, "startTime": now, "endTime": now + seconds if seconds > 0 else -1.0, "duration": float(seconds),
            "effectInterval": 0.0, "cancelType": 0, "KeepMaxDuration": 0, "targetID": who.decode()})

    def state(self, state, seconds, count=1, most=1, who=None):
        """One of the client's states (SkillLite/BuffInfo), on the player or on an enemy: its icon and how it looks. It does nothing."""
        who = who or self.session.avatar_id
        if not self.there or who not in self.session.guids:
            return
        self.stateless(state, who)
        cid = 11900000 + 2 * next(self.session.combat.numbers)
        self.states[who, state] = [cid, time.monotonic() + seconds]
        self.mark(self.session, who, cid, state, seconds, count, most)

    def stateless(self, state, who=None):
        who = who or self.session.avatar_id
        cid, _ = self.states.pop((who, state), (None, 0.0))
        if cid is not None and who in self.session.guids:
            for name in ("BuffLite_syncBuffData", "BuffLite_detailBuffData"):  # in this order: the client looks at the second when the first goes
                self.session.set_attr(who, [name, cid], None)

    # ---- what happens to it ----
    def shot(self, key, enemy, damage, skill, session):
        """A bullet has hit a barrier. session: whose client says so."""
        one = self.all.get(key)
        if not one:
            return
        damage *= session.combat.harder(enemy)
        if one.lure:
            damage *= 1 - self.session.traits.kit.resists(key)
        one.life -= damage
        self.tell(one)
        if one.caught:
            one.caught(enemy, damage, skill, session)
        if one.life <= 0 and self.all.get(key) is one and not (one.lure and self.session.traits.kit.felled(key)):
            self.gone(key, True)

    def move(self, key, spot, yaw, speed):
        """A thing of the kind of entity goes there. speed: metres a second, for the client."""
        import enemies  # it needs gate
        one = self.all[key]
        one.spot = tuple(float(value) for value in spot)
        for who in one.seen:
            if one.name in who.guids:
                who.places[one.name] = list(one.spot)
                who.call("update_aoi_info", gate.pb_field(1, enemies.position_info(who.guids[one.name], list(one.spot), yaw, speed)), quiet=True)

    def mend(self, key, share):
        """A barrier gets back a share of its health."""
        one = self.all.get(key)
        if one and one.most and math.isfinite(one.most):
            one.life = min(one.most, one.life + share * one.most)
            self.tell(one)

    def wear(self, key, life):
        """It has so much left, for another reason than a bullet."""
        self.all[key].life = life
        self.tell(self.all[key])
        if life <= 0:
            self.gone(key, True)

    def tell(self, one):
        """The client shows how much a barrier still has."""
        if one.life > 0 and math.isfinite(one.life):
            me = self.session.avatar_id
            for who in one.seen:
                if one.way == "local":
                    if me in who.guids:
                        who.set_attr(me, [LOCAL, one.name, "hp"], float(one.life))
                elif one.name in who.in_space:
                    who.set_props(one.name, {"hp": float(one.life)})

    def gone(self, key, broken=False):
        one = self.all.pop(key, None)
        if not one or not one.name:
            return
        me = self.session.avatar_id
        for who in one.seen:
            if one.way == "entity":
                if who is self.session and me in who.guids:
                    who.set_attr(me, [OWN, one.name.decode()], None)
                if one.name in who.in_space:
                    who.remove_entity(one.name)
                else:  # that client is in another place by now
                    who.guids.pop(one.name, None)
            elif me in who.guids and one.way in ("local", "field"):
                who.set_attr(me, [LOCAL if one.way == "local" else FIELDS, one.name], None)
        if broken and one.end:
            self.flash(one.end, one.spot)

    def only(self, kind, keys):
        """Of those whose key is (kind, …) only these stay."""
        for key in [key for key in self.all if isinstance(key, tuple) and key[0] == kind and key not in keys]:
            self.gone(key)

    def clear(self):
        """He is somewhere else, or somebody else, or dead. What was in a place that he has left is gone with it."""
        for key in list(self.all):
            self.gone(key)
        if self.running:
            self.does(*((10, {1: number}) for number in list(self.running)))
        for who, state in list(self.states):
            self.stateless(state, who)
        self.states = {}

    def tick(self, now):
        for key in [key for key, one in self.all.items() if one.until <= now]:
            self.gone(key)
        for one in list(self.all.values()):
            if one.way == "effect" and one.again <= now:
                self.play(one, now)
        for who, state in [key for key, one in self.states.items() if one[1] <= now]:
            self.stateless(state, who)


def shelter(session, reached):
    """The barrier, his own or of another player, whose id is among those that a bullet has reached."""
    for owner in [session, *session.others.seen()]:
        for key, one in owner.traits.scenery.all.items():
            if (one.caught or one.lure) and (one.name in reached or one.way == "local" and one.name.encode() in reached):
                return Shelter(session, owner.traits.scenery, key)
    return None
