"""START SOLO: the player goes with bots who are his own characters (docs/bots.md, "Start Solo").

The button is ours: server/client/doubles.py puts it beside START MATCHMAKING. It leads to the room in which the live game had its players choose their
characters (activity state 3, docs/races.md). Each place of a bot has one of the player's characters, drawn at the beginning, and a button to take
another one. What such a bot has with him is what the player has given that character: his looks, his weapons with their level, stars and mods, and his
artifacts (Double). He plays as all bots do (bots.py)."""
import base64
import functools
import json
import math
import os
import random
import time

import artifacts
import bots
import characters
import clientcode
import combat
import emanare
import gate
import hotfix
import races
import relics
import wardrobe

CHOOSING = races.CHOOSING
CHOICE = races.CHOICE
OURS = "lightkeeper doubles"  # how our half in the client marks what it says (battlepass.cs_Recharge__CheckRechargeValid)
PLACES = "lightkeeper:places"  # stands in our half in the client for the numbers of the activities
CLIENT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "client", "doubles.json")
BURST = 0.5, 0.9  # seconds that a burst takes: 5 to 9 shots with the rifle of the other bots (bots.SHOTS). Ours
LONGEST_NAME = 24


@functools.lru_cache(1)
def tree():
    with open(CLIENT, encoding="utf-8") as f:
        return json.load(f)


@functools.lru_cache(1)
def places():
    """The activities and playlists that get the button."""
    return [int(one) for one, rules in combat.table("ActivityRuleData").items() if possible([int(g) for g in rules.get("gamePlayList") or [one]])]


def filled(value, text):
    """What tools/clientmods.py has made, with the text in the place of PLACES."""
    if isinstance(value, dict):
        return {key: filled(one, text) for key, one in value.items()}
    if isinstance(value, list):
        return [filled(one, text) for one in value]
    return text if value == PLACES else value


def buttons():
    """Our half in the client, for hotfix.send. Nothing without runtime/opmap.json."""
    table = hotfix.opnames()
    return [clientcode.body(filled(tree()["mod"], ",".join(map(str, places()))), table)] if table else []


def score(session, role):
    """The parts of the Power of a character, as the room adds them up (ActivityUIHelper.GetTeammateRoleSum)."""
    return {"roleLevelScore": session.relics.power(role)}


def weapon_of(session, role, slot="kinetic"):
    """The record of what this character carries there."""
    return session.weapons.get(session.characters.equips.get(role, {}).get(slot), {})


def unlocked(session):
    """The characters that he can play: here all of them (characters.py)."""
    return [role for role in characters.everybody() if role in session.characters.equips and role in session.relics.levels]


def shown(session, role, name, **more):
    """What the room shows of a character of the player."""
    avatar, looks, data = session.avatar, session.wardrobe.look(role), characters.everybody().get(role, {})
    wolf, saved = role == characters.WOLF, session.relics.saved(role)
    life = health(session, role)
    return {"uid": "", "roleID": role, "name": name, "level": 1, "teamNo": 1, "team_level": avatar.get("teamLevel", 1), "chapter_level": 1, "camp": 2,
            "choseState": 1, "isLeader": False, "load": 0, "plaqueID": 0, "guildBrief": "", "curTitle": 0, "curRankTitle": {}, "memberList": [],
            "stickerData": races.STICKERS, "skinColor": {}, "roleDress": looks[wardrobe.DRESS], "reliquaryDress": looks[wardrobe.RELIC],
            "showHelmet": bool(saved.get("showHelmet", True)), "bodyType": avatar.get("bodyType", 0) if wolf else data.get("bodyType", 0),
            "faceID": avatar.get("faceId", "fh01"), "faceCreateData": avatar.get("faceCreateData") or {},
            "talentNum": session.relics.number(role, relics.TALENTS), "haloEffectLevel": session.relics.number(role, relics.HALO),
            "maxhp": life["hp"], "maxshield": life["shield"], "online": 1, **score(session, role), **more}


def strong(session, role):
    """What his team level, his artifacts and Emanare make of a character, as Combat.grow for the one he plays: (numbers of the level, those of the
    artifact class, {attribute: share})."""
    level = combat.table("RoleTeamLevelData").get(str(session.relics.team_level), {})
    more, bonuses = session.artifacts.artifact_class(session.artifacts.worn(role)), session.artifacts.bonuses(role)
    bonuses.update(session.emanare.brings())
    return level, more, bonuses


def health(session, role):
    level, more, bonuses = strong(session, role)
    return {"hp": (level.get("baseHp", 250) + more.get("addHp", 0) + bonuses[emanare.HEALTH]) * (1 + bonuses[artifacts.HEALTH]),
            "shield": (level.get("baseShield", 500) + more.get("addShield", 0) + bonuses[emanare.SHIELD]) * (1 + bonuses[artifacts.SHIELD])}


