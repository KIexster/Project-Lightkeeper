# Antonio (h111)

Antonio was never published. The client has how his skills work (`Skill111`, `Buff111`, `SkillSpell111`) and his relic, but no rows for him in
`RoleData`, `ReliquaryData` or `ItemData`, and no body. `DRGATE_ANTONIO=1` (emulator) makes him a character; without it nothing changes, and a
save in which he was the last character begins as Wolf. **First step. Not tried in the game yet**, only in `tools/test_antonio.py`.

## Different from live

| What | Live | Here | Why |
|---|---|---|---|
| Antonio | not in the game | a character like the others, from the first login | Ours |
| His skills, Super, talents and their texts | never published | those of Gwynn (h103) | borrowed: also a Void Warlock, and her Super makes another form of her |
| How he moves, his pictures | none | those of Tan-2 (h104) | `own_body.c` knows how to draw another body over hers |
| His weapons | none | auto rifle `aw01c02`, machine gun `aw16c01` | what his own unfinished row in the client begins with |
| His body | none | the player's own files; while he is in his Super, a second one | Ours |

## How it is made

- `server/antonio.py` makes his rows from the player's own tables: those of Gwynn, with the looks and the animations of Tan-2. The server gets
  them in `gate.game_table`, the client at the login through `hotfix.rows`, as for Osiris (docs/osiris.md).
- `antonio.acts` is who he fights like. Traits, talents, kits and passive energies go by it; his levels are his own (`Traits.who`, `Talents.has`).
- `loader/src/own_body.c` holds several bodies now (`g_bodies`), each with its mesh, pictures and stance. `/player-role` says `h111`, and
  `h111-super` from the moment the emulator puts him into the form of his Super until he leaves it (`antonio.body`). The loader asks for it all
  the time and gets the answer within about 0.1 s. Each draw picks its body once (`t_body`), because another thread may change it meanwhile.
- The files are `runtime/antonio/body.osm` and `runtime/antonio/super.osm`, in the format of docs/osiris.md. Never in the repository. Without the
  second one he keeps the first in his Super. Both are read into the graphics memory at the start if they are there.
- A model with one big picture can be cut into pieces of 1024 pixels with an edge of 8 that repeats the neighbour; triangles on a border are split.

## Open

- To see in the game: whether the animations of Gwynn fit Tan-2's skeleton, what her scythe looks like in his hand, and whether a shader of her
  Super draws Tan-2's body once more (`own_body.c` only knows that of the fire).
- His own skills: 2513, 2705/2708, the passive 2565 and the Super 520 with 584. Like Osiris he needs rows for them and a module for what they do.
- Light Crystals: nothing gives him any, so his talents stay closed. Osiris has his from the team level (`osiris.CRYSTALS`).
- The film of the most valuable player and the results screen show Tan-2's body (`hotfix.osiris_film` and `osiris_result` are only for Osiris).
- His effects, his animation for the Super, pictures of his own and a switch in the launcher.
