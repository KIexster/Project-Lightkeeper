"""python -I tools/test_map.py: the whole map of the mod menu (scenery and fit in server/client/mods.py), with a made-up map of 100 parts, a made-up
client and a made-up amount of memory. It needs nothing of the game."""
import builtins
import io
import json
import math
import os
import random
import sys
import time
import types
from unittest.mock import MagicMock

SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server", "client", "mods.py")
MB, real_open, good, bad = 1024, open, 0, 0


def check(what, right):
    global good, bad
    good, bad = good + bool(right), bad + (not right)
    if not right:
        print("WRONG:", what)


class V:
    def __init__(self, x=0.0, z=0.0):
        self.x, self.y, self.z = x, 0.0, z


class Part:
    def __init__(self, name, x, z, size):
        self.name, self.x, self.z, self.size, self.state, self.since, self.boxed = name, x, z, size, "out", 0, True
        self.RootArea = types.SimpleNamespace(Entities=[types.SimpleNamespace(Translation=V(x + random.uniform(-25, 25), z + random.uniform(-25, 25)))
                                                        for _ in range(60)])


class World:
    """The parts, the memory, and a client that keeps the parts in whose box the player is."""

    def __init__(self, memory, size, phone):
        random.seed(4)
        self.now, self.me, self.memory, self.taken, self.lowest, self.leaving, self.files = 1000.0, V(), memory, 0, memory, [], {}
        self.Title, self.Levels = "map", {}
        for i in range(100):
            part = Part(f"part_{i}", i // 10 * 50 - 225, i % 10 * 50 - 225, size() if callable(size) else size)
            part.ForceVisible = lambda yes: None
            part.EnterWorld = lambda part=part: self.enter(part)
            self.Levels[part.name] = part
        self.install(phone)

    def enter(self, part):
        if part.state == "out":
            part.state, part.since = "coming", self.now + 0.4

    def GetLoadedLevelList(self):
        return [name for name, part in self.Levels.items() if part.state == "in"]

    def GetLoadingLevelList(self):
        return [name for name, part in self.Levels.items() if part.state == "coming"]

    def EnableLevelVolume(self, name, yes):
        self.Levels[name].boxed = yes

    def free(self):
        return self.memory - self.taken - sum(part.size for part in self.Levels.values() if part.state != "out")

    def far(self, part):
        return math.hypot(part.x - self.me.x, part.z - self.me.z)

    def client(self):
        for part in self.Levels.values():
            if part.state == "coming" and self.now >= part.since:
                part.state = "in"
            near = abs(part.x - self.me.x) < 60 and abs(part.z - self.me.z) < 60
            if part.boxed and (part.state == "out") == near:
                part.state = "in" if near else "out" if part.state == "in" else part.state
        while self.leaving:
            self.leaving.pop().state = "out"
        self.lowest = min(self.lowest, self.free())

    def open(self, path, mode="r", *more, **others):
        if path == "/proc/meminfo":
            return io.StringIO(f"MemTotal: 1 kB\nMemAvailable: {self.free() * MB} kB\n")
        if str(path).startswith("/sdcard/"):
            out, files = io.StringIO(), self.files
            close = out.close
            out.close = lambda: (files.__setitem__(path, out.getvalue()), close())
            return out
        return real_open(path, mode, *more, **others)

    def install(self, phone):
        def module(name, **what):
            sys.modules[name] = made = types.ModuleType(name)
            made.__dict__.update(what)
            return made
        steps, game = [], MagicMock()
        game.Space.dynamicLevels = game.Space.lockLevels = game.Space.eventLevels = ()
        game.Space.spaceid, game.Space.spaceno, game.Space.destID = 7, 1, 0
        game.Controller.IsTeleporting = lambda: False
        player = game.Player
        player.instance.World, player.instance.Translation, player.Movie.enterFullScreenMovie = self, self.me, False
        player.Weather.levelStateModify = player.Weather.sceneLevelsStateModify = player.Weather.SceneLevelVisibleData = ()
        timer = module("Core.Timer.FrameTimerManager", AddFrameTimer=steps.append, CancelFrameTimer=lambda one: None)
        module("Core", Timer=module("Core.Timer", FrameTimerManager=timer))
        shown = types.ModuleType("Game.Game")
        shown.__getattr__ = lambda name: getattr(game, name)
        module("Game", Game=shown)
        sys.modules["Game.Game"] = shown
        engine, render = MagicMock(), MagicMock()
        engine.GetGameplay().Scenario.ActiveWorld, render.GetRenderOption = self, lambda name: "false"
        sys.modules.update(MEngine=engine, MRender=render, MType=MagicMock())
        tidy = module("Public.Utils.CommonUtil", TryGC=lambda **how: None)
        helper = module("Public.MHelper", LeaveWorld=self.leaving.append)
        module("Public", MHelper=helper, Utils=module("Public.Utils", CommonUtil=tidy))
        builtins.__dict__.pop("LKM_STATE", None)
        time.time, builtins.open = (lambda: self.now), self.open
        with real_open(SOURCE, encoding="utf-8") as f:
            exec(compile(f.read(), "client/mods.py", "exec"), {"__name__": "mods"})
        self.mod, self.step = builtins.LKM_STATE, steps[0]
        self.mod.update(shop=player.ShopCenter, free=0)  # the store is another test
        self.say(whole=1, **({"spare": 800 * MB, "least": 500 * MB} if phone else {}))
        self.client()

    def say(self, **what):
        builtins.LKM(json.dumps(what))

    def run(self, seconds):
        for _ in range(seconds * 30):
            self.now += 1 / 30
            self.step(1 / 30)
            self.client()
        check("the client's half has no errors: " + self.files.get("/sdcard/lightkeeper_mods.log", ""), "/sdcard/lightkeeper_mods.log" not in self.files)
        there = [self.far(part) for part in self.Levels.values() if part.state == "in"]
        gone = [self.far(part) for part in self.Levels.values() if part.state == "out"]
        return len(there), max(there), min(gone, default=1e9)


try:
    w = World(5120, 25, phone=False)
    have = w.run(200)[0]
    check("PC: it stops while 3 GB are free", 80 <= have < 100 and 3 * 1024 - 100 < w.free() < 3 * 1024)
    check("PC: it says so", json.loads(w.files["/sdcard/lightkeeper_world.json"])["full"])
    w.say(whole=0)
    w.run(5)
    check("PC: switched off, every part has its box again", all(part.boxed for part in w.Levels.values()) and w.run(1)[0] < 20)

    w = World(5120, 25, phone=True)
    check("phone with enough memory: all of it", w.run(200)[0] == 100)

    for name, size in (("even parts", 25), ("big parts", 60), ("all sizes", lambda: random.choice((5, 10, 20, 40, 150)))):
        w = World(2662, size, phone=True)
        have, last, first = w.run(500)
        check(f"{name}: much more than the client's own", have > 25)
        check(f"{name}: the nearest ones", last < first + 60)
        check(f"{name}: some memory stays free", w.lowest > 350 and w.free() >= 500)
        before = {n for n, part in w.Levels.items() if part.state == "in"}
        w.run(60)
        check(f"{name}: then it rests", before == {n for n, part in w.Levels.items() if part.state == "in"})
        w.me.x += 180
        _, last, first = w.run(240)
        check(f"{name}: it follows him", last < first + 60)
        w.taken = 600
        w.run(60)
        check(f"{name}: it makes room for the game", w.free() >= 500)
        w.taken = 0
        check(f"{name}: and takes it back", w.run(120)[0] >= have - 12)
        w.say(whole=0)
        w.run(8)
        check(f"{name}: switched off", all(part.boxed for part in w.Levels.values()) and w.run(1)[0] < 20)
finally:
    builtins.open = real_open
print(f"{good} passed, {bad} failed")
sys.exit(bad > 0)
