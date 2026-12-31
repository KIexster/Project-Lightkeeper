# Commendations

After an activity the players can give each other a card on the page with the result. `server/commend.py`, tested by `tools/test_commend.py`.

## What the client does

Read from its scripts (`DungeonComponent`, `DungeonDataEntity`, `ResultUtil`, `LikeCardTipsUI`) and its tables.

- It asks which cards a player can get: `Dungeon.RequestAvatarLikeCardList(player)`. The answer is a property of who asks, `Dungeon_avatarLikeDict`: `{player: [cards]}`.
- It gives one: `Dungeon.ResultLike(player, card)`.
- The entity with the state of the activity says who has given what: `avatarInfo[player]["likeDict"]` is `{giver: card}`. When that changes the client shows it:
  the giver makes a gesture, another one if he answers a card (`ResultLikeSlotEnum`: 1 a card, 2 an answer, 3 a cheer).
- `Dungeon_likeDict` has what a player has got in all: `{card: how often}`. The page of a card shows the number.
- `ResultLikeData` has the 14 cards. The thousands are the type: 1 damage, 2 support, 3 endurance, 4 teamwork.
- `ResultDefaultData` has for each type of activity the cards that everybody can get (`likeList`), and others for a share of something:
  in the raid `damagePercent` is 0.2, 0.15, 0.1 and `damageResult` 1001, 1002, 1003, for example. `assist` and `bear` are the same for support and endurance.

Three Triumphs count the cards that one has given: 18007 (1), 18008 (30) and 18009 (100).

## What the server does

- Everybody can get one card of each type: that of `likeList`, or instead of it the one that he has earned by his share. For the shares we take what the result page shows
  as well (`Strikes.counts`). Who was alone has earned none.
- One card for each player and activity, not for oneself, only from those who were in it to the end, and only one of the cards that were offered.
- Bots can get one, but they give none, and nothing is counted for them.
- What a player has got is saved with his character (`likes`).
- `avatarInfo[player]["id"]` has to be there: the big button on the page of the MVP takes the player from it. Without it the client asks for the cards of nobody.

## Seen in the game

Two games after a raid: the thumb beside a name opens the four cards, and both gave each other one. The one who gets it stands in flames, there is a 1 beside his name, and
a banner names the giver and the card.
The big button on the page of the MVP opens the same cards, and only the others have it, not the MVP. This run ended without error reports, too.

## Different from live

Searched on the web: nothing about commendations in Destiny: Rising, only about those of Destiny 2. So all of this follows the client and its tables.

| | live | here |
|---|---|---|
| an earned card and that of `likeList` of the same type | not known | the earned one takes its place |
| cards for teamwork | the tables name a share of something, and the card 4005, which is not in `ResultLikeData` | only that of `likeList` |
| how many cards one can give | not known | one for each player |
| in PvP | shares of the damage | only the cards of `likeList`: the damage between players is not in `Strikes.counts` |

## Not there yet

- Sparrow races have the same page (`SparrowRaceDataEntity`), but no cards here.
- The bar with the commendations in somebody's profile (`GhostPlayerUtil.SetCommendPercent`).
