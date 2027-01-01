"""Who is who, when players from other computers come in through the door (server/door.py, docs/players.md).

Everybody from outside has an account: a name and a password. The password never gets here, only what his own computer makes of it (passkey.py). Each
of his computers has a random key of its own, which belongs to the account once he has logged in there. From then on that key is enough. Only hashes of
all this are kept, with the save (GateDb), so that a copy of the save always has the characters and their owners together: avatar["owner"] is the id of
an account. A character without one belongs to the host, whose games come from this computer and need no account: they are HOST, which only the
listener for this computer gives. Who is nobody (None) may do nothing. What somebody may see and do hangs on that, never on what his game says.
All limits here are ours."""
import base64
import collections
import hashlib
import hmac
import json
import math
import re
import secrets
import sys
import time

import gate
import mail
import rewards
import watch

HEX = re.compile("[0-9a-f]{64}")
NAME = re.compile("[A-Za-z0-9][A-Za-z0-9_-]{2,15}")  # no letters that only look like others
VERSION = 1
MOST = 40          # players from outside at the same time. 60 is the end of what the server holds (docs/load.md)
KNOWN = 2000       # accounts: an invite that has got about must not fill the save
DEVICES = 8        # computers of one account; with one more, the oldest has to log in again
CHARACTERS = 4     # of one account
CALLS, WINDOW = 2000, 10  # what one player may send in so many seconds. A real game: 139 at most, none longer than 723 bytes (docs/attack.md)
HEAVY = 16 << 20   # bytes in the save for all characters of one account: many times what somebody with everything has (docs/players.md)
WEIGHED = 60       # seconds between two looks at that
WORK = 2.0         # seconds of the processor that his calls may take in that time; no mission comes near it
COMING = {"LoginSAuth", "ReqAvatarLogin", "Space.OnTeleportDone"}  # takes one second here, and three on a slow computer: once in that time it does not count
LONGEST = 1 << 16  # bytes of one message of his, unpacked
WEIGHT = 256       # so many bytes of a message count as one more call: to read a long one is work, too
UNREAD = 8000      # segments that he has not acknowledged (some 10 MB): the longest login has a few hundred
PAUSE = 600        # seconds in which so many tries may go wrong:
TRIES = {"name": 5, "address": 20}  # for one name from one address, and for all names from it. The account itself is never locked
ACTS, REPORTS = 1000, 200  # so many are kept; of the gifts as many again
INVITES, LASTS = 200, 7 * 86400  # open ones, and seconds
RANKS = {"player": 0, "moderator": 1, "admin": 2}
ABOVE = 3          # the host
TOO_BIG = "Your characters have more in them than this server can keep. Please talk to the host."
here = {}  # {id: Player}: who is connected
failed = collections.defaultdict(list)  # {(kind, ...): when}


class Refused(Exception):
    """The text is for the player. why, for his launcher: "login" (this computer is not known yet), "wrong", "wait", "invite", "taken", "name",
    "banned", "full", "no more" or "version"."""
    def __init__(self, why, text):
        super().__init__(text)
        self.why = why


class Host:
    """The host's own games, on this computer."""
    id, name, welcome = None, "host", {}

    def spend(self, calls=1):
        return True

    def worked(self, seconds, name=""):
        return True


HOST = Host()


class Player:
    """One connection of somebody from outside."""
    def __init__(self, who, welcome=None):
        self.id, self.welcome, self.sent, self.since = who, welcome or {}, 0, time.monotonic()
        self.weighed, self.work, self.came = self.since, 0.0, set()

    @property
    def name(self):
        return known()[self.id]["name"]

    def spend(self, calls=1):
        """Whether he may send that. Nobody gets near this by playing; who does is put out."""
        now = time.monotonic()
        if now - self.since > WINDOW:
            self.sent, self.since, self.work, self.came = 0, now, 0.0, set()
        self.sent += calls
        if self.sent > CALLS:
            too_much(self, "Your game has sent too much at once.")
        return self.sent <= CALLS

    def worked(self, seconds, name=""):
        """What his calls have cost. Some take half a second, and everybody waits for them: he may not ask for those as often as for a cheap one."""
        if name in COMING and name not in self.came:
            self.came.add(name)
            return self.work <= WORK
        before, self.work = self.work, self.work + seconds
        if before <= WORK < self.work:
            too_much(self, "Your game has asked for too much at once.")
        return self.work <= WORK


def known():
    return gate.DB.data.setdefault("players", {})


