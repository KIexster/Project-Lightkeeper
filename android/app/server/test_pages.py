"""Checks pages.py and settings.json without a phone: python3 -I android/app/server/test_pages.py (Python 3.14, like the server)."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = os.path.join(HERE, "..", "..", "..", "server"), HERE
import mods  # noqa: E402

os.chdir(tempfile.mkdtemp())
os.mkdir("runtime")
mods.SAVED = os.path.join("runtime", "mod_menu.json")
import pages  # noqa: E402

done = failed = 0


def check(what, ok):
    global done, failed
    done, failed = done + bool(ok), failed + (not ok)
    if not ok:
        print("FAILED:", what)


def write(path, what):
    with open(path, "w", encoding="utf-8") as f:
        f.write(what if isinstance(what, str) else json.dumps(what))


rows = pages.PAGES["graphics"] + pages.PAGES["mods"]
names = [row["id"] for row in rows if "id" in row]
check("every id is there once", len(names) == len(set(names)))
check("no text breaks the lines of the menu", not any("|" in str(value) or "\n" in str(value) for row in rows for value in row.values()))
check("a choice has a set for each name, and the first one changes nothing",
      all(len(row["names"]) == len(row["sets"]) and row["sets"][0] == {} and ";" not in "".join(row["names"]) for row in rows if row["kind"] == "choice"))
mods.STATE["whole"] = mods.START["whole"] = 0
check("the mods start as the server has them", all(row["start"] == {**mods.START, "star": 1}[row["id"]] for row in pages.PAGES["mods"] if "start" in row))

write(mods.SAVED, {"whole": 1, "free": 0, "fov": 110.0, "spots": []})
pages.attach()
check("a file from the PC does not turn on the whole map", mods.STATE["whole"] == 0 and mods.STATE["free"] == 0 and mods.STATE["fov"] == 110.0)
write(mods.SAVED, {"whole": 1, "star": 0, "god": 1, "spots": []})
pages.attach()
check("one from the app does", mods.STATE["whole"] == 1 and mods.STATE["god"] == 1 and mods.STATE["star"] == 0)
nothing = {"options": {}, "level": None, "scale": 0, "fps": 0}
check("nothing chosen, nothing changed", pages.plan() == nothing)
for rubbish in ("", "[]", "{", {"g_level": 99, "g_scale": -1, "g_fps": "x", "g_colour": None, "g_sgsr": [1], "other": 1}):
    write(pages.SAVED, rubbish)
    pages.load()
    check(f"rubbish: {rubbish!r}", pages.plan() == nothing)
write(pages.SAVED, {"g_level": 2, "g_scale": 4, "g_fps": 3, "g_shadow": 1, "g_colour": 9, "g_sgsr": 1})
pages.load()
check("choices become what the engine gets", pages.plan() == {"level": "B1", "scale": 0.8, "fps": 60, "options": {
    "EnableSunLightShadow": False, "EnableShadowMapCache": False, "EnablePointLightShadow": False, "Color_Saturation": 2, "EnableSGSR": True}})
pages.save()
check("saved and read again", pages.read(pages.SAVED) == pages.STATE)
with open(os.path.join(HERE, "graphics.json"), encoding="utf-8") as f:
    made = json.load(f)
check("graphics.json has both halves", set(made) == {"mod", "call"} and "@" in str(made["call"]))
print(f"{done} passed, {failed} failed")
sys.exit(bool(failed))
