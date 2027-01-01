# Bots for empty places

The aim: where the live game filled a team with bots, ours does it too. `server/bots.py`, tested by `tools/test_bots.py`.

## What there is

They come, follow, shoot at enemies, are shot at, fall, get up again and leave. `DRGATE_BOTS=2` fills any strike up with so many, for tests.

- A bot is no session, only something that belongs to the mission (`Crew.bots` of the host). So he can never be the host, and if only the player of
  the host goes, he stays with the others.
- He follows the first one of the team who is on his feet, along the very way that player has walked. So the server needs no map of the place. Places in
  the air are left out, which makes a jump a straight line for him.
- More than 40 m of way behind, or when the player is taken somewhere, he is put next to him.
- When there are more players and bots than places, a bot goes.
- He has the parts of a player that others ask for (`avatar_id`, `avatar`, `position`, `arrived`, `combat.dead`, `combat.life`). PvP has its own
  (`server/pvpbots.py`, below).

Seen in the game (strike 1300201, one player): two bots stood there, ran after a player who really ran, 2.5 to 4.7 m behind him, came along on a teleport,
and one of them left. Not tried with two games.

| | Live | Here | Why |
|---|---|---|---|
| How he moves | by the behavior tree of a live server | along the way of the player | the tree is not in the client |
| His animations | those of his own behaviour, not known | standing, aiming, jogging and sprinting as a player's client sent them, for each of the 22 characters with his kinds of Primary | read from recordings of a player |
| Names, looks, weapons | not known for strikes | those of the bots in our races, under our names | they are complete, and known to work there |
| What a bot's kill counts for | not known | the same as that of a real teammate | **Ours**: with bots it is worth the same as with people |
| How he fights | each of 15 characters has a behaviour of its own (`RobotPrefab`: `BT_RobotCommonCombat_102` and others) | all alike: bursts at the nearest enemy who sees somebody of the team | the behaviours are not in the client |
| How far he sees and shoots | he sees 80 m all around, and likes to be at most 30 m away, some of them at least 10 m (`RobotPrefab`) | he shoots up to 45 m, from where he stands | **Ours** |
| How well he hits | not known | 4 of 10 shots, 5 to 9 shots in a burst, 0.8 to 1.8 s in between | **Ours** |
| Whom enemies go for | not known | the player they see or a bot within 15 m of him: one of the nearest, chosen again every 4 to 8 seconds | **Ours** |
| Abilities | most likely these: in `SkillLiteParamData` six numbers have a `RobotExtraRatio`, among them Twin Satellites (2.0) and Wolf's flames (1.5) and strike; `Robot` is the client's name for a bot | when he stands: Ikora throws her Twin Satellites (500 x 2 each, again after 30 seconds), Wolf his flames (230 x 1.5, then 18 a second for 8 seconds, again after 13); `botthrows.Hunts` | the numbers are those of `SkillLiteParamData` at the first level of the ability, and grow with the weapon of the player whom he follows. That, 5 to 22 metres, and that half of them are well aimed: **ours**. One does not see the enemy burn |
| How often a bot is hit | not known | 35 of 100 shots at him; grenades, blasts and blows as they would reach a player | he has no client to report a hit. **Ours** |
| His health | 250 and a shield of 500 for bots in races | the same; comes back as a player's does | not known for strikes |
| Falling | not known | a player can help him up; if nobody does, he gets up by himself after 20 seconds, next to the player | **Ours** |
| Whether bots help players up | not known | they do not | |
| Distances and speeds in catching up | not known | ours; only the 6.8 m/s are from `RobotPrefab` | |

## What is known of the live bots

Looked up on 2026-12-30. The official patch notes name them four times:

