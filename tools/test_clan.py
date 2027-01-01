"""Clans, the Pack Hunt and the Benediction (server/clan.py, hunt.py, wish.py) with made-up players, without the game and its tables:
python -I tools/test_clan.py"""
import collections
import contextlib
import copy
import json
import os
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import patch

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))

import gate  # first: the others need it
import clan
import den
import drill
import goals
import handbook
import hangar
import hunt
import rewards
import shops
import wish

NAMES = "Night Owls", "Welcome", "Owls", "We fly at night"
CRYSTAL = 432001


class Db:
    def __init__(self):
        self.data, self.saves = {"avatars": {}}, 0

    @contextlib.contextmanager
    def whole(self):
        yield

    def save(self):
        self.saves += 1

    def avatars(self):
        return self.data["avatars"]


class Purse:
    """What of server/rewards.py a clan needs."""
    rank = 1

    def __init__(self, avatar):
        self.avatar, self.given = avatar, collections.Counter()

    def spend(self, price):
        items = self.avatar["items"]
        if any(items.get(str(item), 0) < count for item, count in price.items()):
            return False
        for item, count in price.items():
            items[str(item)] -= count
        return True

    def pay(self, item, count):
        return self.spend({item: count})

    def give(self, *names, show=True, **more):
        self.given.update(names)
        for found in more.values():
            for (item, _), count in found.items():
                self.given[item] += count

    def add(self, cls, bag, item, count, most):
        self.avatar["items"][str(item)] = self.avatar["items"].get(str(item), 0) + count

    def tell(self):
        pass


