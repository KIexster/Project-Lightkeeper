"""Telesto (aw04s01), an exotic fusion rifle that the game has but never gave out (docs/upgrades.md). OURS, as live never had it.

Its model, sounds, projectile (BulletData 1304), numbers (FixPerkData) and perk are all there, and the two rows that make a weapon out of them
were taken out of the release: that of WeaponData and that of ItemData. The numbers here are those that the game's own files still have of them
(Client/BeforeCullData). The server adds the rows to its tables and to the client's.

Its perk is a skill of the client, as WeaponPassive says (PerkProData): what the rifle fires sticks where it lands and begins the spell BLAST a
moment later, or when an enemy comes near. The client has nothing that starts the skill of a perk; the server gives it to him, as the
passive skills of the characters (inborn.py), while he has the rifle in his hands."""
import hotfix
import osiris

WEAPON, ITEM = "aw04s01", 31004101
PASSIVE = 542  # PerkProData, customParam of aw04s01
BLAST = 356  # the spell of a projectile that goes off
LIKE, LIKE_ITEM = "aw05s01", 31004102  # a rifle that has no perk of a catalyst in its row either, and Jotunn, the other exotic fusion rifle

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

# ItemData: the official row has a number for its description that leads to no text. This one is that of its perk
THING = {"itemID": ITEM, "name": "303575067", "desc": "378255701", "descLore": STORY, "icon": "aw04s01_gear"}
# Not official: isPublish (it was False) and where the client says that it comes from: the two activities that have it here
SHOWN = {**THING, "isPublish": True, "showInArchive": 0, "bitSetIndex": 109,
         "accessData2": [{"access": "ActivityPanel_PVE_GH"}, {"access": "ActivityPanel_PVE_GP"}]}
# What is not the same as in the row of LIKE. The official one has the perk of a catalyst, too (ctaw04s01_a1), but that perk is not in the game
GUN = {"weaponID": WEAPON, "itemID": ITEM, "name": "土卫十三", "icon": WEAPON, "graphID": WEAPON, "fixPerkPropID": WEAPON, "gunType": 4, "gunQualityType": 46,
       "elementType": 3, "energyType": 1, "ammoType": 1, "bulletID": 1304, "AccPerk": [["1046004", "1"]], "targetLockID": "1301",
       "advDamage": 85.0, "addonHitRange": 32.0, "stabilityCoe": 81.0, "addonOperationalCoe": 66.0, "addonReloadTime": 82.0,
       "recoilDirectionRate": 66.0, "scopeCloseDelay": 0.6, "distanceMuzzlePointCorrect": 5.0, "crosshairType": "Guntype_4_hip",
       "aimCrosshairType": "aw04s01_ads", "aggregateAudio": [718, 719, 720, 721]}
# table -> [(the row it is like, its own key, what is different)]. The items first: the client only counts a weapon whose item is published
ROWS = {
    "ItemData": [(LIKE_ITEM, ITEM, SHOWN)],
    "WeaponItemData": [(LIKE_ITEM, ITEM, THING)],  # the client has the texts of the weapons a second time; the server does not need them
    "WeaponExoticResonanceData": [("aw04s02", WEAPON, {"id": WEAPON})],
    "WeaponData": [(LIKE, WEAPON, GUN)]}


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
    return {**picks, str(max(map(int, picks)) + 1): {**found, "itemID": ITEM}} if found else picks


def for_client():
    """The same for the client."""
    return [*hotfix.rows(ROWS), *hotfix.weapons_again(),
            *hotfix.texts({osiris.LANGUAGES[language]: {STORY: story} for language, story in STORIES.items()})] if on() else []


def passive(weapon):
    """The skill that comes with the weapon in his hands."""
    return (PASSIVE,) if weapon == WEAPON else ()
