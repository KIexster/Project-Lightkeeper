"""Messages between players: whispers, groups, the world and the place where one is (part igc of the second service, docs/social.md).

As with the friends: what the questions and answers hold was read from the client's scripts (InGameChatClient, ChatComponent), their numbers from
the running game (InGameChatDataCmd; a push is the number there + 1). What the live server sent for a change of a channel is from a contributor's notes.

Saved with the friends: "channels": {id: {"type", "name", "owner", "extra", "made", "members": {aid: {"joined", "read"}}, "messages": […],
"out": [aid, who was sent away], "gone": {aid: when he took this whisper off his list}}}.
Times are in milliseconds.

The world, the places, clans and fireteams have no list of members: who is there is in them. Their ids are properties that the game server sends (Handlers), and
their messages are not saved."""
import json
import secrets
import time

import friends
import gate
import mentor
import players
import voice as nodes

ENSURE, CHANNELS, SAY, READ, INFO, KICK, UNREAD, LEAVE, RENAME, MY_WORLD, OWNER, DELETE, META = 49, 53, 55, 57, 61, 115, 139, 143, 159, 215, 289, 291, 317
VOICE = 237  # CmdJoinAudioChannel, seen in the game: `channelId`, `extra`, `ip`
LEAVE_VOICE = 239  # CmdLeaveAudioChannel: `channelId`
MIC = 243  # CmdSyncAudioStatus: `channelId`, `state`; the client says it after each change and again and again
MIC_OPEN, MIC_SHUT = 1, 2  # ChannelRtcState
CONFIG = 315  # `keys`: the settings for voice. Without an answer the client starts no engine
COMMANDS = {VOICE, LEAVE_VOICE, MIC, CONFIG, ENSURE, CHANNELS, SAY, READ, INFO, KICK, UNREAD, LEAVE, RENAME, MY_WORLD, OWNER, DELETE, META}
SAID, NEWS, CHANGED = 132, 142, 146  # what we say without being asked: a message, the channels with new ones, a channel
LEFT, RENAMED, KICKED, NEW_META, JOINED, CREATED, IN_VOICE, NEW_MIC, DELETED, OUT_OF_VOICE, NEW_OWNER = 0, 1, 2, 3, 4, 6, 7, 8, 9, 10, 11  # kinds of CHANGED (ChannelChangeType)
WHISPER, SYSTEM, GROUP = 0, 2, 3  # ChannelSummary.type. That 3 is a group is in ChatComponent, the others are from the notes
LETTERS = {WHISPER: "P", GROUP: "U"}  # that an id begins with: ChatComponent goes by it
NOT_IN = 40032  # no such channel, or not his. The client goes on with the id that it has
CONTACTS = 50  # whispers on the list of a player, the newest ones. Ours
KEPT, MANY, LONG = 200, 100, 16000  # messages of a channel, players of a group, characters of a message with its extra; ours
MUCH, GROUPS = 200_000, 20  # bytes of all messages of a channel that is saved, groups that one player can make; ours


WORLD, PLACE, TUTOR = 12, 4, 15  # UConst.ChatChannelType: RELAXATION_OFFICIAL_CHAT, SIMPLE_CHAT, TUTOR_OFFICIAL_CHAT (the Mentor channel)
TEAM = "team"  # TEAM_CHAT is 3 there, but so is GROUP above. The client never gets this one
PACK = "pack"  # ChatChannelType 2, separate from ChannelSummary.type
CAMP = "camp"  # CAMP_CHAT, 8 there: his side in a match
HALLS = WORLD, PLACE, TUTOR, TEAM, PACK, CAMP
EVERYWHERE = "Wworld"  # W: ChatComponent marks what one has said oneself as read, but not in the channels of the world
MENTORS = "Wmentor"
OFFICIAL = {EVERYWHERE: WORLD, MENTORS: TUTOR}  # the channels that are the same for all
OPENS = {1: "Chat", 2: "Friend"}  # ChildProtectFunction
halls = {}  # id of the world or a place: its channel, as in the table


GREETING_SECONDS = 60.0  # ours


def pair(social, sender, target):
    """Two online players who can greet each other."""
    one, two = social.sessions.get(sender), social.sessions.get(target)
    if (not one or not two or one is two or not social.online(sender) or not social.online(target)
            or friends.has_blocked(sender, target) or friends.has_blocked(target, sender)):
        return
    return one, two


