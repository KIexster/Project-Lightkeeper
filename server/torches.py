"""The operation "Incomplete Domain" (dungeon 210801) and Halimedron.
From a video (https://www.youtube.com/watch?v=GrQLDlpNkV8, with chapters; searched on 2027-01-01) and the texts of the level script: one goes through a
Vex portal, destroys two "simulations" by filling a brazier each with the Eyes of Njorun (simulation.py), and pursues Halimedron. At 80 % and at 40 %
of his health nothing hurts him until two and then four Eyes have been thrown at his core; for the last part he is in the upper arena.
From the client: "First brazier lit. Proceed to the second brazier.", "First brazier lit. The battle begins..." (MessageData gp08001 and gp08002), the respawn
points of the way, and where he fights in each arena. The level script has a third brazier, the lowest place, with no respawn point and with sparks that
it calls "abandoned": nobody goes there on live, and here neither.
Ours: which of the groups come when, and that one is put into the domain and into the upper arena: in the game one is thrown there."""
import math
import re

import missions

TEXT = "TID_ETS_Gauntletprimary_seduction_torch_NOD.{}.Data.bbList.0.nodeDesc".format
PORTAL, FIRST, SECOND = TEXT("VspiouCKbt5ZcfBnsQbzeb"), TEXT("9EKTvPScRdVYyHqJN5JmqJ"), TEXT("tQXiMHKKe6zfGQqzDFXTmS")
NEXT, PURSUE = (TEXT(part).replace("bbList.0.nodeDesc", kind) for part, kind in (("ZhBJHhCo7pNNX8cQp7rzfC", "title"), ("dVfGbqDnzLnJzNdydohoW3", "nodeTitle")))
DEFEAT = [TEXT(part) for part in ("6VzVXbVcpRCbsg5WTeJDYj", "PxCQmHyD4GY5NHH4PpT9BD", "rqJguqmDXKdzWshnhsVFhV")]
THROW = [TEXT(part) for part in ("WMToLYxr3VTNGCpN64uxuP", "4ULe2q8UQ22LrAtSy7MJuL")]
LIT, BEGINS, STOPPED = "gp08001", "gp08002", "gp08004"
NEAR, LOST = 14.0, 240.0  # metres; seconds after which the others are brought on, if nobody finds the way
NEEDS, PATIENCE = 10, 900  # Eyes for a brazier, and seconds until it goes on although it is not full. Ours, as in collapse.py
SHARES = 0.8, 0.4  # of his health, from the bar in the video
WAVES = r"0-\d|初始", r"\d-\d", ""  # in this order; the last one is everybody else
HELP = 0.34, 0.27, 0.2, 0.13, 0.06  # the share of its health that he has when more of them come, in the upper arena


def name(thing):
    return (thing.get("Edit") or {}).get("editName") or ""


def place(spot):
    """Which of the places: 1 is the abandoned one, 2 and 3 have a brazier, 4 and 5 are the arenas."""
    x, y, z = spot
    return 1 if y < 20 else 2 if y < 45 else 3 if y < 85 and z > 90 else 4 if y < 100 else 5


