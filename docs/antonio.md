# Antonio (h111)

Antonio was never published. The client has how his skills work (`Skill111`, `Buff111`, `SkillSpell111`) and his relic, but no rows for him in
`RoleData`, `ReliquaryData` or `ItemData`, and no body. Here he is one of the new characters (docs/new-characters.md), with the number that the
game had for him: the folder `runtime/characters/h111/` is all of him. Without it nothing changes, and a save in which he was the last character
begins as Wolf.

## Different from live

| What | Live | Here | Why |
|---|---|---|---|
| Antonio | not in the game | a character like the others, from the first login | Ours |
| His first ability | never published (2513) | Ecological Shaping: threads of nanites to enemies and allies in front of him (`thread`) | what it does from the names in his scripts, the numbers Ours |
| His second ability | never published (2705, 2708) | Nanotech Creation: on and off; hits with weapons send nanites (`swarm`) | what it does from his scripts, damage, bounces and range Ours |
| His passive | never published (2565) | Nourish: a bar from 0 to 150 that the second ability lives on (`bar`) | the bar, its steps and 10 a swarm from his scripts; what fills it and how fast it falls Ours |
| His talents | never published | six of his own (`talents`), see below | the names from his scripts, what they do Ours. His three traits, Weapon Mastery and Ascend are still those of Gwynn (h103), also a Void Warlock |
| His Super | never published (520) | Unstable Bloom: he goes where he likes, gathers blasts and blinks (`roam`) | the name from his scripts, the rest Ours; made after Nova Warp of Destiny 2 |
| How he moves | none | like Tan-2 (h104) | `own_body.c` knows how to draw another body over hers |
| His weapons | none | auto rifle `aw01c02`, machine gun `aw16c01` | what his own unfinished row in the client begins with |
| His profile, diary, signature and portraits | none: only two texts about his relic and the row of his ghost are in the client | the diary is the player's, the rest made from it and from those texts; all of it in the player's folder | Ours |
| Three of the conditions of his diary | never published | 45 seconds in his Super in all (the diary says a high corruption, which the game does not have); nine other entries open (it says Gold Medal quests, which he has none of); 20 chests in the destinations | Ours, see below |
| His body | none | the player's own files; in his Super a second one, corrupted by SIVA | Ours |

## character.json

```json
{
  "id": "h111", "name": "Antonio", "relic": "Particle Shaper", "face": "h104", "weapons": ["aw01c02", "aw16c01"], "bareBack": true,
  "description": "An independent scholar. He prefers Doctor.",
  "kit": {"like": "h103", "super": {"name": "Unstable Bloom", "roam": {"seconds": 15, "charge": 0.8, "waits": 3, "tap": 0.4, "damage": 900, "radius": 8,
                                                                  "blast": 0.12, "blink": 0.05, "again": 1, "metres": 5.6}},
          "second": {"blank": true, "bare": true, "name": "Nanotech Creation", "icon": "102a1", "cooldown": 1, "rules": [{"when": "cast", "do": "swarm", "damage": 40}]},
          "passive": {"name": "Nourish", "bar": {"most": 150}}}
}
```

Beside it: `body.osm`, `super.osm` (the second body) and the clips of the Super, `super.dat` and so on, which are made on the player's PC and do not go into the
repository. The models and movements that they are made from are in `models/antonio`.

- The client has 1110000 to 1119999 free in `SkillInfo`, so his own numbers go by the same rule as those of h900 on (`roster.games`).
- `/player-role` says `h111-super` from the moment the emulator puts him into the form of his Super until he leaves it (`roster.body`). Each draw
  picks its body once, because another thread may change it meanwhile; `nth` finds his shield, gun and clips from either body.
- A model with one big picture can be cut into pieces of 1024 pixels with an edge of 8 that repeats the neighbour; triangles on a border are split.
- A movement for a skeleton of its own becomes a clip by turning each bone from the rest pose of the model to the joints of Tan-2, and scaling the
  way of the hips by their height. `super.dat` is cut to 1.3 s (docs/new-characters.md says why).

## Whose work

