"""The store of the Ghost menu (Store, docs/store.md): bundles, cosmetics, the pages that were sold for money, silver, and the Black Market.

The client has all of its goods, but this server's tables do not: when the client's half of the mods starts (client/mods.py, wares) it writes
down what there is, and WARES is that list. As long as the switch "free" of the mod menu is on, which it is from the start, nothing costs
anything: the client shows the prices as zero, and here nobody pays. Nothing is ever sold for money: the client asks this server instead of a
payment service, and with the switch off these goods are simply not for sale.

Property names and what the calls mean are read from the client's scripts; there is no recording of a purchase here. Ours is that a page with
rewards for many days or levels gives all of them at once."""
import collections
import functools
import json
import os
import random
import time

import characters
import combat
import gate
import relics
import rewards
import shops

WARES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "runtime", "sdcard", "lightkeeper_store.json")
WRONG, LACK_MONEY, BUY_LIMIT, NO_ITEMS, OFF_SALE = 6, 4, 7, 9, 8  # UConst.ShopCenterErrorEnum
SILVER, COIN = 2100001, 2500025  # and the coins of the Black Market
ROUNDS = 3  # of the Bright Dust Store, one for each week
DAY = 86400
WEEKS = {7: "newbie", 14: "newbie2", 15: "newbie3"}  # Peacemaker's Gifts: how the properties of each one begin
# The pages where every purchase counts towards presents: what was bought, what he has got, and where the presents say that they come from
TRACKS = {"JourneyGiftPackage": ("journeyBuyNum", "receivedJourneyReward", "JourneyGiftReward"),
          "NewbieGiftPackage": ("newbieGiftBuyNum", "receivedNewbieGiftReward", "NewbieGiftReward")}
PASS, FUND, HERO = "MonthlyPass", "GrowthFund", "HeroBlessing"
HERO_LEVELS, HERO_GOODS = 20, 16
CARD = 18  # Fortuna Crystals for a character that he has already (draws.again)


@functools.lru_cache(1)
def read(changed):
    with open(WARES, encoding="utf-8") as f:
        return json.load(f)


def wares():
    """What there is, as the client has written it down; {} before that."""
    try:
        return read(os.path.getmtime(WARES))
    except (OSError, ValueError):
        return {}


def free():
    import mods
    return bool(mods.STATE["free"])


def most(item):
    """How many of something he can take at a time when it costs nothing. Weapons, artifacts and the like are records of their own."""
    return 9999 if rewards.items().get(item, (None, None, 0))[1] in rewards.BAGS else 99


def pick(rows):
    """One of these rows, by their weight."""
    return random.choices(rows, [row["weight"] for row in rows])[0]