class Double:
    """One of the player's characters in the place of a bot, as the player has equipped him when they go."""
    def __init__(self, session, name):
        self.session, self.eid, self.name, self.role = session, base64.b64encode(gate.object_id()), name, None
        self.weapons, self.health, self.looks = {}, dict(bots.HEALTH), {}

    def become(self, role, name=None):
        self.role, self.name = role, name or self.name

    def shown(self):
        return shown(self.session, self.role, self.name)

    def pack(self):
        """They go: what he has with him now stays with him until the end."""
        session, role = self.session, self.role
        data, wolf = characters.everybody().get(role, {}), role == characters.WOLF
        self.weapons = {slot: dict(weapon) for slot in ("kinetic", "energy") if (weapon := weapon_of(session, role, slot)).get("weaponID")}
        self.health, (level, more, self.bonuses) = health(session, role), strong(session, role)
        self.more = more.get("addDamage", 0.0)
        self.defence = level.get("baseDefence", 0) + more.get("addDefence", 0) + self.bonuses[emanare.DEFENCE]
        self.skill = level.get("baseAbility", 0) + self.bonuses[emanare.STRENGTH]
        avatar = session.avatar
        self.looks = {"charid": avatar.get("prefabID") or gate.DEFAULT_PREFAB if wolf else data.get("charid"),
                      "bodyType": avatar.get("bodyType", 0) if wolf else data.get("bodyType", 0), "Dress_dressData": session.wardrobe.look(role)}
        if wolf and avatar.get("faceCreateData"):
            self.looks.update(Head_faceID=avatar["faceId"], Head_faceCreateData=avatar["faceCreateData"])
        return self

    @property
    def pace(self):
        return pace(self.gun)

    @property
    def gun(self):
        return self.weapons.get("kinetic", {}).get("weaponID") or bots.WEAPONS["kinetic"]

    def card(self):
        """As Strikes.card, for the loading screen."""
        return {"id": self.eid.decode(), "uid": 0, "name": self.name, "roleID": self.role, "camp": 2, "teamNo": 1,
                "team_level": self.session.avatar.get("teamLevel", 1), "chapter_level": 1, "plaqueID": 0, "curTitle": 0, "curRankTitle": {}, "guildBrief": ""}

    def force(self, prefab_id, away, explosion=False):
        """How much harder than its number his weapon hits, as Combat.strength: its level, stars and mods, and his artifacts. Without perks, traits and
        talents: those are about what a player does."""
        weapon = self.weapons.get("kinetic") or {"weaponID": self.gun}
        gun = combat.table("WeaponData").get(self.gun, {})
        return (combat.better(weapon) * (1 + self.bonuses[emanare.WEAPONS] + self.bonuses[emanare.PRIMARY]) * self.stronger(gun.get("elementType"), artifacts.PRIMARY)
                * (1 + self.session.weaponry.extra(weapon, prefab_id, away, False, explosion)))

    def strength(self, enemy, away):
        """What a shot of his costs an enemy, if it hits: the bullet, and what goes off around it."""
        bullet = combat.weapon(self.gun)[1]
        near, far, least = bullet.get("hitRange", 0.0), bullet.get("maxDecayRange", 0.0), min(1.0, bullet.get("minDamageRatio", 1.0))
        fades = max(least, 1 - (away - near) * (1 - least) / (far - near)) if near < far and away > near else 1.0
        blast = bullet.get("maxExplosiveDamageMonster", 0.0)
        return (bullet.get("maxHitDamageMonster", 25.0) * combat.pellets(self.gun) * fades * self.force(enemy.prefab_id, away)
                + (blast * self.force(enemy.prefab_id, away, True) if blast else 0.0))

    def stronger(self, element, kind):
        """As Combat.force."""
        return (1 + self.bonuses[kind] + self.bonuses[artifacts.ELEMENTS.get(element)]) * (1 + self.more)

    def skilled(self):
        """The same for his ability."""
        element = combat.table("RoleData").get(self.role, {}).get("elementType")
        return (1 + self.skill / combat.SKILL) * self.stronger(element, artifacts.ABILITIES) * (1 + self.bonuses[emanare.ABILITIES])

    def harder(self, bot, enemy):
        """As Combat.harder, with his own defence in the place of the player's."""
        fight = bot.host.combat
        level = fight.level
        return fight.harder(enemy) / max(0.01, fight.toughness(enemy)) * (1 - self.defence / (self.defence + combat.DEFENCE_LEVEL * level + combat.DEFENCE)) * (1 - self.bonuses[artifacts.TOUGH])


@functools.lru_cache(None)
def pace(gun):
    """(seconds from one shot to the next, (least, most) shots of a burst, seconds that he rests at least) with this weapon. A burst takes as long as with
    the rifle, whatever it is fired with; who has emptied his magazine with it loads again. Ours."""
    arm = combat.weapon(gun)[0]
    load = arm.get("reloadTime") or 0.0
    every, holds = arm.get("intervalTime") or max(load, 0.5), max(1, int(arm.get("capacity") or 1))  # a bow has no interval: it is drawn again
    shots = tuple(max(1, min(holds, round(seconds / every))) for seconds in BURST)
    return every, shots, load if shots[1] >= holds else 0.0


