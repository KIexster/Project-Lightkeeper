# Prepare: how the data of the server is made, kept and exchanged

The server reads people, enemies, shops, missions and more from files that are made from the player's own copy of the game. **Prepare** in the
launcher (`launcher.md`) runs `tools/prepare.py`, which makes them: `tools/staticdata.py` reads the packs of the game, without starting it (next section). Only if
that does not go well, it starts the game twice, out of sight, with a server and a save of its own, and `tools/gamedata.py` reads the running game. This page says what is kept, what makes it useless and what happens when it is stopped.

For a game copy outside the checkout, use `python -I tools/prepare.py --dump "D:\Game Copy"`.
Both the local patch server and the loader use that folder. Relative paths for `--dump` and
`--loader` start at the directory from which you run the command. The checkout keeps its own
server overrides, temporary save and generated data.

## The packs are read first

AntmanIV proposed it: what the client has in its memory in Haven is in its packs, too. `tools/gamefiles.py` reads them (its first lines say how they are built) and
`tools/staticdata.py` makes the same files from them as `gamedata.py` does from the running game. No code of the game is run: the tables are bytes that `tables.py`
knows, and the quests, dialogues and skills are modules that only build a dict, for which some 30 instructions are enough. What the scripts and level scripts are scrambled with
follows from the player's own files; it is not in our repository.

It gives all or nothing. Each file has to have the MD5 of the game's index, each script the checksum of zlib, each level script its size; an instruction, a
type or a form that is not known is an error. Then `staticdata.py` ends with `unreadable TEXT` (in `runtime/prepare/packs.txt`), nothing of it is used, and the
running game is asked as before. Two things that are easy to get wrong:

- A file can be in several lists. The one with the highest id is in use, not that of the last pack or the last place.
- `Patch.delete_mpkinfo` takes files away, and they stay in the other lists. Without it a level script that an update had removed came back.

The numbers of the instructions come from `tools/opmap.py`. 19 of them are not in the library's code and are known by where the interpreter handles them, and that is
another place in each client. Until 2026-12-31 it knew those of 1.3 and 1.4, and with 1.0.55905540 the packs ended with `19 instructions have no name`. Now it has a second set for
that client, each read off the code of its handler. The order of the handlers is not the same there (`GET_LEN` and `MATCH_KEYS` have changed places), so a set is only used
if it knows every one and gives no name twice. Compared the same day with what the running game had given (1.0.55905540): 935 tables and 837 level scripts, all the same;
the packs were read in 25 seconds.

Compared on 2026-12-31 with what the running game had given (1.3.61482375): with data 202612222252, 278 tables, 283 skills, 430 scripts of quests and 848 level
scripts, and with data 202612152206, 137, 43, 2 and 55. All were the same, except that some quests now have the values of a `Vector3` where the running game gave less.
The packs have more: 1,560 level scripts, the skills of enemies that nobody had met, and the two tables that need the player (below). `rpc_names.json` has 660,000 names instead of
230,000, because all scripts are read and not only those that the client had loaded.

The record says `packs: true`. Files that the running game made are replaced by those of the packs once, the next time that somebody presses **Check**. If the packs cannot be read, they
stay. `--from-game` does not look at the packs.

## A generation and its record

A generation is `tables/`, `levels/`, `rpc_names.json`, `opmap.json` and `tables.zip` in `runtime/`. Beside them, `runtime/prepared.json` says:

| Field | What |
|---|---|
| `game.client`, `game.data` | the version in the APK's manifest, and the number of the newest download in `LocalData/Patch/orbit.txt`. Only for people: the file is what the game last *asked for*, so it does not decide anything |
| `game.apk`, `game.library`, `game.patches` | these decide: SHA-256 of the names, sizes and CRCs in `base.apk`, of `libGame.so`, and of the names and sizes of the `Patch*.mpk` |
| `tool.output` | `OUTPUT` in `tools/generation.py`. This decides, too |
| `tool.sha256` | the scripts that made it, to know later |
| `groups` | the groups of `gamedata.py`: `complete`, or `without` and the names that are missing. For level scripts, skills and scripts of quests only some names are known beforehand, so `complete` means: those, and enough of the others |
| `absent` | the names that this copy did not bring, so that nobody looks for them each time |
| `files` | size and SHA-256 of each file |
| `unchanged` | the client had its own tables when they were read, see below |
| `packs` | they come from the packs, not from the running game |

Not used: the times of the files, which change when one copies them (`half.txt` did, before 2026-12-29), and the `*.mpkinfo`, which the game itself writes
again when it starts. A `Patch*.mpk` with other contents and exactly the same size would not be noticed; reading 20 GB each time would take too long.

