# Lightkeeper for Android

An app that runs the player's own, unchanged copy of Destiny: Rising against the project's offline server, on the phone itself. How to use it: [`../docs/setup_android.md`](../docs/setup_android.md).
There are no game files in it, and it never connects to anything but the phone.

| Path | What |
|---|---|
| `app/native` | `liblightkeeper.so`. NativeActivity loads it, and it loads the player's `libGame.so` and `libNgSocialNet.so`. It answers the game's Java calls (`jni.c`, `activity_java.inc`, `sdk.c`), sends all of its network to the server on the phone (`net.c`), and converts PC textures that the graphics chip cannot read (`vk_bc.c`, `astc_enc.c`, with bcdec by iOrange) |
| `app/server` | `liblkserver.so`: Python 3.14 with OpenSSL and zstd in one library, and `phone.py`, which starts the project's own `server/`. `settings.json`, `pages.py` and `graphics.py` are the pages Mods and Settings ([`../docs/android_graphics.md`](../docs/android_graphics.md)) |
| `app/java` | The screens, the file check, the server's process and sharing the log. `Overlay.java` and `MenuView.java` are the mod menu over the game, and `Pages.java` the pages Mods and Settings |
| `python`, `toolchain` | Python and its libraries, and a compiler for Android without the NDK: the headers of bionic, and stand-in libraries made from its lists of names |

## Build

On Linux. This was done with Debian's packages:

```bash
sudo apt install git rsync zip python3 make clang lld llvm openjdk-21-jdk aapt apksigner zipalign dalvik-exchange libandroid-23-java
cd android
export LK_WORK=$HOME/lightkeeper-android     # about 2 GB; without it ../build/android
toolchain/get.sh                             # the sources of Python, OpenSSL and zstd, and the public headers
python/host.sh                               # Python for this computer, to build the others with
for a in arm64 x86_64; do python/cross.sh $a; python/py.sh $a; done
app/server/build.sh
app/build.sh Lightkeeper.apk                 # builds app/native too
```

`app/build.sh` signs with the key in `LK_KEYSTORE`, or makes one. **Keep your key and do not publish it**: Android only installs an update over an app that was signed with the same key.

## What to know

- **Files:** the player's folder is `/sdcard/Lightkeeper` (made by `setup/phone_folder.py`). `data.zip` is unpacked there once, the libraries go to the app's own folder, and so does the save.
- **Textures:** files from a PC emulator have BC textures. Formats that the chip lacks are converted when they are loaded, BC7 to ASTC 4x4 for example.
- **Memory:** the whole map only loads as far as it fits, the nearest parts first (`../docs/mod_menu.md`).
- **Known:** `getTotalMemory` answers in megabytes, but the client reads kilobytes. So it takes every phone for a weak one and saves memory. The quality level on the page Settings is the way around it.
- **Tested** on a Pixel 10, and with a stand-in for a phone on Linux: the real `libGame.so`, bionic, and a graphics driver that draws nothing.
