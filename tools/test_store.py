"""The store (server/store.py) without the game: python -I tools/test_store.py [folder with the tables]

What the store has is written down by the client (runtime/sdcard/lightkeeper_store.json); here is a small list of our own in the same form."""
import collections
import json
import os
import sys
import tempfile
import time

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
from simfight import check, done, gate, session

import battlepass
import characters
import draws
import mods
import relics
import rewards
import shops
import store


def same(name, got, want):
    if got != want:
        print(f"  {name}: {got!r}, not {want!r}")
    check(name, got == want, True)


LEAF, SILVER, CHARM, DUST = 2200001, store.SILVER, 2100003, 2500015
CLOTHES = next(number for number, (cls, *_) in rewards.items().items() if cls == "dressRole")
CARD = next(number for number, data in ((int(n), d) for n, d in gate.game_table("ItemData").items())
            if (data.get("clsParam") or {}).get("roleID") in characters.everybody() and rewards.items()[number][0] == "roleItem")
WARES = {
    "goods": {"1": {"page": "SuitBundle", "items": {str(CLOTHES): 1}, "limit": 1, "refresh": 4, "charge": None, "prices": [{str(SILVER): 1100}, None]},
              "2": {"page": "LimitedTimeDiscount", "items": {str(CHARM): 2}, "limit": 3, "refresh": 1, "charge": None, "prices": [{str(DUST): 10}, {str(SILVER): 5}]},
              "3": {"page": "LimitedTimeDiscount", "items": {str(CARD): 2}, "limit": None, "refresh": None, "charge": None, "prices": [{str(LEAF): 30}, None]},
              "4": {"page": "JourneyGiftPackage", "items": {str(LEAF): 5}, "limit": 1, "refresh": 4, "charge": None, "prices": [{str(LEAF): 448}, None]},
              "5": {"page": "Other", "items": {"999999999": 1}, "limit": None, "refresh": None, "charge": None, "prices": [{str(LEAF): 1}, None]},
              "6": {"page": "MonthlyPass", "items": {"5910001": 1}, "limit": None, "refresh": None, "charge": "1009", "prices": [None, None]},
              "7": {"page": "SevenDaysGift", "items": {}, "limit": 1, "refresh": 4, "charge": "1015", "prices": [None, None]},
              "8": {"page": "GrowthFund", "items": {"5920001": 1}, "limit": 1, "refresh": 4, "charge": "1017", "prices": [None, None]},
              "16": {"page": "HeroBlessing", "items": {}, "limit": 1, "refresh": 4, "charge": "1038", "prices": [None, None]}},
    "silver": {"1001": [60, 5, 60]}, "days": {"7": [{str(CHARM): 1}, {str(CLOTHES): 1}, {str(CHARM): 1}]}, "daily": {str(LEAF): 90},
    "extra": [{"weight": 1, "extraItems": {"2500025": 1500}}], "fund": ["Teamlevel_Normal_40", "Teamlevel_Pay_40"],
    "hero": [{"FreeFragmentNum": 1, "PaidFragmentNum": 3}, {"FreeFragmentNum": 1, "PaidHeroBody": 1}],
    "JourneyGiftPackage": {"0": [LEAF, 10], "2": [CHARM, 5]}, "NewbieGiftPackage": {},
    "market": [{"goodsID": n, "itemID": LEAF + 0, "num": n, "price": 100, "weight": 1, "slots": [10]} for n in (1, 2)], "shelves": [10, 11],
    "marketPresents": {"1": "Teamlevel_Normal_40"}}
store.WARES = os.path.join(tempfile.mkdtemp(), "lightkeeper_store.json")