The new characters, the Super with `roam`, the clips and the thrown knives (`roster*.py`, `roaming.py`, `clips.py`, `knives.py`, `bodies.py`, `own_clip.c`,
`own_knives.c`, `own_others.c`, their tests and docs/new-characters.md) were written by a friend of the maintainer, on a fork of 0.1.2, and given to this project
under its license. The name comes here as soon as we know which one it should be. Their changes to the bots were left out. From us: the number 111, `weapons`,
`super.osm`, the view and the hidden weapon below, and the merge with what has changed since 0.1.2.

## Seen in the game

On 2027-01-01, with touch controls and without a window, on a copy of a save, in space 100201:

- He logs in with his own body, name, element and weapons. The character screen shows him.
- The Super: the second body and `super.dat` are there within 0.1 s of the button. He curls up, opens, hovers and leans where he goes. A tap on the fire button gave
  `super-charge.dat` and a blast of 45 % in bright violet, the button of the first ability a step, and then the first body came back.
- Who plays in first person saw only arms and the gun in it, because a form of our own does not change the view. Now the server locks it behind him as long as
  the Super lasts, and the player's own view comes back after it (`hotfix.seen_from_behind`).
- The scythe hung on his back in it. With `bareBack` his relic is `relic111`, the same weapon without a model: it is neither on his back nor on the
  character screen, nor in his hand when he uses the first ability, whose movements and effects are the same as before.
  Leaving `weaponID` and `modelIDList` out of his row of ReliquaryData does not work: the
  client fails in `_OnWorldPhysicsReady` and there is no player at all.
- The only script error (ImpressionData 48018) is there without him, too. A run without the emulator reaches the first frame.

Not seen: a blast that is held, other players, the seven tests of `test_roster.py` that need Python 3.11.

## Ecological Shaping

The client has the name of his first ability (2513) and effects that were meant for him (`e111a1_*` in BaseModel, all pictures of other characters, some with a red
`temporaryRGB`), but no row in SkillInfo. The names in his scripts tell what it did: threads of nanites from his right hand to whoever is in a cone of 25 m in front
of him, enemies and allies apart, every 0.3 seconds, and Nano Repair for allies: 5 seconds, up to 5 times. This is `thread`, a rule of docs/new-characters.md:

- It is a `blank` ability. It had two rules of the same kind until it got threads of our own (below): one hurts and heals with the red thread `e111a1_line`, the other only shows the violet `e102s1_line` beside it.
- The client draws them with `SFX.PlayLinkEffectByServer` (`Scenery.link`): an effect between a bone of his and one of somebody else, that follows both.
  It refuses the whole call if an offset is None (`ConvertError`, "need tuple"), and the context has to be a list; nine arguments are enough.
- OURS: 75 damage a time to three enemies at most, 12 health a second for each stack, 2.25 seconds, a cooldown of 25, the cone of 60 degrees, and that who plays
  alone mends himself. Live it used the energy of his passive, which is not there yet.
- `first.dat` and `first-near.dat` are the player's Soul Siphon, whole: both hands out (0.5 s), the pull (1.8 s), arms wide and then crossed (1.2 s). In first person they are the files made for
  that, seen from the clip's own bone for the camera (`9EF0E980`), 13 cm farther ahead and 5 cm lower, or the hands leave the picture in the pull; they come from below and go there again.
- So the threads begin 0.35 seconds after the button, one from each hand, and are gone when he crosses his arms: 2.25 seconds and eight times 75, as much as ten times 60 before.

Seen in the game on 2027-01-01, in space 100201, with three enemies that the console put 9 m ahead: both threads go from his hand to each of them for 3 seconds,
magenta where they lie over each other, and each gets ten hits (743 at level 120 of the save). No script error. Other effects that work there: `e105a2_link` and its like, in the
blue of Arc. Not seen: an ally who is healed, a strike.

Seen again with Soul Siphon on 2027-01-01, in first and in third person, in the latter also walking: the threads hang between both hands and the enemies, eight hits for each, and the gun comes
up again after it. Without `eye` the same threads had filled half of the picture in first person, which nobody had tried before.

### Threads of our own

Until 2027-01-02 the threads were two ribbons of the game. They are flat and thick, flash white when they begin, and hang at a fixed point before him, because the client does not
know where a clip of ours has his hands. Now the one rule that is left has `"look": "nanites"`, and the loader draws the threads, all of it Ours:

- `server/threads.py` keeps to whom they go and tells the loader (`/player-threads`) whenever one of them moves. `own_threads.c` smooths the places between two answers, and has a thread
  for 0.45 seconds more after it is gone here: it comes loose from the other one and is drawn into his hands.
