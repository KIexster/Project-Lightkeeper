"""The goals of a clan (docs/clan.md): the page Challenges, the level of the clan, and what both of them give.

Each member has seven small goals a week (ClanSelfChallengeData): how often one counts on a day and in a week. Each time gives him SPI coins, experience for
the clan and as much for his own contribution, once he has taken it. The contribution of a week opens four rewards (ClanChallengeExpData), a part for him and
a part for the clan. Experience raises the level of the clan (ClanLevelData), which gives materials for the Hangar. After the last level come those of the
season (ClanSeasonLevelData).

The goals of the season (ClanChallengeData) are for all members together. Their conditions are those of the quests, see handbook.wanted.
Ours, as nothing says how it was on the live game: the levels of the season begin when the last of the others is reached, and what is left of the
experience after a new level is kept."""

import combat
import gate
import handbook
import hunt
import mail
import nine
import rewards

EXP = 2300001  # UConst.VirtualItemID.GUILD_EXP
VISIT, SHOP, LOGIN, RANGE, PLAY, TOGETHER, HUNT = 220101, 220104, 220108, 220103, 220109, 220304, 220307
COMPONENT = "GuildChallenge"
LEFT, STAGE_LEFT = "selfMailId", "mailID"  # the columns with the letter (MailTemplateData) for what somebody has not taken, or for a new level
OWN, STAGES, SHARED = "Guild_Self_Challenge", "Guild_Challenge_Exp", "Guild_Challenge"  # RewardSourceData: with these the client opens its window for them
STRONGHOLD = 5  # the actionType of the goals "Occupy large strongholds in Pack Hunt"
LARGE = range(700, 800)  # GuildTreasurePointData: UConst.GuildTreasurePointType 70 and 71


def season():
    """The last season that has goals: there are none for the seventh."""
    return max((row["limitSeasonID"] for row in combat.table("ClanChallengeData").values() if row.get("limitSeasonID", 0) <= gate.SEASON), default=0)


def shared():
    """The goals of the season: {id: row}."""
    now = season()
    return {int(key): row for key, row in combat.table("ClanChallengeData").items() if row.get("limitSeasonID") == now}


def levels(clan):
    return combat.table("ClanSeasonLevelData" if clan.get("seasonLevel") else "ClanLevelData")


def bag(clan, items):
    """What the clan gets. Experience is not in the bag, it raises the level."""
    have = clan.setdefault("bag", {})
    for item, count in items.items():
        if int(item) == EXP:
            grow(clan, count)
        else:
            have[str(item)] = have.get(str(item), 0) + count


def grow(clan, count):
    clan["exp"] = clan.get("exp", 0) + count
    while True:
        rows, name = levels(clan), "seasonLevel" if clan.get("seasonLevel") else "level"
        now = clan.get(name, 1)
        if name == "level" and rows and str(now + 1) not in rows and combat.table("ClanSeasonLevelData"):
            clan["seasonLevel"] = 1
            continue
        need = rows.get(str(now), {}).get("exp")
        if not need or str(now + 1) not in rows or clan["exp"] < need:
            return
        clan["exp"] -= need
        clan[name] = now + 1
        for roleid in clan["members"]:
            if avatar := gate.DB.avatars().get(roleid):
                mail.send(avatar, f"{clan['id']} {name} {now + 1}", rows[str(now + 1)].get(LEFT))
        bag(clan, rows[str(now + 1)].get("items", {}))


def entity(clan):
    """What everybody in the clan sees."""
    done = part(clan)["goals"]
    return {"level": clan.get("level", 1), "exp": clan.get("exp", 0), "seasonLevel": clan.get("seasonLevel", 0),
            "GuildChallenge_seasonChallenges": {key: {"id": key, "progress": min(done.get(str(key), {}).get("count", 0), row["needCount"]),
                                                      "finished": done.get(str(key), {}).get("count", 0) >= row["needCount"]} for key, row in shared().items()}}


def part(clan):
    """The goals of this season, and how far they are: {id: {"count", "who": who has counted already, "part": what a member has of the next one}}."""
    if clan.get("season", {}).get("id") != season():
        clan["season"] = {"id": season(), "goals": {}}
    return clan["season"]


def contributed(roleid):
    """The contribution of a member this week, whether he plays or not."""
    one = gate.DB.avatars().get(roleid, {}).get("packGoals", {})
    return one.get("exp", 0) if one.get("week") == hunt.week() else 0