class Clans(unittest.TestCase):
    def setUp(self):
        self.db, self.proto, self.now = Db(), types.SimpleNamespace(sessions={}), time.time()
        self.week = 3000
        for one in (patch.object(gate, "DB", self.db), patch.object(rewards, "today", lambda: 21000), patch.object(hunt, "week", lambda: self.week),
                    patch.object(goals.combat, "table", lambda name: {}),
                    patch.object(wish.shops, "period", lambda kind: self.week), patch.object(wish, "crystals", lambda: {CRYSTAL: "h101"}),
                    patch.object(rewards, "roll", lambda name, rank: collections.Counter({(1, None): 10})),
                    patch.object(rewards, "items", lambda: {CRYSTAL: ("cls", "bag", 999)}), patch.object(hunt.time, "time", lambda: self.now)):
            one.start()
            self.addCleanup(one.stop)

    def player(self, roleid):
        avatar = {"roleid": roleid, "name": f"P{roleid}", "items": {"2000001": 50000, "2200001": 1000, str(CRYSTAL): 2}, "roles": {"h101": {}}}
        self.db.avatars()[str(roleid)] = avatar
        who = types.SimpleNamespace(avatar=avatar, proto=self.proto, over=False, avatar_id=f"id{roleid}".encode(), last_seen=time.monotonic(), known={},
                                    calls=[], log=lambda *a: None, relics=types.SimpleNamespace(team_level=10), rewards=Purse(avatar))
        who.shops = shops.Shops(who)
        who.entity_call = lambda name, *args, eid=None: who.calls.append((name, *args))
        who.set_props = lambda eid, props: who.known.setdefault(eid, {}).update(copy.deepcopy(props))
        who.list_append = lambda eid, name, value: None

        def set_attr(eid, path, value, oper=0):
            at = who.known[eid]
            for key in path[:-1]:
                at = at[key]
            if value is None:
                at.pop(path[-1], None)
            else:
                at[path[-1]] = value
        who.set_attr = set_attr
        who.area_create = lambda cls, props, eid, player=True: who.known.__setitem__(eid, copy.deepcopy(props))
        who.handbook = types.SimpleNamespace(told={}, check=lambda: None)
        who.clan, who.hunt, who.wish, who.den, who.goals = clan.Clan(who), hunt.Hunt(who), wish.Wish(who), den.Den(who), goals.Goals(who)
        who.crew, who.cordon = types.SimpleNamespace(others=lambda: []), types.SimpleNamespace(cleared=lambda: 0)
        who.spaceno, who.dungeon, who.arrived, who.position, who.there = 100101, None, True, (0.0, 0.0, 0.0), {}
        who.haven = types.SimpleNamespace(used={})

        def enter_space(spaceno, position, yaw, more=None, copy=None):
            who.den.leave()
            who.spaceno, who.position, who.copy, who.there = spaceno, position, copy, {}

        def create_in_space(cls, props, position):
            who.there[eid := f"{cls} {len(who.there)} {roleid} {time.perf_counter_ns()}".encode()] = {**props, "at": position}
            who.known[eid] = dict(props)
            return eid
        who.enter_space, who.create_in_space, who.remove_entity = enter_space, create_in_space, lambda eid: who.there.pop(eid)
        self.proto.sessions[roleid] = who
        return who

    def two(self):
        first, second = self.player(1), self.player(2)
        self.assertTrue(first.clan.create(*NAMES, None))
        self.assertTrue(second.clan.join(first.clan.state()["id"]))
        return first, second

    def test_create(self):
        one = self.player(1)
        self.assertFalse(one.clan.create("", *NAMES[1:], None))
        self.assertFalse(one.clan.create("x" * 15, *NAMES[1:], None))
        self.assertEqual(one.avatar["items"]["2000001"], 50000)  # nothing is paid for nothing
        self.assertTrue(one.clan.create(*NAMES, {"language": [1], "else": [2]}))
        self.assertEqual(one.avatar["items"]["2000001"], 20000)
        self.assertEqual(one.clan.state()["tags"], {"language": [1]})
        self.assertFalse(one.clan.create(*NAMES, None))  # one is enough
        self.assertEqual(one.avatar["items"]["2000001"], 20000)

    def test_poor(self):
        one = self.player(1)
        one.avatar["items"]["2000001"] = 100
        self.assertFalse(one.clan.create(*NAMES, None))
        self.assertFalse(self.db.data.get("clans"))

    def test_members(self):
        first, second = self.two()
        state = first.clan.state()
        self.assertEqual(sorted(state["members"]), ["1", "2"])
        known = first.known[state["id"].encode()]
        self.assertEqual({one["name"] for one in known["members"].values()}, {"P1", "P2"})  # his client has heard of the new one
        self.assertEqual(known["avatarCnt"], 2)
        self.assertEqual(first.known[first.avatar_id]["Chat_guildChannelId"], second.clan.channel())
        first.clan.leave()  # the other one leads it now
        self.assertEqual(first.known[first.avatar_id]["Chat_guildChannelId"], "")
        self.assertTrue(second.clan.leads())
        self.assertIsNone(first.clan.state())
        second.clan.leave()
        self.assertEqual(clan.clans(), {})

    def test_full(self):
        first = self.two()[0]
        state = first.clan.state()
        for number in range(100, 100 + hangar.room(state) - 2):
            state["members"][str(number)] = {"name": "x", "level": 1, "post": clan.MEMBER, "joined": self.now}
        self.assertFalse(self.player(3).clan.join(state["id"]))
        self.assertFalse(self.player(4).clan.join("nothing"))

    def test_only_the_leader_changes_it(self):
        first, second = self.two()
        second.clan.change({"motto": "Mine"})
        self.assertEqual(first.clan.state()["motto"], NAMES[3])
        first.clan.change({"motto": "Ours"})
        self.assertEqual(first.clan.state()["motto"], "Ours")

    def test_buy(self):
        """From the page of the hunt and from the shop. He never pays for nothing."""
        one = self.player(1)
        self.assertFalse(one.hunt.sold(139 + 1, 1))  # somebody else's
        self.assertTrue(one.hunt.sold(hunt.PRODUCT, 1))
        self.assertEqual(one.avatar["items"]["2200001"], 1000)  # without a clan
        one.clan.create(*NAMES, None)
        mine = one.hunt.mine()
        mine["action"] = hunt.MOST - 2
        self.assertTrue(one.hunt.sold(hunt.PRODUCT, 3))  # more than there is room for
        self.assertEqual((mine["action"], one.avatar["items"]["2200001"]), (hunt.MOST - 2, 1000))
        self.assertTrue(one.hunt.sold(hunt.PRODUCT, 2))
        self.assertEqual((mine["action"], one.avatar["items"]["2200001"]), (hunt.MOST, 800))
        self.assertEqual(one.calls[-1], ("ShopCenter.BuyResult", hunt.PRODUCT, 2, True, 0))

    def test_shop_handler(self):
        """The call of the shop reaches both: the weekly gift, and the action points."""
        got = []
        who = types.SimpleNamespace(hunt=self.player(1).hunt, shops=types.SimpleNamespace(gift=lambda *what: got.append(what)))
        gate.GateSession.cs_ShopCenter__OnBuy(who, None, hunt.PRODUCT, 1)
        self.assertEqual(got, [])
        gate.GateSession.cs_ShopCenter__OnBuy(who, None, 5, 1)
        self.assertEqual(got, [(5, 1)])

    def test_handbook(self):
        one, other = self.two()
        checked = []
        one.handbook.told = {120135: 0, 120136: 0}
        one.handbook.check = lambda: checked.append(True)
        one.clan.sync()
        self.assertEqual(len(checked), 1)
        self.assertTrue(one.avatar["joinedClan"] and other.avatar["joinedClan"])
        del one.handbook.told[120135]
        one.hunt.explore("1&0")
        one.clan.sync()
        self.assertEqual(len(checked), 1)
        self.now += 60
        hunt.advance(other.clan.state())
        one.clan.sync()
        self.assertEqual(len(checked), 2)
        self.assertFalse(other.hunt.mine()["finished"])
        self.week += 1
        self.assertTrue(one.hunt.mine()["finished"])

    def test_explore(self):
        one = self.player(1)
        one.clan.create(*NAMES, None)
        state, mine = one.clan.state(), one.hunt.mine()
        points = mine["action"]
        one.hunt.explore("5&0")  # nothing is open next to it
        self.assertIsNone(mine["way"])
        one.hunt.explore("1&0")
        self.assertEqual((mine["way"]["cell"], mine["action"]), ("1&0", points - 1))
        one.hunt.explore("0&1")  # one way at a time
        self.assertEqual(mine["way"]["cell"], "1&0")
        self.now += 60
        self.assertTrue(hunt.advance(state))
        self.assertIn("1&0", state["hunt"]["explored"])
        self.assertIsNone(mine["way"])
        self.assertTrue(one.hunt.take())
        self.assertEqual(one.rewards.given[1], 10)
        self.assertFalse(one.hunt.take())  # once
        self.assertEqual(one.rewards.given[1], 10)

    def test_new_week(self):
        one = self.player(1)
        one.clan.create(*NAMES, None)
        one.hunt.mine()["action"] = 0
        self.week += 1
        one.hunt.look()
        self.assertEqual(one.hunt.mine()["action"], hunt.A_WEEK)
        self.assertEqual(list(one.clan.state()["hunt"]["explored"]), [hunt.START])
        one.hunt.mine()["action"] = 0
        one.hunt.look()
        self.assertEqual(one.hunt.mine()["action"], 0)  # once a week

    def test_map(self):
        cells = hunt.areas()
        self.assertEqual(len(cells), 721)
        found = hunt.new_map(7)
        self.assertEqual(found, hunt.new_map(7))  # the same for every clan
        self.assertNotIn(hunt.START, found)
        for ring, gates in ((6, 6), (11, 12)):
            kinds = collections.Counter(hunt.POINTS[found[cell]].kind for cell in cells if hunt.ring(*hunt.place(cell)) == ring)
            self.assertEqual(kinds, {hunt.MOUNTAIN: ring * 6 - gates, hunt.GATE: gates})

    def test_reachable(self):
        for week in range(20):
            board = {"points": hunt.new_map(week), "explored": {hunt.START: None}, "used": {}}
            visit = [hunt.START]
            while visit:
                for cell in hunt.around(visit.pop()):
                    if hunt.state_of(board, cell) == hunt.OPEN:
                        board["explored"][cell] = {}
                        if not hunt.passed(board, cell):
                            board["used"][cell] = {}
                        visit.append(cell)
            self.assertEqual(len(board["explored"]), 721)
            self.assertEqual(len(board["used"]), 23)

    def test_gate(self):
        one, two = self.two()
        clan = one.clan.state()
        board = hunt.look(clan)
        self.assertIsNone(one.hunt.target(6020101))
        cell = next(c for c, n in board["points"].items() if n == 601 and hunt.ring(*hunt.place(c)) == 6)
        beyond = next(c for c in hunt.around(cell) if hunt.ring(*hunt.place(c)) == 7)
        board["explored"][cell] = {"who": 1, "time": self.now}
        self.assertIsNone(one.hunt.target(6020102))
        target = one.hunt.target(6020101)
        self.assertEqual(target, two.hunt.target(6020101))
        self.assertEqual(hunt.state_of(board, beyond), hunt.CLOSED)
        self.assertFalse(hunt.entity(clan)["GuildTreasure_points"][hunt.areas()[cell]]["passed"])
        one.hunt.victory(target)
        two.hunt.victory(target)
        self.assertIsNone(two.hunt.target(6020101))
        self.assertEqual(hunt.state_of(board, beyond), hunt.OPEN)
        self.assertEqual(hunt.done(board)[hunt.FIGHTING], 1)
        self.assertEqual(clan["bag"][str(hunt.ORE)], 100)
        self.assertEqual(one.rewards.given["Guild_Treasure_Reward_07"], 1)
        self.assertFalse(two.rewards.given)
        self.assertEqual(one.hunt.mine()["action"], hunt.A_WEEK)

    def test_boss(self):
        one, two = self.two()
        clan = one.clan.state()
        board = hunt.look(clan)
        for gameplay, point in hunt.FIGHTS.items():
            if point < 700:
                continue
            cell = next(c for c, n in board["points"].items() if n == point)
            board["explored"][cell] = {"who": 1, "time": self.now}
            one.hunt.victory(one.hunt.target(gameplay))
        self.assertEqual(hunt.done(board)[hunt.SLAYING], 5)
        self.assertEqual(clan["bag"][str(hunt.POLYMER)], 500)
        two.hunt.goal(hunt.SLAYING)
        two.hunt.goal(hunt.SLAYING)
        self.assertEqual(two.rewards.given["Guild_Treasure_Target_08"], 1)

    def test_old_wall(self):
        one, two = self.two()
        clan = one.clan.state()
        board = hunt.look(clan)
        board["points"] = {"1&0": 501, **{c: 101 for c in hunt.areas() if hunt.ring(*hunt.place(c)) == 6}}
        board["explored"]["1&0"] = {"who": 1, "time": self.now}
        board["used"]["1&0"] = {"times": {"1": 2}, "time": {"1": self.now}}
        hunt.look(clan)
        self.assertEqual(hunt.left(clan, "1&0"), 3)
        self.assertEqual(hunt.state_of(board, "1&0"), hunt.EXPLORED)
        gate_cell = next(c for c, n in board["points"].items() if n == 601)
        board["explored"][gate_cell] = {"who": 1, "time": self.now}
        target = one.hunt.target(6020101)
        self.week += 1
        one.hunt.victory(target)
        self.assertFalse(one.rewards.given)

    def test_benediction(self):
        first, second = self.two()
        self.assertEqual(first.wish.ask(5), wish.NOT_HIS)
        self.assertEqual(first.wish.ask(CRYSTAL), wish.OK)
        self.assertEqual(first.wish.ask(CRYSTAL), wish.ALREADY_ASKED)
        self.assertEqual(first.wish.give(1, CRYSTAL), wish.HIMSELF)
        self.assertEqual(second.wish.give(1, CRYSTAL), wish.OK)
        self.assertEqual((first.avatar["items"][str(CRYSTAL)], second.avatar["items"][str(CRYSTAL)]), (3, 1))
        self.assertEqual(second.wish.give(1, CRYSTAL), wish.NO_WISH)  # once
        self.assertEqual(second.rewards.given[2500011], 360)


