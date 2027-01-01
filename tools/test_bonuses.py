"""The bonus of the Download center, the ranks of the Black Market and the levels of M.I.N.D. (server/bonuses.py, mind.py). python -I tools/test_bonuses.py. Needs your own
runtime/tables, see simfight.py."""
import json
import os
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
import bonuses  # noqa: E402
import characters  # noqa: E402
import gate  # noqa: E402
import mind  # noqa: E402

GLIMMER, COINS, LUMIA = "2000001", "2500025", "2200001"


class Bonuses(unittest.TestCase):
    def setUp(self):
        self.s = s = simfight.session()
        s.set_attr, s.set_props, s.entity_call = Mock(), Mock(), Mock()
        s.rewards.props({"Backpack_weaponData": {}, "Role_roleData": {}})
        s.avatar["items"] = {}

    def items(self, item):
        return self.s.avatar["items"].get(item, 0)

    def again(self):
        """The player comes back with what was saved."""
        self.s.avatar = json.loads(json.dumps(self.s.avatar))
        return self.s.bonuses.props()

    def test_download_once(self):
        s = self.s
        self.assertIs(s.bonuses.props()[bonuses.TAKEN], False)
        s.cs_Space__TakeDownloadReward(None)
        s.set_props.assert_any_call(s.avatar_id, {bonuses.TAKEN: True})
        self.assertEqual(self.items(LUMIA), 30)
        self.assertIs(self.again()[bonuses.TAKEN], True)
        s.cs_Space__TakeDownloadReward(None)
        self.assertEqual(self.items(LUMIA), 30)

    def test_a_new_character_has_rank_1(self):
        s = self.s
        self.assertEqual(s.bonuses.props()[bonuses.AFFECTION], {"level": 1, "exp": 0, "levelReward": {}})
        s.cs_BlackMarketer__ReceiveAffectionLevelRewardList(None, [1, 2, 3])
        s.set_attr.assert_any_call(s.avatar_id, [bonuses.AFFECTION, "levelReward", 1], True)
        had = self.items(COINS)
        self.assertGreater(had, 0)
        self.assertEqual(self.again()[bonuses.AFFECTION]["levelReward"], {1: True})
        s.cs_BlackMarketer__ReceiveAffectionLevelRewardList(None, [1, 2, 3])
        self.assertEqual(self.items(COINS), had)

    def test_an_imported_character(self):
        s = self.s
        s.avatar["kept"] = {bonuses.AFFECTION: characters.pack({"level": 12, "exp": 340, "levelReward": {1: True, 2: True, 3: True, 4: False}, "more": 5})}
        s.cs_BlackMarketer__ReceiveAffectionLevelRewardList(None, [1, 3])
        self.assertEqual(self.items(COINS), 0)
        s.cs_BlackMarketer__ReceiveAffectionLevelRewardList(None, [3, 4, 12, 13])
        self.assertEqual(self.items(GLIMMER), 15000)
        self.assertEqual(self.again()[bonuses.AFFECTION], {"level": 12, "exp": 340, "levelReward": dict.fromkeys((1, 2, 3, 4, 12), True), "more": 5})

    def test_nonsense(self):
        s = self.s
        for levels in (None, 1, "1", [], ["1"], [0, -1, 99], [[1]]):
            s.cs_BlackMarketer__ReceiveAffectionLevelRewardList(None, levels)
        s.cs_BlackMarketer__ReceiveAffectionLevelRewardList(None)
        self.assertFalse(s.avatar["items"])
        s.set_props.assert_not_called()

    # ---- M.I.N.D. ----
    def bits(self, name):
        return [call.args[2] for call in self.s.entity_call.call_args_list if call.args[:2] == ("Narrative.BitsetAutoSyncFunc", name)]

    def test_mind_level_1(self):
        s = self.s
        self.assertEqual(s.bonuses.props()["Narrative_level"], 1)
        s.cs_Narrative__ReceiveNarrativeLevelReward(None, [1, 2])
        self.assertEqual(self.items("5000004"), 3)
        self.assertEqual(self.bits("levelRewardRecord"), [1])
        self.again()
        s.cs_Narrative__ReceiveNarrativeLevelReward(None, [1])
        for levels in (None, 1, ["1"], [0, -1, 99], [[1]]):
            s.cs_Narrative__ReceiveNarrativeLevelReward(None, levels)
        self.assertEqual(self.items("5000004"), 3)

    def test_mind_xp(self):
        s, table = self.s, {"30001": {"giveExp": 500, "unlockCond": 1}, "30002": {"giveExp": 500, "unlockCond": 1}, "50101": {"giveExp": 10, "unlockCond": 2},
                            "10001": {"unlockCond": 3}}
        real, open_ = gate.game_table, {1}
        s.conditions.unlocked = lambda number: number in open_
        with patch.object(gate, "game_table", lambda name: table if name == "NarrativeKeywordData" else real(name)):
            s.bonuses.mind.check()
            s.set_props.assert_called_with(s.avatar_id, {"Narrative_level": 2, "Narrative_exp": 0, "Narrative_totalExp": 1000})
            open_.add(2)
            s.bonuses.mind.check()
            s.set_props.assert_called_with(s.avatar_id, {"Narrative_level": 2, "Narrative_exp": 10, "Narrative_totalExp": 1010})
            self.assertEqual(self.bits("unlockKeywords"), [30001, 30002, 50101])
            s.cs_Narrative__ReceiveNarrativeLevelReward(None, [1, 2])
            # he comes back: the client hears of everything again, and nothing is lost if a condition is not met any more
            s.entity_call.reset_mock()
            s.bonuses.mind, s.conditions.unlocked = mind.Mind(s), lambda number: False
            self.assertEqual(self.again()["Narrative_totalExp"], 1010)
            s.bonuses.mind.check()
            self.assertEqual(self.bits("unlockKeywords"), [30001, 30002, 50101])
            self.assertEqual(self.bits("levelRewardRecord"), [1, 2])