def characters(who):
    return [one["name"] for one in gate.DB.of(who).values() if one.get("name")]


def code():
    """80 random bits: nobody guesses them."""
    return base64.b32encode(secrets.token_bytes(10)).decode()


def typed(value):
    return re.sub("[^A-Z2-7]", "", value.upper())[:32] if isinstance(value, str) else ""


def invites():
    """Those that still count: {code: {"made", "many"}}."""
    now, all_ = time.time(), gate.DB.data.setdefault("invites", {})
    for old in [one for one, about in all_.items() if not about["many"] and now - about["made"] > LASTS]:
        del all_[old]
    return all_


def new_invite(many=False):
    """For one person, who has a week, or for many, until the host takes it back or somebody who came with it is banned."""
    if len(invites()) >= INVITES:
        return None
    fresh = code()
    invites()[fresh] = {"made": int(time.time()), "many": many}
    gate.DB.save()
    return fresh


def hashed(secret, salt=""):
    """All that is hashed here is random or has gone through scrypt on the player's computer: 80 bits or more, so nobody can guess his way back, and
    it need not be slow here, where everybody would wait for it."""
    return hmac.new(salt.encode(), secret.encode(), hashlib.sha256).hexdigest()


def hexed(value, what="key"):
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise Refused("version", f"The {what} from this computer is damaged. Please log in again.")
    return value


# ---- coming in ----
def slow(name, address, wrong=False):
    """Who guesses has to wait. An account that is attacked still comes in from the computers that it knows."""
    now = time.monotonic()
    keys = {("address", address): "address", **({("name", name, address): "name"} if name else {})}
    for key, kind in keys.items():
        failed[key] = [one for one in failed[key] if now - one < PAUSE]
        if wrong:
            failed[key].append(now)
        elif len(failed[key]) >= TRIES[kind]:
            raise Refused("wait", "Too many wrong tries. Please wait ten minutes.")
        if not failed[key]:
            del failed[key]
    if len(failed) > 10000:
        for key in [key for key, times in failed.items() if now - times[-1] >= PAUSE]:
            del failed[key]


def of_name(name):
    return next((who for who, one in known().items() if one["name"].lower() == name), None)


def account(wish, given, address):
    """(id, what he is told) for somebody who signs up, logs in, has forgotten his password ("recover") or wants another one ("change")."""
    do, name = wish.get("do"), wish.get("name")
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise Refused("name", "A name has 3 to 16 letters or digits, also - and _.")
    low = name.lower()
    slow(low, address)
    if do == "sign up":
        secret = hexed(wish.get("pass"), "password")
        given = typed(given)
        if not gate.DB.data.get("everybody") and given not in invites():
            slow(None, address, wrong=True)
            raise Refused("invite", "This invite is not valid (any more). Ask the host for a new one.")
        if of_name(low):
            raise Refused("taken", "Somebody has this name already.")
        if len(known()) >= KNOWN:
            raise Refused("no more", "This server takes no new players.")
        who, recovery = secrets.token_hex(8), code()
        salt = secrets.token_hex(16)
        known()[who] = {"name": name, "salt": salt, "pass": hashed(secret, salt), "recovery": hashed(recovery, salt), "keys": [], "first": int(time.time())}
        if given in invites():
            known()[who]["invite"] = given
            if not invites()[given]["many"]:
                del invites()[given]
        return who, {"recovery": recovery}
    who = of_name(low)
    one = known().get(who, {})
    salt = one.get("salt", "")
    if do in ("log in", "change"):
        good = secrets.compare_digest(one.get("pass", ""), hashed(hexed(wish.get("pass"), "password"), salt))
    elif do == "recover":
        good = secrets.compare_digest(one.get("recovery", ""), hashed(typed(wish.get("code")), salt))
    else:
        raise Refused("version", "This server needs another version of Lightkeeper.")
    if not good:  # the same for a name that nobody has
        slow(low, address, wrong=True)
        raise Refused("wrong", "Wrong recovery code or name." if do == "recover" else "Wrong name or password.")
    if do == "log in":
        return who, {}
    new, recovery = hashed(hexed(wish.get("new"), "password"), salt), code()
    one.update({"pass": new, "recovery": hashed(recovery, salt), "keys": []})  # and logged out everywhere
    return who, {"recovery": recovery}