| When | What | Source |
|---|---|---|
| March 2026 | The Iron Games: bots fill the match after 2 minutes if there are 4 fireteams, after 5 minutes if there are 2 | [0312](https://www.playdestinyrising.com/news/20260311/41118_1290660.html) |
| April 2026 | Strikes: they no longer get stuck near the places where a Malevolent Dome or Shinkas come | [0423](https://www.playdestinyrising.com/news/20260422/41118_1297251.html) |
| July 2026 | PvP: bots in Iron Bar, The Clone Warriors, Tag-Team Rumble "and other modes" | [0709](https://www.playdestinyrising.com/news/20260708/41118_1306950.html) |
| August 2026 | Operation Cordon: its bots fight better | [0820](https://www.playdestinyrising.com/news/20260819/41118_1311693.html) |

- They fill a team of three when the search takes too long ([TheGamer](https://www.thegamer.com/destiny-rising-multiplayer-modes-battle-pass-explained-guide/)).
  Somebody who played the closed alpha calls them "somewhat decent"
  ([The Nerd Stash](https://thenerdstash.com/bungie-should-take-a-page-out-of-netease-games-book-with-this-destiny-rising-feature)).
- So they did fight, and walked by themselves: one that only follows would not get stuck at a place where enemies come. That is our conclusion.
- **Not known**: whether they revived anybody, used abilities, how well they hit, how much they had of health, and whether one could do without them.
  Nothing found in English, Korean and Chinese.

## How he moves and shoots

**The animation** (`server/botposes.py`, `Bot.pose`). The client takes that of another player from that player's client (`PositionInfo.sextra`,
`AvatarBehavior.CanUseGraphSync`; the format is in [docs/others.md](others.md)), and a bot has none. So the server writes it. Four poses with a
Primary weapon in the hand: standing, aiming, jogging, sprinting.
- **Until 2026-12-31 a bot did what a player of the team had done last.** So he aimed when the player aimed, changed weapons with him, looked where he
  looked, made the gestures of his abilities, and ran with whatever stretch of running the player had shown first, sideways or with another weapon.
- One number says how far he is in his steps: it goes up evenly, to 600 in 2.08 s while he jogs (4.75 m/s) and to 533 in 1.75 s while he sprints (7.2 m/s),
  and begins anew. We raise it by the way he has gone, so his feet fit the ground at any speed, and there is no seam.
- He jogs up to 6 m/s and sprints above that, until he is below 5 again. **Ours**; a player has a button for it.
- He looks up or down at the enemy: `PITCH`, and with it one of the numbers of the bones. Four recorded pairs fit `PITCH / 22`.
- **Each character has nodes of his own, with each kind of weapon.** Ikora with the numbers of Wolf ran, but shot with the barrel towards the ground and
  without a flash (2026-12-31). Recorded on 2027-01-01 from the player's own client, in The Pit: each of the 22 characters with each kind of Primary that he can
  carry (`archetypes.py`), 57 pairs, and with the rifle of the other bots. All fit one rule:
  - A node is a page (4096 nodes) and a place in it. The page is that of the graph of the weapon (`WeaponData.graphID`, not its `gunType`); there are three for
    each, and the client takes them in turn. Below 4096 are the nodes that all share, among them the legs.
  - A character and a weapon have two numbers, where he jogs and where he runs (`PLACES`). The other places are equally far from the first for everybody who
    holds that kind of weapon (`ARMS`): the weapon up 41 to 45 before it, low 39 to 42, the sprint 4 after it.
  - Tan-2, Estela, Ning Fei and Maru have a sprint of their own with the weapon that they begin with: 5 after the jog, with other legs and another length
    (`OWN`, each measured over two or three seams).
  - The variables: the first is 0 with two pistols (`aw07`), for then the left hand is not on the weapon, and the one with the bow is 5000 while it is drawn.
  - Left out: what the client adds for the recoil, and for a sidearm (`aw04`) two more nodes while it is up.
  - Seen in the game on 2027-01-01: bots of all 22 characters, put in a row, with one or two of their kinds of weapon each, aiming and sprinting. All held the
    weapon as they should, also in the first of the three pages, which is the one that we always send.
- There are two ways to stand: weapon low, and still up for some seconds after a shot. The first version had taken the second for the first.
- **Falling**: after a teleport the player falls the last metres, and his client does not say that he is in the air. A way that goes down more steeply than 45
  degrees is therefore none for the bots; one of them stayed in the air there.

**When he shoots** he stands, turned to the enemy, with his weapon up for 0.3 s before. Before 2026-12-31 he shot while he ran after the player, without a look
at the enemy. Who is more than 12 m of way behind runs and does not shoot until he is there. In Shifting Gates he stops for each burst. **Ours**.

**The shots.** The server decides whom he shoots at: the nearest enemy who fights and sees somebody of the team. Whether there is a wall in between it does not
know. The damage is that of his rifle at the level of the player's weapon, taken by `Bots.hit` and not by `Prologue.damage`: that is all about the player whose
session it is, his perks, feats, bounties and ammunition. What both need when an enemy dies is in `Prologue.enemy_dies`. The client shows a shot
(`State.HandleFromRPC` 316 and 317, `SkillLite.HandleTotalSkillLiteEventFromRPC`) only if the bot has the skill of the weapon, 100001, in `SkillLite_skillData`.
- **A burst begins once and ends once**, as recorded: 316 and `57: 1`; for each shot `57: 3` with a number that goes on (`210`) and its bullet with the place of
  the muzzle (`33`); `57: 4` and 317 after the last one. Until 2026-12-31 each shot was a burst of its own, so flash and sound began anew ten times a second.
- **The bullet.** The client leaves out events with a bullet of somebody else. What it takes are calls of their own, on the one who shoots, with an id
  for the bullet: `SkillLite.OnBulletEmitArgsChangedSPCreate(id, [burst, muzzle, bulletID, direction, fireRange, bulletSpeed, initSpeed, targetID, targetPosList,
  isExtraBullet, trajectoryEffectID])`, then `...HIT(id, [place, normal, bone, hitVec, who, elementGroup, materialGroup, bounces, crossShields])` or, if it hits nothing,
  `...State(id, 5)`. Read in the client; a client sends them only when it is not alone (`InSoloDungeon`), so the recordings have none.
  The hit effect at the enemy comes from these calls: without them the flash at the muzzle stays, but the glow at the enemy and his flinching are gone. No line of
  a tracer was seen, neither for the bots nor for the player's own shots.

Seen in the game on 2026-12-31 (strike 1300201, one player, two bots, Wolf and Ikora): the bots did not copy the player's shots, aiming, change of weapon or ability;
they jogged and sprinted facing their way, on a way given by a script; in a fight they stopped, turned, raised the weapon and fired bursts with a small flash, and the
enemies showed the hits. **Not seen**: a second client, PvP, Shifting Gates, a sprint of 40 m behind a player. The sound was not judged.

**The search** (`matches.Party.fill`). START MATCHING: bots for the places that are still empty if `enableAI` is set, and they are in the window with READY.
LAUNCH: none. None either in a mode with rules of its own (`strikes.GAMES`, Operation Cordon), except in PvP (below).

Seen in the game (strike 1300201, one player, two bots): three Dregs killed by the bots, the first one before the player had fired; a flash at the rifle of a
bot. With START MATCHING both were in the window with READY, each with a green tick, and came along into the strike.

**Being hit** (`bots.Body`, `Bots.lure`). `Enemies.target` is a bot when the enemy has chosen one. An enemy sees a bot if it sees the player next to him: the clients say
what enemies see, and only of their own player. When he falls, the others get what the client of a player says of himself: `State.HandleFromRPC` 50, and 53 when he is
back. That is enough for the client: it shows his Ghost with "Help!", and begins to help him by itself as with a player (`Revive.BeginReviveOther`). `revive.py` treats him as
somebody who has acknowledged everything at once.

Seen in the game (strike 1300201, one player, two bots, 12 seconds of fight): the enemies had a bot as their target in 61 of 86 looks, and hit them ten times. A script then let one
fall: Ghost, "Help!", the player's client helped him up. The other one, too far away, got up by himself after 20 seconds.

## Start Solo

**Ours**: the live game had nothing like it, it is an idea of the owner of this project. `server/doubles.py`, `server/client/doubles.py` inside the client, and
`tools/test_doubles.py`. The page of an activity that had bots on the live server (`matches.takes_bots`)
has START SOLO on the left and START MATCHMAKING on the right, where there was one button, as long as the player has no fireteam. For him START SOLO takes the place of LAUNCH; the right one does what the one did.

- **The room** is the one in which the live game had its players choose their characters (`MatchMainUI`, activity state 3). The player stands in it with his
  bots. Each of them is one of his own characters, drawn from those that he can play and does not play now. Below each there is a button that opens the
  game's own list, on the character of that bot; what he takes there changes only that bot. The clock stops meanwhile.
- **What the bot has with him** is what the player has given that character: looks, both weapons (he shoots with the Primary), their level, stars and
  mods, artifacts, team level. What does not count is in the table.
- READY or the end of the clock starts the activity, the door of the room leads back.
- **The list has no way out but SELECT.** The game hides its cross there, also for the player's own character. SELECT on the one that is marked changes nothing.
- The game's own check before a start (`Gameplay.StartCheckMatch`) wants a full fireteam, so the button asks only for the tips of the activity
  (`ActivityUIHelper.GetActivityOpenTipsList`), such as the one about too little Power.
- `MatchMainUI` counts three seconds after READY in which it can be taken back (`_localPrepareState`), and only then says so (`_playerPrepareState`). The
  buttons of the bots go with the first, as the player's own does.
- Code that is sent again to a client that is already in the world has to go to the avatar; to the account (`hotfix.send` with `entity_id`) it is lost.

Seen on 2027-01-01 (The Pit, Fulminator; hidden game, English): all of the above, and bots who killed what stood before them. **Not seen**: the Spanish label.

- CHALLENGE AGAIN takes the same ones along, as the server reads it (`Strikes.again`, `start`); not tried in the game.

| | Live | Here | Why |
|---|---|---|---|
| The buttons | one: LAUNCH, or START MATCHMAKING | two, for who has no fireteam, where bots took empty places | **Ours**, asked for by the owner |
| Who the bots are | not known for strikes | the player's own characters, drawn at random without the one that he plays; he can put in any, also that one or the same one twice | **Ours** |
| The time to choose | the clock of the room | the same; it stands still while the game's list is open | the client can stop it (`PauseChoseRoleTimer`) |
| What counts of a character | - | his looks; his Primary with its level, stars, mods, Mod Echo, resonance and catalyst; his artifacts; Emanare; health and defence of the team level | as for the player (`Combat.strength`, `Combat.grow`) |
| What does not | - | perks, traits and talents; his Power weapon, which he carries but does not fire; recoil; all abilities but those of Ikora and Wolf (`botthrows.py`) | these follow what a player does, and a bot has no client. **Ours** |
| How he shoots | not known | a burst takes as long as with the rifle of the other bots (0.5 to 0.9 s), with what the magazine holds; who empties it that way loads for as long as the weapon needs (`doubles.pace`) | **Ours** |

## In PvP

Control, Clash, Rumble, Elimination, Tag-Team Rumble, The Clone Warriors and Arsenal Unleashed.

The live game had them, too: the [notes of 9 July 2026](https://www.playdestinyrising.com/news/20260708/41118_1306950.html) say that bots were added to
Iron Bar, The Clone Warriors, Tag-Team Rumble and other modes. That is one line. It does not say after how long they came, or how well they played.

`server/pvpbots.py`. `ironbar.Match` makes a `Squad` in the session of the host when the search has left places empty (`crew.bots.wanted`). Real players come
first; the bots are dealt to the teams until each is full (six against six, or six who are each on their own). Offline there are only bots.

- **What he does**: to the nearest zone that is not his team's (a zone where mates are going already counts as 20 m farther away), or to an opponent when
  there is none. He shoots at whom he meets. A quarter of his shots hit, with the damage a player's weapon has there (`pvp.costs`). He has the health of
  a match (250/500) and comes back after 5 seconds where the match says (`Match.birth`).
- **Where he walks**: the server knows no walls and no floor. `net()` joins the places that the level scripts have on a map (births, zones, stations: 25 on
  400201, 29 on 400101) by their nearest neighbours. Where players walk is learned (`ground.Ground`) and kept in `walked/` beside the database,
  so later matches know it.
- **The client puts enemies on the ground, but not `Avatar`s.** On a slope between two levels a bot is in the air. So he shoots only where the height is
  certain (`firm`), and takes the learned height where there is one.
- **Kills**: `Dungeon.SyncKillInfo` needs `position` in the message itself, not in `killedInfo`. Without it the client reports `KeyError 'position'`
  (`PVPMainUIBase._ShowTeammateDeadUI`) whenever a mate dies, real or not.

- **Rumble**: everybody is on his own, so nobody helps in a fight. There 45 % of his shots hit (`ALONE`), else a match had about ten kills. With it, matches
  in the test had 14 to 22.
- **The Clone Warriors**: he is the character of the day, as everybody, and his Momentum gives him an overshield.
- **Tag-Team Rumble**: he is somebody else after each death (`Fighter.become`: the client only needs `Role_roleID`, `Reliquary_nowReliquaryID`, `charid`
  and `bodyType`), goes for Sparks of Light, and can be the one who is wanted, with overshield and pace.
- **The host loses the connection**: the match and the bots go on for the others (`Crew.abandon`). If he leaves by the door,
  somebody else takes over the match with its bots ([pvp.md](pvp.md)). Both played with two games and ten bots.
- **Several real players** who did not come together are against each other, as far as that goes; bots fill up both teams. A fireteam stays together.
- **Somebody comes later**, where the mode allows it: one of the bots of his team makes room ([pvp.md](pvp.md)).

In the game, one client each: Clash (400102), Rumble (400104), The Clone Warriors (400220) and Tag-Team Rumble (400221), 75 seconds of play. All bots there, with the
right characters, kills and score; no server error, no error report. Before that Control (400101): READY (11/12), 6 against 6, all eleven with a body, kills and zones in the HUD, the player was hit and killed, the
result with the MVP. No server error and, with `position` in the right place, no error report.

| | Live | Here | Why |
|---|---|---|---|
| How they play | unknown, it was on the server | nearest zone, a quarter of the shots hit, 45 % where all are alone | ours |
| Way | a map of the ground | known places, and where players have walked | the map is not in the packages; they can go through walls |
| In a PvP fight | not known | between two bursts he runs 2 to 4.5 metres aside, where a player has walked, or a bot in this match; else he stands (`Squad.dodge`) | ours; else he is a standing target |
| Slopes | on the ground | can be in the air while running, until a player has walked there | the same |
| Back after | unknown for bots | 5 s | ours |
| Weapons | unknown | one rifle; in Arsenal Unleashed the cannon. Their ammunition is not counted | **Ours** |
| Abilities | not known; most likely these, see `RobotExtraRatio` above; whether it counts against players is not known, here it does not | Ikora throws her Twin Satellites, Wolf his flames (`server/botthrows.py`), with the numbers against players: 225 for each satellite, 104 and 8 seconds of fire, again after 30 and 26 seconds | from 5 to 22 metres, half of them well aimed, not before 4 to 20 seconds after they have seen the first opponent: **ours** |
| Names | not known | our own, with [Bot] | ours |

## Still to come

**PvP**: bots are in every mode. They do not use
Supers, their other ability, or weapons from a station, and in modes where they are somebody else they throw nothing.

**The question window.** If `enableAI` is not set, or the page has no LAUNCH, the player is asked whether he wants bots, with the seconds in our own text, as the
countdown is on the button for "yes" but the answer is "no".

## In the client

- **A bot in a team has to be an `Avatar`**, made as `others.show` makes a real player: the `PUBLIC` properties, then its position ten times a second.
  Then it has a body and follows the position. The client also has the class `Robot`, with prefabs in `BasePrefab/RobotPrefab`; our races use it.
  Outside of a race we never got a body for one (below).
- `ActivityRuleData`: `enableAI`, and `enableBotTime`, 14 seconds nearly everywhere. The page of a single strike has a button for the own team and one
  for the search, the page of a random strike only that for the search (#484).
- **A window with a question of our own**: `PlayerSystem.SendSecondConfirm(title, text, seconds, id, yes, no, default)`; the answer is
  `System.SecondConfirmCallback(1 or 0, id)`. The component has to be `PlayerSystem`: with `System` nothing happens. The id has to be a number: with a
  text the client says `ConvertError`. With both right the window opens with our text. If nobody answers, the answer is 0 when the
  time is over (`default` False), although the seconds are counted down on the button for "yes". A tap on the screen also closed it once, with 0.

## The body of a `Robot`

All in strike 1300201, with one game:

| Run | What was there | Seen |
|---|---|---|
| 2 | a `Robot` | name and dot, no body |
| 3 | `Robot` with all properties of a race bot; the same as h202; the same with the player's weapons | the same for all three |
| 4 | as 3, two of them with their position ten times a second, one also with `BORN_DONE` and `ALIVE` | the same, but those two move along |
| 5 | the test player (`DRGATE_GHOST=1`); an `Avatar` with the same properties, 3 m and 8 m away; a `Robot` with the same properties, without and with `prefabID` | **all `Avatar` have a body, no `Robot` has one** |

- So it is the class: with the same properties, place and positions, only `Robot` is without a body. Why is not known. `AvatarModel.GetModelData` takes
  another graph for it (`…01_robot.graph`), which may have to do with it.
- In runs 3 and 4 we also counted an `Avatar` as "no body". It stood behind the player's own figure in the pictures, so that was most likely wrong.
- With health 0 and the state `Dead`, "Help!" is over a `Robot`, as over a player. Not tried yet with an `Avatar`, nor is shooting.