It is the game's own data: it stays in `runtime/`.

## What is used again

`prepare.py` first compares the record with the copy of the game, and each file with its SHA-256. That takes less than a second to a few seconds.

| It finds | It does | It says |
|---|---|---|
| the same game, all files as they were | nothing, the game does not start | `reused` |
| the same game, but files are gone or changed, or `gamedata.py` wants a table that the record does not know | the good files stay. Only the time that brings the others: the first one (tables, names, instructions), the second one (level scripts, skills of the enemies, scripts of the quests, conversations), or both | `repaired` … `done` |
| a time that was finished before it was stopped | goes on after it | `resumed` … `done` |
| another copy of the game, another `OUTPUT`, or no record | both times | `done` |

The game gives all that it has in one time; one table alone cannot be asked for. So what only the game can bring costs a whole time. The next two
sections say how that is avoided, and the third one how such a time is shorter.

### New tables come from `tables.zip`

Until 2026-12-31, every change of the server that reads one more table made **Prepare** start the game again: 20 commits in the two days before did that.
But the client had shown the table the last time, too; nobody had written it down. Now `tables.py --library` keeps all tables of the dump, as they are in the
game (about 810 of them, 7 MB). `generation.from_library` takes a new name from there in less than a second.

- A name that is not in the library was not in the client either, so it is `absent`, as after a time of the game.
- One that was there before and is not in the library (somebody had opened its page) needs the game, as before. So do those in `gamedata.LIVE`, the names of the calls, and
  all of the second time.
- `gamedata.py`, run by hand, does not write the library: the client can have tables that the server has changed.
- The library is made the next time that the game runs. A lost or damaged one does not start the game by itself.

### Another folder with the same game

A new worktree or clone has an empty `runtime/`. If `prepare.py` finds no files of this copy of the game there, it looks in `runtime/prepare/previous`, in `runtime/` beside
the `dump/` that it was given, and in the checkout that the worktree belongs to. A generation of the same game and the same `OUTPUT` is copied, and each
copy compared with the SHA-256 of its record. What it lacks is made here. The other folder is only read. `--fresh` takes nothing over.

So going back to the version of the game before does not need the game either.

### Only what is missing

If the second time only has to bring some files, `DRGATE_MISSING` tells the server so, and the client is not asked for what is there: 55 things instead of 1,123 with
the files of 2026-12-31. Some skills come with an enemy that does not name them (the tanks), so if a skill is gone, all enemies are shown again.
The scripts of the game are not read again then, either (`gamedata.py --late`): the tables and names that come from them are there.

Shorter in a whole one, too: two programs read the game at the same time (`gamedata.READERS`; more would need too much memory), many small reads come from pages that are kept (`pages.py`), and the
enemies show a blow each second instead of every three. 
Measured on 2026-12-31 on one computer, with files that Windows had already read:

| What | Before | Now |
|---|---|---|
| all of it (`--fresh`, empty `runtime/`) | 21.6 minutes | 12.0 minutes |
| three level scripts and one script of a quest are gone | 12 minutes (2026-12-29) | 3.1 minutes |
| two tables are gone | 4 minutes (2026-12-29) | 5 seconds, no game |
| an empty worktree, the main checkout has files of the same game | 21.6 minutes | 20 seconds, no game |
| nothing to do | 0.5 seconds | 1.4 seconds |

The files of the whole one were the same as those of the old way, each table and level script, with the same 272 skills. In a first try an enemy left one second after its last blow, and the
last skill of a tank was not loaded; now it stays for three seconds more, as before.

What makes a generation useless: an update of the game (another APK, library or set of patches), and a higher `OUTPUT`. Raise that number
when a tool writes files in another way and the old ones are wrong. For a table that is new in `gamedata.py` it is not needed.

Files that were made before there was a record have none, and nobody can tell which game they are of. One can play with them as before. The first time that
one presses the button in **Settings**, all of it is made again, once. The old ones are not mixed in (see "What the new files lack").

`--fresh` makes all of it again although it is whole.

### The client's own tables

At login the server changes rows of the client's tables (`hotfix.rows`: the hardest form of Morgran's Prey in `ActivityRuleData`; later the places of Front
Lines in `FlashEventData`). The client keeps a changed row somewhere else. What `tables.py` then finds in the table is nonsense: on 2026-12-30, activity 3001401
was gone and a row `78` with a list was there instead, and `missions.dungeons` ended with an error for every mission. A first Prepare is not affected, because its server has no
such tables yet. One that only brought missing files was. So:

