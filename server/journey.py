"""The Journey Bundle of the shop: bundles for Lumia Leaves that open with the phases of the season, and gifts for having bought so many
(docs/shops.md). The bundles are in ShopProductData; both begin anew with a season."""
import battlepass
import gate
import rewards

PAGE, LEAF = "JourneyGiftPackage", 2200001
# JourneyGiftRewardData: {bundles bought: (item, how many)}. The first one is free
GIFTS = {0: (LEAF, 10), 3: (2100002, 5), 6: (2100002, 5), 9: (2100003, 5), 12: (2100003, 5), 14: (4320003, 40)}


class Journey:
    """That of a session's player."""
    def __init__(self, session):
        self.session = session

    def state(self):
        """bought: the bundles, got: the gifts."""
        state = self.session.avatar.setdefault("journey", {})
        if state.get("season") != gate.SEASON:
            state.clear()
            state.update(season=gate.SEASON, bought=[], got=[])
        return state

    def props(self):
        """For the login."""
        state = self.state()
        return {"ShopCenter_seasonRecord": dict.fromkeys(state["bought"], 1), "ShopCenter_journeyBuyNum": len(state["bought"]),
                "ShopCenter_receivedJourneyReward": list(state["got"])}

    def sells(self, product):
        return rewards.entry("ShopProductData", product).get("pageID") == PAGE

    def wrong(self, product, times):
        """Why he cannot buy it, whatever he owns; None if he can."""
        data = rewards.entry("ShopProductData", product)
        condition = data.get("unlockCond")
        if (data.get("deprecated") or list(data.get("price1", {})) != [str(LEAF)] or data["price1"][str(LEAF)] <= 0 or data.get("price2") or data.get("purchaseLimit") != 1
                or not data.get("items") or not all(rewards.fits(int(item)) for item in data["items"])
                or condition and not self.session.conditions.met(condition)):
            return battlepass.OFF_SALE
        if times != 1 or product in self.state()["bought"]:
            return battlepass.BUY_LIMIT

    def buy(self, product, times):
        session, state, data, got = self.session, self.state(), rewards.entry("ShopProductData", product), None
        wrong = self.wrong(product, times)
        if not wrong:
            with gate.DB.whole():
                if session.rewards.pay(LEAF, data["price1"][str(LEAF)]):
                    state["bought"].append(product)
                    got = session.rewards.give(show=False, ShopCenter={(int(item), None): number * data.get("count", 1) for item, number in data["items"].items()})
                else:
                    wrong = battlepass.LACK_MONEY
        if not wrong:
            session.set_attr(session.avatar_id, ["ShopCenter_seasonRecord", product], 1)
            session.set_props(session.avatar_id, {"ShopCenter_journeyBuyNum": len(state["bought"])})
        session.entity_call("ShopCenter.BuyResult", product, times, not wrong, wrong or 0, eid=session.avatar_id)
        if got:
            session.entity_call("Item.OnReceiveItems", got, eid=session.avatar_id)

    def gift(self, step):
        """The player claims the gift for so many bundles."""
        state = self.state()
        if type(step) is int and step in GIFTS and step <= len(state["bought"]) and step not in state["got"] and rewards.fits(GIFTS[step][0]):
            item, number = GIFTS[step]
            with gate.DB.whole():
                state["got"].append(step)
                self.session.rewards.give(ShopCenter={(item, None): number})
            self.session.list_append(self.session.avatar_id, "ShopCenter_receivedJourneyReward", step)
