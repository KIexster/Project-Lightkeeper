# The Triumphs, the Seals and their points

Ghost menu. `server/triumphs.py`, tested by `tools/test_triumphs.py`. Read from the scripts of the client (`AchievementComponent`, `AchievementTools`,
`AchieveRequest`) and its tables. **Not tried in the game yet.**

## Where it comes from

- `AchievementData`: the Triumphs. Each belongs to a Seal (`badgeID`) or to a career (`careerID`), and those of a career give points (`achiNum`).
- `TargetListenData`: the number of a Triumph is also that of its target: what it waits for, how often, and how to count it (`handleType`: `addOne` one
  more, `addVar` as many as there were, `cover` and `maxCover` the highest number). Some only count different ones (`deduplication`).
- `subTargets`: some consist of several targets, each with what it is worth. A target can be worth less than nothing: for "seven in a row" a win is 1 and
  a defeat -13. So these go up and down, and never below 0.
- `BadgeTypeData`: the Seals, with their title (`titleItem`), their season, whether they are over (`expired`), and the one that gilds them (`gildedBadge`).
- `CareerAchiNumReward`: what there is for so many points.

`tools/gamedata.py` makes these tables. A copy made before this page needs it once more; without them the page stays empty as before.

## What the client gets

| Property (`Achievement_…`) | What |
|---|---|
| `finishAchiData` | {Triumph: when it was finished} |
| `listenAchiData` | {Triumph: how far}, for those that are open |
| `needReceiveRewardAchi`, `needReceiveRewardAchiNum` | the Triumphs, and the points, whose reward waits |
| `careerAchiNum` | his points |
| `trackingAchis` | those that he follows |
| `finishBadgeData` | his Seals: a set of bits, sent after the arrival (`Achievement.BitsetAutoSyncFunc`) |

Calls: `ReceiveAchievementReward` (a list), `ReceiveAchiNumReward`, `TrackAchievement`, `GetSeasonBadgeFinishNum` (answer: `GetSeasonBadgeFinishNumCB`).

The Triumphs that gild a Seal begin once he has that Seal: before, the client does not show them.

## What is ours

- What can be read from what the player has done and owns counts from before too, as for the Handbook. Everything else counts from now on.
- One gets a Seal, and its title, with the last reward of its Triumphs. The client only says that the server decides it.
- Triumphs give their points when they are finished, not when their reward is claimed. The client adds up those of other players like that.
- The Seals of other seasons are closed, and so are the events that are over.
- He is alone in his team, and its best player.

## Chat

Target 18005 listens for `ChatClientSendMsg` 1,000 times without a channel filter.
Count an accepted send once for its author. A whisper echoed only to its author counts too,
so the progress display cannot reveal a block. Rejected sends and failed channel writes do not count.
Older messages are not backfilled because history is limited and public channels are temporary.

## Crota's End

Three are judged at the end of an encounter, for the whole team (`crota.feat`), by the client's own texts: all five
lanterns with at least two for each player (12801), all Swordbearers of the Bridge by one player (12802), and a Shield
Singer for each player (12803). A lantern counts for the one who filled the Chalice and the one who placed it, so six
players need only one each; that is ours. Searched the web for them on 2027-01-01, found nothing. "Break Crota's shield
within 5s" (12804) is still given without its time: our fight has one sword after the other. The second winning sword breaks
the shield and gives its wielder the shield credit. Locally the finishing kill means the final blow
on Crota. Reaching half health or defeating the Oversoul does not count.

## Fishing

11306 counts the six different rod types in its subtargets. Worn-out rods keep their credit.
The first login with an older save includes rods still present. Rods already lost before the
upgrade cannot be reconstructed. Learning skill 8 gives 11307 even if the player resets later.

## Bulwark Ops

A paid upgrade to tower level four counts for 12905. Complete wave 15 in both the solo and squad
groups for 13003. Repeats of one group do not replace the other. Practice gives neither credit.
For 13004 the save needs one Bulwark level and all published tower types. This treats the two
subtargets as separate requirements. Closed seasonal Seals stay closed.

## What counts how

