"""What the shop sells for Silver costs as many Lumia Leaves. OURS: live sold Silver for money, and nobody can have any here (docs/shops.md).

The client gets the prices before there is a player (client/silver.py): its shop copies the table when he comes into being."""
import json
import os

import battlepass
import clientcode
import gate
import hotfix
import rewards
import shops

SILVER, LEAF = "2100001", 2200001
NOT_THESE = "Currency"  # pageID: what turns Silver into other currencies
CLIENT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "client", "silver.json")


def for_client():
    """For hotfix.send. Nothing without runtime/opmap.json, and not while tools/prepare.py reads the tables."""
    table = hotfix.opnames()
    if not table or hotfix.preparing():
        return []
    with open(CLIENT, encoding="utf-8") as f:
        return [clientcode.body(json.load(f)["mod"], table)]


class Silver:
    """The purchases of a session's player. Saved in avatar["silver"]: {product: [how often, in which day, week...]}."""
    def __init__(self, session):
        self.session = session

    def sells(self, product):
        row = rewards.entry("ShopProductData", product)
        return product != shops.GIFT and row.get("pageID") != NOT_THESE and (SILVER in row.get("price1", {}) or SILVER in row.get("price2", {}))

    def bought(self):
        """{property: {product: how often}}, of what has a limit and still counts."""
        counts = {name: {} for name in shops.RECORDS.values()}
        for product, (times, when) in self.session.avatar.get("silver", {}).items():
            refresh = rewards.entry("ShopProductData", product).get("refreshType")
            if refresh in shops.RECORDS and when == shops.period(refresh):
                counts[shops.RECORDS[refresh]][int(product)] = times
        return counts

    def wrong(self, product, times, coupon):
        """Why he cannot buy it, whatever he can pay; None if he can."""
        row, owned = rewards.entry("ShopProductData", product), self.session.avatar.get("wardrobe", {})
        items, condition, most = [int(item) for item in row.get("items", {})], row.get("unlockCond"), row.get("purchaseLimit", -1)
        # shortcut: no coupons, the whole price would not be what the client has shown; take ShopDiscountData when somebody wants to use them
        if coupon or row.get("deprecated") or not items or not all(map(rewards.fits, items)) or condition and not self.session.conditions.met(condition):
            return battlepass.OFF_SALE
        before = self.bought().get(shops.RECORDS.get(row.get("refreshType")), {}).get(product, 0)
        if times > row.get("singleBuyLimit", 1) or most != -1 and before + times > most or all(str(item) in owned for item in items):
            return battlepass.BUY_LIMIT
        return None

    def buy(self, product, times, first=True, more=None):
        """first: he pays price1, not price2."""
        session, row, got = self.session, rewards.entry("ShopProductData", product), None
        wrong, price = self.wrong(product, times, bool(more)), row.get("price1" if first else "price2")
        if not wrong and not price:
            wrong = battlepass.OFF_SALE
        if not wrong:
            (currency, number), = price.items()
            with gate.DB.whole():
                if session.rewards.pay(LEAF if currency == SILVER else int(currency), number * times):
                    if name := shops.RECORDS.get(row.get("refreshType")):
                        total = self.bought()[name].get(product, 0) + times
                        session.avatar.setdefault("silver", {})[str(product)] = [total, shops.period(row["refreshType"])]
                        session.set_attr(session.avatar_id, ["ShopCenter_" + name, product], total)
                    got = session.rewards.give(show=False, ShopCenter={(int(item), None): count * row.get("count", 1) * times for item, count in row["items"].items()})
                else:
                    wrong = battlepass.LACK_MONEY
        session.entity_call("ShopCenter.BuyResult", product, times, not wrong, wrong or 0, eid=session.avatar_id)
        if got:
            session.entity_call("Item.OnReceiveItems", got, eid=session.avatar_id)
