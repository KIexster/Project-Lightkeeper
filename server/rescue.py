"""The mission "Surrounded" (dungeon 601301, level script `M3`): Jiangshi is under attack. Its course is read off a video of the live game
(docs/missions.md): what the player had to do and when, what one hears, and who came. A line is found by its words, and so has its real id. The
places are those of the level script. A video does not tell how many enemies a group has: that is counted on the pictures, as far as one sees
them, and which group it was is told by its name and its place. When the boss is protected, the
mines, the shields and the elite Vandals are from a recording."""
import courses

MISSION = 601301
# Texts by their number (murmur3 of the name, which is not known): the tables of the client have them like this, too
INFERNO, STAND, EYE = "1328642195", "2004639953", "3361244234"  # the titles
SURVIVORS, REPEL, CHECK, HALL, DEFEND, CONSULT, FOLLOW, DEFEAT = (
    "594775093", "4215158524", "1663996936", "31334766", "1814240601", "242639865", "4135093376", "794132206")
DREG, WRETCH, VANDAL, MARKSMAN, CAPTAIN, SHANK, SERVITOR = (
    "Common_Fallen_Dreg_Pistol_Normal", "Common_Fallen_Wretch_Spear_Normal", "Common_Fallen_Vandal_Rifle_Normal",
    "Common_Fallen_Vandal_WireRifle_Normal", "Common_Fallen_Captain_MoltenWelder_Elite", "Common_Fallen_Shank_Exploder_Normal",
    "Common_Fallen_Servitor_Default_Elite")
ELITE = "Common_Fallen_Vandal_Rifle_Elite"
KEEPER = "Servitor_Head_Support"  # they protect the boss; the Dregs that come with the first one do not (the recording: it ends as the last Servitor dies)
FLEES, AGAIN, NEARLY = 0.6, 0.3, 0.15  # the health of the boss when he flees, is protected once more, and "It's almost down!" (that is from the video)
MINES = [  # (key of the level script: many have the same name, how long the beam is)
    ("FQQyMcVpGaNX83yexs9FGY", 8.2), ("hjaWmSWHq568dD3FDHQbYK", 11.6), ("S5oyUWLkvuiRrdVLt7a5ng", 6.6), ("kyrX2GMN5MFmDuuisncftf", 7.0),
    ("9fLWrseofcXftQt6bAiVXj", 6.1), ("aLa4tg7xwkZr4gzAvfkaz2", 6.4), ("TRGP2xyxSJU3zz85itUj79", 7.2), ("CeBU2yZiquQKSLaoqHGKST", 12.7),
    ("tGJLMPDY4AncTtep2j2S25", 6.0), ("kQzKqpEq6ZwkwwiQyXiU3Z", 6.2), ("6dxnyA6BF4oMTHzwkP3Dt2", 6.7), ("ufLrp7ptaJDDaKVRD9Bore", 5.3),
    ("rz7uBLwN9EhFsmTDiqtD7a", 13.1), ("ayKu8Ly7mTdvDg5y29JKJP", 7.7), ("Q2cq2xb4s5NnCjd8pmULpC", 7.7), ("47VsapPKKA66S8XvXcyVtN", 11.0)]


# From the recording: the scenes that play in the world while one goes on, and the music
WOUNDED = "cj_m3_cj0022_muyingshoushang_new"  # Mu Ying with the wounded guerrilla; it repeats
SHIPS = "cj_m3_cj006_feichuanfeiguo"  # ships of the Fallen fly over the city
AYUELA = "[NPC]Ayuela"
ON_THE_ROOF, AT_THE_STATION = (-105.4, 48.7, 3.2), (-70.0, 66.2, 275.5)  # where she fights
FLANK = [("[N]侧翼游击R1", (-116.4, 64.0, 278.6)), ("[N]侧翼游击R", (-114.6, 64.2, 287.4)), ("[N]侧翼游击L1", (-120.1, 65.3, 292.6)),
         ("[N]侧翼游击L", (-110.4, 65.4, 291.3))]  # those who come forward when the defence begins, and where to