def player(old=None, free=1):
    mods.STATE["free"] = free
    who = session()
    who.avatar.update(json.loads(json.dumps(old or {"items": {}})))
    who.sent, who.seen, who.gifts = [], {}, collections.Counter()
    who.rewards.bags = collections.defaultdict(dict)

    def set_attr(eid, path, value, oper=None):
        at = who.seen
        for step in path[:-1]:
            at = at.setdefault(step, {})
        if value is None:
            at.pop(path[-1], None)
        else:
            at[path[-1]] = value
    who.set_attr = set_attr
    who.set_props = lambda eid, props: who.seen.update(props)
    who.entity_call = lambda name, *args, **kw: who.sent.append((name, *args))
    give = who.rewards.give

    def counted(*names, **more):
        got = give(*names, **more)
        for things in got.values():
            who.gifts.update({item: number for item, number in things.get(rewards.BAG_OTHER, {}).items()})
        return got
    who.rewards.give = counted
    who.seen.update(who.store.props())
    return who


def result(who):
    return next(args[3:] for args in reversed(who.sent) if args[0] == "ShopCenter.BuyResult")


# ---- before the client has said what there is ----
me = player()
same("no list yet", (store.wares(), "BlackMarketer_goodsSlotData" in me.seen, me.seen["ShopCenter_lifeRecord"]), ({}, False, {}))
me.cs_ShopCenter__OnBuy(b"", 1, 1, True, {})
same("nothing to buy", result(me), (False, store.WRONG))
with open(store.WARES, "w", encoding="utf-8") as f:
    json.dump(WARES, f)

# ---- free ----
me = player()
me.cs_ShopCenter__OnBuy(b"", 1, 1, True, {})
same("clothes for nothing", (result(me), me.gifts[CLOTHES], str(CLOTHES) in me.avatar["wardrobe"]), ((True, 0), 1, True))
same("the page knows it", me.seen["ShopCenter_lifeRecord"], {1: 1})
me.cs_ShopCenter__OnBuy(b"", 1, 1, True, {})
same("only once", (result(me), me.gifts[CLOTHES]), ((False, store.BUY_LIMIT), 1))
me.cs_ShopCenter__OnBuy(b"", 2, 2, True, {})
me.cs_ShopCenter__OnBuy(b"", 2, 2, True, {})
same("three a day", (result(me), me.gifts[CHARM]), ((False, store.BUY_LIMIT), 4))
me.cs_ShopCenter__OnBuy(b"", 3, 1, True, {})
same("the card of a character is worth something else", (me.gifts[CARD], me.gifts[draws.FORTUNA_CRYSTAL]), (0, 2 * store.CARD))
me.cs_ShopCenter__OnBuy(b"", 5, 1, True, {})
same("nothing that the game does not know", result(me), (False, store.NO_ITEMS))
me.cs_ShopCenter__OnBuy(b"", 1, -5, True, {})
same("nor less than one", result(me), (False, store.WRONG))

# ---- presents for purchases ----
before = me.gifts[LEAF]
me.cs_ShopCenter__OnBuy(b"", 4, 1, True, {})
me.cs_ShopCenter__ReceiveJourneyGiftReward(b"", [0, 2])
me.cs_ShopCenter__ReceiveJourneyGiftReward(b"", [0])
same("one purchase", (me.seen["ShopCenter_journeyBuyNum"], me.seen["ShopCenter_receivedJourneyReward"], me.gifts[LEAF] - before), (1, [0], 15))

