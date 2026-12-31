"""Commendations: the cards that the players of an activity give each other on the page with its result (docs/commendations.md).

From the client's scripts: DungeonComponent asks for the cards of a player (Dungeon.RequestAvatarLikeCardList, the answer is the property
avatarLikeDict: {player: [cards]}) and gives one (Dungeon.ResultLike). DungeonDataEntity shows who has given what: avatarInfo[player]["likeDict"] =
{giver: card}. Dungeon.likeDict has what a player has got in all: {card: how often}.
From its tables: ResultLikeData, the cards, their type is the number of thousands (1 damage, 2 support, 3 endurance, 4 teamwork); ResultDefaultData, by the
type of the activity: the cards that everybody can get (likeList), and better ones for a share of what the team has done (damagePercent, damageResult)."""
import combat
import gate

DAMAGE, SUPPORT, ENDURANCE = 1, 2, 3
SHARES = {DAMAGE: "damage", SUPPORT: "assist", ENDURANCE: "bear"}  # in what our server counts (Strikes.counts). The one for teamwork (4) is not known

# Who has given somebody a card: {the entity of the activity: {(giver, player)}}. Not with a player: the host may leave, and somebody may come back
# after a lost connection, both with another session
GIVEN, KEPT = {}, 500


def rules(gameplay):
    kind = combat.table("ActivityRuleData").get(str(gameplay), {}).get("gameplayType")
    return combat.table("ResultDefaultData").get(str(kind), {})


def done(one, kind):
    """How much of something a player has done: all the numbers of its kind."""
    return sum(number for part, number in getattr(one.strikes, "counts", {}).items() if isinstance(part, int) and part // 1000 == kind)


def cards(one, team, gameplay):
    """Which cards a player can get: one of each type. For who has done much of it, it is the one that he has earned."""
    row, known = rules(gameplay), combat.table("ResultLikeData")
    found = {card // 1000: card for card in row.get("likeList", ())}
    for kind, name in SHARES.items():
        whole = sum(done(other, kind) for other in team)
        for share, card in zip(row.get(name + "Percent", ()), row.get(name + "Result", ())):  # the highest share comes first
            if len(team) > 1 and whole > 0 and done(one, kind) >= share * whole:
                found[kind] = card
                break
    return [found[kind] for kind in sorted(found) if str(found[kind]) in known]


class Round:
    """An activity that is over, with those who were in it to the end."""
    def __init__(self, session):
        lead = session.crew.lead
        match = lead.strikes.ironbar.match
        self.lead, self.gameplay = lead, lead.strikes.gameplay
        if match:
            self.over, self.data, self.team = match.over, match.data, match.everybody()
        else:
            self.over, self.data, self.team = lead.strikes.done, lead.strikes.data, [one.session for one in lead.strikes.players()]
        if self.data and self.data not in GIVEN:
            while len(GIVEN) >= KEPT:  # the oldest are long over
                del GIVEN[next(iter(GIVEN))]
            GIVEN[self.data] = set()
        self.given = GIVEN.get(self.data, set())

    def find(self, who):
        who = who.encode() if isinstance(who, str) else who
        return next((one for one in self.team if one.avatar_id == who), None) if self.over and self.data else None


def props(session):
    return {"Dungeon_likeDict": {int(card): number for card, number in session.avatar.get("likes", {}).items()}}


class Handlers:
    """The client's calls about it, for GateSession."""

    def cs_Dungeon__RequestAvatarLikeCardList(self, eid, who, *rest):
        now = Round(self)
        if one := now.find(who):
            self.set_attr(self.avatar_id, ["Dungeon_avatarLikeDict", one.avatar_id.decode()], cards(one, now.team, now.gameplay))

    def cs_Dungeon__ResultLike(self, eid, who, card, *rest):
        now = Round(self)
        one = now.find(who)
        if not one or one is self or self not in now.team or (self.avatar_id, one.avatar_id) in now.given or card not in cards(one, now.team, now.gameplay):
            return
        now.given.add((self.avatar_id, one.avatar_id))
        now.lead.set_attr(now.data, ["avatarInfo", one.avatar_id.decode(), "likeDict", self.avatar_id.decode()], card)
        self.log(f"commendation {card} for {one.avatar.get('name')}")
        if isinstance(one, gate.GateSession):  # not a bot
            likes = one.avatar.setdefault("likes", {})
            likes[str(card)] = likes.get(str(card), 0) + 1
            one.set_attr(one.avatar_id, ["Dungeon_likeDict", card], likes[str(card)])
        self.triumphs.happened("CustomEnumTrigger", 1, resultLikeOther=1)
        gate.DB.save()
