"""The mission in Estela's quest "Final Choice" (20816, dungeon 603702, level script `Estela_Quest03_LOOP`): the skull of the Ahamkara Zelpachad
shows her the home that she had with Elathi, and she has to choose to leave it.

The order is from a video: https://www.youtube.com/watch?v=BBZeBeB1LF0&t=4270s (71:10 to 79:59). One shot at the skull, and she is at home. A day with
firewood, a bow and targets; the same day again, with a revelation outside ("You must awaken."), and again, with one inside ("You must leave.");
then the door is closed, and the third one leads to the bedroom: the birthday. She breaks the rune, the house burns, and in the cave she destroys the skull.
The places, things, lines and words of the objectives are the client's own.
Ours: how near she has to come, how long the lines take, what the targets and the skull can take, and which of the four pictures of the level script
belongs to which day. They are taken by their numbers, and the fourth is not used: the video has three.
Missing: the walls of the house and the fire (docs/missions.md), the bow in her hands, and the targets of the second and third day, which the player of the
video did not need."""
import courses

MISSION = 603702
TITLE = "Final Choice"
TAKE, INTERACT = 41, 99  # InteractData: "Take", "Interact"
TARGET, UNSEEN = "s4378", "s3127"  # BaseModel: that of the targets which stand there at first (靶子); what the level script gives to what has none
WEAK, TOUGH = "Common_Fallen_Dreg_Pistol_Normal", "Common_Cabal_Colossus_HeavySlugThrower_Elite"  # as much health has a target, and the skull in the end
SKULL, HEART = "泽拉帕赫的头骨", "可破坏物"
HOUSE, ELATHI, COOKING = "幻境雷达-判断是否进入屋子", "伊拉蒂", "伊拉蒂-做饭"
WOOD, PILE = [f"幻境交互物-木柴{n}" for n in range(1, 6)], "幻境交互物-木柴放置处"
BOW, RACK = "幻境交互物-拾取弓箭", "幻境交互物-放下弓箭"
YARD, INDOORS = [f"可破坏物-院中箭靶{n}" for n in (1, 2, 3)], "可破坏物-屋内箭靶4"
RUNE, BEDROOM, DOOR = "幻境交互物-阿罕卡拉符文", "幻境雷达-靠近卧室", ("回忆组件-段3木门", "门碰撞")
AWAKEN, LEAVE, TRUTH = "ts01209", "ts01210", "ts01211"  # MessageData: "You must awaken.", "You must leave.", "The truth lies in the bedroom."
AFTER = 8.0  # seconds, then other words stand there ("Ignore him."). Ours


def words(part, node, key="nodeDesc"):
    return f"TID_ETS_Estela_Quest03_LOOP.{part}_NOD.{node}.Data.{key}"


def dream(node, number=None, other=False):
    """An objective at home. number: one of several that the node has. other: what it says after a while."""
    return words("2Dream", node, (f"bbList.{number}." if number is not None else "") + ("newNodeDesc" if other else "nodeDesc"))


def says(*lines):
    return [(wait, "side_char_Estela_quest03_" + name) for wait, name in lines]