def own(avatar):
    """A member's part of this week, in his own save: it stays when he goes to another clan, so that nobody is paid twice."""
    now = hunt.week()
    one = avatar.setdefault("packGoals", {"week": now, "exp": 0, "got": [], "done": {}, "season": []})
    if one["week"] != now:
        one.setdefault("before", []).append({name: one[name] for name in ("week", "exp", "got", "done")})  # more than one if he was away
        one.update(week=now, exp=0, got=[], done={})
    return one


def state(avatar, key):
    """How often he has done one of his goals: this week, today, and how often he has not taken the reward."""
    one = own(avatar)["done"].setdefault(str(key), {"all": 0, "day": [0, 0], "wait": 0})
    if one["day"][0] != rewards.today():
        one["day"] = [rewards.today(), 0]
    return one


def did(avatar, key):
    """He has done one of his own goals, once more. For somebody in a clan, whether he plays or not."""
    row = combat.table("ClanSelfChallengeData").get(str(key))
    if not row:
        return
    one = state(avatar, key)
    if one["all"] < row["loopCount"] and one["day"][1] < row["dayCount"]:
        one["all"] += 1
        one["day"][1] += 1
        one["wait"] += 1
        gate.DB.save()


def parts(items):
    """What a stage of the contribution gives: (the clan's, his)."""
    clans = {item: count for item, count in items.items() if int(item) in hunt.THINGS or int(item) == EXP}
    return clans, {item: count for item, count in items.items() if item not in clans}


