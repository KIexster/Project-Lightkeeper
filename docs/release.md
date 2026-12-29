# Making a release

A release is a `.zip` that somebody can extract and play with: the launcher, the loader, the server, the tools, the source code and a
Python of its own. It never has anything of the game in it.

## What the player does

Extract it, open `lightkeeper.exe`, choose the APK and the data folder, press **Prepare** once (about twenty minutes) and **Play**. No console, no
Python, no OpenSSL, no Visual C++ package. If one of these is needed again, it is a bug.

## Build

From a folder with nothing but the commit, so that nothing of one's own gets in:

```powershell
. .\toolchain\env.ps1
cmake -S loader -B F:\release\loader -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded
cmake --build F:\release\loader --target drloader

$env:CARGO_TARGET_DIR = "F:\release\launcher"
$env:RUSTFLAGS = "-C target-feature=+crt-static --remap-path-prefix=$env:USERPROFILE=~"
cargo build --release --locked --manifest-path launcher\Cargo.toml

py -3.14 -I tools\release.py F:\release --loader F:\release\loader\drloader.exe --launcher F:\release\launcher\release\lightkeeper.exe
```

Both programs have the C library in them (`MultiThreaded`, `crt-static`). `release.py` takes the files of the last commit and the parts of
the installed Python 3.14 that the server needs, writes the `.zip` and its SHA-256, and stops if it finds files of the game, of
`runtime\` or the name of your user folder.

The number of the version is that of `launcher/Cargo.toml`.

## Try it before it is published

On the developer's computer everything that is missing is hidden by what is installed. So extract the zip to a new folder and start it with only
Windows on the path:

```powershell
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
.\lightkeeper.exe
```

Then do all that the player does. Press **Check** in **Settings** afterwards: it has to say that everything is there, without starting the game (`prepare.md`). If a tool now writes its files in
another way, raise `OUTPUT` in `tools/generation.py`, or the players keep the old ones. Look at `runtime\prepare\gamedata3.txt` (what is missing), `runtime\prepare.log` and `runtime\server.log` (`Traceback`) and
`runtime\drloader.log` (`game report`).

## What the first release had wrong (2026-12-28)

It was taken back after some minutes, before anybody had downloaded it. All of this is solved:

- The server made its keys with `openssl.exe`, which is there only with Git or the like. Now `server/keys.py` does it in Python.
  `tools/test_keys.py` compares it with OpenSSL.
- Haven was empty until one had run `tools/gamedata.py` twice in a console, with the game started in between with `DRGATE_LEVELS=1`. A new player had no
  first mission either. Now `tools/prepare.py` does it alone, and the launcher has a button for it.
- `runtime\opmap.json`, without which there are no mods, needed Python 3.11 and `pyelftools`. Now the reference of CPython 3.11 is in
  `tools/cpython311.json.gz`, and `gamedata.py` makes that file too.
- It needed an installed Python 3.14.

## Built on Linux

`loader/cross/build.sh` builds the loader with zig's clang for Windows (`pip install ziglang`), from the list of sources in `loader/CMakeLists.txt`, and `launcher/build.rs` knows the GNU
linker (`mingw-w64`). The Python in the zip can be the one of [python-build-standalone](https://github.com/astral-sh/python-build-standalone), `install_only_stripped` for
`x86_64-pc-windows-msvc`.

```bash
VK_HEADERS=.../Vulkan-Headers/include loader/cross/build.sh out/drloader.exe
RUSTFLAGS="-C target-feature=+crt-static --remap-path-prefix=$HOME=~" cargo build --release --locked --target x86_64-pc-windows-gnu --manifest-path launcher/Cargo.toml
python3 -I tools/release.py out --loader out/drloader.exe --launcher launcher/target/x86_64-pc-windows-gnu/release/lightkeeper.exe --python out/python
LK_KEYSTORE=... android/app/build.sh out/Lightkeeper.apk        # android/README.md says what comes before
```

The version of the app is in `android/app/java/AndroidManifest.xml`; `versionCode` has to grow with every release. The key that signs it is not in the repository.