def story(plan, things):
    """The course of the operation (missions.plan)."""
    keys = {}
    for key, thing in things.items():
        if missions.place(thing):
            keys.setdefault(name(thing), key)
    groups = [(name(thing), missions.place(thing)) for thing in things.values() if thing["Type"] in ("BatchSpawn", "Monster") and missions.place(thing)]
    fights = [step for step in plan if "enemies" in step]
    last = next(step for step in reversed(fights) if any("GP_Torch" in enemy[0] for enemy in step["enemies"]))
    who = [(min(groups, key=lambda group: math.dist(group[1], enemy[1]))[0], enemy) for step in fights for enemy in step["enemies"]]
    boss = next(enemy for _, enemy in who if "GP_Torch" in enemy[0])

    def spot(called):
        return tuple(missions.place(things[keys[called]]))

    def back(called, towards):
        at, ahead = spot(called), spot(towards)
        return at, math.atan2(ahead[0] - at[0], ahead[2] - at[2])

    def crowds(number):
        """Those of a place, in waves."""
        here = [(group, enemy) for group, enemy in who if enemy is not boss and place(enemy[1]) == number]
        return [[enemy for group, enemy in here if next(one for one in WAVES if re.match(one, group)) is wave] for wave in WAVES]

    def sparks(parent):
        """The sparks of one of the folders of the level script."""
        return [key for key, thing in things.items() if thing["Type"] == "CollectBuffArea" and name(things.get(thing["Edit"].get("parent"), {})) == parent]

    def brazier(number, text, start, folder, message, marked, **more):
        around, *others = crowds(number)
        return {"hold": PATIENCE, "text": text, "at": spot(f"Raid烛台1-{number}"), "waves": [], "back": start, "floor": start[0][1] - 40, "around": around, **more,
                "simulation": {"need": NEEDS, "candle": keys[f"Raid烛台1-{number}"], "shows": [keys[f"烛台{number}充满"], keys[f"烛台{number}特效"]], "crowds": others,
                               "marked": [spot(one) for one in marked], "sparks": sparks(folder), "message": message}}

    def go(text, called, towards):
        return {"go": text, "at": spot(called), "range": NEAR, "timeout": LOST, "back": back(towards, called), "floor": spot(towards)[1] - 40}

    def duel(arena, turn, **more):
        """One part of the fight. turn: how often he has been protected by then."""
        need = {0: 0, 1: 2, 2: 4}[turn]
        text = THROW[turn - 1] if turn else DEFEAT[0]
        return {**last, "fight": text, "enemies": [(boss[0], spot(f"boss战斗路径点{arena}"), *boss[2:])], "floor": spot(f"boss战斗路径点{arena}")[1] - 30, **more,
                "simulation": {"need": need, "then": DEFEAT[turn], "sparks": [], "message": STOPPED, "marked": [spot(one) for one in (
                    ("boss机制怪1", "boss初始怪1") if arena == 1 else ("机制怪2", "机制怪3"))]}}

    pads = {key for key, thing in things.items() if thing["Type"] == missions.PAD}  # Prologue.furnish has them; this is the light on three of them
    lights = [(key, None) for key, thing in things.items() if thing["Type"] == "SceneModelEffect" and thing["Edit"].get("parent") in pads]
    domain, below, high = back("顺时针-复活点21", "Raid烛台1-2"), back("顺时针-复活点32", "boss战斗路径点1"), back("复活点boss2", "boss战斗路径点2")
    below_him = [enemy for crowd in crowds(4) for enemy in crowd]
    strong = [enemy for enemy in below_him if "Hydra" in enemy[0]]  # the "mutants" of the arena
    above = [enemy for crowd in crowds(5) for enemy in crowd]
    size = math.ceil(len(above) / len(HELP))
    return [
        {**plan[0], "go": PORTAL, "sets": lights, "at": spot("传送门"), "range": 6, "floor": min(plan[0].get("floor", 0.0), spot("传送门")[1] - 40)},
        brazier(2, FIRST, domain, "2↔3火花", LIT, ("2勇士1", "2勇士2", "2重复施压怪2"), take=domain),
        go(NEXT, "顺时针-复活点31", "顺时针-复活点2"),
        brazier(3, SECOND, back("顺时针-复活点31", "Raid烛台1-3"), "3↔1火花", BEGINS, ("3勇士", "3重复施压怪1", "3重复施压怪1-1")),
        go(PURSUE, "顺时针-复活点32", "顺时针-复活点3"),
        duel(1, 0, until=SHARES[0], back=below, around=[enemy for enemy in below_him if enemy not in strong]),
        duel(1, 1, starts=SHARES[0], until=SHARES[1], around=strong),
        duel(2, 2, starts=SHARES[1], take=high, back=high, help=[(share, above[n * size:(n + 1) * size]) for n, share in enumerate(HELP) if above[n * size:]])]