| Event | When | Where it comes from |
|---|---|---|
| `DieEvent` | he dies: the place, the skill and its element, whether he rides, and whether he fell or drowned (`deadLandmine`) | the server's own deaths. "FallDown", a hard landing, is not known: here nobody dies of that |
| `GamePlaySucceed` with `abyssLevel` | each level of The Expanse | ten for each tower below, as the client counts (`DCHelper.GetInfTowerLevel`). An older save counts for the level, not for its time or deaths |
| `LMTargetAchived` | a mission of the Legendary Campaign in time | that `index` 0 is gold and 1 silver, and that a gold run counts for both, is **a guess** |
| `WeaponMasterWork` | nothing of a weapon can be made better | `EquipUtils.IsMasterWeapon`: the highest gear level of the season, five stars, and three exotic mods at level 10 or, for an exotic weapon, its whole catalyst |
| `KillMonster` with `gunSery` | 1,000 kills with one weapon of a series (`WeaponData.gunFactorySery`) | counted from now on |
| `KillMonster` with `vehicleHit` | his Sparrow has run over an enemy | |
| `FinishFootBall` | the last goal of a tour (`gameType` 1) or a match (2, if he plays on a side) | `UConst.FootBallGameType` |
| `FriendInfoRefresh` | he has a friend (18002) | read from the list of friends, so older friendships count |
| `FinishAssist` | an assist in a match against players (17013) | here only there: whether live counted help with enemies too is not known |
| `AssistOrKillMonster` | he has killed an enemy, or hit one that another player then killed | who has hit it is still there: in the same mission, or in sight. Not if one of our bots kills it |
| `MakeRealHeal` | his ability gives another player health, at once or for a while (17004) | only what there was room for; bots do not count |
| `SubTemporaryShieldDamaged` | what his overshield catches (17006) | the client's name for it is `temporaryShield` |
| `BreakShield` with `sameElement` | his hit has broken an enemy's shield of the same element (17007) | |
| `CustomEnumTrigger` with `footballOwnGoal` | the ball is in the goal of his own side while he moves it (18515) | |
| `GetCard`, `BubbleFullExporation` | cards for the duels, without those that everybody has; areas explored completely | read from the save |
| `CustomEnumTrigger` with `resultLikeOther` | he has given somebody a card on the page of the result (18007 to 18009) | [commendations](commendations.md) |

### Legacy, Morgran's Prey and Shifting Gates

The words are those of the client, read from the running game on 2026-12-31 (`tools/memgrep.py` finds them; the tables only have numbers for the texts).
All of these are a `CustomEnumTrigger` with a name.

| Name | Text | When it counts here |
|---|---|---|
| `legacyCollectOnce` | "Bank a total of 500 Detritus in Legacy" (5,000); one more asks for 60 at once | he brings some to the Sentinel's Piece. Each player for himself |
| `legacyExplodeCrystal` | "Detonate Elemental Clusters a total of 20 times" (50) | he breaks one with an element by the same element: only then it explodes ([Legacy](legacy.md)) |
| `legacyKillSteal` | "defeat all Raiders before they reach the Sentinel's Piece a total of 8 times" | both of a raid are dead and none has got there. For all of the team |
| `legacyFinshRoomRemain` | "Defeat all elites and/or overlords in a special zone with more than 15 remaining" (30 s) | the boss of the room and those with him are dead; the time left is that of the portal. For those who are inside |
| `finishLessWithThreeMutators` | "Complete Morgran's Prey with 3 wishes or less activated" | at the end; the texts call the mutators wishes |
| `finishWithTwoChallengingMutators`, `finishHardWithFiveMutators` | "on Heroic difficulty with at least 2 challenging wishes"; "with 5 wishes" | the same. Challenging are those on the right of the window (`mutatorCatagory` is not 3) |
| `selectDifferentMutator`, `selectAllMutator` | "Activate and complete a total of 15 wishes"; "40 different wishes" | the same, for each wish; the second only for one that he has not had before |
| `finishPlaySkill` | "Score a total of 50 Special Kills" | his own, of all matches. The table says `maxCover`, so the server has to add them up |
| `teamFinishPlaySkill30`, `40` | "As a fireteam, complete 30 Special Kills in a single match 5 times" | those of all together, at the end of a match that they have won |
| `finishSingleRoundScore` | "earn more than 30,000 points during one round 5 times" | at the end of each round |
| `troveBlueprintGet`, `troveBlueprintTeamGet` | "Translate Distorted Data Echoes a total of 5 times"; "acquire 2 in a single match" | the translation is through; the second for the whole team, with the second one |
| `troveWeeklyTask` | "Complete a total of 10 Weekly Quests in Shifting Gates" | the challenge is done, not when its reward is claimed |

A target that a Triumph wants several times (`isSubRepeat`) and that keeps the highest number (`cover`) counts how often it was enough.

The hardest form of Morgran's Prey counts like Heroic, which its rows in `ActivityRuleData` say (`difficulty` 2). A run that gets its chest is a clear, so one that
ends early, with three mutators or less, is the way to "3 wishes or less": in the normal form each of the five rounds gives one. That is our reading. Special kills
do not exist there (`banPlaySkill`), so none count.

Not to be finished here yet: "40 different wishes", because only 23 do something here
([Morgran's Prey](prey.md)); 30,000 points alone, because the goal of a single player is lower and ends the round.

For an activity victory the server reports the crew still present, including the player.
For 160225 through 160227 we interpret `sameElementNum` as the number of *other* crew members
matching the player's element. A trio needs both teammates to match. Public events count
participants separately (see [public events](publicevents.md)).

## Not there yet

- An earlier count found sources for 369 of 587 Triumphs and all targets in 8 of 38 Seals (season 7).
  This predates public event and fireteam credit. Some activities still run solo only.
  Remaining gaps include destination renown, special activity feats (`CustomEnumTrigger`) and clans.
- The Triumphs on the name card, but for the number of Seals and the points.