def story():
    """For missions.plan."""
    c = courses.Script(MISSION, TITLE)
    if not c.things:
        return []

    def people(*names):
        return c.people("Estela_Quest03_LOOP", *names)

    def turns(node, number=None):
        """The words of an objective, which change after a while."""
        return {"turns": (AFTER, dream(node, number, other=True))}

    def chat(name, **more):
        return {"quest": TITLE, "chat": "side_char_Estela_quest03_" + name, **more}

    def day(node, number, *lines, **more):
        """The same day again: wood, and a revelation. It is the second and the third one."""
        return [c.gather(dream(node, 0), TAKE, *WOOD, back=yard, lines=says(*lines), sets=c.sets(新放置的柴火堆=courses.GONE), **more),
                c.gather(dream(node, 1), INTERACT, PILE, back=home),
                c.align(dream(node, 3), number, back=home, sets=c.sets(新放置的柴火堆=None), **turns(node, 3))]
    cave, home, yard = c.back("狼-对话"), c.back(HOUSE), c.back("幻境雷达-离开房子")
    shut = {name: None for name in DOOR}
    gone = {name: courses.GONE for name in ("靶子1", "靶子2", "靶子3")}
    heart = [
        c.smash(words("1DragonHeart", "5GxSiDfSLnvieLvfMVMwEW"), WEAK, UNSEEN, HEART, back=cave, lines=says((1.0, "23"), (9.0, "24")), sets=c.sets(**{SKULL: None}))]
    first = [
        c.stay(dream("PJqzjAmzCPVBJ73xrKQY9L"), HOUSE, 16, *says((1.0, "06"), (11.0, "06_1")), take=home, back=home, people=people(COOKING),
               sets=c.sets(靶子1=None, 靶子2=None, 靶子3=None, 桌上的书本=None)),
        c.gather(dream("PJqzjAmzCPVBJ73xrKQY9L"), TAKE, *WOOD, back=yard, lines=says((0.5, "07"))),
        c.gather(dream("NmJS6nT8SFZDynjZx2FVgB"), INTERACT, PILE, back=home, lines=says((0.5, "11"))),
        c.gather(dream("KsJ4SWnSp5Yxezj2q7iZGg"), TAKE, BOW, back=home, lines=says((0.5, "13")), sets=c.sets(新放置的柴火堆=None)),
        c.smash(dream("Qppa9jfXdeBq3kWnawhhuG", 0), WEAK, TARGET, *YARD, back=yard, sets=c.sets(**gone)),
        c.way(dream("GLgiY246xAPhLkcV4UBypG"), COOKING, 6, lines=says((0.3, "14")), back=yard),
        c.gather(dream("tbgBZT4eKviq5CbJHa7RMa"), INTERACT, RACK, back=home, lines=says((0.3, "25")))]
    again = [
        *day("y2bAbLt847ZwgSpYppr4FJ", 1, (4.0, "09")),
        *day("YjnFGXsbpDAHUB4Lhky4pD", 2, (0.5, "10"), message=AWAKEN),
        c.smash(dream("t6CZdQm8RvtBUGHBrjjdcD", 0), WEAK, TARGET, INDOORS, back=home, lines=says((0.5, "15")), sets=c.sets(**shut), message=LEAVE),
        c.align(dream("t6CZdQm8RvtBUGHBrjjdcD", 1), 3, back=home, **turns("t6CZdQm8RvtBUGHBrjjdcD", 1))]
    birthday = [
        c.way(dream("PbLgCKuD4MkZCd2qt6bdx6"), BEDROOM, 4, back=home, lines=says((1.5, "16")), message=TRUTH, **turns("PbLgCKuD4MkZCd2qt6bdx6")),
        chat("17", people=people(ELATHI)),
        c.gather(dream("kk4NUnHu37GMS3hws4tnwQ"), INTERACT, RUNE, back=home, **turns("kk4NUnHu37GMS3hws4tnwQ")),
        c.way(dream("4Uodj8VibVceHBNN8tLAim"), "幻境雷达-离开房子", 6, back=home, lines=says((1.0, "18")),
              sets=c.sets(**{name: courses.GONE for name in DOOR}), **turns("4Uodj8VibVceHBNN8tLAim")),
        c.way(dream("7DHygJXL383c46scFSrF34"), "幻境雷达-离开房子1", 8, back=yard, lines=says((0.5, "18_1")), people=[])]
    wish = [
        c.smash(words("3Wish", "XubNXRaAxSEuohUgndgnaa"), TOUGH, UNSEEN, HEART, take=cave, back=cave, people=[], lines=says((0.5, "20"))),
        chat("21"), chat("21_1", sets=c.sets(**{SKULL: courses.GONE})),
        c.way(words("3Wish", "gmTqbstKnvUEFMSAZ2wbe7"), "狼-对话", 5, back=cave, people=people("狼-登场")),
        chat("22")]
    return heart + first + again + birthday + wish
