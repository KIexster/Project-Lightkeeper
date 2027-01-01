# Antonio (h111)

Antonio was never published. The client has how his skills work (`Skill111`, `Buff111`, `SkillSpell111`) and his relic, but no rows for him in
`RoleData`, `ReliquaryData` or `ItemData`, and no body. `DRGATE_ANTONIO=1` (emulator) makes him a character; without it nothing changes, and a
save in which he was the last character begins as Wolf. **First step.**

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

## Seen in the game

On 2027-01-01, with touch controls and without a window, in Haven and in space 100201:

- He logs in with his own body, name, element and weapons, and the character screen shows him.
- The first ability (219) and the Super (220) work with the animations of Gwynn. The second body is there from the first picture of the Super (1 s after
  the button) until its end after 10 s, and then the first one again. Nothing of Tan-2's body was seen in between.
- Her scythe is in his hand in the Super, and folded on his back otherwise. It comes with her row of ReliquaryData.
- The only script error (ImpressionData 48018) is there with Gwynn and without `DRGATE_ANTONIO`, too. A run without the emulator reaches the first frame.

## Open

- Not seen yet: him running (`--walk` did not move him in Haven), a fight, other players.
- His own skills: 2513, 2705/2708, the passive 2565 and the Super 520 with 584. Like Osiris he needs rows for them and a module for what they do.
- Light Crystals: nothing gives him any, so his talents stay closed. Osiris has his from the team level (`osiris.CRYSTALS`).
- The film of the most valuable player and the results screen show Tan-2's body (`hotfix.osiris_film` and `osiris_result` are only for Osiris).
- His effects, his animation for the Super, pictures of his own and a switch in the launcher.
