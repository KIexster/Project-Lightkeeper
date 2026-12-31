"""Asking to join a clan, and being invited (docs/clan.md). Its leaders choose whether everybody can join at once (defaultPassApply) or has to ask; then they see who has
asked, and accept or refuse. Both work while the other one is away.

In the save: a clan has "applied", {roleid: {"time", "name"}}, and "called", {roleid: when he was invited}, and a player "clanLog", what became of his applications. The names and numbers are the
client's own: GuildApplyMember, AvatarGuildLogItem, UConst.AvatarGuildLog..., GuildCommonData."""
import time

import gate
import hangar

LAPSES, AGAIN = 86400, 600  # seconds: an application (APPLY_TIMEOUT), and until he can ask a clan again that has refused him (REAPPLY_TIMEOUT)
KEPT = 100  # of his applications (AVATAR_GUILD_LOG_LIMIT)
MOST = 100  # applications that a clan has at a time. Ours
ASKED = 1  # AvatarGuildLogType: 1 to join one, 2 to found one
INVITED, PAUSE = 86400, 60  # seconds: an invitation (INVITE_TIMEOUT), and until the same player can be invited again (INVITE_CD)
AT_ONCE = 50  # players in one message. Ours
SENT, FULL, WAIT, NO_RIGHT = 1, 2, 3, 4  # GuildInviteResult
START, FAILURE, SUCCESS = 1, 20, 30  # AvatarGuildLogSttate
LAPSED, REFUSED, GONE, TAKEN = 101, 102, 100, 200  # AvatarGuildLogNewState


def clans():
    return gate.DB.data.get("clans", {})


def asks(clan):
    """Whether one has to ask."""
    return not clan.get("open", 1)


def applied(clan):
    """Who has asked and has no answer yet: {roleid: {"time", "name"}}."""
    now = time.time()
    return {roleid: one for roleid, one in clan.get("applied", {}).items() if now - one["time"] < LAPSES}


def history(avatar):
    """What became of his applications, the oldest first. Brought up to date: one lapses, and a clan can be gone."""
    log = avatar.get("clanLog", [])
    for one in log:
        if one["state"] == START and str(avatar.get("roleid")) not in applied(clans().get(one["guildInfo"]["id"], {})):
            one.update(hadReadRedDot=False, state=FAILURE, detailState=LAPSED if time.time() - one["time"] >= LAPSES else GONE)
    return log


def props(avatar):
    """What the client of a player knows about his applications."""
    log = history(avatar)
    return {"Guild_applyGuilds": {one["guildInfo"]["id"]: one["time"] for one in log if one["state"] == START and one["type"] == ASKED},
            "Guild_guildOperateLogs": {one["id"]: {**one, "guildInfo": dict(one["guildInfo"])} for one in log}}


def ask(clan, avatar, about):
    """He asks to join. about: what everybody can know about the clan. Returns why not, or None."""
    me, log, now = str(avatar["roleid"]), history(avatar), time.time()
    if me in applied(clan):
        return "he has asked already"
    if any(one["guildInfo"]["id"] == clan["id"] and one["detailState"] == REFUSED and now - one["answered"] < AGAIN for one in log):
        return "it has just refused him"
    if len(applied(clan)) >= MOST:
        return "too many have asked"
    clan["applied"] = {**applied(clan), me: {"time": now, "name": avatar.get("name", "")}}
    log = avatar.setdefault("clanLog", log)
    # hadReadRedDot before state: the client gets the fields in this order, and looks for the red dot when the state changes
    log.append({"id": max((one["id"] for one in log), default=0) + 1, "time": now, "type": ASKED, "hadReadRedDot": False, "state": START, "detailState": START,
                "clientMark": 0, "answered": 0.0,
                "guildInfo": {"id": clan["id"], **{name: about[name] for name in ("uid", "name", "brief", "avatarCnt", "level", "seasonLevel", "hangarLevel")}}})
    del log[:-KEPT]


def answer(clan, avatar, taken):
    """What a clan says to somebody who has asked."""
    clan.get("applied", {}).pop(str(avatar["roleid"]), None)
    for one in avatar.get("clanLog", ()):
        if one["state"] == START and one["guildInfo"]["id"] == clan["id"]:
            one.update(hadReadRedDot=False, state=SUCCESS if taken else FAILURE, detailState=TAKEN if taken else REFUSED, answered=time.time())


def called(clan):
    """Who is invited: {roleid: since when}."""
    now = time.time()
    return {roleid: since for roleid, since in clan.get("called", {}).items() if now - since < INVITED}


def call(clan, whom):
    """Invites players, [roleid]. Those who are in a clan are left out, and those who have just been invited. Returns the code for the client and who it is."""
    if len(clan["members"]) >= hangar.room(clan):
        return FULL, []
    now, since = time.time(), called(clan)
    free = [one for one in whom if one in gate.DB.avatars() and not any(one in other["members"] for other in clans().values())]
    good = [one for one in free if now - since.get(one, 0) >= PAUSE]
    if free and not good:
        return WAIT, []
    if good:
        clan["called"] = {**since, **dict.fromkeys(good, now)}
    return SENT, good


def done(avatar):
    """He is in a clan: nobody else has to answer him."""
    for clan in clans().values():
        clan.get("called", {}).pop(str(avatar.get("roleid")), None)
        clan.get("applied", {}).pop(str(avatar.get("roleid")), None)
    if "clanLog" in avatar:
        avatar["clanLog"] = [one for one in avatar["clanLog"] if one["state"] != START]


def may(clan, roleid):
    return hangar.may(clan, roleid, hangar.APPLY)
