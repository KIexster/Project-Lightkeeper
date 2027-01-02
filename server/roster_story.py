"""The story pages of a new character (roster.py, docs/new-characters.md): his profile, the story of his relic and his diary, in the languages of the game.

In the folder of the character, all of it the player's own:
- profile.json: {"ghost": a row of RoleGhostCfgData, "goals": [what opens each entry of the diary], "languages": {"en": {"title", "introduction",
  "files": [{"title", "text"}], "relicText", "relicFiles": [...], "goals": [how the page says what opens it], "words": {a text of character.json: how it is there}}}}
- diary-en.md, diary-ja.md and so on: an entry for each "## heading". English has to be there; another language can be left out, and then shows that.

The client's pages are only data (CharacterStoryTools reads RoleStoryCtrlData by character), so rows of our own are enough. Each text is a name of its own in
the rows, "h111.diary.1.text", and hotfix.texts says what it is in each language."""
import json
import os
import re

import osiris

LONGEST, ENTRIES, FILES = 6000, 10, 6  # letters; the game's longest entry has 4138, no character of it has more than 10 entries
# The rows of the game that ours are like: a profile without a quest that opens it, an entry without a button that leads somewhere, a goal that is a number to reach
PLACES = "roleBg", "profileRoleBg", "diaryRoleBg", "dialogueRoleBgIcon"  # of RoleStoryCtrlData: pictures of places
FILE_LIKE, RELIC_FILE_LIKE, ENTRY_LIKE, GOAL_LIKE = 1031, 1034, 10210, 91032
TABLES = "RoleStoryCtrlData", "RoleStoryCfgData", "RoleDiaryData", "TargetListenData"
# goal -> (its event, its condition, how it is counted). corrupted, chests: OURS, the game has no event for them (Roam.clear, Rewards.open_box and exploration.use)
GOALS = {
    "proficiency": ("RoleProficiencyLevelChange", lambda role, said: {"roleID": role}, "maxCover"),
    "relicPower": ("ScoreRoleNum", lambda role, said: {"roleId": role, "scoreType": "reliquaryScore"}, "maxCover"),
    "activity": ("GamePlaySucceed", lambda role, said: {"roleId": role, "gamePlayType": said["activity"]}, "addOne"),
    "with": ("GamePlaySucceed", lambda role, said: {"roleId": role, "teamTargetRole": said["with"]}, "addOne"),
    "shell": ("SwitchDress", lambda role, said: {"roleID": role, "dressSlot": "ghost"}, "addOne"),
    "commissions": ("DailyTaskComplete", lambda role, said: {"roleID": role, **({"destID": said["place"]} if "place" in said else {})}, "addOne"),
    "kills": ("KillMonster", lambda role, said: {"playedRole": role, **({"monsterType": said["race"]} if "race" in said else {})}, "addOne"),
    "corrupted": ("RosterCorrupted", lambda role, said: {"playedRole": role}, "addVar"),
    "chests": ("RosterChest", lambda role, said: {"playedRole": role}, "addOne"),
    "diary": ("RoleDiaryUnlock", lambda role, said: {"roleID": role}, "maxCover")}
MORE = {"commissions": {"place": int}, "kills": {"race": str}}


def text(value, name, most=LONGEST):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= most:
        raise ValueError(f"{name} has to be a text of 1 to {most} letters")
    return value.strip()


def goal(said):
    """(its row of TargetListenData without the texts, as a function of the character)."""
    kinds = said.keys() & GOALS.keys() if isinstance(said, dict) else set()
    if len(kinds) != 1:
        raise ValueError(f"profile.json: a goal has to have one of {', '.join(GOALS)}")
    kind, = kinds
    for field in said.keys() - kinds:
        if type(said[field]) is not MORE.get(kind, {}).get(field):
            raise ValueError(f"profile.json: {field} is not for a goal of {kind}")
    number = said[kind]
    if kind == "with":
        if not isinstance(number, str) or not re.fullmatch(r"h\d\d\d", number):
            raise ValueError("profile.json: with has to be a character, such as h309")
    elif type(number) is not int or not 1 <= number <= 1000000:
        raise ValueError(f"profile.json: {kind} has to be a whole number from 1 to 1000000")
    event, condition, how = GOALS[kind]
    return lambda role: {"listenEvent": event, "condition": condition(role, said), "handleType": how, "judgeType": ">=",
                         "targetValue": 1 if kind in ("activity", "with") else number}


