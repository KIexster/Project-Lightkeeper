# The Front Lines

Small fights in the open areas of Jiangshi and the Red Sea Rift (issue #368). The client calls them "flash events". Code:
`server/frontlines.py`, tests: `tools/test_frontlines.py`.

## How it goes

Each of the six areas (100201-100203, 100301-100303) has two groups of three small fights, and a boss.

1. A small fight is on the map. Whoever comes near takes part. Its enemies come in waves, most of the time with a strong one at the end.
2. After it the next one begins, somewhere else in the area. After three of them the boss is there.
3. The boss leaves a chest. With a **Front Lines Keycode** (item 5000003, at most six in the bags) the player chooses one of four better rewards;
   without one there is a smaller one. The keycodes are in the weekly rewards of the bounties (`Bounty_Reward_Stage1` to `4`).
4. After 60 seconds it begins again with the other group of three.

Sources for this: the tables below, and for the live game a [guide to the New Light Challenges](https://overgear.com/guides/destiny-rising/new-light-challenges/)
("three mini-quests that culminate in a boss battle", "open the final boss chest"). A search result of
[NamuWiki](https://en.namu.wiki/w/데스티니%20라이징) says that the chest needs a key for the proper reward, and that there are six keys a week; the
page itself could not be opened.

## Boss chest progress

The Handbook (120097) and New Light challenge (30731) use a pair of generic reward
names per destination. The chest grants the actual selected loot and records one
matching receipt. Jiangshi counts for the Handbook. The Red Sea Rift counts for both and for diary entry 30308 (target 93037, three chests).
A key choice without a key records the free receipt, as that is the reward granted.
Multipliers give extra loot and still count as one chest.

## What the tables say

| Table | What |
|---|---|
| `FlashEventBubbleData` | for each area: `normalEventGroups` (two groups of three), `advancedEventIDs` (the boss), `advancedFlashVal` 3 (so many small fights before him), `advancedEventCD` 60 |
| `FlashEventData` | for each fight: `etsName` (its level script), `position`, `eventRange` and `tipsRange` (metres), `eventType` 1 or 2 (boss), `rewardID` |
| `GameplayRewardData` | for each boss: `rof`, `aoe`, `pen`, `imp` (a keycode each, team level 46) and `no_cost` |

Three fights have a wrong `position`: `JSM_Frontline_station_03`, `JSM_Frontline_campus_01` and `JSM_Frontline_campus_02`. The numbers are round, about
twice as large as those of the enemies, the chest and the sign (`闪点定位点`) in the level script, and lie 330 to 630 metres away from them. The client
puts its marks there as well. So the server takes the place from the level script and tells the client (`frontlines.places`, `hotfix.rows`). We do not
know what the live server did with them. In `JSM_Frontline_station_05` and `JSM_Frontline_icefield_03` one group stands more than 100 metres away from
all others, and the chest of `JSM_Frontline_icefield_05` lies 200 metres under the ground: here they come in the middle of the fight.

The rewards bring 5 points of [reputation](reputation.md) for a small fight and 35 for a boss.

51 fights are in `FlashEventData`. Nine of them (`..._Blooming`) belonged to a spring festival. No area names
them in its regular rotation. Prepare requests their scripts too. The [activity shortcuts](activities.md)
offer each complete set of two small fights and a boss as a separate round. The order follows the event
numbers within each area, a local choice since we have no festival schedule. The boss needs two wins here.
The festival boss is an Ogre with a MiniBoss prefab. Its chest has a free option and one paid option
for a single key. After the cooldown the first regular group opens. A player joining an occupied area follows its current round.

All three rounds reached the chest and resumed regular play in simulation. A local client starting 10020208
entered area 100202 and reported entering event range. The complete rounds still need a client playthrough.

## The level scripts

Each fight has one (`JSM_Frontline_station_01`, `RedSea_Frontline_human_Boss_01` ...). `enemies.py` asks for them together with the others when
Prepare runs, so they come from the player's own copy. In them are the enemies (`Monster` with the name of a prefab, and `BatchSpawn`, groups
without one) and, in Jiangshi and for all bosses, the chest (`SceneTreasureBox`). What the graph of a script does cannot be read, so the order of
the waves comes from the names: "2-1" is in the second wave, "敌人第三波" is the third, "初始" the beginning, "增援" a reinforcement, and
a `MiniBoss` or `Boss` comes last.

## What the client wants

- A `WorldDataEntity` in the place, with `flashEventInfo`: `stage` (0 none, 1 playing, 2 old, 3 the boss has begun, 4 the boss is over), `progress`
  (0 to 3) and `events` `{number: {"startTime"}}`. It makes the mark on the map and the range around the fight from it by itself.
- `FlashEvent_joinStatusMap` `{number: 0 apart, 1 near, 2 takes part}` and `FlashEvent_curJoinEventID` of the player: the line on the left of the screen.
- Condition 80117 (`Const.DestinationGameplayConditionID.FLASH_EVENT`): chapter 4 of the story. Before it the client shows nothing, and here there are none.
  80116 is the same for the public events.
- It follows one open fight at a time (`_GetOpeningEvent` takes the first of `events`), and turns to the next one when that begins
  (`OnTrackNextEvent`). So the three come one after the other and not all at once.
- The chest of the boss looks its choices up with `Gameplay_gameplayID` of the player (the number of the fight), `gameplayRewardType` "FlashEvent"
  and `gameplayRewardEnumDict` `{player: [choices]}`. The button calls `SetFEReward(choice)` on the chest, and then the usual end of an interaction.

Without a keycode there are buttons for the basic reward two or three times (`NeedUseSPB` with 2 or 3), for one of the items
5000002 or 5000005. Most other activities have them, too: the flags `double` and `third` in `GameplayRewardData`, with a condition in some rows
(`rewards.py`, `multiplied`; `tools/test_multiple_rewards.py`). The better rewards of a week count each time, as the warning of the client says.

## The tasks

Code: `server/fronttasks.py`. The game's own texts name what there is to do in every fight: the nodes of its level script
(`TID_ETS_<script>_NOD.<node>.Data.bbList.0.0.nodeDesc`, with `nodeTitle` beside it). The things for it stand in the level script. In which order a fight goes is
what the texts say; the graph of the script cannot be read. Searched the web for a description (2026-12-31), found nothing.

**A place to hold** (`OccupyPointPVE`, one in the middle of the fight): 10020204, 10020206, 10020302 "Defeat the combatants defending the communications device",
then "Capture the communications device and defeat the incoming reinforcements". 10030302 "Capture the antenna platform", "Defeat the Cabal reinforcements to defend
the antenna platform", "Defeat the remaining Cabal soldiers".

- Everybody in the fight holds the same place together. Who comes later finds it as far as it is.
- While enemies stand in it nobody gets on (`statusCode` 2). That live did so is concluded from a text of 10030302: "Defeat the combatants near the capture point."
- The fight is not won before the place is taken.
- The text stands on the left of the screen with the type `FlashEventTask` (22), and `Task_specialTopTask` has to be 22 too: otherwise the client goes on showing
  his quest (seen in a real game). With it the client adds the progress of the area by itself ("Front Lines Progress 0/3" and the boss). The server sets it once in a fight; if the player goes back to his quest, it stays so. When one text goes and the next one
  comes, the client asks for the quest by itself (`Task.SetSpecialTopTask(22, False)`, seen in a real game): that is left out for two seconds.
- The speed (100 in 6.7 s) is that of a recording of Shifting Gates. Whether it was the same here is not known.

**Step by step** (`fronttasks.PLANS`): some fights are a list of steps. A step is over when its enemies are defeated, what has to break is broken and its place
is taken; only then does the next one begin.

| Fight | Steps |
|---|---|
| 10030104 "Beacon Sabotage" | three times: defeat the Vex, destroy a beacon. Then the Minotaur. Groups (`刷怪笼1-…`, `2-…`, `3-…`) and beacons have the same numbers |
| 10030103 "Conflux Shutdown" | the guards, two Conflux devices to take with two waves each, the beacon, the Minotaur |
| 10020102 "Teleportation Ritual" | Hive and a Shrieker, again with the other two, three rows of crystals, the Ogres |
| 10020106 "Summoning Ritual" | the Hive there and three rows of crystals, then the Hexguard |
| 10020105 "Laser Lockdown" | the Servitor at the entrance, its terminal, and the lasers of the front door go out. Then a Servitor and a terminal three times: ground floor, outside, upper floor |
| 10020101 "Research Center Break-in", 10020203 "Take the Initiative" | seven times: a Servitor comes, at first with others, and leaves a battery, which has to be carried to the barrier. Then the barrier is gone, and the Captain behind it comes with his guards |
| 10030303 "Illegal Detainment" | Vex and Cabal fight around a cage of light; when they and the Sphinx are defeated the cage is gone, and the Juggernaut in it fights |
| 10030301 "Eye for an Eye" | the guards, then twice an Incendior: his explosive goes to a tank, is shot there, and the tank bursts |
| 10020303 "Stop the Transport" | a chase: a Captain at a device flees twice, then two Heavy Shanks guard him (below) |
| 10020201 "Trap Removal" | a chase through mines and lasers (below) |

- Every enemy and every thing to destroy in these scripts is used exactly once (a test looks at that).
- What is broken is broken for everybody, and does not come back for one who comes later.
- The beacons are a `Destructible` without a model in the script, and then only the marker shows. What destroys them is called "Vex Sphinx beacon destroyed", but no
  table names a model for that one. Ours: `s4621`, "Red Sea, puzzle, Vex Conflux node"; the devices in the same script are its "Vex Conflux" (`s4620`).
- Seen in a real game: the first four to the end, the crystals, the beacons and the devices; a real shot destroyed a crystal and a beacon.
- **Terminals and lasers:** the lasers (`GroupingRayTrap`) are on from the beginning. A terminal (`InteractEntity`, button "Hack") comes when the enemies of its step are defeated.
  Each Servitor has the name of its terminal, and a beam (`LinkEffectMgrEntity`) between them in the script. The client says when a laser touches the player.
  Ours: which lasers belong to the last three terminals, in an order that keeps the way to the next one open, and what a laser costs (150 every half second, as in a strike).
- **Batteries** (`server/frontbatteries.py`): three Servitors in each of the two scripts are called "drops a ball" (`掉球魔眼`); the battery (`Strike2Ball`), its socket
  (`Strike2Transmission`) and the barrier (`EffectDoor`) are those of a strike, and so is carrying it. It lies where the Servitor died; if that is behind the barrier, high up or far off,
  where the Servitor came. Only one can carry it. If he dies, goes away or leaves the game, it lies there again.
  A [video of the Break-in](https://www.youtube.com/watch?v=D0QefPeLWog) (found on 2027-01-01) shows that it takes seven, with "Barriers deactivated: 1/7" and so on
  (`MessageData` de00006 to de00012). "Take the Initiative" has the same text and the client no other messages for it, so it is seven there, too.
  Ours: that they come one after the other (in the video two batteries can lie there at once), who comes with which, and that the last four Servitors come alone.
- **The explosives** of 10030301 (`server/frontfuses.py`, [video](https://www.youtube.com/watch?v=2NWIMkeyarg)): one player takes what the Incendior leaves and has 25 seconds to put it
  down at the tank. Then it is a target, and one hit is enough. Ours: who is too late finds it where it was, who comes with the two Incendiors, and that the second one is where the script
  has "dropping monster 1" (`掉落怪1`). Not done: the ship that brings soldiers (`SpawnShip`), and the seconds on the screen: the server counts them, whether the client shows them is not checked.
- **The cage** of 10030303 ([video](https://www.youtube.com/watch?v=e3JI-HdeK-o)) is an effect of the level script (`罩子`). Ours: with which group the Sphinx comes, as the
  script does not name it, and the order of the waves. Not done: the Juggernaut cannot be seen in the cage before it opens.
- Ours: which Shrieker, Sphinx and wave comes in which step, that the rows of crystals come one after the other, and that one hit is enough. The text "Defeat the
  Hexguard conducting the ritual." of 10020106 is not used: when it was shown is not known.

**A chase** (`server/fronttransport.py`; the fleeing itself, for any fight: `server/fugitive.py`): 10020303 "Stop the Transport". Its texts are its four parts: "Defeat the Captain operating the device.", "Chase the
retreating Captain.", "Defeat the Heavy Shank defending the Captain.", "Eliminate the Captain." The script has the device (`s4029`), the way up to it, the two places that he
flees to ("to the middle", "to the end") and a point before each of them named "sets off a blink". Searched the web twice for a description (2026-12-31), found nothing.

- At the device he keeps 60 % of his health, however hard a hit is. Then he runs down the way and into the hall, and waits there. When somebody comes near he is at the
  other end at once, as healthy as before. Nothing hurts him from the device on until both Heavy Shanks are defeated.
- When he is dead the fight is won, and those who are left go.
- Ours: the 60 %, the 20 metres from those points (or 10 from him) at which he goes on, that nothing hurts him in between, which groups come in which part (by their numbers), and that the Heavy Shanks
  are there at once, however many others still live. Not done: the skiff above the device (`SpawnShip`) and the "transport way" of the two groups that stand in line: they fight
  where they stand.

**Another chase** (`server/fronttraps.py`, the mines: `server/frontmines.py`): 10020201 "Trap Removal". Its texts: "Defeat the Captain laying traps.", "Pursue the Captain and remove the
traps along your path.", "Chase and defeat the fleeing Captain." The script has his way (the end of the first room, a platform, a second one, the last room), a point at each
platform, three groups of traps and a terminal. Searched the web twice for a description (2026-12-31), found nothing.

- He flees with 60 % of his health, runs to the first platform and waits. When somebody comes to the point there he is on the second, and then in the last room, where he fights.
- Mines with a beam (`TripMine`, eight): the client draws the beam to the end that the server names. Who touches it or shoots at the mine sets it off.
- Mines in the ground (`DeadBombMine`, nine): the client has a warning (`PRE_ACTIVE`, they jump up) before they go off. They reach 10 metres (`explodeRange` of the prefab).
- The terminal before the last room switches off the lasers there. Nobody has to use it: who gets through the lasers is only hurt.
- Ours: the 60 %, 8 metres at the points, 4 metres and one second for a mine in the ground, what a mine costs (as in a strike), how far the beams reach (down to the floor, or 4 metres
  up), and when each group of traps is there. The lasers of the first room go out when he flees.

The other tasks (those of the bosses) are not done yet.

## The bosses: what their scripts have and we do not use yet

All six have the parts of their level scripts now (below). Two of them are in videos: the [Devil Shank](https://www.youtube.com/watch?v=u1m2nNmid2k) and the
[Bracus](https://www.youtube.com/watch?v=qzflwEFQHBk) (searched on 2027-01-01 for "Cull the Leader"; read from the small preview pictures, one every two and every five seconds).
For the other four nothing was found. There the texts are in the order that they seem to have; the script does not say it, and never how much health
he has left when something begins.

All six also have four places with `赞美太阳` ("praise the sun") in their names, and five of them something hidden: "Draw the Sword..." in 10020161, "Admire the Crystal" in the
others but 10030307. What it was for is not known.

**The Devil Shank** (10020207, `server/frontboss.py`): its texts are five parts: the boss, his Servitors, the boss, his Servitors, the boss. While three Servitors live nothing
hurts him, and a beam goes from each to him. The video shows the same, and his bar stands at 66 % and at 33 % meanwhile: two thirds and one third. Ours: numbers 1 to 3 first and then 4 to 6 (the script numbers them and
the beams alike), that he goes to the left and then to the right meanwhile ("to the left", "to the right" in the script), and which helpers come when. Not done: the four
guerrillas with their ways, the two skiffs, and the way for a retreat.

**Gur'om, the Towering** (10030261, `server/frontboss.py`, `server/frontbombs.py`): the boss, a shield generator, the boss, the other generator, the boss. While the generator
stands nothing hurts him. Two soldiers come who are in the script by themselves; where the first of them dies lies a bomb ("Pick Up Bomb"), the slag of the strikes, and thrown at
the generator it breaks that. Shots do nothing to it. Ours: two thirds and one third as with the Devil Shank, that these soldiers have the bomb (the script puts both bombs at the generators, and nothing says who
brings them), that everybody has a bomb of his own, the model of the generator (the script names none; it is that of the overload stabilizer, at which slag is thrown in a strike),
which groups come when, and that he goes to the generator that protects him, over the points of the script there. Not done: the explosion of a generator, the lamps and projections.

**Kiiros-6** (10020307, `server/frontboss.py`, `server/frontcannons.py`): nothing hurts him at first. Two Shanks come; where the first of them dies lies a Power Cell. Carried to the
socket it takes the dome away that is over three Scorch Cannons. The first shot of a cannon that hits him breaks his shield ("The boss's shield is broken."), and from then on everything hurts
him. Searched the web twice for him (2027-01-01), found nothing. Ours: that this order of the texts is the order of the fight, that one cell is enough, that the shield needs one hit, that everybody has cannons of his own, that a cannon is as good as the best weapon that he wears (on level 1 it would need 400 shots), and which
groups come when. Not done: the other three Shanks with a cell (two at the same places, one that makes up for a lost one; the Heavy Shank is there, but without its three
cells), the cage that brings cells, and the two skiffs.

**Urusius, Overloaded Terminus** (10030161, `server/frontboss.py`, `server/frontcannons.py`): the boss, three of his nodes, the boss, the other five, the boss. While nodes stand nothing hurts him.
Two Minotaurs come, and when the first of them dies an Arc Cranium lies where he came from: where he dies can be inside a rock, as in a game. Its ray breaks the nodes, and nothing else does: the script gives them one skill that counts (`effectSkillList` 210023), and that
is the one of the Cranium. Beams go from him to the five, as the script says; for the three it has none. Ours: two thirds and one third as with the Devil Shank, that the Minotaurs have the Cranium (as in the Nexus, and in Terminal Overload in *Destiny 2*, which has three nodes, too:
[Shacknews](https://www.shacknews.com/article/134967/destiny-2-terminal-overload); by his name nothing was found on 2027-01-01), that
everybody has one of his own, eight hits for a node (as for a lens in the Nexus), which groups come when, that the second pair comes at the "transit" point of the script (`bb-中转`) near him and not 65 m away, and
the model of a node: that of the Vex puzzle in the same place, because a node breaks with the effect of that puzzle. Not done: the snipers' places, and the cage with his name, which holds three Goblins.

**Vathaal, Abettor** (10020161, `server/frontboss.py`): the boss with two Wizards, then three times a rift to hold and its three crystals to destroy, then the place in the air, which seven platforms lead to,
then nine swords in a ring, and the boss again. Nothing hurts him from the first rift until a blow of a sword breaks his shield; a blow is one of the skills of the form (`ReplaceSkills` of 10005), and a shot or
an ability with the sword in hand does not do it. He does not count as an enemy near a rift, as nobody could hold it then. Ours: 60 %, the order left, right, middle, that the crystals come when the rift is
held, which groups come when, that one blow is enough and that everybody has swords of his own. Not done: the pillar of light in the air, and the trigger with two seconds in the middle of the swords.
Searched on 2027-01-01 for his name with the Front Lines: found nothing.

**The Bracus** (10030307, `server/frontboss.py`, `server/frontcharges.py`): first a keg beside his device, which has to be shot, and he is not there yet; then the boss; at half of his health four Decurions; the boss until he is dead (video: about 0:05, 0:50, 3:05, 3:40). Where a Decurion came from lies a bomb
when he is dead. Carried into the container of one of the four devices (`s4804`, "shield breaker" in the model table) it sets that off: a warning, then an explosion (`ExplodeArea`: the client plays `warnEffect`
as long as `explodeDelay` says, and `explodeEffect` when `active` changes). If the Bracus stands there at that moment his shield is gone. He goes from one device to the next, over the points of the script.
Ours: three seconds of warning, nine metres, eight seconds at each device, that everybody has bombs of his own and that one is there again when it was for nothing, which groups come when, and the
looks of keg (`s4404`), bomb (`o3951`) and explosion (`me20847`). Not done: the ship that brings enemies (`SpawnShip`).

**Beams** (`server/frontbeams.py`): a `LinkEffectMgrEntity` names two things by their keys. The client waits until both are there and takes the beam away when one of them dies
(`LinkEffectMgrEntity.UseWaitAttachDataSet`, `_OnEntityInDeathState`), so the server only says that there is one, and gives enemies the key that they have in the script.

## Different from live

| Here | Live |
|---|---|
| who is in a group without a prefab: three common soldiers of its race | not known |
| the race of such a group: what its name says, else that of everybody who is named in the fight if they are all of one, else that of the place | six fights of the Red Sea Rift with only Vex and two of the Icefield with only Hive follow from that; the texts that name a race agree ("Defeat Vex in the region.") |
| the next wave comes when two are left, at most nine at a time, at most twelve in a wave | not known |
| orbs, doors, mines and bombs are left out: except for the fights in "The tasks", a fight is won when its enemies are defeated | nearly every fight had a task, see "The tasks" |
| the boss is there at the beginning, and the waves come to his help; he dies, and it is over | not known |
| the reward of a small fight of the Red Sea Rift comes at once, its script has no chest | not known |
| the next small fight begins after 5 seconds | not known |
| everybody in the area shares a round, however many | everybody in the area shared it |
