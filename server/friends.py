"""Friends, invitations, blocked players and who is online (part saf of the second service, docs/social.md).

What the questions and answers hold was read from the client's scripts (SocialAndFriendClient, FriendComponent). Their numbers are from
the running game (SocialFriendDataCmd): a push is the number there + 1.

Saved in the folder social next to the characters, a file for each save and with its name: {"friends": {aid: {aid: {"ts", "note", "group"}}}, "blocked": {aid: [aid]}, "invitations": {id: …},
"groups": {aid: {id: name}}, "cards": {aid: the last name card}}."""
import contextlib
import json
import marshal
import os
import secrets
import time

import gate
import saving

SEND, INVITATIONS, ACCEPT, REJECT, STATUS, LIST, DELETE, BLOCK, UNBLOCK, NOTE, NEW_GROUP, GROUPS, SET_GROUP, BLOCKED, DROP_GROUP, RENAME, CONFIG = (
    27, 29, 31, 33, 41, 43, 47, 49, 51, 55, 57, 59, 61, 71, 85, 91, 227)
# What we say without being asked
CHANGED, INVITED, AGREED, DECLINED, ADDED, DELETED = 26, 36, 38, 40, 46, 54
UNKNOWN = 500  # an error of ours
PENDING, ACCEPTED, REJECTED = 0, 1, 2  # Invitation.status
FULL, TOO_MANY, GONE = 40114, 40111, 40115  # errors that FriendComponent has a text for (GONE: it says nothing when he declines)
MOST = {"Friends": 200, "BlackList": 200, "InvitationReceived": 100, "Group": 20}  # ours, as in the notes
DAYS = 7  # that an invitation is kept
ASKED = 100  # invitations of one player that wait for an answer; ours: nobody writes to everybody
LONGEST = 2000  # of a text that the client gives us to keep


class Refused(Exception):
    """The answer is an error of the client's, by its number."""


def path():
    """Not next to the characters themselves: the launcher takes every .json there for a save."""
    folder, name = os.path.split(os.path.abspath(gate.DB.path))
    return os.path.join(folder, "social", name)


def copied(row):
    """Of what is in the file, so of JSON's kinds only: copy.deepcopy takes three times as long."""
    return marshal.loads(marshal.dumps(row))


class Store(saving.Saving):
    calm = property(lambda self: gate.DB.calm)  # as the characters

    def __init__(self):
        self.path, self.data = None, {}

    def get(self, name):
        """One of the tables. The file is read when it is first needed: only then is it certain where the characters are. If that fails
        (OSError), nothing counts as read: otherwise the next save would write over what is there."""
        if self.path != path():
            found, where = {}, path()
            try:
                with open(where, encoding="utf-8") as f:
                    found = {key: value for key, value in json.load(f).items() if isinstance(value, dict)}
            except FileNotFoundError:
                pass
            except (ValueError, AttributeError) as error:
                os.replace(where, where + ".broken")  # kept, instead of being written over
                gate.LOGF(f"friends: {where} cannot be read and is now .broken: {error!r}")
            self.path, self.data = where, found
        return self.data.setdefault(name, {})

    def replace(self):
        """OSError if it cannot be written."""
        self.get("friends")
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
            f.write(gate.saved(self.data))
        for left in reversed(range(20)):
            try:
                os.replace(self.path + ".tmp", self.path)
                return True
            except PermissionError:  # as in GateDb.replace
                if not left:
                    raise
                time.sleep(0.02)

    @contextlib.contextmanager
    def change(self, *names, only=()):
        """What happens to these rows of these tables in here (only: one row, or several) is saved at the end, or has not happened: nobody may be told of
        something that is gone after a restart. So whatever is pushed comes after it. An open server saves a moment later (saving.py), with the characters.
        Not the whole table: with 300 accounts that took so long that one player who blocked somebody 150 times a second stopped the server for all."""
        only = (only,) if isinstance(only, str) else only
        assert only or {*names} <= {"invitations"}, "which rows?"  # without them nothing could be undone
        before = {name: {key: copied(self.get(name).get(key)) for key in only} for name in names if name != "invitations"}
        asked = dict(self.get("invitations")) if "invitations" in names else None  # they come and go, but none of them ever changes
        try:
            yield
            self.save()
        except BaseException:
            for name, rows in before.items():
                for key, old in rows.items():
                    if old is None:
                        self.data[name].pop(key, None)
                    else:
                        self.data[name][key] = old
            if asked is not None:
                self.data["invitations"] = asked
            raise

    def put(self, row, key, value):
        """The same for one value. Nothing is copied: this comes with every message and with every one that is read."""
        old, row[key] = row.get(key), value
        try:
            self.save()
        except BaseException:
            row[key] = old
            raise


STORE = Store()
saving.MORE.append(STORE)


def number(value, default=0):
    return int(value) if isinstance(value, (int, float)) or str(value).isdigit() else default


