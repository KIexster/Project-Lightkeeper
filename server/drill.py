"""The SPI Drill of a clan (docs/clan.md): it digs SPI coins for each member, whether he plays or not, until his store is full. He fetches them
at the drill in the Wolf Den or on the page of the clan, and buys with them in the shop of the clan (VendorType 303).

ClanHangarLevelData has a speed and a limit for each level of the hangar. The limit is always 72 times the speed: so it is taken as coins in
an hour, and the store is full after three days. On the live game the drill stood still when a clan could not pay the upkeep of its hangar.
There is no upkeep here: ours."""
import time

import gate
import hangar

COIN, SHOP = 2500011, 303
HOUR = 3600


def speed(clan):
    return hangar.row(clan).get("tokenAcquireSpeed", 0)


def most(clan):
    return hangar.row(clan).get("tokenAcquireLimit", 0)


def store(clan, roleid, now=None):
    """The coins that wait for a member. A clock that goes back takes nothing away."""
    now, one = now or time.time(), clan["members"][roleid]
    coins, since = one.get("coins", (0, one["joined"]))
    return min(most(clan), coins + max(0, now - since) * speed(clan) / HOUR)


def settle(clan, now=None):
    """Before the speed changes: what has been dug so far stays as it is."""
    now = now or time.time()
    for roleid, one in clan["members"].items():
        one["coins"] = [store(clan, roleid, now), now]


def fetch(clan, roleid, now=None):
    """The whole coins, which are gone from the store then."""
    now = now or time.time()
    have = store(clan, roleid, now)
    clan["members"][roleid]["coins"] = [have - int(have), now]
    return int(have)


def props(clan, members):
    """members: {roleid: the id of his character}."""
    return {"GuildTokenAcquire_memberTokenAcquires": {eid: int(store(clan, roleid)) for roleid, eid in members.items()},
            "GuildTokenAcquire_curAcquireSpeed": speed(clan), "GuildTokenAcquire_curAcquireLimit": most(clan),
            "GuildTokenAcquire_bestAcquireSpeed": max([one.get("tokenAcquireSpeed", 0) for one in hangar.table("ClanHangarLevelData").values()] or [0])}
