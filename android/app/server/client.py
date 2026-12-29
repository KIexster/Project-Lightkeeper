"""Makes graphics.json from graphics.py, as tools/clientmods.py does for the mod menu: py -3.11 android/app/server/client.py"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "tools"))
import clientmods  # noqa: E402

if __name__ == "__main__":
    if sys.version_info[:2] != (3, 11):
        sys.exit("This needs Python 3.11: py -3.11 android/app/server/client.py")
    with open(os.path.join(HERE, "graphics.py"), encoding="utf-8") as f:
        made = {"mod": clientmods.compiled(f.read(), "lightkeeper_graphics.py"), "call": clientmods.compiled('LKG("@")', "lightkeeper_graphics")}
    with open(os.path.join(HERE, "graphics.json"), "w", encoding="utf-8") as f:
        json.dump(made, f, separators=(",", ":"))