CHAIR, TABLE, SET, DRILL = 10, 11, 99, 30
WOOD, STONE = hunt.WOOD, hunt.STONE
TABLES = {  # made up, in the shape of the game's
    "GuildPostData": {"1": {"level": 1, "levelLimits": [1]}, "2": {"level": 2, "levelLimits": [1]}, "3": {"level": 3, "levelLimits": [1, 1, 2]},
                      "4": {"level": 4, "levelLimits": [0, 0, 1]}, "99": {"level": 6, "levelLimits": [30]}},
    "GuildPrivilegeData": {"8": {"ownerPosts": [1, 2], "editPosts": [3]}, "7": {"ownerPosts": [1, 2, 3]}, "5": {"ownerPosts": [1]}, "12": {"ownerPosts": [1, 2]},
                           "13": {"ownerPosts": [1, 2]}, "100": {"ownerPosts": [1], "editPosts": [2, 3], "initExtraPosts": [2]},
                           "101": {"ownerPosts": [1], "editPosts": [2, 3], "initExtraPosts": [2]}, "2": {"ownerPosts": [1, 2]}},
    "ClanHangarLevelData": {"2": {"memberLimit": 5, "upItems": {str(WOOD): 10}, "prosperValueLimit": 30}, "3": {"memberLimit": 8, "upItems": {}}},
    "ClanMoneyExchangeData": {str(WOOD): {"exchangeUnit": 5, "otherItems": {str(STONE): 4}}},
    "ClanHouseFurniture": {str(CHAIR): {"costItems": {str(WOOD): 20}, "prosperValue": 10, "unlockLevel": 1, "holdCountLimit": 4, "charid": "c"},
                           str(TABLE): {"costItems": {str(WOOD): 50}, "prosperValue": 50, "unlockLevel": 3, "holdCountLimit": 4},
                           str(SET): {"furnitureSet": {str(CHAIR): [{}, {}]}}, str(DRILL): {"defaultUnLock": 1, "unLockGiveCount": 1}},
    "ClanHouseAppearance": {"1": {"type": 5, "defaultActive": 1}, "2": {"type": 5, "unlockLevel": 3}}}


