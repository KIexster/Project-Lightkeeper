"""Rewards that wait behind a button of their own: the bonus of the Download center, the ranks of the Black Market and the levels of
M.I.N.D. (mind.py; docs/bonuses.md).

All can be had once (RewardControlData: refreshType 0), and Rewards counts that. The client has no answer for them besides the property."""
import characters
import gate
import mind
import rewards

DOWNLOAD, TAKEN = "Download_Reward", "downloadMapRewardTaken"
RANK, AFFECTION = "BlackMarketer_likability_{}", "BlackMarketer_affectionData"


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
        """The rank in the Black Market. Nothing here raises it, so it is that of the live game (tools/character.py), or the first one, as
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
        return {TAKEN: bool(self.had(DOWNLOAD)), AFFECTION: self.affection(), **self.mind.props()}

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