- From each hand to each of up to three others: a core, four thin strands and four sheets that wind around each other, with pulses that run to the hand; small flames that come off
  them; nanites that fly along them to him, four of five violet and the rest embers, and some around whoever is at the end. The way is `strand` in `own_body.vert`. It begins at the joint
  of the hand in the body that is just drawn, so it follows the clip in both views.
- They are all of the Void, and made as the game makes it (`the_void` in `own_body.frag`). Until 2027-01-02 two of three were red, which the player did not like. The colours are those of the
  materials of its 858 Void effects (`ModulateColor`, most often (0.5, 0.1, 1), (0.6, 0.4, 1), (0.8, 0.67, 1)): indigo where there is little, then violet, lilac where it is hot. It also
  covers what is behind it, or it would be pink on snow.
- What they look like comes from four pictures those effects share: fibres (`wenli_06r_djs`) and tendrils (`noise_110_tp44`) that run along them, veins (`noise_5001_black`), and for the flames
  `fire_03_tp02`, dark with a bright edge, which goes in pieces by `smoke_005_tp`. They are the game's, so they are not in this repository: the player's `void.pic` beside `body.osm` has them,
  two pictures of 1024 x 1024 RGBA without a header. The first has fibres, tendrils, dust and veins in its channels, the second the light of the flames, smoke, nothing, and where the flames
  are. Without the file noise takes their place, and there are no flames; that has not been looked at in the game.
- In first person the game draws the arms before the world, which would paint over light that leaves no depth. So the threads wait for the end of that pass (`own_body_pass_ends`, called from
  vkCmdEndRenderPass and vkCmdNextSubpass in `vk_follow.c`) with the bones and the camera of the body that was drawn.
- `thread 260` in `swarm.txt`: how many nanites each thread has, at most 2000; 0: no threads. Colours, `size`, `bright` and `share` are those of the swarm.
- When the time is over, each enemy who still has a thread gets a burst, just as his threads come loose, and is marked for 6 seconds (`mark`): most of the nanites that were blown away
  come back and fly in swarms on three tilted rings around him, the rest where they like, with a little of the Void. They follow him, and fly away when he falls or the time is over.
  It is only to be seen: no damage, and nothing for allies. `marks` in `own_body.vert` has all of it; `mark 420` in `swarm.txt` is how many nanites each has (0: none, and no burst).
- Other players do not see threads or marks: the client gets no effect for them.

## Nourish, Nanotech Creation and his HUD

His scripts in the client still say what both did, and it still has the HUD that was made for them. `server/nourish.py` has the rules; docs/new-characters.md how to write them.

**What the client has:**

- `Skill2565` (Nourish): FireType 90, 150 at most. Its `OnStart` shows the bar with `ShowPassiveSlotUINew(..., 111, ...)` and lets it fill by 5 a second up to 100. `Buff3378`, `3379` and
  `3380` are its states: active, restless, out of control; the last one takes 10 away every second. `PassiveArgs` has row 111 for the looks of the bar.
- `Skill2705` and `2708` (Nanotech Creation, off and on): event 5746 casts spell 1293 (speed 40) when a gun hits, at most every half second, if there are 10 in slot 90.
- Two small displays beside the crosshair, `IG_Aim_PrgSkill111` and `IG_Aim_PrgSuper111`, which are `CrossHairPrgType` 16 and 17. The first has two dots, a pale and a violet one, and an arrow
  over that of them which is chosen (`switch_heal`, `switch_damage`). The second is for the Super 520 and is not used here.
- No picture is his: the icon of `Skill2705` is `102a1`, that of Ikora, and the one of his bar `103a2`, that of Gwynn.
- So the seven on his buttons, his bar and its two notices are the player's own drawings (`first`, `second`, `secondon`, `super`, `bar`, `restless`, `wild` in
  new-characters.md; they stay in the folder of the character). The button of Nanotech Creation has another one while it is on (`Fed.pictures`, with `Kit.repaint`).
- The client takes the picture of a notice from its class, `BuffIcon` of `SkillMeta.GetBuff(3379)` and `(3380)`, not from BuffInfo: a changed row did nothing, and a
  new row with a number of its own showed nothing at all. `hotfix.notice_picture` changes the class. Their green ground is that of the client for every good state.
  Seen in the game on 2027-01-02: all seven, on and off, and both notices.