def greet(social, sender, target):
    """Two players exchange /hi in a whisper. Only their latest invitation is live."""
    if not (players := pair(social, sender, target)):
        return
    one, two = players
    now = time.monotonic()
    whom, until = getattr(two, "greeting", (None, 0))
    if whom != sender or now >= until:
        one.greeting = target, now + GREETING_SECONDS
        return
    greeted(one, two)


def greeted(one, two):
    for player in (one, two):
        player.greeting = player.say_hi = None, 0
        player.triumphs.happened("SayHiDone")
        if 120158 in player.handbook.told:
            player.handbook.check()


def place(session):
    """The channel of where a player is: a place of the open world is the same one for all in the same copy of it (copies.py), a mission is his own,
    and so is every place for somebody who plays offline."""
    if getattr(session, "dungeon", None) or getattr(session, "offline", False):
        return f"S{getattr(session, 'spaceno', 0)}_{session.space_id}"
    copy = getattr(session, "copy", 1)
    return f"S{getattr(session, 'spaceno', 0)}" + (f"_{copy}" if copy > 1 else "")


def team(session):
    """His fireteam (fireteams.py), or None. Each has a channel as long as there is one."""
    return getattr(getattr(getattr(session, "strikes", None), "fireteam", None), "team", None)


def camp(session):
    """The channel of his side in a match against other players (pvp.py), or "". All of a match are in the same copy of the place."""
    side = getattr(getattr(getattr(session, "others", None), "pvp", None), "camp", None)
    return f"C{session.space_id}_{side}" if side is not None else ""


def rooms(session):
    """The channels without a list of members that he is in now."""
    his = team(session)
    pack, side = session.clan.channel(), camp(session)
    return (*OFFICIAL, place(session), *([his.channel] if his else []), *([pack] if pack else []), *([side] if side else []))


def voice(name):
    """The voice room that belongs to the channel of a fireteam or of a side in a match. A: by that letter the client knows one (is_rtc_channel)."""
    return "A" + name if name else ""


def table():
    return friends.STORE.get("channels")


def last(channel):
    return channel["messages"][-1]["ts"] if channel["messages"] else 0


def now(channel=None):
    """No two messages of a channel at the same time: the client asks for the next ones by the time of the last."""
    return max(int(time.time() * 1000), last(channel) + 1 if channel else 0)


def seen(channel, aid):
    """The messages that a player may see: in a group, those since he came."""
    return [one for one in channel["messages"] if channel["type"] == WHISPER or one["ts"] >= channel["members"][aid]["joined"]]

def contacts(aid):
    """With whom he has written: {aid: when last, in seconds}. The client lists the whispers of the page CONTACTS by this property (FriendComponent.
    ListRecentContacts); of whom is not in it one only sees the red number."""
    found = {}
    for channel in table().values():
        if channel["type"] == WHISPER and aid in channel["members"] and last(channel) > channel.get("gone", {}).get(aid, 0):
            found.update({one: last(channel) / 1000 for one in channel["members"] if one != aid})
    return dict(sorted(found.items(), key=lambda one: -one[1])[:CONTACTS])


def key(session, name):
    """Where a channel is in halls: somebody who plays offline has a world chat of his own."""
    return f"{name}/{session.avatar['roleid']}" if (name in OFFICIAL or name.startswith("G")) and getattr(session, "offline", False) else name