def plain(markdown):
    """Markdown as the client writes it: thick letters for ** and ###, no other signs. Lines of a poem stay lines."""
    lines = []
    for line in markdown.strip().split("\n"):
        line = re.sub(r"^(> ?)+", "", line.strip())
        line = re.sub(r"^#{3,} +(.*)", r"**\1**", line)
        line = re.sub(r"\*\*(.+?)\*\*", r"#bold\1#bend", line)
        lines.append(re.sub(r"(?<![\w*])\*(\S(?:.*?\S)?)\*(?![\w*])", r"\1", line).replace("\\", "").strip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def diary(markdown):
    """[(title, text)]. What opens an entry ("**Unlock Condition:** ...") is in profile.json, a table of contents and lines across the page are left out."""
    found = []
    for part in re.split(r"^## +", markdown.replace("\r\n", "\n"), flags=re.M)[1:]:
        title, _, body = part.partition("\n")
        if title.strip() != "Contents":
            body = re.sub(r"^(\*\*Unlock Conditions?:\*\*.*|-{3,}\s*)$", "", body, flags=re.M)
            found.append((text(title, "the heading of an entry", 80), text(plain(body), f"the entry {title.strip()}")))
    return found


def files(said, name):
    if not isinstance(said, list) or len(said) > FILES or not all(isinstance(one, dict) and one.keys() == {"title", "text"} for one in said):
        raise ValueError(f"profile.json: {name} has to be at most {FILES} times {{title, text}}")
    return [(text(one["title"], f"a title of {name}", 80), text(one["text"], f"a text of {name}")) for one in said]


def read(folder):
    """What the folder says, or None without a profile.json; ValueError says what is wrong."""
    path = os.path.join(folder, "profile.json")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8-sig") as file:
        said = json.load(file)
    if not isinstance(said, dict) or said.keys() - {"ghost", "goals", "languages", "places"} or not isinstance(said.get("languages"), dict):
        raise ValueError("profile.json can only have ghost, goals, languages and places")
    if said["languages"].keys() - osiris.LANGUAGES.keys() or "en" not in said["languages"]:
        raise ValueError(f"profile.json: languages are {', '.join(osiris.LANGUAGES)}, and en has to be there")
    if type(said.get("ghost", 0)) is not int or not isinstance(said.get("goals", []), list) or len(said.get("goals", [])) > ENTRIES:
        raise ValueError(f"profile.json: ghost has to be a number, and there can be {ENTRIES} goals")
    if not isinstance(said.get("places", ""), str):
        raise ValueError("profile.json: places has to be the id of a character of the game")
    made = {"ghost": said.get("ghost"), "places": said.get("places"), "goals": [goal(one) for one in said.get("goals", [])], "languages": {}}
    for language in sorted(said["languages"], key=lambda one: one != "en"):
        one = said["languages"][language]
        if not isinstance(one, dict) or one.keys() - {"title", "introduction", "files", "relicText", "relicFiles", "goals", "words"}:
            raise ValueError(f"profile.json: {language} can only have title, introduction, files, relicText, relicFiles, goals and words")
        entries, path = [], os.path.join(folder, f"diary-{language}.md")
        if os.path.isfile(path):
            with open(path, encoding="utf-8-sig") as file:
                entries = diary(file.read())
        words = one.get("words", {})
        if not isinstance(words, dict):
            raise ValueError(f"profile.json: words of {language} has to be {{text: text}}")
        made["languages"][language] = here = {
            "title": text(one.get("title"), "title", 80), "introduction": text(one.get("introduction"), "introduction", 400),
            "files": files(one.get("files", []), "files"), "relicText": text(one.get("relicText"), "relicText", 400),
            "relicFiles": files(one.get("relicFiles", []), "relicFiles"), "goals": [text(line, "a goal", 300) for line in one.get("goals", [])],
            "diary": entries, "words": {key: text(value, "a word", 2000) for key, value in words.items()}}
        if not entries and language != "en":  # no diary of this language: the whole one is English
            here["diary"], here["goals"] = made["languages"]["en"]["diary"], made["languages"]["en"]["goals"]
        if not len(here["diary"]) == len(here["goals"]) == len(made["goals"]):
            raise ValueError(f"{language}: {len(here['diary'])} entries, {len(here['goals'])} texts and {len(made['goals'])} goals, but it has to be as many of each")
        first = made["languages"]["en"]
        if any(len(here[name]) != len(first[name]) for name in ("files", "relicFiles")):
            raise ValueError(f"profile.json: {language} has another number of files than en")
    return made


def target(role, offset):
    """The number of a goal. The game's own go up to 1000352."""
    return int(role[1:]) * 10000 + offset + 1


def grounds(pages, like, element):
    """What is behind him on his pages, of RoleStoryCtrlData: the places of the character `like`, and behind his relic the sign of his element
    (1 Arc, 2 Solar, 3 Void; the numbers of these three pictures are the same)."""
    row = pages.get(like) or {}
    return {**{name: row[name] for name in PLACES if name in row}, **({"profileWeaponBg": f"img_story_weapon_quality0{element}"} if element in (1, 2, 3) else {})}


def rows(role, said, story, face, host, pictures):
    """As roster.rows. story: what read() gives; face: the row of RoleStoryCtrlData whose pictures he has; host: of whose row his relic is made;
    pictures: those of his own (roster_pictures.story), and what is behind him (grounds)."""
    icons = {kind: pictures[name] for kind in ("file", "relic") if (name := "page." + kind) in pictures}
    lone = pictures.get("page.picture") or pictures.get("profileWeaponIcon")  # his relic on its own page
    pictures = {field: name for field, name in pictures.items() if not field.startswith("page.")}
    n, here = int(role[1:]), story["languages"]["en"]
    made, title = {name: [] for name in (*TABLES, "RoleReliquaryCfgData")}, role + "."
    page = [n * 1000 + i + 1 for i in range(len(here["files"]))]
    relic = [n * 1000 + 101 + i for i in range(len(here["relicFiles"]))]
    for kind, like, numbers in ("file", FILE_LIKE, page), ("relic", RELIC_FILE_LIKE, relic):
        made["RoleStoryCfgData"] += [(like, number, {"id": number, "title": f"{title}{kind}.{i}.title", "content": f"{title}{kind}.{i}.text",
                                                      **({"icon": icons[kind]} if kind in icons else {})})
                                     for i, number in enumerate(numbers, 1)]
    cards = {field: pictures["dialogueRoleBgIcon"] for field in ("icon", "icon1") if "dialogueRoleBgIcon" in pictures}  # the same place as behind the text
    entries = [n * 100 + i + 1 for i in range(len(here["diary"]))]
    for i, number in enumerate(entries):
        made["RoleDiaryData"].append((ENTRY_LIKE, number, {
            "id": number, "title": f"{title}diary.{i + 1}.title", "content": f"{title}diary.{i + 1}.text", "target": target(role, i), **cards}))
        made["TargetListenData"].append((GOAL_LIKE, target(role, i), {
            "id": target(role, i), "desc": f"{title}goal.{i + 1}", "targetName": f"{title}goal.{i + 1}", **story["goals"][i](role)}))
    made["RoleStoryCtrlData"].append((face, role, {
        "roleId": role, "name": said["name"], "title": title + "title", "introduction": title + "introduction", "reliquaryID": n, "story": page, "diary": entries,
        "process": [], **pictures, **({"ghostCfg": [story["ghost"]]} if story["ghost"] else {})}))
    made["RoleReliquaryCfgData"].append((host, n, {"id": n, "name": said["relic"], "introduction": title + "relic", "story": relic,
                                                   **({"icon": lone} if lone else {}), **({"iconBg": pictures["profileWeaponBg"]} if "profileWeaponBg" in pictures else {})}))
    return made


def texts(role, story, ours):
    """{number of the language: {the name of a text: the text}}. ours: what of the character's rows is English, which words can translate."""
    made = {}
    for language, here in story["languages"].items():
        known = {f"{role}.title": here["title"], f"{role}.introduction": here["introduction"], f"{role}.relic": here["relicText"]}
        for kind, name in ("file", "files"), ("relic", "relicFiles"), ("diary", "diary"):
            for i, (title, body) in enumerate(here[name], 1):
                known |= {f"{role}.{kind}.{i}.title": title, f"{role}.{kind}.{i}.text": body}
        known |= {f"{role}.goal.{i}": line for i, line in enumerate(here["goals"], 1)}
        made[osiris.LANGUAGES[language]] = known | {key: value for key, value in here["words"].items() if key in ours}
    for number in set(osiris.LANGUAGES.values()) - made.keys():  # a language that the player has not written: English is better than the names
        made[number] = {key: value for key, value in made[osiris.LANGUAGES["en"]].items() if key.startswith(role + ".")}
    return made


def pieces(known, most=8000):
    """The same in several parts, so that no message to the client is large."""
    part, size = {}, 0
    for key, value in known.items():
        long = len(value.encode())
        if part and size + long > most:
            yield part
            part, size = {}, 0
        part[key], size = value, size + long
    if part:
        yield part