- `prepare.py` starts its server with `DRGATE_PREPARE=1`, and `hotfix.rows` changes nothing.
- `tables.py` does not write a table whose rows are not all of one kind (no table that it reads is like that), or that cannot be read. The others are written.
- `prepare.py` looks at these two tables even if they are as the record says, and makes a changed one again. Tables that are `absent` in a record without
  `unchanged` are looked for once more: a changed one could also end `tables.py` before it came to them.

### The tables that need the player

`DestinyCardGroupData` and `MutatedShieldSkillItemData` come only when somebody has opened a page (`launcher.md`). `gamedata.py`, run by hand, still writes into
the files in use, and then writes the record again. If those files are of another game or not whole, it removes the record instead, and **Prepare** makes them again. When **Prepare** makes files again for the same game, it
keeps the ones that only the player could bring. With another version they are gone, like all the others.

### The names of the calls

`rpc_names.json` comes from the scripts that the client has loaded at that moment, and it loads those of a page when somebody opens it. So two dumps of the same
game do not have the same names: on 2026-12-31 one that was made while somebody played had 229,580, and the one of **Prepare** 225,597. 4,469 were missing,
half of them methods of classes such as `ActivityPVETowerContentUI`, `PeakBoardMainUI` and `ArchiveRoleRelicUI`, and among them two calls that the server
answers (`Trove.GetAllTaskReward`, `Space.TakeDownloadReward`). 486 were new, and no number had two names.

So for the same game (a record that can be used, and a file as the record says) the names are joined: a new name stays as it is, and an old one is added if its number is
free and is the one that belongs to the name (`rpcnames.index`). `gamedata.py`, run by hand, does the same.

### What the new files lack

Only files in the record are kept. When there was no record, or somebody has put a file into `tables/` after it was written, nobody can tell which game that
file is of. It is not mixed in. It goes to `runtime/prepare/previous` with the others, and `prepare.py` says `left N files and M names …`. The
list is in `runtime/prepare/left.txt`. After a change of version there is no such line, because the old files are then of another game.

On 2026-12-31 there was no record, and 54 tables were left behind: 41 that `gamedata.py` does not make (somebody had made them with `tables.py`; the server does not read
them), two that need the page of Mutated Shield, and 11 skills of enemies that did not load this time.

Who knows that they are of this copy of the game can take them over with everything closed. This copies what is missing, joins the names and writes the record again,
so that they are kept from then on:

```powershell
python -I -c "import sys; sys.path.insert(0, 'tools'); import generation as g; old = 'runtime/prepare/previous'; g.keep(old, 'runtime', {*g.files(old)}); g.refresh('runtime', 'dump')"
```

## How a new one takes the place of the old one

All is made below `runtime/prepare/next`. The files in use do not change until the new ones are whole.

1. `next/server` is a copy of `server/`. Its modules look for `../runtime`, so they read the new files, in `next/runtime`, without a change in them. The copy gets
   `--root`, the real folder, for the patch files of the title screen (`drserver.py`).
2. Each of the two times works on `next/runtime`. When it has gone well and its files are whole, they become `next/good`, with `state.json`: which game, what is
   still to do, the SHA-256 of each file.
3. **Check**: the files that the server cannot do without are there, there are enough level scripts, skills and scripts of quests, and each file is JSON to its end. Is
   something wrong, the new ones are not put to use.
4. **The exchange**: `runtime/prepare/activate.json` is written, the record and the four parts in use are moved to `runtime/prepare/previous`, and the new ones
   into `runtime/`, the record last. Whole folders are moved, so no file of the old version is left among the new ones.

Moving four things is not one step for Windows. So:

- **The computer or the launcher stops in between**: the journal is still there. The launcher then shows **Prepare** instead of **Play**, and `prepare.py` ends the
  exchange in seconds, without the game.
- **A file is in use**: what was moved goes back, and the new files wait in `next/good`. The next try only has to move them.

The generation before stays in `runtime/prepare/previous`, until the next exchange. To go back to it by hand, with everything closed, move its files to `runtime/`. **Prepare** will notice
if it is of another version. When it makes room there, `prepare.py` deletes only the files that the record of that generation names and that it has therefore made. Everything else (a file that somebody has put into `tables/`, or
files without a record) stays, in `previous.old1`, `previous.old2`…

It never touches the saves: not `gate_db.json`, not `saves/`. Its own game plays with `runtime/prepare/save.json`.

## When it fails or is cancelled

