"""The mission in the side quest "Back Again" (20305, dungeon 602202, level script `SQ-Oldcity-M1`): back to the library of the Old City, where the
Fallen steal what is stored there.

The order, the words of the objectives and when one hears which line are from a video: https://www.youtube.com/watch?v=0GNjZgy0Czo (2:20 to 9:50).
It was read from small pictures: the words are too small there, but how long they are and where the line breaks fits one of the client's each time.
Another one, not looked at yet: https://www.youtube.com/watch?v=uQ523xg9iII. The places, the things, Zev and the lines are the client's, and
DungeonMonstersData says how many of each enemy there are. The names in the script say who belongs to which place, though mostly not how many: that is
shared out here so that it comes to the numbers of the table.
Ours: the seconds, how near he has to come, and at what health the Captain falls back.
Missing: the golden pictures of the people of the past, and the two books as items (docs/missions.md)."""
import courses

MISSION = 602202
TITLE = "Back Again"  # as the client calls the quest
INTERACT = 99  # InteractData: "Interact"
BOSS = "Quest_Fallen_Captain_Rifle_MiniBoss_Oldplace"
DREG, WRETCH, VANDAL, SNIPER, CAPTAIN, SERVITOR, SHANK, EXPLODER, SNIPES = ("Common_Fallen_" + kind for kind in (
    "Dreg_Pistol_Normal", "Wretch_Spear_Normal", "Vandal_Rifle_Normal", "Vandal_WireRifle_Elite", "Captain_Blade_Elite", "Servitor_Default_Elite",
    "Shank_Pistol_Normal", "Shank_Exploder_Normal", "Shank_Sniper_Normal"))
DOWNLOAD = 40  # seconds that the archives take: about as long as in the video (5:15 to 5:55)
LOOKS_ROUND, REMEMBERS = 14, 24  # seconds that Zev takes at the first shelf and in the last room, as there


def words(node):
    """An objective of the level script."""
    return f"TID_ETS_SQ-Oldcity-M1_NOD.{node}.Data.nodeDesc"


def says(wait, name):
    """What one hears: a line of DialogData."""
    return wait, "SideQuest_Oldcity_" + name


