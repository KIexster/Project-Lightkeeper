"""Clans ("Packs"): the page CREATE makes one at once, without the five supporters that the live server wants, and others can join it.

The client's PlayerGuildComponent has what belongs to the player as properties (Guild_...). The clan itself is an entity of the class Guild, which
is in no place: it stays when the player travels. Every member's client has its own copy of it, with the same id.

A clan belongs to nobody's character: it is in the save under "clans", {id: clan}, next to "avatars". A character has avatar["clan"], which says in
which clan he is. Version 1 had the whole clan there: adopt() moves it. Its fields stay there as well, so that a server of version 1 still starts.
What the client shows is always made from the save, and sync() sends what is new in it: no change has to be told twice.
The Pack Hunt is in hunt.py, the Benediction in wish.py. The hangar, the shop, the wars and the clan's levels are not there."""
import base64
import copy
import hashlib
import random
import time

import applications
import den
import drill
import goals
import gate
import hangar
import hunt
import others
import wish

PRICE = {2000001: 30000}  # GuildCommonData.CLAN_CREATION_ITEM: Glimmer
LONGEST = {"name": 14, "brief": 4, "motto": 50, "notice": 200}  # characters; the first three as the page shows them, the last is ours
NEEDED = "name", "brief", "motto"
LEADER, MEMBER = hangar.LEADER, hangar.MEMBER
BUFFS = range(1001, 1006)  # ClanBuffData: the client wants to know of each whether it is active. None is
TAGS = "language", "timeZone", "activity", "gatherTime"
SHOWN = 100  # clans in a list. Ours
EVERY = 2.0  # seconds: how often to look who has come or gone
NOBODY = {"Guild_" + name: value for name, value in
          {"id": "", "uid": 0, "name": "", "brief": "", "level": 0, "leaderId": "", "joinTime": 0.0, "post": 0, "isCreator": False,
           "acquiredLevel": 0, "acquiredSeasonLevel": 0,
           "clientSettingData": {}}.items()} | {"GuildChallenge_selfChallenges": {}, "GuildChallenge_contributeExp": 0, "GuildChallenge_acquiredSeasonChallenges": {}}
FIRST = "id", "uid", "name", "notice", "brief", "motto", "tags", "created"  # what version 1 wants to find in avatar["clan"]


def clans():
    return gate.DB.data.setdefault("clans", {})


def texts(given):
    """Those of the player, without spaces around them. None if one is no text, is too long or is needed and empty."""
    if not all(isinstance(text, str) for text in given.values()):
        return None
    given = {name: text.strip() for name, text in given.items()}
    if any(len(text) > LONGEST[name] or name in NEEDED and not text for name, text in given.items()):
        return None
    return given


def tags(given):
    """What the clan is like (the lists of numbers under "Optional")."""
    given = given if isinstance(given, dict) else {}
    return {name: [one for one in given[name] if type(one) is int][:20] for name in TAGS if isinstance(given.get(name), (list, tuple))}


def away(roleid):
    """The id of a member who is not here: the client knows members by the id of their character, which is new at each login."""
    return base64.b64encode(hashlib.md5(f"member {roleid}".encode()).digest()[:12]).decode()


def leader(clan):
    return next((roleid for roleid, one in clan["members"].items() if one["post"] == LEADER), None)


def changes(old, new, path=()):
    """What turns one tree of properties into the other: (path, value), None for what is gone. Deepest first, so that the listeners of a
    field run; the order is that of the new one."""
    for key in [key for key in old if key not in new]:
        yield (*path, key), None
    for key, value in new.items():
        if key not in old:
            yield (*path, key), value
        elif value is old[key]:  # den.props gives the same again
            continue
        elif isinstance(value, dict) and isinstance(old[key], dict):
            yield from changes(old[key], value, (*path, key))
        elif value != old[key]:
            yield (*path, key), value