class Room:
    """The choice before they go."""
    def __init__(self, session, strike, count):
        self.session, self.strike, self.ready, self.told = session, strike, False, {}
        self.until, self.paused = time.monotonic() + CHOICE, None
        mine = [role for role in unlocked(session) if role != session.characters.role]
        drawn = random.sample(mine, min(count, len(mine)))
        self.bots = [Double(session, name) for name, *_ in bots.names(count)][:len(drawn)]
        for bot, role in zip(self.bots, drawn):
            bot.become(role, self.title(role))

    def title(self, role):
        """[Bot] and the character, in the player's language if his client has said the names (Strikes.names)."""
        name = self.session.strikes.names.get(role)
        return f"[Bot]{name}" if name else None

    def entries(self):
        """Match_roleDict: the player and the bots."""
        session, avatar = self.session, self.session.avatar
        me = shown(session, session.characters.role, avatar.get("name", ""), uid=int(avatar["roleid"]), isLeader=True)
        return {session.avatar_id.decode(): me, **{bot.eid.decode(): bot.shown() for bot in self.bots}}

    def open(self):
        session, me = self.session, self.session.avatar_id
        self.told = self.entries()
        session.set_props(me, {"Match_matchDungeonNo": 0, "Match_quitPunish": False, "Match_pauseRoleChose": False})
        session.set_map(me, "Match_roleDict", self.told)
        session.set_map(me, "Match_avatarState", {**{bot.eid.decode(): 1 for bot in self.bots}, me.decode(): 0})

    def tell(self):
        """What has changed about anybody, such as another character of the player, his weapons or clothes."""
        for eid, entry in self.entries().items():
            if self.told.get(eid) != entry:
                self.told[eid] = entry
                self.session.set_attr(self.session.avatar_id, ["Match_roleDict", eid], entry, gate.PROP_AMAP)

    def choose(self, eid, role):
        """The player puts one of his characters into the place of a bot. He can be there more than once, or the one that the player is: why not."""
        bot = next((one for one in self.bots if one.eid.decode() == eid), None)
        if bot and role in unlocked(self.session):
            bot.become(role, self.title(role))
            self.tell()

    def says(self, ready):
        self.ready = ready
        self.session.set_attr(self.session.avatar_id, ["Match_avatarState", self.session.avatar_id.decode()], int(ready))

    def pause(self, on):
        """The client stops the clock while it asks something, and while he chooses for a bot. Afterwards he has as long as before."""
        now = time.monotonic()
        if on == (self.paused is not None):
            return
        if on:
            self.paused = now
        else:
            waited, self.paused = now - self.paused, None
            self.until += waited
            self.session.set_props(self.session.avatar_id, {"Match_confirmTime": time.time() + self.until - now - CHOICE})
        self.session.set_props(self.session.avatar_id, {"Match_pauseRoleChose": on})

    @property
    def over(self):
        return self.ready or self.paused is None and time.monotonic() > self.until


def possible(found):
    """Those of these activities that have places for bots."""
    import matches  # it needs the strikes, which have this module
    return [one for one in found if matches.takes_bots(one) and matches.size(one) > 1]


def gather(player, found):
    """The way into it, run by Strikes.tick: into the room, and off with the bots. player: his Strikes."""
    import matches
    import strikes
    session, strike = player.session, random.choice(found)
    room = player.room = Room(session, strike, matches.size(strike) - 1)
    player.state(strike, strikes.FOUND, confirmTime=0.0, matchCount=0)
    yield 0.2
    room.open()
    player.state(strike, CHOOSING, confirmTime=time.time(), isMatchStart=1)
    room.until = time.monotonic() + CHOICE
    while not room.over:
        room.tell()
        yield 0.2
    room.says(True)
    player.company, player.room = room.bots, None
    yield from player.start(strike, [])
    session.set_props(session.avatar_id, {"Match_roleDict": {}})


class Handlers:
    """The client's calls about the room, for GateSession."""
    def cs_Match__QuitOnRoleChose(self, eid, *rest):
        """The door of the room."""
        if self.strikes.room:
            self.strikes.match(0)
            self.set_props(self.avatar_id, {"Match_roleDict": {}})

    def cs_Match__PauseChoseRoleTimer(self, eid, on, *rest):
        if self.strikes.room:
            self.strikes.room.pause(bool(on))

    def solo_said(self, text):
        """What our half in the client says."""
        said = json.loads(text)
        if said.get("error"):
            self.log(f"solo: inside the game: {said['error']}")
        if isinstance(said.get("names"), dict):
            self.strikes.names = {role: name[:LONGEST_NAME] for role, name in said["names"].items() if isinstance(name, str)}
        if isinstance(said.get("start"), int):
            self.strikes.match(said["start"], False, solo=True)
        if "bot" in said and self.strikes.room:
            self.strikes.room.choose(said["bot"], said.get("role"))