class Chat:
    """That of one player. `social` is the module: it knows who is connected."""
    def __init__(self, social, aid):
        self.social, self.aid = social, aid

    def push(self, aid, command, payload):
        self.social.push(aid, self.social.MODULES["igc"], command, payload)

    def hall(self, name):
        """The world, the Mentor channel, where he is now, his clan, his fireteam or his side in a match. Who is in it is looked up each time: people come and go."""
        sessions = self.social.sessions
        if self.aid not in sessions or name not in rooms(sessions[self.aid]):
            return None
        his = team(sessions[self.aid])
        mine = key(sessions[self.aid], name)
        kind = TEAM if his and name == his.channel else PACK if name.startswith("G") else CAMP if name == camp(sessions[self.aid]) else OFFICIAL.get(name, PLACE)
        channel = halls.setdefault(mine, {"type": kind, "name": "", "owner": "", "extra": {}, "made": now(),
                                          "members": {}, "messages": []})
        here = [aid for aid, one in sessions.items() if aid in self.social.connections and mine in [key(one, there) for there in rooms(one)]]
        channel["members"] = {aid: channel["members"].get(aid) or {"joined": now(channel), "read": last(channel)} for aid in {self.aid: 0, **dict.fromkeys(here)}}
        for other in [one for one in halls if one != mine and one not in {*OFFICIAL, *(key(who, there) for who in sessions.values() for there in rooms(who))}]:
            del halls[other]  # nobody is there any more
        return channel

    def seen(self, channel):
        if channel["type"] in HALLS:  # also from before he came (but not in a fireteam), and not from whom he has blocked
            since = self.social.sessions[self.aid].strikes.fireteam.since * 1000 - 1 if channel["type"] == TEAM else 0
            if channel["type"] == PACK:
                pack = self.social.sessions[self.aid].clan
                joined = pack.state()["members"][pack.roleid()]["joined"]
                return [one for one in channel["messages"] if channel["posted"][one["messageId"]] >= joined
                        and not friends.has_blocked(self.aid, one["poster"])]
            return [one for one in channel["messages"] if one["ts"] >= since and not friends.has_blocked(self.aid, one["poster"])]
        return seen(channel, self.aid)

    def mine(self, name):
        channel = self.hall(str(name or "")) or table().get(str(name or "")) or self.lost(str(name or ""))
        if not channel or self.aid not in channel["members"]:
            raise friends.Refused(NOT_IN)
        return channel

    def lost(self, name):
        """A whisper that we do not know (any more). The client keeps its id with the messages, and would never get out of that."""
        pair = name.removeprefix(LETTERS[WHISPER]).split("_")
        if len(pair) == 2 and self.aid in pair and (other := pair[pair[0] == self.aid]) != self.aid and name == self.whisper(other) and self.social.exists(other):
            return self.ensure({"p2p": True, "targets": [other]})[1]

    def whisper(self, other):
        return LETTERS[WHISPER] + "_".join(sorted([self.aid, other]))

    def speak(self, name):
        """He joins a voice room: that of his fireteam or of his side, nobody else's. The sound goes through the node (voice.py), if there is one."""
        text = name[1:]
        channel = self.hall(text) if name == voice(text) else None
        if not channel or channel["type"] not in (TEAM, CAMP):
            raise friends.Refused(NOT_IN)
        inside = channel.setdefault("inside", {})
        if self.aid not in inside:
            before = self.voices(name, inside)
            inside[self.aid] = {"joinTs": now(), "state": MIC_SHUT}
            self.voice_news(IN_VOICE, name, before)
        link = self.social.sessions[self.aid].addr
        node = nodes.NODE.admit(name, self.aid, lambda one, other: self.together(text, one, other), link.guest.voice if hasattr(link, "guest") else None)
        return {**self.voice_row(name, channel), **({"channelConfig": {"audio_channel_info": node}} if node else {})}

    def voice_row(self, name, channel):
        inside = self.voices(name, channel["inside"])["audioMembers"]
        return {"channelId": name, "uids": list(inside), "channelName": "", "extra": {}, "ownerAid": "", "isOwner": False, "joinTs": inside[self.aid]["joinTs"],
                "lastReadTs": 0, "ts": channel["made"], "audioMembers": inside}

    def voices(self, name, inside):
        """A voice room as the client wants it with a change (ChannelSummary); who has left the fireteam or the match is no longer in it."""
        for gone in [aid for aid in inside if aid not in self.social.sessions or name[1:] not in rooms(self.social.sessions[aid])]:
            del inside[gone]
        return self.picture(name, inside)

    def picture(self, name, inside):
        return {"channelId": name, "type": SYSTEM, "members": {aid: {"joinTs": one["joinTs"]} for aid, one in inside.items()}, "audioMembers": {aid: dict(one) for aid, one in inside.items()}}

    def voice_news(self, kind, name, before):
        """All in the voice room learn who is there and whose microphone is open: RtcMgr.on_channel_change_cb goes by `audioMembers`."""
        after = self.voices(name, halls[name[1:]]["inside"])
        for aid in after["audioMembers"]:
            self.push(aid, CHANGED, {"channelChangeType": kind, "aid": self.aid, "changeMembers": [self.aid], "channelSummary": after, "originalChannelSummary": before})

    def microphone(self, name, state):
        """His microphone is open or shut."""
        channel = halls.get(name[1:], {})
        inside = channel.get("inside", {})
        before = self.voices(name, inside)
        if name != voice(name[1:]) or self.aid not in inside:
            raise friends.Refused(NOT_IN)  # then the client leaves the room (CCMini._send_keepalive)
        state = MIC_OPEN if state == MIC_OPEN else MIC_SHUT
        if inside[self.aid]["state"] != state:
            inside[self.aid]["state"] = state
            self.voice_news(NEW_MIC, name, before)
        return self.voice_row(name, channel)

    def hung_up(self):
        """His connection is gone: nobody sees his microphone as open any more. He stays in the room: when he is back, his client says 243 again by itself."""
        for text, channel in list(halls.items()):
            inside = channel.get("inside", {})
            if inside.get(self.aid, {}).get("state") == MIC_OPEN:
                before = self.picture(voice(text), inside)
                inside[self.aid]["state"] = MIC_SHUT
                self.voice_news(NEW_MIC, voice(text), before)

    def together(self, name, one, other):
        """Both are (still) in that channel, neither has blocked the other, and the speaker (one) is not muted by a moderator."""
        sessions = self.social.sessions
        return not players.muted(one) and all(aid in sessions and aid in self.social.connections and name in rooms(sessions[aid]) for aid in (one, other)) and not (
            friends.has_blocked(one, other) or friends.has_blocked(other, one))

    def row(self, name, channel):
        """A channel as this player sees it (Channel)."""
        me = channel["members"][self.aid]
        final = (self.seen(channel) or [None])[-1]
        return {"channelId": name, "uids": list(channel["members"]), "channelName": channel["name"], "extra": channel["extra"],
                "ownerAid": channel["owner"], "isOwner": channel["owner"] == self.aid, "joinTs": me["joined"], "lastReadTs": me["read"],
                "ts": final["ts"] if final else channel["made"], **({"latestChannelMessage": final} if final else {})}

    def summary(self, name, channel, aid):
        """A channel as a player sees it (ChannelSummary)."""
        final = ((self.seen(channel) if aid == self.aid else seen(channel, aid) if aid else ()) or [{}])[-1]
        return {"channelId": name, "type": SYSTEM if channel["type"] in HALLS else channel["type"], "ownerAid": channel["owner"], "channelName": channel["name"], "extra": channel["extra"],
                "members": {aid: {"joinTs": one["joined"]} for aid, one in channel["members"].items()}, "total": len(channel["members"]),
                "lastMessageId": final.get("messageId", ""), "lastMessageTs": final.get("ts", 0), "lastMessage": final, "validTime": channel["made"]}

    def answer(self, command, wish):
        wish = wish if isinstance(wish, dict) else {}
        if command == ENSURE:
            return {"channelInfo": self.row(*self.ensure(wish))}
        if command == CHANNELS:
            kind = wish.get("type")  # 0 is a whisper, none is all of them
            rows = [self.row(name, one) for name, one in table().items() if self.aid in one["members"] and (kind is None or kind == one["type"])]
            if friends.number(wish.get("cursor")) < 0:
                return {"channelInfo": [], "count": len(rows), "nextCursor": -1}
            some, end = friends.part(rows, wish), friends.number(wish.get("cursor")) + (friends.number(wish.get("limit")) or len(rows))
            return {"channelInfo": some, "count": len(rows), "nextCursor": end if end < len(rows) else -1}
        if command == UNREAD:
            asked = secrets.token_hex(8)
            rows = [self.row(name, one) for name, one in table().items() if self.aid in one["members"] and any(
                said["poster"] != self.aid and said["ts"] > one["members"][self.aid]["read"] for said in seen(one, self.aid))]
            self.push(self.aid, NEWS, {"fetchId": asked, "infos": rows, "isLast": True})
            return {"fetchId": asked, "ts": now()}
        if command == CONFIG:
            # audio_state 0: the microphone stays shut until the player opens it (RtcMgr.mic_default_enable)
            return {"configs": {"audio.provider_type": {"v": {"s": "CC"}}, "audio.audio_state": {"v": {"n": 0}}}} if nodes.NODE.address else {}
        name = str(wish.get("channelId") or "")
        if command == VOICE:
            return {"channelInfo": self.speak(name)}
        if command == LEAVE_VOICE:  # also when he is no longer in the fireteam
            inside = halls.get(name[1:], {}).get("inside", {})
            before = self.voices(name, inside)
            if name == voice(name[1:]) and inside.pop(self.aid, None):
                self.voice_news(OUT_OF_VOICE, name, before)
            return {}
        if command == MIC:
            return {"channelInfo": self.microphone(name, wish.get("state"))}
        channel = self.mine(name)
        if command == SAY:
            return {"done": True, "messageId": self.say(name, channel, wish)}
        if command == MY_WORLD:
            return {"channelId": name}
        if command == INFO:
            before, after, span = (friends.number(wish.get(key)) for key in ("beforeTime", "afterTime", "limitTime"))
            after = max(after, now() - span if span else 0)
            found = [one for one in self.seen(channel) if one["ts"] > after and (not before or one["ts"] < before)]
            return {"channelInfo": self.row(name, channel), "messages": found[-(friends.number(wish.get("limit")) or KEPT):],
                    "summary": self.summary(name, channel, self.aid)}
        if command == READ and channel["type"] in HALLS:
            return {"channelId": name}
        if command == READ:
            me = channel["members"][self.aid]
            if (read := min(friends.number(wish.get("ts")), last(channel))) > me["read"]:
                friends.STORE.put(me, "read", read)
            return {"channelId": name}
        if channel["type"] == GROUP:
            self.manage(command, name, channel, wish)
            if command == META:
                return {"channelInfo": self.row(name, channel)}
        return {}

    def manage(self, command, name, channel, wish):
        """What changes a group. All but leaving is for its owner."""
        if command != LEAVE and channel["owner"] != self.aid:
            raise friends.Refused(NOT_IN)
        before, everybody, owner, gone = self.summary(name, channel, self.aid), list(channel["members"]), channel["owner"], []
        about = wish.get("channelInfo") if isinstance(wish.get("channelInfo"), dict) else {}
        with friends.STORE.change("channels", only=name):
            if command == LEAVE:
                gone = [self.aid]
            elif command == KICK:
                gone = [aid for aid in map(str, wish.get("targets") or ()) if aid in channel["members"] and aid != self.aid]
                channel["out"] = [*channel.get("out", ()), *gone][-MANY:]
            elif command == DELETE:
                gone = everybody
            elif command == OWNER:
                if str(wish.get("toAid")) not in channel["members"]:
                    raise friends.Refused(NOT_IN)
                channel["owner"] = str(wish["toAid"])
            elif command == RENAME:
                channel["name"] = friends.text(wish.get("channelName"))
            elif command == META and len(json.dumps(about.get("extra"))) <= LONG:
                channel["extra"] = about.get("extra") or {}
            for aid in gone:
                channel["members"].pop(aid, None)
            if not channel["members"]:
                table().pop(name)
            elif channel["owner"] in gone:
                channel["owner"] = next(iter(channel["members"]))  # who has been there longest
        kind = {LEAVE: LEFT, KICK: KICKED, DELETE: DELETED, RENAME: RENAMED, META: NEW_META}.get(command)
        if kind is not None and (gone or command in (RENAME, META)):
            self.changed(kind, everybody, name, channel, before, gone)
        if channel["members"] and channel["owner"] != owner:
            self.changed(NEW_OWNER, list(channel["members"]), name, channel, before)

    def changed(self, kind, who, name, channel, before=None, members=()):
        """Everybody gets the channel as it is now, without the last message if he cannot see it."""
        for aid in who:
            now_there = self.summary(name, channel, aid if aid in channel["members"] else None)
            self.push(aid, CHANGED, {"channelChangeType": kind, "channelSummary": now_there,
                                     **({} if kind == NEW_OWNER else {"aid": self.aid, "changeMembers": list(members)}),
                                     **({"originalChannelSummary": {**before, "lastMessage": {}, "lastMessageId": ""}} if before else {})})

    def ensure(self, wish):
        """A new channel, the whisper that is there already, or more players for a group: (id, channel)."""
        others = dict.fromkeys(str(aid) for aid in wish.get("targets") or () if str(aid) != self.aid)
        if not all(self.social.exists(aid) for aid in others):
            raise friends.Refused(friends.GONE)
        about = wish.get("channelInfo") if isinstance(wish.get("channelInfo"), dict) else {}
        name = str(wish.get("channelId") or about.get("channelId") or "")
        if name:  # who knows the id of a group may come in, unless its owner has blocked him: the invitations of the client are messages with it
            channel = table().get(name)
            if not channel or self.aid not in channel["members"] and (channel["type"] != GROUP or self.unwanted(channel, self.aid)):
                raise friends.Refused(NOT_IN)
            if channel["type"] != GROUP or others and self.aid not in channel["members"]:
                others = {}
            return name, self.enter(name, channel, [self.aid, *others])
        if wish.get("p2p"):
            if len(others) != 1:
                raise friends.Refused(friends.GONE)
            name = self.whisper(*others)
            if name in table():
                return name, table()[name]
        else:
            if sum(one["type"] == GROUP and one.get("by", one["owner"]) == self.aid for one in table().values()) >= GROUPS:
                raise friends.Refused(friends.FULL)  # nobody may fill the disk with groups. One that he gives away still counts for him, not for the other
            name = LETTERS[GROUP] + secrets.token_hex(12)
        extra = wish.get("extra") if len(json.dumps(wish.get("extra"))) <= LONG else None
        channel = {"type": WHISPER if wish.get("p2p") else GROUP, "name": friends.text(wish.get("channelName")), "owner": self.aid,
                   "extra": extra or {}, "made": now(), "by": self.aid, "members": {}, "messages": []}
        if len(others) >= MANY:
            raise friends.Refused(friends.FULL)
        return name, self.enter(name, channel, [self.aid, *others])

    def unwanted(self, channel, aid):
        """Whoever the owner has blocked, and whoever he has sent away, until the owner himself asks him in again."""
        return friends.has_blocked(channel["owner"], aid) or aid in channel.get("out", ()) and self.aid != channel["owner"]

    def enter(self, name, channel, who):
        """Whoever has blocked this player, or is blocked by him, does not get into a group with him this way."""
        if channel["type"] == GROUP:
            who = [aid for aid in who if not friends.has_blocked(aid, self.aid) and not friends.has_blocked(self.aid, aid)
                   and (aid in channel["members"] or not self.unwanted(channel, aid))]
        fresh = [aid for aid in who if aid not in channel["members"]]
        if len(channel["members"]) + len(fresh) > MANY:
            raise friends.Refused(friends.FULL)
        before = self.summary(name, channel, None) if channel["members"] else None
        if fresh:
            with friends.STORE.change("channels", only=name):
                table()[name] = channel
                for aid in fresh:
                    if aid in channel.get("out", ()):
                        channel["out"].remove(aid)
                    channel["members"][aid] = {"joined": now(channel), "read": last(channel)}
            self.changed(JOINED if before else CREATED, list(channel["members"]), name, channel, before, fresh)
        return channel

    def answered(self, channel, one, text):
        """The server's own words under what he wrote (one). ChatComponent.on_channel_message_received drops all that has himself as the sender, since it has shown his text
        already, and SaveChatMessage writes "admin" for one without a sender. A whisper needs a number there (ShowP2PMsg), so for that it comes in Nearby."""
        name = one["channelId"]
        try:
            kind = friends.number(json.loads(one["extra"]["ex"])["channel_type"])  # ChatChannelType: the client names it with every message
        except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
            kind = PLACE
        if channel["type"] == WHISPER and self.aid in self.social.sessions:
            name, kind = place(self.social.sessions[self.aid]), PLACE
        self.push(self.aid, SAID, {"message": {**one, "messageId": secrets.token_hex(12), "poster": "", "channelId": name, "messageType": 0, "message": text,
                                               "extra": {"ex": json.dumps({"canTranslate": 0, "channel_type": kind})}}})

    def say(self, name, channel, wish):
        extra = wish.get("extra", "")
        if len(str(wish.get("message") or "")) + len(json.dumps(extra)) > LONG:
            raise friends.Refused(NOT_IN)
        one = {"messageId": secrets.token_hex(12), "message": str(wish.get("message") or ""), "poster": self.aid, "ts": now(channel),
               "channelId": name, "messageType": friends.number(wish.get("messageType")), "at_all": bool(wish.get("at_all")),
               "at_aids": [str(aid)[:32] for aid in list(wish.get("at_aids") or ())[:MANY]], "extra": extra}
        everybody = list(channel["members"])
        # Only he sees it, and what the matter is
        if reason := players.spoken(one["message"], getattr(self.social.connections.get(self.aid), "guest", None)) or players.muted(self.aid):
            self.push(self.aid, SAID, {"message": one})
            self.answered(channel, one, reason)
            return one["messageId"]
        if channel["type"] in HALLS:
            if channel["type"] == PACK:
                # The wire timestamps can run ahead in a burst. Compare actual send time with membership instead.
                posted = channel.setdefault("posted", {})
                posted[one["messageId"]] = time.time()
                for old in channel["messages"][:max(0, len(channel["messages"]) + 1 - KEPT)]:
                    posted.pop(old["messageId"], None)
            channel["messages"].append(one)
            del channel["messages"][:-KEPT]
            everybody = [aid for aid in everybody if not friends.has_blocked(aid, self.aid)]
            if channel["type"] == TUTOR:
                self.social.sessions[self.aid].mentor.did(mentor.CHANNEL)
        elif channel["type"] == WHISPER and any(friends.has_blocked(aid, self.aid) for aid in everybody):
            everybody = [self.aid]  # it goes nowhere, and he is not told why
        else:
            kept, size = [], 0
            for old in reversed([*channel["messages"], one][-KEPT:]):  # the last ones, and not more text than MUCH
                size += len(json.dumps(old))  # as it stands in the file, where an emoji has twelve characters
                if kept and size > MUCH:
                    break
                kept.append(old)
            friends.STORE.put(channel, "messages", kept[::-1])
        if channel["type"] == WHISPER and len(everybody) == 2:
            for aid, other in (everybody, everybody[::-1]):
                if (his := self.social.sessions.get(aid)) and his.avatar_id in his.guids:  # first, so that the list knows him when the message comes
                    his.set_attr(his.avatar_id, ["Friend_recentContacts", other], one["ts"] / 1000)
        for aid in everybody:  # he gets his own as well: the client waits for it
            self.push(aid, SAID, {"message": one})
        # TargetListenData 18005 counts sends, including a sender-only echo so a block stays private.
        if sender := self.social.sessions.get(self.aid):
            with gate.DB.whole():
                sender.triumphs.happened("ChatClientSendMsg")
                if channel["type"] == WHISPER and len(everybody) == 2:
                    target = next(aid for aid in everybody if aid != self.aid)
                    if one["message"].strip() == "/duel":
                        import cardmatch
                        cardmatch.invite(self.social, self.aid, target)
                    elif one["message"].strip() == "/hi":
                        greet(self.social, self.aid, target)
                if channel["type"] == PACK and one["message"].strip():
                    sender.avatar["packMessages"] = sender.avatar.get("packMessages", 0) + 1
                    if 120137 in sender.handbook.told:
                        sender.handbook.check()
                gate.DB.save()
        return one["messageId"]