- His Light Crystal has a picture of the player's own too (`crystal.png`), and with it he has all 16 that the loader takes for a character. Seen on the page of
  his talents and in the window of the item.

**What is made of it:**

- The passive is a row and a class of its own (1119006, `hotfix.fed_skill`), like 221 but with FireType 90, 150 and that one call. 2565 itself is not used: it has no row in `SkillInfo`.
  The bar has three parts, one for each step.
- Ours: three for each hit of his threads and 15 for each defeated enemy, which also go over 100. At 150 he is out of control until it has fallen to 100: the swarms cost nothing, come every
  quarter of a second and go on to one more enemy. From 100 on they go on to one more anyway.
- The dots say whether the ability is on (the violet one) and the client's own notices 3379 and 3380 stand over his health.
- **Damage** 40 of the rule is 495 at the level of the save it was tried with, where one hit of the threads is 929. Ours.
- **The nanites** (`darts` in `own_body.vert`, `own_darts` in `own_threads.c`): `/player-threads` has a line with 2 for each swarm, with how many seconds it takes and, for one that goes on to
  the next enemy, where it begins. The others begin at his gauntlet, where it is when they leave. A swarm flies in a low bow, with a core, two strands and two sheets of the Void behind it
  that catch up with it and fade, and a small wave and flames where it ends. Six at once. `dart 110` in `swarm.txt`: how many nanites each has (0: none are drawn).
- His buttons and the bar are violet. They were blue before, because a blank ability is made like Kabr's barricade, which is Arc: it has the element of the kit's now.

**Seen in the game** on 2027-01-02, on a copy of the save in 100201, in both views: the bar fills, goes over 100 with the threads, is full and out of control, and falls; both notices; the
dots; swarms at the one he hits and from there to the others. **Not tried:** other players, a controller, a change of place while it is on.

## His talents

The client still has the names of his six talents and nothing else of them: classes 512 to 517 in `Skill111.py` are empty but for a name, and say "TBD" for the rest. There is no row, text or
number for them. So the names are his and what they do is OURS (`server/own_talents.py`), each made to fit its name and one part of his kit:

| | Class | Name | What it does |
|---|---|---|---|
| 1 | 512 | Devouring Pitcher | the threads of Ecological Shaping hurt and heal 30% more, and each hit gives 2 more Nourish |
| 2 | 513 | Patient Guidance | his nanites stay 4 seconds longer around an enemy, who takes 15% more damage from him meanwhile |
| 3 | 514 | Ultimate Bounce | swarms go on to one more enemy, and each one is hit 25% harder than the one before |
| 4 | 515 | Pure, Perfect Crystal | out of control: an Overshield (200 at the first level of Nanotech Creation) for 8 seconds as it begins, and 20% less damage as long as it lasts |
| 5 | 516 | Empiricism | who falls to an ability, or with his nanites around him, gives back 12% of Ecological Shaping and 10 more Nourish |
| 6 | 517 | Bees and Butterflies | each blow of Unstable Bloom that hits sends a swarm on (15 times the damage of one), and each defeated enemy makes it last 0.6 seconds longer, 6 at most |

The same scripts name three traits (508 to 510: Dream Nourishment, Fragrant Beauty, Sowing) and a Weapon Mastery with five steps (507, 638 to 641: Deconstruction Device). They are not made
yet: he has those of Gwynn.

His own names and texts of abilities, Super, passive and talents are in the player's folder, in the five languages that one can choose. "Ecological Shaping" has an official translation in
each of them (`SkillUINameData` 2513), which they use.

**Seen in the game** on 2027-01-02, on a copy of the save: the Talent Tree with names and texts in all five languages, the fourth one activated with a crystal, and the four abilities. In a fight
with all six: 200 of Overshield, the energy given back, a swarm from a blow, 15% for marked ones, and swarms that went on to two more with 1.25 and 1.56 times the damage. The longer
Super and the healing of allies are only covered by `tools/test_own_talents.py`.

## The glass of his right bracer

Nanites swim in the violet glass on his right forearm, always, in both views. Ours, as the player asked for it on 2027-01-02.

