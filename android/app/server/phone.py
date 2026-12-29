"""Starts the server on a phone: server/drserver.py as it is, with the phone's paths.

The folder that this runs in holds runtime/ (what the server reads and writes) next to server/, as on the PC."""
import asyncio
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = os.path.join(HERE, "server"), HERE
GAME = "/sdcard/Lightkeeper/files"  # where the app keeps the game's files
NOTHING = os.path.join("runtime", "nothing")


def main():
    import drserver
    import mods
    import pages
    import store
    drserver.DUMP_PATCH_DIR = os.path.join(GAME, "LocalData", "Patch")
    # the PC version keeps /sdcard in runtime
    mods.FRESH_NAMES, mods.LOADED = "/sdcard/lightkeeper_names.json", "/sdcard/lightkeeper_world.json"
    store.WARES = "/sdcard/lightkeeper_store.json"
    mods.TOUCH = True
    mods.START["whole"] = mods.STATE["whole"] = 0  # a whole map may take more memory than a phone has
    mods.ROOM = {"spare": 800 << 10, "least": 500 << 10}
    pages.attach()
    for name in ("recordings", "server_content"):
        os.makedirs(os.path.join("runtime", name), exist_ok=True)
    with open(NOTHING, "w"):
        pass
    file_of = drserver.cdn_file
    # The list of shaders to prepare before the title screen: only the client of a phone asks for it. It is empty here, and they are
    # made when they are needed.
    drserver.cdn_file = lambda host, path: NOTHING if path.endswith("/shadercachelist_vlk.txt") else file_of(host, path)
    asyncio.run(drserver.main())


if __name__ == "__main__":
    main()
