"""Telesto (aw04s01), an exotic fusion rifle that the game has but never gave out (docs/upgrades.md). OURS, as live never had it.

Its model, sounds, projectile (BulletData 1304), numbers (FixPerkData) and perk are all there, and the two rows that make a weapon out of them
were taken out of the release: that of WeaponData and that of ItemData. The numbers here are those that the game's own files still have of them
(Client/BeforeCullData). The server adds the rows to its tables and to the client's.

Its perk is a skill of the client, as WeaponPassive says (PerkProData): what the rifle fires sticks where it lands and begins the spell BLAST a
moment later, or when an enemy comes near. The client has nothing that starts the skill of a perk; the server gives it to him, as the
passive skills of the characters (inborn.py), while he has the rifle in his hands.

Its catalyst is OURS altogether: all that the game has left of it is one number (ParamReviseData, ctaw04s01_a1). The rows are like those of Jotunn's."""
import collections

import combat
import hotfix
import osiris
import rules

WEAPON, ITEM = "aw04s01", 31004101
PASSIVE = 542  # PerkProData, customParam of aw04s01
BLAST = 356  # the spell of a projectile that goes off
BULLET = 1304  # BulletData
KEY_ID, KEY_SOURCE, KEY_SPELL, KEY_BULLET = 1, 3, 11, 14  # as in prologue.py
RARE = 0.25  # on an open server it comes so much less often than Jotunn. Ours; Klex wants it to be a rare one
LIKE, LIKE_ITEM = "aw05s01", 31004102  # an exotic rifle, and Jotunn, the other exotic fusion rifle

# Its story. OURS: the client has none for it, and that of Destiny 2 belongs to Bungie, so this is another one. The English text is also the name by
# which the client finds the others (hotfix.texts)
STORY = ("Salvage log, outer moons of Saturn. We went to Telesto to look for survivors. There were none, only a violet haze that clung to the hull and "
         "would not let go. On the fourth day it let go. What was left of it is inside this rifle. So shoot, count to one, and never stand next to "
         "anything that it has touched.")
STORIES = {  # by the numbers of osiris.LANGUAGES: those that one can choose in the game
    "es_la": "Registro de rescate, lunas exteriores de Saturno. Fuimos a Telesto en busca de supervivientes. No había ninguno, solo una bruma violeta que "
             "se aferraba al casco y no quería soltarse. Al cuarto día se soltó. Lo que quedó de ella está dentro de este fusil. Así que dispara, cuenta "
             "hasta uno y nunca te quedes al lado de nada que haya tocado.",
    "ja": "回収記録、土星の外縁衛星群。生存者を探してテレストへ向かった。生存者はいなかった。あったのは、船体にまとわりついて離れない紫の靄だけだ。"
          "4日目に、それは離れた。残ったものは、このライフルの中にある。だから撃ったら1つ数えろ。そして、こいつが触れたもののそばには決して立つな。",
    "cn": "打捞日志，土星外围卫星。我们前往土卫十三寻找幸存者。那里没有幸存者，只有一团紫色雾霭，紧紧附着在船体上，不肯松开。第四天，它松开了。"
          "剩下的部分就在这把步枪里。所以，开火，数到一，并且永远不要站在它碰过的东西旁边。",
    "hk": "打撈日誌，土星外圍衛星。我們前往泰勒斯托尋找倖存者。那裡沒有倖存者，只有一團紫色霧靄，緊緊附著在船體上，不肯鬆開。第四天，它鬆開了。"
          "剩下的部分就在這把步槍裡。所以，開火，數到一，並且永遠不要站在它碰過的東西旁邊。"}

# The catalyst. The three nodes of its first group: what they do is in Bonds and in chain, the numbers are those of descParam
CATALYST, CHIP, RECIPE = "ctaw04s01", 4501043, 3033  # the perk, the item, and how it is made (Synthesis)
AGAIN, FURTHER = CATALYST + "_01", CATALYST + "_02"
LIKE_CHIP, LIKE_RECIPE, LIKE_NODE = 4501006, 3005, "ctaw04s02"
CHIP_NAME, CHIP_TEXT = "Telesto Catalyst", "Exotic weapon catalyst for Telesto. Used in Exotic Refinement."
GRIP = "Full Grip"
GRIPS = ("When all projectiles of a volley stick to the same target, the shot returns to the magazine and the last explosion deals 50% more damage.",
         "Targets defeated with this weapon explode, dealing the damage of one projectile within 5 meters.",
         "The explosions of defeated targets reach 7 meters and deal 50% more damage. Whoever they defeat explodes as well.")