class Goals:
    """The part of a session's player."""
    def __init__(self, session):
        self.session, self.bits = session, set()

    def mine(self):
        return own(self.session.avatar)

    def state(self, key):
        return state(self.session.avatar, key)

    def left_behind(self):
        """What he had not taken when the week ended comes by mail, and the clan gets its part. The client's tables name the letters. That the contribution
        of goals not taken still opens rewards is ours."""
        if not (weeks := self.mine().pop("before", None)):
            return
        clan = self.session.clan.state()
        with gate.DB.whole():
            for before in weeks:
                self.send(before, clan)
            gate.DB.save()

    def send(self, before, clan):
        exp = before["exp"]
        for key, one in before["done"].items():
            if (row := combat.table("ClanSelfChallengeData").get(key)) and (times := one["wait"]):
                exp += row["contiValue"] * times
                mail.send(self.session.avatar, f"pack {before['week']} {key}", row.get(LEFT), {item: count * times for item, count in row["selfItems"].items()},
                          {"name": row.get("title", "")})
                if clan:
                    bag(clan, {item: count * times for item, count in row["items"].items()})
        for stage, row in combat.table("ClanChallengeExpData").items():
            if exp >= row["exp"] and int(stage) not in before["got"]:
                clans, his = parts(row["items"])
                if his:
                    mail.send(self.session.avatar, f"pack {before['week']} stage {stage}", row.get(STAGE_LEFT), his)
                if clan:
                    bag(clan, clans)

    def props(self):
        """The player's."""
        mine = self.mine()
        return {"GuildChallenge_selfChallenges": {int(key): {"id": int(key), "finishCount": one["all"], "dayFinishCount": one["day"][1], "waitGainCount": one["wait"]}
                                                  for key in combat.table("ClanSelfChallengeData") for one in [self.state(key)]},
                "GuildChallenge_contributeExp": mine["exp"],
                "GuildChallenge_acquiredSeasonChallenges": {key: 1 for key in mine["season"]}}

    def arrive(self):
        """The set of the rewards that he has had is empty at a new client."""
        self.bits = set()
        self.tick()

    def tick(self):
        """A bit for each reward that he has had. They go out again in a new week."""
        self.left_behind()
        if not self.session.clan.state():
            return
        self.did(LOGIN)  # once a day, also for somebody who plays past the end of a day or has just joined
        for stage in self.bits ^ set(self.mine()["got"]):
            self.session.entity_call(COMPONENT + ".BitsetAutoSyncFunc", "gainExpStageData", stage - 1, stage in self.mine()["got"], eid=self.session.avatar_id)
        self.bits = set(self.mine()["got"])

    def again(self):
        """The page looks at the goals when a change arrives, but before it has it: it was always one behind. A bit that stays as it is makes it look."""
        self.session.entity_call(COMPONENT + ".BitsetAutoSyncFunc", "gainExpStageData", 0, 1 in self.mine()["got"], eid=self.session.avatar_id)

    def did(self, key):
        """He has done one of his own goals, once more."""
        if self.session.clan.state():
            did(self.session.avatar, key)

    def take(self, key):
        """The reward of one of his own goals, for each time that he has done it."""
        row, clan = combat.table("ClanSelfChallengeData").get(str(key)), self.session.clan.state()
        if not row or not clan or not (times := self.state(key)["wait"]):
            return self.session.clan.refuse(f"nothing to take for goal {key!r}")
        with gate.DB.whole():
            self.state(key)["wait"] = 0
            self.mine()["exp"] += row["contiValue"] * times
            bag(clan, {item: count * times for item, count in row["items"].items()})
            self.give(OWN, {item: count * times for item, count in row["selfItems"].items()})
        self.session.clan.tell_all()

    def give(self, source, items):
        self.session.rewards.give(**{source: {(int(item), None): count for item, count in items.items()}})

    def take_stages(self):
        """All rewards of his contribution that he can have. What only a clan can own goes to the clan."""
        mine, clan, his = self.mine(), self.session.clan.state(), {}
        new = [int(stage) for stage, row in combat.table("ClanChallengeExpData").items() if mine["exp"] >= row["exp"] and int(stage) not in mine["got"]]
        if not clan or not new:
            return self.session.clan.refuse("no reward of the contribution")
        with gate.DB.whole():
            for stage in new:
                mine["got"].append(stage)
                clans, own_ = parts(combat.table("ClanChallengeExpData")[str(stage)]["items"])
                bag(clan, clans)
                for item, count in own_.items():
                    his[item] = his.get(item, 0) + count
            self.give(STAGES, his)
        self.tick()
        self.session.clan.tell_all()

    def take_shared(self, key):
        """His part of a goal of the season."""
        clan, mine, row = self.session.clan.state(), self.mine(), shared().get(key) if type(key) is int else None
        if not clan or not row or key in mine["season"] or part(clan)["goals"].get(str(key), {}).get("count", 0) < row["needCount"]:
            return self.session.clan.refuse(f"no reward for goal {key!r}")
        with gate.DB.whole():
            mine["season"].append(key)
            self.give(SHARED, row["selfItems"])
        self.session.clan.tell_all()

    def happened(self, event, facts, number=1):
        """Something that goals wait for (season.happened)."""
        clan = self.session.clan.state()
        if not clan:
            return
        if event == "GamePlaySucceed":
            if facts.get("gamePlayGroup") == 1:  # season.ADVENTURES
                self.did(PLAY)
            if any(one.clan.state() is clan for one in self.session.crew.others()):
                self.did(TOGETHER)
        for key, row in shared().items():
            for condition in row["conditions"]:
                want = handbook.wanted(condition["p1"])
                if want.get("listenEvent") == event and all(facts.get(name) == value for name, value in (want.get("condition") or {}).items()):
                    self.counted(clan, key, row, number, want.get("targetValue", 1))

    def reached(self):
        """The goals that wait for a height which he may have reached long ago."""
        if not (clan := self.session.clan.state()):
            return
        for key, row in shared().items():
            for condition in row["conditions"]:
                want = handbook.wanted(condition["p1"])
                limits, event = want.get("condition") or {}, want.get("listenEvent")
                if (event == "RSLevelCheckMultiPeriod" and self.session.cordon.cleared() >= limits["level"]
                        or event == "EndlessTowerLevelUp" and nine.highest(self.session.avatar) >= limits["maxLevel"]):
                    self.counted(clan, key, row, 1, 1)

    def counted(self, clan, key, row, number, each):
        """each: how often a member has to do it until it counts once."""
        one, me = part(clan)["goals"].setdefault(str(key), {"count": 0, "who": [], "part": {}}), self.session.clan.roleid()
        if one["count"] >= row["needCount"] or row.get("distinct") and me in one["who"]:
            return
        have = one["part"].get(me, 0) + number
        one["part"][me] = have % each
        if have < each:
            return gate.DB.save()
        if row.get("distinct"):
            one["who"].append(me)
        one["count"] += 1 if row.get("distinct") else have // each
        if one["count"] >= row["needCount"]:
            bag(clan, row["items"])
            self.session.log(f"clan: goal {key} of the season is reached")
        gate.DB.save()


class Handlers:
    def cs_GuildChallenge__ReqAcquireSelfChallenge(self, eid, key=0, *rest):
        self.goals.take(key)

    def cs_GuildChallenge__ReqAcquireChallengeExpAllStage(self, eid, *rest):
        self.goals.take_stages()

    def cs_GuildChallenge__ReqSelfSeasonChallengeReward(self, eid, key=0, *rest):
        self.goals.take_shared(key)
