"""What a clan ("Pack") owns and who may do what with it: the levels of its hangar, its materials, the furniture that it has made, and the ranks of
its members. The numbers are the game's own tables (ClanHangarLevelData, ClanMoneyExchangeData, ClanHouseFurniture, GuildPostData, GuildPrivilegeData);
the materials come from the Pack Hunt (hunt.py). The client checks everything itself before it asks, and says why something is not possible, so the
server only says no. The home of the clan, where the furniture stands, is in den.py."""
import drill
import gate

FIRST, LAST = 2, 8  # levels of the hangar. A new clan begins with the second, which opens the Practice Range: ours, as here one can be alone in a clan
LEADER, MEMBER = 1, 99  # GuildPostData
# UConst.GuildPrivilege
NAME, NOTICE, SHARE, POST, KICK, APPLY, INVITE, FUNDS, HANGAR, TRADE, MAKE, PLACE, VISITS = 1, 2, 5, 7, 8, 9, 10, 11, 12, 13, 100, 101, 102
MANY = 100  # pieces of furniture in one order, and units in one exchange. Ours


def table(name):
    return gate.game_table(name)


def level(clan):
    return clan.get("hangar", FIRST)


def row(clan):
    return table("ClanHangarLevelData").get(str(level(clan)), {})


def room(clan):
    """How many members fit in."""
    return row(clan).get("memberLimit", 30)


def many(value, most=MANY):
    return type(value) is int and 0 < value <= most


# ---- ranks ----
def extra(clan):
    """What a rank may do besides what belongs to it: {rank: [privilege]}. The leader changes it; at first it is as in the table."""
    found = {}
    for privilege, about in table("GuildPrivilegeData").items():
        for post in about.get("editPosts", []):
            chosen = clan.get("rights", {}).get(str(post))
            if int(privilege) in chosen if chosen is not None else post in about.get("initExtraPosts", []):
                found.setdefault(post, []).append(int(privilege))
    return {post: sorted(rights) for post, rights in found.items()}


def may(clan, roleid, privilege):
    """Whether a member may do this. The leader may do everything, also without the tables."""
    post = clan["members"].get(roleid, {}).get("post")
    return post is not None and (post == LEADER or post in table("GuildPrivilegeData").get(str(privilege), {}).get("ownerPosts", [])
                                 or privilege in extra(clan).get(post, []))


def height(post):
    """1 is the highest: nobody has power over one who is as high as himself."""
    return table("GuildPostData").get(str(post), {}).get("level", 1 if post == LEADER else 6)


def seats(clan, post):
    """How many can have this rank."""
    if post == MEMBER:
        return room(clan)
    limits = table("GuildPostData").get(str(post), {}).get("levelLimits") or [0]
    return limits[min(level(clan), len(limits)) - 1]


def above(clan, who, whom):
    return who != whom and height(clan["members"][who]["post"]) < height(clan["members"][whom]["post"])


def appoint(clan, who, whom, post):
    """Whether the member has this rank now. If the leader makes somebody else the leader, he is an ordinary member himself: ours."""
    members = clan["members"]
    if who not in members or whom not in members or not may(clan, who, POST) or not above(clan, who, whom) or type(post) is not int:
        return False
    if post == LEADER:
        if members[who]["post"] != LEADER:
            return False
        members[who]["post"] = MEMBER
    elif post != MEMBER and (str(post) not in table("GuildPostData") or height(members[who]["post"]) >= height(post)
                             or sum(one["post"] == post for roleid, one in members.items() if roleid != whom) >= seats(clan, post)):
        return False
    members[whom]["post"] = post
    return True


def grant(clan, who, post, rights):
    """What a rank may do besides. Only what the table lets one choose for it."""
    if not may(clan, who, SHARE) or type(post) is not int or post == LEADER or not isinstance(rights, (list, tuple)):
        return False
    clan.setdefault("rights", {})[str(post)] = sorted(int(privilege) for privilege, about in table("GuildPrivilegeData").items()
                                                      if post in about.get("editPosts", []) and int(privilege) in rights)
    return True