async def admit(hello, address="", ahead=0):
    """The Player for a new connection, or Refused. Nothing of the hello is written into the log. ahead: how many wait before him (door.py)
    "full" comes last and has `who` and `welcome`: he is known now, so that only the key is asked when there is a place."""
    if not isinstance(hello, dict) or hello.get("version") != VERSION:
        raise Refused("version", "This server needs another version of Lightkeeper.")
    key, wish, welcome = hashed(hexed(hello.get("key"))), hello.get("account"), {}
    if wish is not None:
        who, welcome = account(wish if isinstance(wish, dict) else {}, hello.get("invite"), address)
    else:
        who = next((one for one, saved in known().items() if key in saved["keys"]), None)
        if not who:
            raise Refused("login", "Please log in.")
    one = known()[who]
    if banned(one):
        raise Refused("banned", sentence("You are banned from this server", one["banned"], one.get("banned why")))
    for other in known().values():  # a computer belongs to who has logged in there last
        if key in other["keys"] and other is not one:
            other["keys"].remove(key)
    if key not in one["keys"]:
        one["keys"] = [*one["keys"], key][-DEVICES:]
    if (left := paused.get(who, (0, 0))[1] - time.monotonic()) > 0:
        raise Refused("wait", f"Your game has sent things that no game sends. You can come back in {math.ceil(left / 60)} min.")
    if heavy(who):
        raise Refused("heavy", TOO_BIG)
    if who not in here and len(here) + ahead >= MOST and not rank(who):
        if wish is not None:  # not each time that somebody in the line is looked at: the whole save is written
            gate.DB.save()
        full = Refused("full", "This server is full. Try again later.")
        full.who, full.welcome = who, welcome
        raise full
    one["last"] = int(time.time())
    if news := one.pop("news", None):
        welcome = {**welcome, "news": news}
    if holds(one.get("muted")):
        welcome = {**welcome, "news": [*welcome.get("news", ()), sentence("You are muted", one["muted"], one.get("muted why"))]}
    gate.DB.save()
    if before := here.get(who):  # another computer of his, or he is back before we have noticed that he was gone
        put_out(before, "You are connected from somewhere else now.")
    here[who] = player = Player(who, welcome)
    gate.LOGF(f"players: {who} is here, {len(here)} from outside")
    return player


def gone(player):
    if here.get(player.id) is player:
        del here[player.id]
        if player.id in known():
            known()[player.id]["last"] = int(time.time())
            gate.DB.soon()
        gate.LOGF(f"players: {player.id} has gone, {len(here)} from outside")


def heavy(who):
    """Whether his characters are too big. All players share one file that is written whole, so he would slow down everybody."""
    size = sum(len(gate.saved(one)) for one in gate.DB.of(who).values())
    if size > HEAVY:
        gate.LOGF(f"players: the characters of {who} are too big: {size} bytes")
    return size > HEAVY


def weigh(player):
    """Called every second while he is here"""
    now = time.monotonic()
    if now - player.weighed > WEIGHED:
        player.weighed = now
        if heavy(player.id):
            put_out(player, TOO_BIG)


PAUSES = 1, 5, 30, 120  # minutes; ours
FORGOTTEN = 86400
paused = {}  # {id: (how many times, until when)}, not saved


def too_much(player, text):
    """Put out for what no game does. He may not come back at once: each time he could stop the server for WORK seconds."""
    if here.get(player.id) is player:  # not for what is still under way from him: that is the same offence
        now = time.monotonic()
        times, until = paused.get(player.id, (0, 0))
        times = times + 1 if now - until < FORGOTTEN else 1
        paused[player.id] = times, now + PAUSES[min(times, len(PAUSES)) - 1] * 60
        watch.seen(player, watch.FLOOD)
    put_out(player, text)


def put_out(player, text):
    gone(player)
    gate.LOGF(f"players: {player.id} is put out: {text}")
    if door := sys.modules.get("door"):
        door.drop(player, text)


def log_out(player):
    """Everywhere: all his computers have to log in again."""
    known()[player.id]["keys"] = []
    gate.DB.save()
    put_out(player, "You are logged out everywhere.")


# ---- the host, his admins and moderators ----
MODERATORS = {"list", "kick", "ban", "mute", "unmute", "reports"}
ADMINS = MODERATORS | {"unban", "reset", "acts", "give"}
HOSTS = ADMINS | {"invite", "invites", "no invite", "everybody", "role"}
MAY = {1: MODERATORS, 2: ADMINS, ABOVE: HOSTS}
SHORT = 24  # hours: the longest ban of a moderator
GIFT = 100000  # so many of one thing in one letter at most; ours
UNOPENED = 200  # so many gifts can wait for one character; ours. The client's mailbox holds 1000 letters