The launcher says at which step, and why. The files that were in use are still in use. Press **Prepare** again: a time that was finished is not done again; the one that was
stopped begins from its start. What one time has half written is thrown away.

What was begun with one version of the game is not used for another one, and not if one of its files has changed.

| Look at | For |
|---|---|
| `runtime/prepare.log`, `runtime/prepare/server.out.txt` | the server |
| `runtime/prepare/packs.txt` | the packs: why they could not be read |
| `runtime/prepare/gamedata1.txt`, `gamedata3.txt` | what each time has read, and what is missing |
| `runtime/drloader.log` | the game. `prepare.py --show` shows its window |

Only one `prepare.py` can run in a folder (`runtime/prepare/lock`; Windows opens it again when the program ends).

It needs about 600 MB for a while (`next`), and `previous` keeps about 200 MB.

### A read that does not go well

The game goes on running while `pydump.py` reads about 84,000 code objects out of its memory, for two minutes. On 2026-12-31 one of them had no name that could be
read, `rpcnames.py` ended with a `TypeError` at it, and `prepare.py` only said `rpc_names.json is still missing`. The same try a second time went well. Now:

- `pydump.py` reads such an object again, up to four times in all with 20 ms between (`steady.py`). Then it goes on without what it could not read, and says how many there were.
- `rpcnames.py` passes over an object without a name.
- If one of the three tools that work on the dump still ends with an error, `gamedata.py` makes one more dump. After the second one it goes on, and the check of the files says what is missing.
- `prepare.py` names the file of the table above that has the error.

`pydump.py` keeps pages of the memory (`pages.py`). An object that is read again is read without them, or the second read would give the same as the first.

## The lines for the launcher

`step N 6 TEXT` for each step; before them `resumed` or `repaired`; at the end `reused`, `done` or `failed TEXT` (exit code 1). Before `done` there can be
`left TEXT` (see "What the new files lack"); the launcher does not show it yet.

## Tests

`python -I tools/test_prepare.py` needs neither the game nor its data: a made-up copy, and a client that only writes the files. It has the first time, the same version
again, missing and half files, stops in both times, a new version, the power off before every single move of the exchange, files in use, names and files that the new ones lack, reads that do not go well, and the saves.

In the game (1.3.61482375, data 202612222252, 2026-12-29), with an empty `runtime/`: the first time 4.5 minutes; everything was killed one minute into the loading of the second
one; the next try said `resumed` and did only the second one, 12 minutes; then 1547 files were in use. Once more: `reused` after half a second. With `SpaceData.json` gone and half an `opmap.json`: `repaired`,
only the first time, 4 minutes (that was before `tables.zip`). The save beside them was the same, byte for byte.

On 2026-12-31, the same version, in a folder of its own. Without a record: `done` after 22 minutes, `left 54 files and 4468 names`, all the old files in `previous` as they were.
Then the command above took them over, a wrong name was put in the place of `OnTeleportIn`, and `SpaceData.json` was deleted: `repaired`, only the first time, 5 minutes. No
file and none of the 230,146 numbers was lost, and `OnTeleportIn` was back.

`python -I tools/test_staticdata.py` makes up packs of its own and damages them: cut off, changed bytes, two versions, removed files, unknown instructions, wrong keys. Each has to end in an
error.

On 2026-12-31, the same version, with the packs: 44 seconds from nothing, 54 with files that the running game had made (none was lost), 2 when there was nothing to do. With these files
the game entered Haven and Morgran's Prey, and six of seven enemies used an attack that had no data before. With `staticdata.py` made to fail and a level script and `opmap.json` gone, the
running game brought both, in 10 minutes, the same as before.

## Still open

- The packs are only tested with client 1.3.61482375. With another one that is built in another way, the running game is asked.
- The repeated reads and the second dump are tested without the game only: in the runs of 2026-12-31 every read went well.
- The launcher does not show `left`. Who uses only the launcher finds it in `runtime/prepare/left.txt`.
- Tested with one real version of the game only. The change of version is tested with made-up copies.
- Two preparations do not bring exactly the same skills of the enemies: 239 and 240 of them, once. `gamedata.py` has no list of all of them, so one that did not load is not noticed.
- **Play** does not compare the version. Who changes the game by hand, and not with the launcher, has to press **Check**. The launcher could compare `game` of the record when it opens; it would have to read
  the APK and hash `libGame.so`, half a second.
- `gamedata.py`, run by hand, writes into the files in use. Whoever stops it in the middle has half a file; **Check** finds it.
- There is no button to go back to the generation before.