# ---- materials ----
def pay(clan, price):
    """Whether the clan had it all. Then it is gone."""
    bag = clan.setdefault("bag", {})
    if any(bag.get(str(item), 0) < count for item, count in price.items()):
        return False
    for item, count in price.items():
        bag[str(item)] -= count
    return True


def upgrade(clan, who):
    """The next level, for what the table wants: materials, and furniture (prosperity)."""
    now = row(clan)
    if not may(clan, who, HANGAR) or not now.get("upItems") or level(clan) >= LAST or prosperity(clan) < now.get("prosperValueLimit", 0):
        return False
    if not pay(clan, now["upItems"]):
        return False
    drill.settle(clan)
    clan["hangar"] = level(clan) + 1
    return True


def trade(clan, who, given, times, wanted):
    """One material for another: "exchangeUnit" of it for as many of the other as "otherItems" says, some times."""
    offer = table("ClanMoneyExchangeData").get(str(given), {})
    count = offer.get("otherItems", {}).get(str(wanted))
    if not count or not many(times, 10 ** 6) or not may(clan, who, TRADE) or not pay(clan, {given: offer["exchangeUnit"] * times}):
        return False
    clan["bag"][str(wanted)] = clan["bag"].get(str(wanted), 0) + count * times
    return True


# ---- furniture ----
def furniture():
    return table("ClanHouseFurniture")


def pieces(asset):
    """What a thing consists of: a set is several pieces. {piece: how many}."""
    about = furniture().get(str(asset), {})
    if "furnitureSet" not in about:
        return {str(asset): 1} if about else {}
    return {piece: len(spots) for piece, spots in about["furnitureSet"].items()}


def known(clan, asset):
    """Whether the clan's hangar is high enough for a piece of furniture. The table names the level."""
    about = furniture().get(str(asset), {})
    return bool(about.get("defaultUnLock")) or about.get("unlockLevel", LAST + 1) <= level(clan)


def made(clan):
    """{piece: how many the clan has}, with what every clan has from the start."""
    return {**{key: about.get("unLockGiveCount") or 1 for key, about in furniture().items() if about.get("defaultUnLock")}, **clan.get("made", {})}


def fill(clan, who, price):
    """The player has agreed to trade for what is missing. Whether it is all there then; if not, nothing is traded."""
    before = dict(clan.setdefault("bag", {}))
    for item, count in price.items():
        for given, offer in sorted(table("ClanMoneyExchangeData").items(), key=lambda one: one[1].get("showOrder", 0)):
            lacks, each = count - clan["bag"].get(str(item), 0), offer.get("otherItems", {}).get(str(item))
            spare = clan["bag"].get(str(given), 0) - price.get(str(given), 0)
            if lacks > 0 and each and str(given) != str(item) and (times := min(-(-lacks // each), spare // offer["exchangeUnit"])) > 0:
                trade(clan, who, int(given), times, int(item))
    if any(clan["bag"].get(str(item), 0) < count for item, count in price.items()):
        clan["bag"] = before
        return False
    return True


def make(clan, who, wanted, swap=False):
    """Whether all of it was made: {piece: how many}. swap: trade for the materials that are missing."""
    if not isinstance(wanted, dict) or not wanted or not may(clan, who, MAKE):
        return False
    price, have, order = {}, made(clan), {}
    for asset, count in wanted.items():
        if not many(count) or not pieces(asset):
            return False
        for piece, each in pieces(asset).items():
            order[piece] = order.get(piece, 0) + each * count
    for asset, count in order.items():
        about = furniture().get(asset, {})
        if not about.get("costItems") or not known(clan, asset) or have.get(asset, 0) + count > about.get("holdCountLimit", MANY):
            return False
        for item, each in about["costItems"].items():
            price[item] = price.get(item, 0) + each * count
    if swap and not fill(clan, who, price) or not pay(clan, price):
        return False
    for asset, count in order.items():
        clan.setdefault("made", {})[asset] = have.get(asset, 0) + count
    return True


def prosperity(clan):
    """Every piece that the clan has made counts, whether it stands somewhere or not: so says the game's own help (ClanHouse_Prosper.py3)."""
    return sum(furniture().get(asset, {}).get("prosperValue", 0) * count for asset, count in made(clan).items())
