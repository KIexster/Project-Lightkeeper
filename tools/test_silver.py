"""Lumia Leaves instead of Silver in the shop (server/silver.py): python -I tools/test_silver.py (needs runtime/tables)"""
import json
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "server")]
sys.path.append(os.path.join(ROOT, "tools"))
import simfight  # noqa: E402  takes a save of its own
import battlepass  # noqa: E402
import combat  # noqa: E402
import rewards  # noqa: E402
import shops  # noqa: E402
import silver  # noqa: E402

LEAF, DUST = "2200001", "2500015"
ROW = {"price1": {"2100001": 300}, "items": {"2500003": 5}, "count": 1, "singleBuyLimit": 99, "pageID": "LimitedTimeDiscount"}
GOODS = {"900001": ROW,
         "900002": {**ROW, "purchaseLimit": 2, "refreshType": shops.WEEK},
         "900003": {**ROW, "price1": {DUST: 1680}, "price2": {"2100001": 420}, "items": {"6200014": 1}, "purchaseLimit": 1, "refreshType": shops.LIFE},
         "900004": {**ROW, "pageID": "Currency"}, "900005": {**ROW, "deprecated": True}, "900006": {**ROW, "price1": {"2100001": 0}}}


class Buying(unittest.TestCase):
    def setUp(self):
        old = rewards.entry
        for where in (rewards, ):
            patcher = patch.object(where, "entry", lambda table, key: GOODS.get(str(key)) or old(table, key) if table == "ShopProductData" else old(table, key))
            patcher.start()
            self.addCleanup(patcher.stop)
        self.s = s = simfight.session()
        s.set_attr, s.set_props, s.entity_call = Mock(), Mock(), Mock()
        s.rewards.props({"Backpack_weaponData": {}, "Role_roleData": {}})
        s.avatar["items"] = {LEAF: 1000, DUST: 2000}

    def buy(self, product, *rest):
        self.s.entity_call.reset_mock()
        self.s.cs_ShopCenter__OnBuy(None, product, *rest)
        return next(call.args[4] for call in self.s.entity_call.call_args_list if call.args[0] == "ShopCenter.BuyResult")

    def have(self, item):
        return self.s.avatar["items"].get(item, 0)

    def test_leaves(self):
        self.assertEqual(self.buy(900001, 2, True, {}), 0)
        self.assertEqual((self.have(LEAF), self.have("2500003")), (400, 10))
        self.assertEqual(self.buy(900001, 2, True, {}), battlepass.LACK_MONEY)
        self.assertEqual((self.have(LEAF), self.have("2500003")), (400, 10))
        self.assertEqual(self.buy(900006, 1, True, {}), 0)
        self.assertEqual(self.have(LEAF), 400)

    def test_refused(self):
        self.assertEqual(self.buy(900005, 1, True, {}), battlepass.OFF_SALE)
        self.assertEqual(self.buy(900004, 1, True, {}), battlepass.OFF_SALE)
        self.assertEqual(self.buy(900001, 1, False, {}), battlepass.OFF_SALE)  # it has no second price
        self.assertEqual(self.buy(900001, 1, True, {"discountItem": 5970301}), battlepass.OFF_SALE)
        self.assertEqual(self.buy(900001, 100, True, {}), battlepass.BUY_LIMIT)
        self.assertEqual(self.have(LEAF), 1000)

    def test_limit_of_a_week(self):
        s = self.s
        self.assertEqual(self.buy(900002, 1, True, {}), 0)
        self.assertEqual(self.buy(900002, 2, True, {}), battlepass.BUY_LIMIT)
        self.assertEqual(self.buy(900002, 1, True, {}), 0)
        s.avatar = json.loads(json.dumps(s.avatar))
        self.assertEqual(s.shops.props()["ShopCenter_weekRecord"], {900002: 2})
        with patch.object(shops, "period", return_value=-1):
            self.assertEqual(s.shops.props()["ShopCenter_weekRecord"], {})

    def test_second_price_and_wardrobe(self):
        self.assertEqual(self.buy(900003, 1, False, {}), 0)
        self.assertEqual((self.have(LEAF), self.have(DUST), "6200014" in self.s.avatar["wardrobe"]), (580, 2000, True))
        self.s.avatar["silver"] = {}  # he has it from somewhere else
        self.assertEqual(self.buy(900003, 1, True, {}), battlepass.BUY_LIMIT)
        del self.s.avatar["wardrobe"]["6200014"]
        self.assertEqual(self.buy(900003, 1, True, {}), 0)
        self.assertEqual((self.have(LEAF), self.have(DUST)), (580, 320))