def rank(who):
    """Looked up each time, so that a role that is taken away is gone at once."""
    return RANKS.get(known().get(who, {}).get("role"), 0)


def sentence(what, until, why):
    return what + (f" until {time.strftime('%Y-%m-%d %H:%M', time.gmtime(until))} UTC" if until and until > 0 else "") + "." + (f" Reason: {why}" if why else "")


def holds(until):
    """Of a ban or a mute: when it ends, or -1 for never."""
    return bool(until) and (until < 0 or until > time.time())


def banned(one):
    return holds(one.get("banned"))


def muted(aid):
    """What this character reads if nobody may hear or read him now, or None."""
    one = known().get(gate.DB.avatars().get(str(aid), {}).get("owner"), {})
    return sentence("You are muted", one["muted"], one.get("muted why")) if holds(one.get("muted")) else None


def text(value, most=200):
    return " ".join("".join(c if c.isprintable() else " " for c in str(value or "")).split())[:most]


def command(wish, by):
    """What the host (HOST), an admin or a moderator (Player) wants: {"do": ...}, mostly with "who", an id or the name of an account, and "why".
    list, kick, mute and ban (with "hours", or for ever), unmute, reports (the newest 20 with the last three lines of each; the host gets everything with "all"); admins: unban, acts (what has been done), reset (a new recovery code for
    somebody who has forgotten his password); the host: invite ("many"), invites, no invite ("code"), everybody ("on": sign up without an invite),
    role ("role"). Nobody can do anything to somebody of his own rank or above."""
    mine = ABOVE if by is HOST else rank(by.id) if isinstance(by, Player) and here.get(by.id) is by and not banned(known().get(by.id, {})) else 0
    signed = by.name if isinstance(by, Player) else HOST.name
    if by is HOST and isinstance(wish, dict) and wish.get("for"):  # tools/discord_bot.py asks for an admin: with his rights, and his name stays with it
        mine, signed = RANKS["admin"], "Discord: " + text(wish["for"], 40)
    if not isinstance(wish, dict) or wish.get("do") not in MAY.get(mine, ()):
        return {"error": "You may not do that."}
    do, why, hours, on = wish["do"], text(wish.get("why")), wish.get("hours"), wish.get("on") is True
    if do == "list":
        return {"may": sorted(MAY[mine]), "players": [{"id": eid, "name": saved["name"], "characters": characters(eid), "online": eid in here, "role": saved.get("role", "player"),
                             "banned": saved["banned"] if banned(saved) else 0, "muted": saved["muted"] if holds(saved.get("muted")) else 0,
                             "first": saved["first"], "last": saved.get("last", saved["first"])} for eid, saved in known().items()]}
    if do == "acts":
        return {"acts": gate.DB.data.get("acts", [])}
    if do == "reports":  # the launcher asks every few seconds, and what is longer than social.BIGGEST never gets to a moderator elsewhere
        found, ours = gate.DB.data.get("reports", []), watch.rows()
        watched = len(ours)
        return {"reports": found if by is HOST and wish.get("all") is True else
                sorted([{**one, "lines": [text(line) for line in one["lines"][-3:]]} for one in found[watched - 20:]] + ours, key=lambda one: one["time"])}
    if do == "invite":
        fresh = new_invite(wish.get("many") is True)
        return {"invite": fresh} if fresh else {"error": "There are too many open invites."}
    if do == "invites":
        return {"invites": invites()}
    if do == "no invite":
        invites().pop(typed(wish.get("code")), None)
        gate.DB.save()
        return {"done": True}
    if do == "everybody":
        gate.DB.data["everybody"] = on
        gate.DB.save()
        return {"done": True}
    who = wish.get("who") if isinstance(wish.get("who"), str) else ""
    who = who if who in known() else of_name(who.lower())
    one = known().get(who)
    if not one:
        return {"error": "Nobody has this name."}
    if do == "give":  # also to himself: it is in the list of what was done
        return give(who, one, wish, why, signed)
    if rank(who) >= mine:
        return {"error": "Only somebody above may do that."}
    until = int(time.time() + hours * 3600) if type(hours) in (int, float) and 0 < hours < 1e6 else -1
    if do == "ban" and mine == 1:
        if not 0 < until <= time.time() + SHORT * 3600:
            return {"error": f"Moderators can ban for {SHORT} hours at most."}
        if banned(one) and not 0 < one["banned"] < until:
            return {"error": "This ban is a longer one already."}
    if do == "role" and wish.get("role") not in RANKS:
        return {"error": "player, moderator or admin"}
    answer = {"done": True}
    if do in ("ban", "mute"):
        name = {"ban": "banned", "mute": "muted"}[do]
        one[name], one[name + " why"] = until, why
        if do == "ban":
            invites().pop(one.get("invite"), None)  # he could sign up with it again, as somebody new
    elif do in ("unban", "unmute"):
        for name in {"unban": ("banned", "banned why"), "unmute": ("muted", "muted why")}[do]:
            one.pop(name, None)
    elif do == "role":
        one["role"] = why = wish["role"]
    elif do == "reset":
        answer["recovery"] = code()
        one.update(recovery=hashed(answer["recovery"], one["salt"]), keys=[])
        one.setdefault("news", []).append(f"{time.strftime('%Y-%m-%d %H:%M', time.gmtime())} UTC: {signed} has reset your login.")
    noted({"by": signed, "do": do, "who": one["name"], "why": why, "until": until if do in ("ban", "mute") else 0})
    gate.DB.save()
    if who in here and do in ("kick", "ban", "reset"):
        put_out(here[who], sentence("You are banned from this server", until, why) if do == "ban" else "Your login was reset." if do == "reset"
                else sentence("You have been asked to leave", 0, why))
    return answer