WORDS = {  # what the client shows for them, as STORIES
    "es_la": {CHIP_NAME: "Catalizador Telesto", CHIP_TEXT: "Catalizador de arma excepcional para Telesto. Se usa en el refinamiento excepcional.", GRIP: "Agarre total",
              GRIPS[0]: "Cuando todos los proyectiles de una descarga se adhieren al mismo objetivo, el disparo vuelve al cargador y la última explosión inflige un "
                        "50% más de daño.",
              GRIPS[1]: "Los objetivos derrotados con esta arma explotan e infligen el daño de un proyectil en un radio de 5 metros.",
              GRIPS[2]: "Las explosiones de los objetivos derrotados alcanzan 7 metros e infligen un 50% más de daño. Quienes caen por ellas también explotan."},
    "ja": {CHIP_NAME: "テレストの媒体", CHIP_TEXT: "テレスト用のエキゾチック武器媒体材料。エキゾチック精錬に使用する。", GRIP: "完全付着",
           GRIPS[0]: "一度の射撃の弾がすべて同じ標的に付着すると、消費した弾がマガジンに戻り、最後の爆発のダメージが50%増加する。",
           GRIPS[1]: "この武器で倒した標的が爆発し、半径5メートル以内に弾1発分のダメージを与える。",
           GRIPS[2]: "倒した標的の爆発の範囲が7メートルになり、ダメージが50%増加する。その爆発で倒された敵も爆発する。"},
    "cn": {CHIP_NAME: "土卫十三催化", CHIP_TEXT: "异域武器催化材料（土卫十三），用于异域精制。", GRIP: "牢牢附着",
           GRIPS[0]: "一次射击的所有弹头附着在同一目标上时，消耗的弹药返还弹匣，且最后一次爆炸伤害提升50%。",
           GRIPS[1]: "被此武器击杀的目标会爆炸，对5米内的敌人造成相当于一枚弹头的伤害。",
           GRIPS[2]: "被击杀目标的爆炸范围扩大至7米，伤害提升50%。被该爆炸击杀的敌人也会爆炸。"},
    "hk": {CHIP_NAME: "泰勒斯托催化劑", CHIP_TEXT: "異域武器催化劑（泰勒斯托），用於異域精製。", GRIP: "牢牢附著",
           GRIPS[0]: "一次射擊的所有彈頭附著在同一目標上時，消耗的彈藥返還彈匣，且最後一次爆炸傷害提升50%。",
           GRIPS[1]: "被此武器擊殺的目標會爆炸，對5公尺內的敵人造成相當於一枚彈頭的傷害。",
           GRIPS[2]: "被擊殺目標的爆炸範圍擴大至7公尺，傷害提升50%。被該爆炸擊殺的敵人也會爆炸。"}}
# The other three groups: of Jotunn's bonuses those that this rifle has a use for. Its projectiles do next to nothing before they go off, so instead
# of the damage of a direct hit it has that of an explosion, and nothing for the size of the magazine, which no weapon has yet (docs/upgrades.md)
HANDLING, STABILITY, RANGE, EXPLOSION, CHARGE = (f"{LIKE_NODE}_{entry}" for entry in ("a1_1", "a3_1", "a2_1", "a3_2", "a4_1"))
NODES = [[HANDLING, STABILITY], [RANGE, EXPLOSION], [STABILITY, EXPLOSION], [CHARGE, RANGE], [HANDLING, EXPLOSION], [RANGE, STABILITY],
         [STABILITY, CHARGE, EXPLOSION]]


def node(suffix, text, numbers, **more):
    """A row of PerkItemData for one of the first group. Its picture is that of the rifle's own perk: the game has none for the catalyst."""
    return LIKE_NODE + suffix, CATALYST + suffix, {"perkID": CATALYST + suffix, "icon": f"{WEAPON}_intrinsic", "perkDesc": text, "perkBaseDesc": text,
                                                  "descParam": numbers, "perkProperty": [], **more}


