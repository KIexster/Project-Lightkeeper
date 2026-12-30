<p align="center"><img src="docs/images/banner.webp" alt="Lightkeeper" width="100%"></p>

# Project Lightkeeper

A preservation project for **Destiny Rising** (NetEase, Android). The official servers shut down in
February 2027; this project runs the game on Windows and replaces the online services with a local
server emulator, so the game stays playable afterwards.

**This repository contains no game files.** Everyone supplies their own legally obtained copy of the
game (APK, OBB and data). Only our own code and documentation live here.

## How it works

The APK already ships `libGame.so` built for **x86_64**. Instead of recompiling or rewriting the
engine, `drloader` is a native Windows program that:

1. Loads the game's ELF libraries into memory (custom ELF loader, `fs:`→`gs:` TLS rewrite).
2. Resolves their Android imports with our own implementations on top of Win32 (a "bionic shim").
3. Provides a minimal fake JVM/JNI that answers the engine's calls into Java, including the NetEase SDK.
4. Bridges Vulkan to a Win32 window, mouse/keyboard to Android input events, OpenSL ES to WASAPI.
5. Keeps networking **off** by default. With `--server PORT`, every connection goes to the local
   server emulator on loopback; nothing ever reaches the official servers.

## Status

| Milestone | State |
|---|---|
| M0 Toolchain (clang, CMake, Ninja) | done |
| M1 Loader: libraries load, all constructors run | done |
| M2 Engine init: fake JNI, APK assets, overlay file system, Python scripts run | done |
| M3 Image: Vulkan on a Win32 window | done |
| M4 Input (mouse as touch, keyboard) and audio (OpenSL ES) | done |
| M5 Server emulator: launcher, patch check, SDK login, login server, game server | **in progress**: most of the game can be played alone, see below. Next: what the bosses do, other players |

### What you can play

- **Story:** the quests (`docs/quests.md`) and the missions of the story (`docs/prologue.md`, `docs/unsheathed.md`; many of the later ones are worked
  out from their level scripts, `docs/missions.md`)
- **Haven and the open world:** talk to people, football (`docs/football.md`), arcade machines, benches and the cat (`docs/haven.md`), fishing
  (`docs/fishing.md`), bounties (`docs/bounties.md`), and other places with chests, enemies and loot, on foot or with a Sparrow (`docs/sparrow.md`)
- **Characters:** 22 of them with most of their abilities, and weapons and artifacts that you can upgrade (`docs/upgrades.md`), the board Emanare
  (`docs/emanare.md`), Relic Enchantment (`docs/enchant.md`), the shops and the draws
- **Fights:** strikes, operations, raids and the Legendary Campaign (`docs/strikes.md`; the shields of the enemies: `docs/shields.md`), Showdown on the
  Leviathan (`docs/leviathan.md`), Morgran's Prey (`docs/prey.md`), Legacy (`docs/legacy.md`), the Realm of the Nine (`docs/nine.md`), Operation Cordon
  (`docs/cordon.md`), Mutated Shield (`docs/mutated.md`), Shifting Gates without other players (`docs/shifting_gates.md`), Bulwark Ops for one player
  (`docs/bulwark.md`) and the Training Ground (`docs/training.md`)
- **Other games:** Sparrow races against five bots (`docs/races.md`), card duels against the characters (`docs/duels.md`), Iron Commander
  (`docs/commander.md`)
- **Progress:** the season with its quests (`docs/season.md`), the profile with its emblems and titles (`docs/social.md`), the rankings
  (`docs/rankings.md`)

### How close is it to the live game?

The goal is to keep the game as it was. It is not there yet:

- **Close to live:** what is in the game's own files (places, people, texts, items, most numbers), and what somebody has recorded or filmed, such as the
  strike The Pit.
- **Guessed:** what only the live server knew. Above all which enemies come when in many missions and raids, and which attacks bosses use.
- **Changed on purpose:** some things are easier, because you play alone what was made for a team. A few are open that you could not get otherwise, such as
  all characters. What cost money costs Lumia Leaves, a currency of the game.
- **Missing:** fireteams, matches against other players, clans, and special rules of some activities and bosses.

