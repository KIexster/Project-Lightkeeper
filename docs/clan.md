# Clans

A clan ("Pack") with its page, its home (the Wolf Den), its hangar, the SPI Drill, the shop, the Pack Hunt and the Post Benediction. Server: `server/clan.py`,
`server/den.py`, `server/hangar.py`, `server/drill.py`, `server/hunt.py`, `server/wish.py`. Test: `tools/test_clan.py`.

## How the client sees it

- What belongs to the player are properties of his own (`Guild_...`, `GuildTreasure_...`, `GuildWish_...`). The clan itself is an entity of the class `Guild`,
  which is in no place: it stays when he travels. It must not be sent as the player's own (`area_create(player=False)`), or the client takes it for the one who
  stands in the place.
- The client knows a member by the id of his character, which is new at each login. Who is away gets an id made from his number (`clan.away`).
- Clans are in the save under `clans`, next to `avatars`; a character has `clan` (which one), `hunt` and `wish` (what he has used up). So nobody has a limit twice
  by changing the clan. `sync()` compares what the client has with the save and sends only what is new.

## Different from live

| | Live | Here | Why |
|---|---|---|---|
| Founding | five supporters | at once, for 30,000 Glimmer | one player cannot get five |
| Joining | open to all, or one has to ask | the same. A new clan is open to all until its leader changes that | how it begins is not known. **Ours** |
| Applications at a time | not known | 100 for each clan | **Ours** |
| Asking again within ten minutes | not known what one sees | nothing happens; the client says the same as the first time | |
| Pack Hunt | 721 areas in 15 rings, with fights and traders | 721 areas with 18 gates and five bosses | solo clears, no traders |
| Action points | one a day, more for opened chests and for 100 Lumia Leaves each | the same, and 20 when a week begins | no table for a weekly number is known. **Ours** |
| A leader who leaves | not known | the highest rank leads it, and of those who has been there the longest | **Ours** |
| Level of a new hangar | 1 | 2 | the Practice Range opens at 2, and here one can be alone in a clan. **Ours** |
| Upkeep of the hangar | materials; without them the SPI Drill stops, and after a week the clan is in danger | none | **Ours**, clans are small here |
| Limits in the shop of the clan | not known: for a member or for all | for each member | **Ours** |
| Who offers what in the Wolf Den | two people, the choices are the game's | building, looks, Practice Range and login place at one, shop and page at the other | not known. **Ours** |
| Visits | by invitation; the page counts up to 30 visitors | the same; the leader can open or close the home. 16 people fit in, with the members (`SpaceData`) | how long an invitation lasts is **ours** |
| The lift in the Wolf Den | the game has choices for Haven, Jiangshi, the Rift and a bonfire; which of them the lift had is not known | to Haven | **Ours** |
| Den Bonfire | December 24 and 31, 20:00 to 01:00 (Weekly Patch Notes 1218): a bonfire, masquerade, duels, soccer, Snowy Spirit to earn | the same evenings and hours: the fire to sit at, a board that counts to midnight, fireworks (`server/bonfire.py`) | by the clock of the computer with the server. The place, the board and when what happens in between are **ours**. No Snowy Spirit |
| What a visitor can do | not known | look around and buy | |
| Weekly rewards not taken | by mail: the tables name a letter for each | the same; their contribution still counts for the stages of the old week, and the clan gets its part if he is in one | whether it counts on live is not known. **Ours** |
| Post Benediction | a member gives a Light Crystal to another | the same, with the limits of `GuildWishCommonData` | |
| Practice Range | after level 2 of the hangar | the same ([training.md](training.md)) | |

