"""An open server reads the game's tables and levels once before it lets anybody in. It takes each of them into its memory only when somebody needs it, and
everybody waits while it does: when the first guest arrived while two games were loading from the same disk, that was 15 s (docs/load.md). Here they are
only read, not kept: after that Windows has them at hand, and nothing of the 220 MB grows in the server."""
import asyncio
import os
import time

import gate
import missions


def read(folders):
    """How many bytes that were"""
    size, room = 0, bytearray(1 << 20)
    for folder in folders:
        for here, _, names in os.walk(folder):
            for name in names:
                try:
                    with open(os.path.join(here, name), "rb", buffering=0) as f:
                        while some := f.readinto(room):
                            size += some
                except OSError:  # whoever needs it will say so
                    pass
    return size


async def up(log):
    start = time.monotonic()
    size = await asyncio.to_thread(read, (gate.TABLES, missions.LEVELS))
    log(f"warm: {size >> 20} MB of tables and levels read in {time.monotonic() - start:.1f} s")
