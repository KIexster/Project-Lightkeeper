"""The Journey Bundle of the shop (server/journey.py). python -I tools/test_journey.py. Needs your own runtime/tables, see simfight.py."""
import json
import os
import sys
import unittest
from unittest.mock import Mock

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
import gate  # noqa: E402
import journey  # noqa: E402
import rewards  # noqa: E402

LUMIA = "2200001"


@unittest.skipUnless(rewards.entry("ShopProductData", 331), "Prepare the shop products first")
class Journey(unittest.TestCase):
    def setUp(self):
        self.s = s = simfight.session()
        s.set_attr, s.set_props, s.entity_call, s.list_append = Mock(), Mock(), Mock(), Mock()
        s.rewards.props({"Backpack_weaponData": {}, "Role_roleData": {}})
        s.avatar["items"] = {LUMIA: 5000}

    def answer(self):
        return [call.args[1:] for call in self.s.entity_call.call_args_list if call.args[0] == "ShopCenter.BuyResult"][-1]

    def test_free_gift_once(self):
        s = self.s
        for _ in range(2):
            s.cs_ShopCenter__ReceiveJourneyGiftReward(None, 0)
        self.assertEqual(s.avatar["items"][LUMIA], 5010)
        s.list_append.assert_called_once_with(s.avatar_id, "ShopCenter_receivedJourneyReward", 0)
        s.avatar = json.loads(json.dumps(s.avatar))
        self.assertEqual(s.shops.props()["ShopCenter_receivedJourneyReward"], [0])
        for step in (3, 1, -1, None, "0", True, [0]):
            s.cs_ShopCenter__ReceiveJourneyGiftReward(None, step)
        s.cs_ShopCenter__ReceiveJourneyGiftReward(None)
        self.assertEqual(s.avatar["items"][LUMIA], 5010)

    def test_buy(self):
        s, row = self.s, rewards.entry("ShopProductData", 331)
        s.cs_ShopCenter__OnBuy(None, 331, 1)
        self.assertEqual(self.answer(), (331, 1, True, 0))
        self.assertEqual(s.avatar["items"][LUMIA], 5000 - row["price1"][LUMIA] + row["items"][LUMIA])
        s.set_attr.assert_any_call(s.avatar_id, ["ShopCenter_seasonRecord", 331], 1)
        s.set_props.assert_any_call(s.avatar_id, {"ShopCenter_journeyBuyNum": 1})
        had = dict(s.avatar["items"])
        s.cs_ShopCenter__OnBuy(None, 331, 1)
        self.assertEqual(self.answer(), (331, 1, False, journey.battlepass.BUY_LIMIT))
        s.cs_ShopCenter__OnBuy(None, 332, 1)  # of a later phase
        self.assertEqual(self.answer(), (332, 1, False, journey.battlepass.OFF_SALE))
        s.cs_ShopCenter__OnBuy(None, 330, 1)  # deprecated
        self.assertEqual(self.answer(), (330, 1, False, journey.battlepass.OFF_SALE))
        self.assertEqual(s.avatar["items"], had)

    def test_no_money(self):
        s = self.s
        s.avatar["items"][LUMIA] = 1
        s.cs_ShopCenter__OnBuy(None, 331, 1)
        self.assertEqual(self.answer(), (331, 1, False, journey.battlepass.LACK_MONEY))
        self.assertEqual((s.avatar["items"], s.shops.journey.state()["bought"]), ({LUMIA: 1}, []))

    def test_whole_season(self):
        """Every bundle can be had in the last phase, and all the gifts for them."""
        s = self.s
        s.avatar["items"][LUMIA] = 100000
        s.season.state()["stage"] = 10
        bundles = [int(number) for number, row in gate.game_table("ShopProductData").items() if row.get("pageID") == journey.PAGE and not row.get("deprecated")]
        for number in bundles:
            s.cs_ShopCenter__OnBuy(None, number, 1)
            self.assertEqual(self.answer(), (number, 1, True, 0))
        for step in journey.GIFTS:
            s.cs_ShopCenter__ReceiveJourneyGiftReward(None, step)
        self.assertEqual(s.shops.props()["ShopCenter_receivedJourneyReward"], list(journey.GIFTS))
        self.assertEqual(s.shops.props()["ShopCenter_journeyBuyNum"], len(bundles))
        s.avatar["journey"]["season"] -= 1  # the next season
        self.assertEqual((s.shops.props()["ShopCenter_receivedJourneyReward"], s.shops.props()["ShopCenter_seasonRecord"]), ([], {}))


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
