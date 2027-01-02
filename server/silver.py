"""What the shop sells for Silver costs as many Lumia Leaves, and what it sells for money as many as the Silver that the money would have bought.
OURS: nobody can pay or have any Silver here (docs/shops.md).

The client gets the prices before there is a player (client/silver.py): its shop copies the table when he comes into being."""
import collections
import json
import os

import battlepass
import blessing
import clientcode
import combat
import gate
import hotfix
import rewards
import shops

SILVER, LEAF = "2100001", 2200001
NOT_THESE = "Currency"  # pageID: what turns Silver into other currencies
# what live gave day by day: {product: its table}
DAYS = {7: "NewbieBundleData", 14: "NewbieBundle2Data", 15: "NewbieBundle3Data", 11: "WeekCardRewardData", 7060: "SummerDealsWeekCardRewardData"}
FUND, HERO = 8, 16  # Growth Fund, the paid row of Hero Blessing
TREASURY = {12: 1, 13: 2}  # Season Treasury: {product: part of the season}
# Tree of Light's Blessing (30 days): 300 Silver and 300 Lumia Leaves at once, 90 and the coins every day. Live rolled the coins, 1500 or more
MONTH, MONTH_HOLDS = {5910001, 5910003}, {LEAF: 300 + 300 + 30 * 90, 2500025: 30 * 1500}
PASS = 1400003  # the premium Battle Pass
CLIENT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "client", "silver.json")


def for_client():
    """For hotfix.send. Nothing without runtime/opmap.json, and not while tools/prepare.py reads the tables."""
    table = hotfix.opnames()
    if not table or hotfix.preparing():
        return []
    with open(CLIENT, encoding="utf-8") as f:
        return [clientcode.body(json.load(f)["mod"], table)]


def leaves(key):
    """What a purchase for money costs, or None. key: of RechargeData."""
    return rewards.entry("RechargeData", key).get("America", {}).get("silverWorth") or None


def prices():
    """For hotfix.prices."""
    keys = {row["rechargeID"] for row in combat.table("ShopProductData").values() if row.get("rechargeID") and not row.get("deprecated")}
    return {key: leaves(key) for key in sorted(keys) if leaves(key)}


