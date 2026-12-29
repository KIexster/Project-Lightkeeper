"""The mod menu (F1 in the game): what is in it, what is switched on, and what the server does for it.

loader/src/menu.c draws the menu over the game. It knows nothing about the mods: it asks for the text of `Mods.menu` (GET
http://drloader.local/mods, drserver.py) and sends back what the player has pressed. A part of the mods is up to the server, such as health,
bullets and travelling; the rest runs inside the client (client/mods.py) and gets short messages (`say`). All of this is for the player's own
offline copy: there is nobody else here.

runtime/mod_menu.json keeps the saved spots, the sliders, and whether the whole map is loaded and the store is free. All else that is switched on is off again after
a restart."""
import functools
import json
import math
import os
import time
import urllib.parse

import clientcode
import hotfix

HERE = os.path.dirname(os.path.abspath(__file__))
RUNTIME = os.path.join(HERE, "..", "runtime")
CLIENT, SAVED = os.path.join(HERE, "client", "mods.json"), os.path.join(RUNTIME, "mod_menu.json")
NAMES, FRESH_NAMES = os.path.join(RUNTIME, "mod_names.json"), os.path.join(RUNTIME, "sdcard", "lightkeeper_names.json")
TURN_BACK = "ClientOfflineLogic_landmineByVolumeMap"  # the areas out of bounds of a place (gate.PLACE_MAPS)
HAVEN = 100101
SWITCHES = "fly", "noclip", "fovon", "skate", "god", "ammo", "noturn"
START = {**dict.fromkeys(SWITCHES, 0), "flyspeed": 18.0, "speed": 1.0, "fov": 95.0, "size": 1.0, "skatespeed": 24.0, "hud": 1, "whole": 1, "free": 1,
         "forget": 0, "lift": 0, "fast": 0}  # the last two: buttons that a phone has for flying, up (1), down (-1) and faster
CLIENTS = "fly", "noclip", "flyspeed", "speed", "fovon", "fov", "size", "skate", "skatespeed", "noturn", "whole", "lift", "fast", "free"  # up to the client
TOUCH = False  # a phone (phone.py of the Android version): no keys to speak of
ROOM = {}  # and there: kB of memory that stay free while the map loads (spare), and below which parts of it go again (least)
KEPT = "flyspeed", "fov", "skatespeed", "hud", "whole", "free"  # and these stay after a restart
LOADED = os.path.join(RUNTIME, "sdcard", "lightkeeper_world.json")  # what the client tells about the map (client/mods.py, report)
SLOW = 0.3
DEEP = 120.0  # so far below the ground of a mission he may go out of bounds
FIRST = "Not in the first mission. Finish it, or press Skip the first mission"
SWORDS = 31012000, 31013000  # ItemData: the swords are between these
# ActivityRuleData.gameplayType: what kind of activity it is
KINDS = {17: "Mission", 30: "Character mission", 29: "Character mission", 27: "Hard mission", 49: "Hard mission", 8: "Strike", 5: "Gauntlet: Blitz",
         34: "Master strike or gauntlet", 35: "Grandmaster strike or gauntlet", 6: "Raid", 1: "Calamity Ops", 38: "Another Calamity",
         42: "Operation Cordon", 46: "Mutated activity", 45: "The Nine's Hunt", 2: "Realm of the Nine", 3: "Realm of the Nine",
         4: "Realm of the Nine", 39: "Haunted Singularity", 7: "Morgran's Prey", 20: "Shifting Gates", 37: "Bulwark Ops", 16: "Pack Hunt",
         32: "Pack Hunt", 26: "Siege", 40: "Snowball Showdown", 9: "Singularity", 18: "Challenge", 999: "Fair Play raid"}
MISSIONS = 17, 29, 30


def keep(state, spots):
    with open(SAVED + ".new", "w", encoding="utf-8") as f:
        json.dump({**{name: state[name] for name in KEPT}, "spots": spots}, f, indent=1)
    os.replace(SAVED + ".new", SAVED)