class Owned(Clans):
    """Ranks, the hangar and the home."""
    def setUp(self):
        super().setUp()
        table = gate.game_table
        for one in (patch.object(gate, "game_table", lambda name: TABLES.get(name) or table(name)),):
            one.start()
            self.addCleanup(one.stop)

    def three(self):
        first, second = self.two()
        third = self.player(3)
        self.assertTrue(third.clan.join(first.clan.state()["id"]))
        return first, second, third, first.clan.state()

    def test_ranks(self):
        first, second, third, state = self.three()
        self.assertFalse(second.clan.appoint("id3", 3))  # no right to
        self.assertTrue(first.clan.appoint("id2", 2))
        self.assertFalse(first.clan.appoint("id3", 2))  # there is only one of these
        self.assertFalse(second.clan.appoint("id3", 2))  # nobody gets as high as the one who appoints him
        self.assertFalse(second.clan.appoint("id1", 99))
        self.assertFalse(second.clan.appoint("id3", 1))
        self.assertFalse(first.clan.appoint("id1", 99))  # the last leader stays it
        for wrong in (0, 5, True, None, "2", [1]):
            self.assertFalse(first.clan.appoint("id3", wrong))
        self.assertTrue(second.clan.appoint(["id3", "nobody"], 3))
        self.assertFalse(third.clan.dismiss("id2"))
        self.assertFalse(first.clan.appoint("id3", 4))  # not at this level
        self.assertTrue(first.clan.appoint("id3", 1))
        self.assertEqual([one["post"] for one in state["members"].values()], [99, 2, 1])
        self.assertEqual(second.known[state["id"].encode()]["leaderId"], "id3")

    def test_rights(self):
        first, second, third, state = self.three()
        first.clan.appoint("id2", 2)
        first.clan.appoint("id3", 3)
        self.assertEqual(second.known[state["id"].encode()]["postPrivileges"], {2: {"privileges": [100, 101]}})
        self.assertFalse(second.clan.grant(3, [8]))
        self.assertTrue(first.clan.grant(3, [8, 5, 7, "x", None]))  # only what one can choose
        self.assertEqual(hangar.extra(state)[3], [8])
        self.assertFalse(third.clan.dismiss("id2"))  # he is higher
        self.assertTrue(first.clan.grant(2, []))
        self.assertFalse(hangar.may(state, "2", hangar.MAKE))

    def test_sent_away(self):
        first, second, third, state = self.three()
        self.assertFalse(second.clan.dismiss("id3"))
        self.assertFalse(first.clan.dismiss("id1"))
        third.den.enter()
        third.den.arrive()
        self.assertTrue(first.clan.dismiss("id3"))
        self.assertIsNone(third.clan.state())
        self.assertNotIn("clan", third.avatar)
        self.assertEqual((third.spaceno, third.known[b"id3"]["Guild_id"]), (100101, ""))
        third.clan.sync()
        third.clan.leave()
        self.assertNotIn("id3", first.known[state["id"].encode()]["members"])
        self.assertTrue(third.clan.create("Others", *NAMES[1:], None))  # at once
        self.assertEqual(third.known[third.clan.state()["id"].encode()]["name"], "Others")
        self.proto.sessions.pop(2)  # and somebody who is not playing
        self.assertTrue(first.clan.dismiss(clan.away("2")))
        self.assertNotIn("clan", second.avatar)

    def test_who_follows(self):
        first, second, third, state = self.three()
        first.clan.appoint("id3", 2)
        first.clan.leave()
        self.assertEqual(clan.leader(state), "3")

    def test_materials(self):
        first, second, _, state = self.three()
        state["bag"] = {str(WOOD): 99}
        for wrong in (0, -1, True, 1.5, "1", None):
            self.assertFalse(first.clan.trade(WOOD, wrong, STONE))
        self.assertFalse(second.clan.trade(WOOD, 1, STONE))
        self.assertFalse(first.clan.trade(WOOD, 20, STONE))  # too much
        self.assertFalse(first.clan.trade(STONE, 1, WOOD))
        self.assertTrue(first.clan.trade(WOOD, 3, STONE))
        self.assertEqual(state["bag"], {str(WOOD): 84, str(STONE): 12})

    def test_furniture_and_level(self):
        first, second, _, state = self.three()
        state["bag"] = {str(WOOD): 100}
        self.assertFalse(first.clan.upgrade())  # it needs furniture first
        for wrong in ({}, None, {CHAIR: 0}, {CHAIR: -1}, {CHAIR: True}, {TABLE: 1}, {DRILL: 1}, {12345: 1}, {CHAIR: 5}, {CHAIR: 1, TABLE: 1}):
            self.assertFalse(first.clan.order(wrong), wrong)
        self.assertEqual(state["bag"], {str(WOOD): 100})
        self.assertFalse(second.clan.order({CHAIR: 1}))
        self.assertTrue(first.clan.order({CHAIR: 1, SET: 1}))  # a set costs what is in it
        self.assertEqual((state["made"], state["bag"]), ({str(CHAIR): 3}, {str(WOOD): 40}))
        self.assertFalse(first.clan.order({SET: 1}))  # four at most
        self.assertFalse(second.clan.upgrade())
        self.assertTrue(first.clan.upgrade())
        self.assertFalse(first.clan.upgrade())
        known = second.known[state["id"].encode()]
        self.assertEqual((known["GuildHangar_hangarLevel"], known["prosperValue"], hangar.room(state), state["bag"][str(WOOD)]), (3, 30, 8, 30))
        self.assertTrue(known["GuildHome_furnitureBag"][TABLE]["unlock"])

    def test_swap(self):
        """One material is missing, and the player has agreed to trade for it."""
        first, _, _, state = self.three()
        with patch.dict(TABLES["ClanHouseFurniture"][str(CHAIR)], costItems={str(STONE): 20, str(WOOD): 10}):
            state["bag"] = {str(WOOD): 34}
            self.assertFalse(first.clan.order({CHAIR: 1}))
            self.assertFalse(first.clan.order({CHAIR: 1}, True))  # ten of the wood are needed too
            self.assertEqual(state["bag"], {str(WOOD): 34})
            state["bag"] = {str(WOOD): 35}
            self.assertTrue(first.clan.order({CHAIR: 1}, True))
        self.assertEqual(state["bag"], {str(WOOD): 0, str(STONE): 0})

    def test_drill_clock_rollback(self):
        _, _, _, state = self.three()
        hour = drill.HOUR
        with patch.dict(TABLES["ClanHangarLevelData"]["2"], tokenAcquireSpeed=10, tokenAcquireLimit=720):
            state["members"]["1"]["joined"] = hour
            drill.settle(state, hour / 2)  # before joining
            self.assertEqual(drill.fetch(state, "1", 3 * hour), 20)
            drill.settle(state, 2 * hour)  # upgrade after a rollback
            self.assertEqual(drill.store(state, "1", 3 * hour), 0)
            drill.settle(state, 4 * hour)
            self.assertEqual(drill.fetch(state, "1", 2 * hour), 10)  # collect the saved balance
            self.assertEqual(drill.store(state, "1", 4 * hour), 0)
            self.assertEqual(drill.store(state, "1", 5 * hour), 10)

    def test_drill(self):
        first, second, _, state = self.three()
        table = TABLES["ClanHangarLevelData"]
        with patch.dict(table["2"], tokenAcquireSpeed=10, tokenAcquireLimit=720), patch.dict(table["3"], tokenAcquireSpeed=20, tokenAcquireLimit=1440):
            for one in state["members"].values():
                one["joined"] = 0.0
            hour = drill.HOUR
            self.assertEqual(drill.store(state, "1", hour * 1.55), 10)  # with every full hour
            self.assertEqual(drill.fetch(state, "1", hour * 1.55), 10)
            self.assertEqual(drill.store(state, "1", hour * 1.99), 0)
            self.assertEqual(drill.store(state, "1", hour * 2), 10)
            self.assertEqual(drill.store(state, "1", 0.5), 0)  # a clock that went back
            self.assertEqual(drill.store(state, "2", hour * 1000), 720)
            drill.settle(state, hour * 2)
            state["hangar"] = 3
            self.assertEqual(drill.store(state, "2", hour * 3), 40)  # 20 from before, then twice as fast
            with patch.object(drill.time, "time", lambda: hour * 3):
                self.assertTrue(second.clan.fetch())
                self.assertFalse(second.clan.fetch())
            self.assertEqual(second.rewards.given[drill.COIN], 40)
            self.assertEqual(second.known[state["id"].encode()]["GuildTokenAcquire_memberTokenAcquires"]["id2"], 0)

    def test_building(self):
        first, second, third, state = self.three()
        state["made"] = {str(CHAIR): 2}
        first.clan.appoint("id2", 2)
        for one in (first, second, third):
            one.den.enter()
            one.den.arrive()
        self.assertEqual({one.copy for one in (first, second, third)}, {state["uid"]})
        self.assertFalse(third.den.begin(den.OUTSIDE))
        self.assertFalse(first.den.begin(7))
        self.assertTrue(first.den.begin(den.OUTSIDE))
        self.assertFalse(second.den.begin(den.OUTSIDE))  # one at a time
        self.assertTrue(second.den.begin(den.INSIDE))
        self.assertEqual(first.known[state["id"].encode()]["GuildHome_ugcContents"][0]["editingMemId"], "id1")
        chair = {"AssetID": CHAIR, "translation": [1, 2, 3], "direction": 1.5}
        wrong = {"a": {**chair, "translation": [1, float("nan"), 3]}, "b": {**chair, "AssetID": TABLE}, "c": 5, "d": {**chair, "translation": [1, 2, 1e9]}}
        self.assertFalse(second.den.save(den.OUTSIDE, {"furnitureMap": {}}))
        for nonsense in (None, [], {}, {"furnitureMap": 5}):
            self.assertFalse(first.den.save(den.OUTSIDE, nonsense))
        self.assertTrue(first.den.save(den.OUTSIDE, {"furnitureMap": {**wrong, "e": chair}}))
        self.assertTrue(second.den.save(den.INSIDE, {"furnitureMap": {"f": chair, "g": chair}}))  # there are only two in all
        self.assertEqual([list(there) for there in state["den"]["areas"].values()], [["e"], ["f"]])
        seen = lambda one: sorted(thing["ugcUuid"] for thing in one.there.values() if "ugcUuid" in thing)
        self.assertEqual([seen(one) for one in (first, second, third)], [["f"], ["e"], ["e", "f"]])
        first.den.stop()
        self.assertEqual(seen(first), ["e", "f"])
        self.assertEqual(second.known[state["id"].encode()]["GuildHome_ugcContents"][0]["editingMemId"], "")
        first.den.begin(den.OUTSIDE)
        first.den.save(den.OUTSIDE, {"furnitureMap": {}})
        first.den.out()  # away without a word
        self.assertEqual(seen(third), ["f"])
        self.assertTrue(first.den.building is None and "0" not in state["den"]["builders"])

    def test_visitors(self):
        first, _, _, state = self.three()
        guest = self.player(4)
        self.assertFalse(guest.den.enter())  # he has none
        self.assertFalse(guest.den.enter(state["id"]))
        self.assertEqual(guest.calls[-1], ("GuildHome.RespVisitGuildHome", state["id"], den.UNINVITED))
        first.den.allow(den.FREE)
        self.assertTrue(guest.den.enter(state["id"]))
        seen = lambda: first.clan.entity()["GuildHome_visitingInfos"]
        self.assertEqual(seen(), {})  # still on his way
        guest.den.arrive()
        self.assertEqual(seen(), {"id4": 4})
        self.assertEqual(guest.clan.detail(state["id"])["GuildHome"]["visitingCount"], 1)
        first.den.enter()
        first.den.arrive()
        self.assertEqual(seen(), {"id4": 4})  # members do not count
        guest.den.out()
        self.assertEqual(seen(), {})
        first.den.allow(den.INVITED)
        for whom, days in (({"id4": 4}, 0), ({"id4": 4}, True), ({"id4": 4}, 99), (["id4"], 3), ({"id9": 9}, 3), ({"id2": 2}, 3)):
            self.assertFalse(first.den.invite(whom, days))
        self.assertFalse(guest.den.enter(state["id"]))
        self.assertFalse(guest.den.invite({"id1": 1}, 3))
        self.assertTrue(first.den.invite({"id4": 4}, 3))
        self.assertEqual(first.calls[-1][:2], ("GuildHome.RespInviteAvatarVisit", {"id4": 4}))
        self.assertTrue(guest.den.enter(state["id"]))
        guest.den.arrive()
        self.assertFalse(guest.den.begin(den.OUTSIDE))
        self.assertFalse(guest.den.save(den.OUTSIDE, {"furnitureMap": {}}))

    def test_the_lift(self):
        first, *_ = self.three()
        way, first.den.out = [], lambda: way.append("haven")
        first.den.use(b"lift", den.TO_HAVEN)
        first.den.lift = b"lift"
        first.den.use(b"lift", 169)
        first.den.use(b"other", den.TO_HAVEN)
        self.assertEqual(way, [])
        first.den.use(b"lift", den.TO_HAVEN)
        self.assertEqual(way, ["haven"])

    def test_looks(self):
        first, _, _, state = self.three()
        self.assertFalse(first.den.dress(2))
        state["hangar"] = 3
        self.assertTrue(first.den.dress(2))
        self.assertEqual(den.worn(state), {5: 2})


