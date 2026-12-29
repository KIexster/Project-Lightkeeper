"""The half of the graphics settings that runs inside the client. pages.py sends it as graphics.json, which client.py makes from this file, and then
messages: LKG('{"options": {"EnableBloom": false}, "level": "B1", "scale": 0.8, "fps": 60}'). Everything goes through the client's own functions, and what is not
in the last message gets the game's own value back. Its Python knows no `~x`, no `+x` and no `a, *b = c` (server/clientcode.py)."""


def _install():
    import builtins
    import json
    import time

    import Core.Timer.FrameTimerManager as FrameTimer
    import Game.Game as G
    import MPlatform
    import MRender

    TAG, RANK = 252, 40  # above the game's presets and settings (0 to 25), below what photo mode, films and abilities set for a while (50 to 100)
    have = builtins.__dict__.get("LKG_STATE")
    if have is None:
        have = {"options": {}, "level": None, "scale": 0, "fps": 0, "errors": 0, "refused": [], "report": None, "next": 0.0, "timer": None}

    def note(what):
        have["errors"] += 1
        if have["errors"] <= 12:
            import traceback
            f = open("/sdcard/lightkeeper_graphics.log", "a" if have["errors"] > 1 else "w")
            f.write(what + "\n" + traceback.format_exc() + "\n")
            f.close()

    def options(new):
        old = have["options"]
        for name in [name for name in old if name not in new]:
            MRender.ResetRenderOptionByTag(name, TAG)
            old.pop(name)
        for name, value in new.items():
            if name not in have["refused"] and (name not in old or old[name] != value):
                try:
                    MRender.SetRenderOptionByTag(name, value, RANK, TAG)
                    old[name] = value
                except BaseException:  # noqa: BLE001  one that this version of the game does not have
                    have["refused"].append(name)
                    note(name)

    def level(code):
        """The class of phones that the game takes this one for. Its presets, the numbers of enemies' ragdolls, bullets and so on belong to it. The
        choice in the game's own settings goes on working: it is one of four presets of the class."""
        render, config = G.RenderOption, G.GameConfig
        render.dDeviceLevel = code
        render.deviceLevel = code or render.GetDefaultDeviceLevel()
        render.customLevel = None
        render.ApplyCustomRenderLevel()
        config.SetDeviceLevel(code)

    def scale(part):
        if part:
            MRender.SetRenderOptionByTag("ScreenScale", G.RenderOption.CheckScreenSizeOdd(part), RANK, TAG)
        else:
            MRender.ResetRenderOptionByTag("ScreenScale", TAG)

    def fps(most):
        G.GameConfig.debugFPS = most or None
        G.GameConfig.ApplyFrameLimit()

    def report():
        """For the menu: at what size the world is drawn now."""
        part = float(MRender.GetRenderOption("ScreenScale"))
        now = [int(MPlatform.GetDeviceWidth() * part + 0.5), int(MPlatform.GetDeviceHeight() * part + 0.5), G.RenderOption.deviceLevel]
        if now != have["report"]:
            have["report"] = now
            f = open("/sdcard/lightkeeper_graphics.json", "w")
            f.write(json.dumps({"width": now[0], "height": now[1], "level": now[2], "refused": have["refused"]}))
            f.close()

    def step(dt=0.0):
        now = time.time()
        if now > have["next"]:
            have["next"] = now + 1.0
            try:
                report()
            except BaseException:  # noqa: BLE001
                note("report")

    def hear(text):
        try:
            want = json.loads(text)
        except BaseException:  # noqa: BLE001
            return note("message " + text[:200])
        for name, how in (("level", level), ("options", options), ("scale", scale), ("fps", fps)):
            if want[name] == have[name]:
                continue
            try:
                how(want[name])
                if name != "options":
                    have[name] = want[name]
            except BaseException:  # noqa: BLE001
                note(name)
        have["next"] = 0.0

    if have["timer"] is not None:
        FrameTimer.CancelFrameTimer(have["timer"])
    builtins.LKG_STATE, builtins.LKG = have, hear
    have["report"] = None
    have["timer"] = FrameTimer.AddFrameTimer(step)


_install()