# ItemData: the official row has a number for its description that leads to no text. This one is that of its perk
THING = {"itemID": ITEM, "name": "303575067", "desc": "378255701", "descLore": STORY, "icon": "aw04s01_gear"}
# Not official: isPublish (it was False) and where the client says that it comes from: the two activities that have it here
SHOWN = {**THING, "isPublish": True, "showInArchive": 0, "bitSetIndex": 109,
         "accessData2": [{"access": "ActivityPanel_PVE_GH"}, {"access": "ActivityPanel_PVE_GP"}]}
# What is not the same as in the row of LIKE
GUN = {"weaponID": WEAPON, "featurePerk": CATALYST, "itemID": ITEM, "name": "土卫十三", "icon": WEAPON, "graphID": WEAPON, "fixPerkPropID": WEAPON, "gunType": 4, "gunQualityType": 46,
       "elementType": 3, "energyType": 1, "ammoType": 1, "bulletID": BULLET, "AccPerk": [["1046004", "1"]], "targetLockID": "1301",
       "advDamage": 85.0, "addonHitRange": 32.0, "stabilityCoe": 81.0, "addonOperationalCoe": 66.0, "addonReloadTime": 82.0,
       "recoilDirectionRate": 66.0, "scopeCloseDelay": 0.6, "distanceMuzzlePointCorrect": 5.0, "crosshairType": "Guntype_4_hip",
       "aimCrosshairType": "aw04s01_ads", "aggregateAudio": [718, 719, 720, 721]}
KIND = {"desc": ["Glossary.CommonTerms.Sandbox.attribute_031"]}  # the text over it, as for Jotunn; the others of its row have no numbers here
CHIP_BIT = 1471  # free in ItemData
# The picture of the item. The game has none for it: the loader puts ours (loader/assets/telesto_icon.png) in the place of one that nothing
# in the game shows (loader/src/portrait.c)
ICON_PLACE = "icon_estriction_gift01"
# table -> [(the row it is like, its own key, what is different)]. The items first: the client only counts a weapon whose item is published
ROWS = {
    "ItemData": [(LIKE_ITEM, ITEM, SHOWN),
                 (LIKE_CHIP, CHIP, {"itemID": CHIP, "name": CHIP_NAME, "desc": CHIP_TEXT, "icon": ICON_PLACE, "bitSetIndex": CHIP_BIT,
                                    "accessData2": [{"access": "Synthsis_Quick"}]})],  # the chest that Jotunn's names does not have this one
    "WeaponItemData": [(LIKE_ITEM, ITEM, THING)],  # the client has the texts of the weapons a second time; the server does not need them
    "WeaponExoticResonanceData": [("aw04s02", WEAPON, {"id": WEAPON})],
    "WeaponData": [(LIKE, WEAPON, GUN)],
    "PerkItemData": [node("", GRIPS[0], {"num_0": "1", "num_1": "50%"}, perkName=GRIP, TEXT_TOKEN=KIND, ALL_TEXT_TOKEN=KIND),
                     node("_01", GRIPS[1], {"num_0": "5", "num_1": "100%"}), node("_02", GRIPS[2], {"num_0": "7", "num_1": "150%"}),
                     *((f"{LIKE_NODE}_a{n}", f"{CATALYST}_a{n}", {"perkID": f"{CATALYST}_a{n}", "icon": f"{WEAPON}_intrinsic", "perkProperty": entries})
                       for n, entries in enumerate(NODES, 1))],
    "WeaponCatalystData": [("aw04s02", WEAPON, {
        "id": WEAPON, "itemID": CHIP, "perks1": [CATALYST, AGAIN, FURTHER], "perks2": [f"{CATALYST}_a{n}" for n in (1, 2)],
        "perks3": [f"{CATALYST}_a{n}" for n in (3, 4)], "perks4": [f"{CATALYST}_a{n}" for n in (5, 6, 7)]})],
    "ItemComposeData": [(LIKE_RECIPE, RECIPE, {"composeID": RECIPE, "composeItemID": CHIP})]}


def on():
    """Only if the client can be told about it: it must not get a weapon that it does not know."""
    return hotfix.opnames() is not None and not hotfix.preparing()