class Saves(unittest.TestCase):
    def test_an_open_server_takes_its_time(self):
        """All players are in one file: with a save for each reward of each of them the server would do nothing else."""
        with tempfile.TemporaryDirectory() as folder:
            db = gate.GateDb(os.path.join(folder, "db.json"))
            db.calm = True
            with patch.object(gate.time, "monotonic", return_value=100.0):
                with db.whole():
                    db.save()
                db.save()
                self.assertEqual((os.path.exists(db.path), db.due), (False, 101.0))  # once for all of it
                db.write()
                self.assertTrue(os.path.exists(db.path) and db.due is None)
                db.cost = 0.5
                db.save()
                self.assertEqual(db.due, 105.0)
            db.calm = False
            db.data["x"] = 1
            db.save()
            with open(db.path, encoding="utf-8") as f:
                self.assertEqual(json.load(f)["x"], 1)

    def test_a_save_that_fails_comes_again(self):
        db = gate.GateDb(os.devnull + "/none")
        with patch.object(os, "replace", side_effect=PermissionError), patch("builtins.open"), patch.object(gate.time, "sleep"):
            db.save()
            self.assertIsNotNone(db.due)
        with patch("builtins.open", side_effect=OSError(28, "full")), self.assertRaises(OSError):
            db.write()
        self.assertIsNotNone(db.due)
        with patch.object(os, "replace"), patch("builtins.open"):
            db.write()
        self.assertIsNone(db.due)

    def test_the_disk_is_full(self):
        """The good save stays, half a new one does not harm it, and the log does not fill the rest of the disk."""
        with tempfile.TemporaryDirectory() as folder, patch.object(gate, "LOGF") as log:
            db = gate.GateDb(os.path.join(folder, "db.json"))
            db.data["x"] = 1
            db.save()
            db.data["x"], real = 2, open

            def full(path, *args, **more):
                f = real(path, *args, **more)
                f.write('{"avat')
                f.write = lambda text: (_ for _ in ()).throw(OSError(28, "full"))
                return f
            with patch("builtins.open", full):
                for _ in range(20):
                    db.attempt()
            self.assertEqual(log.call_count, 1)
            self.assertEqual(gate.GateDb(db.path).data["x"], 1)
            db.attempt()
            self.assertEqual((gate.GateDb(db.path).data["x"], db.due), (2, None))

    def test_soon(self):
        """What may wait is saved together, and is not lost when something else is saved before."""
        db = gate.GateDb(os.devnull + "/none")
        with patch.object(os, "replace"), patch("builtins.open"):
            db.soon()
            due = db.due
            db.soon()
            self.assertEqual(db.due, due)
            db.save()
        self.assertIsNone(db.due)

    def test_long_message(self):
        """A message that the client's window cannot hold goes in pieces, and nothing of it is lost."""
        pieces = []
        who = types.SimpleNamespace(send_piece=pieces.append)
        for size in (0, 1, gate.MSS * gate.PIECES, gate.MSS * gate.PIECES + 1, 300_000):
            pieces.clear()
            text = os.urandom(size)
            gate.GateSession.send_message(who, text)
            self.assertEqual(b"".join(pieces), text)
            self.assertTrue(pieces and all(len(one) <= gate.MSS * gate.PIECES for one in pieces))


