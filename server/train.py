"""The operation "Thundering Rails", on the train (dungeon 210901). docs/train.md. Which enemies stand where is that of the general plan.
From a video of the whole run (https://www.youtube.com/watch?v=WiX-lpDrxtE, with chapters; searched on 2027-01-01): heatwaves on the two stretches in
the open (heat.py), the commander leaves with half of his health, his warship has to be shot down with cannonballs that mini-bosses in the front
carriage leave (guns.Shells), and then he is back with the same health, while the heaters of the deck burn.
From the client: the texts, where the cover is, where those with the cannonballs come ("ball droppers", 掉球怪), and that the boss stands there twice.
Ours: that only the third gun works, and who brings the cannonballs: the two Centurions that the list of the dungeon has for the last part."""
import missions

GUN, SHIP = "tCD2cZGiJqm9ZFZCXmvn3R", "yzy8TkjXvYAXCo2KsojNJH"
LOADER, BAR = "cabal大炮装填3", "可破坏物-飞船"  # names in the level script: what stands beside that gun, and the "Cabal Warship" with its health
BOSS = "GP_Train_Cabal_Centurion_BFG_Boss"
HITS, HALF, LONG = 3, 0.5, 900  # hits, and the share of his health, both as in the video; seconds after which it goes on without the ship, ours
TEXT = "TID_ETS_GauntletPrimary_Dream_train_NOD.{}.Data.bbList.0.nodeDesc".format
WAY = [(0.0, TEXT("veokgSuQHPUjm84AkaEy9S")), (80.0, TEXT("S9mbiqTWqCKM25rkZUKHxL")), (250.0, TEXT("PURnBU6SE5Mv6j3fSjRoTd")), (290.0, TEXT("hoKguyE7GrGsKo943Hd9JP")),
       (430.0, TEXT("wseVuLqjw3RhfaGU7i82KE")), (467.0, TEXT("t7ywUZPiMz6LLTVfrMrVaG")), (620.0, TEXT("sFSdLBf5mnFzrrRQr45EDG")), (1e9, TEXT("CRzwsSsQtjTwX5NDjkCT5e"))]
# where along the train (z) each objective ends: the carriages and the stretches between them
AGAIN = TEXT("sSpTzF4cPLQic2ZbE29CtT")  # "Defeat the Cabal commander controlling the train.", for the last part
SHELLS = [TEXT(part) for part in ("Yd8Ps4hUXd2aR5RMq2TZXc", "dhGQUTH8VSsG3TgW7Gz7rG", "AaMUXMNnRFt5yAAYR5qvZa")]  # to fetch one, to load it, to fire
OPEN = (84.0, 250.0), (290.0, 418.0)  # the stretches in the open
SHIPS, DECKS, RETREATS = "gp09001", "gp09004", "gp09002"  # MessageData
PACE = {SHIPS: 14.0, DECKS: 19.0}  # seconds from one wave to the next, as measured in the video
DECK = 600.0, 690.0


def name(thing):
    return (thing.get("Edit") or {}).get("editName") or ""


def story(plan, things):
    """The course of the operation (missions.plan)."""
    keys = {}
    for key, thing in things.items():
        keys.setdefault(name(thing), key)
    cover = [tuple(missions.place(thing)) for thing in things.values() if thing["Type"] == "MovingFireEntity" and name(thing).startswith("安全区域")]

    def heat(message, between):
        low, high = between
        return {"message": message, "pace": PACE[message], "between": between, "safe": [spot for spot in cover if low < spot[2] < high]}

    def where(step):
        return (step["at"] if "go" in step else step["enemies"][0][1])[2]

    def told(step, before=None):
        """With the objective of the game, and with the heat where he comes through the open: also on his way from there into the next carriage."""
        kind, z = "go" if "go" in step else "fight", where(step)
        text = next(text for end, text in WAY if z < end)
        waves = next(({"heat": heat(SHIPS, (low, high))} for low, high in OPEN if low < z < high or kind == "go" and before and low < where(before) < high), {})
        return {**step, kind: text, **waves}

    first, second = (at for at, step in enumerate(plan) if any(enemy[0].startswith(BOSS) for enemy in step.get("enemies", ())))
    helpers = [(share, enemies) for share, enemies in plan[second].get("help", ())]
    spots = [tuple(missions.place(things[keys[f"刷怪笼-掉球怪{number}"]])) for number in (1, 2)]
    late = [enemy for _, enemies in helpers for enemy in enemies]
    strong = [enemy for enemy in late if "Centurion" in enemy[0]]
    beside = [[enemy for enemy in late if enemy not in strong and tuple(enemy[1])[::2] == spot[::2]] for spot in spots]
    bringers = [[(leader[0], spot, *leader[2:]), *others] for leader, spot, others in zip(strong, spots, beside)]
    taken = [enemy for crowd in (strong, *beside) for enemy in crowd]
    rest = [(share, left) for share, enemies in helpers if (left := [enemy for enemy in enemies if enemy not in taken])]
    return [*map(told, plan[:first], [None, *plan]), {**told(plan[first]), "until": HALF},
            {"hold": LONG, "text": SHELLS[0], "at": spots[0], "waves": [], "lines": (), "message": RETREATS, "cannon": (GUN, SHIP, HITS),
             "shells": {"ball": keys["cabal炮弹1"], "loader": keys[LOADER], "bar": keys[BAR], "bringers": bringers, "texts": SHELLS}},
            *({**step, "go" if "go" in step else "fight": AGAIN} for step in plan[first + 1:second]),
            {**plan[second], "fight": AGAIN, "starts": HALF, "help": rest, "heat": heat(DECKS, DECK)}, *plan[second + 1:]]