The full list, with the reasons, is in [issue #347](https://github.com/KIexster/Project-Lightkeeper/issues/347). If something feels different from live and
is not in it, please write it there.

**Do you still play the live game?** The servers close on February 21, 2027. After that nobody can look up any more how it was, so videos and recordings
help most now: [issue #187](https://github.com/KIexster/Project-Lightkeeper/issues/187) says of what, and how to share them. Keep recordings private, they
hold account ids and the names of other players.

Details, findings and decisions: [`docs/port.md`](docs/port.md) and [`docs/network.md`](docs/network.md).

## Layout

| Path | What |
|---|---|
| `loader/` | `drloader` (C17, clang): ELF loader, bionic shims, JNI, Vulkan, input, audio, SDK |
| `launcher/` | `lightkeeper.exe` (Rust): options and saves in a window, then the server and the game together (`docs/launcher.md`) |
| `server/drserver.py` | Local server emulator (HTTP/HTTPS with its own CA, patch files, login, gate logging) |
| `tools/` | Copying your game out of MuMu Player (`mumudump.py`), listing the packs it lacks (`packs.py`), making the files that the emulator needs from it (`gamedata.py`); analysis scripts: disassembly helpers, dex strings, read-only memory search, Python code object dump, ETW/pktmon packet extraction, KCP session decoder |
| `docs/` | Project notes |
| `toolchain/env.ps1` | Puts the local toolchain on `PATH` |

Not in the repository (local only): `dump/` (your device copy of the game, which also holds your
login tokens: **never share it**), `runtime/` (logs, captures, the emulator's CA key), `toolchain/`
downloads and `build/`.

## Building and running

Requirements: Windows 10/11 x64, LLVM/clang, CMake, Ninja, a Vulkan GPU, Python 3 (for the server).

```powershell
. .\toolchain\env.ps1
cmake -S loader -B build\loader -G Ninja
cmake --build build\loader
.\loader\run.ps1                       # offline: starts the launcher
```

With the server emulator (two terminals):

```powershell
python -I server\drserver.py --port 47000
.\loader\run.ps1 --server 47000
```

Or both at once, with one program: [`docs/launcher.md`](docs/launcher.md).

The emulator reads the game's own tables from your copy: who stands where, what things cost, what a hit does. Without them
Haven is empty, and there are no enemies. The launcher takes them from the game with one button (**Prepare**), and so does
`python -I tools\prepare.py` ([`docs/prepare.md`](docs/prepare.md)). By hand, `tools/gamedata.py` takes them from the running game, once (it only reads):

1. Start both as above, log in, and when you stand in Haven: `python -I tools\gamedata.py`
2. Close both. Start the emulator with `$env:DRGATE_LEVELS = "1"` set in its terminal, and the game. Stand in Haven until
   the emulator says that the client has loaded everything (about three minutes), and run `python -I tools\gamedata.py`
   again: now it also gets the places and the skills of the enemies.
3. Close both. From now on start them as always (`$env:DRGATE_LEVELS = ""` in that terminal).

Useful options: `--touch-keys` (WASD, Space, E... press the touch buttons, see `docs/window.md`), `--mouse` (the game's own mouse and keyboard controls, see `docs/mouse.md`), `--upscale MODE` (draws the world at a lower size and scales it with SGSR, FSR 1 or FSR 3.1, see `docs/upscaling.md`), `--run-seconds N`, `--capture-frame N`, `--tap SEC,X,Y`, `--log-level 3`, `--debug`.
Do not press **"Repair Game"** in the launcher: it would delete the game's resources.

## Contributing

Contributions are welcome, including AI-assisted ones. Start with [`CONTRIBUTING.md`](CONTRIBUTING.md) (setup and open tasks) and read [`AGENTS.md`](AGENTS.md): it has
the project rules, build/run/debug workflow and conventions, and it is what coding agents should load.

## Ground rules

- No game assets, binaries or keys are distributed.
- The loader never connects to NetEase's servers, and the project does not touch the live service or
  its anti-cheat.
- Captures, logs and dumps of a personal account stay private.

## License

The code and documentation of this project are licensed under the
[GNU Affero General Public License, version 3](LICENSE) (AGPL-3.0-only). You can use, change and share them. If you
distribute a modified version, or let people play on a server that runs one, you must offer them its source code under
the same license.

An additional permission allows combining the project with the game's own closed-source client. The license covers only
our work: it gives no rights to Destiny Rising, its files or its trademarks, which belong to their respective owners.
This project is not affiliated with NetEase or Bungie. Details: [`NOTICE.md`](NOTICE.md).
