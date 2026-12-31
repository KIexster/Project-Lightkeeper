"""M.I.N.D.: what the player has read and found, the level that comes from it, and the rewards of the levels (docs/bonuses.md).

The client calls it Narrative. Every entry (NarrativeKeywordData) waits for a condition, and most give XP. The client has the entries, the
levels and the rewards in its own tables; it asks the server for the level and for what is unlocked."""
import gate
import rewards

NEED, LAST = 1000, 30  # NarrativeLevelData: the same for each level
REWARD = "Story_Step_{}"  # NarrativeLevelData.reward


class Mind:
    """That of a session's player."""
    def __init__(self, session):
        self.session, self.told = session, set()  # the entries that the client knows of

    def entries(self):
        """Those that he has unlocked, saved: one that he has stays his."""
        return self.session.avatar.setdefault("mind", [])

    def level(self):
        """(level, XP in it, XP altogether)"""
        table = gate.game_table("NarrativeKeywordData")
        total = sum(table.get(str(entry), {}).get("giveExp", 0) for entry in self.entries())
        level = min(LAST, 1 + total // NEED)
        return level, min(NEED, total - (level - 1) * NEED), total

    def props(self):
        """For the login."""
        return dict(zip(("Narrative_level", "Narrative_exp", "Narrative_totalExp"), self.level()))

    def bit(self, name, number):
        self.session.entity_call("Narrative.BitsetAutoSyncFunc", name, number, True, eid=self.session.avatar_id)

    def check(self):
        """A condition may have been met (Conditions.check). The first time after a login the client hears of everything: sets of bits are
        no properties."""
        session, had, first = self.session, set(self.entries()), not self.told
        now = {int(entry) for entry, data in gate.game_table("NarrativeKeywordData").items() if session.conditions.unlocked(data.get("unlockCond"))}
        for entry in sorted((had | now) - self.told):
            self.bit("unlockKeywords", entry)
        self.told = had | now
        if now - had:
            session.avatar["mind"] = sorted(had | now)
            session.set_props(session.avatar_id, self.props())
        if first:
            for level in range(1, self.level()[0] + 1):
                if session.bonuses.had(REWARD.format(level)):
                    self.bit("levelRewardRecord", level)

    def claim(self, wanted):
        """wanted: the levels whose rewards the player claims, all at once."""
        fine = [level for level in range(1, self.level()[0] + 1) if isinstance(wanted, (list, tuple)) and level in wanted
                and self.session.bonuses.had(REWARD.format(level)) == 0]
        if fine:
            with gate.DB.whole():
                self.session.rewards.give(*(REWARD.format(level) for level in fine))
            for level in fine:
                self.bit("levelRewardRecord", level)