def said(session, aid):
    """What this player has read from that one last, as the server has it: a report must not be able to put words into somebody's mouth."""
    import social
    his = Chat(social, str(session.avatar["roleid"]))
    channels = [his.hall(name) for name in rooms(session)] if his.aid in social.sessions else []
    channels += [one for one in table().values() if his.aid in one["members"]]
    lines = [one for channel in channels if channel for one in his.seen(channel) if one["poster"] == str(aid)]
    return [one["message"] for one in sorted(lines, key=lambda one: one["ts"])]


class Handlers:
    """For GateSession: the client learns from the game server which channels there are."""
    def accuse(self, uid, reason, more, what=""):
        """The game says "report sent" by itself, whatever comes of it."""
        why = ": ".join(filter(None, (players.REASONS.get(reason, f"reason {reason}") if type(reason) is int else "other", players.text(more), what and f"({what})")))
        players.report(self, str(uid), why, said(self, uid))

    # CommonReportUI. Of these, only who, why and his own words count; names and messages in there are what his game says, not what the server knows
    def cs_Accuse__AccuseOther(self, eid, uid=0, reason=0, _part=0, more="", *rest):
        self.accuse(uid, reason, more)

    def cs_Accuse__AccuseComment(self, eid, uid=0, _kind=0, reason=0, _part=0, more="", *rest):
        self.accuse(uid, reason, more, "a comment")

    def cs_Accuse__ReportChannelName(self, eid, reason=0, _part=0, more="", uid=0, *rest):
        self.accuse(uid, reason, more, "the name of a channel")

    def cs_Accuse__ReportRecruitName(self, eid, reason=0, _part=0, more="", uid=0, *rest):
        self.accuse(uid, reason, more, "the text of a fireteam search")

    def nearby_player(self, uid):
        import social
        players = pair(social, str(self.avatar["roleid"]), str(uid))
        if players and players[0] is self:
            other = players[1]
            if other in self.others.seen() and self in other.others.seen():
                return other

    def cs_BreakIce__ReqSayHi(self, eid, uid, emote=0, *rest):
        import rewards
        import wardrobe
        if type(emote) is not int or emote and rewards.items().get(emote, [None])[0] != wardrobe.EMOTES["Emote"][1]:
            return
        if other := self.nearby_player(uid):
            whom, until = getattr(self, "say_hi", (None, 0))
            if whom == other.avatar_id and time.monotonic() < until:
                return
            self.say_hi = other.avatar_id, time.monotonic() + GREETING_SECONDS
            other.entity_call("BreakIce.NotifyOnSayHi", self.avatar_id.decode(), emote, eid=other.avatar_id)

    def cs_BreakIce__ReqReplySayHi(self, eid, uid, *rest):
        if other := self.nearby_player(uid):
            whom, until = getattr(other, "say_hi", (None, 0))
            if whom != self.avatar_id or time.monotonic() >= until:
                return
            greeted(self, other)
            other.entity_call("BreakIce.NotifySayHiDone", self.avatar_id.decode(), False, eid=other.avatar_id)
            gate.DB.save()

    def chat_props(self):
        try:
            known = contacts(str(self.avatar["roleid"]))
        except OSError as error:  # the file of the friends cannot be read: the game goes on without them
            gate.LOGF(f"chat: {error!r}")
            known = {}
        return {"Chat_officialChannels": {kind: {"subUniChannelId": name} for name, kind in OFFICIAL.items()}, "Friend_recentContacts": known,
                **self.open_props()}

    def open_props(self):
        """Whether the chat and the friends are open, and whether the client has asked for that before (ChildProtectComponent)."""
        chosen = self.avatar.get("open", {})
        return {f"ChildProtect_{when}{what}": value for what in OPENS.values()
                for when, value in (("open", chosen.get(what, False)), ("initOpen", what in chosen))}

    def cs_ChildProtect__ActiviteFunction(self, eid, function=0, on=True, *rest):
        """The chat or the friends, on or off. The client asks for both by itself, once, unless the account is that of a child."""
        what = OPENS.get(function) if isinstance(function, int) else None
        if what and on in (0, 1):
            self.avatar.setdefault("open", {})[what] = bool(on)
            gate.DB.save()
            self.set_props(self.avatar_id, {f"ChildProtect_initOpen{what}": True, f"ChildProtect_open{what}": bool(on)})

    def chat_place(self):
        """He is somewhere else: the client then asks for what was said there."""
        self.set_attr(self.avatar_id, ["Chat_sceneChannelId"], place(self))

    def cs_Friend__DelRecentContacts(self, eid, target="", *rest):
        """He takes somebody off his list. What they have written stays, and the next message brings it back."""
        me, other = str(self.avatar["roleid"]), str(target)
        channel = table().get(LETTERS[WHISPER] + "_".join(sorted([me, other])))
        if not channel or me not in channel["members"] or other not in contacts(me):
            return
        with friends.STORE.change("channels", only=LETTERS[WHISPER] + "_".join(sorted([me, other]))):
            channel.setdefault("gone", {})[me] = last(channel)
        self.set_attr(eid, ["Friend_recentContacts", other], None)

    def cs_Chat__ReTryJoinRelaxationOfficialChannel(self, eid, *rest):
        self.set_map(self.avatar_id, "Chat_officialChannels", self.chat_props()["Chat_officialChannels"])

    def cs_Chat__ReqOfficialChannelMemberUIds(self, eid, channel=0, *rest):
        import social  # it has this module
        me = str(self.avatar["roleid"])  # who plays offline is alone there
        self.entity_call("Chat.RespOfficialChannelMemberUIds", channel, [int(aid) for aid in social.sessions if aid == me or not self.offline and social.online(aid)]
                         if channel in OFFICIAL.values() else [], eid=eid)