SELF = lambda key, day, week: {"dayCount": day, "loopCount": week, "contiValue": 60, "items": {str(goals.EXP): 60}, "selfItems": {"2500011": 360},
                                "selfMailId": 10502, "title": "77"}
SHARED = lambda which, needed, distinct, target: {"limitSeasonID": which, "needCount": needed, "distinct": distinct, "conditions": [{"id": 1, "p1": target}],
                                                  "items": {str(goals.EXP): 100}, "selfItems": {"2500011": 2000}}
GOALS = {  # made up, in the shape of the game's
    "ClanSelfChallengeData": {"220108": SELF(220108, 1, 7), "220109": SELF(220109, 7, 7), "220304": SELF(220304, 1, 5), "220307": SELF(220307, 3, 5)},
    "ClanChallengeExpData": {"1": {"exp": 120, "items": {str(WOOD): 7, "2000001": 50}, "mailID": 10601}, "2": {"exp": 240, "items": {"2500011": 5}}},
    "ClanLevelData": {"1": {"exp": 100}, "2": {"exp": 200, "items": {str(WOOD): 3}, "selfMailId": 10102}, "3": {"exp": 300, "items": {str(STONE): 4}}},
    "ClanSeasonLevelData": {"1": {"exp": 50}, "2": {"exp": 60, "items": {str(STONE): 1}}},
    "ClanChallengeData": {"1": SHARED(1, 2, 0, 11), "2": SHARED(2, 3, 0, 11), "3": SHARED(2, 2, 1, 12), "4": SHARED(2, 1, 0, 13), "5": SHARED(99, 1, 0, 11)}}
WANTED = {11: {"listenEvent": "GamePlaySucceed", "condition": {"gamePlayDifficulty": 101}, "targetValue": 1},
          12: {"listenEvent": "RSLevelCheckMultiPeriod", "condition": {"level": 6}, "targetValue": 1},
          13: {"listenEvent": "GamePlaySucceed", "condition": {"gamePlayDifficulty": 101}, "targetValue": 3}}


