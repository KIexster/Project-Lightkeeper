"""Snowball Showdown (docs/pvp.md, docs/activities.md): two teams of six throw snowballs at each other and at the enemies between them.

From videos of the live event: https://www.youtube.com/watch?v=LOxgfwJ28cY (a whole match), https://www.youtube.com/watch?v=RPssQyzcBXE,
https://www.youtube.com/watch?v=DA3p_1KzD1k and https://www.youtube.com/watch?v=uf8lwfL_8W0
- A Lightbearer is 12 points, a mini-boss 50, an overlord 6, an elite 3, any other enemy 1. Four minutes, or until a team has enough. In the first matches
  400 were enough, later 600: that is what the client's table has, too (winScore).
- Everybody has 99 snowballs. A Powerful Snowball lies in a purple light, and there are three at once. Of two cannons with five shots the news comes
  when 1:25 is left.
- Who has no health left is a snowman for some seconds, with a red bar that runs out. Teammates can get him back; the points are for the end of it.
  Who comes back at the base has an overshield for eight seconds.
- The snowman of a team grows with its points: at about 92, 175 and 355 in RPssQyzcBXE. The client's SnowBallBoxData has 40, 100, 180, 350 and 500.
- At 2:28 both mini-bosses come (the client names one of them as the target), and the Powerful Snowballs of the level script's second lot at half time.
From a recording of a live match, 175 of its 240 seconds (given by a player, 2027-01-02, docs/pvp.md): which enemies come where and when (COMES), the three
lots of Powerful Snowballs, which do not come again once they are taken, and no other piles; the cannons; how a snowman melts; the overshield; the slots.
From the level script: all places, and what the gifts at the snowman do on each level (the names of their folders: faster, less damage, back on his feet,
more damage, recovery).
The client also has three buckets for snowballs (SnowBallBox). No level script has a place for them, and none of the videos shows one: so they are not here.
Ours: how strong the gifts are and how long they last, when a gift is there again, how many come at the places that the recording shows only from afar, that
a group comes at once (live: one after the other within three seconds), and how the bots play."""
import math
import random
import re
import time

import bots
import combat
import gate
import medley
import missions
import strikes

ROUNDS, RESERVE = 99, 1000000  # as live: he can load again as often as he wants
SNOWBALL, POWERFUL, FORM = "o3959_11", "o3960", "102"  # WeaponData; the cannon's SkillLiteTransformData
# What the client calls the two slots (UConst.EQUIP_SLOT_SNOWBALL and its _GOLD), and the live server, too
SLOT, GOLD = "snowball", "snowball_gold"
RANKS = {1: ("Normal", 1), 2: ("Elite", 3), 3: ("Head", 6), 5: ("MiniBoss", 50)}  # numericTier -> the client's name for it, points
LIGHTBEARER = 12
LEVELS = 40, 100, 180, 350, 500  # SnowBallBoxData.exp, if the table is not there
MELTS, SLOW = 800 / 120, -0.5  # seconds: live he has 800 and loses 12 in each tenth; and he goes at half the speed
SHIELD = 600.0, 8.0  # the overshield at the base, and its seconds
DREG, WRETCH, SHANK, VANDAL, MARAUDER, CAPTAIN, RIFLE = ("Common_Fallen_" + kind for kind in (
    "Dreg_Pistol_Normal", "Wretch_Spear_Normal", "Shank_Sniper_Normal", "Vandal_Rifle_Normal", "Marauder_Blade_Normal", "Captain_Blade_Elite", "Captain_Rifle_Elite"))
THRALL, CURSED, ACOLYTE, SHREDDER, FIRE, WIZARD = ("Common_Hive_" + kind for kind in (
    "Thrall_Default_Normal", "Thrall_Cursed_Normal", "Acolyte_Shredder_Normal", "Acolyte_Shredder_Elite", "Acolyte_SoulfireRifle_Normal", "Wizard_Default_Elite"))
