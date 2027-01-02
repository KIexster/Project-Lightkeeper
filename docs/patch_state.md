# The game stays at "Updating configuration files... 4.00%"

Issue #776. The bar stood at 4 % for good, without an error, at every start. Found on 2027-01-02 with client data 202612300408.

## Why

1. The game compares its own `LocalData/Patch/patchmd5_android64_emulator.txt` with the one of the server, and the server gives the one in `dump` (`sdk.md`, "Patch check").
   If they are the same it says `patchmd5 version equal, skip patch` and starts. If its own is another one or is gone, it begins to patch.
2. The first thing it does then (`download-shadercachelist` in `LauncherLog-*.txt`) is to delete `LocalData/Cache/LocalShaders/vlk`. What we saw is that one thread asked
   for that folder 150,000 times in 22 seconds and never got further. It fits Python's `shutil.rmtree`, which compares `st_ino` of `lstat()` and `fstat()` and refuses a folder
   where they differ, as a symbolic link. In the loader they always differed: a hash of the path in one, the file index of Windows in the other.
   With the same number in both, the game goes on.
3. That alone is not enough. It then asks `g108na.gph.easebar.com/Global/<version>/` for the lists, and with those (tried, served from `dump`) for a `downlist` of archives that only
   the CDN has. `sdk.c` leaves such a request open. So a patch can never be finished here, and the loader keeps the game from beginning one.

## How one gets there

| What was tried | What the game did |
|---|---|
| a healthy copy | starts |
| another `patchmd5` in `runtime` than in `dump` (`dump` was updated since) | 4 % for good |
| its own `patchmd5` deleted | 4 % for good |
| 4 KB of zeros in the `Patch5.mpkinfo` of `runtime` | checks all files (up to 45 s), deletes its `patchmd5`, and then the same |
| the next start after that | the same again, although the index was whole by then |
| no `patchmd5` on the server | asks again every 10 seconds: that is another fault |

The loader never touches `dump`. What the game deletes there is noted in `runtime\whiteouts.txt`, and hidden from then on. That is why a new copy of the data did not help.

## What the loader does

- `fstat()` gives the `st_ino` of `stat()` (`ino_of` in `shim_fs.c`).
- Before the game starts, `patch_forgive` in `vfs.c` looks at the two `patchmd5`. If the game's own is another one or was deleted, and `dump` has one, the folder
  `runtime\external\files\LocalData\Patch` is moved to `runtime\old-patch\N`, and what was deleted in it is there again. Nothing is deleted, `dump` and the saves are not touched, and
  the log says `patch: ...`. The folders in `old-patch` are of no more use and can be deleted.

If an index in `dump` itself is damaged, this does not help: the game finds that at each start. Let the game in MuMu Player repair it and run `tools/mumudump.py` again.

By hand, with an older version and the game closed: give `runtime\external\files\LocalData\Patch` another name, and delete the lines with `/LocalData/Patch/` from
`runtime\whiteouts.txt`. Only the first of the two is not enough.

## Checked

- `libc_test` (`loader/tests/libc_test.c`): `same_files` and `left_patch`.
- With the game, out of sight: each of the stuck states above, made on purpose, reaches `start-gameplay`; after a damaged index, at the next start. Offline run, and a run into Haven with the emulator.
