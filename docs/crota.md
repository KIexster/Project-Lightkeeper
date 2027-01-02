# Crota's End, the raid (200601 to 200608)

One dungeon for each part, 200605 to 200608 are the harder form ("Another Calamity"). We have no recording of the traffic, but videos exist: the list is in
[issue 358](https://github.com/KIexster/Project-Lightkeeper/issues/358). The server runs each as a list of fights
(`missions.plan`); the Abyss, the Bridge and Crota have a course of their own (`server/crota.py`). Raids are for a team, and one player can do it alone (docs/crew.md has the team).

## The Abyss (200601 and 200605)
- **The way**: the hall above with its first fights, then down (he would fall for a kilometre), 16 lanterns (`HiveLamp`, `Hive光能灯笼1` to `16`), the
  bridge and the door at the end. A lantern lights up on arrival, and its enemies come.
- **The five altars**. Take the Chalice at the marker, let it fill (15 seconds) and place it on the podium, then approach the marked lantern.
  One member can do this for everyone. Death or leaving during the fill frees it for another player. The server sends
  `afterActiveAltarNum` at the lantern. Once it is placed it counts for the team, even if the carrier dies on the way.
  We chose lamps 1, 4, 8, 12 and 14 in both forms. The script has podiums at 1, 4 to 8, 10 to 12, 14 and 16; the one at 16 is beside the last plate,
  where a team can leave the Chalice ([3:46](https://www.youtube.com/watch?v=5_eodwoVrUU&t=226s)), and has neither champion nor runes in either form.
- **Champions (normal)**. None at the first podium, then two Rapid-Fire, then two Spread ([3:14](https://www.youtube.com/watch?v=5_eodwoVrUU&t=194s)), and the roster
  has just these four. Each has a place near his podium (`刷怪笼-勇士4` to `14`). He locks it: the client has the message "The Podium has been locked. Defeat the
  combatants to unlock it." (gt02076), and the script an effect for closed and one for released at just these podiums (`领奖台封闭特效`, `领奖台解除特效`). The harder
  form has its Knights at these places, and its champions stay where the general plan puts them.
- **The podium** (`HiveLightAltar`). The client shows its button ("Place Chalice", InteractData 201) only to the one who carries the Chalice, and not while
  one stands on it (`placeChaliceEntityID`). Live the Chalice is filled, handed on ("Wait for the Chalice to fill, then give it to an ally."), and the other one
  places it. Ours: one player alone places the full Chalice himself and is Enlightened by that; the button comes when the Chalice is full or somebody has its
  light already; the Chalice lies 3 metres from each podium, so nobody has to carry it all the way; where there are runes (harder form) nobody has to place it yet.
  Each stop uses the same underground Chalice at a new position. After four minutes the course can proceed without
  finishing that stop, with no point sent.
- **Hard rune targets**. Starting at the second altar, charge the Chalice and shoot the marked runes. If another
  player is standing, the Enlightened player leaves the shooting to them. A lone survivor can do both jobs.
  The hard map supplies the groups of three, three, four and five targets. Locally each group has two decoys.
  Only the Enlightened reader gets the marks until they fall or leave. A wrong shot is safe to retry. Each puzzle uses the
  map's Chalice Guardian at the matching numbered spawn. Break all marked runes to take away the Knight's
  immunity, then kill it to advance. Which sites to use and the order of charge, runes and fight are local choices.
- **From the client**: the places of the lanterns and the respawn points, the groups (`刷怪笼N-...` belongs to lantern N, the others to the last one),
  and how many of each kind there are. The general plan left out 134 normal and 10 elite Thralls, because no group says that they are in it.
- **Ours**: how the Thralls are divided among the lanterns, that a lantern lights up at once, that he is put down there, and that the bridge is
  there when everybody is dead.
- **The first hall**: who stands on the plate for 20 seconds (ours) lets the bridge grow, and at its end a pad throws him into the shaft.
- **Darkness**. From the first lantern on, reach the next lamp within 60 seconds or the team falls back to its current
  checkpoint. Each attempt gets a fresh minute. Weight of Darkness slows walking and sprinting between lamps.
  A 20% penalty is our choice. The client gets it separately from equipment bonuses. Required fights and Chalice pickups
  have their own pacing. The last wave opens the exit door and brings up the bridge.
- **The last plate** (`crota.Throne`). An Enlightened player gives his light to it ("Submit Enlightenment", InteractData 203; the client shows that button only
  with the buff 2790), the bridge grows, and then enemies stop it until they are dead ([3:41](https://www.youtube.com/watch?v=5_eodwoVrUU&t=221s), harder form
  [9:37](https://www.youtube.com/watch?v=dVvSBWIhogE&t=577s)). The Chalice can be left on the podium beside the plate. Ours: 40 seconds for the bridge, that it stops
  once, at the half, and that the Knights of the last fight are those who stop it (harder form: its two Spread champions, too).
- **Not done**: placing the Chalice after the runes (harder form), carrying one Chalice all the way, and suppressing abilities in darkness.
- **The hidden chest** (`crota.Secret`, both forms): along the wall on the left there is a door, and the chest is behind it
  ([1:42](https://www.youtube.com/watch?v=5_eodwoVrUU&t=102s)). The level script has both (`模型门`, `隐藏宝箱`), near the sixth lantern. It gives no items, but
  Triumph 17029, which waits for the button 196 in this space, and that gives a chat emote. Each player opens it for himself. Ours: the door opens when
  somebody is within 6 metres; the script gives it no button.

## The Bridge (200602 and 200606)

Like the normal mode of the live game, after [a run of it on YouTube](https://www.youtube.com/watch?v=5_eodwoVrUU) (the times are from there; the whole list is in issue 358).
Code: `crota.crossing` (the steps), `crota.Totems`, `deathsingers.Crossing` and `deathsingers.Gatekeepers`.

1. **The near bank.** Its waves, then 20 seconds on the plate (ours), and the bridge grows. Then somebody has to stay on the
   plate (5:08), on this side or over there (`moreUnitPosList` of the plate; "start getting off their plates" in the other guide, 17:09). If nobody does the bridge goes, piece
   by piece, and who is on it falls. It comes again from where it was (`deathsingers.Plate`). The guides only say that somebody has to
   stay; that it goes back bit by bit is from the client (`HiveGroupBridge.DoChangeShaderLogic`, `leaveActiveTime`). How fast is ours: 10 seconds. For who is alone, or the only one on his feet, it stays.
2. **The swords.** A bearer comes, one for each player who can carry a sword (*负剑者* in the script), and leaves his sword where he dies. With the light of the
   Chalice one takes it and carries it across (6:51). Over there a Gatekeeper comes for it, whom only a sword hurts: two heavy or four light blows (ours). Then it
   goes on a pedestal, in this mode on any (5:49). Live: five swords. Ours: as many as there are players, five at most, and **two for one player alone**.
   If nobody takes it for 90 seconds the sword lies where the script has the bearer, as he may have died where nobody gets to (ours).
3. **Who comes over alive**: with a sword, with the Chalice or Enlightened (6:30). Who does not falls back to the near checkpoint. The line is the middle between the two
   checkpoints (ours). Who has been over there may stay there without light, until he goes back over the middle.
4. **The totems** (4:48). An Annihilator Knight walks to the nearest totem. When he is there, its clock runs for 12 seconds (`countdown` in the script), and
   then the whole team dies, unless somebody has killed him before. The client shows the clock, the ring and the warning by itself (`HiveAnnihilationTotems`: ACTIVE, `enterTimestamp`,
   `leaveTimestamp`, `leftTime`). With a team one comes every 45 seconds; alone one comes with each bearer, and no other, as nobody could stop him from over there (ours).
   But in hidden games (2027-01-01) the host, and so also one player alone, never saw that warning, and the second player always did, wherever the two stood. Both clients
   get the same bytes at the same moment; why the host's client shows nothing is not known. So the whole team has a line on the left with the same clock,
   "A Knight is at a totem! Kill him." (ours, `Totems.warn`), for the totem that kills first. No other line covers it meanwhile. The client does not show a
   line again by itself when the newer one goes, so the one before is sent again, here and after the Oversoul.
   At the far totems only those stop who come from there; the script has places for more.
5. **Two Spread champions** (7:31), where the script has places for them (`刷怪笼-对面左勇士2`, `右`). The roster has four of them; the other two stay on the near bank.
6. **The last Gatekeepers** (7:31). The Chalice stands at the back. Who touches it makes the whole team Enlightened, everybody can take a sword from a pedestal, and two
   Gatekeepers have to die by them. Then the encounter is over (7:55). The other fights of the far bank come before the two champions; until 2027-01-01 they came
   after the Gatekeepers, and with them those of the passage, so nobody could win without going through it.
7. **The hidden chest** (7:55 to 9:04, `crota.Passage`), after the reward and "STAY". On the left is "Explore to receive an additional reward." (the client's text).
   Two players stand on the two sides of the door at the back. One lifts the Chalice behind it; when it is full another takes it from him, and he is Enlightened and
   can go through a green wall (`过滤门`, `canPassBuffID` 2790). Behind each of the two walls a Shrieker wakes up, and when it is dead the wall is gone. Thralls are in
   there, too, as in the pictures of the video at 8:30. The Chalice goes onto the podium at the end, and then the chest is there: Triumph 17030 and its emote.
   Ours: one player alone opens the door, and has the light himself when the Chalice is full; a full Chalice stays in one's hands; the client leaves after 10 minutes instead of 100 seconds.

Who dies with a sword loses it: it lies again where the script has the bearer, and its Gatekeeper waits. After 30 minutes it goes on without the swords, so that nobody is stuck (ours).

**The harder form (200606): a symbol on each sword** (`server/swordsigns.py`), after [this guide](https://www.youtube.com/watch?v=dVvSBWIhogE&t=807s) (13:27 to
17:42). A bearer has a symbol over his head, and it goes when he dies. His sword belongs on the pedestal over there with the same symbol. First one
bearer comes, then two at a time, and only one of the two has the symbol of a pedestal. Who carries the sword of the other one dies when he crosses the bridge.

- **From the level script**: one bearer and then four pairs (`负剑者2-1` and `2-2` to `5-2`), the symbol of each (`HiveCollectRune`), and five pedestals (`HiveSwordAltar`).
- **From the client**: a symbol with `onlyCanSeeOnMonster` and the bearer as `carryOwnerID` hangs over his head. A pedestal shows its `runeIndex` from 60 metres, so
  nobody on the near side can see it, and it has the button itself, from 3 metres (the buttons of the normal form, `存储交互物`, reach 2).
- **Ours**: only as many pedestals have a symbol as there are swords to come. The next round begins when the sword is in its place, and then the other bearer and
  his sword go. Nobody gets stuck: who has died with the wrong sword finds only the right bearer there. Alone one has two rounds, so one pair.

The script of the harder form says nothing of the Knights for the totems; they come where the bearers come.

SpaceData starts over 1100 metres below the near plate, and on hard the general course visits the far bank first: both have a course of their own.

## Ir Yut (200603 and 200607)
- Both level scripts place two phantoms to her left and right. Only the list of the harder form (200607) has
  the two `Wizard_Hive_Incarnation`; in the normal form they come from the level script. The general plan put them in an earlier fight.
- **How it goes** (`deathsingers.Rounds`, both forms), after a [whole run](https://www.youtube.com/watch?v=ikcYHWmbN-Q&t=2070s) in the normal form and two
  guides ([31:12](https://www.youtube.com/watch?v=dVvSBWIhogE&t=1872s), [11:22](https://www.youtube.com/watch?v=r_6nHJKGqe8&t=682s)):
  1. When the Wizards of the choir are dead, she can be hurt for some time. In the preview pictures of the run (one each 10 seconds) "Defeat Ir Yut." stands on
     the left in four of them, 34:50 to 35:20, and no longer at 35:30. So it takes 30 to 50 seconds; here it is 40.
  2. At about half health two shades come and protect her. In the run one hears "Shadows" at 35:03, and at 35:00 her bar is at about a half. The time goes on
     meanwhile: the guide says to kill them as quickly as possible for that reason.
  3. When the time is over, she summons the Shield Singers again, and she keeps her health. First come two Shinka Zealots (the line on the left says so, and
     [11:20](https://www.youtube.com/watch?v=5_eodwoVrUU&t=680s)), then the runes, the swords and the Wizards, from the Chalice on. The gate stays open.
  4. That goes on until she is dead: so say the guide to "Another Calamity" ([11:43](https://www.youtube.com/watch?v=r_6nHJKGqe8&t=703s)) and the one to the
     normal form (11:20). The fan wiki (docs/raids.md) said that the team dies after the second time. The page could not be read again on 2027-01-01, and the
     client has no line for it, so here it does not.
- **From the client**: its lines for all of it, `MessageData` gt02060 to gt02063 ("The Shield Singers' song has abated. Ir Yut is about to become vulnerable.",
  "Ir Yut is vulnerable.", "Ir Yut summons shades to protect her.", "Ir Yut summons the Shield Singers again.").
- **Ours**: who is alone has 120 seconds, two have 60. That the shades come once, at exactly half health. A room in which somebody stands when she sings again stays
  open, and no Wizard comes there. After half an hour the choir is silent by itself, so that nobody is stuck.

### The runes, the locks and the choir (200603 and 200607, `server/deathsingers.py`)

**Normal form (200603)**, as a live run shows it (https://www.youtube.com/watch?v=5_eodwoVrUU): Knights with runes come on both sides, each rune opens the
matching symbol, one after the other is fine, and then the gate to the Chalice opens (9:11). After that runes open the doors of three Wizards, whom
Enlightened players kill with swords (10:11), and then Ir Yut can be hurt. Its enemy list (`DungeonMonstersData`) leaves the Knights and the bearers out, so
they come from the level script. That has one rune at each of the four chains of the gate, where the harder form has three, and one at each room. So here the
four runes at the gate are all different and show from the start, and each Knight brings one of those that are left.

**Three rooms at once** (both forms): three Knights with runes, three swords, three Wizards
([10:11](https://www.youtube.com/watch?v=5_eodwoVrUU&t=611s), [25:41](https://www.youtube.com/watch?v=dVvSBWIhogE&t=1541s)). In the harder form the first open
door begins the Deathsong, and ten seconds later all three Wizards have to be dead, or the team dies
([11:00](https://www.youtube.com/watch?v=r_6nHJKGqe8&t=660s)). The client has the line for it, gt02064 "The Shield Singers chant the Deathsong.", and its
objective of that name exists only for the harder form. A player cannot have a rune and a sword there, so each room needs two.
- **Ours**: with fewer than six players fewer rooms at once in the harder form (four: two, then one; two or three: one after the other, without the clock). In the normal
  form as many as there are players, up to three. After a Deathsong the same rooms are shut again; the live game may begin from further back. If so many leave
  that two players for each room are no longer there, the clock does not start, and if only those with a sword are left, one of the swords goes.
  In the live game a rune can be at two doors; here it is at one.

**Ours in both forms**: at the gate one Knight after the other, and a line on the left of the screen that tells each player what to do next.
A line of his own has a node that begins with `own` (`lines.ALONE`); every other line of the host goes to all (`Crew.set`), so it is sent to the host only.
**Missing**: the Knights at the gate at the same time, and the Shriekers and the short time there that the guide to the harder form tells of (8:46).

**Harder form (200607)**: its list has the seven Knights with runes and the six bearers of swords. It was
played in the game on 2026-12-30: the Chalice, the swords and the blows with real taps, the locks partly; a script moved the player and killed the Knights and bearers.

- **The order** (videos and wiki): a Knight leaves a rune, the rune opens the lock of the Chalice, then runes open rooms with Wizards of the choir, whom
  somebody with a sword kills. After three Wizards Ir Yut can be hurt.
- **From the level script**: the gate of the Chalice (four chains, seven doors) and seven rooms, each with a chain, a door and a Wizard (`NoAttack`, buff 3018).
  In the harder form there are three runes at each chain (`HiveRuneDestructible`), in the normal form one.
- **From the client**: a rune cannot be taken by somebody who holds a sword or has another rune (`HiveCollectRune._InteractCondition`), a sword not by somebody
  with a rune (`Dungeon3InteractWeaponCondition`), and only who is Enlightened sees the button of a sword.
- **The runes at the locks need a model** (`charid`) that the level script does not name. Without one `Destructible.InitLogic` fails, and the client does not show them. Ours
  is `s3127`, an empty one: the rune itself is an effect.
- **Ours**: a mark shows the right
  rune at the lock. A wrong one costs nothing. Which rooms, which Knight and which rune are random. Four light blows or two heavy ones kill a Wizard. The button
  of the rune (84), as the client has no number for it. After half an hour it goes on without the choir.

## Crota (200604)
- **The order**: his guards in the hall, Crota with the Oversoul, then the inner arena, and Crota once more. The
  general plan had him last, but in the hall. The chest is in the inner arena, and the level script has eight respawn points on the way there (six in
  the harder form), so the end must be there.
- **When he goes**: with 15 % of his bar left. Measured in the small preview pictures of three videos of the live game, all between 15 and 16.5 %:
  [5_eodwoVrUU](https://www.youtube.com/watch?v=5_eodwoVrUU&t=971s), [r_6nHJKGqe8](https://www.youtube.com/watch?v=r_6nHJKGqe8&t=1026s) and
  [ikcYHWmbN-Q](https://www.youtube.com/watch?v=ikcYHWmbN-Q&t=3058s). In the last fight he has 22 to 35 % again: he has eaten some of the Thralls. It was half before, a guess.
- **Ours**: that the player is put into the inner arena.
- **The way inside is not done.** Of the eight points at least three have no ground ((-87,203,249), (-77,207,324) and (-84,206,340), measured in the
  game): what one walks on there, or what carries one across, is not there yet. So the player is put at the last one, beside the arena.
- **The Oversoul** (`server/oversoul.py`) comes behind him while he can be hurt, with the client's own line "The Oversoul has appeared."
  Only the Enlightened can hurt it. If it is still there at the end, the team dies ([16:45](https://www.youtube.com/watch?v=r_6nHJKGqe8&t=1005s)).
  If he flees before that, it does not matter ([15:44](https://www.youtube.com/watch?v=5_eodwoVrUU&t=944s)).
  - **From the preview pictures** (one each 10 seconds): the line counts down. It says 20 and then 10 in two videos, and 23 is the highest seen. Ten seconds
    before the "20" it is not there. So it takes 23 to 30 seconds, and it comes within some 10 seconds after the shield has broken.
  - **From the client**: it shows the line (`MessageData` gt02074) for 30 seconds, measured in the game: still there after 29.0, gone after 30.2. So 30 it is.
    Live has the number beside it; `ShowTipsByMessageID` shows only the text, so here it is the clock of the line on the left. The text stays for its 30 seconds,
    also when the Oversoul is dead before.
  - **Ours**: 5 seconds until it comes, and that his shield is up again when its time is over (35 seconds). One player alone has 60: his light is gone with the sword, so he has to fill the Chalice first.
    Crota's shield stays down until he has killed it, and then the 35 seconds to hurt him begin again.
    The line on the left, which says whether one can hurt it, and for how long it is still there.

### His shield and the swords (`crota.Duel`)
What we have are two videos of the live game, read by their automatic subtitles (2026-12-29), and a fan
wiki: [a guide to "Another Calamity"](https://www.youtube.com/watch?v=r_6nHJKGqe8&t=742s), [a whole run in normal mode](https://www.youtube.com/watch?v=ikcYHWmbN-Q&t=2416s)
and the raid page of [NamuWiki](https://en.namu.wiki/w/%EB%8D%B0%EC%8A%A4%ED%8B%B0%EB%8B%88%20%EB%9D%BC%EC%9D%B4%EC%A7%95/%EB%A0%88%EC%9D%B4%EB%93%9C) (as of 2026-11-19). In our own words:
1. Crota comes when somebody touches the large crystal in front of the room.
2. One takes the chalice below. It changes hands only in a pool of light: the first is left by the champion above, later ones by marked enemies below. Who
   hands it on is "Enlightened". Only they can go through the large portal.
3. Behind it are some jumps, and on the last platform the Knight with the sword. The others kill two champions and two Ogres. Before a clock runs out, two who
   are "Enlightened" light the pillars beside the portal, which opens the way back. Of its three doors one is right, and only those outside see which.
4. Who has the sword walks up to Crota, and the **clash** begins: the attack button, again and again, until the bar is full (normal mode, 41:42). The others help
   by shooting at Crota's sword (guide, 15:18). Whoever loses the clash is hit (wiki).
5. When it is won Crota kneels, and the sword cuts his shield until it is used up. **That takes two swords**: the guide says so for "Another Calamity"
   (16:03). In the normal run it sounds like two as well (45:00 to 50:39). A lost sword only costs time.
6. Now normal weapons hurt him. The Oversoul appears, only the "Enlightened" can shoot it, and if it stays the team dies (guide, 16:33).
7. At a mark in his health he flees through the portal, which stays open. Behind it are four floating Thralls. He heals himself from them, so they have to die
   first. Then he fights on himself, on a clock (guide, 17:05). The wiki calls him the Oversoul there.

**The picture** (looked at on 2026-12-29). In the guide (15:24 to 15:31) the sword bearer walks up to Crota, both swing, and the clash is on the screen. No other
button is seen before it, but the picture does not show whether coming close is enough or their own swing starts it. The bar begins at about the middle and the
clash lasts at least 5 seconds; both recordings are cut before its end. In the normal run (50:39 to 50:44) one clash is seen from the side, and Crota can be hurt after it.

**What the client has for it.** The clash is a skill of the player: 2102, one of the four that the form with the sword has (`ReplaceSkills` of 10040). No button of
the client starts it, so the server does, with a `CMD_START` in `SkillLite.HandleTotalSkillLiteEventFromRPC`. The skill opens the screen by itself
(`RaidHiveCrotaDataEntity.ShowCrotaQTEUI`: `CrotaQTEMainUIProxy` after 1.5 seconds, closed 15 seconds later). The server cannot call `ShowCrotaQTEUI`: the client
answers "Cannot Find RPC Call Method". It tells the server `CrotaQTEStart`, `CrotaQTESuccess` and `CrotaQTEFail`. The fire button counts as the button to press
(`CommonFunction.ComFire`). `HiveCrotaMiscEnum` names three buffs of the clash: 2994 at its start, 3151 when won, 3143 when lost. We do not give them.

**Open: how the server ends the clash.** Seen in the game: the client reports the win at once, but keeps the screen open and the sword away until about 17 seconds
after the start of the clash, when its own timer closes the screen. So Crota kneels until then. Three tries to close it earlier did nothing:
1. a buff on the player (3035, which `SkillEvent5136` checks for), and `CMD_CLEAR` (15) for the skill
2. `CMD_END` (11) for the skill
3. `CmdFireEnd` (5) as an update of the skill, and `CMD_SKILL_EVENT` (23) with event 5136 (won) or 5137 (lost), then 5135, which closes the screen

The last one is the most promising. For a skill that the server has started the client waits for its events from the server
(`LogicEventComponent.TriggerSkillEventByServer`), but it never got as far as the event: it answered `KeyError 1`, because the data of the event was incomplete.
The message was `{203: [[number of the skill, 5136]], 206: player, 205: {0: 17, 12: "", 13: {}}}`; class 17 (`EvArgLiteEventTimelineCMD`) also wants 1 (attacker) and
2 (victim). That has not been tried.

**What follows from it.** After a clash the client starts no blow of the sword, not even in the 12 seconds after its screen had closed (seen in the game). In the live
game the player cuts the shield while Crota kneels. Here the won clash itself takes what a sword takes, and the sword is used up 2.5 seconds after it. Crota kneels until
the client has closed the screen (`Duel.wake`), because the player cannot do anything before that, and the time without his shield is counted from there.

**The fire button.** The sword puts one of its skills (2120) on slot 0, which is the player's own fire button. `strikes.skills` used to empty that slot when the sword
was gone, so the player could never shoot again. Now the player gets back what was on the buttons before.

When the server takes the sword away while the button is held down, the client reports `AttributeError ... GetSkillPhaseByGesture` once, and goes on.

In *Destiny 2* ([Shacknews](https://www.shacknews.com/article/136793/crotas-end-raid-guide-destiny-2)) the swords break the shield, too, but with blows.

| From the client | Ours |
|---|---|
| eight swords in the level script (`InteractWeaponEntity`, prefab `CrotaSwordRelic`): six side by side in the hall, two named "test", one of these in the inner arena | that only the one in the inner arena is used, and that it lies where the bearer dies |
| the sword bearer (`负剑者`, `CE_Hive_Knight_Cleaver_Head`) is only in the inner arena, once in the roster | that he leaves his sword where he dies, and comes again for each sword |
| the form with the sword: `SkillLiteTransformData` 10040, weapon `o1040`, light blow 2100, heavy blow 2101 | four light blows or two heavy ones use up a sword. On somebody else, or on him without a shield, a blow costs what a common soldier has, a heavy one twice that |
| how large the shield is: `initMaxShieldRatio` 1.4 of `CE_Crota`, times `baseShield` of a boss (`MonsterLevelGrowthData`) | that nothing but a sword takes anything from it, and that it is back after 30 seconds with another sword |
| (videos) the clash when one is close to him, two swords, that he kneels, that a used up sword disappears | that being close is enough, that "close" is 6 metres, that he kneels until the client has closed the screen of the clash, and that after a lost clash there is a pause of 5 seconds |

- **Only who is "Enlightened" (buff 2790) sees a button at a sword.** Things can ask for a buff (`conditionBuffList`, `InteractEntity.__IsPassBuffCondition`),
  and the raid asks for this one. Outside it comes from the chalice, inside with the sword. It goes with the sword.
- **The chalice, for one player** (`crota.Chalice`): it charges in his hands for 15 seconds, then he is "Enlightened" and it is back at its place. In the live game
  somebody else has to take it from him, in a pool of light, and it kills who holds it too long. How fast it charges is ours.
- Who dies with the sword in his hands loses it, and the next one lies there. So one player alone cannot get stuck.
- He fights on behind his shield. `strikes.protect` would stop him, so only `protectedParts` is set.
- **The way behind the portal** (`crota.Portal`). The portal, its three doors, the bridges to them, the arrival point and the runes (`HiveRuneIndexMap`) are
  from the level script and the client. Who is "Enlightened" goes in and meets four enemies with guns and the Knight. With his sword in hand the
  bridges grow, and only the right door has a marker. A wrong door, or a fall, leads back to the arrival point.
  The first entry starts a shared countdown. On timeout everyone still inside returns to the hall for another attempt.
  A sword left inside is lost. A sword already outside stays with its carrier. The 90 seconds are a local choice.
  There are still no pillars to light or jumps on the way. The marker replaces those outside who see the rune.
- **The end** (`crota.meal`). Four Thralls float around him. Every 10 seconds, from 30 seconds on, he eats one that is still alive, which gives him 5 % of his
  health. The Thralls and their places are from the level script, that he heals himself from them is from the videos, and the numbers are ours. He has no shield there.
- **Not as in the live game, yet:** nobody can help in a clash.

## Passing the Chalice

A teammate within three metres can take a full Chalice. The outgoing carrier becomes
Enlightened right away. A nearby teammate has five seconds to take it at full charge.
Otherwise the automatic return still applies (15 seconds in total when alone).
On the way to an Abyss lantern the new carrier keeps the Chalice until death, departure
or arrival. In the other encounters the new carrier starts charging it again. Range and
timing are local choices. The client button still needs a two-player check.

## What the client knows of it (Client/Addons/RaidHive)
- **Countdowns and counters** at the top of the screen (`RaidHiveCrotaTopUI`), from properties of `RaidHiveCrotaDataEntity`. Only the Abyss altar counter is set here.
  - the Abyss: until the darkness kills (`darknessWipeOutStartTime`, `darknessWipeOutConfCountDown`), and five points for `afterActiveAltarNum`
  - the Bridge: `UpdateDungeon2CountDown`; the Deathsingers: `UpdateDungeon3LogicInfo`
  - Crota: the runes of the doors in the ping menu (`dungeon4AllRuneIndexList`). We have found nothing there for the Oversoul, which has a class of its own
    (`HiveCrotaOverSoul`) with two effects.
- `HiveLamp`: `CHARGING` (8192) is dark, `CHARGE_END` (12288) is lit, `CHARGE_WARNING` (16384) is about to go out, with an effect and a sound.
- `HiveChaliceOfLight`: `carryOwnerID` says who has it. The buff "Light" adds up until it is "Engulfed in Light"; who is "Enlightened" can use a lantern.
  - **Who may take it** (`_InteractCondition`): not who carries it, is "Enlightened" (2790), is "Exhausted" (2901) or holds the sword. From somebody else
    only when their light (`chaliceBuffID`) has all its stacks. With `mustLightArea` both have to stand in the same pool of light.
  - So the light grows in the hands of the carrier. When it is full the client says so by itself (`ChaliceChargeEnd`, on `engulfedInLightBuffID`).
  - The properties: `carryOwnerID`, `chaliceBuffID`, `engulfedInLightBuffID`, `enlightenedBuffID`, `exhaustedLightBuffID`, `mustLightArea`.
    The client hangs the chalice over the carrier's head, with a sign, when `carryOwnerID` changes.
- `HiveExchangeLightArea`: a pool of light, 3 metres. The client notices by itself who stands in it (`SetInLightAreaState`).
- `HiveLamp` again: only who is "Enlightened" gets its button, and not while it is `CHARGING`. `enterChargingTime` and `enterChargeEndTime` drive its colours.
- `HiveLightAltar`: the chalice stands on it (`placeChaliceEntityID`). Only who has "Light" can put it there.
- `HiveGroupBridge`: grows from `beginChangeProgress` in `maxChangeTime` seconds after `enterActiveTime`, and goes back after `leaveActiveTime`.
- `Status_state` is made of sections of four bits; each is a state of its own, so they can be added: 2 (ACTIVE), 80 (Openning), 256 (SHOW), 12288.
