# Elivagar

The raid with Ginunaga (200501), Zau'ul in Gladsheim (200502) and Njorun in Hvergelmir (200503); 200504 to 200506 are the harder forms. Each part is a
dungeon of its own. Ginunaga and Zau'ul are made from the videos. Njorun is still worked out from the level script ([strikes.md](strikes.md)).

## Ginunaga

`server/ginunaga.py`, tested by `tools/test_ginunaga.py`. **Not yet tried in a game** (2027-01-01).

Sources: [guide A](https://www.youtube.com/watch?v=4FTX_r0pMEQ&t=60s), [guide B](https://www.youtube.com/watch?v=xDHfDMYw6LA&t=40s): their transcripts, and of
guide A the pictures up to 1:40. "Client" is the level script, the tables and the scripts of the client.

| What | From |
|---|---|
| Four gates in the trench, with 2, 4, 4 and 4 candelabra. The Eye of Njorun goes from one to the next, as with Zau'ul | guides; the places: client |
| A candelabrum is locked until the marked Dream-drowned Incendior is dead | guide A 1:30, guide B 1:50 |
| At the gate: a Piercing champion and others, then three wishing runes. The Eye has to hit the right one | guide A 2:00, guide B 2:20; the champion: client |
| The right one of the first gate is in the cave on the left, later ones only above the brazier in the mirage | guide A 2:40, 4:40 |
| Who goes through an open gate first is in the mirage: one, two, then three of six. After the fourth gate everybody | guide A 3:01, 5:50 |
| The light of the brazier protects, and gets smaller. Outside of it there are layers, and ten of them kill. Purple orbs take them away | guide A 3:20, guide B 3:01; the buff 3090: client |
| A marked Dream Drowner leaves an orb for the brazier, and that burns longer | guide A 3:40, guide B 3:21 |
| With each gate another brazier burns, on the left or on the right, and a beam shows where | guide A 5:21, guide B 4:21 |
| The palace: a Piercing champion at its door, Spread champions inside, then the platform goes down to the chest | guide A 6:20, guide B 5:40 |
| The texts on the left and the messages | client (`temporary_raid2_1`, `gt02001` to `gt02051`) |

Ours, because nobody says it or live always had six:

- never more than half of the team is in the mirage, so somebody is left in the trench;
- **one player alone** does both halves one after the other: through the gate, one orb into the brazier, he sees the rune, and is back in the trench. He is
  told the rune on the left;
- how long a full brazier burns (180, 130 or 100 s for one, two or three, more players), that an orb fills half of it, how far its light reaches (6 to 20 m),
  a layer every 4 s, and that they go again in the light;
- a wrong rune costs 40 % of the health of who is within 8 m of the gate. The client has a text for it ("detonated by a wrong insertion"), not a number;
- how many enemies come, and who they are where the level script has only a place.

Missing: what only the harder form has (a buff that one has to fetch before one can touch the Eye, `RaidSeductionGiveBuffEntity`).

## Gladsheim: Zau'ul

`server/zauul.py`, tested by `tools/test_zauul.py`. **Not yet tried in a game** (2027-01-01).

Sources: [guide A](https://www.youtube.com/watch?v=4FTX_r0pMEQ&t=410s), [guide B](https://www.youtube.com/watch?v=xDHfDMYw6LA&t=378s),
[a whole fight](https://www.youtube.com/watch?v=YmW9l3qa5gg). "Client" is the level script, the tables and the scripts of the client.

| What | From |
|---|---|
| Somebody takes the Eye of Njorun in the middle and puts it into the first candelabrum. Then Zau'ul sets off | the whole fight, its beginning |
| He walks to the candelabrum with the Eye. He is there, and it is in it: everybody dies. It is on its way: nothing happens | guide B 7:20, 10:20 |
| Three red spots in front and one behind. All gone: he stands for a while, and enemies come | guide B 8:00; the spots and their health: client (`AngryBullWeakSpotNeo`) |
| Enemies, a Rapid-Fire champion, then the marked guardian. His death opens the next candelabrum | guide B 9:20; who stands where: client |
| The Eye is back 15 seconds after somebody has taken it, whoever has it then. It can be thrown to others | guide B 10:40 |
| From the second round on an Impact champion is in his way | guide B 11:00; the place: client |
| The round is south, north-west, north-east, south | client: where the three guardians stand |
| After the third time the Eye is thrown at him, and he falls into the baths | guide A 8:01, guide B 12:00 |
| There he can be hurt, on his back most of all | guide B 12:40; four times as much: client (`AngryBullJet`) |
| If he lives, it begins again, and he is faster. What he has lost stays lost | guide A 9:00, guide B 13:21 |

**Ours**, because live always had six players:

| | one player | two or three | four to six |
|---|---|---|---|
| his pace | 40 % | 60 % | 100 % (the client's 2.4 metres a second) |
| he stands | 20 s | 15 s | 10 s |
| time in the baths | 150 s | 90 s | 60 s |
| a fifth faster after each time in the baths | never | twice at most | each time |
| groups of enemies at once | 1 | 2 | 4 |

- At level 80 he has 3,007,881 health. The time in the baths counts with 10,000 damage a second for each player. **That number is our own estimate**, not measured.
- When he is at the Eye there are 5 seconds to take it out or to stop him. If it is taken he waits; if it comes back, the 5 seconds begin again.
- After everybody has died it goes on with the same candelabrum. On live the whole encounter begins again (guide B 7:41).
- Who carries the Eye and dies or leaves: it lies there for the rest of its 15 seconds.
- Who is down when the baths begin comes back in them, and who is down at their end comes back outside. Who has not jumped after 20 seconds is put in.
- The Eye counts as placed 3.5 metres from a candelabrum, and as caught 2.5 metres from a player.
- The red bar at the top: the client knows him and the candelabrum (`bossEntityID`, `candlelabrumID` of `RaidSeductionDataEntity`), but asks the server for the
  way between them (`Navigate.RequestNavPath`, a number and the two places; the answer is `Navigate.OnRequestNavPath` with the number and a list of ways).
  The length of the first answer is the whole bar. We answer with what is left of his way. Not yet seen in a game.

Not done: his charge in the baths (`MS_Centurion_Angrybull_CrashTest`, guide B 13:01), and of the harder form the runes, the buff for two players and the 18
places where one may catch the Eye: it goes by the rules above.
