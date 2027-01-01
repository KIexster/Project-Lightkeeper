"""When an emote of a new character begins and ends for the loader (server/clips.py), without the game: python -I tools/test_clips.py"""
import asyncio
import os
import subprocess
import sys
import tempfile
import types

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server"))
os.environ["DRGATE_DB"] = os.path.join(tempfile.mkdtemp(), "gate_db.json")
import gate  # noqa: E402
import clips  # noqa: E402
import others  # noqa: E402

results = []


def same(name, got, want):
    results.append(got == want)
    if got != want:
        print(f"  {name}: {got!r}, not {want!r}")


HANDLE, ENTER = "State.HandleFromRPC", "State.EnterStateFromRPC"
now = [100.0]
clips.time = types.SimpleNamespace(monotonic=lambda: now[0])

with tempfile.TemporaryDirectory() as folder:
    clips.roster.FOLDER = folder
    clips.roster.everybody.cache_clear()  # gate has read those of the player already
    os.mkdir(os.path.join(folder, "h904"))
    open(os.path.join(folder, "h904", "emote.dat"), "wb").close()
    me = types.SimpleNamespace(avatar_id=b"me", position=[1.0, 2.0, 3.0], characters=types.SimpleNamespace(role="h904"), settled=False, over=False, avatar={"x": 1})
    does = lambda call, what, *rest: others.Others.does(types.SimpleNamespace(session=me), call, what, *rest)  # the way that the calls of the client take

    same("nothing yet", clips.now(me), "")
    does(HANDLE, 43)
    same("another command", clips.now(me), "")
    does(HANDLE, 44, {"emoteID": 1})
    same("an emote", clips.now(me), "h904-1")
    does(ENTER, "EmoteFall", {})
    same("a state of the emote does not end it", clips.now(me), "h904-1")
    me.position = [1.1, 2.0, 3.1]
    same("a small step neither", clips.now(me), "h904-1")
    does(HANDLE, 44, {"emoteID": 1})
    same("once more is a new one", clips.now(me), "h904-2")
    me.position = [2.0, 2.0, 3.1]
    same("he walks away", (clips.now(me), clips.now(me)), ("", ""))
    does(HANDLE, [44, {}])
    same("as part of a list", clips.now(me), "h904-3")
    does(ENTER, "Jump", {})
    same("he jumps", clips.now(me), "")
    for number, what in ((3, "he walks"), (6, "he jumps"), (45, "the emote of the game is over")):
        does(HANDLE, 44, {"emoteID": 6400001})
        started = clips.now(me)
        does(HANDLE, number)
        same(what, (started[:5], clips.now(me)), ("h904-", ""))
    does(HANDLE, 45)
    same("the end of none", clips.now(me), "")
    does(HANDLE, 44)
    now[0] += clips.LONGEST + 1
    same("not for ever", clips.now(me), "")
    does(HANDLE, 44)
    me.characters.role = "h102"
    same("another character", clips.now(me), "")
    for role in ("h102", "h905", "h113", "", None):
        me.characters.role = role
        does(HANDLE, 44)
        same(f"no file for {role}", clips.now(me), "")

    # abilities
    me.characters.role = "h904"
    clips.cast(me, "superAbility")
    same("a Super without a file", clips.now(me), "")
    open(os.path.join(folder, "h904", "super.dat"), "wb").close()
    clips.cast(me, "superAbility")
    said = clips.now(me)
    same("a Super", (said[:5], said[-6:], len(said) < 32), ("h904-", "-super", True))
    me.position = [9.0, 2.0, 3.0]
    does(HANDLE, 3)
    does(HANDLE, 6)
    does(ENTER, "SkillSwitchOut", {})
    same("he can move in it", clips.now(me), said)
    clips.cast(me, None)
    same("something else is no ability", clips.now(me), said)
    does(HANDLE, 44)
    same("an emote after it", clips.now(me)[-6:] != "-super" and clips.now(me) != "", True)
    clips.cast(me, "superAbility")
    does(ENTER, "DeadShowGhost")
    same("he dies", clips.now(me), "")
    clips.cast(me, "superAbility")
    clips.cast(me, "activeSkill_1")
    same("the next ability has no file: the game's own is there", clips.now(me), "")

    # Blazing Shot: held, and it begins with the shots
    open(os.path.join(folder, "h904", "first.dat"), "wb").close()
    clips.cast(me, "activeSkill_1", 1896)
    does(ENTER, "SomethingElse")
    same("he holds it", clips.now(me), "")
    does(ENTER, "ForbidFall")
    same("he lets go", clips.now(me)[-6:], "-first")
    clips.playing.clear()
    does(ENTER, "ForbidFall")
    same("only once", clips.now(me), "")
    clips.cast(me, "activeSkill_1", 1896)
    now[0] += clips.HOLDS + 1
    does(ENTER, "ForbidFall")
    same("too late", clips.now(me), "")
    clips.cast(me, "activeSkill_1", 1896)
    does(ENTER, "DeadShowGhost")
    does(ENTER, "ForbidFall")
    same("he died meanwhile", clips.now(me), "")
    # which way he goes, against where he looks
    for name in ("second", "second-back", "second-left"):
        open(os.path.join(folder, "h904", name + ".dat"), "wb").close()
    for yaw, step, want in ((0, (0, 1), "-second"), (0, (0, -1), "-back"), (0, (1, 0), "-left"), (0, (-1, 0), "-second"), (1.5708, (1, 0), "-second"),
                            (1.5708, (-1, 0), "-back"), (3.1416, (-1, 0), "-left"), (-3.1, (0, -1), "-second"), (0, (0, -.05), "-second")):
        now[0] += 5
        me.yaw = yaw
        for _ in range(3):
            now[0] += .1
            me.position = [me.position[0] + step[0] * .5, 2.0, me.position[2] + step[1] * .5]
            clips.went(me)
        clips.cast(me, "activeSkill_2", 1895)
        same(f"yaw {yaw}, step {step}", clips.now(me).endswith(want), True)
    now[0] += 1
    said = clips.now(me)
    clips.cast(me, "activeSkill_2", 1895)
    same("he has stood still since: not decided yet", clips.now(me), said)
    now[0] += clips.DECIDES + .01
    same("he stays there", (clips.now(me) != said, clips.now(me)[-7:]), (True, "-second"))
    for yaw, step, want in ((0, (.4, 0), "-left"), (0, (0, -.4), "-back"), (0, (0, .4), "-second"), (3.1416, (0, .4), "-back")):
        now[0] += 5
        me.yaw = yaw
        clips.cast(me, "activeSkill_2", 1895)
        now[0] += .05
        me.yaw = yaw + 2  # he may turn in it
        me.position = [me.position[0] + step[0], 2.0, me.position[2] + step[1]]
        clips.went(me)
        same(f"from standing, yaw {yaw}, step {step}", clips.now(me).endswith(want), True)
    now[0] += 5
    clips.cast(me, "activeSkill_2", 1895)
    does(ENTER, "DeadShowGhost")
    now[0] += 1
    same("he died before", clips.now(me), "")
    clips.cast(me, "activeSkill_2", 1895)
    now[0] += 1
    clips.now(me)
    does(HANDLE, 3)
    same("a clip for a way does not end when he walks", clips.now(me)[-7:], "-second")

    # the stance of a Super, and its shots
    me.abilities = types.SimpleNamespace(form=None)
    for name in ("super-hold", "super-shot"):
        open(os.path.join(folder, "h904", name + ".dat"), "wb").close()
    clips.cast(me, "superAbility")
    same("the cast, before the client is in it", clips.now(me)[-8:], "-super-h")
    now[0] += clips.SOON + .1
    same("no Super came", clips.now(me)[-6:], "-super")
    me.abilities.form = {"TransformID": 1}
    said = clips.now(me)
    same("he is in it", said[-8:], "-super-h")
    clips.blow(me)
    same("a shot", clips.now(me)[-13:], "-super-shot-h")
    clips.cast(me, "activeSkill_2", 1895)
    now[0] += clips.DECIDES + .01
    same("an ability meanwhile", clips.now(me)[-9:], "-second-h")
    me.abilities.form = None
    same("it is over", clips.now(me)[-7:], "-second")
    os.remove(os.path.join(folder, "h904", "super-shot.dat"))
    said = clips.now(me)
    clips.blow(me)
    same("no file for a shot", clips.now(me), said)
    os.remove(os.path.join(folder, "h904", "super-hold.dat"))
    me.abilities.form = {"TransformID": 1}
    same("no file for the stance", clips.now(me), said)

    # empty hands ("bare"): from the button on, also while the clip is still to come
    me.abilities.form = None
    everybody = clips.roster.everybody
    clips.roster.everybody = lambda: {"h904": {"parts": {"first": {"bare": True}, "second": {"bare": False}}}}
    open(os.path.join(folder, "h904", "first.dat"), "wb").close()
    clips.cast(me, "activeSkill_1", 1896)
    same("the button is down", clips.now(me), "h904-0-first-wait")
    now[0] += 1
    does(ENTER, "Aim")
    same("he holds it", clips.now(me), "h904-0-first-wait")
    does(ENTER, "ForbidFall")
    same("he lets it go", clips.now(me)[-11:], "-first-bare")
    clips.cast(me, "activeSkill_1", 1896)
    now[0] += clips.EMPTY + .1
    same("nothing came of it", clips.now(me), "")
    does(ENTER, "ForbidFall")
    same("he only held it for long", clips.now(me)[-11:], "-first-bare")
    clips.cast(me, "activeSkill_1", 1896)
    does(ENTER, "DeadShowGhost")
    same("he died with the button down", clips.now(me), "")
    clips.cast(me, "activeSkill_1", 1896)
    me.characters.role = "h102"
    same("another character meanwhile", clips.now(me), "")
    me.characters.role = "h904"
    clips.cast(me, "activeSkill_2", 1896)
    same("this one keeps the guns", clips.now(me), "")
    does(ENTER, "ForbidFall")
    same("also while it plays", clips.now(me)[-7:], "-second")
    clips.cast(me, "activeSkill_1", 5)
    same("one that begins with the button", clips.now(me)[-11:], "-first-bare")
    clips.roster.everybody = everybody

    gate.GateUdp.here = types.SimpleNamespace(sessions={1: me})
    async def who(was, wait):
        return "h904"
    gate.who_plays = who

    async def asked():
        clips.time = __import__("time")
        waiting = asyncio.create_task(clips.who_plays(""))
        await asyncio.sleep(0.1)
        does(HANDLE, 44)
        return await asyncio.wait_for(waiting, 1)
    same("the loader hears of it at once", asyncio.run(asked())[:5], "h904-")
# The emulator itself: which module comes first matters, and here gate was there before
start = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import drserver", sys.path[0]], capture_output=True, text=True)
same("the emulator starts", start.returncode and start.stderr, 0)
print(sum(results), "passed,", results.count(False), "failed")
sys.exit(not all(results))