def kept():
    try:
        with open(SAVED, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


# What is switched on belongs to the player, not to a session: it is still on after he logs in again
STATE = {**START, **{name: value for name, value in kept().items() if name in KEPT}}
SPOTS = kept().get("spots", [])
SAID = {"number": 0, "text": "", "until": 0.0}


def clean(text):
    """For one field of a line of the menu."""
    return " ".join(str(text).replace("|", "/").split())


@functools.lru_cache(1)
def made(changed):
    with open(CLIENT, encoding="utf-8") as f:
        return json.load(f)


def client():
    """The half that runs inside the client, as tools/clientmods.py makes it."""
    return made(os.path.getmtime(CLIENT))


@functools.lru_cache(1)
def book():
    """What everything is called in the player's language. The client writes it down once (client/mods.py, names)."""
    try:
        with open(NAMES, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def word(number):
    return clean(book().get("words", {}).get(str(number), ""))


def tables():
    import gate
    return gate.game_table


@functools.lru_cache(1)
def spaces():
    return tables()("SpaceData")


@functools.lru_cache(1)
def dungeons():
    return tables()("DungeonData")


def called(space):
    data = spaces().get(str(space), {})
    return word(data.get("name")) or clean(data.get("alias", space))


def group(number, place):
    if place.get("isDestination"):
        return 0, "Open world"
    if place.get("alias", "").startswith(("test", "func", "ugc", "demo")) or 9900 <= number <= 9999 or 6666 == number or 7000 <= number < 7100:
        return 6, "Test and developer maps"
    return (1, "Story and character missions") if 6000 <= number < 7000 else (3, "Realm of the Nine") if 5000 <= number < 6000 else (
        2, "Strikes, raids and social places") if number < 3300 else (5, "Races, Bulwark and other games") if number < 4000 or number > 6999 else (
        4, "Pack and PvP maps")


@functools.lru_cache(1)
def places():
    """[(group, name, hint, space)] of every map that is in the game."""
    found = []
    for number, place in spaces().items():
        if not place.get("notPublished") and place.get("location"):
            order, title = group(int(number), place)
            found.append((order, title, called(number), f"{place.get('alias', '')}, map {number}", int(number)))
    return sorted(found)


@functools.lru_cache(1)
def pins():
    """[(place, name, space, position, yaw)] of the map's fast travel points."""
    found = []
    for pin in tables()("DestinationMapData").values():
        if pin.get("transportPosition") and str(pin.get("transportSpace")) in spaces():
            yaw = pin.get("transportYaw") or 0.0
            found.append((word(pin.get("posDesc")) or called(pin["transportSpace"]), word(pin.get("targetName")) or pin["ID"], pin["transportSpace"],
                          list(pin["transportPosition"][:3]), yaw if abs(yaw) < math.tau else math.radians(yaw)))
    return sorted(found, key=lambda pin: pin[:2])


@functools.lru_cache(1)
def activities():
    """[(kind, name, hint, gameplay, dungeon)], one for each dungeon and difficulty."""
    found, seen = [], set()
    for number, rules in sorted(tables()("ActivityRuleData").items(), key=lambda item: int(item[0])):
        kind, dungeon = KINDS.get(rules.get("gameplayType")), next(iter(rules.get("dungeonList") or []), None)
        there = dungeons().get(str(dungeon), {})
        space = spaces().get(str(there.get("spaceno")))
        if not kind or not space or space.get("notPublished"):
            continue
        name, raid, level = map(word, book().get("activities", {}).get(number, ("", "", "")))
        title = ": ".join(filter(None, (name if name != raid else "", raid))) or called(there["spaceno"])
        if (key := (kind, title, level, dungeon)) in seen:
            continue
        seen.add(key)
        found.append((kind, title + (f" ({level})" if level and level not in title else ""), f"{kind}, {called(there['spaceno'])}", int(number), dungeon))
    order = list(dict.fromkeys(KINDS.values()))
    return sorted(found, key=lambda thing: (order.index(thing[0]), thing[1]))


def swords():
    low, high = SWORDS
    return [(word(name), int(item)) for item, name in book().get("swords", {}).items() if low <= int(item) < high and word(name)]


class Mods:
    def __init__(self, session):
        self.session, self.sent, self.at, self.asked = session, False, 0.0, 0.0
        self.born = time.time()
        self.before = None  # where the player was before he let the menu take him somewhere
        self.heard = {}  # what the client knows
        self.sure = 0.0  # until then a second press skips the first mission

    def on(self, name):
        return bool(STATE[name])

    # ---- for the rest of the server ----
    def catches(self, position, yaw):
        """The player has fallen out of the place. Whether that is no death: he flies, or nothing can kill him."""
        if self.on("fly") or self.on("noclip"):
            return True
        if self.on("god"):
            self.session.teleport(position, yaw)
            return True
        return False

    def roams(self, height, floor):
        """He is below the ground of the mission that he plays (prologue.gets_somewhere). Whether he may: out of bounds the land goes lower."""
        return self.on("fly") or self.on("noclip") or self.on("noturn") and height > floor - DEEP

    def scripted(self):
        """The parts of the map that a step of this mission shows (courses.Acts.show): not before their time, then."""
        return sorted({name for step in getattr(self.session, "story", None) or () for name in step.get("levels", ())})

    def loaded(self):
        """How much of the map is there, and on a phone how much memory is free, in words."""
        try:
            if os.path.getmtime(LOADED) < self.born:
                return "", ""
            with open(LOADED, encoding="utf-8") as f:
                found = json.load(f)
        except (OSError, ValueError):
            return "", ""
        why = "" if not found["full"] else ", the nearest that fit" if TOUCH else ", the memory is full"
        return f"{found['have']} of {found['all']} parts" + why, f"{found['free']} GB" if "free" in found else ""

    def areas(self, found):
        """The areas out of bounds of the place he comes to (gate.join_scripts); none if they are switched off."""
        self.edges = found
        return {} if self.on("noturn") else found

    edges = {}

    def tick(self):
        """Ten times a second."""
        session, now = self.session, time.monotonic()
        if now < self.at or not session.settled or not getattr(session, "avatar_id", None):
            return
        self.at = now + 0.1
        if not self.sent:
            self.sent = self.send(client()["mod"])
            self.heard = {}
        if self.sent:
            wanted = {**{name: STATE[name] for name in CLIENTS}, "apart": self.scripted(), **ROOM}
            if self.heard != wanted:
                self.heard = wanted
                self.say(**wanted)
            if not book():
                self.learn(now)
        if self.on("ammo"):
            self.load()

    def learn(self, now):
        """The names for the lists."""
        if os.path.exists(FRESH_NAMES):
            try:
                with open(FRESH_NAMES, encoding="utf-8") as f:
                    found = json.load(f)
            except ValueError:
                return  # still being written
            with open(NAMES, "w", encoding="utf-8") as f:
                json.dump(found, f, ensure_ascii=False)
            os.remove(FRESH_NAMES)
            for old in (book, places, pins, activities):
                old.cache_clear()
        elif now > self.asked + 20:
            self.asked = now
            self.say(do=["names"])

    def send(self, tree):
        table = hotfix.opnames()
        if not table:
            return False
        hotfix.send(self.session, [clientcode.body(tree, table)])
        return True

    def say(self, **what):
        """A message to the half in the client: LKM('{...}')."""
        call = json.loads(json.dumps(client()["call"]))
        call["module"]["consts"] = [json.dumps(what) if const == "@" else const for const in call["module"]["consts"]]
        self.send(call)

    def load(self):
        """Full magazines, before they are empty: a full one in the middle of a burst would stop it."""
        import combat
        for slot, ammo in self.session.ammo.items():
            size, reserve = combat.magazine(ammo[1])
            if ammo[2] <= max(1, size // 3) or ammo[3] < reserve:
                ammo[2:] = size, reserve
                self.session.show_ammo(slot, reloaded=True)

    # ---- on the way ----
    def spot(self):
        s = self.session
        return {"space": s.spaceno, "dungeon": s.dungeon, "position": [round(float(v), 2) for v in s.position], "yaw": round(float(s.yaw or 0.0), 3)}

    def go(self, spot, back=True):
        """To a spot of this place, or of another one."""
        s = self.session
        here = spot["space"] == s.spaceno and (spot.get("dungeon") or None) == (s.dungeon or None)
        if s.beginner and not here:
            return tell(FIRST)
        if back:
            self.before = self.spot()
        if here:
            s.teleport(spot["position"], spot["yaw"])
        elif spot.get("dungeon"):
            self.leave()
            s.enter_dungeon(spot["dungeon"], (spot["position"], spot["yaw"]))
        else:
            self.leave()
            s.enter_space(spot["space"], list(spot["position"]), spot["yaw"])

    def leave(self):
        """Out of an activity, if he is in one."""
        s = self.session
        if s.strikes.gameplay:
            s.entity_call("Dungeon.LeaveDungeon", s.dungeon, eid=s.avatar_id)
            s.strikes.gameplay = None
            s.strikes.state(0, 0)
            s.set_props(s.avatar_id, {"Dungeon_dgNo": 0})
            s.rewards.left()

    def visit(self, space, name=None, position=None, yaw=0.0):
        if self.session.beginner:
            return tell(FIRST)
        if position is None:
            *position, yaw = spaces()[str(space)]["location"][0][:4]
        tell(f"On the way to {name or called(space)}")
        self.go({"space": space, "position": position, "yaw": yaw})

    def skip(self):
        """The first mission is over for him, as at its end (Prologue.leave_prologue): he chooses his character, and then Haven. Twice, to be sure."""
        if time.monotonic() > self.sure:
            self.sure = time.monotonic() + 10
            return tell("Press it again to skip. You choose your character next")
        self.session.leave_prologue()

    def play(self, gameplay):
        s = self.session
        kind, name, _, _, dungeon = next(thing for thing in activities() if thing[3] == gameplay)
        if s.beginner:
            return tell(FIRST)
        rules, here = tables()("ActivityRuleData")[str(gameplay)], self.spot()
        try:
            known = rules["gameplayType"] in MISSIONS or s.nine.known(gameplay) or s.race.known(gameplay) or s.strikes.known(gameplay)
        except Exception as e:  # noqa: BLE001  a level script that is not there or not understood
            s.log(f"mods: activity {gameplay}: {type(e).__name__}: {e}")
            known = False
        self.leave()
        self.before = here
        if not known:
            tell(f"{name}: no enemies offline yet, this is for looking around")
            s.enter_dungeon(dungeon)
        elif rules["gameplayType"] in MISSIONS:
            tell(f"Starting {name}")
            s.enter_dungeon(dungeon)
        elif s.nine.known(gameplay) or s.race.known(gameplay):
            tell(f"Starting {name}")
            s.strikes.match(gameplay)
        else:
            tell(f"Starting {name}")
            s.strikes.plan, s.strikes.until = s.strikes.start(gameplay), 0.0

    def goal(self):
        """Where the mission wants him to go now."""
        import prologue
        s = self.session
        try:
            step = s.story[s.step] if s.mission and s.step >= 0 else {}
            return prologue.landing(step) if "at" in step else None
        except (LookupError, TypeError, AttributeError):
            return None

    def arm(self, item):
        """A sword, for good: into the inventory and into his hands."""
        import gate
        import rewards
        s = self.session
        if s.beginner:
            return tell(FIRST)
        uid = s.rewards.add_record(rewards.WEAPON, item, s.rewards.gear())
        if uid is None:
            return tell("That sword is not in runtime\\tables")
        s.rewards.tell()
        s.rewards.put_on(uid, s.characters.role)
        gate.DB.save()
        tell("The sword is in your power weapon slot" + ("" if TOUCH else " (key 2)"))

    # ---- the menu ----
    def change(self, name, value):
        press = value == "press"
        if name.startswith("key_f"):
            return self.key(name[4:])
        if name in STATE and not press:
            number = float(value)
            STATE[name] = number if name not in (*SWITCHES, "hud", "whole", "free", "forget") else int(number)
            if name in ("fly", "noclip"):
                STATE["lift"] = 0
                if STATE[name]:
                    STATE["noclip" if name == "fly" else "fly"] = 0
            if name == "noturn":
                self.session.set_props(self.session.avatar_id, {TURN_BACK: {}})
                if not STATE[name] and self.edges:
                    self.session.set_map(self.session.avatar_id, TURN_BACK, self.edges)
            if name == "god" and STATE[name] and self.session.combat.life and not self.session.combat.dead:
                self.session.combat.show(**{key: self.session.combat.full[key] for key in ("hp", "shield")})
            if name in KEPT:
                keep(STATE, SPOTS)
            if name == "free":
                self.session.store.changed()
                tell("Everything in the store is free" if STATE[name] else "The store has its prices again")
            return None
        what, _, rest = name.partition("_")
        if name == "reset":
            self.reset()
        elif name == "normal":
            STATE.update(speed=1.0, size=1.0, fovon=0)
        elif name == "save":
            self.save()
        elif name == "back" and self.before:
            self.go(self.before)
        elif name == "goal" and (goal := self.goal()):
            self.before = self.spot()
            self.session.teleport(*goal)
        elif name in ("ahead", "above"):
            self.before = self.spot()
            self.say(do=["hop", 10, 0.5] if name == "ahead" else ["hop", 0, 10])
        elif name == "haven":
            self.visit(HAVEN)
        elif name == "skip" and self.session.beginner:
            self.skip()
        elif what == "spot" and int(rest) < len(SPOTS):
            if STATE["forget"]:
                tell(f"Removed: {SPOTS.pop(int(rest))['name']}")
                STATE["forget"] = 0
                keep(STATE, SPOTS)
            else:
                tell(SPOTS[int(rest)]["name"])
                self.go(SPOTS[int(rest)])
        elif what == "pin":
            _, title, space, position, yaw = pins()[int(rest)]
            self.visit(space, title, position, yaw)
        elif what == "place":
            self.visit(int(rest))
        elif what == "play":
            self.play(int(rest))
        elif what == "sword":
            self.arm(int(rest))
        return None

    def save(self):
        spot = self.spot()
        here = called(spot["space"])
        spot["name"] = f"{here} {1 + sum(other['name'].startswith(here) for other in SPOTS)}"
        SPOTS.append(spot)
        keep(STATE, SPOTS)
        tell(f"Saved: {spot['name']}")

    def reset(self):
        """Everything as the game has it."""
        turned = STATE["noturn"]
        STATE.update({**dict.fromkeys(SWITCHES, 0), "speed": 1.0, "size": 1.0, "forget": 0, "lift": 0, "fast": 0})
        if turned and self.edges:
            self.session.set_map(self.session.avatar_id, TURN_BACK, self.edges)
        tell("Everything is back to normal")

    def key(self, key):
        """The keys that work while the menu is closed."""
        switches = {"f2": ("fly", "Fly"), "f3": ("noclip", "Noclip"), "f4": ("god", "God mode"), "f8": ("fovon", "Field of view")}
        if key in switches:
            name, title = switches[key]
            self.change(name, str(1 - STATE[name]))
            tell(f"{title} {'on' if STATE[name] else 'off'}")
        elif key == "f5":
            self.save()
        elif key == "f6" and SPOTS:
            tell(SPOTS[-1]["name"])
            self.go(SPOTS[-1])
        elif key == "f7":
            STATE["speed"] = SLOW if STATE["speed"] == 1.0 else 1.0
            tell("Slow motion" if STATE["speed"] != 1.0 else "Normal speed")
        elif key == "f9":
            self.reset()

    def hud(self):
        s, lines = self.session, []
        if STATE["hud"] and s.position:
            x, y, z = s.position
            lines.append(f"X {x:.1f}  Y {y:.1f}  Z {z:.1f}   {called(s.spaceno)}")
        names = {"fly": "FLY", "noclip": "NOCLIP", "god": "GOD", "ammo": "AMMO", "skate": "SKATE", "noturn": "NO TURN BACK"}
        active = [title for name, title in names.items() if STATE[name]]
        if STATE["speed"] != 1.0:
            active.append(f"SPEED {STATE['speed']:g}x")
        if STATE["size"] != 1.0:
            active.append(f"SIZE {STATE['size']:g}x")
        if active:
            lines.append("  ".join(active))
        if time.monotonic() < SAID["until"]:
            lines.append(SAID["text"])
        return "    ".join(lines)

    def menu(self):
        s, lines = self.session, []

        def add(*fields):
            lines.append("|".join(field if field == " m/s" else clean(f"{field:g}" if isinstance(field, float) else field) for field in fields))

        def switch(name, title, hint=""):
            add("toggle", name, title, STATE[name], hint)

        def keys(text, touch=""):
            """What is said about keys, and what a phone says instead."""
            return touch if TOUCH else text

        def first():
            if s.beginner:
                add("note", "You are in the first mission, where the game allows no trips or swords.")
                add("button", "skip", "Skip the first mission", "")
        lines.append("hud|" + self.hud())
        add("say", SAID["number"], SAID["text"])
        x, y, z = s.position or (0.0, 0.0, 0.0)
        add("page", "Move")
        if not hotfix.opnames():
            add("note", "runtime\\opmap.json is missing: run tools\\opmap.py. Without it only God mode, ammo and travelling work.")
        add("head", "Flying")
        switch("fly", "Fly", keys("F2. WASD, Space up, Ctrl down, Shift faster", "Steer with the stick. Up, down and faster are on the right"))
        switch("noclip", "Noclip", keys("F3. ") + "Fly through walls and floors. Switch it off in the open")
        add("slider", "flyspeed", "Flying speed", STATE["flyspeed"], 2, 70, 1, " m/s")
        add("head", "Sword skating")
        switch("skate", "Sword skate", "Swing a sword, then jump. Repeat for more speed")
        add("slider", "skatespeed", "Skate speed", STATE["skatespeed"], 8, 60, 1, " m/s")
        add("head", "Borders")
        switch("noturn", "No Turn Back areas", "Go out of bounds without the countdown or the trip back")
        switch("whole", "Whole map always loaded", keys("Nothing disappears when you are out of bounds", "For out of bounds, as far as the memory goes"))
        parts, free = self.loaded() if STATE["whole"] else ("", "")
        if parts:
            add("info", "loaded", "Loaded", parts)
        if free:
            add("info", "memory", "Free memory", free)
        add("head", "Position")
        add("info", "xyz", "Coordinates", f"{x:.2f}, {y:.2f}, {z:.2f}")
        add("info", "facing", "Facing", f"{math.degrees(s.yaw or 0.0) % 360:.0f}°")
        add("info", "map", "Map", f"{called(s.spaceno)} ({s.spaceno})" + (f", activity {s.dungeon}" if s.dungeon else ""))
        switch("hud", "Show it while playing")
        add("button", "reset", "Everything back to normal", keys("F9"))
        add("page", "View")
        add("head", "Player size")
        add("slider", "size", "Size", STATE["size"], 0.2, 6, 0.1, "x")
        add("note", "Only how big you look. You still fit through doors.")
        add("head", "Camera")
        switch("fovon", "Own field of view", keys("F8. ") + "Sights keep their zoom")
        add("slider", "fov", "Field of view", STATE["fov"], 50, 150, 1, "°")
        add("head", "World speed")
        add("slider", "speed", "Speed", STATE["speed"], 0.1, 3, 0.05, "x")
        add("button", "key_f7", "Slow motion", "on or off") if TOUCH else add("note", "F7 switches between slow motion and normal.")
        add("button", "normal", "Size, view and speed back to normal", "")
        add("page", "Cheats")
        switch("god", "God mode", keys("F4. ") + "Nothing hurts you, and falls bring you back")
        switch("ammo", "Infinite ammo", "Magazines and reserve refill by themselves")
        add("head", "Store")
        switch("free", "Everything in the store is free", "Bundles, cosmetics, silver, draws, Exchange, Black Market")
        add("head", "Swords, for skating")
        first()
        add("note", "Pick one: it goes into your inventory for good, and into your power slot.")
        for title, item in swords():
            add("go", f"sword_{item}", title, "")
        add("page", "Teleport")
        first()
        add("button", "save", "Save this spot", keys("F5"))
        add("button", "back", "Back to where I was", "" if self.before else "after the first trip")
        if self.goal():
            add("button", "goal", "To the next goal of the mission", "")
        add("button", "ahead", "10 metres ahead", "")
        add("button", "above", "10 metres up", "")
        add("button", "haven", "To Haven", "")
        add("head", "Saved spots")
        if SPOTS:
            switch("forget", "Remove the next one I pick")
        else:
            add("note", keys("None yet. F6 takes you to the last one you saved.", "None yet."))
        for number, spot in enumerate(SPOTS):
            add("go", f"spot_{number}", spot["name"], ", ".join(f"{v:.0f}" for v in spot["position"]))
        place = None
        for number, (where, title, *_) in enumerate(pins()):
            if where != place:
                add("head", place := where)
            add("go", f"pin_{number}", title, "")
        add("page", "Places")
        add("search", keys("Type to search the maps", "Search the maps"))
        first()
        if not book():
            add("note", "The names come when you are in the game for a few seconds.")
        place = None
        for _, title, name, hint, number in places():
            if title != place:
                add("head", place := title)
            add("go", f"place_{number}", name, hint)
        add("page", "Activities")
        add("search", keys("Type to search the activities", "Search the activities"))
        first()
        place = None
        for kind, name, hint, gameplay, _ in activities():
            if kind != place:
                add("head", place := kind)
            add("go", f"play_{gameplay}", name, hint)
        return "\n".join(lines) + "\n"


def tell(text):
    """A line that shows up on the screen for a moment."""
    SAID.update(number=SAID["number"] + 1, text=clean(text), until=time.monotonic() + 3)


def current():
    """The session of the player who is in the game."""
    import gate
    there = [s for s in gate.GateUdp.here.sessions.values() if not s.over and getattr(s, "avatar_id", None) and s.position]
    return max(there, key=lambda s: s.last_seen, default=None)


def web(path):
    """GET /mods, for loader/src/menu.c: (status, type, body)."""
    session, asked = current(), dict(urllib.parse.parse_qsl(path.partition("?")[2]))
    if session is None:
        return 200, "text/plain", "page|Lightkeeper\nnote|Go into the game with your character first. Then the mods are here.\n".encode()
    if "set" in asked:
        try:
            session.mods.change(asked["set"], asked.get("v", "press"))
        except Exception as e:  # noqa: BLE001  keep the emulator running
            session.log(f"mods: {asked}: {type(e).__name__}: {e}")
            tell("That did not work. " + ("The log says why" if TOUCH else "The reason is in runtime\\server.log"))
    return 200, "text/plain", session.mods.menu().encode()
