"""The cards that players give each other after an activity (server/commend.py), without the game: python -I tools/test_commend.py"""
import os
import sys
import types
import unittest

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
import simfight  # noqa: E402

import combat  # noqa: E402
import commend  # noqa: E402

RAID, DATA = 1010101, b"D" * 16


@unittest.skipUnless(combat.table("ResultLikeData") and combat.table("ResultDefaultData"), "needs ResultLikeData and ResultDefaultData (tools/gamedata.py)")
class Commendations(unittest.TestCase):
    def setUp(self):
        commend.GIVEN.clear()
        self.team = [self.player(aid) for aid in "123"]
        self.host, self.b, self.c = self.team
        for one in self.team[1:]:
            one.crew.host = self.host
            self.host.crew.guests.append(one)
        self.host.strikes.done, self.host.strikes.data = True, DATA

    def player(self, aid):
        one = simfight.session()
        one.avatar.update(roleid=aid, name="P" + aid)
        one.avatar_id, one.told, one.counted = aid.encode() * 16, [], []
        one.set_attr = lambda eid, path, value, oper=None: one.told.append((eid, path, value))
        one.triumphs.happened = lambda event, number=1, **facts: one.counted.append((event, number, facts))
        one.strikes.gameplay, one.log = RAID, lambda *args: None
        return one

    def cards(self, one):
        return commend.cards(one, self.team, RAID)

    def give(self, giver, one, card):
        giver.cs_Dungeon__ResultLike(giver.avatar_id, one.avatar_id.decode(), card)

    def test_everybody_gets_one_of_each_type(self):
        for one in self.team:
            self.assertEqual(self.cards(one), sorted(commend.rules(RAID)["likeList"]))

    def test_better_ones_for_what_he_has_done(self):
        row = commend.rules(RAID)
        self.b.strikes.counts[combat.DEALT[0]], self.c.strikes.counts[combat.DEALT[-1]] = 900.0, 100.0
        self.c.strikes.counts[combat.HEALED] = 50.0
        self.assertIn(row["damageResult"][0], self.cards(self.b))
        self.assertIn(row["assistResult"][0], self.cards(self.c))
        self.assertEqual(self.cards(self.host), sorted(row["likeList"]))
        self.assertEqual([len({card // 1000 for card in self.cards(one)}) for one in self.team], [len(self.cards(one)) for one in self.team])

    def test_alone_nothing_is_earned(self):
        self.b.strikes.counts[combat.HEALED] = 50.0
        self.assertEqual(commend.cards(self.b, [self.b], RAID), sorted(commend.rules(RAID)["likeList"]))

    def test_the_cards_of_a_player(self):
        self.b.cs_Dungeon__RequestAvatarLikeCardList(self.b.avatar_id, self.c.avatar_id.decode())
        self.assertEqual(self.b.told, [(self.b.avatar_id, ["Dungeon_avatarLikeDict", self.c.avatar_id.decode()], self.cards(self.c))])

    def test_give_one(self):
        card = self.cards(self.c)[0]
        self.give(self.b, self.c, card)
        self.assertEqual(self.host.told, [(DATA, ["avatarInfo", self.c.avatar_id.decode(), "likeDict", self.b.avatar_id.decode()], card)])
        self.assertEqual(self.c.avatar["likes"], {str(card): 1})
        self.assertEqual(self.c.told, [(self.c.avatar_id, ["Dungeon_likeDict", card], 1)])
        self.assertEqual(self.b.counted, [("CustomEnumTrigger", 1, {"resultLikeOther": 1})])
        self.assertEqual(commend.props(self.c), {"Dungeon_likeDict": {card: 1}})

    def test_one_for_each_and_in_each_activity(self):
        card = self.cards(self.c)[0]
        self.give(self.b, self.c, card)
        self.give(self.b, self.c, card)
        self.give(self.host, self.c, card)
        self.assertEqual(self.c.avatar["likes"], {str(card): 2})
        self.host.strikes.data = b"E" * 16
        self.give(self.b, self.c, card)
        self.assertEqual(self.c.avatar["likes"], {str(card): 3})

    def test_the_host_leaves_the_result_of_a_match(self):
        """The match goes on in the session of another one: no second card (found by codex)."""
        match = types.SimpleNamespace(over=True, data=DATA, session=self.host, depot=None, everybody=lambda: self.team)
        self.host.strikes.ironbar.match, card = match, self.cards(self.c)[0]
        self.give(self.b, self.c, card)
        self.host.crew.pass_on(self.b)
        self.assertIs(self.b.strikes.ironbar.match, match)
        self.give(self.b, self.c, card)
        self.assertEqual((self.c.avatar["likes"], len(self.b.counted)), ({str(card): 1}, 1))
        self.give(self.c, self.b, card)  # the others still can
        self.assertEqual(self.b.avatar["likes"], {str(card): 1})

    def test_old_activities_are_forgotten(self):
        for number in range(commend.KEPT + 5):
            self.host.strikes.data = b"%d" % number
            commend.Round(self.b)
        self.assertEqual((len(commend.GIVEN), b"0" in commend.GIVEN), (commend.KEPT, False))

    def test_what_does_not_count(self):
        card = self.cards(self.c)[0]
        stranger = self.player("9")
        self.give(self.b, self.b, card)
        self.give(self.b, stranger, card)
        self.give(stranger, self.c, card)
        self.give(self.b, self.c, 9999)
        self.host.strikes.done = False  # not before the end
        self.give(self.b, self.c, card)
        self.assertEqual([one.avatar.get("likes") for one in (*self.team, stranger)], [None] * 4)

    def test_a_bot(self):
        bot = types.SimpleNamespace(avatar_id=b"9" * 16, avatar={"name": "Bot"}, strikes=types.SimpleNamespace())
        match = types.SimpleNamespace(over=True, data=DATA, everybody=lambda: [*self.team, bot])
        self.host.strikes.ironbar.match = match
        card = commend.cards(bot, match.everybody(), RAID)[0]
        self.give(self.b, bot, card)
        self.assertEqual((len(self.host.told), bot.avatar), (1, {"name": "Bot"}))


if __name__ == "__main__":
    unittest.main()