class Store:
    """That of a session's player. Saved in avatar["store"]: how often he has bought something and when (bought), the packs of silver that he has
    had (silver), his presents (JourneyGiftPackage ...: n, got), when his Blessing ends (until), his hero (hero) and the shelves of the
    Black Market (market)."""
    def __init__(self, session):
        self.session = session
        self.shelves = False  # the client has those of the Black Market
        self.at = 0.0

    @property
    def state(self):
        return self.session.avatar.setdefault("store", {})

    def tell(self, **props):
        self.session.set_props(self.session.avatar_id, props)

    # ---- the login ----
    def bought(self):
        """What counts towards a limit now: {property: {goods: times}}."""
        counts, goods = {name: {} for number, name in shops.RECORDS.items() if number != shops.PASS}, wares().get("goods", {})
        for key, (times, when, refresh) in self.state.get("bought", {}).items():
            refresh = goods.get(key, {}).get("refresh", refresh)
            if shops.RECORDS.get(refresh) in counts and when == shops.period(refresh):
                counts[shops.RECORDS[refresh]][int(key)] = times
        return counts

    def props(self):
        state, bought = self.state, self.bought()
        found = {"ShopCenter_" + name: counts for name, counts in bought.items()}
        found["ShopCenter_dustShopRound"] = shops.period(shops.WEEK) % ROUNDS + 1
        for goods, name in WEEKS.items():
            found[f"ShopCenter_{name}Stage"] = 7 if goods in bought["lifeRecord"] else 0
        for page, (number, got, _) in TRACKS.items():
            track = state.get(page, {})
            found.update({"ShopCenter_" + number: track.get("n", 0), "ShopCenter_" + got: list(track.get("got", []))})
        found["Recharge_specials"] = dict.fromkeys(state.get("silver", []), 1)
        if state.get("fund"):
            found["TeamLevel_advFund"] = 1
        return {**found, **self.blessing(), **self.hero(), **self.market()}

    def arrive(self):
        """The client keeps in a set of bits which of the seven days it has had; after the login it is empty."""
        if self.session.beginner:
            return
        for goods, name in WEEKS.items():
            if goods in self.bought()["lifeRecord"]:
                self.had_week(name)
        self.fill()

    def had_week(self, name):
        for day in range(1, 8):
            self.session.entity_call("ShopCenter.BitsetAutoSyncFunc", name + "RewardRecord", day, True, eid=self.session.avatar_id)

    def tick(self, now):
        """The first time, the client writes down its goods only after the login."""
        if self.shelves or now < self.at or not self.session.settled or self.session.beginner:
            return
        self.at = now + 2.0
        if shelves := self.market():
            self.tell(**shelves)

    def changed(self):
        """The switch of the mod menu."""
        self.session.shops.open()
        self.fill()

    def fill(self):
        """As long as everything is free, the charms for the draws do not run out."""
        if free():
            self.session.draws.fill()

    # ---- buying ----
    def role(self, item, number):
        """The card of a character. Everybody has all of them: what the draws give for another one."""
        found = collections.Counter()
        for _ in range(number):
            found.update(self.session.draws.again(item, CARD))
        return found

    def holds(self, key, row, times):
        """What he gets: ({item: how many}, [rewards])."""
        stock, items, more = wares(), collections.Counter(), []
        if days := stock.get("days", {}).get(key):  # seven days
            for day in days:
                items.update(day)
        elif row["page"] == PASS:  # thirty days, and what there is at once
            extra = stock.get("extra", [])
            for item in row["items"]:
                items.update((rewards.entry("ItemData", item).get("clsParam") or {}).get("firstGiveItems", {}))
            for _ in range(30):
                items.update(stock.get("daily", {}))
                items.update(pick(extra)["extraItems"] if extra else {})
            items[str(SILVER)] += items.pop("2100099", 0)  # silver that was paid for, which the client counts apart
        elif row["page"] == FUND:
            more = stock.get("fund", [])
        elif row["page"] == HERO:
            items.update(self.hero_items())
        else:
            items.update(row["items"])
        found = collections.Counter()
        for item, number in items.items():
            item, number = int(item), number * times
            if self.session.draws.role(item):
                found.update(self.role(item, number))
            elif rewards.fits(item):
                found[item] += number
            else:
                self.session.log(f"store: no place for item {item}")
        return found, more

    def pays(self, row, times, first):
        """What the client takes for it, when it is not free: one of two prices, in things that he can have in the game."""
        price = (row.get("prices") or [None, None])[0 if first else 1]
        if row.get("charge") or not price:
            return False
        (item, number), = price.items()
        return self.session.rewards.pay(int(item), number * times)

    def buy(self, goods, times=1, first=True):
        """first: with the first of its prices."""
        session, key, row = self.session, str(goods), wares().get("goods", {}).get(str(goods))
        name, wrong, found, more = None, None, {}, []
        if not row or not isinstance(times, int) or times < 1:
            wrong = WRONG
        else:
            name = shops.RECORDS.get(row.get("refresh")) if row.get("refresh") != shops.PASS else None
            total = self.bought().get(name, {}).get(int(goods), 0) + times
            if 0 < (row.get("limit") or 0) < total:
                wrong = BUY_LIMIT
            else:
                found, more = self.holds(key, row, times)
                if not found and not more:
                    wrong = NO_ITEMS
                elif not free() and not self.pays(row, times, first):
                    wrong = OFF_SALE if row.get("charge") else LACK_MONEY
        session.log(f"store: {times} x {goods}" + (f" refused ({wrong})" if wrong else ""))
        if not wrong and name:
            self.state.setdefault("bought", {})[key] = [total, shops.period(row["refresh"]), row["refresh"]]
            session.set_attr(session.avatar_id, ["ShopCenter_" + name, int(goods)], total)
        session.entity_call("ShopCenter.BuyResult", goods, times, not wrong, wrong or 0, eid=session.avatar_id)
        if wrong:
            return
        self.after(int(goods), row)
        gate.DB.save()
        session.rewards.give(*more, ShopCenter={(item, None): number for item, number in found.items()})

    def after(self, goods, row):
        """What the page shows from now on."""
        state, page = self.state, row["page"]
        if goods in WEEKS:
            self.tell(**{f"ShopCenter_{WEEKS[goods]}Stage": 7})
            self.had_week(WEEKS[goods])
        elif page in TRACKS:
            track = state.setdefault(page, {"n": 0, "got": []})
            track["n"] += 1
            self.tell(**{"ShopCenter_" + TRACKS[page][0]: track["n"]})
        elif page == PASS:
            state["until"] = max(int(time.time()), state.get("until", 0)) + 30 * DAY
            self.tell(**self.blessing())
        elif page == FUND:
            state["fund"] = True
            self.tell(TeamLevel_advFund=1)
        elif page == HERO:
            state["hero"]["bought"] = True
            self.tell(**self.hero())

    def charge(self, key, goods):
        """What the client would sell for money (Recharge.CheckRechargeValid). goods: what it belongs to; 0: a pack of silver."""
        there = wares()
        if goods and there.get("goods", {}).get(str(goods), {}).get("charge") == key:
            return self.buy(goods)
        pack = there.get("silver", {}).get(key)
        if not pack or not free():
            return self.session.log(f"store: {key} is not for sale")
        number, extra, special = pack
        had = self.state.setdefault("silver", [])
        if key not in had:  # the first one has more
            had.append(key)
            extra = special
            self.session.set_attr(self.session.avatar_id, ["Recharge_specials", key], 1)
        self.session.rewards.give(Recharge={(SILVER, None): number + extra})

    def present(self, page, numbers):
        """The presents for so many purchases."""
        track, there, found = self.state.setdefault(page, {"n": 0, "got": []}), wares().get(page, {}), collections.Counter()
        _, got, source = TRACKS[page]
        for number in numbers if isinstance(numbers, (list, tuple)) else [numbers]:
            if str(number) in there and number <= track["n"] and number not in track["got"]:
                track["got"].append(number)
                found.update(dict([there[str(number)]]))
        if found:
            gate.DB.save()
            self.tell(**{"ShopCenter_" + got: list(track["got"])})
            self.session.rewards.give(**{source: {(int(item), None): number for item, number in found.items()}})

    # ---- pages of their own ----
    def blessing(self):
        until = self.state.get("until", 0)
        return {"Blessing_isBlessing": True, "Blessing_blessingEndTime": until} if until > time.time() else {}

    def hero(self):
        """Hero Blessing: one mythic character, twenty levels with fragments of his."""
        hero = self.state.setdefault("hero", {"role": "", "bought": False})
        return {"HeroBlessing_seasonID": gate.SEASON, "HeroBlessing_heroID": hero["role"], "HeroBlessing_bought": hero["bought"],
                "HeroBlessing_level": HERO_LEVELS if hero["bought"] else 0, "HeroBlessing_freeReward": [], "HeroBlessing_paidReward": []}

    def hero_items(self):
        role, found = self.state.setdefault("hero", {"role": "", "bought": False})["role"], collections.Counter()
        crystal = relics.crystal(role) if role else None
        for row in wares().get("hero", []) if crystal else ():
            found[str(crystal)] += row.get("FreeFragmentNum", 0) + row.get("PaidFragmentNum", 0)
            if card := row.get("PaidHeroBody") and combat.table("RoleData").get(role, {}).get("roleItem"):
                found[str(card)] += 1
        return found

    def choose(self, role):
        """He takes this character. Another one begins anew."""
        if role not in characters.everybody():
            return
        if role != self.state.setdefault("hero", {"role": "", "bought": False})["role"]:
            self.state["hero"] = {"role": role, "bought": False}
            if self.state.get("bought", {}).pop(str(HERO_GOODS), None):
                self.session.set_attr(self.session.avatar_id, ["ShopCenter_lifeRecord", HERO_GOODS], None)
            gate.DB.save()
        self.tell(**self.hero())

    # ---- the Black Market ----
    def goods_for(self, slot, now=()):
        """Something for a shelf, and not what lies there already."""
        rows = [row for row in wares().get("market", []) if slot in row["slots"] and rewards.fits(row["itemID"])]
        return pick([row for row in rows if row["goodsID"] not in now] or rows)["goodsID"] if rows else None

    def market(self):
        """{property: what lies on the shelves}: new things every week. {} as long as the client has not said what there is."""
        slots = wares().get("shelves", [])
        if not slots:
            return {}
        market, week = self.state.setdefault("market", {}), shops.period(shops.WEEK)
        if market.get("week") != week:
            market.clear()
            market.update(week=week, goods={}, sold=[], n=0, got=[])
        for slot in slots:
            if str(slot) not in market["goods"] and (goods := self.goods_for(slot)):
                market["goods"][str(slot)] = goods
        self.shelves = True
        return {"BlackMarketer_goodsSlotData": {int(slot): {"slot": int(slot), "goodsID": goods, "purchased": int(slot) in market["sold"], "refreshTime": 0,
                                                            "restockedCnt": 0, "discount": 0} for slot, goods in market["goods"].items()},
                "BlackMarketer_purchasedCnt": market["n"], "BlackMarketer_purReceivedRewards": dict.fromkeys(market["got"], True)}

    def purchase(self, slot, goods):
        """He buys what lies on a shelf. While everything is free something new comes at once."""
        self.market()
        market, row = self.state.get("market", {}), next((row for row in wares().get("market", []) if row["goodsID"] == goods), None)
        if not row or market["goods"].get(str(slot)) != goods or slot in market["sold"]:
            return
        if free():
            market["goods"][str(slot)] = self.goods_for(slot, (goods,))
        elif self.session.rewards.pay(COIN, row["price"]):
            self.session.rewards.tell()
            market["sold"].append(slot)
        else:
            return
        market["n"] += 1
        gate.DB.save()
        self.tell(**self.market())
        self.session.rewards.give(BlackMarketer={(row["itemID"], row.get("equipLv")): row["num"]})

    def restock(self, slot):
        """Something new for a shelf that is empty."""
        self.market()
        market = self.state.get("market", {})
        if slot in market.get("sold", ()):
            market["sold"].remove(slot)
            market["goods"][str(slot)] = self.goods_for(slot, (market["goods"][str(slot)],))
            gate.DB.save()
            self.tell(**self.market())

    def market_presents(self, numbers):
        self.market()
        market, there, found = self.state.get("market", {}), wares().get("marketPresents", {}), []
        for number in numbers if isinstance(numbers, (list, tuple)) else [numbers]:
            if str(number) in there and number <= market["n"] and number not in market["got"]:
                market["got"].append(number)
                found.append(there[str(number)])
        if found:
            gate.DB.save()
            self.tell(**self.market())
            self.session.rewards.give(*found)


class Handlers:
    """The client's calls about the store, for GateSession."""
    def cs_ShopCenter__OnBuy(self, eid, goods, times=1, first=True, *rest):
        self.store.buy(goods, times, first)

    def cs_ShopCenter__OnMultiBuy(self, eid, goods, first=True, *rest):
        for one, times in (goods.items() if isinstance(goods, dict) else ()):
            self.store.buy(one, times, first)

    def cs_ShopCenter__ReceiveJourneyGiftReward(self, eid, numbers, *rest):
        self.store.present("JourneyGiftPackage", numbers)

    def cs_ShopCenter__ReceiveNewbieGiftReward(self, eid, numbers, *rest):
        self.store.present("NewbieGiftPackage", numbers)

    def cs_HeroBlessing__ChooseHero(self, eid, role, *rest):
        self.store.choose(role)

    def cs_BlackMarketer__ReqPurchaseGoods(self, eid, slot, goods, *rest):
        self.store.purchase(slot, goods)

    def cs_BlackMarketer__ReqRefreshSlot(self, eid, slot, *rest):
        self.store.restock(slot)

    def cs_BlackMarketer__ReqReceivePurchaseRewards(self, eid, numbers, *rest):
        self.store.market_presents(numbers)