class Applications(Clans):
    """Its leaders choose whether one has to ask (server/applications.py)."""
    def shy(self):
        first, second = self.player(1), self.player(2)
        first.clan.create(*NAMES, None)
        first.clan.change({"defaultPassApply": 0})
        for one in (first, second):
            one.known[one.avatar_id] = {**one.known.get(one.avatar_id, {}), **one.clan.props(one.avatar_id.decode())}
        first.clan.open()
        return first, second, first.clan.state()

    def told(self, who):
        """What his client knows: the clans that he has asked, and what became of it."""
        known = who.known[who.avatar_id]
        return list(known["Guild_applyGuilds"]), [(one["state"], one["detailState"]) for one in known["Guild_guildOperateLogs"].values()]

    def test_accepted(self):
        first, second, state = self.shy()
        self.assertEqual(first.known[state["id"].encode()]["defaultPassApply"], 0)
        self.assertTrue(second.clan.join(state["id"]))
        self.assertIsNone(second.clan.state())
        self.assertEqual(self.told(second), ([state["id"]], [(1, 1)]))
        there = first.known[state["id"].encode()]["applyMembers"]
        self.assertEqual({key: (one["id"], one["name"], one["state"]) for key, one in there.items()}, {"id2": ("id2", "P2", 0)})
        self.assertFalse(second.clan.join(state["id"]))  # not twice
        self.assertTrue(first.clan.reply("id2", True))
        self.assertEqual((second.clan.state(), list(state["members"])), (state, ["1", "2"]))
        self.assertEqual(self.told(second), ([], [(30, 200)]))
        self.assertIn(("Guild.OnJoinGuild", state["id"], False), second.calls)
        self.assertEqual(there, {})
        self.assertFalse(first.clan.reply("id2", True))

    def test_refused(self):
        first, second, state = self.shy()
        second.clan.join(state["id"])
        second.clan.marked(1)  # he has looked at it while he waits
        order, set_attr = [], second.set_attr
        second.set_attr = lambda eid, path, value, oper=0: (order.append(path[-1]), set_attr(eid, path, value))
        first.clan.reply("id2", False)
        self.assertLess(order.index("hadReadRedDot"), order.index("state"))  # or the client shows no red dot
        self.assertIsNone(second.clan.state())
        self.assertEqual(self.told(second), ([], [(20, 102)]))
        self.assertFalse(second.clan.join(state["id"]))  # not at once
        second.clan.marked(1)
        self.assertTrue(second.known[second.avatar_id]["Guild_guildOperateLogs"][1]["hadReadRedDot"])
        self.now += 601
        self.assertTrue(second.clan.join(state["id"]))

    def test_nobody_answers(self):
        first, second, state = self.shy()
        second.clan.join(state["id"])
        self.now += 86401
        second.clan.tick(time.monotonic())
        first.clan.sync()
        self.assertEqual(self.told(second), ([], [(20, 101)]))
        self.assertEqual(first.known[state["id"].encode()]["applyMembers"], {})
        self.assertFalse(first.clan.reply("id2", True))

    def test_away(self):
        """He has gone, and is in when he comes back."""
        first, second, state = self.shy()
        second.clan.join(state["id"])
        second.over = True
        first.clan.sync()
        eid, = first.known[state["id"].encode()]["applyMembers"]
        self.assertEqual(eid, clan.away("2"))
        self.assertTrue(first.clan.reply(eid, True))
        self.assertIs(second.clan.state(), state)
        json.dumps(self.db.data)

    def test_invited(self):
        first, second, state = self.shy()
        answer = lambda: next(call[1:] for call in reversed(first.calls) if call[0] == "Guild.RespInviteAvatarJoinGuild")
        self.assertTrue(first.clan.invite({"id2": 2}))
        self.assertEqual(answer(), (1, {"id2": 2}, state["id"]))
        self.assertFalse(first.clan.invite({"id2": 2}))  # he has just been
        self.assertEqual(answer(), (3, {}, state["id"]))
        self.player(3)
        first.clan.invite({"id3": 3})
        self.assertEqual(set(first.known[first.avatar_id]["Guild_lastInviteMemTimes"]), {"id2", "id3"})
        self.assertTrue(second.clan.invited(state["id"], True))  # though others have to ask
        self.assertIs(second.clan.state(), state)
        self.assertIn(("Guild.OnJoinGuild", state["id"], False), second.calls)
        self.assertEqual(list(state["called"]), ["3"])  # his own is used up
        self.now += 61
        self.assertFalse(first.clan.invite({"id2": 2}))  # he is in one
        self.assertEqual(answer(), (1, {}, state["id"]))
        # The game's table gives members this right (initExtraPosts); the leader can take it away. Made up here, so that it is the same without the tables
        table, right = gate.game_table, {str(hangar.INVITE): {"ownerPosts": [1], "editPosts": [hangar.MEMBER], "initExtraPosts": [hangar.MEMBER]}}
        with patch.object(gate, "game_table", lambda name: right if name == "GuildPrivilegeData" else table(name)):
            self.assertTrue(second.clan.invite({"id3": 3}))
            self.now += 61
            state["rights"] = {str(hangar.MEMBER): []}
            self.assertFalse(second.clan.invite({"id3": 3}))  # no right to
        self.assertEqual(second.calls[-1], ("Guild.RespInviteAvatarJoinGuild", 4, {}, state["id"]))
        json.dumps(self.db.data)

    def test_invitation_refused_or_old(self):
        first, second, state = self.shy()
        first.clan.invite({"id2": 2})
        self.assertTrue(second.clan.invited(state["id"], False))
        self.assertFalse(second.clan.invited(state["id"], False))
        self.now += 61
        first.clan.invite({"id2": 2})
        self.now += 86401
        self.assertTrue(second.clan.invited(state["id"], True))  # too late: he asks
        self.assertIsNone(second.clan.state())
        self.assertEqual(list(state["applied"]), ["2"])
        for whom in (None, [], {}, {"id9": 9}, {1: 2}, {"id2": None}, {"id2": [2]}):
            self.assertFalse(first.clan.invite(whom))
        for which in (None, 5, "x", ["x"]):
            self.assertFalse(second.clan.invited(which, True))

    def test_who_may(self):
        first, second, state = self.shy()
        third = self.player(3)
        first.clan.change({"defaultPassApply": 1})
        third.clan.join(state["id"])
        first.clan.change({"defaultPassApply": 0})
        second.clan.join(state["id"])
        self.assertFalse(third.clan.reply("id2", True))
        third.clan.change({"defaultPassApply": 1})
        self.assertEqual(state["open"], 0)
        second.clan.create("Others", "x", "Oth", "y", None)  # he makes one himself: nobody has to answer him
        self.assertEqual((state["applied"], self.told(second)), ({}, ([], [])))

    def test_there_is_no_room(self):
        first, second, state = self.shy()
        second.clan.join(state["id"])
        with patch.object(clan.hangar, "room", lambda one: 1):
            self.assertFalse(first.clan.reply("id2", True))
        self.assertEqual(self.told(second)[0], [state["id"]])