# Seconds after the beginning, the spawn point of the level script, who comes there. Two points have the same name twice: the first one is that further to the west
COMES = [
    (1.4, "蓝方广场前草怪", [DREG] * 3), (1.4, "红方广场前草怪", [ACOLYTE] * 3), (1.4, "蓝方塔草怪", [DREG] * 2), (1.4, "红方塔草怪", [ACOLYTE] * 2),
    (1.8, "fallen边路草怪", [THRALL] * 3), (1.8, "hive边路草怪", [DREG] * 3),  # the names have the two sides the wrong way round
    (2.6, "hive边路精英团草怪", [THRALL] * 3), (2.6, "hive边路精英团精英", [SHREDDER, CURSED, CURSED]),
    (3.0, "fallen边路精英团草怪", [SHANK] * 3), (2.8, "fallen边路精英团精英", [RIFLE, MARAUDER, MARAUDER]),
    (3.0, "hive边路草怪+精英", [WIZARD, ACOLYTE, ACOLYTE]), (2.8, "hive边路精英+草怪", [CAPTAIN, VANDAL, VANDAL]),
    (51.4, "fallen边路head", ["Common_Fallen_PrimeServitor_Default_Head"]), (51.4, "hive边路head", ["Common_Hive_Knight_Boomer_Head"]),
    (52.6, "boss额外草怪", [DREG] * 2, [ACOLYTE] * 2), (93.8, "fallen边路boss草怪", [DREG] * 2), (97.7, "hive边路boss草怪", [FIRE] * 2),
    (121.4, "hive边路head2", ["Common_Fallen_Captain_Blade_Head"], ["Common_Hive_Knight_Cleaver_Head"]),
    (122.6, "fallen边路草怪", [THRALL] * 3), (122.8, "hive边路草怪", [DREG] * 3), (122.8, "蓝方广场右草怪", [WRETCH] * 3), (123.0, "蓝方广场左草怪", [WRETCH] * 3),
    (123.0, "红方广场右草怪", [ACOLYTE] * 3), (123.0, "红方广场左草怪", [ACOLYTE] * 3)]  # the last one is not in the recording: as its neighbour
BOSSES, CANNONS, SECOND, LEFT = 90.3, 140.3, 145.3, 30.0
MOST = 60  # enemies on the map
NEAR, REACH = 2.0, 4.0  # metres to what lies there, and to a button
LATER = 40.0  # seconds until a gift is there again
GIFT, FASTER, GUARD, FORCE, HEALS = 15.0, 0.2, 0.7, 1.5, 60.0  # seconds; what the gifts do
FASTER_1, GUARD_2, BACK_3, FORCE_4, HEALS_5 = range(1, 6)
HELPS, MINDS = 2.0, 25.0  # a bot needs so many seconds; and minds a teammate so near
TARGET, HURRY, GUNS = "ts01263", "ts01262", "ts01261"  # MessageData
YOURS, TEAM = "ts01272", ("ts01275", "ts01276")
POWER = "ts01260"
SNOWMAN, FIRST, TENTH, CANNON, BOTH, BOSS = 4001, 4011, 4013, 4015, 4017, 4021  # SysVoiceResourceData: red. Blue is always the next one
SIDES = "红", "蓝"  # red and blue in the names of the level script, in the order of the camps. 101 is red in the live match, too
SMALL = "s5206", "s5207"  # who is a snowman himself


def name(thing):
    return (thing.get("Edit") or {}).get("editName") or ""


def named(place, kind, start=""):
    """{key: (thing, position)}"""
    return {key: (thing, tuple(missions.place(thing))) for key, thing in missions.script(place).items()
            if thing["Type"] == kind and name(thing).startswith(start) and missions.place(thing)}


def levels():
    table = combat.table("SnowBallBoxData")
    return tuple(table[str(level)]["exp"] for level in range(1, 6)) if all(str(level) in table for level in range(1, 6)) else LEVELS


class Near:
    """Somebody is a snowman. by: what Match.killed wants to hear of who has done it, or None."""
    def __init__(self, by, now):
        self.by, self.then, self.helper, self.since = by, now, None, 0.0