def text(value):
    return str(value or "")[:LONGEST]


def of(aid):
    return STORE.get("friends").get(aid, {})


def has_blocked(who, whom):
    return whom in STORE.get("blocked").get(who, [])


def pending(**who):
    """The invitations that still wait for an answer: pending(toAid="1")."""
    oldest = time.time() - DAYS * 86400
    return [one for one in STORE.get("invitations").values()
            if one["status"] == PENDING and one["ts"] > oldest and all(one[key] == aid for key, aid in who.items())]


def forget(*pair):
    """Whatever invitations there are between the two, and all that are too old."""
    keep = {one["id"] for one in pending() if {one["fromAid"], one["toAid"]} != {*pair}}
    table = STORE.get("invitations")
    for name in [name for name in table if name not in keep]:
        del table[name]


def part(rows, wish):
    start, many = number(wish.get("cursor")), number(wish.get("limit")) or len(rows)
    return rows[start:start + many]


class Friends:
    """Those of one player. `social` is the module: it knows who is connected."""
    def __init__(self, social, aid):
        self.social, self.aid = social, aid

    def user(self, aid, viewer=None):
        """Somebody as `viewer` sees him: with the note and the group that he has given him."""
        mine = of(viewer or self.aid).get(aid, {})
        return {**self.social.user(aid), "note": mine.get("note", ""), "group_id": mine.get("group", "")}

    def push(self, aid, command, payload):
        self.social.push(aid, self.social.MODULES["saf"], command, payload)

    def tell(self, online):
        """His friends see that he comes or goes."""
        for friend in of(self.aid):
            self.push(friend, CHANGED, {"user": {**self.user(self.aid, friend), "is_online": online, "type": 0}})

    def answer(self, command, wish):
        wish = wish if isinstance(wish, dict) else {}
        target = str(wish.get("target") or "")
        if command == LIST:
            rows = [self.user(aid) for aid in sorted(of(self.aid))]
            return {"friends": part(rows, wish), "total": len(rows)}
        if command == BLOCKED:
            rows = [self.user(aid) for aid in STORE.get("blocked").get(self.aid, [])]
            return {"blacklist": part(rows, wish), "total": len(rows)}
        if command == INVITATIONS:
            rows = pending(**{"toAid" if wish.get("received", True) else "fromAid": self.aid})
            return {"invitations": part(sorted(rows, key=lambda one: -one["ts"]), wish)}
        if command == SEND:
            return {"invitation": self.invite(target, wish)}
        if command in (ACCEPT, REJECT):
            return {"invitation": self.decide(wish.get("invitation"), command == ACCEPT)}
        if command == DELETE:
            self.part_with(target)
        elif command in (BLOCK, UNBLOCK):
            self.block(target, command == BLOCK)
        elif command == STATUS:
            return {"status": wish.get("status")}
        elif command == NOTE and target in of(self.aid):
            with STORE.change("friends", only=self.aid):
                of(self.aid)[target]["note"] = text(wish.get("note"))
        elif command == SET_GROUP and target in of(self.aid):
            group = str(wish.get("groupId") or "")
            with STORE.change("friends", only=self.aid):
                of(self.aid)[target]["group"] = group if group in STORE.get("groups").get(self.aid, {}) else ""
        elif command in (NEW_GROUP, RENAME, DROP_GROUP, GROUPS):
            return self.group(command, str(wish.get("groupId") or ""), text(wish.get("name")))
        elif command == CONFIG:
            known = {f"RuntimeConfig.Limit.{name}": {"v": {"limit": most}} for name, most in MOST.items()}
            known["RuntimeConfig.InvitationExp"] = {"v": {"days": DAYS}}
            return {"configs": {name: known[name] for name in wish.get("keys") or known if name in known}}
        return {}

    def invite(self, target, wish):
        if target == self.aid or not self.social.exists(target) or target in of(self.aid):
            raise Refused(GONE)
        if len(of(self.aid)) >= MOST["Friends"]:
            raise Refused(FULL)
        if waiting := pending(fromAid=self.aid, toAid=target):
            return waiting[0]
        one = {"id": secrets.token_hex(8), "fromAid": self.aid, "toAid": target, "ts": int(time.time()), "status": PENDING, "read": False,
               "intimate_relationship": number(wish.get("intimate_relationship")), "extra": text(wish.get("extra"))}
        if has_blocked(target, self.aid) or has_blocked(self.aid, target):
            return one  # it goes nowhere, and he is not told why
        if len(pending(toAid=target)) >= MOST["InvitationReceived"] or len(pending(fromAid=self.aid)) >= ASKED:
            raise Refused(TOO_MANY)
        with STORE.change("invitations"):
            STORE.get("invitations")[one["id"]] = one
        self.push(target, INVITED, {"invitation": one})
        return one

    def decide(self, wanted, accept):
        """The client sends the whole invitation back. We only take from it which one is meant, and it has to be one to him."""
        wanted = wanted if isinstance(wanted, dict) else {}
        one = next((one for one in pending(toAid=self.aid) if one["id"] == wanted.get("id")), None)
        if not one:
            raise Refused(GONE)
        other = one["fromAid"]
        if accept and max(len(of(self.aid)), len(of(other))) >= MOST["Friends"]:
            raise Refused(FULL)
        with STORE.change("friends", "invitations", only=(self.aid, other)):
            for a, b in ((self.aid, other), (other, self.aid)) if accept else ():
                STORE.get("friends").setdefault(a, {})[b] = {"ts": int(time.time()), "note": "", "group": ""}
            forget(self.aid, other)
        one = {**one, "status": ACCEPTED if accept else REJECTED}
        self.push(other, AGREED if accept else DECLINED, {"invitation": one})  # whoever invited is told first, as in the notes
        if accept:
            self.push(other, ADDED, {"user": {**self.user(self.aid, other), "type": 0}})
            self.push(self.aid, ADDED, {"user": {**self.user(other), "type": 0}})
            first, second = self.social.sessions.get(self.aid), self.social.sessions.get(other)
            for one_of in filter(None, (first, second)):
                one_of.triumphs.check()  # one waits for a friend
            if first and second:
                first.mentor.befriended(second)
                second.mentor.befriended(first)
        return one

    def part_with(self, target, blocked=False):
        """No longer friends; `blocked`: and nothing from him any more."""
        were = target in of(self.aid)
        if not were and not blocked:
            return
        with STORE.change("friends", "invitations", "blocked", only=(self.aid, target)):
            of(self.aid).pop(target, None)
            of(target).pop(self.aid, None)
            if blocked:
                STORE.get("blocked").setdefault(self.aid, []).append(target)
                forget(self.aid, target)
        if were:
            self.push(target, DELETED, {"user": self.user(self.aid, target)})
            self.push(self.aid, DELETED, {"user": self.user(target)})

    def block(self, target, on):
        rows = STORE.get("blocked").get(self.aid, [])
        if not on:
            if target in rows:
                with STORE.change("blocked", only=self.aid):
                    STORE.get("blocked")[self.aid].remove(target)
            return
        if target == self.aid or not self.social.exists(target):
            raise Refused(GONE)
        if target in rows:
            return
        if len(rows) >= MOST["BlackList"]:
            raise Refused(FULL)
        self.part_with(target, blocked=True)

    def group(self, command, name, title):
        mine = STORE.get("groups").get(self.aid, {})
        if command == GROUPS:
            return {"groups": [{"id": one, "name": called} for one, called in mine.items()]}
        if command == NEW_GROUP:
            if len(mine) >= MOST["Group"]:
                raise Refused(FULL)
            name = secrets.token_hex(4)
        elif name not in mine:
            return {}
        with STORE.change("groups", "friends", only=self.aid):
            mine = STORE.get("groups").setdefault(self.aid, {})
            if command != DROP_GROUP:
                mine[name] = title
                return {"group": {"id": name, "name": title}}
            del mine[name]
            for one in of(self.aid).values():
                one["group"] = "" if one["group"] == name else one["group"]
        return {}