FRONT = [("[N]L1战斗游击", (-134.2, 63.4, 287.0)), ("[N]M1战斗游击", (-122.5, 63.3, 278.0)), ("[N]B战斗游击", (-132.6, 63.2, 277.6)),
         ("[N]B1战斗游击", (-150.1, 63.3, 278.7)), ("[N]L战斗游击", (-146.8, 63.2, 278.6))]  # and those who run out of the station


def music(number):
    return "music_m3", f"play_m3_section_{number:02}"


def says(*lines):
    return [(wait, "camp_ch01_M3_" + name) for wait, name in lines]


def story():
    """For missions.plan."""
    c = courses.Script(MISSION, INFERNO)
    if not c.things:
        return []
    crossing = c.people("M3", (AYUELA, ON_THE_ROOF), *(f"[N]战斗游击-十字路{number}" for number in range(4)))
    flank, front, ayuela = c.people("M3", *FLANK), c.running(c.people("M3", *FRONT)), c.people("M3", (AYUELA, AT_THE_STATION))
    first = [
        {"movie": "iec_m3_intro_new", "tune": ("ambience_02", "play_amb_m3")},
        c.way(SURVIVORS, (-139.9, 44.0, -69.7), 14, "[RP]1", lines=says((1.0, "01"), (18.0, "02")), around=[
            enemy for name in ("近", "近1", "近2", "远1", "远2", "远3") for enemy in c.group("1拾荒呆逼-" + name)],
              tune=music(2), scenes=[(0, SHIPS, 18.0), (15.5, "cj_m3_cj001_youjiduibeizhui", 16.0), (18.2, SHIPS, 18.0)],
              lands=[c.lands(6.0, "堕落者出生飞船_Common_Fallen_Skiff_Spawn_Normal 0001", (DREG, (-127.5, 44.4, -88.9)), (DREG, (-130.8, 42.7, -82.0)))]),
        c.way(SURVIVORS, "[RP]3路口尽头复活点", 9, lines=says((0.5, "03")), people=c.people("M3", "[N]木鹰"), allies=crossing),
        c.fight(REPEL, ("2-第一波近处1", DREG, DREG), ("2-第一波近处2", DREG, DREG), ("2-第一波右侧rifile", ELITE), ("2-第一波队长", CAPTAIN),
                back=c.back("[RP]3路口尽头复活点"), lines=says((0.3, "04"), (9.0, "0401")), tune=music(3),
                scenes=[(0.4, WOUNDED, None)], lands=[c.lands(1.0, "堕落者出生飞船1", (DREG, (-120.4, 42.3, 34.7)), (DREG, (-122.3, 42.3, 35.3)),
                                                              (DREG, (-120.0, 42.8, 42.6)))]),
        c.fight(REPEL, ("2-第二波突进1", DREG, DREG), (("2-第二波突进2", (-120.0, 42.8, 42.6)), DREG, DREG)),
        c.way(CHECK, "[R]IEC播放", 6, lines=says((0.2, "05"), (0.3, "06")), tune=music(4)),
        {"movie": "iec_m3_mid_new"},
        c.fight(CHECK, ("2-第一波左侧", *[SHANK] * 5), back=c.back("[RP]5十字路口复活点2")),
        c.way(HALL, (-96.6, 46.5, 53.9), 9, "[RP]5十字路口复活点2", tune=music(6)),
        c.way(HALL, "[R]3-2玩家到达桥", 12, lines=says((2.0, "10"), (12.0, "08")), mines=MINES, scenes=[(4.0, SHIPS + "03", 18.0)], around=[
            enemy for name in ("左1", "左2", "左3", "中1", "中2", "右1", "右3") for enemy in c.group("爆炸飞机" + name)]),
        c.way(HALL, "[R]阿月拉出现", 14, around=c.group("自爆刷怪笼1", SHANK, SHANK, SHANK) + c.group("自爆刷怪笼2", SHANK, SHANK))]
    c.title = STAND
    second = [
        c.way(DEFEND, (-87.1, 64.0, 244.5), 14, lines=says((0.3, "09")), people=[], allies=c.people("M3", *(name for name, _ in FLANK)) + ayuela,
              scenes=[(1.0, "cj_m3_cj019_zhezhanbaozha_new", 13.8)]),
        c.way(DEFEND, "6-车站复活点", 10),
        c.fight(DEFEND, ("车站前跳下怪", ELITE), ("车站前飞船怪", DREG, DREG), ("4-第零波手枪1", DREG, DREG),
                back=c.back("6-车站复活点"), lines=says((0.5, "52")), rest=4.0,
                lands=[c.lands(3.0, "4-第零波手枪2", (DREG, (-140.1, 59.9, 264.6)), (DREG, (-136.7, 59.2, 262.2)))]),
        c.fight(DEFEND, ("4-第一波dreg1", DREG, DREG), ("4-第一波dreg3", DREG, DREG), lines=says((0.3, "11"), (3.0, "13"), (18.0, "0901")),
                tune=music(7), allies=flank + front + ayuela, scenes=[(3.0, "cj_m3_cj025_youjiduipaochuchezhan", 10.0)],
                lands=[c.lands(5.0, "4-1堕落者出生飞船", (DREG, (-132.2, 58.9, 255.8)), (DREG, (-134.5, 58.9, 254.0)), (ELITE, (-130.5, 58.9, 254.0)))]),
        c.fight(DEFEND, ("4-第二波dreg1", DREG, DREG), ("4-第二波dreg3+vandal", DREG, VANDAL), ("4-第二波近战2", WRETCH, WRETCH),
                (("4-第二波狙击1", (-145.0, 71.0, 237.7)), MARKSMAN), back=c.back("7-车站复活点"),
                lands=[c.lands(1.0, "4-第二波近战1", (WRETCH, (-122.4, 61.0, 263.6)), (WRETCH, (-128.0, 59.6, 258.2)))]),
        c.fight(DEFEND, ("4-第三波近战3", WRETCH), lines=says((4.0, "0902")), lands=[
            c.lands(0.5, "4-第三波近战2", (WRETCH, (-143.2, 62.4, 271.9)), (WRETCH, (-140.1, 59.9, 264.6))),
            c.lands(1.0, "4-第三波dreg2飞船", (DREG, (-173.3, 58.8, 254.8)), (DREG, (-174.8, 59.8, 262.2))),
            c.lands(3.5, "4-第三波魔眼+队长飞船", (CAPTAIN, (-138.6, 59.0, 251.0)), (SERVITOR, (-139.4, 59.0, 247.7)), (SERVITOR, (-129.4, 58.9, 255.3)))]),
        c.way(CONSULT, "阿月拉1", 6, lines=says((0.2, "72")), people=c.people("M3", "阿月拉1"), allies=flank + front, tune=music(8)),
        {"chat": "camp_ch01_M3_68", "quest": STAND},
        c.way(FOLLOW, (-224.0, 52.0, 251.7), 11, "7-车站复活点", lines=says((0.5, "07")), people=[], tune=music(9), scenes=[(5.0, SHIPS + "02", 18.0)])]
    c.title = EYE
    third = [
        c.fight(DEFEAT, "究极乙太魔眼", back=c.back("8-车站复活点"), lines=says((1.0, "14")), until=FLEES, tune=music(10),
                scenes=[(0, "cj_m3_cj0023_bosschuchang_new01", 9.0)]),
        c.fight(DEFEAT, ("M3_强化魔眼", "M3_Fallen_PrimeServitor_Boss"), back=c.back("8-车站复活点"), starts=FLEES, keeper=KEEPER,
                lines=says((0.3, "19"), (8.0, "71")),
                wards=[(1, c.group("7-第一个BOSS伴生魔眼1") + c.group("6-boss逃离后刷怪", DREG, DREG, DREG) + c.group("6-第二波怪物左", DREG, DREG), None),
                       (AGAIN, c.group("7-BOSS伴生魔眼1") + c.group("7-BOSS伴生魔眼2") + c.group("7-BOSS伴生魔眼3"), "camp_ch01_M3_18")],
                cries=[(NEARLY, "camp_ch01_M3_26")], tunes={"camp_ch01_M3_18": music(11), "camp_ch01_M3_26": music(12)},
                help=[(0.5, c.group("7-第一波远程1", DREG, DREG, VANDAL)),
                                                           (0.2, c.group("7-第二波wrech", WRETCH, WRETCH))]),
        {"movie": "iec_m3_outro001_new", "scenes": [(0, WOUNDED, 0)]}, {"movie": "iec_m3_outro002_new"}]
    return first + second + third

