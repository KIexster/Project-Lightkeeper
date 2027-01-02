# New characters

A character of the player's own is one more in CHARACTERS. Nobody of the game is changed or replaced, Osiris neither. Each has a folder
`runtime/characters/<id>/`, and that folder is the whole mod: without it everything is as before. There can be eight.

## Adding one

1. A body, `body.osm`: the format and the skeleton (68 bones, Tan-2's rest pose) are those of Osiris (`osiris.md`).
2. The folder: `python -I tools/new_character.py h901 --name Exile --like h102 --body path\to\body.osm`
3. `python -I tools/new_character.py --check` says of every folder whether it is sound.
4. Start the game again. The server reads the folders when it starts; one that is wrong is left out, and `server.log` says why.

Models and pictures taken out of a game stay on the PC of the player: never in the repository.

## character.json

| Field | |
|---|---|
| `id` | `h900` to `h999`, or `h111` (Antonio, docs/antonio.md), the same as the folder. The save goes by it: it must not change later |
| `name` | what the menus show |
| `kit` | `{"like": "h102"}`: whose abilities, relic, element, weapons, talents (unless he has his own, `talents`) and prices; more under Abilities |
| `face` | whose pictures the menus show (left out: that of the kit) |
| `weapons` | the two that he begins with, `["aw01c02", "aw16c01"]`; he can carry their kinds then (left out: those of the kit) |
| `bareBack` | `true`: the relic of the kit has no model (`relic111` instead of `relic103`), so it is nowhere to be seen: on the back, in the hand, on the character screen |
| `description`, `relic` | texts (left out: the name) |
| `enabled` | `false` leaves the character out |

`super.osm` beside `body.osm` is another body, shown while he is in his Super (`roster.body` says `-super` in `/player-role`, `g_supers` in `own_body.c`). Shield, gun
and clips stay those of the folder.

`preview.dat` beside it is a clip for the character screen, as `tools/osiris_preview.py` makes it. Without one the character does there what Tan-2 does. The relic is on the back
there, as in the world, because Tan-2's hands do not hold it (`roster.worn`, `hotfix.relics_on_back`). It does not follow a clip, so with a
`preview.dat` the character screen does not show it. The page of the fireteam has it on the back too, and always shows it, because no clip plays there
(`hotfix.fireteam_page`). In the film of the best player and on the results screen it is in the hand, where Tan-2 has her sword.

## Pictures in the menus

Without any, the menus show those of `face`. For pictures of its own, put PNG files with a transparent background into a folder and run
`python -I tools/new_character_pictures.py h901 path\to\pictures` (needs Pillow and numpy); each can be left out:

| File | Size | Where |
|---|---|---|
| `head.png` | 140x140 | the list of characters, the corner of the screen, teams, rankings |
| `body.png` | 632x1080 | the whole character |
| `tall.png` | 1000x1200 | portrait, the page with comments |
| `duel.png` | 1476x1916 | duels |
| `card.png` | 292x596 | card of the character |
| `draw.png` | 2048x1996 | draws |
| `story.png` | 892x1080 | his story pages (below): the diary |
| `file.png` | 1224x1080 | and his profile: only the upper half is easy to see |
| `sign.png` | 512x512 | his signature on them |
| `relic.png` | 1260x496 | his relic on them, lying like a long gun. The main page turns it a quarter to the right, and its ring is around 34% from the left, 48% from the top |
| `relicfile.png` | 1260x496 | his relic on its own page, when it should not be the same picture: this page does not turn it, its middle is in the middle of the picture, and what is seen above the title is from 15% to 70% of the height. Without it that page has `relic.png` too |
| `page.png` | 1260x544 | behind the text of his files, faint, with edges that fade away. Without it there are Guardians of the game |
| `relicpage.png` | 1260x544 | the same behind the texts of his relic |
| `crystal.png` | 252x252 | his Light Crystal, which pays for his talents. Without it that item has `head.png`, as his other items do |

And for the screen during play, white on a transparent background (the colour comes from the button behind them):

| File | Size | Where |
|---|---|---|
| `first.png`, `second.png` | 112x112 | the buttons of his two abilities |
| `secondon.png` | 112x112 | that of the second one while it is on (`swarm`) |
| `super.png` | 260x260 | the button of his Super, which stands on a corner: 20 pixels from its edges are enough |
| `bar.png` | 80x80 | beside the bar of his passive (`bar`) |
| `restless.png`, `wild.png` | 76x76 | the notices of that bar at two thirds and when it is full |

Those of the abilities need `"blank": true`, and go before the `icon` in `character.json`. Their places are older copies of pictures of abilities of the
game (`UI_202a1` and others). They were found without opening the game: each picture of a fitting size in the packs, without those whose name is in a table or a
text of the scripts, or whose content is there twice. The hash in `title_logo.c` is over the first level as the packs have it; for `role_h1002` it
gives the one that was read from the running game before.

`body.png` has been seen on no screen so far. There are 7 places for heads and 9 for bodies and the last four of the first table together, and none yet for the others:
leave those out. `crystal.png` borrows one of the two places for `super.png`. The loader takes 16 pictures for a character. Larger ones of the same shape are fine. It writes `pictures.dat` for the loader and `pictures.json` for the server. The client only finds a picture by a
name of its own, so these borrow the names of pictures that nothing in the game shows any more (`server/roster_pictures.py`), as those of Osiris do
(`osiris.md`), with the same limits: a GPU without ASTC and a copy of the game with BC7 textures. `--sizes` says how many places are left.

## His story pages

The pages under Memories (profile, files, relic, ghost, diary) are only data in the client: `CharacterStoryTools` reads them by character, so rows of our own are
enough (`server/roster_story.py`). Without `profile.json` the character has none, as before. Two kinds of files of the player's own, in the folder of the character:

- **`diary-en.md`**, and `diary-cn.md`, `diary-hk.md`, `diary-ja.md`, `diary-es_la.md`: an entry for each `## heading`. `**thick**` stays thick; a section `## Contents`,
  a line `**Unlock Condition:**` and lines `---` are left out. English has to be there. A language that is left out shows the English one.
- **`profile.json`**:

```json
{"ghost": 111,
 "goals": [{"proficiency": 5}, {"kills": 1024, "race": "Vex"}],
 "languages": {"en": {"title": "The Doctor", "introduction": "Who he is.", "files": [{"title": "File 1", "text": "..."}],
                      "relicText": "What his relic is.", "relicFiles": [{"title": "...", "text": "..."}],
                      "goals": ["Raise his proficiency to Adept I.", "Defeat 1,024 Vex."]},
               "es_la": {"title": "El doctor", "words": {"the same text of character.json": "how it is in this language"}}}}
```

Every language has all the fields of the English one (here the Spanish is cut short), and as many files, goals and entries. `ghost` is a row of RoleGhostCfgData.
`places` (`"h301"`, can be left out) is the character of the game whose places are behind him; else they are those of `face`. Behind his relic is always the sign of his
own element (`img_story_weapon_quality01` Arc, `02` Solar, `03` Void). Of the
texts of `character.json`, `words` says how each is in that language. What opens an entry, one for each in their order:

| Goal | Opens when |
|---|---|
| `proficiency: n` | his proficiency is n |
| `relicPower: n` | the power of his relic is n |
| `activity: n` | he finishes an activity of that type (gamePlayType); `with: "h309"`: any, with that character in the fireteam |
| `shell: 1` | he puts a shell on his ghost |
| `commissions: n`, `place` | he finishes n commissions, of that destination |
| `kills: n`, `race` | he defeats n, of that race (`monsterType`) |
| `corrupted: n` | he was n seconds in a Super with `roam`, all of them together. Ours: the game has no event for it |
| `chests: n` | he opens n chests. Ours, as above |
| `diary: n` | n other entries are open |

The numbers of the rows are made from that of the character and are larger than any of the game (entries n * 100 + i, files n * 1000 + i, goals n * 10000 + i).
The texts go to the client at the login through `LocalizeManager.SetHotFixData`, which adds to what is there, in parts of about 8,000 letters for each language.

## Emotes with movements of your own

With a file `emote.dat` in his folder, a new character does in the world what that file says whenever he makes an emote (any of them), and not what Tan-2 does.

`python -I tools/clip.py clip.npz body.glb body.osm --emote emote.dat --preview preview.dat` (needs numpy) makes it from a movement of a Bungie skeleton;
its head says what the `.npz` has to hold. `preview.dat` is the same for the character screen, at most 600 frames; the emote can have 1800 (a minute at 30 FPS).
The file is read at each emote, so another one can be tried without starting the game again.

`first.dat`, `second.dat` and `super.dat` in the same folder do this for his abilities (`first`, `second` and `super` of `kit`), made in the same way with
`--emote first.dat`. Such a clip begins when the server hears of the use (`Traits.cast`), so a little after the button, and plays to its end also while he walks or
jumps: cut it to the length of the cast. His death, an emote, another ability or another character end it. The shots and blows during a Super do not begin it again.
If he goes back or to a side while he uses it, `second-back.dat`, `second-left.dat` or `second-right.dat` plays instead, if it is there (`first-`, `super-` too).
If he stands, the first step of the ability decides, at most 0.15 s later.
With `super-hold.dat` he has that pose, again and again, until the Super is over (`Abilities.form`), and `super-shot.dat` plays for each of its attacks.
From the back up he is the clip, turned the way he faces and bent up or down with the camera; his legs are the game's while he moves. While the stance is on, he has one gun: the game's left one is not drawn, or lies in the right one if both have the same mesh.
Blazing Shot (1896) begins with the shots, not with the button (`clips.HELD`). None of these is tried in the game yet.
What the ability does, and when, stays that of the game. In the game on 2026-12-30 with 993db0c: the Supers of Zavala and Cayde play 0.03 to 0.06 s after the
button and go back cleanly; the game's own cast lasts 1.0 s for him and 1.2 s for Cayde.

- `server/clips.py` hears from the client that he makes an emote (`State.Handle` 44) and tells the loader (`/player-clip`). It is over at the end of the
  file or when the client says one of these: the emote is over (45; Cheer after 3.4 s), he walks (3), he jumps (6). Going farther than 0.5 m and most other
  states end it as well. So a clip is never longer than the emote that it stands in for; a shorter one goes over into that emote.
- `loader/src/own_clip.c` blends from the game's pose into the clip in 0.2 s, and out of it in 0.25 s. It turns the bones and moves their joints, so none is squeezed.
- His shadow and the fire and light on his body get the same bones (`own_clip_shadow`), and what hangs within 0.5 m of his back or in his hands goes with our
  body (`own_clip_carried`): the loader changes their places in the constants of the game's own draws. Where a place is follows from the size of the constants
  (6340, 6320 or 6256 bytes), whatever the shader. What begins at the height of his feet stays. `DRLOADER_CLIP_LOG=1` writes each kind of draw near him into
  the log, while a clip plays. The fire and guns in his hands: written after the first try of the Supers, not seen in the game yet.
- The game knows nothing of all this: the fire of a Super, the first-person arms and what other players see stay those of the emote of the game.

In the game in Haven on 2026-12-30, with Zavala: he plays the clip, looks the right way, stands on the floor and goes back to his stance. With 7036849
his shield (13734 indices, shader of the sword) stays on his back, and the clip ends with the emote (45) and soon after he walks or jumps. With 6dc7974
his shadow has the pose of the clip, in eight Cheers; one picture after a stall had that of the game, for which the limit is wider now. With 7036849 it had looked wrong,
although that wrote the same bones to the same place: why is not known. Not seen: a weapon in his hand, first person.
Without the game: `tools/test_clips.py`, `tools/test_roaming.py` and `loader/tests/own_clip_test.c`.

## Abilities

`kit` can also have `first`, `second`, `super` and `melee` (the button of the blow), each `{"use": "h204", "cooldown": 60, "rules": [...]}`, and each part can be left out:

- `use`: the ability in that place is the one of another character, with the rules of that one's kit, but without his talents, passive and Weapon Mastery.
  With a Super comes the relic that it needs.
- `take`: `first`, `second` or `melee`, which of that one's abilities it is; without it the one in the same place. If the game has it on another button than the
  one of this place, it gets a row and a number of its own (`roster.moved`: 9040228 is 228 for h904), and the client is told whose code that is.
  Numbers of effects and of damage stay those of the game, and `roster.games` and `roster.mine` go from one number to the other.
- `cooldown`: seconds until it is there again. The page of the ability says it too (`hotfix.own_words`).
  Blazing Shot does not shoot without a target; a new character then gets its energy back (`Abilities.over`), and pays again if it shoots after all.
- `name` and `text`: his own words for it, on all pages. The kit's own character keeps the game's (`hotfix.own_words`). Where there is no text, it is the
  game's in the player's language, with the new character's name in the place of the kit's.
- `bare`: `true` leaves his hands empty while the clip of this ability plays, for one whose guns or other things are not his. If the clip waits for the button to
  be let go (`clips.HELD`), they are empty from the press on, for 5 seconds at most: nothing has been seen yet that tells of an ability that was called off. What
  is on his back stays, and so do flashes and other effects. The attacks of a Super (`super-shot.dat`) keep what he holds. Seen in the game with
  Jaren's Blazing Shot (1896) on Cayde: both revolvers gone from the press on, after a tap and after 1.6 seconds, and his own gun is there again after the clip.
- `power`: 0 to 3, how hard the ability itself hits; 0.4 is 40%. The rules have their own numbers.
- `plain`: `true` leaves out what the kit does when this ability is used, such as Jaren's guard and speed after Evasion, or the weapon that it reloads.
  What the kit does at its hits stays.
- `rules`: what else happens. `when` is `cast`, `hit` or `kill`; `do` is one of

| `do` | Needs | Can have |
|---|---|---|
| `blast` | `damage` | `radius` |
| `pull` | | `radius` |
| `hold` | `seconds` | `radius` |
| `heal` | `amount` | |
| `overshield` | `amount`, `seconds` | |
| `energy` | `share` (0 to 1) | `of`: `first`, `second`, `super` or `melee` |
| `boost` | `seconds` | `guard`, `harm` (everything he does), `guns` (only his weapons), `pace`, `reloads`, `rate`: shares, 0.5 is half more (or half less damage taken) |
| `reload` | | `share` (0 to 1) of the magazine: from the reserve into the weapon in his hand |
| `field` | `seconds` | `radius`, `every`, `damage`, `heal`, the shares of `boost` for everybody in it, and `lingers`: so many seconds longer for who has left it |
| `bubble` | `seconds`, `life` | |
| `throw` | `damage` | `delay` (seconds until it leaves the hand), `speed`, `range`, `width`: only for a `cast`. `look` flies to the first enemy on the line that he looks along, and the rules for `hit` follow |
| `thread` | `seconds` | `damage`, `heal`, `every` (0.3), `range` (25), `angle` (60, the whole cone), `most` (3), `repair` (5), `stacks` (5): only for a `cast`. `look` joins his right hand to the nearest enemies and allies in front of him. Every `every` seconds an enemy takes `damage`, and an ally gets one more stack of `heal` a second, which last for `repair` seconds. Who plays alone mends himself while an enemy is on a thread |
| `ricochet` | `damage` | `bounces`, `radius`, `speed` (metres a second), `overshield` and its `seconds`: from who was hit on to the nearest one not hit yet, once for each use. `look` is what flies |

  Every rule can have `near` (metres: only if an enemy is so near him), `at` (`self`, `target`, `ahead`), `look` (an effect of the game, a row of BaseModel) and `again` (seconds until it works again).
  A `look` can have `after` (seconds until it is seen; one at `self` is where he is by then), `rise` (metres over the spot) and `size`. They do nothing for `field`, `bubble`, `throw` and `thread`.
  Damage and health are those of the first level and grow with the ability.

`kit` can have a `passive` as well, `{"rules": [...]}`: there `when` is `shot` (a hit with a weapon), `kill` (somebody falls to a weapon) or `weak` (to a hit of a
weak point). It comes on top of the passive of the kit, and its numbers do not grow.

### A move that is all ours: `blank`

`first` and `second` can be `"blank": true` instead of having a `use`. The button stays that of the kit, but nothing of the kit's ability is under it any more:

- The ability has a number of its own, 9001 or 9002 behind that of the character (9049002, `roster.BLANKS`), with name, text and cooldown of `character.json`.
- In the client its class is that of Kabr's barricade (1774) without `OnStart`, the one thing that puts the barricade up, and its timeline is that of 501, a skill
  of the game without code: used at 0, over at 0.6 seconds, no movement, camera, effect or sound (`hotfix.blank_skill`).
- How its button works is ours (`hotfix.BLANK`, in the place of `RoleSkillData.<number>`): a press begins it, an empty bar does not. 501 says nothing about that,
  and without it the press ends in `GetSkillPhaseByGesture` of nothing.
- So keys and touch all go the client's own way. The server hears of the use like of any other (`Abilities.cast`), takes the energy, starts the
  clip and runs the rules (`Made.cast`). `use` and `take` are refused, and the kit's own rules for its ability do not come with it.
- `impactDelay`: 0 to 2 seconds from the use to the rules for `cast`. Not if he has died, left the place or changed his kit until then.
- `jumpSlam`: `true` makes it blank and lets him leap up from where he is. `/player-clip` says it with the clip (`h904-6-second-bare-jump`), and the loader presses
  the game's own jump for 110 ms (`window_jump`). `impactDelay` is 0.5 then, if it is left out. Its timeline has one frame more (`hotfix.slam_timeline`), which
  brings him straight down for the impact: the game's jump alone takes 1.1 seconds.
- Set `impactDelay` to the moment when the clip touches the ground. The server sends the hit 0.08 seconds earlier (`roster_kit.LEAD`), because it counts in steps
  of 0.1 and the picture needs time too.
- `visualScale` of a `blast`: 0.25 to 2, how large its `look` is. The radius does not change.

```json
{
  "name": "Ballistic Slam", "jumpSlam": true, "impactDelay": 0.65, "bare": true, "cooldown": 20,
  "rules": [
    {"when": "cast", "do": "overshield", "amount": 150, "seconds": 6},
    {"when": "cast", "do": "blast", "damage": 900, "radius": 7, "look": "e305a2_boom", "visualScale": 0.8}
  ]
}
```

The impact goes by time, not by the ground: slopes, ledges, a use in the air, a controller and co-op have not been tried. The first version swallowed key 2 in the
loader and told the server with a file; it worked for the keyboard only and is gone.

- `icon` (only with `blank`): the name of a picture of the game for the button. Without it the button keeps that of the kit.

### A passive with a bar, and an ability that lives on it: `bar`, `swarm`

`"passive": {"name": ..., "text": ..., "bar": {"most": 150}}` takes the place of the whole passive of the kit: nothing of its rules is left, and the client shows a bar in three parts over his
health (`server/nourish.py`). In `bar`, all of it can be left out:

| Field | From, to | Usual | What |
|---|---|---|---|
| `most` | 10 to 1000 | 150 | when it is full |
| `fills` | 0 to 100 | 5 | each second by itself, up to two thirds |
| `thread`, `kill` | 0 to 100, 0 to 200 | 3, 15 | for each hit of a `thread`, for each enemy he defeats: also over two thirds |
| `falls` | 1 to 200 | 10 | each second once it was full, until it is at two thirds again. Nothing goes in meanwhile |
| `icon` | | `118` | a picture of the game, beside the bar |

`{"when": "cast", "do": "swarm", "damage": 40}` on a blank ability is on with one use and off with the next one. While it is on, whoever he hits with a weapon gets nanites besides. `every` 0.2
to 5 (0.5): seconds between two; `uses` 0 to 100 (10): what one takes from the bar; `bounces` 0 to 5 (1): to how many more it goes on when the bar is at two thirds, within `radius` 1 to 30
(12) metres; `speed` 5 to 100 (40). Without a `bar` it does nothing. Two dots beside the crosshair say whether it is on. Example: docs/antonio.md.

### Talents of his own: `talents`

A character whose passive has a `bar` can have six talents of his own (`server/own_talents.py`) in the place of those of his kit, which speak of abilities that he may not have:
`"talents": [{"name": ..., "text": ..., "does": {"marked": {"harm": 0.15}}}, ...]`, beside `kit`, always six. The Talent Tree shows their names and texts, and they are paid with his
Light Crystals like any other. `does` has one or more of these, and each number can be left out (then it is 0, if nothing else is said):

| `does` | Numbers | What |
|---|---|---|
| `threads` | `stronger` 0 to 2, `feeds` 0 to 50 | a `thread` hurts and heals so much more; what each of its hits puts into the bar besides |
| `marked` | `harm` 0 to 1, `longer` 0 to 20 | everything that he does hurts who has his nanites around him (`mark`) so much more; they stay so many seconds longer |
| `swarm` | `bounces` 0 to 4, `stronger` 0 to 1 | a `swarm` goes on to so many more; each one is hit so much harder than the one before |
| `wild` | `overshield` 0 to 5000, `seconds` 1 to 60 (8), `guard` 0 to 0.9 | as he gets out of control; how much less hits cost him as long as he is |
| `kills` | `energy` 0 to 1, `bar` 0 to 200 | whom he defeats with an ability, or who has his nanites around him: a share of the first ability, and into the bar |
| `blows` | `swarm` 0 to 50, `kill` 0 to 0.5, `most` 0 to 1 (0.4) | in a Super with `roam`: each blow that hits sends a swarm on, with so many times its damage, to one who was not hit, or to the same one if there is nobody else; the share of the Super that a defeated enemy gives back, and how much at most in one Super |

- Their numbers are 1000 times that of the character and 1 to 6, like those of Osiris. The client has no code for them, so it is not told that he has such a skill (`inborn.of`): the
  server does all of it. With them, nothing of the talents of the kit counts any more (`Traits.talent`, `Talents.has`). Traits and Weapon Mastery stay those of the kit.
- A text can have the marks of the game's own: `#cffdd4430%#cend` is yellow, `#bold#cf5f5f5Name#cend#bend` bold. Put a comma or a full stop inside, or a line can begin with it.
- `words` of `profile.json` can translate them, like the names and texts of the abilities.

### A Super with a gun of its own: `shots`

`super` can have `"shots": 1 to 30`. Nothing of the kit's Super is under the button then; energy, icon and cooldown stay:

```json
"super": {"name": "Golden Gun", "shots": 6, "seconds": 12, "damage": 1250}
```

- `seconds` (1 to 60, 12 without it): it is over then, or 0.25 seconds after the last shot (`abilities.LAST_SHOT`): it has landed, and the client takes an empty gun away then. A miss is a shot as well.
- `damage` (0 to 5000, 1250 without it): of a hit at the first level. It grows with the Super; a weak spot counts 1.6 times (`hitRatio` of the gun). What makes weapons stronger does not count.
- The ability is a blank one (number 9003 behind that of the character). In his hands he has a real hand cannon, `aw08h903`: like `aw08b01`, with its golden bullet 1702, as many
  rounds as `shots`, none in reserve (`roster.armed`). So he aims and shoots as with every weapon, in third and first person, and the server counts the bullets.
- He gets it 0.7 seconds after the press, with the last argument of `Weapon.ServerSetWeapon` (at once). Without that the client puts it off until after his first shot, and during the
  blank skill (0.6 seconds) it does not do it at all. If a bullet still comes from another weapon the server says it again (`Abilities.flew`).
- While the button is held he shoots once for each recoil, 0.9 seconds, and not every 0.5 (`hotfix.one_shot_a_press`). That it stops after one shot was not reached.
- No other weapon, no reload, no first or second ability but a dodge meanwhile. After it, a death, another character or another place he has his own again (`Abilities.put_away`).
- The clips are those of every Super: `super.dat`, `super-hold.dat`, `super-shot.dat` for each shot. The client shows no number of rounds.
- **Gun** (`gun.osm` beside `body.osm`, not needed): drawn in his right hand as long as he has the stance, and the game's own has no model then. Without it one sees the game's.
  All of it on bone 25, placed as in the hand of the body at rest. `tools/super_gun.py` makes it from one that is laid out for itself; `--gold` makes it glow. In first person the
  hand is 20 degrees turned from that of the clips, which `g_near_grip` in `own_body.c` takes back. It has no shadow, and the bullets start where the game has them.

- **First person** (`super-near.dat`, `super-hold-near.dat`, `super-shot-near.dat`, `super-end-near.dat`: all four or none, not needed): the arms and the gun play these instead,
  from the press on: draw, stance, shot, end. `tools/near_clip.py` makes them from clips of arms that have a bone for the gun as well, so hand and gun fit as they did there. What
  the game has in its hands meanwhile is left out (`near_hides`), and its own weapon comes up from below after the end. The client shows no number of rounds, and no weapon at all:
  its panel is away during every Super, Jaren's too.
- A burst at the press needs no code: `{"when": "cast", "do": "heal", "amount": 0, "look": "e303s1open01"}` in the `rules` of `super` plays that effect of the game where he stands.

### A Super in which he goes where he likes: `roam`

Made for Nova Warp of Destiny 2. Tried in the game on 2027-01-01, see "Seen in the game" below. `super` can have `"roam": {...}`, and then
neither `use` nor `shots`:

```json
"super": {"name": "Nova Warp", "roam": {"seconds": 15, "charge": 0.8, "waits": 3, "tap": 0.4, "damage": 900, "radius": 8, "blast": 0.12, "blink": 0.05, "metres": 5.6, "camera": 4.5, "speed": 7.2, "walk": 4.75}}
```

- He has a form of his own for it (number 90000 and that of the character), like that of Gwynn's Super (2): he walks, runs and jumps, and the camera is behind him. His hands are
  drawn empty until it is over (`-empty` in `/player-clip`). The form's movements (`GraphID` `relic103`) are hers, but he does not need her scythe for them: with her `weaponID` and
  `modelIDList` in his row he had it on his back all the time, also outside of the Super.
- **Fire button**: a blank skill (9004 behind the number of the character). He gathers the blast as long as the button is held, and when he lets go it goes off around the place where he is
  by then. Held for `charge` seconds it is a full one: `damage` (at the first level; it grows with the Super) to everybody within `radius` metres. A tap has `tap` of both, and in between
  they grow with the time. A full one waits for him, `waits` seconds at most, and then goes off by itself. What it takes of the Super is always the same.
- If he makes a step meanwhile, or the time of the Super is over, it goes off as far as it has got. If he dies or goes to another place, it is gone. If the client never says that he let go,
  the server lets it go half a second after the client's own end, or at his next press.
- **Camera**: `camera` is how many metres it is behind him (1.9 to 12), from the press until the Super is over; that of every day is at 1.9 and that of Gwynn's Super at 4.5. Three rows of our
  own make it (`roster.camera`): `CameraLocationData` (where), `CameraMoverData` (half a second to get there) and `CameraSwitchData` (from which to which). The name in the form's `cameraConfig`
  alone does nothing in a `roam`: with the lock to third person the client asks for `TPS_STAND`, and it does so by force once the movement of the cast is over, whatever priority the other
  one has. So `hotfix.seen_from_behind` gives `CameraLocationDataEnum.ENUM_TPS_STAND` the name of ours as long as it lasts.
- The client lets the camera swing with the steps of his running body (the bone `b_utility`, `CameraMachine._SkeletonAnimEngineTick`), also in third person. `SkeletonAnimRatio` of
  `CameraLocationData` is the share of it, and ours has 0: he floats.
- **Speed**: `speed` is how many metres a second he runs (4 to 25), and `walk` how fast he is while he strikes, since the client takes him down from running for that (2 to 20); to the sides
  and back he has about 0.8 of it. Without them it is 7.2 and 4.75, as on every day. `hotfix.seen_from_behind` puts them into `Const.AvatarStandSpeeds` of the client, with its limits (10.5 and
  6.4, and `AvatarWalkSpeedMax`, 6), and the old ones back when the Super is over. Two other ways were tried first: `runFactor` and `speedFactor` of the form do nothing in a `roam`, since the client reads them only after
  `SuperAbility.EnterTransform`, which the movement of our blank skill does not call; and `incFlexibleSpeed` (docs/upgrades.md) ends at half as much again.
- **Button of the first ability**: a step (9005), `metres` long, the way that the stick is pushed, or ahead if he stands. It takes 0.25 seconds, and he does not fall meanwhile. `again` is how
  many seconds lie between two. His two abilities are off meanwhile.
  It is the frame that moves Osiris in his dash (`CommonMotionFrameNew` of 2204) in a timeline of our own (`hotfix.roam_timeline`), with one speed from beginning to end instead of an
  acceleration. So the client moves him as with his own legs, and what stops those stops him. Flames, camera and weapon of the dash are other frames, which are left out. His walking came
  on top of it (6.8 to 7.9 m instead of 5.6), so the frame with which the dash stops that (`SetMaxSpeedLevelFrame`) is in it too.
- `step` can also be a movement of the game with a number of ours, which goes as far as it likes: 2204 (the dash of Osiris), 217 (Voidstep of Umeko), 218 (Gwynn), 950 (Siorra) or 1895
  (Evasion of Jaren). See below why none of them was it.
- `blast` and `blink` are the share of the Super that each of them takes, so it lasts `seconds` only if he does nothing. A blast that is gathering when the time is over still goes off.
- `blows`: with it a **tap** of the fire button is a blow and not a small blast, one to five of them one after the other; who holds the button longer than 0.22 seconds gathers a blast as
  before. Each is `{"hits": 0.25, "next": 0.45, "damage": 1200, "reach": 5, "angle": 110, "cost": 0.02, "look": "", "size": 1, "lead": 0}`: it lands after `hits` seconds, the next one can begin after
  `next`, and it hits everybody in a cone of `angle` degrees and `reach` metres ahead of him, and who stands within 2.5 m in any case. `damage` grows with the Super, `cost` is its share
  of it, and `look` is an effect of the game on the ground before him, which begins `lead` seconds before the blow lands. A tap during a blow is kept for the next one, and 0.9 seconds after one could have come he begins with the first
  again. Who is hit has a burst of nanites at him (at most three of them). Their clips are `super-blow-1.dat` to `-5`; one goes over into the next. All of it is ours.
- `gathers`, `look`, `leaves`, `arrives`: the effects (rows of BaseModel) while it gathers, of the blast, and where a step begins and ends. Usually those of Ikora.
- Clips, each can be left out: `super.dat` (the cast), `super-hold.dat` (the stance), `super-charge.dat` (as long as `charge`), `super-shot.dat` (the blast), `super-blink.dat`, and for a
  step to another way `super-blink-back.dat`, `-left`, `-right`. With all four of `super-move.dat`, `super-move-back.dat`, `super-move-left.dat` and `super-move-right.dat` he has those
  while he moves, legs and all, mixed by the way that he goes; without them his legs are the game's. They have to be on the spot and go round.
  The blast comes out of the last pose of `super-charge.dat`, which stays as long as he holds the button.
  With all four he also hovers 0.25 m above the ground, whatever he does (`HOVERS` in `own_clip.c`): he rises in 0.45 seconds and comes down with the end of the stance.
- It is over after the time, with his death, another character or another place. The server does that in `server/roaming.py`, `loader/src/own_clip.c` has the poses.

**Seen in the game** on 2027-01-01, first round (the blast went off by itself, and the step was one of the game's), in the Training Ground, with the body and clips of Zavala on the kit of h102, touch keys, 25 pictures a second, no script errors:

- Begin, end by time, end by the costs and a death in the middle are clean; gun and both abilities are back each time. He walks, runs and jumps in it. Hands empty.
- Fire button: each press that was not made while one gathered gave a blast, 0.8 to 1.0 seconds later, where he was by then. 936 to each of up to 7 enemies, also out of a run and right after a step.
- Steps, from the positions that the server hears (10 a second):

| `step` | On the ground | In the air | Seen |
|---|---|---|---|
| 2204 | 5 to 13 m, there after 0.3 s; from a stand 9 to 11 m ahead | 7 to 12 m | Nearest to Blink. Osiris's orange flames are on him, between our two violet flashes |
| 217 | does not move him | does not move him | nothing happens but the effects |
| 218 | 8 to 13 m, but only after 0.5 s | 1 m | Violet all through, with a button to cancel: a leap that is wound up, no Blink |
| 950 | 3.5 to 5.5 m, begins after about 0.5 s | 3.6 m | measured at only 4 pictures a second |
| 1895 | ends where he was | does not move him | he lunges ahead in flames for a moment and is back; a red dome in front of him |

  How far 2204 goes depends on how he moves at that moment. Blink in Destiny 2 is 5.6 m (the clip).
- Clips: he leans the way he goes, to all four sides. The stance is so near the ground that it looks like standing. Charge and blast go over into each other. `super.dat` of 2.07 s is too long: he lands after
  0.95 s, the rest holds the pose while he could already act. Cut to 1.27 s (38 frames) it looked right; the game's own casts take 1.0 to 1.2 s.
- Second round, the same day: holding works (0.05, 0.4 and 0.9 seconds gave 44, 70 and 100 %), and one that was held when the time of the Super ran out went off with 92 %. The step of our own took him
  5.6 m from a stand, there after 0.35 s; 5.7 to 6.3 m while he walked and 4.9 to 6.0 m in the air (from ten positions a second, so the walking just before is in some of it). One in the air took
  him nowhere, for a reason that was not looked into: perhaps a wall.
- **Never looked at**: the hovering, the pose of a charge that is held, a wall on purpose, the energy bar. The explosion (`e102s1_boom`) can hardly be seen and wants another effect. Other ones of
  the game to try: `e102a1_boom`, `e102s1_boom2`, `e115a2_boom`, `e115s1_boom`, `e115a2_jump_big`. `scenery.flash` can be given a size, which `Roam.picture` does not use yet.
- Not tried: first person, PC controls, controller, bots and other players, a strike, how hard it is on a boss.

**Holding the button**: a blank skill can tell the server when it is let go. The client has gestures (1 down, 2 up, 3 and 4 down and up again while the skill runs; `SkillUIGesture`) and phases
(`SkillEventEnum`: 1 prepare, 2 fire, 5 end), and `gestureToPhaseMaps` leads from one to the other (`OperatorNewSkill.TriggerOn`, `TriggerOff`). Tried with `{"gesture": 2, "phase": 5}`
more in the map of the blast, and the end in its timeline at 3 seconds and not at 0.6 (as `slam_timeline` changes it): `State.Handle` 305 came 0.02 s after the button went up for 0.1, 0.4, 1 and 2 seconds, and after
3 seconds if it was held for 4. So the time between 304 and 305 is how long he held it. `HoldTimeThreshold` is not needed. This is `hotfix.HELD`. 305 does not say which skill is over: that of a step comes too, and `Roam.over` leaves that one out.

### Something thrown instead of shots: `release`

`first` of a kit whose first ability is Blazing Shot (that of Jaren, 1896) can have `"release": 0 to 2`: the seconds of `first.dat` after which something leaves his hand.

- `"singleKnife": true` beside `release` makes it one knife: one held, one flying, one hit of 4.5 bullets (1,206 at level one) and one that lies there, on the side of who threw it. With
  `pickup` it gives back a whole use. Without `singleKnife` it is the barrage.
  - Hold Q and one enemy is marked, the one nearest to the crosshair, and another one as he turns; let go to throw. A short tap does the same. `hotfix.one_lock` keeps only the first
    of those that the client has sorted by their angle to the camera. It has to be done there: as long as the button is held, the client does not say where the player looks.
  - The client still sends all six bullets. Only the first can hurt or trigger a perk, and only once (`Abilities.hit`). Whom it was for, `knives.aimed` sees from its way.
  - Nobody marked: the client sends no bullet, so there is no knife, and the energy comes back. A free throw would need the place that the camera looks at, which we do not get.
  - Next to an enemy the knife comes back about 1.3 s after the hit. Co-op and bosses have not been tried.
- Hold Q to mark targets, then release to throw. In the 2026-12-31 first-person TEST capture, three Legionaries had red reticles at 0.70 s through 2.10 s. The reticles cleared by 2.29 s, the hand threw at 2.50 s and the damage counter reached 2,091 by 3.61 s. This checks three targets. The six-target limit comes from docs/jaren.md.
- `knife-hand.osm` (made like `gun.osm`) is in his hand until then. After it six of `knife.osm` fly (point to +Z), in a fan that comes together again where they go. Both files are needed.
- The six bullets of Jaren's ability keep their number, their 0.1 seconds between two, their hits and their damage, but fly at 60 m/s instead of 300 (`hotfix.unseen_shots`,
  `knives.SPEED`), so that the hit comes when the knife is there, later the farther the enemy is. `server/knives.py` tells the loader (`/player-knives`) whom they go to, and the
  exact place as soon as one has hit; `own_knives.c` has the ways. All six leave at once.
- Nothing of the revolver is to be seen: its fire (`hotfix.no_fire_in_hand`) and the streaks of the bullets (`hotfix.unseen_shots`) are left out for such a character only. Flames
  at the enemy stay: they are those of the hit.
- `"pickup": {}` beside `release` lets him pick them up again. They fall at the feet of who was marked and stick in the ground around him. Whoever walks there gets a share of one use
  back for each. All fields can be left out: `seconds` that they stay (1 to 60, usually 10), `share` of one use for each (0 to 1, usually a sixth), `radius` in metres (0.5 to 5,
  usually 2) and `look`, an effect of the game at the pick-up (usually none). One throw gives back one use at most, and never more than full. Each has to lie there for a second first.
  They are gone when he dies, changes the character or leaves the place. A throw without a target leaves none: it gives its energy back anyway. At most 12 are there at once.
- `first-near.dat`, also from `tools/near_clip.py`, is for first person. While the button is held the hands are out of the picture. If both hands are more than 0.5 m under the eye in
  its last picture, the game's own arms come up from below after it, as after a Super; otherwise they are there at once. What shines on the gun during an ability, and the glass of its
  sight, are draws of their own with one colour; they go with the gun (`near_shines` in `own_body.c`).
  While it plays, the arms are drawn up to the shoulder (`whole` in `own_body.c`). With a gun they end at the elbow, or the upper arm would be right before the eye; a clip that
  stretches the arms showed that cut and the inside of the sleeves (the player saw it with Antonio's Soul Siphon).
- `thread` can have `after` (seconds after the button), `hand` and `eye` (three numbers: metres to his right, up and ahead from his feet): where the picture begins, in third and in first
  person. Without them it begins at the right hand of the game's body, which a clip of ours does not move, and in first person that is so near to the eye that it fills the picture.
  `cs_ChangePerspective` in `server/others.py` hears which view he has.
- `"look": "nanites"` is no effect of the game: the loader draws that thread from both hands of his own body (docs/antonio.md, "Threads of our own"). It needs `swarm.txt`, and has no use for
  `hand` and `eye`. Only the player sees it. With it, `mark` (seconds, 0) lets each enemy who has a thread at the end burst and keep nanites around him; that hurts nobody.

## The parts

Body, kit and face do not depend on each other, so that each can be changed alone.

- **Body** (`loader/src/own_body.c`): one place per character in `g_bodies`, read when it is first wanted. In the world the server says who plays
  (`/player-role`), on the character screen a small file does (`hotfix.osiris_mark`). It is drawn over that of Tan-2, whose movements it has.
- **Shield** (`shield.osm` beside `body.osm`, not needed): instead of Jolder's, for one with her kit. The same file format as a body, all on bone 0, middle at 0,
  front +Z, up +Y, metres. It is drawn where the game draws hers: 13734 indices on the back, 46824 in the hand and thrown, both with the front at -X and up at +Z; 2220 is
  what shines on it and is left out. On the back hers hangs on bone 42 (upper back) and never moves against it (`g_on_back` in `own_body.c`), so ours hangs there upright,
  its middle at 0, 1.30, 0.285 of the body at rest: 1 cm off Zavala's collar. Another place for another body: `shield.txt` beside it, `x y z size` in metres.
  The word `hidden` in `shield.txt` (alone or behind the numbers): none on his back at all, only the one that he throws; without it a shield hangs there. See **A shield out of nothing**. The thrown one is his at any distance as long as there is none on his back.
- **A shield out of nothing** (`unseen()` in `own_body.c`), what the game does with Jolder's at a Shield Throw, by the draws:
  - At rest: 13734 with the shaders of the sword on the back, and 1884 in the pass of the shadows (57328f53/f2be3069, constants 6256), both at the place that `g_on_back` gives.
  - The throw: gone from the back, then 2220 and 13734 with the shaders 0db7735e/0b61e4d2, with which it forms, already in the hand: 0.47 to 0.68 m from where it hangs and
    turned the other way (the third of the trace is -0.2; on the back it is 1.00 and 0.02 to 0.03 m). Then 13734 or 46824 as usual in the hand, and 46824 in the air.
  - After the hit 46824 with 5b9b581d/ee9eb5a5: hers fades while it goes on for 0.7 seconds, and lies unseen where that ended, about 5 seconds. Then one forms on the back.
  - On the back it is also 7524 while the camera is farther away, as in an emote, and 46824 while it is near, as just after a return from death. Then his body isn't drawn yet
    for some pictures: one within 6 m of the camera is taken for his (`EYE`).
  - First person: 46824 in the hand with f2646f2d and then 5567d780, and in the air as before. The one in the hand is left out: Tan-2's arms hold it right before the eye, and
    for 0.2 seconds nothing else could be seen. The one in the air is ours.
  - `hidden` leaves out 13734, 7524, 46824, 2220 and the shadow where it hangs. Where it forms tells whether it is in the hand, and then it is drawn, with its shadow, until it is gone.
  - Ours doesn't fade, so it is drawn while it goes on and not when it lies (`lies()`), with `hidden` or without.
  - Only within 0.75 m of where his own would be: another player's Jolder keeps hers unless she stands in him. Not seen in the game, there is no second player in TEST.
  - In 2 of 5 starts the first throw showed none in the hand: recordings that fell to about 30 pictures a second, and there the game sent no draw of a shield. Not seen again at
    about 50 a second, with Jolder (3 starts) or Zavala. Whether Jolder's is missing as well at 30 is not known.
  - `DRLOADER_CLIP_LOG=1` writes `own shield: in his hand` into the log. Without the game: `loader/tests/own_body_test.c`.
- **Kit** (`server/roster.py`): the client only knows skills that it has code for, so a kit is that of a character of the game. `roster.of(role)`
  says whose rules hold in a fight (`traits.py`, `kits.py`, `talents.py`, `inborn.py`); levels, talents and Ascend are the character's own. Abilities
  of others and rules are in `server/roster_kit.py`, in front of the class of the kit.
- **Rows** (`roster.rows`): RoleData like Tan-2's with the fighting part of the kit and the pictures of the face, ReliquaryData like that of the kit,
  and three items. The server adds them to its tables, the client gets them with `hotfix.rows`.

The legendary characters (Kabr, Ikora) have no Ascend in the game. A new character with such a kit has ours, like that of Osiris (`roster.ascend`): for 6
seconds after the first or second ability everything it does hurts 8, 10, 13, 16 or 20% more, by the step. With the kit of a mythic one, such as Jaren, it
is that one's.

Light Crystals for the talents come from the team level, as for Osiris. The draws do not have these characters.

## Bots and others with such a body

The game draws a bot who is h903 or h904 as Tan-2. The loader draws our body over that one, too:

- `server/bodies.py` says who stands where, ten times a second (`/player-others`): the player, everybody who has a character of ours, and those who really are Tan-2.
  `loader/src/own_others.c` goes by the place: a body that the game draws belongs to whoever stands nearest.
- The body of h904 has no shield of Jolder's on its back (`hidden`), and the one he throws is his own.
- When a bot throws his knife, the loader moves him as `first.dat` does, with `knife.osm` in his hand until `release`, and draws the flying knife. Everything else that
  a bot does has the movements of the game.
- As with `/player-role`, nothing is said while two games are connected to one server. Another real player with such a body was not tried.

Without the game: `loader/tests/own_others_test.c`, `loader/tests/own_body_test.c`.

## Limits

- Not as a kit: Tan-2 (the client asks for her relic), Estela and Tariq (their rules ask for the character), Osiris.
- Items of a character without a `head` of his own have the picture of the face. Talents still speak of the abilities of the kit, also if he has others.
- Voice, movements, first-person legs and the film of the most valuable player are Tan-2's.

## Checked

2026-12-31, TEST, h904 with the Sentinel shield of Destiny 2: on his back, in his hand and as it leaves it, drawn over Jolder's for comparison. Its shadow is still
that of Jolder's. First person and emotes were looked at later, with `hidden`. Not looked at: menus, another player's Jolder beside him.

2026-12-31, TEST, h904 with `hidden`: no shield while he stands, walks, jumps, in the slam, the punch, the Ward of Dawn and on the character page; it is in his hand as the arm
goes back, flies, and none comes back. That the shadow is left out is known from the draws, it was not compared in a picture.
Later that day: the emotes Cheer and Relax, death and the return, all without a shield, and a throw in first person, his in the air. Jolder with her own kit, first and third
person: every draw of her shield and its shadow stays the game's. Not looked at: another player's Jolder.

2026-12-31, TEST, h903 Golden Gun with `shots`: six shots counted down and over after the sixth; over after 12 seconds with shots left; every bullet from the first on is that of its gun;
1,250 on a Legionary of ordinary health, who fell; a death in the middle in first person, and his own weapon after the return. Without a game: weak spots, another character, another
place. The view button works after the Super only. Not looked at: Jaren in the game (his form has no such weapon, only forms from 90000 on count), PC controls, a controller, co-op.

Later that day, h903 with clips of its own for first person: draw, six shots, end and the weapon after it. With `release`, first and third person: the knife in his hand, six that fly,
six hits of 348 on the Legionary as Jaren has them, no fire, no streaks. PC controls in both views (a hidden window, the movement of the mouse given to the loader by a test build):
F, the view turns, one shot for each click, the end, walking and shooting after it, Q for the knives. Jaren with the same loader: Blazing Shot with its fire and 6 times 348, and his
Super. Not looked at: a real mouse, a controller, co-op, several enemies at once.

2026-12-31, TEST, h904 Ballistic Slam as a blank ability. Key 2 and touch with touch controls, key V with the PC controls (its icon there is no button to click):
each time one use, and a second press with an empty bar did nothing. No barricade and no script error. On the ground 0.7 seconds after the press, the flash 0.03
seconds after the fists in the recording, 900 damage (1125 in one run, not looked into) and the shield in the bar. Walking worked right after it.

2026-12-31, TEST, h904 Ballistic Slam. Space then 2 about 370 ms later works in midair. In open space both hands rise before
the Arc ring. The attack still moves forward. One close target took 974. Jump is manual. Only the local ability name changed.

2026-12-31, TEST, Training Ground, h904. Key 2 started second.dat (loader log). Zavala lunged and slammed the ground with lightning.
One Legionary took 974 damage in this run. The HUD showed 150 temporary shield during the slam and none at the seven-second check.
The rule requests six seconds. This run did not isolate expiry from damage taken.

In the game on 2026-12-30: four new characters (like Ikora, Jaren twice, and Kabr with Jolder's Super) in the list, in Haven and in fights (the first two in an older version); their
abilities and Supers; energy back for a kill; the field and the dome of a Super with their numbers; four heads in the list. Osiris, Tan-2, Kabr and Jolder
beside them as before. The page of the fireteam, the film and the results of a strike that was ended by hand (Zavala). The glow of Tan-2's sword was on the page of the
fireteam beside them; since `hotfix.no_sword_glow` only she has it (Tan-2, Cayde and Osiris looked at). The profile has a figure of the game's own, not the character. The strike The Pit with Zavala through all of its steps to the results, moved from step to step and
with the enemies worn down by the console; death and return (Zavala, Cayde and Osiris). A talent, a level of an ability and the first step of Ascend (Zavala), all
three still there after a new start. Not looked at: a mission played as usual, the helmet button, and several players on one of these screens: the loader
draws one body, that of the player, on the nearest body of Tan-2.

The Super of Jolder (229) used to work once per start of the game, for her as well. The client sets `isDuringSuperAbility229` when it begins and clears it
at the end of the dome (`SkillShield1.OnFinish`), on the owner of the dome. It looks for the owner in `Summon_ownerID`, which the server did not send, so the
Super never ended. Now it does (`OWNED` in `server/scenery.py`): three in a row with Zavala, two with Jolder.

`tools/test_roster.py`: made-up tables, no game needed; with Python 3.11 it also runs what the client gets, against stand-ins. `tools/test_roster_story.py`: the story pages.