def story():
    """For missions.plan."""
    c = courses.Script(MISSION, TITLE)
    if not c.things:
        return []

    def zev(name):
        return c.people("SQ-Oldcity-M1", name)
    door, upstairs, hall, cliff, cliff_end = "门前复活点", "大厅前复活点", "走廊复活点", "悬崖复活点", "焚书队长"
    last = c.back("BossBubble2")
    waves = [(1.0, [*c.group("下载刷怪左-狙击", *[SNIPES] * 2), *c.group("下载刷怪左-自爆", *[EXPLODER] * 3)]),
             (14.0, [*c.group("下载刷怪右-dreg1", *[DREG] * 2), *c.group("下载刷怪右-近战1", *[WRETCH] * 4)]),
             (27.0, c.group("下载刷怪右-队长", CAPTAIN))]
    shelf, terminal, pack = "初始环境扫描点", "堕落者终端", "背包"
    captain = words("LypH6bKsbYQjwTkQ7yiyFM")

    def chat(name, **more):
        return {"quest": TITLE, "chat": "SideQuest_Oldcity_" + name, **more}
    return [
        c.way(words("QsKpbU8dEL7uphcXBHRtKe"), "大门前雷达", since="初始复活点", lines=[says(2.0, "01_intro")]),
        c.fight(words("bAoRYYNpxEVPZpeajA2v8Z"), "热身dreg1", "热身dreg2", "热身dreg3", "劫匪", ("热身二楼", *[VANDAL] * 3), back=c.back(door)),
        c.way(words("fq5RiEQ3R5ncXR4ufptN5T"), shelf, 8, people=zev("泽薇初始扫描"), back=c.back(upstairs)),
        c.stay(words("3vkazQxCuXE5s2F3W6k6AJ"), shelf, LOOKS_ROUND, says(0.5, "02_Zevcheck"), back=c.back(upstairs)),
        c.gather(words("N8EmRVb42s7LwabdET2CD2"), INTERACT, shelf, glows=True, back=c.back(upstairs)),
        chat("03_Zev", back=c.back(upstairs)),
        c.fight(words("NgYbrXrZi39kC3UesELXPm"), "走廊翻书小怪", "走廊翻书小怪1", ("走廊遭遇战", *[WRETCH] * 4), back=c.back(upstairs), people=[],
                lines=[says(0.5, "04_ZevCorridor")]),
        c.way(words("2N7fgD7QrH8hnsYPVFiYBW"), hall, 8, back=c.back(upstairs)),
        c.fight(words("RmSfYrap7jGpfa5D5hYc2M"), ("数据窃贼魔眼", SERVITOR), ("魔眼的小飞机", *[SHANK] * 8), back=c.back(hall),
                lines=[says(1.5, "051_Zevservitor")]),
        c.gather(words("DytSzetpwL5jxFBTTLKhNe"), INTERACT, terminal, glows=True, people=zev("泽薇图书馆"), back=c.back(hall),
                 lines=[says(0.5, "05_Zevserver")]),
        c.capture(words("gqTJrfQmDYi6YGytfYi5Dj"), "图书馆档案下载点", DOWNLOAD, waves=waves, back=c.back(hall),
                  lines=[says(0.5, "06_Zevscan"), says(5.0, "07_Zevflatt")]),
        c.way(words("ESW8r35aywRXAa9vsAp6PZ"), terminal, 5, back=c.back(hall), lines=[says(0.5, "081_Zevfinish")]),
        chat("08_libdata", back=c.back(hall)),
        c.way(words("NEz7U2BTHDEbocywCdzRPL"), cliff, 8, back=c.back(hall), people=[], lines=[says(1.0, "09_Cliffwalk")]),
        # He falls back twice: the level script has three places for him, with others of his crew at each
        c.way(words("qZTFDnUyEe9m4uCxtarcqD"), cliff_end, 25, back=c.back(cliff)),
        c.fight(captain, ("焚书队长", BOSS), ("Boss阶段1-shank", *[SHANK] * 6), until=2 / 3, back=c.back(cliff)),
        c.fight(captain, ("BossBubble1", BOSS), ("Boss阶段2-近战", *[WRETCH] * 3), ("Boss阶段2-暴徒", SNIPER),
                starts=2 / 3, until=1 / 3, back=c.back(cliff)),
        c.fight(captain, ("BossBubble2", BOSS), ("Boss阶段3-近战1", *[WRETCH] * 3), ("Boss阶段3-魔眼", SERVITOR),
                starts=1 / 3, back=c.back("BossBubble1")),
        c.gather(words("CYf2fdt2HrsSgx7p3MHB24"), INTERACT, "复活间书架", glows=True, back=last, lines=[says(1.0, "10_Lastroom")]),
        c.stay(words("iv9Sp6wwecwmFoNWhxfMU8"), "复活间书架", REMEMBERS, says(0.5, "11_Bookshelve"), back=last),
        c.way(words("MajsweirUMePk7ojr49hdB"), "脚印触发雷达", 5, back=last),
        c.gather(words("fQskmFHrna7f8C6iUw979i"), INTERACT, "手枪", glows=True, back=last, lines=[says(0.3, "12_2Engage")]),
        c.gather(words("TfQ88afLvKxv5yshJf595Q"), INTERACT, "电子备忘录", glows=True, back=last, lines=[says(0.3, "12_3Bulletshell")]),
        c.gather(words("37QuTbJFtVjuYzzA6aZ4xc"), INTERACT, pack, glows=True, back=last, people=zev("泽薇背包"), lines=[says(0.3, "12_1Datapad")]),
        c.stay(words("37QuTbJFtVjuYzzA6aZ4xc"), pack, 12, says(0.3, "12_Bag"), back=last),
        chat("13_Laststand", back=last)]
