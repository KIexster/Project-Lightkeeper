"""The story pages of new characters (server/roster_story.py, docs/new-characters.md): small made-up tables, no game needed.

python -I tools/test_roster_story.py"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_roster  # noqa: E402  (first: it says where the save and the characters are)
import characters  # noqa: E402
import combat  # noqa: E402
import diaries  # noqa: E402
import gate  # noqa: E402
import hotfix  # noqa: E402
import osiris  # noqa: E402
import rewards  # noqa: E402
import roster  # noqa: E402
import roster_pictures  # noqa: E402
import roster_story  # noqa: E402
from unittest import mock  # noqa: E402

GOOD = {**test_roster.GOOD, "relic": "Flower"}
DIARY = """# Diary

## Contents

1. [One](#one)

## One

**Unlock Condition:** Something.

A **thick** and a *thin* word, 2 * 3 * 4.

> A poem,
> two lines.

### 00:00

- **Note:** yes

---

## Two

End.
"""
EN = {"title": "The Doctor", "introduction": "Who he is.", "files": [{"title": "File 1", "text": "Name"}], "relicText": "A flower.",
      "relicFiles": [{"title": "Gift", "text": "From her."}], "goals": ["Do this.", "Do that."]}
ES = {**EN, "title": "El doctor", "goals": ["Haz esto.", "Haz eso."], "words": {"Exile": "Exilio", "Light Crystal: Exile": "Cristal de Exilio", "Vex": "no"}}
PROFILE = {"ghost": 111, "goals": [{"kills": 3, "race": "Vex"}, {"diary": 1}], "languages": {"es_la": ES, "en": EN}}
PAGES = {
    "RoleStoryCtrlData": {"h102": {"roleId": "h102", "diary": [10201], "story": [1021], "process": [5], "diaryRoleIcon": "face", "dialogueRoleBgIcon": "place", "ghostCfg": [102]}},
    "TargetListenData": {"91020": {"id": 91020, "listenEvent": "SuperAbility", "handleType": "addOne", "targetValue": 1, "condition": {}},
                         "91032": {"id": 91032, "listenEvent": "RoleProficiencyLevelChange", "handleType": "maxCover", "targetValue": 5, "judgeType": ">="}},
    "RoleReliquaryCfgData": {"104": {"id": 104, "name": "1", "introduction": "2", "story": [1044]}}}


class StoryTests(unittest.TestCase):
    def setUp(self):
        test_roster.RosterTests.setUp(self)
        for name, table in PAGES.items():
            with open(os.path.join(gate.TABLES, name + ".json"), "w", encoding="utf-8") as file:
                json.dump(table, file)

    folder = test_roster.RosterTests.folder

    def characters(self, *said, folders=None, profile=None, **files):
        test_roster.RosterTests.characters(self, *said, folders=folders)
        for name, text in files.items() if said else ():
            with open(os.path.join(roster.FOLDER, said[0]["id"], f"diary-{name}.md"), "w", encoding="utf-8") as file:
                file.write(text)
        if profile is not None:
            with open(os.path.join(roster.FOLDER, said[0]["id"], "profile.json"), "w", encoding="utf-8") as file:
                file.write(profile if isinstance(profile, str) else json.dumps(profile))
        for cached in (roster.stories, diaries.pages, diaries.events):
            cached.cache_clear()
            self.addCleanup(cached.cache_clear)

    def test_markdown(self):
        (one, text), (two, end) = roster_story.diary(DIARY.replace("\n", "\r\n"))
        self.assertEqual((one, two, end), ("One", "Two", "End."))
        self.assertEqual(text, "A #boldthick#bend and a thin word, 2 * 3 * 4.\n\nA poem,\ntwo lines.\n\n#bold00:00#bend\n\n- #boldNote:#bend yes")

    def test_rows(self):
        self.characters(GOOD, profile=PROFILE, en=DIARY, es_la=DIARY.replace("End.", "Fin."))
        new = roster.for_client(gate.TABLES)
        (like, key, page), = new["RoleStoryCtrlData"]
        self.assertEqual((like, key, page["name"], page["story"], page["diary"], page["process"], page["ghostCfg"], page["reliquaryID"]),
                         ("h102", "h901", "Exile", [901001], [90101, 90102], [], [111], 901))
        self.assertEqual([(like, key) for like, key, _ in new["RoleStoryCfgData"]], [(1031, 901001), (1034, 901101)])
        self.assertEqual([(key, row["target"]) for _, key, row in new["RoleDiaryData"]], [(90101, 9010001), (90102, 9010002)])
        self.assertEqual(new["TargetListenData"][0][2]["condition"], {"playedRole": "h901", "monsterType": "Vex"})
        (_, n, relic), = new["RoleReliquaryCfgData"]
        self.assertEqual((n, relic["name"], relic["story"]), (901, "Flower", [901101]))
        said = roster.story_texts(new)
        self.assertEqual({*said}, {*osiris.LANGUAGES.values()})
        english, spanish, japanese = (said[osiris.LANGUAGES[name]] for name in ("en", "es_la", "ja"))
        self.assertEqual((english["h901.diary.2.text"], spanish["h901.diary.2.text"], japanese["h901.diary.2.text"]), ("End.", "Fin.", "End."))
        self.assertEqual((spanish["Exile"], "Vex" in spanish, "Exile" in english), ("Exilio", False, False))  # only what is his
        self.assertEqual(spanish["Light Crystal: Exile"], "Cristal de Exilio")
        self.assertLessEqual({*roster.item_texts("Exile")}, {row.get(field) for _, _, row in new["ItemData"] for field in ("name", "desc")})
        used = {value for rows in (new[name] for name in (*roster_story.TABLES, "RoleReliquaryCfgData")) for _, _, row in rows
                for value in row.values() if isinstance(value, str) and value.startswith("h901.")}
        self.assertEqual(used, {*english})  # no name without a text, and no text that nothing shows
        self.assertEqual(gate.game_table("TargetListenData")["91020"], PAGES["TargetListenData"]["91020"])  # the game's own stay

    def test_pictures(self):
        """His own on his pages; each that is left out stays that of the face."""
        self.characters(GOOD, profile=PROFILE, en=DIARY)
        with mock.patch.object(roster_pictures, "FREE", test_roster.FREE):
            test_roster.RosterTests.pictured(self, "h901", story="free_c")
            (_, _, page), = roster.for_client(gate.TABLES)["RoleStoryCtrlData"]
        self.assertEqual(page["diaryRoleIcon"], "free_c")
        self.assertFalse({"diaryRoleSign", "profileWeaponIcon", "profileRoleIcon"} & page.keys())
        self.assertEqual({*roster_pictures.STORY, *roster_pictures.SKILLS}, {kind for kind, (fields, _) in roster_pictures.KINDS.items() if not fields})

    def test_behind_him(self):
        """The sign of his own element and the places of another character, and his own pictures on the pages of his files."""
        pages = {"h301": {"roleBg": "a", "diaryRoleBg": "b", "diaryRoleIcon": "she", "profileWeaponBg": "c"}}
        self.assertEqual(roster_story.grounds(pages, "h301", 3), {"roleBg": "a", "diaryRoleBg": "b", "profileWeaponBg": "img_story_weapon_quality03"})
        self.assertEqual(roster_story.grounds(pages, None, None), {})
        made = roster_story.rows("h901", GOOD, {"languages": {"en": {"files": [], "relicFiles": [], "diary": []}}, "ghost": None}, "h102", 104,
                                 {"profileWeaponBg": "c", "profileWeaponIcon": "turned", "page.picture": "lying"})
        self.assertEqual([(row["icon"], row["iconBg"]) for _, _, row in made["RoleReliquaryCfgData"]], [("lying", "c")])  # the page of the relic reads this one
        self.characters(GOOD, profile={**PROFILE, "places": "h102"}, en=DIARY)
        with mock.patch.object(roster_pictures, "FREE", test_roster.FREE):
            test_roster.RosterTests.pictured(self, "h901", page="free_c")
            new = roster.for_client(gate.TABLES)
        self.assertEqual([row.get("icon") for _, _, row in new["RoleStoryCfgData"]], ["free_c", None])  # that of the relic stays the game's
        self.assertEqual({(row["icon"], row["icon1"]) for _, _, row in new["RoleDiaryData"]}, {("place", "place")})
        self.assertFalse([field for _, _, row in new["RoleStoryCtrlData"] for field in row if field.startswith("page.")])

    def test_pieces(self):
        known = {str(i): "x" * 3000 for i in range(5)}
        parts = [*roster_story.pieces(known)]
        self.assertEqual([len(part) for part in parts], [2, 2, 1])
        self.assertEqual({key: value for part in parts for key, value in part.items()}, known)
        self.assertEqual([*roster_story.pieces({"a": "x" * 9000})], [{"a": "x" * 9000}])

    def test_without(self):
        """No profile, or a wrong one: he is there, without pages."""
        wrong = ("{", "[]", {**PROFILE, "more": 1}, {**PROFILE, "languages": {"es_la": ES}}, {**PROFILE, "languages": {"en": EN, "fr": EN}}, {**PROFILE, "ghost": "1"},
                 {**PROFILE, "goals": [{"kills": 3}]}, {**PROFILE, "goals": [{"kills": 0}, {"diary": 1}]}, {**PROFILE, "goals": [{"kills": 1, "diary": 1}, {"diary": 1}]},
                 {**PROFILE, "goals": [{"kills": 1, "place": 3}, {"diary": 1}]}, {**PROFILE, "goals": [{"with": "Helhest"}, {"diary": 1}]},
                 {**PROFILE, "languages": {"en": {**EN, "title": ""}}}, {**PROFILE, "languages": {"en": EN, "es_la": {**ES, "files": []}}},
                 {**PROFILE, "languages": {"en": {**EN, "goals": ["one"]}}})
        for profile in (None, *wrong):
            self.said.clear()
            self.characters(GOOD, profile=profile, en=DIARY)
            new = roster.for_client(gate.TABLES)
            self.assertEqual((new["RoleStoryCtrlData"], len(new["RoleData"]), new["RoleReliquaryCfgData"]), ([], 1, [(104, 901, {"id": 901})]), profile)
            self.assertEqual(roster.story_texts(new), {})
            self.assertEqual(len(self.said), profile is not None, self.said)

    def book(self, *goals, **avatar):
        said = {**EN, "goals": ["x"] * len(goals)}
        text = "".join(f"## {i}\n\nText.\n\n" for i in range(len(goals)))
        self.characters(GOOD, profile={"goals": [*goals], "languages": {"en": said}}, en=text)
        session = mock.Mock(avatar_id=b"P", avatar={"roles": {}, **avatar})
        session.characters.role, session.handbook.told = "h901", {}
        session.crew.others.return_value = []
        session.relics.levels, session.relics.relic_power = {"h901": {}}, lambda role: 11000
        his = session.handbook.diaries = diaries.Diaries(session)
        his.props()
        return session, his

    def test_goals(self):
        goals = ({"proficiency": 5}, {"relicPower": 11000}, {"activity": 20}, {"shell": 1}, {"commissions": 2, "place": 1003}, {"kills": 2, "race": "Vex"}, {"corrupted": 45},
                 {"diary": 9}, {"chests": 2}, {"with": "h309"})
        session, his = self.book(*goals)
        open_ = lambda: sorted(entry - 90100 for entry in his.records)
        self.assertEqual(open_(), [2])
        session.avatar["roles"]["h901"] = {"proficiencyLevel": 5}
        his.check()
        self.assertEqual(open_(), [1, 2])
        his.happened("GamePlaySucceed", 1, {"roleId": "h102", "gamePlayType": 20})
        self.assertEqual(open_(), [1, 2])
        his.happened("GamePlaySucceed", 1, {"roleId": "h901", "gamePlayType": 20})
        his.happened("SwitchDress", 1, {"roleID": "h901", "dressSlot": "ghost"})
        for place in (1002, 1003, 1003):
            his.happened("DailyTaskComplete", 1, {"roleID": "h901", "destID": place})
        self.assertEqual(open_(), [1, 2, 3, 4, 5])
        session.characters.role = "h102"  # what another character does is not his
        for _ in range(3):
            his.happened("KillMonster", 1, {"monsterType": "Vex"})
            his.happened("RosterChest", 1, {})
            his.happened("RosterCorrupted", 40, {})
        self.assertEqual(open_(), [1, 2, 3, 4, 5])
        session.characters.role = "h901"
        for kind in ("Cabal", "Vex", "Vex"):
            his.happened("KillMonster", 1, {"monsterType": kind})
        for seconds in (15, 15, 14):
            his.happened("RosterCorrupted", seconds, {})
        self.assertEqual((open_(), his.listening[roster_story.target("h901", 6)]), ([1, 2, 3, 4, 5, 6], 44))
        his.happened("RosterCorrupted", 1, {})
        chests = rewards.Rewards.__new__(rewards.Rewards)
        chests.session = session
        for wait in (-1, 600, 600):  # a butterfly, and two chests
            chests.open_box({"removePickedAvatarTime": wait})
        self.assertEqual(open_(), [1, 2, 3, 4, 5, 6, 7, 9])
        helper = mock.Mock()
        helper.characters.role = "h309"
        session.crew.others.return_value = [helper]
        his.happened("GamePlaySucceed", 1, {"roleId": "h901", "gamePlayType": 5})
        self.assertEqual(open_(), [*range(1, 11)])  # and with the other nine the last one

    def test_old_targets(self):
        """Those of the game keep their numbers."""
        self.characters(GOOD)
        self.assertEqual(diaries.pages(), {91020: ("h102", 10201, PAGES["TargetListenData"]["91020"])})

    def test_client(self):
        """All of it goes into what the client gets, in parts."""
        self.characters(GOOD, profile=PROFILE, en=DIARY)
        new, seen = roster.for_client(gate.TABLES), []
        with mock.patch.object(hotfix, "texts", lambda said: seen.append(said) or []), mock.patch.object(hotfix, "preparing", lambda: False), \
                mock.patch.object(hotfix, "opnames", lambda: {"opnames": {}, "caches": {}}), mock.patch.object(hotfix, "function", lambda *a, **k: b""):
            hotfix.rows(new)
        self.assertEqual({number for one in seen for number in one}, {*osiris.LANGUAGES.values()})


if __name__ == "__main__":
    unittest.main()