class Clan:
    """That of a session's player."""
    def __init__(self, session):
        self.session = session
        self.sent = self.own = None  # what his client knows about the clan, and about himself. None: it has no clan entity
        self.which = None  # the clan of which it knows this
        self.looked = 0.0
        self.asked = None  # what his client knows about his applications
        self.calls = {}  # whom he has just invited -> when: the client does not offer them again at once

    def roleid(self):
        return str(self.session.avatar.get("roleid"))

    def state(self):
        """The clan that he is in."""
        clan = clans().get((self.session.avatar.get("clan") or {}).get("id"))
        return clan if clan and self.roleid() in clan["members"] else None  # somebody may have sent him away

    def channel(self):
        clan = self.state()
        return "G" + clan["id"] if clan else ""

    def leads(self):
        return bool(clan := self.state()) and leader(clan) == self.roleid()

    def adopt(self):
        """At the login: a clan of version 1 moves to the others, and what does not fit together is put right."""
        avatar, me = self.session.avatar, self.roleid()
        mine, before = avatar.get("clan"), copy.deepcopy((avatar.get("clan"), clans()))
        if mine and not mine.get("shared"):
            clans().setdefault(mine["id"], {**{name: copy.deepcopy(mine[name]) for name in FIRST}, "members": {
                me: {"name": avatar.get("name", ""), "level": 1, "post": LEADER, "joined": mine["created"]}}})
            mine["shared"] = True
        if mine and me not in clans().get(mine["id"], {}).get("members", {}):
            avatar.pop("clan")
        for one in list(clans().values()):
            if me in one["members"] and one["id"] != (avatar.get("clan") or {}).get("id"):
                self.out(one, me)  # he has left it on a server of version 1
        if clan := self.state():
            clan["members"][me].update(name=avatar.get("name", ""), level=self.session.relics.team_level)
        if (avatar.get("clan"), clans()) != before:
            gate.DB.save()

    @staticmethod
    def out(clan, roleid):
        """One member less. The next one leads it: whoever is there for the longest. The last one takes the clan with him."""
        led = clan["members"].pop(roleid)["post"] == LEADER
        if part := gate.DB.avatars().get(roleid, {}).get("hunt"):
            hunt.part(part)
        clan.get("wishes", {}).pop(roleid, None)
        if not clan["members"]:
            clans().pop(clan["id"], None)
        elif led:  # the highest rank follows, and of those whoever has been there the longest
            min(clan["members"].values(), key=lambda one: (hangar.height(one["post"]), one["joined"]))["post"] = LEADER
        avatar = gate.DB.avatars().get(roleid)
        if avatar and (avatar.get("clan") or {}).get("id") == clan["id"]:
            avatar.pop("clan")

    def playing(self, clan):
        """The members of a clan who are playing: {roleid: session}."""
        return {one.clan.roleid(): one for one in self.everybody() if one.clan.roleid() in clan["members"]}

    def everybody(self):
        now = time.monotonic()
        return [one for one in list(getattr(self.session.proto, "sessions", {}).values())
                if not one.over and one.avatar_id and getattr(one, "avatar", None) and now - one.last_seen < others.SILENT]

    def visitors(self, clan):
        return den.visitors(clan, self.everybody())

    def here(self):
        """Those of his own clan, with him: he may not have a character at the client yet."""
        clan = self.state()
        return {**self.playing(clan), self.roleid(): self.session} if clan else {}

    def props(self, me):
        """The player's. me: his id, which is new at each login."""
        self.adopt()
        self.sent = self.own = None
        self.asked = applications.props(self.session.avatar)
        return {**(self.mine(me) if self.state() else {}), **copy.deepcopy(self.asked)}

    def mine(self, me):
        clan, here = self.state(), self.here()
        if not clan:
            return {**NOBODY, "Chat_guildChannelId": ""}
        one, first = clan["members"][self.roleid()], leader(clan)
        own = {"id": clan["id"], "uid": clan["uid"], "name": clan["name"], "brief": clan["brief"], "level": clan.get("level", 1), "joinTime": one["joined"],
               "leaderId": me if first == self.roleid() else here[first].avatar_id.decode() if first in here else away(first),
               "post": one["post"], "isCreator": one["post"] == LEADER,
               "acquiredLevel": one.get("claimed", 0), "acquiredSeasonLevel": one.get("claimedSeason", 0),
               "clientSettingData": {int(key): value for key, value in self.session.avatar["clan"].get("seen", {}).items()}}
        return {**{"Guild_" + name: value for name, value in own.items()}, **self.session.goals.props(),
                "GuildHome_useGuildHomeForLogin": bool(self.session.avatar.get("denLogin")),
                "Chat_guildChannelId": self.channel(), **self.session.hunt.props(), **self.session.wish.props()}

    def members(self, clan, here):
        """{the id of his character: member}."""
        found = {}
        for roleid, one in clan["members"].items():
            eid = here[roleid].avatar_id.decode() if roleid in here else away(roleid)
            found[eid] = {"id": eid, "uid": int(roleid), "aid": int(roleid), "name": one["name"], "level": one["level"], "post": one["post"],
                          "joinTime": one["joined"], "seasonWeekChallengeExp": goals.contributed(roleid), "isOnline": roleid in here, "isCreator": one["post"] == LEADER}
        return found

    def about(self, clan, here):
        """What everybody can know about a clan."""
        first = leader(clan)
        return {"uid": clan["uid"], "name": clan["name"], "brief": clan["brief"], "motto": clan["motto"], "notice": clan["notice"],
                "tags": copy.deepcopy(clan["tags"]), "level": clan.get("level", 1), "seasonLevel": clan.get("seasonLevel", 0), "leaderName": clan["members"][first]["name"],
                "leaderId": here[first].avatar_id.decode() if first in here else away(first), "guildCreateTime": clan["created"],
                "avatarCnt": len(clan["members"]), "hangarLevel": hangar.level(clan), "defaultPassApply": clan.get("open", 1), "tempGuild": False}

    def entity(self):
        clan, here = self.state(), self.here()
        about = self.about(clan, here)
        del about["tempGuild"]
        return {**about, "seasonID": goals.season(), **goals.entity(clan), "members": self.members(clan, here), "applyMembers": self.applicants(clan), "GuildHangar_hangarLevel": hangar.level(clan),
                "postPrivileges": {post: {"privileges": rights} for post, rights in hangar.extra(clan).items()},
                "GuildBuff_buffs": {buff: {"active": 0} for buff in BUFFS},
                "GuildBag_items": {item: {"id": item, "count": clan.get("bag", {}).get(str(item), 0)} for item in hunt.THINGS},
                **hunt.entity(clan), **wish.entity(clan), **den.props(clan, here, self.visitors(clan)),
                **drill.props(clan, {roleid: here[roleid].avatar_id.decode() if roleid in here else away(roleid) for roleid in clan["members"]}),
                "GuildShopVendor_goodsBufInfo": {goods: {"id": goods, "count": times} for goods, times in self.session.shops.of(drill.SHOP).items()}}

    def applicants(self, clan):
        """Who has asked to join (GuildApplyMember), by the id of his character: new at each login, like that of a member."""
        found = {}
        for roleid, one in applications.applied(clan).items():
            there = self.at(roleid)
            eid = there.avatar_id.decode() if there else away(roleid)
            found[eid] = {"id": eid, "uid": int(roleid), "aid": int(roleid), "name": one["name"], "applyTime": one["time"], "state": 0}
        return found

    def at(self, roleid):
        """The session of somebody who is playing."""
        return next((one for one in list(getattr(self.session.proto, "sessions", {}).values()) if one.avatar_id and not one.over and getattr(one, "avatar", None)
                     and one.clan.roleid() == roleid and time.monotonic() - one.last_seen < others.SILENT), None)

    def tell_asked(self):
        """His client gets what is new about his applications, each by itself: the pages listen to that."""
        if self.asked is None:
            return
        new = applications.props(self.session.avatar)
        for path, value in list(changes(self.asked, new)):
            self.session.set_attr(self.session.avatar_id, list(path), value)
        self.asked = new

    def open(self):
        """The player is there: now his clan."""
        if self.state():
            self.sent, self.own, self.which = self.entity(), self.mine(self.session.avatar_id.decode()), self.state()["id"]
            self.session.area_create("Guild", self.sent, self.state()["id"].encode(), player=False)
            self.tell_all()

    def sync(self):
        """His client gets what has changed since the last time."""
        session, clan, found = self.session, self.state(), []
        if clan and self.which != clan["id"]:  # sent away, and in another one already
            self.sent, self.which = None, clan["id"]
        if clan and self.sent is None:
            self.sent = self.entity()
            session.area_create("Guild", self.sent, clan["id"].encode(), player=False)  # first: the client looks for it when the player's properties change
        elif clan:
            new = self.entity()
            found = list(changes(self.sent, new))
            for path, value in found:
                if len(path) > 1:
                    session.set_attr(clan["id"].encode(), list(path), value)
                else:
                    session.set_props(clan["id"].encode(), {path[0]: value})
            self.sent = new
        new = self.mine(session.avatar_id.decode())
        told = {name: value for name, value in new.items() if self.own is None or self.own.get(name) != value}
        for name, value in list(told.items()):  # the pages listen to what is appended to a list, not to a new list
            old = (self.own or {}).get(name)
            if isinstance(value, list) and isinstance(old, list) and value[:len(old)] == old:
                for one in told.pop(name)[len(old):]:
                    session.list_append(session.avatar_id, name, one)
        if told:
            session.set_props(session.avatar_id, told)
        self.own = new
        self.tell_asked()
        if clan and any(name.startswith("GuildChallenge_") for name in (*told, *(path[0] for path, _ in found))):
            session.goals.again()
        # Completion may happen on another member's tick, so check the owner's progress here.
        if clan and (120135 in session.handbook.told or 120136 in session.handbook.told and session.avatar.get("hunt", {}).get("finished")):
            session.handbook.check()
        if not clan:
            self.sent = self.own = None

    def tell_all(self):
        """Everybody of the clan who has it on his screen."""
        for one in self.here().values():
            if one.clan.sent is not None:
                one.clan.sync()

    def tick(self, now):
        """Members come and go, and the ways and work of the Pack Hunt take time."""
        if self.asked is not None and self.sent is None and now - self.looked > EVERY and not self.state():
            self.looked = now
            self.tell_asked()  # one has lapsed
        if self.sent is None or not (clan := self.state()):  # before he has chosen a character, the session has no avatar
            return
        moved = hunt.advance(clan)
        if moved or now - self.looked > EVERY:
            self.looked = now
            self.session.hunt.look()
            self.session.hunt.left_behind()
            self.session.goals.reached()
            self.session.goals.tick()
            self.tell_all() if moved else self.sync()

    def create(self, name, notice, brief, motto, about):
        """Whether the player has a new clan. He pays only then."""
        given = texts({"name": name, "notice": notice, "brief": brief, "motto": motto})
        if self.state() or not given:
            return self.refuse("he has one already" if self.state() else "a text is missing or too long")
        with gate.DB.whole():
            if not self.session.rewards.spend(PRICE):
                return self.refuse("not enough Glimmer")
            clan = {"id": base64.b64encode(gate.object_id()).decode(), "uid": random.randrange(10 ** 7, 10 ** 8), **given,
                    "tags": tags(about), "created": time.time(), "members": {}}
            clans()[clan["id"]] = clan
            self.enter(clan, LEADER)
        self.session.log(f"clan: created {given['name']!r}")
        self.sync()
        return True

    def enter(self, clan, post):
        self.admit(clan, self.session.avatar, post)
        self.session.hunt.look()
        gate.DB.save()

    @staticmethod
    def admit(clan, avatar, post):
        """Somebody is a member now. He may be away."""
        clan["members"][str(avatar["roleid"])] = {"name": avatar.get("name", ""), "level": avatar.get("teamLevel", 1), "post": post, "joined": time.time()}
        applications.done(avatar)
        avatar["joinedClan"] = True
        avatar["clan"] = {**{name: copy.deepcopy(clan[name]) for name in FIRST}, "seen": {}, "shared": True}

    def join(self, which):
        """While there is room. At once, or he asks, as its leaders want it."""
        clan = clans().get(which) if isinstance(which, str) else None
        if self.state() or not clan or len(clan["members"]) >= hangar.room(clan):
            return self.refuse("he has one" if self.state() else "it is full" if clan else "there is no such clan")
        if applications.asks(clan):
            if why := applications.ask(clan, self.session.avatar, self.about(clan, self.playing(clan))):
                return self.refuse(why)
            gate.DB.save()
            self.session.log(f"clan: asks to join {clan['name']!r}")
            self.tell_asked()
            for one in self.playing(clan).values():
                if one.clan.sent is not None:
                    one.clan.sync()
            return True
        self.enter(clan, MEMBER)
        self.session.log(f"clan: joined {clan['name']!r}")
        self.sync()
        self.tell_all()
        return True

    def reply(self, eid, agree):
        """A leader answers somebody who has asked."""
        clan = self.state()
        if not clan or not applications.may(clan, self.roleid()):
            return self.refuse("he cannot answer applications")
        whom = next((one["uid"] for key, one in self.applicants(clan).items() if key == eid), None)
        avatar = gate.DB.avatars().get(str(whom))
        if not avatar or agree and len(clan["members"]) >= hangar.room(clan):
            return self.refuse("it is full" if avatar else "nobody with this id has asked")
        there = self.at(str(whom))
        with gate.DB.whole():
            applications.answer(clan, avatar, bool(agree))
            if agree:
                self.admit(clan, avatar, MEMBER)
                if there:
                    there.hunt.look()
            gate.DB.save()
        self.session.log(f"clan: {whom} {'is in' if agree else 'was refused'}")
        if there and agree:
            there.clan.sync()
            there.entity_call("Guild.OnJoinGuild", clan["id"], False, eid=there.avatar_id)
        elif there:
            there.clan.tell_asked()
        self.tell_all()
        return True

    def invite(self, whom):
        """Others are invited. whom: {the id of a character: the number that players see}. The client writes the invitation to each of those that it gets back
        itself, as a private message with the card of the clan."""
        clan, me, code, good = self.state(), self.session.avatar_id, applications.NO_RIGHT, {}
        if not isinstance(whom, dict):
            return self.refuse("nobody to invite")
        if self.may(hangar.INVITE):
            asked = {str(uid): eid for eid, uid in list(whom.items())[:applications.AT_ONCE] if isinstance(eid, str) and type(uid) in (int, str)}
            code, found = applications.call(clan, asked)
            good = {asked[roleid]: whom[asked[roleid]] for roleid in found}
        if good:
            gate.DB.save()
            now = time.time()
            self.calls = {**{eid: since for eid, since in self.calls.items() if now - since < applications.PAUSE}, **dict.fromkeys(good, now)}
            self.session.set_props(me, {"Guild_lastInviteMemTimes": dict(self.calls)})
        self.session.log(f"clan: invites {len(good)} of {len(whom)}, code {code}")
        self.session.entity_call("Guild.RespInviteAvatarJoinGuild", code, good, clan["id"] if clan else "", eid=me)
        return bool(good)

    def invited(self, which, agree):
        """He answers an invitation. With one he is in at once, whatever the leaders want of others; without (it has lapsed) it is like asking."""
        clan = clans().get(which) if isinstance(which, str) else None
        if not clan or self.roleid() not in applications.called(clan):
            return self.join(which) if agree else self.refuse("he is not invited")
        if agree and (self.state() or len(clan["members"]) >= hangar.room(clan)):
            return self.refuse("he has one" if self.state() else "it is full")
        clan["called"].pop(self.roleid())
        if not agree:
            gate.DB.save()
            self.session.log(f"clan: does not want to join {clan['name']!r}")
            return True
        self.enter(clan, MEMBER)
        self.session.log(f"clan: invited, joined {clan['name']!r}")
        self.sync()
        self.session.entity_call("Guild.OnJoinGuild", clan["id"], False, eid=self.session.avatar_id)
        self.tell_all()
        return True

    def marked(self, kind, mark=0):
        """He has seen the red dot of his applications, or (mark: a bit) a message about them."""
        if type(mark) is not int or not 0 <= mark < 1 << 16:
            return
        for one in applications.history(self.session.avatar):
            if one["type"] == kind:
                one.update({"clientMark": one["clientMark"] | mark} if mark else {"hadReadRedDot": True})
        gate.DB.save()
        self.tell_asked()

    def refuse(self, why):
        self.session.log(f"clan: no, {why}")
        return False

    def change(self, given):
        """The motto, the announcement, what the clan is like and the name of its home. The leader decides who may change what."""
        clan = self.state()
        if clan and isinstance(given, dict) and "defaultPassApply" in given:  # whether one has to ask
            if given["defaultPassApply"] in (0, 1) and applications.may(clan, self.roleid()):
                clan["open"] = int(given["defaultPassApply"])
                self.changed(True, "open to all" if clan["open"] else "one has to ask")
            given = {name: value for name, value in given.items() if name != "defaultPassApply"}
            if not given:
                return
        if not clan or not isinstance(given, dict) or not self.may(hangar.NOTICE if set(given) == {"notice"} else hangar.NAME):
            return
        new = texts({name: given[name] for name in ("motto", "notice") if name in given})
        if new is None:
            return self.session.log("clan: not changed, a text is missing or too long")
        if "tags" in given:
            new["tags"] = tags(given["tags"])
        name = given.get("homeName")
        if isinstance(name, str) and 0 < len(name.strip()) <= den.NAME:
            den.home(clan)["name"] = name.strip()
        elif unknown := set(given) - {"motto", "notice", "tags"}:
            self.session.log(f"clan: not changed: {unknown}")
        if new or name:
            clan.update(new)
            gate.DB.save()
            self.session.den.tell(clan)

    def saw(self, given):
        """The client remembers which messages of the clan it has shown."""
        if not self.state() or not isinstance(given, dict):
            return
        for key, value in given.items():
            if type(key) is int and isinstance(value, (bool, int, float)):
                self.session.avatar["clan"].setdefault("seen", {})[str(key)] = value
                if self.own is not None:
                    self.own["Guild_clientSettingData"][key] = value
                self.session.set_attr(self.session.avatar_id, ["Guild_clientSettingData", key], value)
        gate.DB.save()

    def claim(self):
        """He takes the rewards of the levels that the clan has reached. They are materials for the clan, and it has had them at each new level (goals.grow):
        so nothing is added here, and ten members do not get them ten times. The client has to know up to which level he has taken them."""
        if clan := self.state():
            clan["members"][self.roleid()].update(claimed=clan.get("level", 1), claimedSeason=clan.get("seasonLevel", 0))
            self.changed(True, "the rewards of its levels are taken")
            self.sync()

    def leave(self):
        """The Glimmer is not given back."""
        clan = self.state()
        if not clan:
            return
        rest = [one for roleid, one in self.here().items() if roleid != self.roleid()]
        self.session.hunt.stop()
        self.session.den.stop()
        self.out(clan, self.roleid())
        self.session.avatar.pop("clan", None)
        gate.DB.save()
        self.session.log("clan: the player has left it")
        self.sync()
        if self.session.den.home == clan["id"]:
            self.session.den.out()
        for one in rest[:1]:
            one.clan.tell_all()

    # ---- ranks, the hangar and the materials (hangar.py) ----
    def may(self, privilege):
        return bool(clan := self.state()) and hangar.may(clan, self.roleid(), privilege)

    def who(self, eid):
        """The member with this id at the client (members())."""
        clan, here = self.state(), self.here()
        return next((roleid for roleid in clan["members"] if eid == (here[roleid].avatar_id.decode() if roleid in here else away(roleid))), None) if clan else None

    def changed(self, done, what):
        """Something of the clan is different, or was not allowed."""
        self.session.log(f"clan: {what}{'' if done else ': no'}")
        if done:
            gate.DB.save()
            self.session.den.tell(self.state())
        return done

    def dismiss(self, eid):
        """Somebody is sent away. He has to know it at once."""
        clan, whom = self.state(), self.who(eid)
        if not whom or not self.may(hangar.KICK) or not hangar.above(clan, self.roleid(), whom):
            return self.refuse("he cannot send that member away")
        his = self.here().get(whom)
        with gate.DB.whole():
            if his:
                his.hunt.stop()
                his.den.stop()
            self.out(clan, whom)
            if his:
                his.avatar.pop("clan", None)
            gate.DB.save()
        if his:
            his.clan.sync()
            if his.den.home == clan["id"]:
                his.den.out()
        return self.changed(True, f"{whom} was sent away")

    def appoint(self, eids, post):
        clan, done = self.state(), False
        for eid in eids if isinstance(eids, (list, tuple)) else [eids]:
            whom = self.who(eid)
            done = bool(whom) and hangar.appoint(clan, self.roleid(), whom, post) or done
        return self.changed(done, f"rank {post}")

    def grant(self, post, rights):
        return self.changed(bool(self.state()) and hangar.grant(self.state(), self.roleid(), post, rights), f"the rights of rank {post}")

    def upgrade(self):
        return self.changed(bool(self.state()) and hangar.upgrade(self.state(), self.roleid()), "the next level of the hangar")

    def fetch(self):
        """The player takes his coins out of the drill."""
        clan = self.state()
        if not clan or drill.store(clan, self.roleid()) < 1:
            return self.refuse("no coins in the drill")
        with gate.DB.whole():
            coins = drill.fetch(clan, self.roleid())
            self.session.rewards.give(GuildTokenAcquire={(drill.COIN, None): coins})
            gate.DB.save()
        self.sync()
        return True

    def buy(self, goods, times):
        """Something from the shop of the clan. The limits are those of the player, and not of all members together: ours."""
        done = bool(self.state()) and self.session.shops.buy(drill.SHOP, goods, times)
        if done:
            self.session.goals.did(goals.SHOP)
        self.sync()
        return done

    def trade(self, given, times, wanted):
        return self.changed(bool(self.state()) and hangar.trade(self.state(), self.roleid(), given, times, wanted), f"{given} for {wanted}, {times} times")

    def order(self, wanted, swap=False):
        return self.changed(bool(self.state()) and hangar.make(self.state(), self.roleid(), wanted, swap), "furniture")

    def list(self, name=None):
        """The clans for the page JOIN: all, or those with this in their name, with the most members first."""
        wanted = name.strip().lower() if isinstance(name, str) else ""
        found = [clan for clan in clans().values() if name is None or wanted and wanted in clan["name"].lower()]
        found.sort(key=lambda clan: -len(clan["members"]))
        return [{"id": clan["id"], **self.about(clan, self.playing(clan))} for clan in found[:SHOWN]]

    def detail(self, which):
        """One clan with its members. Only the id if there is none: the client then says that it is gone."""
        clan = clans().get(which) if isinstance(which, str) else None
        if not clan:
            return {"id": which if isinstance(which, str) else ""}
        here = self.playing(clan)
        return {"id": clan["id"], **self.about(clan, here), "members": self.members(clan, here), "GuildHangar": {"hangarLevel": hangar.level(clan)},
                "GuildBuff": {"buffs": {buff: {"active": 0} for buff in BUFFS}}, "GuildHome": {"visitState": den.home(clan).get("visits", den.INVITED), "visitingCount": len(self.visitors(clan))}, "flag": {}}


