"""What is different on a server that is open for others (drserver.py --open), by Klex's proposal of 2027-01-01 (docs/online.md, "The rules"): as close to the
live game as we can, and the same for everybody, the host too. On one's own computer all stays as it is.

This file comes before all others, as some read their switches when they are imported."""
import functools
import hashlib
import os
import sys

ONLINE = any(arg.split("=")[0] == "--open" for arg in sys.argv[1:])
# What a host may still choose: where the save is, the limits of the live game (locks.py), which draws are open, and the time zone. All others are for work on
# the server: characters that are not finished, things out of nothing, orders from a file
MAY = {"DRGATE_DB", "DRGATE_LIMITS", "DRGATE_DRAWS", "DRGATE_ZONE", "DRGATE_LOG_ARG"}
LEFT_OUT = sorted(name for name in os.environ if name.upper().startswith("DRGATE_") and name.upper() not in MAY) if ONLINE else []
for name in LEFT_OUT:
    del os.environ[name]


@functools.lru_cache(None)
def release():
    """A number that is the same only where the server's files are the same, whatever the version is called. Line ends do not count: git may change them."""
    here, found = os.path.dirname(os.path.abspath(__file__)), hashlib.sha256()
    for part in "", "client":
        folder = os.path.join(here, part)
        for name in sorted(os.listdir(folder)):
            if name.endswith((".py", ".json")):
                with open(os.path.join(folder, name), "rb") as f:
                    body = f.read().replace(b"\r\n", b"\n")
                found.update(f"{part}/{name}:{len(body)}:".encode() + body)
    return found.hexdigest()[:16]
