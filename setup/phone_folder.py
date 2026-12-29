"""Makes the folder phone\\Lightkeeper: all that the Lightkeeper app needs on an Android phone, taken from the player's own copy of the game.

The big files appear in it without taking up space again (hard links). The rest goes into data.zip. Nothing in dump or runtime is changed, and
dump\\internal, which holds login details, stays out of it."""
import os
import shutil
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "dump", "data", "com.netease.g108na", "files")
PATCH = os.path.join(GAME, "LocalData", "Patch")
RUNTIME = os.path.join(ROOT, "runtime")
OUT = os.path.join(ROOT, "phone", "Lightkeeper")
APK = os.path.join(ROOT, "dump", "apk", "base.apk")


def stop(text):
    print("\n" + text)
    sys.exit(1)


def link(path, name):
    to = os.path.join(OUT, name)
    if os.path.exists(to):
        if os.path.getsize(to) == os.path.getsize(path) and os.path.samefile(path, to):
            return
        os.remove(to)
    try:
        os.link(path, to)
    except OSError:  # not on NTFS
        print(f"  copying {name} ...", flush=True)
        shutil.copyfile(path, to)


def files(folder):
    for d, dirs, names in os.walk(folder):
        dirs.sort()
        rel = os.path.relpath(d, folder).replace(os.sep, "/")
        yield "" if rel == "." else rel + "/", d, sorted(names)


def main():
    for p in (PATCH, APK, os.path.join(RUNTIME, "tables"), os.path.join(RUNTIME, "opmap.json")):
        if not os.path.exists(p):
            stop(f"{p} is missing.\nGet the Windows version going first: copy the game, then press Prepare in lightkeeper.exe.")
    with zipfile.ZipFile(APK) as z:
        if "lib/arm64-v8a/libGame.so" not in z.namelist():
            stop("Your copy of the game's app has no part for phones (arm64), so it cannot run on one. See docs/setup_android.md.")
    os.makedirs(OUT, exist_ok=True)
    big = [n for n in sorted(os.listdir(PATCH)) if n.lower().endswith(".mpk")]
    if not big:
        stop("There are no Patch files in the copy of the game. Copy the game again.")
    lines, total = [], 0
    if "--no-big" not in sys.argv:
        link(APK, "base.apk")
        for n in big:
            link(os.path.join(PATCH, n), n)
    lines.append(f"{os.path.getsize(APK)} base.apk")
    total += os.path.getsize(APK)
    for n in big:
        s = os.path.getsize(os.path.join(PATCH, n))
        lines.append(f"{s} files/LocalData/Patch/{n}")
        total += s

    add = []  # (path, name in the zip)
    for rel, d, names in files(GAME):
        if rel.startswith("LocalData/Log/"):
            continue
        if not names:
            lines.append(f"0 files/{rel}")
        for n in names:
            if rel == "LocalData/Patch/" and n in big or n.startswith("Global.VkPipeline"):  # the latter is made for the PC's graphics card
                continue
            add.append((os.path.join(d, n), f"files/{rel}{n}"))
    for part in ("tables", "levels"):
        for rel, d, names in files(os.path.join(RUNTIME, part)):
            add += [(os.path.join(d, n), f"runtime/{part}/{rel}{n}") for n in names]
    for n in ("opmap.json", "rpc_names.json", "mod_names.json", "mod_menu.json", "gate_db.json"):  # the last one is a copy of the save
        p = os.path.join(RUNTIME, n)
        if os.path.exists(p):
            add.append((p, f"runtime/{n}"))
    size = sum(os.path.getsize(p) for p, _ in add)
    tmp, done, shown = os.path.join(OUT, "data.zip.part"), 0, 0
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as z:
        for p, name in add:
            info = zipfile.ZipInfo(name, time.localtime(max(os.path.getmtime(p), 315532800 + 86400))[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            with open(p, "rb") as f, z.open(info, "w", force_zip64=False) as o:
                n = 0
                while block := f.read(1 << 20):
                    o.write(block)
                    n += len(block)
            lines.append(f"{n} {name}")
            done += n
            if done * 100 // size >= shown + 5:
                shown = done * 100 // size
                print(f"\r  data.zip: {shown} %   ", end="", flush=True)
        z.writestr("list.txt", "\n".join(lines) + "\n")
    os.replace(tmp, os.path.join(OUT, "data.zip"))
    total += os.path.getsize(os.path.join(OUT, "data.zip"))
    print(f"\r  data.zip is ready.   \n\nThe folder is ready: {OUT}\nThe phone needs {total / 1e9 + 1:.0f} GB of free space for it. On this PC it takes almost none.")
    print("\nNext: connect the phone with a USB cable, choose \"File transfer\" on the phone,\nand copy the whole folder Lightkeeper to the phone's internal storage (next to Download).\nThen install Lightkeeper.apk, from the same page as this program, on the phone.")
    if os.name == "nt" and "--quiet" not in sys.argv:
        os.startfile(os.path.dirname(OUT))


if __name__ == "__main__":
    main()
