# Elivagar

The raid with Ginunaga (200501), Zau'ul in Gladsheim (200502) and Njorun in Hvergelmir (200503); 200504 to 200506 are the harder forms. Each part is a
dungeon of its own. All three are made from the videos.

## Ginunaga

`server/ginunaga.py`, tested by `tools/test_ginunaga.py`. Played in a real game on 2027-01-02 by one player, whose enemies the server killed: from the first gate to the end, without an error.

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

`server/zauul.py`, tested by `tools/test_zauul.py`. Played in a real game on 2027-01-02 by one player, whose enemies the server killed: the three candelabra, his stand without the red spots, the baths and his death, without an
error. Not seen: his whole way to a candelabrum (only its first metres), and what happens when he gets there.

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

## Hvergelmir: Njorun

`server/njorun.py`, tested by `tools/test_njorun.py`. Played in a real game on 2027-01-02 by one player, whose enemies the server killed: the brazier, the three runes, the slide, her flower and her death, without an error. Not seen: the
illusion, which needs two.

Sources: [guide A, 9:45](https://www.youtube.com/watch?v=4FTX_r0pMEQ&t=585s), [guide B, 14:00](https://www.youtube.com/watch?v=xDHfDMYw6LA&t=840s),
[guide C, 3:00 to 31:00](https://www.youtube.com/watch?v=Pv6MQ_5gDXE&t=180s) (only this fight, in its harder form); only their transcripts.
There is a [whole fight](https://www.youtube.com/watch?v=ea08NzlCNTg), too: not seen, YouTube refused the download on 2027-01-01 (403). "Client" is the level script, the tables and the scripts of the client.

| What | From |
|---|---|
| Six plates, three on each side, and everybody has to stand on one. The side says which team one is in | guide A 9:45, guide B 14:40; the plates: client |
| One room has the brazier: layers outside of its light, ten kill. Snipers and the two tentacles; when these are gone an orb lies there. In the brazier it brings the rune, the Piercing champion and others | guide A 10:40, guide B 15:42 to 18:00, guide C 5:27 to 6:20, 26:20 |
| The next orb makes the brazier full again. It comes from the champion | guide C 7:40 |
| War Beasts at the sides and Centurions with cannons | guide C 7:21; the places: client |
| In the other room the Rapid-Fire champion leaves an orb. It is small until the rune is there, then big. Who goes into it is alone, and sees the rune of the candelabrum where another one stands with the Eye | guide A 11:01 to 12:01, guide B 20:01 to 21:41, guide C 12:00 |
| The harder form: that one sees the rune only while standing in a light, and has to go from light to light | guide C 12:21 to 13:00; the three places: client |
| Three of six candelabra are right. A wrong one kills who reads the runes in the illusion, and there is another rune then. What already burns stays | guide C 9:41 to 10:20 (A 12:01 and B 22:21 only say that it kills) |
| Then the teams do the other part. Here the rooms change and not the players: the level script has both sets of things in both rooms | guide B 15:01; client |
| Two tentacles in a room, one with a blue and one with a red eye. The blue one first, then the other one turns blue. Who shoots a red one dies | guide A 10:21, guide B 16:20 |
| The health of an eye is a share of that of the tentacle (0.0052), and the tentacle itself is not hurt | client (`MonsterWeakSpotData`) |
| A slide with six tentacles. Each costs 70 % of the health, for each player at most once in 2 s (ours: the client reports the same one again after 0.5 s) | guide A 12:41, guide B 23:01; `damageRatio`: client |
| Njorun fights in the hall and can be hurt already. Domes of light take the layers away | guide A 13:00, guide B 23:41 |
| Her nine tentacles, blue eyes first. Then she pulls everybody to the middle, and then she can be hurt | guide A 13:40 to 14:22, guide B 24:40 to 25:42 |
| Nearly dead she screams, and for a moment nothing hurts her | guide A 14:41, guide B 26:01 |
| If she lives after that, it goes on in the rooms | guide A 14:22, guide B 26:20 |

Ours:

- **one player alone** does one half and not two: first the room with the brazier, then he sees the rune for 6 s and is in the other room. The fire waits for him;
- who has nobody in the illusion, because he is alone in his room, reads on the left which rune the candelabrum has;
- without anybody in the illusion a wrong candelabrum kills who ignites it;
- in the harder form one of the three lights is lit at a time, for 12 s, and reaches 5 m;
- how long the brazier burns (240, 200 or 150 s for one, two or three, more players), how many enemies come and how often, and how far the light reaches;
- that there is one clock for both rooms. In live the other room seems to have one of its own (guide B 18:21);
- four of the nine eyes are blue at first, she pulls from 25 m and that costs 30 %, and she can be hurt for 150, 90 or 60 s;
- the health at which she screams (10 %), and that she stays from then on;
- which eyes the two tentacles of a room have: 3 and 5, after the names of their parts.

Her dives (guide C 17:40 to 20:21): she goes down, comes up where most of the players were, and a shock wave follows; three times, then her tentacles. Ours are the
seconds, its reach (14 m) and what it costs (half of the health).

Missing: the scene at the beginning. Her own skills: the client's tables only name passive ones (`PS_GH2_Ahamkara_01`), and the data of the others is not among the
tables we have. So there are no green and black circles on the ground yet (guide C 18:21: they burst a moment later, often near players and near the domes), and the
shock wave has no picture of its own. After the pull she comes up in the middle and not at the one of the three platforms that has no rocks (22:00). Missing from the
harder form: the aura of who ignites the brazier, which takes shields from enemies and hurts players near it (guide C 8:22).
