# Antonio (h111)

Antonio was never published. The client has how his skills work (`Skill111`, `Buff111`, `SkillSpell111`) and his relic, but no rows for him in
`RoleData`, `ReliquaryData` or `ItemData`, and no body. Here he is one of the new characters (docs/new-characters.md), with the number that the
game had for him: the folder `runtime/characters/h111/` is all of him. Without it nothing changes, and a save in which he was the last character
begins as Wolf.

## Different from live

| What | Live | Here | Why |
|---|---|---|---|
| Antonio | not in the game | a character like the others, from the first login | Ours |
| His abilities, talents and passive | never published | those of Gwynn (h103) | borrowed: also a Void Warlock |
| His Super | never published (520) | Nova Warp: he goes where he likes, gathers blasts and blinks (`roam`) | Ours |
| How he moves, his pictures | none | those of Tan-2 (h104) | `own_body.c` knows how to draw another body over hers |
| His weapons | none | auto rifle `aw01c02`, machine gun `aw16c01` | what his own unfinished row in the client begins with |
| His body | none | the player's own files; in his Super a second one, corrupted by SIVA | Ours |

## character.json

```json
{
  "id": "h111", "name": "Antonio", "relic": "Particle Shaper", "face": "h104", "weapons": ["aw01c02", "aw16c01"], "bareBack": true,
  "description": "An independent scholar. He prefers Doctor.",
  "kit": {"like": "h103", "super": {"name": "Nova Warp", "roam": {"seconds": 15, "charge": 0.8, "waits": 3, "tap": 0.4, "damage": 900, "radius": 8,
                                                                  "blast": 0.12, "blink": 0.05, "again": 1, "metres": 5.6}}}
}
```

Beside it: `body.osm`, `super.osm` (the second body) and the clips of the Super, `super.dat` and so on. Models, pictures and movements are the
player's and never go into the repository.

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

Not seen: a blast that is held, enemies, other players, the seven tests of `test_roster.py` that need Python 3.11.

## Open

- His own skills: 2513, 2705/2708, the passive 2565 and the Super 520 with 584. They need rows, and a module for what they do.
- The client asks for voice lines of his own (`char_antonio_combat_super_0060`). Whether its packs have any has not been looked at.
- His effects (Void and SIVA), pictures of his own and a switch in the launcher.
- The film of the most valuable player and the results screen.