def noted(act):
    """Into the list of what was done. Gifts are only pushed out by other gifts: nobody can hide one behind a thousand mutes."""
    acts = gate.DB.data.setdefault("acts", [])
    acts.append({"time": int(time.time()), **act})
    alike = [one for one in acts if (one["do"] == "give") == (act["do"] == "give")]
    if len(alike) > ACTS:
        acts.remove(alike[0])


def give(who, one, wish, why, signed):
    """Things for all his characters or the one that is called "character", in a letter: he takes them out of it when he likes, also if he is not here now."""
    item, number = str(wish.get("item")), wish.get("number", 1)
    if not re.fullmatch(r"[0-9]{1,12}", item) or not rewards.entry("ItemData", item):
        return {"error": "The game has no item with this number."}
    most = rewards.most_in_a_letter(item, GIFT)
    if not most:
        return {"error": "This kind of item cannot be given."}
    if type(number) is not int or not 0 < number <= most:
        return {"error": f"1 to {most} of this item at once."}
    avatars = [avatar for avatar in gate.DB.of(who).values() if not wish.get("character") or avatar.get("name") == wish["character"]]
    if not avatars:
        return {"error": "There is no such character."}
    if any(mail.waiting(avatar, "gift ") >= UNOPENED for avatar in avatars):
        return {"error": f"{UNOPENED} gifts are waiting there already."}
    for avatar in avatars:
        mail.write(avatar, "gift " + secrets.token_hex(8), "A gift", why or "From the team of this server.", {item: number})
    noted({"by": signed, "do": "give", "who": one["name"], "why": text(f"{number} x item {item}" + (f" ({why})" if why else "")), "until": 0})
    gate.DB.save()
    return {"done": True}


# ---- the same from the chat, for who is playing ----
SPOKEN = {"kick": 0, "mute": 1, "ban": 24, "unmute": 0, "unban": 0}  # and for how many hours if he does not say
SPAN = re.compile(r"(\d{1,4})([mhd])")
HOW = "/kick NAME why, /mute NAME 30m why, /ban NAME 2h why, /unmute NAME, /unban NAME, /reports. The time can also be 3d or forever."


def meant(rest):
    """([ids of accounts], what comes after the name). A name is that of an account or of a character, which can have spaces; with @ only that of an
    account. Whoever has called his character like somebody else must not bring the ban on him: then there are two, and nothing is done."""
    found, length = set(), 0
    low = rest.lower()
    only = low.startswith("@")
    for who, one in known().items():
        for name in ["@" + one["name"]] if only else [one["name"], *characters(who)]:
            if (low + " ").startswith(name.lower() + " ") and len(name) >= length:
                found = {*(found if len(name) == length else ()), who}
                length = len(name)
    return sorted(found), rest[length:].strip()