class Goals(Clans):
    """The page Challenges and the level of the clan."""
    def setUp(self):
        super().setUp()
        self.day = 21000
        for one in (patch.object(goals.combat, "table", lambda name: GOALS.get(name, {})), patch.object(handbook, "wanted", lambda target: WANTED[target]),
                    patch.object(gate, "SEASON", 3), patch.object(rewards, "today", lambda: self.day)):
            one.start()
            self.addCleanup(one.stop)

    def play(self, who, **facts):
        who.goals.happened("GamePlaySucceed", {"gamePlayGroup": 1, "gamePlayDifficulty": 1, **facts})

    def test_own_goals(self):
        first, _ = self.two()
        first.goals.tick()
        first.goals.tick()  # a login counts once a day
        self.assertEqual(first.goals.state(220108)["wait"], 1)
        for _ in range(9):
            self.play(first)
        self.assertEqual((first.goals.state(220109)["all"], first.goals.state(220304)["all"]), (7, 0))
        first.goals.take(220109)
        first.goals.take(220109)  # the same message twice
        self.assertEqual(first.rewards.given[2500011], 7 * 360)
        self.assertEqual(first.known[b"id1"]["GuildChallenge_contributeExp"], 420)
        for wrong in (220304, 5, "x", None, [1]):
            first.goals.take(wrong)
        self.assertEqual(first.rewards.given[2500011], 7 * 360)
        self.day += 1
        first.goals.tick()
        self.assertEqual(first.goals.state(220108)["wait"], 2)

    def test_together(self):
        first, second = self.two()
        stranger = self.player(3)
        first.crew.others = lambda: [stranger]
        self.play(first)
        self.assertEqual(first.goals.state(220304)["all"], 0)
        first.crew.others = lambda: [stranger, second]
        self.play(first)
        self.play(first)
        self.assertEqual(first.goals.state(220304)["all"], 1)  # once a day

    def test_contribution(self):
        first, second = self.two()
        state = first.clan.state()
        first.goals.mine()["exp"] = 130
        first.goals.take_stages()
        first.goals.take_stages()
        self.assertEqual((state["bag"][str(WOOD)], first.rewards.given[2000001], first.rewards.given[2500011]), (7, 50, 0))
        self.assertIn(("GuildChallenge.BitsetAutoSyncFunc", "gainExpStageData", 0, True), first.calls)
        self.assertEqual(second.known[state["id"].encode()]["members"]["id1"]["seasonWeekChallengeExp"], 130)
        self.week += 1
        first.goals.tick()
        self.assertIn(("GuildChallenge.BitsetAutoSyncFunc", "gainExpStageData", 0, False), first.calls)
        self.assertEqual((first.goals.mine()["exp"], goals.contributed("1")), (0, 0))

    def test_the_page_looks_again(self):
        """It looks at the goals before it has the change, so something has to come after it."""
        first, second = self.two()
        first.goals.tick()
        first.clan.sync()
        first.calls.clear()
        first.clan.sync()
        self.assertEqual([one for one in first.calls if "Bitset" in one[0]], [])  # nothing is new
        first.goals.take(220108)
        self.assertEqual(first.known[first.avatar_id]["GuildChallenge_contributeExp"], 60)
        self.assertEqual([one for one in first.calls if "Bitset" in one[0]][-1], ("GuildChallenge.BitsetAutoSyncFunc", "gainExpStageData", 0, False))

    def test_nobody_is_paid_twice(self):
        first, second = self.two()
        second.goals.tick()
        second.goals.take(220108)
        second.clan.leave()
        self.assertEqual(second.goals.did(220109), None)  # without a clan nothing counts
        self.assertTrue(second.clan.create(*NAMES, None))
        second.goals.tick()
        second.goals.take(220108)
        self.assertEqual(second.rewards.given[2500011], 360)

    def test_what_he_has_not_taken_comes_by_mail(self):
        first, second = self.two()
        state = first.clan.state()
        for _ in range(2):
            self.play(first)
        first.goals.take(220109)
        self.play(first)
        first.goals.tick()  # and the login
        had = dict(first.rewards.given)
        self.week += 1
        self.day += 7
        for _ in range(3):
            first.goals.tick()
        self.assertEqual(first.rewards.given, had)
        self.assertEqual({name.split(" ", 2)[2]: (one["template"], one["items"], one["words"]) for name, one in first.avatar["letters"].items() if name.startswith("pack ")}, {
            "220109": (10502, {"2500011": 360}, {"name": "77"}), "220108": (10502, {"2500011": 360}, {"name": "77"}), "stage 1": (10601, {"2000001": 50}, {})})
        self.assertEqual((state["level"], state["exp"], state["bag"][str(WOOD)]), (2, 140, 7 + 3))  # 240 in all, 100 of it for the level
        self.assertEqual((first.goals.mine()["exp"], first.goals.state(220109)["all"], first.goals.state(220108)["wait"]), (0, 0, 1))
        self.assertNotIn("before", first.goals.mine())

    def test_two_weeks_away(self):
        first, _ = self.two()
        first.goals.did(220109)
        weeks = [self.week]
        for _ in range(2):
            self.week += 1
            self.day += 7
            goals.did(first.avatar, 220307)  # a way that ends while he is away
            weeks.append(self.week)
        first.goals.tick()
        self.assertEqual({name for name in first.avatar["letters"] if "stage" not in name and "level" not in name},
                         {f"pack {weeks[0]} 220109", f"pack {weeks[1]} 220307"})

    def test_a_hunt_that_is_called_off(self):
        first, _ = self.two()
        state = first.clan.state()
        first.hunt.look()
        first.hunt.explore("1&0")
        first.hunt.stop()
        self.assertEqual(first.goals.state(220307)["all"], 0)
        first.hunt.explore("1&0")
        self.assertEqual(first.goals.state(220307)["all"], 0)  # not when he sets out
        self.now += 60
        for _ in range(2):
            hunt.advance(state)
        self.assertEqual(first.goals.state(220307)["all"], 1)

    def test_levels(self):
        first, second = self.two()
        state = first.clan.state()
        goals.grow(state, 90)
        self.assertEqual((state.get("level", 1), state["exp"]), (1, 90))
        goals.grow(state, 220)  # over two levels at once, and the last one begins those of the season
        self.assertEqual((state["level"], state["seasonLevel"], state["exp"]), (3, 1, 10))
        self.assertEqual((state["bag"][str(WOOD)], state["bag"][str(STONE)]), (3, 4))
        for who in (first, second):  # the third level names no letter
            self.assertEqual([one["template"] for one in who.avatar["letters"].values()], [10102])
        goals.grow(state, 1000)
        self.assertEqual((state["seasonLevel"], state["bag"][str(STONE)]), (2, 5))
        first.clan.tell_all()
        self.assertEqual((second.known[state["id"].encode()]["level"], second.known[b"id2"]["Guild_level"]), (3, 3))

    def test_season(self):
        first, second = self.two()
        state = first.clan.state()
        self.assertEqual(set(goals.shared()), {2, 3, 4})  # the last season that is there
        for who in (first, second, second):
            self.play(who, gamePlayDifficulty=101)
        done = goals.entity(state)["GuildChallenge_seasonChallenges"]
        self.assertEqual({key: (one["progress"], one["finished"]) for key, one in done.items()}, {2: (3, True), 3: (0, False), 4: (0, False)})
        self.play(second, gamePlayDifficulty=101)  # his third
        self.assertTrue(goals.entity(state)["GuildChallenge_seasonChallenges"][4]["finished"])
        first.cordon.cleared = lambda: 7
        for _ in range(3):
            first.goals.reached()
        self.assertEqual(goals.entity(state)["GuildChallenge_seasonChallenges"][3]["progress"], 1)  # each member once
        for wrong in (2, 2, 3, 1, 5, "2", None, True):
            second.goals.take_shared(wrong)
        self.assertEqual(second.rewards.given[2500011], 2000)
        self.assertEqual(state["exp"] + 100 * (state.get("level", 1) - 1), 200)

if __name__ == "__main__":
    unittest.main()