def add(name, table):
    """The table as it is with this, for the server (gate.game_table)."""
    if name == "RewardDrop" and on():  # OURS: it comes out of the same engrams as Jotunn, as often
        return {key: with_it(picks) for key, picks in table.items()}
    new = {str(key): {**table[str(like)], **row} for like, key, row in ROWS.get(name, ()) if str(like) in table}
    return {**table, **new} if new and on() else table


def with_it(picks):
    found = next((pick for pick in picks.values() if pick.get("itemID") == LIKE_ITEM), None)
    return {**picks, str(max(map(int, picks)) + 1): {**found, "itemID": ITEM, "weight": found.get("weight", 1) * (RARE if rules.ONLINE else 1)}} if found else picks


def choices(picks):
    """Where a player says himself what he gets. His client does not show him Telesto there; on an open server a changed one does not get it either."""
    return {key: pick for key, pick in picks.items() if not (rules.ONLINE and pick.get("itemID") == ITEM)}


def peaceful(session, number):
    """On an open server it does nothing to other players until its numbers are balanced (Klex). Enemies do not know the difference. number: that of the
    hit. What it has fired is still its own when he has another weapon in his hands by then."""
    return rules.ONLINE and (session.ammo.get(session.slot, (None, ""))[1] == WEAPON or number in session.abilities.blasts or number in session.exotics.bonds.fired)


def for_client():
    """The same for the client."""
    return [*hotfix.rows(ROWS), *hotfix.weapons_again(),
            *hotfix.texts({osiris.LANGUAGES[language]: {STORY: story, **WORDS[language]} for language, story in STORIES.items()})] if on() else []


def passive(weapon):
    """The skill that comes with the weapon in his hands."""
    return (PASSIVE,) if weapon == WEAPON else ()


def size():
    """How many projectiles a volley has."""
    return combat.weapon(WEAPON)[0].get("semiNumber", 1)


class Bonds:
    """What the projectiles of a player's rifle stick to (ctaw04s01)."""
    def __init__(self):
        self.flying, self.fired = {}, {}  # the number of a projectile -> that of its volley: until it lands, until it goes off
        self.stuck = collections.defaultdict(collections.Counter)  # volley -> {enemy: how many}
        self.gone = collections.Counter()  # volley -> how many of it have gone off
        self.whole = {}  # volley -> the enemy who has all of it on him
        self.ends = {}  # the number of the last explosion of a volley -> that of the volley

    def flies(self, data):
        """The client says that a projectile is on its way, or that one goes off. The first ones do that before the last ones have landed."""
        number, source = data.get(KEY_ID), data.get(KEY_SOURCE)
        if number is None:
            return
        if data.get(KEY_BULLET) == BULLET:
            self.flying[number] = self.fired[number] = source
        elif data.get(KEY_SPELL) == BLAST and source in self.fired:
            volley = self.fired.pop(source)
            self.gone[volley] += 1
            if self.gone[volley] == size():
                del self.gone[volley]
                self.ends[number] = volley
        for known in self.flying, self.fired, self.stuck, self.gone, self.whole, self.ends:
            while len(known) > combat.SHOTS:
                del known[next(iter(known))]

    def last(self, monster, number):
        """Whether this explosion is the last one of a volley that he has on him as a whole."""
        return number in self.ends and self.whole.get(self.ends[number]) == monster

    def struck(self, monster, number, blast):
        """A hit of the rifle. Returns whether he has a whole volley on him with this one."""
        volley = None if blast else self.flying.pop(number, None)
        if volley is None:
            return False
        self.stuck[volley][monster] += 1
        if self.stuck[volley][monster] < size():
            return False
        del self.stuck[volley]
        self.whole[volley] = monster
        return True


def chain(session, weapon, place, known, monster):
    """An enemy whom the rifle has killed goes off (ctaw04s01_01), and with the next node also those who die of that."""
    p, others = known.get(FURTHER) or known[AGAIN], session.nine.gifts
    amount = combat.weapon(WEAPON)[1].get("maxExplosiveDamageMonster", 0.0) * combat.better(weapon) * p["num_1"]
    dead = [(place, monster)]
    while dead:
        place, monster = dead.pop(0)
        for other in others.near(place, p["num_0"], monster):
            there = tuple(session.places[other])
            others.hurt(other, amount)
            if FURTHER in known and session.monsters.get(other, 0) <= 0:
                dead.append((there, other))