def spoken(line, by):
    """What a moderator, an admin or the host reads after such a line in the chat, or None if it is not one of these. Nobody else sees it or the line."""
    do, _, rest = line.strip().partition(" ")
    do, rest = do.lower(), " ".join(rest.split())
    if do[:1] != "/" or do[1:] not in {*SPOKEN, "reports"}:
        return None
    do = do[1:]
    if do == "reports":
        answer = command({"do": do}, by)
        return answer.get("error") or "\n".join(f"{one['who']} (@{one['account']}): {one['why']}" for one in answer["reports"][-5:]) or "No reports."
    if by is not HOST and not (isinstance(by, Player) and rank(by.id)):  # before he learns who has which account
        return "You may not do that."
    who, more = meant(rest)
    if not who:
        return ("Nobody has this name. " if rest else "") + HOW
    if len(who) > 1:
        return "More than one player is called that. Use the account: " + ", ".join(sorted("@" + known()[one]["name"] for one in who))
    wish = {"do": do, "who": who[0]}
    if hours := SPOKEN[do]:
        first, _, after = more.partition(" ")
        if span := SPAN.fullmatch(first.lower()):
            hours, more = int(span[1]) * {"m": 1 / 60, "h": 1, "d": 24}[span[2]], after
        elif first.lower() == "forever":
            hours, more = None, after
        wish["hours"] = hours
        if hours == 0:
            return HOW
    answer = command({**wish, "why": more}, by)
    name = "@" + known()[who[0]]["name"]
    return answer.get("error") or f"{do}: {name}" + (f", {f'{hours:g} h' if hours >= 1 else f'{hours * 60:g} min'}" if hours else ", forever" if hours is None else "") + (f". Reason: {text(more)}" if more else "")


REASONS = {1: "name", 2: "behaviour or speech", 3: "fraud", 4: "cheating", 5: "illegal content", 6: "voice chat", 7: "does not play along", 8: "other", 14: "name of a channel",
           15: "description of a channel", 17: "fireteam search", 20: "introduction", 21: "stickers", 22: "content", 23: "comments"}  # of ReportOptionsData: the order in ReportConfigData beside the texts of the game's windows. 9 to 13, 16, 18, 19 and 24 not seen yet


def report(session, aid, why, lines):
    """A player reports a character, with what he has read from him last. Only moderators see it; it is not written into the log."""
    avatar = gate.DB.avatars().get(str(aid))
    reports = gate.DB.data.setdefault("reports", [])
    mine = str(session.avatar["roleid"])
    if not avatar or str(aid) == mine or sum(one["by id"] == mine and time.time() - one["time"] < 3600 for one in reports) >= 5:
        return False
    reports.append({"time": int(time.time()), "by": session.avatar.get("name", ""), "by id": mine, "who": avatar.get("name", ""),
                    "account": known().get(avatar.get("owner"), {}).get("name", "host"), "why": text(why), "lines": [text(line, 500) for line in lines[-10:]]})
    del reports[:-REPORTS]
    gate.DB.save()
    return True


# ---- a character goes home ----
OTHERS = "owner", "hunt", "clan", "recordTeams"  # of an avatar: what is about somebody else


def home(player, roleid):
    """A copy of his character for the save on his own computer, as JSON, or None. What belongs to the others here stays here."""
    avatar = gate.DB.of(player.id).get(str(roleid))
    if not avatar:
        return None
    return json.dumps({name: value for name, value in json.loads(gate.saved(avatar)).items() if name not in OTHERS})


# ---- the characters ----
FACE = {"faceId": str, "bodyType": int, "voice": int, "pronoun": int, "faceCreateData": dict}  # what the screen for a new character sends
PREFAB = re.compile(r"\w{1,32}")


def plain(value, deep=0):
    """Whether it is something that a save and the other games can take."""
    if isinstance(value, dict):
        return deep < 4 and len(value) <= 200 and all(isinstance(key, (str, int)) and plain(key) and plain(one, deep + 1) for key, one in value.items())
    if isinstance(value, (list, tuple)):
        return deep < 4 and len(value) <= 200 and all(plain(one, deep + 1) for one in value)
    if isinstance(value, float):
        return abs(value) < 1e9
    return isinstance(value, str) and len(value) <= 200 or isinstance(value, int) and abs(value) < 1 << 63


def finite(value):
    """No number that is none (nan) or endless: it passes every "is he allowed to" that compares."""
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, dict):
        return all(finite(key) and finite(one) for key, one in value.items())
    return all(map(finite, value)) if isinstance(value, (list, tuple)) else True


def looks(prefab, param):
    """What a guest may bring into a new character: its looks and nothing else. None if he sends nonsense."""
    kept = {key: param[key] for key, kind in FACE.items() if type(param.get(key)) is kind}
    if not isinstance(prefab, str) or not PREFAB.fullmatch(prefab) or not plain(kept) or not all(0 <= kept.get(key, 0) < 10 for key in ("bodyType", "voice", "pronoun")):
        return None
    return kept