- `bracer` in `own_body.frag` works it out for each pixel of the glass; there is no piece of its own. Three layers, 2, 7 and 14 mm deep, go past each other as one looks from the side: the
  deeper ones are smaller, dimmer, and the middle one goes the other way. In each, splinters with a burning point go along the arm in swarms, violet and lilac with a few embers.
- What is glass is seen from his own pictures: violet, and nearly smooth (below 0.24, all other violet of his is rough), on the bones of the right arm. So it is not on the stripes of
  his left sleeve, nor on `super.osm`, which has no such glass: there the nanites crawl over the arm instead.
- It is fixed to the body as it was made (`at` of each vertex), so it moves with the arm. The middle and the directions of the forearm in `bracer` were measured in `body.osm`, and
  are right for this body only.
- From afar single nanites would be less than a pixel and flicker: they fade, and only the glow of the swarms is left.
- `bracer 1` in `swarm.txt`: how bright it is, 0 to 4; 0: the glass as it was.

## Standing still in the Super, and his hands

`super-hold.dat` was one still pose. Now it is the player's own loop of 6 seconds (180 pictures; the file's last one is its first again and is left out): he
goes up and down by 3 cm and breathes. The loader had room for it already: it plays the stance again and again, goes over to `super-move*.dat` while he moves
and back when he stands. In the game it is small, as it was made, and goes round without a jump.

Both hands were bent inwards, for two reasons. The joint of the wrist had been put 1.2 cm (`body.osm`) and 2 cm (`super.osm`) too near the palm, seen by comparing
slices of the hand with those of the Osiris body: 10 degrees in every movement, those of the game too. And the movements themselves bend the wrist by up to
58 degrees; that is taken back to nearly straight in all clips of his. A wrist that bends the other way is left as it is.

## His gloves and his neck

His own hands were one lump with fingers drawn on it, which showed most in first person. Both bodies now wear the gloves of Wolf (h308), taken on the player's PC from the player's own
copy of the game, so the two `.osm` files with them never go into this repository.

- The mesh is `hun_wolf_00_arms_male_lv3_lod0_mesh`. His joints are the same as those the bodies of Antonio were made for, so nothing is moved or scaled: only the numbers of the
  bones change (`wrist_twist_fixup` becomes the forearm). Of the mesh only the glove is taken: what hangs on the hand and the fingers and has its picture in the lower right corner.
- Antonio's own hand is cut 1.8 cm past the wrist. At 3.2 cm pieces of it came through the glove.
- The gloves are one more piece with two pictures. Wolf's mixed picture is read as red = smoothness and green = metal, so roughness is 1 - red. That is a guess (Ours) that looks right.

The neck tore when he turned his head, in two steps that are both in the files now:

- Blender's weights by nearness had given parts of the collar to the head and parts of the helmet to the chest. Each now hangs on its own.
- That was tried with turns of the head made by hand, and was not enough. In the poses of the game (recorded) the head is turned against the chest by 34
  degrees in the middle case and by about 60 at most. A collar that is stiff then lets the helmet slide out of it, and the neck of the models is open and has holes: one saw into him.
  So the collar goes with the neck the more the higher it is, up to 1.6 of the 3 steps `spine_3`, `neck_1`, `neck_2`, `head` at its edge, and the neck is a closed tube of ours with
  a skirt down to the inside of the collar and a lid inside the helmet. Its knitted cloth is ours as well. Judge a neck only in recorded poses.

The plain ceramic of the helmet has one colour, so it is one piece and no longer nine. That made room for his head.

## Without his helmet

The player's third model has his face. It is in the same `body.osm`, as pieces marked +2097152 (docs/osiris.md): the loader shows either them or those of the helmet, by the same
rule as for Osiris: his face where there is no fighting, as in Haven, and the helmet elsewhere, and on the character screen whichever the helmet button says. In his Super he always has
the dark helmet: there is no such model without it. Clothes, gloves and neck are the same for both.

Tan-2 has a light in her throat (402 indices, `edccf2cd`/`69a0e456`), which shone red before his neck: the loader leaves it out for a body of ours, as it did on the character screen.

`body.osm` has 56 pictures in all; with more than 59 there is no room for `void.pic`.

## The cocoon of his Super

When his Super begins a swarm of nanites comes in rings from the ground, closes around him, draws together and bursts. He changes from `body.osm` to
`super.osm` while it is closed, where nobody sees it. All of it is Ours: nobody has seen what was meant for him.