class Handlers:
    """For GateSession: the client accepts, deletes and blocks through the game server (FriendComponent; blocking also in a contributor's recordings of
    client 1.4), and does the rest with part saf."""
    def friendly(self, reply, aid, act, eid):
        """Does it, and tells the client how it went. act can say who it was about."""
        import social  # it has this module
        error = 0
        try:
            aid = act(Friends(social, str(self.avatar["roleid"]))) or aid
        except Refused as refused:
            error = refused.args[0]
        except OSError as other:
            gate.LOGF(f"friends: {other!r}")
            error = UNKNOWN
        self.entity_call(reply, str(aid), error, eid=eid)

    def cs_Friend__AddBlackList(self, eid, target="", *rest):
        self.friendly("Friend.OnAddBlackList", target, lambda who: who.block(str(target), True), eid)

    def cs_Friend__RemoveBlackList(self, eid, target="", *rest):
        self.friendly("Friend.OnRemoveBlackList", target, lambda who: who.block(str(target), False), eid)

    def cs_Friend__AcceptInvitation(self, eid, one=None, *rest):
        one = one if isinstance(one, dict) else {}
        self.friendly("Friend.OnAcceptInvitation", one.get("fromAid", ""), lambda who: who.decide(one, True)["fromAid"], eid)

    def cs_Friend__DeleteFriend(self, eid, target="", *rest):
        self.friendly("Friend.OnDeleteFriend", target, lambda who: who.part_with(str(target)), eid)

    def cs_Friend__ReqSpaceOtherAvatars(self, eid, *rest):
        """Who is in the same place, for the list of players nearby."""
        self.entity_call("Friend.RespSpaceOtherAvatars", [[str(one.avatar["roleid"]), list(one.position)] for one in self.others.seen()], eid=eid)