class Snow(medley.Rules):
    def __init__(self, match):
        super().__init__()
        self.match, self.original, self.held, self.empty = match, {}, {}, {}
        self.near, self.gifts, self.gone = {}, {}, set()  # one -> Near; one -> {which gift: until when}; who is dead
        self.piles, self.again = {}, []  # entity id -> (key, thing, position); [(when, key, thing, position)]
        self.boxes, self.men, self.grown = {}, {}, dict.fromkeys(match.camps, 0)  # entity id -> (camp, level, position); camp -> entity id; camp -> level
        self.guns, self.due, self.felled = {}, [], dict.fromkeys(match.camps, 0)  # entity id -> (key, position); [(seconds, what)]; camp -> how many
        self.slain_, self.said, self.start = set(), set(), 0.0
        self.scores, self.steps = False, levels()

    # ---- telling ----
    def tell(self, one, call, *args):
        if one not in self.match.squad.here:
            with one.crew.only():
                one.entity_call(call, *args, eid=one.avatar_id)

    def all(self, call, *args):
        for one in self.match.everybody():
            self.tell(one, call, *args)

    def say(self, number, camp=None):
        """The commentator comments on it, each thing once."""
        number += self.match.camps.index(camp) if camp else 0
        if number not in self.said:
            self.said.add(number)
            self.all("PlaySystemVoice", number)

    # ---- the match ----
    def begin(self):
        place, host = self.match.place, self.match.session
        self.start = time.monotonic()
        self.due = sorted([*((when, lambda what=(where, *who): self.wave(*what)) for when, where, *who in COMES),
                           (BOSSES, self.bosses), (BOSSES, lambda: self.powerful("第1批")), (CANNONS, self.cannons), (SECOND, lambda: self.powerful("第2批")),
                           (self.match.seconds - LEFT, lambda: self.all("ScreenNotify", HURRY))], key=lambda one: one[0])
        script = missions.script(place)
        for camp, side in zip(self.match.camps, SIDES):
            for key, (thing, spot) in named(place, "SnowmanEntity", side).items():
                self.men[camp] = host.create_in_space("SnowmanEntity", {**missions.ids(script, key), "level": 0}, spot)
        self.powerful("第0批", notify=False)
        for one in self.match.everybody():
            self.joined(one)

    def lay(self, key, thing, spot):
        """Powerful Snowballs. Who walks over them has them."""
        eid = self.match.session.create_in_space("InteractEntity", {**missions.ids(missions.script(self.match.place), key),
                                                                    "charid": thing["Property"]["charid"], "Interact_enable": 0}, spot)
        self.piles[eid] = key, thing, spot

    def powerful(self, group, notify=True):
        for key, (thing, spot) in named(self.match.place, "SnowBallPile", group).items():
            self.lay(key, thing, spot)
        if notify:
            self.all("ScreenNotify", POWER)

    def joined(self, one):
        """He has nothing but snowballs. His own weapons are not touched."""
        if one in self.match.squad.here:
            one.wield(SNOWBALL)
            return
        uid = f"snow_{one.avatar_id.decode()}"
        self.drop(one)
        self.original.setdefault(one, (one.equipped, one.ammo, one.slot, uid))  # he can be welcomed twice: his own ones are those of the first time
        one.others.pvp.arsenal = self
        one.equipped, one.ammo, one.slot = {SLOT: (uid, SNOWBALL)}, {}, SLOT
        self.gives(one, SLOT, uid, SNOWBALL)
        one.arm()
        self.hand(one, SLOT)
        self.tell(one, "ScreenNotify", TEAM[self.match.camps.index(self.match.side(one))])

    def gives(self, one, slot, uid, weapon):
        me = one.avatar_id
        one.set_attr(me, ["Backpack_weaponData", uid], gate.weapon_record(uid, weapon, int(time.time())), gate.PROP_AMAP)
        one.set_attr(me, ["Equip_showWeaponItems", slot], {"weaponID": weapon, "dyeColor": 0}, gate.PROP_AMAP)
        one.set_attr(me, ["Equip_weaponUid", slot], uid)

    def hand(self, one, slot):
        one.slot = slot
        one.draw(slot)
        one.abilities.hold(one.ammo[slot][1])

    def tick(self, now):
        passed = now - self.start
        while self.due and passed >= self.due[0][0]:
            self.due.pop(0)[1]()
        for one in [one for one in self.gone if not one.combat.dead]:
            self.gone.discard(one)
            one.overshield.add(*SHIELD)
        self.melt(now)
        self.lights(now)
        self.hands(now)
        self.match.session.crew.bots.lures(now)
        for at in [one for one in self.again if now >= one[0]]:
            self.again.remove(at)
            at[1]()
        for camp, points in self.match.game.points.items():
            while self.grown[camp] < len(self.steps) and points >= self.steps[self.grown[camp]]:
                self.grow(camp)

    def grow(self, camp):
        """The snowman of this team is bigger, and has other gifts."""
        host, script = self.match.session, missions.script(self.match.place)
        self.grown[camp] = level = self.grown[camp] + 1
        if camp in self.men:
            host.set_props(self.men[camp], {"level": level})
        host.set_attr(self.match.data, ["campInfo", camp, "snowmanLevel"], level)
        side = self.match.camps.index(camp)
        if SNOWMAN + 2 * level - 2 + (1 - side) not in self.said:  # she only speaks of the first team that gets so far
            self.say(SNOWMAN + 2 * level - 2, camp)
        for eid in [eid for eid, (whose, *_) in self.boxes.items() if whose == camp]:
            self.takes_away(eid, self.boxes)
        for key, (thing, spot) in named(self.match.place, "SnowBallTreasureBox", SIDES[side]).items():
            if re.match(rf"{SIDES[side]}方-{level}级", name(thing)):
                self.box(script, key, thing, spot, camp, level)

    def box(self, script, key, thing, spot, camp, level):
        if self.grown[camp] == level and not self.match.over:
            self.boxes[self.match.session.create_in_space("InteractEntity", {
                **missions.ids(script, key), "charid": thing["Property"]["charid"], "Interact_enable": 1,
                **strikes.usable(thing["Interact"]["textMultiInteracts"], 0, None)}, spot)] = camp, level, spot, key, thing

    def takes_away(self, eid, where):
        where.pop(eid, None)
        if eid in self.match.session.guids:
            self.match.session.remove_entity(eid)

    # ---- enemies ----
    def add(self, kind, spot, yaw=0.0):
        host = self.match.session
        return host.enemies.add(kind, list(spot), yaw, combat.health(kind, host.combat.scene, 1))

    def alive(self):
        host = self.match.session
        return sum(host.monsters.get(one.eid, 0) > 0 for group in host.enemies.groups for one in group.members)

    def wave(self, where, *groups):
        """Those of one spawn point, or of the two with this name."""
        spots = sorted(spot for thing, spot in named(self.match.place, "BatchSpawn", where).values() if name(thing) == where)
        for (x, y, z), kinds in zip(spots, groups):
            eids = []
            for turn, kind in enumerate(kinds[:max(0, MOST - self.alive())]):
                angle, away = math.tau * turn / len(kinds), 2 if len(kinds) > 1 else 0
                eids.append(self.add(kind, (x + away * math.sin(angle), y, z + away * math.cos(angle))))
            self.match.session.enemies.together(eids)

    def bosses(self):
        for thing, spot in named(self.match.place, "Monster").values():
            self.add(thing["PrefabID"], spot, missions.turn(missions.script(self.match.place), thing))
        self.all("ScreenNotify", TARGET)

    def slain(self, monster, enemy, by):
        """One of the match has beaten an enemy. by: his entity id."""
        one = next((one for one in self.match.everybody() if one.avatar_id == by), None)
        if not enemy or monster in self.slain_:
            return
        self.slain_.add(monster)
        tier = combat.table("BasePrefab/MonsterPrefab").get(enemy.prefab_id, {}).get("numericTier", 1)
        if tier == 5:  # the Powerful Snowballs around the place of each of the two
            group = {"HeavyShank": "bossshank", "Ogre": "hiveboss"}.get(next((part for part in ("HeavyShank", "Ogre") if part in enemy.prefab_id), ""))
            if group:
                self.powerful(group, notify=False)
        if one and not self.match.over:
            rank, points = RANKS.get(tier, RANKS[1])
            self.tell(one, "SnowBallFight.SyncKillMonster", rank, points)
            if tier == 5:
                self.say(BOSS, self.match.side(one))
            self.gain(self.match.side(one), points)

    def gain(self, camp, points):
        before = dict(self.match.game.points)
        if not any(before.values()):
            self.say(FIRST, camp)
        self.match.game.score(camp, points)
        self.match.scored(before)

    # ---- who has no health left ----
    def falls(self, one, by=None):
        """Returns whether he is not dead yet. by: who has done it, if it was a player: (session, weapon, weak, skill)."""
        now = time.monotonic()
        if one in self.near or self.match.over:
            return False
        if self.gifts.get(one, {}).pop(BACK_3, 0.0) > now:
            one.combat.show(**one.combat.full)
            return True
        self.near[one] = Near(by, now)
        self.drop(one)
        one.combat.show(hp=one.combat.full["hp"], shield=0.0)
        self.looks(one, SMALL[self.match.camps.index(self.match.side(one))])
        return True

    def looks(self, one, charid):
        props = {"SnowBallFight_snowmanCharID": charid}
        if one in self.match.squad.here:
            one.others.public.update(props)
            for other in one.seen_by():
                other.set_props(one.avatar_id, props)
        else:
            one.set_props(one.avatar_id, props)
        one.traits.favors.pop("melting", None)
        if charid:
            one.traits.favor("melting", MELTS, pace=SLOW)

    def saved(self, one):
        """A teammate has helped him."""
        if self.near.pop(one, None):
            self.looks(one, "")
            one.combat.show(**one.combat.full)

    def melt(self, now):
        for one, near in list(self.near.items()):
            if one.combat.dead:
                self.ends(one)
                continue
            self.helped(one, near, now)
            if one not in self.near or now < near.then + 0.5:
                continue
            body, seconds, near.then = one.combat, now - near.then, now
            body.hurt = now  # nothing of it comes back meanwhile
            left = body.life["hp"] - body.full["hp"] * seconds / MELTS
            if left > 0:
                body.show(hp=left, shield=0.0)
            elif one in self.match.squad.here:
                body.lose(1e6, near.by[0].avatar_id.decode() if near.by else "", now)
                self.ends(one)
            else:
                body.show(hp=0.0, shield=0.0)
                body.die(None, self.match.birth(one))
                self.ends(one)

    def ends(self, one):
        """He is dead. The points are for who has made a snowman of him, if nobody else has finished him."""
        near = self.near.pop(one, None)
        if near:
            self.looks(one, "")
            if near.by and near.by[0] in self.match.count:
                by, weapon, weak, skill = near.by
                self.match.killed(one, by, weapon, weak, skill)

    def helped(self, one, near, now):
        """By a bot: who is next to him for two seconds. A player does it with the button (revive.py)."""
        bot = next((bot for bot in self.match.squad.here if bot is not one and self.match.side(bot) == self.match.side(one) and self.able(bot)
                    and math.dist(bot.position, one.position) < NEAR + 0.5), None)
        if bot is not near.helper:
            near.helper, near.since = bot, now
        elif bot and now >= near.since + HELPS:
            self.saved(one)

    def able(self, one):
        return not one.combat.dead and one not in self.near

    def killed(self, who, by):
        if self.near.pop(who, None):
            self.looks(who, "")
        camp = self.match.side(by)
        self.felled[camp] += 1
        if not any(self.match.game.points[other] for other in self.match.camps if other != camp) and self.match.game.points[camp] <= 1:
            self.say(FIRST, camp)
        if self.felled[camp] == 10:
            self.say(TENTH, camp)
        return LIGHTBEARER - 1  # Control has counted one

    def birth(self, one):
        """Each team has its own base."""
        side = SIDES[self.match.camps.index(self.match.side(one))]
        script = missions.script(self.match.place)
        spots = [spot for thing, spot in named(self.match.place, "RebornPoint").values()
                 if name(script.get((thing.get("Edit") or {}).get("parent")) or {}).startswith(side)]
        other = next((spot for _, spot in named(self.match.place, "SnowmanEntity", side).values()), None)
        if not spots:
            return None
        spot = random.choice(spots)
        return spot, math.atan2(other[0] - spot[0], other[2] - spot[2]) if other else 0.0

    # ---- what one has in his hands ----
    def slot(self, one, slot):
        """Which one he has in his hands when his client says this."""
        return GOLD if slot in (GOLD, "energy") and GOLD in one.ammo else SLOT

    def endless(self, weapon):
        return False

    def filled(self, weapon, loaded, reserve):
        return (ROUNDS, RESERVE) if weapon == SNOWBALL else (loaded, 0)

    def against(self, one, weapon, explosion):
        """What a hit costs an enemy: here everybody is the same."""
        bullet = combat.weapon(weapon)[1]
        return (bullet.get("maxExplosiveDamageMonster" if explosion else "maxHitDamageMonster") or 0.0) * self.force(one)

    def force(self, one):
        return 0.0 if one in self.near else FORCE if self.has(one, FORCE_4) else 1.0

    def guard(self, one):
        return GUARD if self.has(one, GUARD_2) else 1.0

    def has(self, one, gift):
        return self.gifts.get(one, {}).get(gift, 0.0) > time.monotonic()

    def lights(self, now):
        """What lies there."""
        for one in self.match.here():
            if one in self.match.squad.here or not one.arrived or not one.position or not self.able(one) or strikes.HAND in one.ammo or SLOT not in one.ammo:
                continue
            for eid, (key, thing, spot) in list(self.piles.items()):
                if math.dist(one.position, spot) > NEAR:
                    continue
                if self.loads(one):
                    self.takes_away(eid, self.piles)

    def loads(self, one):
        """Three Powerful Snowballs, in his hands at once. Not if he still has all."""
        size = combat.magazine(POWERFUL)[0]
        if one.ammo.get(GOLD, (0, 0, 0))[2] >= size:
            return False
        uid = f"gold_{one.avatar_id.decode()}"
        if GOLD not in one.ammo:
            one.equipped[GOLD] = uid, POWERFUL
            self.gives(one, GOLD, uid, POWERFUL)
        one.ammo[GOLD] = [uid, POWERFUL, size, 0]
        one.show_ammo(GOLD, reloaded=True)
        self.hand(one, GOLD)
        return True

    def hands(self, now):
        for one in list(self.original):
            if self.has(one, HEALS_5) and self.able(one):
                one.combat.heal(HEALS / 10)
            if GOLD in one.ammo and one.ammo[GOLD][2] <= 0 and strikes.HAND not in one.ammo:
                if now >= self.empty.setdefault((one, GOLD), now + 0.5):  # the last one still flies
                    self.empty.pop((one, GOLD))
                    self.without(one)
            if one in self.held:
                if strikes.HAND not in one.ammo or one.slot != strikes.HAND:
                    self.drop(one)
                elif one.ammo[strikes.HAND][2] <= 0 and now >= self.empty.setdefault((one, FORM), now + 1.0):
                    self.drop(one)

    def without(self, one):
        """No Powerful Snowball any more."""
        if one.ammo.pop(GOLD, None):
            uid = one.equipped.pop(GOLD)[0]
            me = one.avatar_id
            if SLOT in one.ammo and strikes.HAND not in one.ammo:
                self.hand(one, SLOT)
            one.set_attr(me, ["Equip_weaponUid", GOLD], "")
            one.set_attr(me, ["Equip_showWeaponItems", GOLD], None)
            one.set_attr(me, ["Backpack_weaponData", uid], None)

    def cannons(self):
        script = missions.script(self.match.place)
        places = [(key, spot) for key, (thing, spot) in named(self.match.place, "InteractWeaponEntity").items()]
        for key, spot in random.sample(places, min(2, len(places))):
            self.guns[self.match.session.create_in_space("InteractWeaponEntity", {
                **missions.ids(script, key), "sunshinePrefabID": "xueqiupao", "GuideUI_visible": 1, "GuideUI_style": 1, "GuideUI_offset": [0, 1.5, 0],
                **strikes.usable(41, 0, None, pickUpLiteTransformID=int(FORM))}, spot)] = key, spot
        self.all("ScreenNotify", GUNS)

    def take(self, one, eid):
        """He has pressed a button: a cannon or a gift."""
        if self.match.over or not one.arrived or not one.position or one not in self.match.here() or not self.able(one):
            return False
        if eid in self.boxes:
            return self.opens(one, eid)
        if eid not in self.guns or one in self.held or strikes.HAND in one.ammo or math.dist(one.position, self.guns[eid][1]) > REACH:
            return False
        key = self.guns[eid][0]
        thing = missions.script(self.match.place)[key]
        old = strikes.arm(one, FORM, eid, {"belongEtsName": thing["script"], "entityType": thing["Type"], "entityKey": key}, loaded=True)
        if old is None:
            return False
        del self.guns[eid]
        self.held[one] = eid, old
        camp = self.match.side(one)
        mates = [other for other in self.held if self.match.side(other) == camp]
        if BOTH not in self.said and len(mates) == 2:
            self.say(BOTH, camp)
        elif not {CANNON, CANNON + 1} & self.said:
            self.say(CANNON, camp)
        self.match.session.set_props(eid, {"Interact_num": 0, "GuideUI_visible": 0, "visible": False})
        return True

    def drop(self, one):
        self.empty.pop((one, FORM), None)
        if one in self.held:
            eid, old = self.held.pop(one)
            temporary = one.ammo.get(strikes.HAND)
            strikes.disarm(one, FORM, old)
            if temporary:
                one.set_attr(one.avatar_id, ["Equip_weaponUid", strikes.HAND], "")
                one.set_attr(one.avatar_id, ["Equip_showWeaponItems", strikes.HAND], None)
                one.set_attr(one.avatar_id, ["Backpack_weaponData", temporary[0]], None)
            if eid in self.match.session.guids:
                self.match.session.remove_entity(eid)

    def opens(self, one, eid):
        camp, level, spot, key, thing = self.boxes[eid]
        if camp != self.match.side(one) or math.dist(one.position, spot) > REACH:
            return False
        now = time.monotonic()
        self.takes_away(eid, self.boxes)
        self.again.append((now + LATER, lambda: self.box(missions.script(self.match.place), key, thing, spot, camp, level)))
        self.gifts.setdefault(one, {})[level] = now + (math.inf if level == BACK_3 else GIFT)
        if level == FASTER_1:
            one.traits.favor("snowman", GIFT, pace=FASTER)
        self.tell(one, "ScreenNotify", YOURS)
        return True

    # ---- who is not there any more ----
    def died(self, one):
        if one not in self.gone:
            self.gone.add(one)
            self.gifts.pop(one, None)
            self.ends(one)
            self.drop(one)
            if one in self.original:
                self.without(one)
                if SLOT in one.ammo:
                    one.ammo[SLOT][2] = ROUNDS
                    one.show_ammo(SLOT, reloaded=True)

    def left(self, those):
        for one in [one for one in {*self.original, *self.near} if one not in those]:
            self.clear(one)

    def clear(self, one):
        if self.near.pop(one, None):
            self.looks(one, "")
        self.gifts.pop(one, None)
        self.gone.discard(one)
        if one not in self.original:
            return
        self.drop(one)
        self.without(one)
        one.others.pvp.arsenal = None
        one.equipped, one.ammo, one.slot, uid = self.original.pop(one)
        me = one.avatar_id
        one.set_attr(me, ["Equip_weaponUid", SLOT], "")
        one.set_attr(me, ["Equip_showWeaponItems", SLOT], None)
        one.set_attr(me, ["Backpack_weaponData", uid], None)
        if one.slot in one.ammo:
            one.draw(one.slot)
            one.abilities.hold(one.ammo[one.slot][1])

    # ---- the bots ----
    def wants(self, bot):
        """Where a bot would rather go than to an opponent: to a teammate who melts, else to an enemy that is nearer than any of the others."""
        mates = [one.position for one in self.near if one is not bot and self.match.side(one) == self.match.side(bot)
                 and math.dist(one.position, bot.position) < MINDS]
        if mates:
            return tuple(min(mates, key=lambda spot: math.dist(spot, bot.position)))
        host = self.match.session
        those = [tuple(one.pos) for group in host.enemies.groups for one in group.members if host.monsters.get(one.eid, 0) > 0]
        those += [tuple(one.position) for one in self.match.squad.opponents(bot)]
        return min(those, key=lambda spot: math.dist(spot, bot.position), default=None)

    def hunts(self, bot, now):
        """Nobody of the others is there: he throws at an enemy."""
        voice, host = self.match.session.crew.bots, self.match.session
        enemy = min((one for group in host.enemies.groups for one in group.members if host.monsters.get(one.eid, 0) > 0 and not one.immune and not one.arrival
                     and math.dist(one.pos, bot.position) < SEES), key=lambda one: math.dist(one.pos, bot.position), default=None)
        if not enemy or now < bot.again:
            return
        bot.face(enemy.pos)
        if self.match.squad.fires(bot, enemy.pos, now, bots.HITS, enemy.eid):
            voice.hit(bot, enemy, self.against(bot, bot.gun, False) + self.against(bot, bot.gun, True))


SEES = 25.0  # metres: whether there is a wall in between the server does not know
