"""The pages Mods and Settings of the app, seen from the server (phone.py uses it; the PC version has none of this).

settings.json says what is on them, for the app (Pages.java) and for the menu in the game alike. What the player has chosen is in two files, which the app
writes while the game is not running, and this server when he changes something in the game: runtime/mod_menu.json (server/mods.py) and runtime/graphics.json.
A choice of graphics is a set of the engine's own render options, mostly those of the game's presets (docs/android_graphics.md); graphics.py, which
runs inside the client, gives them to the engine."""
import json
import os
import time

import mods

HERE = os.path.dirname(os.path.abspath(__file__))
SAVED, DRAWN = os.path.join("runtime", "graphics.json"), "/sdcard/lightkeeper_graphics.json"
with open(os.path.join(HERE, "settings.json"), encoding="utf-8") as _file:
    PAGES = json.load(_file)
ROWS = {row["id"]: row for row in PAGES["graphics"] if row["kind"] in ("choice", "toggle", "slider")}
KEPT = tuple(row["id"] for row in PAGES["mods"] if "start" in row)  # the mods that are still on after a restart; on the PC they are fewer
SPECIAL = "level", "scale", "fps"  # not options of the engine: graphics.py has a way of its own for each
STATE = {}


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            found = json.load(f)
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def fit(row, value):
    """A value that this row can have; the one it starts with if this is none."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return row.get("start", 0)
    if row["kind"] == "slider":
        return round(min(max(value, row["from"]), row["to"]), 3) if value == value else row["start"]
    return int(value) if 0 <= value < len(row.get("names", "01")) else 0


def load():
    found = read(SAVED)
    STATE.update({name: fit(row, found.get(name, row.get("start", 0))) for name, row in ROWS.items()})


def save():
    with open(SAVED + ".new", "w", encoding="utf-8") as f:
        json.dump(STATE, f, indent=1)
    os.replace(SAVED + ".new", SAVED)


def plan():
    """What graphics.py gets: {"options": {name: value}, "level": the game's name for a class of phones or None, "scale": of the picture or 0, "fps": or 0}"""
    options = {}
    for name, row in ROWS.items():
        value = STATE[name]
        if row["kind"] == "choice":
            options.update(row["sets"][value])
        elif row["kind"] == "toggle" and value:
            options.update(row.get("set", {}))
        elif row["kind"] == "slider" and value != row["start"]:
            options[row["option"]] = value
    special = {name: options.pop(name, 0) or (None if name == "level" else 0) for name in SPECIAL}
    return {"options": options, **special}


def changed(path):
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return 0


class Mods(mods.Mods):
    def __init__(self, session):
        self.files, self.told, self.look = {}, None, 0.0
        super().__init__(session)
        self.fresh()

    def fresh(self):
        """What the app has changed since."""
        at = changed(SAVED)
        if at != self.files.get(SAVED):
            self.files[SAVED] = at
            load()
        at = changed(mods.SAVED)
        if at != self.files.get(mods.SAVED):
            self.files[mods.SAVED] = at
            for name, value in mods.kept().items():
                if name in KEPT and mods.STATE[name] != value:
                    if getattr(self.session, "avatar_id", None):
                        super().change(name, str(value))  # the store and the areas out of bounds have to know
                    else:
                        mods.STATE[name] = value

    def tick(self):
        super().tick()
        now = time.monotonic()
        if now < self.look or not self.session.settled or not self.sent:
            return
        self.look = now + 0.3
        self.fresh()
        wanted = plan()
        if wanted != self.told:
            tree = client()
            if self.told is None:
                self.send(tree["mod"])
            self.told = wanted
            call = json.loads(json.dumps(tree["call"]))
            call["module"]["consts"] = [json.dumps(wanted) if const == "@" else const for const in call["module"]["consts"]]
            self.send(call)

    def change(self, name, value):
        if name == "g_reset":
            STATE.update({name: row.get("start", 0) for name, row in ROWS.items()})
            mods.tell("All graphics are back to Auto")
        elif name in ROWS:
            STATE[name] = fit(ROWS[name], value)
        else:
            before = {name: mods.STATE[name] for name in KEPT}
            super().change(name, value)
            mods.STATE["star"] = int(mods.STATE["star"])
            if before != {name: mods.STATE[name] for name in KEPT}:
                mods.keep(mods.STATE, mods.SPOTS)
            return
        save()

    def menu(self):
        text = super().menu().replace("button|reset|", f"toggle|star|Gold star on the screen|{mods.STATE['star']}|Off: only the app brings it back, on its page Mods\nbutton|reset|")
        before, here, after = text.partition("page|Cheats\n")
        return before + "".join(line + "\n" for line in self.page()) + here + after if here else before

    def page(self):
        """The page Graphics, as lines of the menu."""
        lines = ["page|Graphics"]
        for row in PAGES["graphics"]:
            kind, name, label, hint = row["kind"], row.get("id", ""), row["label"], row.get("hint", "")
            if kind == "choice":
                fields = name, label, STATE[name], ";".join(row["names"]), hint
            elif kind == "toggle":
                fields = name, label, STATE[name], hint
            elif kind == "slider":
                fields = name, label, STATE[name], row["from"], row["to"], row["step"], row["unit"]
            else:
                fields = (name, label, hint) if kind == "button" else (label,)
            lines.append("|".join([kind, *(f"{field:g}" if isinstance(field, float) else str(field) for field in fields)]))
            if name == "g_scale" and (drawn := read(DRAWN)).get("width") and self.told:
                levels = {"D0": "lowest", **{chosen.get("level"): title.lower() for title, chosen in zip(ROWS["g_level"]["names"], ROWS["g_level"]["sets"], strict=True)}}
                lines.append(f"info|drawn|Drawn now|{drawn['width']} x {drawn['height']}, {levels.get(drawn['level'], 'level ' + str(drawn['level']))}")
        return lines


_client = {}


def client():
    """The half that runs inside the client, as client.py makes it."""
    if not _client:
        _client.update(read(os.path.join(HERE, "graphics.json")))
    return _client


def attach():
    """The server uses all this from now on."""
    mods.START["star"] = 1
    mods.KEPT = KEPT
    found = mods.kept()
    if "star" not in found:  # from the PC, where the whole map is on from the start
        found.pop("whole", None)
    mods.STATE.update({**mods.START, **{name: value for name, value in found.items() if name in KEPT}})
    mods.Mods = Mods
    load()