@unittest.skipUnless(bonuses.combat.table("BlackMarketerBountyGoodsData") and bonuses.combat.table("AffectionLevelData"), "Prepare the tables of the Black Market")
class Orders(unittest.TestCase):
    """The bounties of the Black Market, as in a recording of 1 January 2027."""
    def setUp(self):
        self.s = s = simfight.session()
        s.set_attr, s.set_props, s.entity_call, s.empty_map, s.list_append, s.list_pop = (Mock() for _ in range(6))
        s.rewards.props({"Backpack_weaponData": {}, "Role_roleData": {}})
        s.avatar["items"] = {"2500007": 15, "4500042": 8}
        s.avatar["kept"] = {bonuses.AFFECTION: characters.pack({"level": 4, "exp": 17, "levelReward": {}})}
        s.bonuses.orders()["goods"].update({"4": 1001, "3": 2005, "2": 3101})
        self.hand_in = lambda *args: s.cs_BlackMarketer__ReqSubmitBountyGoods(None, *args)

    def rank(self):
        return [self.s.bonuses.affection()[key] for key in ("level", "exp")]

    def test_things_and_rank(self):
        s = self.s
        self.hand_in(4, 1001, {2500007: 10})
        self.assertEqual((s.avatar["items"]["2500007"], s.avatar["items"][COINS], self.rank()), (5, 2000, [4, 23]))
        self.hand_in(4, 1001, {2500007: 10})  # once a week
        self.hand_in(3, 2006, {4510001: 25})  # not the one of this week
        self.assertEqual(s.avatar["items"][COINS], 2000)
        self.hand_in(3, 2005, {4500042: 8})
        self.assertEqual((s.avatar["items"][COINS], self.rank()), (5000, [5, 4]))
        s.avatar = json.loads(json.dumps(s.avatar))
        props = s.bonuses.props()
        self.assertEqual(props[bonuses.ORDERS][3]["goodsID"], 2005)
        self.assertEqual(props[bonuses.AFFECTION]["level"], 5)

    def test_not_enough(self):
        self.s.avatar["items"]["2500007"] = 9
        for things in ({2500007: 10}, None, [1], {"weaponUid": []}):
            self.hand_in(4, 1001, things)
            self.hand_in(2, 3101, things)
        self.assertEqual((self.items(), self.rank(), self.s.bonuses.orders()["done"]), (0, [4, 17], {}))

    def items(self):
        return self.s.avatar["items"].get(COINS, 0)

    def test_a_weapon(self):
        s, weapons = self.s, bonuses.combat.table("WeaponData")
        perks = bonuses.combat.table("PerkItemData")
        good, poor = (next(perk for perk, row in perks.items() if row.get("rarity") == rarity) for rarity in (5, 4))
        gun = next(gun for gun in weapons if gun.startswith("aw") and weapons[gun].get("itemID") and bonuses.weaponry.quality({"weaponID": gun}) == "5")
        s.weapons, uids = {}, ["poor", "good"]
        s.avatar["weapons"] = {}
        for uid, perk in zip(uids, (poor, good)):
            s.weapons[uid] = s.avatar["weapons"][uid] = {**gate.weapon_record(uid, gun, 0), "perkList": [perk], "isFocus": 0}
            s.rewards.bags.setdefault("bagWeapon", {})[uid] = 1
        self.hand_in(2, 3101, {"weaponUid": uids[0]})
        s.weapons[uids[1]]["isFocus"] = 1
        self.hand_in(2, 3101, {"weaponUid": uids[1]})
        self.assertEqual(self.items(), 0)
        s.weapons[uids[1]]["isFocus"] = 0
        self.hand_in(2, 3101, {"weaponUid": uids[1]})
        self.assertEqual((self.items(), uids[1] in s.avatar["weapons"], uids[0] in s.avatar["weapons"]), (7200, False, True))
        self.assertEqual(s.bonuses.orders()["done"]["2"][0], weapons[gun]["itemID"])

    def test_an_artifact(self):
        s, row = self.s, {"goodsType": bonuses.ARTIFACT, "param1": 5, "param2": 206}
        s.avatar["artifacts"] = {"a": {"id": 1, "randAttr": {"206": 44}, "fixAttr": {"101": 30}}}
        with patch.object(bonuses.rewards, "item_of", return_value=7), patch.object(bonuses.rewards, "entry", return_value={"quality": 5}):
            self.assertEqual(s.bonuses.fits(row, "a"), (bonuses.rewards.ARTIFACT, 7))
            self.assertIsNone(s.bonuses.fits({**row, "param2": 207}, "a"))
            self.assertIsNone(s.bonuses.fits({**row, "param1": 4}, "a"))
            s.avatar["artifactTags"] = {"a": 1}
            self.assertIsNone(s.bonuses.fits(row, "a"))

    def test_another_week(self):
        s = self.s
        self.hand_in(4, 1001, {2500007: 10})
        s.cs_BlackMarketer__ReqGetBountyGoods(None)
        name, slots, start = s.entity_call.call_args[0]
        self.assertEqual((name, slots[4], len(slots)), ("BlackMarketer.RspGetBountyGoods", {"slot": 4, "goodsID": 1001}, 6))
        self.assertTrue(0 <= bonuses.time.time() - start < 7 * 86400)
        s.empty_map.assert_not_called()
        with patch("bounties.week", return_value=-1):
            s.cs_BlackMarketer__ReqGetBountyGoods(None)
            self.assertEqual(s.bonuses.orders()["done"], {})
        s.empty_map.assert_called_once_with(s.avatar_id, bonuses.ORDERS)

    def test_brought_over(self):
        """What he has done this week is done here as well, and the other bounties are new."""
        import bounties
        import character
        now = int(bonuses.time.time())
        order = {"slot": 4, "submitItemID": 0, "goodsID": 1001, "submitTime": now}
        brought = character.orders({bonuses.ORDERS: {4: order, 3: {**order, "slot": 3, "submitTime": now - 8 * 86400}}})
        self.assertEqual((brought["week"], list(brought["done"])), (bounties.week(), ["4"]))
        self.s.avatar["orders"] = brought
        self.assertEqual(self.s.bonuses.props()[bonuses.ORDERS], {4: order})
        self.assertEqual(len(self.s.bonuses.orders()["goods"]), 6)
        self.hand_in(4, 1001, {2500007: 10})
        self.assertEqual(self.items(), 0)
        self.assertEqual(character.orders({})["done"], {})

    def test_quests_of_the_characters(self):
        s = self.s
        s.avatar["kept"].update({bonuses.WAITING: [260103], bonuses.CLAIMED: [260101]})
        for _ in range(2):
            s.cs_MasterS4__GetAllRoleQuestReward(None)
        self.assertEqual((s.avatar["items"]["2500015"], s.avatar["kept"][bonuses.CLAIMED], s.avatar["kept"][bonuses.WAITING]), (10, [260101, 260103], []))

if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