# ---- what was sold for money ----
me.cs_Recharge__CheckRechargeValid(b"", "1001", "lightkeeper", 0)
me.cs_Recharge__CheckRechargeValid(b"", "1001", "lightkeeper", 0)
same("silver, more the first time", (me.gifts[SILVER], me.avatar["items"][str(SILVER)], me.seen["Recharge_specials"]), (185, 185, {"1001": 1}))
charms, leaves = me.gifts[CHARM], me.gifts[LEAF]
me.cs_Recharge__CheckRechargeValid(b"", "1015", "lightkeeper", 7)
same("seven days at once", (me.gifts[CHARM] - charms, me.gifts[CLOTHES], me.seen["ShopCenter_newbieStage"]), (2, 2, 7))
same("and they are marked", [args[2] for args in me.sent if args[:2] == ("ShopCenter.BitsetAutoSyncFunc", "newbieRewardRecord")], [1, 2, 3, 4, 5, 6, 7])
me.cs_Recharge__CheckRechargeValid(b"", "1009", "lightkeeper", 6)
same("thirty days", (me.gifts[LEAF] - leaves, me.gifts[SILVER], me.gifts[store.COIN], me.seen["Blessing_isBlessing"]), (300 + 2700, 485, 45000, True))
ends = me.seen["Blessing_blessingEndTime"]
me.cs_Recharge__CheckRechargeValid(b"", "1009", "lightkeeper", 6)
same("and thirty more", me.seen["Blessing_blessingEndTime"] - ends, 30 * store.DAY)
me.cs_Recharge__CheckRechargeValid(b"", "1017", "lightkeeper", 8)
same("all levels of the vault", (result(me), me.seen["TeamLevel_advFund"]), ((True, 0), 1))
me.cs_Recharge__CheckRechargeValid(b"", "1038", "lightkeeper", 16)
same("no hero yet", result(me), (False, store.NO_ITEMS))
hero = next(role for role in characters.everybody() if relics.crystal(role) and role != characters.WOLF)
me.cs_HeroBlessing__ChooseHero(b"", hero)
crystals = me.gifts[relics.crystal(hero)]
me.cs_Recharge__CheckRechargeValid(b"", "1038", "lightkeeper", 16)
same("a hero", (result(me), me.seen["HeroBlessing_heroID"], me.seen["HeroBlessing_bought"], me.seen["HeroBlessing_level"]), ((True, 0), hero, True, 20))
check("with what belongs to him", me.gifts[relics.crystal(hero)] - crystals >= 5, True)
other = next(role for role in characters.everybody() if relics.crystal(role) and role not in (characters.WOLF, hero))
me.cs_HeroBlessing__ChooseHero(b"", other)
same("another one begins anew", (me.seen["HeroBlessing_bought"], 16 in me.seen["ShopCenter_lifeRecord"]), (False, False))
state = me.battlepass.state()
key = next((key for key, kind in battlepass.goods().items() if kind == battlepass.ADV), None)
if key:
    me.cs_Recharge__CheckRechargeValid(b"", key, "lightkeeper", 0)
    same("the season pass", state["adv"], battlepass.ADV)

# ---- the Exchange ----
shop, goods = next((row["shop"], int(key)) for key, row in gate.game_table("VendorItem").items()
                   if row["purchaseLimit"] == -1 and rewards.items().get(row["itemId"], (0, 0))[1] in rewards.BAGS)
item = rewards.entry("VendorItem", goods)["itemId"]
me.sent.clear()
me.shops.open()
prices = next(args[1] for args in me.sent if args[0] == "ShopVendor.ReceiveGoodsInfo")
same("no prices", {tuple(row.items()) for row in prices.values()}, {(("currencyNum", 0),)})
me.cs_ShopVendor__OnBuy(b"", shop, goods, 99999)
same("and not too many at once", me.sent[-1 if me.sent[-1][0] == "ShopVendor.BuyResult" else next(i for i, a in enumerate(me.sent) if a[0] == "ShopVendor.BuyResult")][3:5], (9999, True))

# ---- the Black Market ----
shelf = me.seen["BlackMarketer_goodsSlotData"]
same("one shelf has something", (list(shelf), shelf[10]["purchased"]), ([10], False))
first = shelf[10]["goodsID"]
me.cs_BlackMarketer__ReqPurchaseGoods(b"", 10, first)
same("bought, and something else lies there", (me.seen["BlackMarketer_goodsSlotData"][10]["goodsID"], me.seen["BlackMarketer_purchasedCnt"]), (3 - first, 1))
me.cs_BlackMarketer__ReqPurchaseGoods(b"", 10, first)
me.cs_BlackMarketer__ReqPurchaseGoods(b"", 77, first)
same("only what lies there", me.seen["BlackMarketer_purchasedCnt"], 1)
me.cs_BlackMarketer__ReqReceivePurchaseRewards(b"", [1, 3])
same("a present", me.seen["BlackMarketer_purReceivedRewards"], {1: True})

