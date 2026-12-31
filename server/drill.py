"""The SPI Drill of a clan (docs/clan.md): it digs SPI coins for each member, whether he plays or not, until his store is full. He fetches them
at the drill in the Wolf Den or on the page of the clan, and buys with them in the shop of the clan (VendorType 303).

ClanHangarLevelData has a speed and a limit for each level of the hangar: so many coins come with every full hour of the clock, to which the
page of the drill counts down ("+32 in 49:19"), and the limit is 72 times that, three days. On the live game the drill stood still when a clan could not pay the upkeep of its hangar.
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
    """The coins that wait for a member. (A clock that goes back takes nothing away.)"""
    now, one = (time.time() if now is None else now), clan["members"][roleid]
    coins, since = one.get("coins", (0, one["joined"]))
    return min(most(clan), coins + max(0, now // HOUR - since // HOUR) * speed(clan))


def checkpoint(one, coins, now):
    """Never count the same hour twice if the clock goes back, even before the first collection."""
    since = one.get("coins", (0, one["joined"]))[1]
    one["coins"] = [coins, max(now, since)]


def settle(clan, now=None):
    """Before the speed changes: what has been dug so far stays as it is."""
    now = time.time() if now is None else now
    for roleid, one in clan["members"].items():
        checkpoint(one, store(clan, roleid, now), now)


def fetch(clan, roleid, now=None):
    """All of them. The store is empty then."""
    now = time.time() if now is None else now
    have = int(store(clan, roleid, now))
    checkpoint(clan["members"][roleid], 0, now)
    return have


def props(clan, members):
    """members: {roleid: the id of his character}."""
    return {"GuildTokenAcquire_memberTokenAcquires": {eid: int(store(clan, roleid)) for roleid, eid in members.items()},
            "GuildTokenAcquire_curAcquireSpeed": speed(clan), "GuildTokenAcquire_curAcquireLimit": most(clan),
            "GuildTokenAcquire_bestAcquireSpeed": max([one.get("tokenAcquireSpeed", 0) for one in hangar.table("ClanHangarLevelData").values()] or [0])}