**Not there yet:** wars, other flags than the first, and the lights to collect in the Wolf Den. **Not on live either:** the talents of the Pack (`Clan_Buff`) need level 999, and the fishing in the Wolf Den
(`ClanHouse_Fishing`) a Hangar of level 999 (`ClanSystemOpenData`), which nobody can have.
Web: [How to Start and Leave Packs](https://game8.co/games/Destiny-Rising/archives/546671) (founding, access to the Wolf Den, what one keeps),
[All Destiny Rising Currencies](https://dving.net/guides/destiny-rising/all-currencies-explained) (SPI Coins, the drill, the exchange). For amounts, ranks and
people: searched, found nothing. They are from the client's tables.

## The Wolf Den

Space 1015. Each clan has its own copy (`copies.py`, the number of the clan). The map leads there, the page of the clan, and an invitation.

- `WorldGuildHomeDataEntity` says whose home it is: name, level of the hangar, prosperity, looks. The client makes the five buildings from it by itself: an entity
  `ClanBuilding` from the server is an error (`create unregisted entity`). The furniture (`Furniture`) is made by the server.
- **Building.** `GuildHome.ReqReadyEditGuildHomeUGCContent(area)` asks for one of three areas: outdoors, hangar, looks. The client waits until
  `GuildHome_ugcContents[area].editingMemId` is its own player, and then has the pieces itself. So the server takes its own away from him, and gives them back when he
  is done. `ReqSaveGuildHomeUGCContent` brings all pieces of the area. Only what the clan has made counts, and nothing twice. The others see it after that.
- Whoever has no right to build gets the preview mode of the game (`GuildHome_editingType` 2): he can try, and nothing is saved.
- Before the first time the game shows its terms for buildings, once for each player.
- Furniture is made from the materials of the Pack Hunt (`ClanHouseFurniture`: price, the level that opens it, how many). It gives prosperity, whether it stands
  somewhere or not: so says the help of the game. A set costs what is in it.
- The level script `Clan_House` has two people, a table for the Pack Hunt, one for visitors, benches and a flag. `tools/gamedata.py` saves it like the others.

## Hangar, ranks and the SPI Drill

- `ClanHangarLevelData`: a level needs prosperity and materials. It opens furniture and looks, and brings more room (30 to 50 members) and a faster drill.
- Ranks are in `GuildPostData`: 1 leads, 2 to 7 are officers whose number grows with the hangar, 99 is a member. What a rank may do is in `GuildPrivilegeData`, and the
  leader can change part of it. Nobody can do anything to somebody who is as high as himself. The last leader stays the leader.
- Materials can be traded (`ClanMoneyExchangeData`), also while making furniture, if the player agrees.
- **SPI Drill:** the coins come with every full hour of the clock: the page counts down to it ("+32 in 49:19"). The store of a member is full after 72 hours. This goes on while
  he does not play. If the clock moves back, collecting coins or upgrading the hangar preserves the last counted hour. The shop is number 303 of `VendorType`, and its goods and prices are those of `VendorItem`.

[Pack chat](social.md#chat) follows current membership. Ten messages count for the Chapter 6 Handbook.

## Asking to join (server/applications.py)

`defaultPassApply` of a clan says whether everybody can join at once (1) or has to ask (0); the client sends it with `Guild.ReqSetGuildInfo`.

- **He asks** with `Guild.ApplyJoin(clan)`, the same call as for joining. `Guild_applyGuilds` is `{clan: when}`; each pair has to be set by itself, because the pages
  listen to that (`OnGuildApplyChanged`).
- **The clan** has `applyMembers`, `{id: GuildApplyMember}`: `id`, `uid`, `aid`, `name`, `plaqueID`, `roleID`, `applyTime`, `state` (0: no answer yet). Whoever has
  the right 9 (`GUILD_APPLY`) sees the red dot and answers with `Guild.ReplyApplyJoin(id, agree)`. That works while the other one is away, too.
- **What became of it** is in `Guild_guildOperateLogs`, the last 100: `type` 1 (asked), `state` 1, 20 (no) or 30 (yes), `detailState` 101 (nobody has answered), 102 (refused) or
  200 (accepted). The client looks for the red dot when `state` changes, so `hadReadRedDot` has to be back at `False` before that. `Guild.ReqGuildLogReadRodDot(type)` and `Guild.ReqGuildLogAddClientMark(type, bit)` say what he has seen. Who is in gets `Guild.OnJoinGuild(clan, False)`.
- An application lapses after a day (`GuildCommonData.APPLY_TIMEOUT`), and after a refusal one can ask that clan again in ten minutes (`REAPPLY_TIMEOUT`). Whoever joins or
  founds a clan takes back what he has asked elsewhere.

- The leader's list is read when it opens; one who asks while it is open is only shown by the red number. The client is like that.

Web: searched twice (2026-12-31), found nothing about it. All of this is from the client, and was tried with two games.

### Inviting somebody

- Whoever has the right 10 (`INVITE_MEMBER`) picks players on the page INVITE: friends, those nearby and those of the last teams. "Recommended" stays empty here.
  The client sends `Guild.ReqInviteAvatarsJoinGuild({id of the character: number that players see})`.
- The answer is `Guild.RespInviteAvatarJoinGuild(code, {id: number}, clan)`, with the ones who are invited. Codes (`GuildInviteResult`): 1 sent, 2 the clan is full, 3 just invited,
  4 no right. To each of them **the client of the inviter writes itself**: a private message with the card of the clan. So the list of conversations has to have
  strangers, too ([social.md](social.md)).
- JOIN on the card is `Guild.ReqAgreeInviteJoinGuild(clan, True)`. He is in at once, even if others have to ask. LATER sends nothing, so the card still works afterwards.
- An invitation holds for a day (`INVITE_TIMEOUT`); after that the card is like asking. The same player can be invited again after a minute (`INVITE_CD`);
  `Guild_lastInviteMemTimes`, `{id: when}`, tells the client. Who is in a clan already is left out. At most 50 at a time (ours).

Web: searched twice (2026-12-31), found nothing about it. Tried with two games. Not there: inviting to a clan that is still being founded
(`Guild.ReqInviteAvatarsJoinGuildPrepare`), because here one founds a clan alone.

## Challenges and the level (server/goals.py)

The page Challenges has two halves, and both come from the client's own tables. Web search (2026-12-31) found nothing about how it was on the live game.

- **Personal Weekly Challenge** (`ClanSelfChallengeData`): seven goals. Log in (once a day), adventures (seven a week), an activity in a fireteam with members,
  a Pack Hunt, and once a week each: the Den, the Practice Range and the Pack Shop. `finishCount` counts the week, `dayFinishCount` the day, and as long as
  `waitGainCount` is not 0 the button says that there is something to take (`GuildChallenge.ReqAcquireSelfChallenge`). It gives SPI coins, experience for the
  clan (item 2300001) and contribution.
- **Contribution** (`ClanChallengeExpData`): rewards at 250, 500, 750 and 1,000. The client takes all with `ReqAcquireChallengeExpAllStage`. Which ones he has had is
  a set of bits (`gainExpStageData`, number of the reward - 1) that is empty after each login, see `Goals.tick`. Materials go to the clan, the rest is his.
- **Level** (`ClanLevelData`, `exp` counts from 0 at each level): a new level gives materials for the Hangar. As soon as `seasonLevel` is not 0, the page shows the
  levels of the season (`ClanSeasonLevelData`) instead.
- **Pack Seasonal Challenge** (`ClanChallengeData`): goals for all members together. `p1` of a condition is a target of the quests (`TargetListenData`). A target
  with the value 3 counts once for each third time of a member, and a `distinct` one once for each member. The client can ask for a certain
  contribution this week before a member takes his part (`GuildCommonData.SEASON_CHALLENGE_SELF_REWARD_NEED_WEEK_EXP`), but that is 0 in this version.
- **What makes the page look again:** it reads the goals when a change arrives, but before it has the new value, so it was always one claim behind. After each change
  the server sends one bit of `gainExpStageData` once more as it is. The bar of the level only moves after the window with the rewards has been open; that window comes for
  the names that `RewardSourceData` has: `Guild_Self_Challenge`, `Guild_Challenge_Exp` and `Guild_Challenge`. When it is full the client shows "Raise Pack Rank" by itself.

Ours: the last season with goals is the sixth, so the seventh has those. The levels of the season begin when level 10 is reached. A fight at 701 to 705 counts as a
large stronghold. What a member has done this week stays his when he changes clans, so nobody is paid twice.

**What comes by mail** (seen in the game, 2026-12-31): with a new week, each personal reward that somebody has not taken (`selfMailId`) and each stage of the
contribution that he had reached (`mailID`); and for all members a letter at each new level (`ClanLevelData.selfMailId`, and that of the season's levels). The
tables name the letters, and the client has their texts. It writes "claim your rewards" for a new level, too, but the rewards of a level are materials for the
clan, so they go straight into its store and the letter is empty. The client also asks for them (`Guild.ReqAcquireLevelReward`, seen in a recording). What live answered
is not known (searched on 2027-01-01 for "Destiny Rising clan level rewards claim": found nothing). **Ours:** the request gives nothing again, it only notes for this member up
to which level they are taken (`Guild_acquiredLevel`, `Guild_acquiredSeasonLevel`, which the client compares with the level). The letters are written when he is next in the game and in a clan or looks at the page. A Pack Hunt
counts for the goal once something is explored or collected, also while he is away, and not when it is called off.

## The banner (server/banner.py)

In 28 places with an activity (strikes, raids, Mutators, dungeons) the level script has one spot for the banner of a Pack (`GuildDungeonFlag`). A member plants it
there, and everybody who plays has its bonuses. Which ones depends on the level of the Hangar (`ClanNewBuffData`):

| Bonus | from Hangar level | what it does here |
|---|---|---|
| Tactical Resupply | 1 | who comes near gets Heavy ammunition and his whole Super, once |
| Battle Cry | 1, 6 | +2 %, +3 % damage. The text says weapon damage; here it counts for abilities, too |
| Iron Torrent | 2, 5 | Heavy ammunition drops 1.1 and 1.2 times as often; **ours**, the text has no number |
| Super Overload | 3, 7 | the Super is back 10 %, 20 % sooner |
| Radiance | 4, 7 | the text says +50 and +80 Defense. **Ours**: hits hurt 2 % and 3 % less |
| Burned Bridge | 5 | when a member falls, the others get an Overshield. The text says 1,500; **ours**: a quarter of health and shield for 10 seconds |

- The client asks for it with `ReqInsertFlag(offset, direction)` on the entity, and with `ReqAcquireFlagBuff()` when the player touches the flag. It makes the flag
  when `insertFlagTime` changes, from what the entity has at that moment, so this comes last; `hasInsertFlag` after it, or it would say that another banner was replaced.
- `buffs` is `{bonus: {"id": bonus, "level": step}}`, and `acquireAvatarIds` a list. With other forms the client reports a type error and keeps them empty.
- One banner stands there. Another Pack can replace it after three seconds (`DUNGEON_INSERT_FLAG_PROTECT_TIME`), and only with a higher Hangar.
- How big it is comes from `ClanFlagSizeData`. State 2, "an ally is already placing a banner", never comes here: planting takes no time.
- Not there yet: the banner in open places (an emote), buying other banners and poles, and choosing between them.

Web: searched twice (2026-12-31), found nothing about the banner.

## Passing the walls

Explore a gate first, then win its [Guild Treasure activity](activities.md). Use the activity launcher with the number below.
The server checks which area was discovered when the run began. The first solo win for that area opens the way,
credits materials to the clan and gives the winner the personal reward. The map updates for other members too.

| Point | Ring | Activity |
|---|---|---|
| 601 through 606 | 6 and 11 | 6020101 through 6020106, in order |
| 701 | 9 | 6020108 |
| 702 and 703 | 13 | 6020109 and 6020110 |
| 704 and 705 | 13 | 6020118 and 6020119 |

Local rules apply. A win clears one discovered point, oldest first when they share a number. Exploration still costs
an action point. Launching a dungeon costs nothing extra. Losing, practicing before discovery or finishing in a later
week gives no map credit. Shared boss damage, repeat assists and starting the fight from the map are unverified.
On older boards the inner five rings keep their layout. Six mountains become gates in ring 6, retaining exploration records.

## Two things about big saves

- The client cannot put a message together that has more segments than its receive window (128). The login of a character with 4,204 artifacts had more, and the
  client waited for ever. The channel is one stream, so `send_message` sends a long message as several of at most 64 segments.
- For each new artifact the client says that the player has seen it. A save for each took so long that the client's pings waited, and it said "Network unstable"
  (11250). `GateDb.soon()` saves all of them together, a second later.