@unittest.skipUnless(combat.table("RechargeData"), "needs the tables of what is sold for money")
class Money(unittest.TestCase):
    """The offers of the installed tables."""
    def setUp(self):
        self.s = s = simfight.session()
        s.set_attr, s.set_props, s.entity_call = Mock(), Mock(), Mock()
        s.rewards.props({"Backpack_weaponData": {}, "Role_roleData": {}})
        s.avatar["items"] = {LEAF: 5000}

    def pay(self, product, key=None):
        self.s.entity_call.reset_mock()
        self.s.cs_Recharge__CheckRechargeValid(None, key or rewards.entry("ShopProductData", product)["rechargeID"], "lightkeeper", product)
        return next((call.args[4] for call in self.s.entity_call.call_args_list if call.args[0] == "ShopCenter.BuyResult"), None)

    def have(self, item):
        return self.s.avatar["items"].get(item, 0)

    def test_gift_of_seven_days(self):
        self.assertEqual(self.pay(7), 0)
        self.assertEqual((self.have(LEAF), self.have("2100003")), (4940, 3))  # for $0.99, and the charms of three days
        self.assertEqual(self.pay(7), battlepass.BUY_LIMIT)
        self.assertEqual(self.s.shops.props()["ShopCenter_lifeRecord"], {7: 1})

    def test_month_and_fund(self):
        self.assertEqual(self.pay(6), 0)
        self.assertEqual((self.have(LEAF), self.have("2500025")), (5000 - 300 + 600 + 30 * 90, 30 * 1500))
        before = self.have("2100003")
        self.assertEqual(self.pay(8), 0)
        self.assertGreater(self.have("2100003"), before)
        self.assertIs(self.s.shops.props()["TeamLevel_advFund"], True)

    def test_founder(self):
        self.assertFalse(self.s.battlepass.state()["adv"])
        self.assertEqual(self.pay(30), 0)
        self.assertEqual((self.have(LEAF) >= 5000 - 1200 + 3300, self.have("5910003"), self.have("1400003")), (True, 0, 0))
        self.assertEqual(self.s.battlepass.state()["adv"], battlepass.ADV)

    def test_refused(self):
        self.assertIsNone(self.pay(7, "1009"))  # not the key of this offer
        self.assertEqual(self.pay(3210), battlepass.OFF_SALE)
        self.assertEqual(self.pay(16), battlepass.OFF_SALE)  # no hero chosen
        self.s.avatar["items"] = {LEAF: 59}
        self.assertEqual(self.pay(7), battlepass.LACK_MONEY)
        self.assertEqual(self.s.avatar["items"], {LEAF: 59})

    def test_all(self):
        self.s.avatar["items"] = {LEAF: 100000}
        offers = {key: row for key, row in combat.table("ShopProductData").items() if row.get("rechargeID") and not row.get("deprecated")}
        with patch.object(self.s.conditions, "met", return_value=True), patch.object(silver.blessing, "period", return_value=(1, 500)):
            self.s.season.state()["blessingHero"] = "h301"
            self.assertEqual({key: self.pay(int(key)) for key in offers}, dict.fromkeys(offers, 0))
        self.assertLessEqual({row["rechargeID"] for row in offers.values()}, set(silver.prices()))


class Client(unittest.TestCase):
    def test_prices(self):
        table = types.ModuleType("Data.ShopProductData")
        plain = {"price1": {2500015: 5}, "pageID": "RoleDress"}
        table.Data = {1: {"price1": {2500015: 1680}, "price2": {2100001: 420}, "showPrice2": {2100001: 500}, "name": "x"}, 2: plain,
                      3: {"price1": {2100001: 100}, "pageID": "Currency"}}
        first, common, release = table.Data[1], Mock(), Mock()
        names = {"Data": types.SimpleNamespace(ShopProductData=table), "Public": Mock(), "Public.Utils": types.SimpleNamespace(CommonUtil=common),
                 "Universal": Mock(), "Universal.UPublic": types.SimpleNamespace(CAReleaseUtils=release)}
        with open(os.path.join(ROOT, "server", "client", "silver.py"), encoding="utf-8") as f:
            text = f.read()
        with patch.dict(sys.modules, names):
            exec(compile(text, "silver.py", "exec"), {"__name__": "silver"})
        self.assertEqual(table.Data[1], {"price1": {2500015: 1680}, "price2": {2200001: 420}, "showPrice2": {2200001: 500}, "name": "x"})
        self.assertIn(2100001, first["price2"])  # a new row: the old one may not be changed
        self.assertIs(table.Data[2], plain)
        self.assertEqual(table.Data[3]["price1"], {2100001: 100})
        release.AfterHotfix.assert_called_once_with(table)
        common.AfterHotfixData.assert_called_once_with()

    def test_sent(self):
        self.assertEqual(len(silver.for_client()), 1 if silver.hotfix.opnames() else 0)


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
