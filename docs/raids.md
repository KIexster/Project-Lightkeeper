# The two raids, compared with the live game

"Live" is from the raid page of [NamuWiki](https://en.namu.wiki/w/%EB%8D%B0%EC%8A%A4%ED%8B%B0%EB%8B%88%20%EB%9D%BC%EC%9D%B4%EC%A7%95/%EB%A0%88%EC%9D%B4%EB%93%9C),
a fan wiki about this game (as of 2026-11-19), in our own words. A raid is for six players. Here one can play it alone, so each part needs a
way for one player, which should help less the more players there are. How the parts work is in [strikes.md](strikes.md) and [crota.md](crota.md).

## Gauntlet: Onslaught, the raid on the Eclipse Monolith (built from a video; a fan wiki calls it "Fall of the Great Spire")

| Part | Live | Missing here |
|---|---|---|
| Break In | three rounds: two consoles lower the bridge, two players cross with the key, take a Scorch Cannon and break one circuit breaker. In the third the other side has a console, too | one player can carry the key for everybody. The team returns automatically after the first two breakers. Teams must occupy both consoles together in all four pairs. Solo players can activate them in sequence. The original time limits are missing |
| The Menace Above | six power cells in three rounds. In each, two players go to control rooms through portals, and a passcode brings the others after them. A wrong passcode kills | The original time limits and splitting the team are missing. Locally the first correct half starts a 30-second clock. Expiry clears the partial code for a retry. Here one player steps into each active portal for the group. Six cells in three A/B rounds power a moving elevator. A wrong answer drops the standing team in either control room. The teaching gate is safe here |
| Issakis's Tabernacle | he lands on the platform left, then right, and kills who stands there. Two circuit breakers at each, and meanwhile his shock waves: low ones in the first round, higher ones in the second ([guide, 26:11 to 27:38](https://www.youtube.com/watch?v=R-v2oYW-b1I&t=1571s)). In the middle two Impact champions each open a portal. In each of the two rooms behind them a screen, guarded by a Servitor, shows one weak spot, and a long hall joins the rooms. When both are hit he opens ([guide, 27:40 to 30:20](https://www.youtube.com/watch?v=R-v2oYW-b1I&t=1660s), [Eclipse, 33:27 to 34:10](https://www.youtube.com/watch?v=KHZuWgxXDvw&t=2007s)); the level script has both rooms for both rounds, too. Hitting a wrong limb kills the team. After two failed tries the team dies | His jump and the wave itself cannot be seen: he goes and comes, and a line on the left warns of both. Ours: four seconds until he lands, eight metres around him, a wave every 12 seconds. Each of the two damage phases lasts up to 120 seconds locally. Remaining health carries over after the first window. Missing the second ends the attempt. Both rooms are there in both rounds, and both spots have to be hit, in any order. The team does not split: all go through one portal (left in the first round, right in the second), take the hall to the other room, and are brought out four seconds after its screen is free (ours). The screens are the game's own (`RaidHopeScreen`): `partStates` {number: 1} marks a part of him in orange. Each draws only its half, as one sees him from the front: left 1 arm, 2 tail, 5 to 7 the legs from front to rear, right 4, 3, 8 to 10, and on both 11 the back (found by trying 1 to 11 in the game). A line on the left says it in words, and in the arena both spots glow. His rockets in the meantime are missing. The Arc wave uses a warning and a height check |

**The harder form (200103, 200203, 200303)** runs on the same three files. Its level scripts are of the same places and have other names for some
things (`courses.Script.called`). Before, its steps were worked out by `missions.py` alone: no portals, no screens, and Issakis behind a wall.
**The shock waves of Issakis, harder form** (`tabernacle.ROW`): three right after each other each time, and tall ones from the first round on (first video
24:33-26:03, [the other one](https://www.youtube.com/watch?v=KHZuWgxXDvw) 31:00). Ours: 1.5 seconds from one to the next. A jump takes 1.05 seconds in the game,
so who is alone gets over all three without any ability. The line on the left counts them; it says
"Jump now!" 0.8 seconds before each wave (`AHEAD`, also in the normal form), as a jump is in the air from 0.1 to 1.05 seconds after the button. Who misses
all three loses 450 of 750 with our damage, so nobody dies of it with a full shield.

**The passcodes of The Menace Above, harder form** (`codes.py`, `nodes`). The client has all of it (`RaidHopePortalScreen`: `inHardMode`, `graphicTagShowTime`,
`randomGraphicTagIdx`, `loopShowDt`): the two parts of a sign appear one after the other, each on its own node below the big screen, two nodes at the gate
(`teachScreen`) and four in a control room, where the other two belong to the other room ([this video](https://www.youtube.com/watch?v=MoVkISMbXNk)
12:49-15:37). They have to be entered in that order; a right one too early, a wrong one or too long a wait after the first drops the team, also at the gate
([this one](https://www.youtube.com/watch?v=KHZuWgxXDvw) 19:07-20:54).

- Ours: two seconds from node to node, 30 seconds for the second part, and that the other room always enters its own in time, since here one team goes into both
  rooms, one after the other. So who is alone only has to keep to the order of his own two.
- **In the middle** there are two big screens and eight terminals, every part of a sign once. When those inside are done, those outside enter all four parts of the
  two signs there, again in the order of the nodes (first video 14:33-15:37, second 22:00-24:44), and the way to the others is free. Ours: here it comes once in
  each round, between the two rooms, and opens the way to the second one; 30 seconds from one part to the next, 60
  for somebody alone, as the hall is wide; who guards the terminals
  (`Z3-图案守卫怪1` to `4`): a Dreg and a Vandal each.
- **180 seconds** (`menace.Clock`) from the portal until the circuit breakers of the control room are gone, else the team dies (first video 12:29, second 25:09).
  The client shows it beside the objective (`timeLimit` and `showTimeLimit` of `Task.StartEtsTaskNode`), and the line of the passcode, which covers that one,
  has it, too. Both say since when (`st`), so who joins later or comes back sees what is really left. In rounds 2 and 3 our rooms have only the passcode, so it is for that. Ours: who is alone has 360; when it is over it begins again with the step
  where they are, and what was entered of a passcode is gone; those in the middle have the clock of their signs only.

**The Heavy Shanks of Break In.** The last fight has a large one and two Spread champions ([12:24](https://www.youtube.com/watch?v=R-v2oYW-b1I&t=744s)).
In the harder form these come in the second round, while two players are shut in, and nobody has to beat them there
([8:43-9:25](https://www.youtube.com/watch?v=MoVkISMbXNk&t=523s)). At the end there are two large ones, and champions
([18:06](https://www.youtube.com/watch?v=KHZuWgxXDvw&t=1086s)). That it is two champions there, too, and which of them stands where, is ours. In the video the two
large ones have a Void shield; here it is Void or Solar, as with all elites of this raid.

**The battery of Break In, harder form** (`breakin.Load`, from [this video](https://www.youtube.com/watch?v=MoVkISMbXNk) 1:33-5:44). After the bridge is
there somebody takes the battery in front of it across and puts it into the door in the middle of the other side, which then opens. Each second with it
is one more "Charged Up" (BuffInfo 2216, at most 10); with the eleventh he dies. Without it the number goes down again, so two take turns: the round button
beside its card puts it down. On the ground it must not stay for more than ten seconds (2585 and 2587 name ten), or the team dies. Who stands on an
altar of this side is charged, too. In each round there are two circuit breakers (the level script has six), so it takes two Scorch Cannons.

- Ours: one less each second; who is alone is charged by the battery only, and it may lie there as long as he needs: with two stops he is across in 36 seconds
  (walked with the keys). The altars need not be held while somebody crosses, since our whole team goes across. When he who
  carries it dies, it lies there for the others.
- **Shut in** (`breakin.Shut`, the same video 4:50-5:55): while the two circuit breakers of a round are to be destroyed, the door in the middle and the two at the
  sides are closed as soon as all who stand are inside. With the breakers gone they open. Ours: who comes back from the dead does so outside, and then the doors open
  again until he is in; and at the end the one in the middle opens, too (in the video only those at the sides), as the last fight is behind it.
- **Putting things down**: the client shows that button only if `InteractAvatar_transformID` is set, and then says `InteractAvatar.ExitTransform`. Before, nobody
  could put down a battery, also not in The Menace Above and in Lift Chase, and it was seen twice, in his hands and above its base.
  Who is in the air leaves it on the last ground that he had, who has died where his Ghost is. If nobody takes it for 90 seconds (ours), it is at its
  base again, so nobody can lose it for good.

**The blue orb of Issakis's Tabernacle, harder form** (`tabernacle.Orbs`, from [this video](https://www.youtube.com/watch?v=MoVkISMbXNk) 26:12-29:30 and
[this one](https://www.youtube.com/watch?v=KHZuWgxXDvw) 29:05-32:25). Two orbs lie in the arena from the first Scorch Cannons on. Who takes one has "Ether
Osmosis" (BuffInfo 2650) and can hurt the Overseers, which are protected from everybody else (2649). Then he is full of ether (2654) and can take neither
another orb nor a Scorch Cannon, and who has taken a cannon cannot take an orb either. The orb comes back. The level script has the places of the orbs, their
pedestals, and the Overseers: two at the side where the boss jumps to, five in the middle, two in each control room.

- From the videos: "10 or 15 seconds" for the orb (we take 15), a minute for what comes after. The client's table has no time for either.
- Ours: of the five in the middle two come in the first round and three in the second; the orb comes back after the 15 seconds; there is one in each control
  room, too, since our team goes there together and somebody alone has to go through both; who is alone never is full of ether; a bot can hurt the Overseers
  while somebody has the orb. The end of the work in a control room takes away what is left of the minute.

## Is each boss where one can see him?

Our test scripts hit without aiming, so they do not notice a boss behind a wall, as Issakis was. So on 2027-01-01 hidden games went to the fights of
each, and pictures were taken: from where the players come in, and from about 20 and 12 metres.

| Boss | Dungeon, step | Seen |
|---|---|---|
| Issakis | 200301, 30 | yes, since he stands at the floor effect in the middle. Before: no |
| Issakis, harder form | 200303, 30 | yes, since it runs on the same steps. Before: no |
| Za'ul | 200502, 62 | yes, from close by |
| Nijorun | 200503, 37 | yes |
| Ir Yût | 200603, 24 | yes |
| Crota | 200604, 23 and 26 | yes; at 23 a crystal stands between him and the place where one comes in |
| The Oversoul | 200604, 24 | yes, from 20 m; where one comes in there are crystals before it |
| Vognos | 210101, 11 | yes |
| Dehlgor | 210201, 20 | yes |
| Kalviks | 210301, 16 | yes, from the side; from the front he stands behind his cover |
| Labiks-2 | 210401, 15, 24 and 26 | yes, each time from the platform |
| Solrax and Sorgatt | 210501, 29 and 48 | yes |
| Motraks-2 | 210601, 4, 8 and 11 | yes. Below it hangs 5 m above its base since 2027-01-01 (the level script has it 38 m above, where its rail begins); not tried |
| Halimedron | 210801, 5 to 7 | yes in the upper arena (then step 16); since 2027-01-01 first in the lower one, not tried |
| Ogrom, first time | 210701, 8 | yes from the rim (then step 17); since 2027-01-01 one fights in the arena itself, not tried |
| Ogrom, second time | 210701, 14 | yes from the corridor (then step 30); now in the arena, not tried |
| Grogorsa | 210901, 48 | yes |
| Vanok | 300205, 24 | yes |
| Zephyrus | 300501, 18 | yes, from the side; where one comes in a pillar covers most of him |
| Tog'urk | 300601, 23 | yes |
| Ta'mol's phantom | 300701, 43 | yes |
| Ta'mol | 300701, 53 | yes, from 18 m; where one comes in, 82 m away and 24 m lower, the picture shows only his marker |
| Ir Yût, harder form | 200607, 27 | yes |
| The boss of The Pit | 300301 | not in this tour: it has a course of its own (`strikes.py`) |

## Crota's End (from videos and the wiki, no recording of the traffic)

The videos, by the minute, are in [issue 358](https://github.com/KIexster/Project-Lightkeeper/issues/358).

| Part | Live | Missing here |
|---|---|---|
| The Abyss | a plate makes the first bridge. In the maze the chalice goes to a pedestal at each lantern, five times, and who is "Enlightened" renews a clock of one minute. When it is over the team dies. At each pedestal a Knight whom nothing hurts, until the right symbols around him are shot | Manual deposits are missing. Hard has four immune Knights. If the reader falls or leaves, everyone gets the clues. A nearby teammate can take a full Chalice. The clock runs between lanterns. Here one player charges the Chalice at each of five marked positions |
| The Bridge | only who is "Enlightened", or has the sword or the chalice, gets over it alive. Somebody stands on the plate, somebody crosses with the sword and kills those over there whom only a sword hurts. Somebody has to stand under both totems. Six swords go across, each to the pedestal with its symbol, then six Knights whom only swords hurt | The same in the normal form, with as many swords as there are players, five at most, and two for one player alone ([crota.md](crota.md)). The bridge stays without anybody on the plate. Missing: the champions before the last Gatekeepers, and the symbols of the harder form |
| The Deathsingers | Knights leave runes. These open the lock at the chalice, and three rooms, each with a Wizard for somebody with the sword. From the first open door there are 10 seconds for all three Wizards. Then one can hurt Ir Yut, again and again until she is dead (two guides; the wiki says twice at most, then the team dies) | Both forms have the runes, the chains and three rooms, at once if there are enough players, with the ten seconds in the harder one. If Ir Yut survives, the choir comes again ([crota.md](crota.md#ir-yut-200603-and-200607)) |
| Crota | [crota.md](crota.md#his-shield-and-the-swords-crotaduel) | the pillars and the jumps behind the portal. The shared clock uses a local 90 seconds. See crota.md for the local Oversoul rules |

**All four parts of Crota's End need the chalice**, so it comes first. The client already has its rules ([crota.md](crota.md#what-the-client-knows-of-it-clientaddonsraidhive)),
and the level scripts have the places: chalices, altars, totems, the bridge, runes and their chains.