class Handlers:
    """The client's calls, for GateSession."""
    def cs_Guild__ReqGuildList(self, eid, *rest):
        self.entity_call("Guild.RespGuildList", self.clan.list(), eid=eid)

    def cs_Guild__ReqGuildPrepareList(self, eid, *rest):
        self.entity_call("Guild.RespGuildPrepareList", [], eid=eid)

    def cs_Guild__ReqUDSGuildRecommendData(self, eid, *rest):
        self.entity_call("Guild.RespUDSGuildRecommendData", [], eid=eid)

    def cs_Guild__ReqFindGuild(self, eid, name="", *rest):
        self.entity_call("Guild.RespFindGuild", self.clan.list(name), eid=eid)

    def cs_Guild__ReqFindGuildPrepare(self, eid, *rest):
        self.entity_call("Guild.RespFindGuildPrepare", [], eid=eid)

    def cs_Guild__ReqOtherGuildInfo(self, eid, which="", *rest):
        self.entity_call("Guild.RespOtherGuildInfo", self.clan.detail(which), eid=eid)

    def cs_Guild__ApplyJoin(self, eid, which="", *rest):
        self.clan.join(which)

    def cs_Guild__ReplyApplyJoin(self, eid, who="", agree=False, *rest):
        self.clan.reply(who, agree)

    def cs_Guild__ReqInviteAvatarsJoinGuild(self, eid, whom=None, *rest):
        self.clan.invite(whom)

    def cs_Guild__ReqAgreeInviteJoinGuild(self, eid, which="", agree=False, *rest):
        self.clan.invited(which, agree)

    def cs_Guild__ReqGuildLogReadRodDot(self, eid, kind=0, *rest):
        self.clan.marked(kind)

    def cs_Guild__ReqGuildLogAddClientMark(self, eid, kind=0, mark=0, *rest):
        if mark:
            self.clan.marked(kind, mark)

    def cs_Guild__CreatePrepareGuild(self, eid, name="", notice="", brief="", motto="", about=None, *rest):
        self.clan.create(name, notice, brief, motto, about)

    def cs_Guild__ReqSetGuildInfo(self, eid, given=None, *rest):
        self.clan.change(given)

    def cs_Guild__ReqAcquireLevelReward(self, eid, *rest):
        self.clan.claim()

    def cs_Guild__ReqUpdateClientSettingData(self, eid, given=None, *rest):
        self.clan.saw(given)

    def cs_Guild__ReqKickOutMem(self, eid, who="", *rest):
        self.clan.dismiss(who)

    def cs_Guild__ReqSetMemberPost(self, eid, who="", post=0, *rest):
        self.clan.appoint(who, post)

    def cs_Guild__ReqSetMemberListPost(self, eid, who=(), post=0, *rest):
        self.clan.appoint(who, post)

    def cs_Guild__ReqSetPostPrivileges(self, eid, post=0, rights=(), *rest):
        self.clan.grant(post, rights)

    def cs_Guild__ReqBuildUpLevel(self, eid, *rest):
        self.clan.upgrade()

    def cs_Guild__ReqExchangeMoney(self, eid, given=0, times=0, wanted=0, *rest):
        self.clan.trade(given, times, wanted)

    def cs_GuildTokenAcquire__ReqCollectToken(self, eid, *rest):
        self.clan.fetch()

    def cs_GuildShopVendor__ReqBuyGoods(self, eid, goods=0, times=0, *rest):
        self.entity_call("GuildShopVendor.RespBuyGoods", goods, times, self.clan.buy(goods, times), eid=eid)

    def cs_GuildShopVendor__ReqBuyGoodsByHomeVisit(self, eid, clan="", goods=0, times=0, *rest):
        """In the home of another clan. It is the same shop."""
        self.entity_call("GuildShopVendor.RespBuyGoodsByHomeVisit", goods, times, self.clan.buy(goods, times), eid=eid)

    def cs_Guild__ReqLeaveGuild(self, eid, *rest):
        self.clan.leave()