- It is there for who has `swarm.txt` beside his body. Each line is a name and its numbers, and what is left out is as here: `number 30000` (at most 60000), `air 3000`,
  `closed 0.45`, `bursts 0.88`, `gone 1.95` (seconds since the Super began), `wide 0.97`, `high 1.38` (half of it, metres), `size 0.022`, `bright 1`,
  `colour 1 0.035 0.012`, `second 0.42 0.06 1` and `share 0.2` (how many have the second colour).
- Each nanite is four triangles. Nothing of it is in a file: the shader of the body (`nanite` in `own_body.vert` and `own_body.frag`) works out where each one is
  from its number and the time. Some weave twelve strands that cross, some are dark plates behind them so that one does not see through, the rest fly around.
- Its middle is between his back and his knees. Around his back alone the knees came through: while he is curled up all of him is 0.8 m to one side of it.
  It bursts when he stretches, or his feet would come out.
- A nanite is a thin splinter of black metal that burns towards its point. All of one bright colour, as they were at first, they looked like plastic.
  A plate that is no metal, or a bright one, gets the lilac of the light in the Void effect.
- `air` of them leave something soft in the air: a glow around the hot ones, smoke of the second colour around the plates.
- The Void around it is the game's own, from Gwynn's Super: `e103s1_in` at the press, `e103s1_out` half a second later, which is when it bursts to the eye. They are
  `rules` of his `super` in `character.json` (`look` with `after`, `rise` and `size`, docs/new-characters.md). Others that were looked at and are bigger than he is:
  `e102a1_boom` and `e102s1_mf` (black holes), `e30982`.
- What is near the camera is small, and gone at 0.25 m: in the game it is some 2 m behind him, and what the burst threw at it filled the picture.
- They have the light of the game like his body, throw no shadow, and only the player himself sees them: not on bots or other players, and not in first person.

Seen in the game on 2027-01-01 in third person, space 100201: it closes, he changes inside, it bursts and is gone after 2 seconds, and no script error comes of it.
For a moment before it is closed his white coat shows through. Not tried: first person, a slow GPU.

## What is on him in his Super

From when he has the body of his Super until it ends, nanites crawl over his right arm and the Void burns on the rest of him. Ours too.

- `swarm.txt` has two more numbers for it: `arm 5000` (how many nanites, at most 15000; 0: none of all this) and `aura 1` (how strong the Void is, 0 to 4). The colours,
  `size` and `bright` are those of the cocoon.
- The arm: when `super.osm` is read, `make_on_him` in `own_body.c` takes points of the skin of the arm, as many on each piece as it is large, and for each a way of 5 to 11 cm
  along the arm to another point of it. A nanite goes that way again and again with the two bones of its point (`on_him` in `own_body.vert`), so that it stays on him however he
  moves. They come out of the hand, go up to the shoulder, and then waves run down to the fingers: where one is they are bigger and burn. One in fourteen lets go for a moment.
- The Void: his body drawn once more, 6 to 16 mm wider and without the right arm, as light over the rest (`aura` in `own_body.frag`): flames that rise, thin veins, and the
  edges. Some 160 soft clouds rise from him as well. With 700 of them, and stronger, all of him was lilac and his own red lines were gone.
- When it ends he is in his usual body at once, and both go in half a second: the nanites leave the arm.

Seen in the game on 2027-01-01, standing and moving. His Super is in third person also for who plays in first person. Only the player himself sees it, as the cocoon.
Not tried: a slow GPU.

## The blows of his Super

Nova Warp has no blows; they are ours, asked for by Romeo. A tap of the fire button is the next of five with his right arm, and holding it is still the blast (`blows` in
docs/new-characters.md).

| | Lands after | Next after | Damage (first level) | Reach | | The game's clip (`Char/player/TPS_player/ani`) |
|---|---|---|---|---|---|---|
| 1 | 0.24 s | 0.43 s | 1800 | 9 m, 150 degrees | a leap and a slash from right to left | `combat_sword_any_melee_weak_1` |
| 2 | 0.24 s | 0.44 s | 1800 | 9 m, 180 degrees | back again, from left to right and down | `combat_sword_any_melee_weak_2` |
| 3 | 0.20 s | 0.42 s | 2200 | 9 m, 180 degrees | a leap and a slash down to the left | `combat_sword_artifact_melee_weak_1_air` |
| 4 | 0.23 s | 0.43 s | 2400 | 9.5 m, all around | a whole turn | `combat_103_10_attack1`, the scythe of Gwynn's Super |
| 5 | 0.27 s | 0.75 s | 4500 | 12 m, 220 degrees | a turn and a slash from above, with a burst of the game's on the ground | `combat_sword_any_melee_weak_3` |