# ---- the draws ----
me.avatar["items"][str(CHARM)] = 3
me.store.fill()
same("the charms do not run out", me.avatar["items"][str(CHARM)], draws.CHARMS)

# ---- an ornament for a weapon ----
look, gun = next((int(key), row["weaponItemID"]) for key, row in gate.game_table("DressData").items() if row.get("weaponItemID"))
uid = me.rewards.add_record(rewards.WEAPON, gun, 10)
me.weapons = {uid: me.avatar["weapons"][uid], "other": dict(me.avatar["weapons"][uid], weaponID="aw13c02")}
me.rewards.bags["bagWeapon"].update(dict.fromkeys(me.weapons, 1))
me.cs_WeaponDye__Dye(b"", uid, look)
same("not without the ornament", me.weapons[uid]["dyeColor"], 0)
me.avatar["wardrobe"][str(look)] = 1
me.cs_WeaponDye__Dye(b"", "other", look)
me.cs_WeaponDye__Dye(b"", uid, look)
same("and only on its weapon", (me.weapons[uid]["dyeColor"], me.weapons["other"]["dyeColor"]), (look, 0))
me.cs_WeaponDye__Dye(b"", uid, 0)
same("off again", me.weapons[uid]["dyeColor"], 0)

# ---- the next login ----
again = player(me.avatar)
names = [name for name in me.seen if name.startswith(("ShopCenter_", "HeroBlessing_", "Blessing_", "BlackMarketer_", "Recharge_", "TeamLevel_advFund"))]
same("all of it is saved", {name: again.seen.get(name) for name in names}, {name: me.seen[name] for name in names})
again.store.arrive()
same("the seven days, too", len([args for args in again.sent if args[0] == "ShopCenter.BitsetAutoSyncFunc"]), 7)
tomorrow, shops.rewards.today = shops.rewards.today, lambda day=shops.rewards.today() + 1: day
same("a new day", (player(me.avatar).seen["ShopCenter_dailyRecord"], player(me.avatar).seen["ShopCenter_lifeRecord"][1]), ({}, 1))
shops.rewards.today = tomorrow

# ---- with the prices of the game ----
poor = player(free=0)
poor.cs_ShopCenter__OnBuy(b"", 1, 1, True, {})
same("no silver, no clothes", (result(poor), poor.gifts[CLOTHES]), ((False, store.LACK_MONEY), 0))
rich = player({"items": {str(SILVER): 1200, str(DUST): 10}}, free=0)
rich.cs_ShopCenter__OnBuy(b"", 1, 1, True, {})
same("it costs what it says", (result(rich), rich.avatar["items"][str(SILVER)]), ((True, 0), 100))
rich.cs_ShopCenter__OnBuy(b"", 2, 1, False, {})
same("or the other price", (result(rich), rich.avatar["items"][str(SILVER)], rich.avatar["items"][str(DUST)]), ((True, 0), 95, 10))
rich.cs_Recharge__CheckRechargeValid(b"", "1001", "lightkeeper", 0)
rich.cs_Recharge__CheckRechargeValid(b"", "1015", "lightkeeper", 7)
same("nothing for money", (rich.gifts[SILVER], result(rich)), (0, (False, store.OFF_SALE)))
rich.sent.clear()
rich.shops.open()
same("the Exchange has its prices", {tuple(row) for args in rich.sent if args[0] == "ShopVendor.ReceiveGoodsInfo" for row in args[1].values()}, {()})
rich.avatar["items"].pop(str(CHARM), None)
rich.store.fill()
same("and charms are for him to find", rich.avatar["items"].get(str(CHARM), 0), 0)
done()
