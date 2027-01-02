"""Rewards that wait behind a button of their own: the bonus of the Download center, the ranks and the bounties of the Black Market, the quests of the
characters and the levels of M.I.N.D. (mind.py; docs/bonuses.md).

Most can be had once (RewardControlData: refreshType 0), and Rewards counts that. The client has no answer for them besides the property."""
import time

import characters
import combat
import gate
import mind
import rewards
import weaponry

DOWNLOAD, TAKEN = "Download_Reward", "downloadMapRewardTaken"
RANK, AFFECTION = "BlackMarketer_likability_{}", "BlackMarketer_affectionData"
ORDERS, POINTS = "BlackMarketer_bountyGoodsSlotData", 5980110  # the bounties that he has done; the item that raises the rank
THINGS, ARTIFACT, GUN = 1, 2, 3  # BlackMarketerBountyGoodsData.goodsType
WAITING, CLAIMED = "MasterS4_waitRewardQuests", "MasterS4_rewardQuests"


class Bonuses:
    """Those of a session's player."""
    def __init__(self, session):
        self.session, self.mind = session, mind.Mind(session)

    def had(self, reward):
        """How often the player has had a reward that one can have only once. None: this copy of the game does not have it."""
        control, _, refresh = rewards.limit(reward) or (None, 0, None)
        if rewards.COUNTS.get(refresh) != "lifeCounts":
            return None
        return self.session.avatar.get("rewardCounts", {}).get("lifeCounts", {}).get(str(control), (0,))[0]

    def affection(self):
        """The rank in the Black Market: that of the live game (tools/character.py), or the first one, and what he did here since. As
        the client takes it (BlackMarketerComponent.GetRestockNum). levelReward: {rank whose reward he has had, there or here: True}. A
        list would not do: LevelRewardData is a map, and with a list the client shows all of them as not claimed."""
        kept = characters.unpack(self.session.avatar.get("kept", {}).get(AFFECTION)) or {}
        data = {"level": 1, "exp": 0, **kept}
        ranks = range(1, data["level"] + 1)
        before = data.get("levelReward") or ()  # a rank with False in the map is not claimed
        before = [rank for rank in before if not isinstance(before, dict) or before[rank]]
        data["levelReward"] = dict.fromkeys(sorted({*before, *(rank for rank in ranks if self.had(RANK.format(rank)))}), True)
        return data

    def props(self):
        """The properties for the login."""
        return {TAKEN: bool(self.had(DOWNLOAD)), AFFECTION: self.affection(), **self.mind.props(),
                ORDERS: {int(slot): self.handed_in(slot) for slot in self.orders()["done"]}}

    def download(self):
        if self.had(DOWNLOAD) == 0:
            with gate.DB.whole():
                self.session.rewards.give(DOWNLOAD)
                self.session.set_props(self.session.avatar_id, {TAKEN: True})

    def ranks(self, wanted):
        """wanted: the ranks that the player claims, one or all."""
        data = self.affection()
        fine = [rank for rank in range(1, data["level"] + 1) if isinstance(wanted, (list, tuple)) and rank in wanted
                and rank not in data["levelReward"] and self.had(RANK.format(rank)) == 0]
        if fine:
            with gate.DB.whole():
                self.session.rewards.give(*(RANK.format(rank) for rank in fine))
            for rank in fine:  # one at a time: the page listens to changes in the map, not to a new one
                self.session.set_attr(self.session.avatar_id, [AFFECTION, "levelReward", rank], True)

    def learn(self, number):
        """Points for the rank in the Black Market."""
        data, levels = self.affection(), combat.table("AffectionLevelData")
        before = data["level"]
        data["exp"] += number
        while str(data["level"] + 1) in levels and data["exp"] >= levels[str(data["level"])]["exp"]:
            data["exp"] -= levels[str(data["level"])]["exp"]
            data["level"] += 1
        self.session.avatar.setdefault("kept", {})[AFFECTION] = characters.pack(data)
        self.session.set_attr(self.session.avatar_id, [AFFECTION, "exp"], data["exp"])
        if data["level"] > before:
            self.session.set_attr(self.session.avatar_id, [AFFECTION, "level"], data["level"])

    # ---- the bounties of the Black Market: things to hand in, others each week ----
    def orders(self):
        """Those of this week: goods, {slot: its row in BlackMarketerBountyGoodsData}, and done, {slot: [what he gave, when]}."""
        from bounties import week
        state = self.session.avatar.get("orders", {})
        if state.get("week") != week():
            state = self.session.avatar["orders"] = {"week": week(), "goods": {}, "done": {}}
        slots = {}
        for row in combat.table("BlackMarketerBountyGoodsData").values():
            slots.setdefault(str(row["slot"]), []).append(row)
        if missing := slots.keys() - state["goods"].keys():  # a character that comes over brings only those that he has done
            state["goods"].update({slot: rewards.weighted(slots[slot])["goodsID"] for slot in missing})
            gate.DB.save()
        return state

    def handed_in(self, slot):
        state = self.orders()
        item, when = state["done"][slot]
        return {"slot": int(slot), "submitItemID": item, "goodsID": state["goods"][slot], "submitTime": when}

    def tell_orders(self):
        before = self.session.avatar.get("orders", {})
        state = self.orders()
        if before.get("done") and not state["done"]:
            self.session.empty_map(self.session.avatar_id, ORDERS)
        self.session.entity_call("BlackMarketer.RspGetBountyGoods", {int(slot): {"slot": int(slot), "goodsID": goods} for slot, goods in state["goods"].items()},
                                 (state["week"] * 7 + 4) * 86400 + 4 * 3600, eid=self.session.avatar_id)

    def fits(self, row, uid):
        """The bag of a weapon or an artifact, and its number, if it is what the bounty asks for and may be used up (BlackMarketBountyTask)."""
        session, quality = self.session, row["param1"]
        if row["goodsType"] == GUN and session.weaponry.mine(uid) and session.weaponry.free(uid):
            weapon, perks = session.weapons[uid], combat.table("PerkItemData")
            if weaponry.quality(weapon) == str(quality) and any(perks.get(perk, {}).get("rarity") == row["param2"] for perk in weapon.get("perkList", ())):
                return rewards.WEAPON, rewards.item_of("weapons", weapon)
        if row["goodsType"] == ARTIFACT and uid in session.artifacts.owned and not session.artifacts.kept(uid):
            artifact = session.artifacts.owned[uid]
            item = rewards.item_of("artifacts", artifact)
            if rewards.entry("ItemData", item).get("quality") == quality and str(row["param2"]) in {*map(str, artifact.get("randAttr", ())), *map(str, artifact.get("fixAttr", ()))}:
                return rewards.ARTIFACT, item
        return None

    def hand_in(self, slot, goods, things):
        session, state = self.session, self.orders()
        slot, row = str(slot), combat.table("BlackMarketerBountyGoodsData").get(str(goods))
        if not row or state["goods"].get(slot) != goods or slot in state["done"] or not isinstance(things, dict):
            return
        with gate.DB.whole():
            item = 0
            if row["goodsType"] == THINGS:
                if not session.rewards.spend({row["param1"]: row["param2"]}):
                    return
            else:
                uid = things.get("weaponUid" if row["goodsType"] == GUN else "artifactUid")
                found = isinstance(uid, str) and self.fits(row, uid)
                if not found:
                    return
                bag, item = found
                session.rewards.lose(bag, uid)
            state["done"][slot] = [item, int(time.time())]
            session.set_attr(session.avatar_id, [ORDERS, int(slot)], self.handed_in(slot))
            session.rewards.give(row["rewardID"], BlackMarketer={(POINTS, None): row["affection"]})
            gate.DB.save()

    def quests(self):
        """What the quests of the characters have for him. Nothing here counts for them: they are those that waited in the live game."""
        kept = self.session.avatar.get("kept", {})
        waiting = characters.unpack(kept.get(WAITING)) or []
        if waiting:
            prizes = [combat.table("TargetListenData").get(str(quest), {}).get("targetReward") for quest in waiting]
            with gate.DB.whole():
                kept[CLAIMED], kept[WAITING] = characters.pack([*(characters.unpack(kept.get(CLAIMED)) or []), *waiting]), characters.pack([])
                for quest in waiting:
                    self.session.list_append(self.session.avatar_id, CLAIMED, quest)
                    self.session.list_pop(self.session.avatar_id, WAITING, 0)
                self.session.rewards.give(*filter(None, prizes))
                gate.DB.save()