class Silver:
    """The purchases of a session's player. Saved in avatar["silver"]: {product: [how often, in which day, week...]}."""
    def __init__(self, session):
        self.session = session

    def sells(self, product):
        row = rewards.entry("ShopProductData", product)
        return product != shops.GIFT and row.get("pageID") != NOT_THESE and (SILVER in row.get("price1", {}) or SILVER in row.get("price2", {}))

    def key(self, product):
        """Of RechargeData, if live sold it for money."""
        return combat.table("ShopProductData").get(str(product), {}).get("rechargeID")

    def bought(self):
        """{property: {product: how often}}, of what has a limit and still counts."""
        counts = {name: {} for name in shops.RECORDS.values()}
        for product, (times, when) in self.session.avatar.get("silver", {}).items():
            refresh = rewards.entry("ShopProductData", product).get("refreshType")
            if refresh in shops.RECORDS and when == shops.period(refresh):
                counts[shops.RECORDS[refresh]][int(product)] = times
        return counts

    def props(self):
        """The properties of what he has bought for money, for the login."""
        bought = {product for products in self.bought().values() for product in products}
        found = {"TeamLevel_advFund": True} if FUND in bought else {}
        if HERO in bought:
            found["HeroBlessing_bought"] = True
        if str(gate.SEASON) in combat.table("SeasonTreasuryRewardData"):
            second = self.session.conditions.met(rewards.entry("ShopProductData", 13).get("unlockCond"))
            found.update(SeasonTreasury_seasonID=gate.SEASON, SeasonTreasury_seasonPart=2 if second else 1,
                         SeasonTreasury_advState={part: 1 for product, part in TREASURY.items() if product in bought})
        return found

    def holds(self, product):
        """({item: number}, [reward]) of one purchase. Ours: all at once, also what live gave day by day, week by week or level by level."""
        row = rewards.entry("ShopProductData", product)
        if product == FUND:
            return {}, [level["advReward"] for level in combat.table("GrowthFundData").values()]
        if product in TREASURY:
            levels = combat.table("SeasonTreasuryRewardData").get(str(gate.SEASON), {}).get(str(TREASURY[product]), {})
            return {}, [level["UpgradeReward"] for level in levels.values()]
        if product == HERO:
            fragment, levels = blessing.period() and blessing.fragment(self.session.season.state()), combat.table("HeroBlessingRewardData").values()
            return {fragment: sum(level.get("PaidFragmentNum", 0) for level in levels)} if fragment else {}, []
        items = collections.Counter({int(item): number * row.get("count", 1) for item, number in row.get("items", {}).items()})
        for day in combat.table(DAYS[product]).values() if product in DAYS else ():
            items.update({int(item): number for item, number in day["items"].items()})
        if MONTH & set(items):
            items = collections.Counter({item: number for item, number in items.items() if item not in MONTH}) + collections.Counter(MONTH_HOLDS)
        items.pop(PASS, None)  # see buy
        weeks, reward = row.get("extraParam", {}).get("weeklyReward", (0, None))
        return dict(items), [reward] * weeks

    def wrong(self, product, times, coupon):
        """Why he cannot buy it, whatever he can pay; None if he can."""
        row, owned = rewards.entry("ShopProductData", product), self.session.avatar.get("wardrobe", {})
        (items, more), condition, most = self.holds(product), row.get("unlockCond"), row.get("purchaseLimit", -1)
        # shortcut: no coupons, the whole price would not be what the client has shown; take ShopDiscountData when somebody wants to use them
        if (coupon or row.get("deprecated") or not (items or more) or not all(map(rewards.fits, items))
                or condition and not self.session.conditions.met(condition)):
            return battlepass.OFF_SALE
        before = self.bought().get(shops.RECORDS.get(row.get("refreshType")), {}).get(product, 0)
        if times > row.get("singleBuyLimit", 1) or most != -1 and before + times > most or items and all(str(item) in owned for item in items):
            return battlepass.BUY_LIMIT
        return None

    def buy(self, product, times, first=True, more=None):
        """first: he pays price1, not price2."""
        session, row, got = self.session, rewards.entry("ShopProductData", product), None
        wrong, price = self.wrong(product, times, bool(more)), row.get("price1" if first else "price2")
        if row.get("rechargeID"):
            price = {SILVER: leaves(row["rechargeID"])} if leaves(row["rechargeID"]) else None
        if not wrong and not price:
            wrong = battlepass.OFF_SALE
        if not wrong:
            (currency, number), = price.items()
            items, names = self.holds(product)
            with gate.DB.whole():
                if session.rewards.pay(LEAF if currency == SILVER else int(currency), number * times):
                    if name := shops.RECORDS.get(row.get("refreshType")):
                        total = self.bought()[name].get(product, 0) + times
                        session.avatar.setdefault("silver", {})[str(product)] = [total, shops.period(row["refreshType"])]
                        session.set_attr(session.avatar_id, ["ShopCenter_" + name, product], total)
                    got = session.rewards.give(*names * times, show=False, ShopCenter={(item, None): count * times for item, count in items.items()})
                    if str(PASS) in row["items"] and not session.battlepass.state()["adv"]:
                        session.battlepass.unlock(battlepass.ADV)
                    if row.get("rechargeID"):
                        session.set_props(session.avatar_id, self.props())
                else:
                    wrong = battlepass.LACK_MONEY
        session.entity_call("ShopCenter.BuyResult", product, times, not wrong, wrong or 0, eid=session.avatar_id)
        if got:
            session.entity_call("Item.OnReceiveItems", got, eid=session.avatar_id)