- **The movement is the game's own.** The first try had key poses made by numbers, and Romeo found it crude and unnatural. So a test build wrote down the bones of the game's body in
  every picture while he struck. From that came the clips, at 60 pictures a second, 0.16 m higher because he floats, and with the hand half open; of the scythe's the hips are lowered
  to 1 m. Each begins about where the one before it has come to after its `next`. Clips and recordings are game data and not in the repository.
  Since 2027-01-02 they are not recorded any more: `tools/antonio_mod.py` makes them from the clips in the player's own copy of the game ("The mod").
- **Fast and heavy**: Romeo wanted both. The way up goes 1.3 to 1.55 times as fast as recorded (that of the turn as it was) and the strike 1.3 times, and then he all but stops for 0.05 to 0.09 seconds, as somebody
  who has hit something. They come in over what was there in 0.12 seconds (`BLOW_IN`) and not in 0.2.
- A blow has all of him, legs too, also while he moves (`own_clip_pose`): he floats, so nothing slides.
- **The claw**: nanites leave his arm and are five hooked talons on his hand, 1.5 metres long (`CLAW`) when the arm is out; 0.17 seconds after the blow they fly apart. `blow` in `swarm.txt` is
  how many nanites each third of it has (1500; 0: no claw). The talons stand side by side across the way that the arm swings (row 249), or they would not tear.
- **The scratches**: behind the point of each talon one in the air, thin at both ends, of the Void of the game's own pictures (`void.pic`). They fly on ahead of him, after the turn
  to all sides, 7 metres (`FLIES`) in the 0.2 seconds until the next blow is there, 0.4 after the last one: so one sees how far he reaches. And four red ones over whom the blow hit, as the blow went (`torn` in `marks`), in the place of the wave that a thread leaves.
- The scratches need to know where the hand was. The pictures a second are too few for that in a blow of a tenth of a second, so `blow_waits` in `own_body.c` asks the clip
  for the last 0.1 seconds until 0.05 after the blow (`own_clip_blow_arm`) and moves that to where the hand is now. It has the actor's rows of the bones for it, which the claw does not need.
- `g_blow_lands` there has the seconds of `hits` a second time: who changes them in `character.json` has to change them there as well.
- With three enemies every second blow left no marks: a new mark came while all three places were still taken by the old ones, which go in the same answer. `own_threads.c` now makes room first.

Seen in the game on 2027-01-02, standing, with three Fallen 4 m ahead: each of ten blows hit all three (22302, 22302, 27258, 29736 and 55755 with the numbers of a grown Super) and left its
scratches. The burst of the game's (`e103s1_out`) is seen a third of a second after it is asked for, hence its `lead`. Not tried: walking, in the air, bosses, other players, a slow GPU.

**Reach and pace.** The blows reached 5 to 6 m at first. Romeo played with that and found it very short, and the log agrees: of 65 blows 2 hit, both the turn that hits all around. He had run past the
enemies. So they reach farther and to the sides now, and a blow that hits nobody says in the log how far and how far aside the nearest one was. He also wanted to be much faster:
`"speed": 14, "walk": 10` (docs/new-characters.md).

**He floats, so nothing swings.** His body already had a still clip for each way he goes. What still swung was the camera: it follows the steps of the body of the game, which runs under his. Ours takes
none of that over (`SkeletonAnimRatio`, docs/new-characters.md).

Measured in the game on 2027-01-02: 14 m/s running (7 before), 8.5 to the sides and back (4 before), 7.2 again once the Super is over. The camera went up and down by 3.5 cm with the steps, and
now does not move at all against him. Of ten blows while he went
sideways before three Fallen 8 m ahead, each hit at least one of them. Who runs past them has them behind him: then only the fourth blow, which goes all around, hits.

## His profile and his diary

How they are made: docs/new-characters.md, "His story pages". What is his own:

- The client has his relic's two stories without a name (RoleStoryCfgData 1114 and 1115, `???` where his name goes, in all five languages) and Little Oskar (RoleGhostCfgData 111).
  Whether it has story pictures of his number (`img_story_doc_yx_h111`) is not known: the one try came out black, as below.
- Numbers: entries 11101 to 11110, goals 1110001 to 1110010 (the game's end at 1000352), files 111001 and on, relic files 111101 and on.
- What opens the entries, in order: proficiency 5; relic power 11,650; a Shifting Gates (activity type 20); a shell for his ghost; nine commissions in the Red Sea (place 1003);
  1,024 Vex; 45 seconds in his Super in all, because one lasts 15; the other nine entries; 20 chests; an activity with Helhest (h309).
- His relic, the Particle Shaper, is the gauntlet on his right forearm, with plates like petals and violet glass: not the flower on his chest. The "blossom" of the texts is its shape.
- Behind him are pictures of his own (`page`, `relicpage`) and the places of Siorra (`"places": "h301"`, Void). Before, they were those of Tan-2, his `face`: her places and the
  Solar sign behind his relic.
- The emulator does not give out the rewards of diary entries, for no character.
- **Seen in the game** on 2027-01-02: the pages in all five languages, opened by the server on a copy of the save; not by hand through the menus.
- **Open:** in 2 of 8 runs the pages had their texts but no pictures, buttons or backgrounds at all, also none of the game's. Both were in 100201 (no ground under the
  starting point), with a slow load (11 and 32 s instead of 3 to 4) and the character dead when the page opened. In Haven, also after a load of 32 s, they came at once. Cause not found.
- The language that a player chooses is in `external/files/LocalData/Save/LocalizeLocalData` of the writable layer: put it back after a test that changes it.

## The camera in his Super

It moves away with the press and comes back when the Super is over, so that one sees all of him and the whole cocoon: `"camera": 3.6` in `roam` (docs/new-characters.md). 3.6 metres are ours:
at 5 he was small in the picture, and the 1.9 of every day cut off his legs. Tried in the game on 2027-01-02 from first and from third person, standing, walking and with blasts; each time
the view that he had before came back.

## The mod

`Antonio.zip` is he for other players (docs/launcher.md, "Mods"). It has what Romeo made or what was made for him: both bodies without their gloves, eleven clips, the texts and the
pictures of the HUD. 137 MB, too large for a file in the repository, so it goes beside a release. `tools/antonio_mod.py` makes it and adds it; it needs nothing but Python.

```powershell
python -I tools\antonio_mod.py pack runtime\characters\h111 Antonio.zip
python -I tools\antonio_mod.py add Antonio.zip --dump dump --runtime runtime
```

What is the game's is not in it, and `add` makes it from the player's copy, without running the game:

| | From | Against the one made before, with the game running |
|---|---|---|
| The gloves in `body.osm` and `super.osm` | the mesh, the skeleton and two pictures of Wolf's | the same, but for the last bit of some normals |
| `void.pic` | pictures of the game's Void effects | the same, byte for byte |
| `super-blow-1.dat` to `-5.dat` | the five clips in the table above | 1 to 3 cm and mostly 0 to 3 degrees, up to 20 cm for a moment in the fastest part; not the first 0.1 s, where the recording still had the pose before |

- `gloves.json` in the zip says where in each body the gloves go, so that the numbers of the pieces stay.
- **The clips** (`tools/animations.py`) are ACL 2.0, behind a list of the bones with the parent of each. Only what these clips use is read: full turns without W, and no
  scale. Clips of an older kind are refused and not guessed at.
- The times (up faster, a stop after the hit) and the height of the hips are in `BLOWS`. His limbs have the lengths of his own rest pose, as in a clip of Romeo's.
- Seen in the game on 2027-01-02 with the folder that `add` made, in the Super with three Fallen: gloves, Void and ten blows, each of which hit. The patches 202612222252 and
  202612300408 give the same files.
- Everything is made in `h111.new` and only then gets its name: a zip that is wrong, or a copy of the game without these files, changes nothing.

## Open

- His Super 520 with 584 as it was meant, with the display `IG_Aim_PrgSuper111`, and his three traits and Weapon Mastery.
- The client asks for voice lines of his own (`char_antonio_combat_super_0060`). Whether its packs have any has not been looked at.
- His effects (Void and SIVA), pictures of his own and a switch in the launcher.
- The film of the most valuable player and the results screen.
