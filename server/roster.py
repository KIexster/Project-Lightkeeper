"""New characters next to those of the game, each from a folder of the player's own (docs/new-characters.md): runtime/characters/h901 and so on.

A folder has character.json, which says who it is, and body.osm, which the loader draws (own_body.c). It can be left out: then one sees HOST.
A character is made of parts that do not depend on each other:
- the body, which moves like HOST, because the client has no other one that the loader can draw over;
- the kit: whose abilities, relic, element, weapons and talents it has. The client only knows skills that it has code for, so a kit is
  always that of a character of the game for now (KITS). What the server does in a fight goes by the kit, too: of() says whose rules hold;
- the face: whose pictures the menus show;
- what is its own: name, texts, level, weapons, talents, and the items that belong to it.

As with Osiris both sides need the same rows: the server gets them with its tables (add), the client through hotfix.rows. Nothing of the game's own
is changed: every row has a key that the game does not use."""
import functools
import json
import os
import re

import knives
import osiris
import roaming
import nourish
import own_talents
import roster_kit
import roster_pictures
import roster_story

FOLDER = os.environ.get("DRGATE_CHARACTERS") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "runtime", "characters")
ROLE = re.compile(r"h9\d\d|h111")  # the game has no characters from 900 on, and never had rows for 111, Antonio (docs/antonio.md)
HOST = osiris.LIKE  # Tan-2
MOST = 8  # as many bodies as the loader has places for (own_body.c)
LONGEST = 2000
# Whose abilities a new character can have. Not Tan-2 (the client's own code for her two stances asks for relic 104), not Estela and Tariq (their
# rules are in modules that ask for the character), and not Osiris (the same, and he is only there with his mod)
KITS = ("h102", "h103", "h105", "h109", "h115", "h202", "h204", "h205", "h206", "h207", "h210", "h211",
        "h301", "h303", "h305", "h308", "h309", "h310", "h312")
# What of RoleData belongs to the kit, and what to the face. All the rest, such as every movement, is that of HOST
FIGHTS = ("Slot1Weapon", "Slot1Weapon2", "Slot2Weapon", "Slot2Weapon2", "primarySlotGunType", "heavySlotGunType", "elementType", "roleType", "combatRange",
          "hp", "shield", "hpAutoRecover", "shieldAutoRecover", "skillLvUpCosts")
LOOKS = ("newRoleIcon", "newRoleIconN", "roleIcon", "gachaImage", "roleBodyImg", "roleCardPortrait", "rolePortrait", "img_card", "driftbottleIcon",
         "energySquadIconNew", "constellationIcon", "roleTaskBagBg", "role_gacha_share_to_chat")
PRICES = re.compile(r"(traitUnlockCost|weaponMasteryUpCost)\d")  # names of rows in CostData: materials of the kit's element
# Ascend for the kits that have none, the legendary ones: that of Osiris. OURS; the numbers are Jaren's
ASCEND, ASCENDED = 1000, 6.0  # its skill is 1000 times the number of the character and 7, as his is 113007; seconds
ASCEND_LIKE, ASCEND_NUMBERS = 2524, "303_prime_1"  # the rows of the game that it is like
ASCEND_TEXTS = ("For 6 seconds after one of your two abilities you deal more damage.",
                "For 6 seconds after you use your first or second ability, all damage you deal is raised by 8%, 10%, 13%, 16% or 20%, more with each step.")
# An ability of the game on another button is a row of its own, whose number is that of the character times COPY and that of the game's. The client looks
# for the code of a skill by its number, so it has to be told whose code this is (hotfix.rows)
COPY = 10000
# An ability that is all ours ("blank") has the button of the kit's, but a number that the game does not have: its client then does nothing by itself (hotfix.blank_skill)
BLANKS = {"first": 9001, "second": 9002, "super": 9003, "blast": 9004, "step": 9005, "bar": 9006}  # blast, step: of a Super with "roam" (roaming.py); bar: of a passive (nourish.py)
# A Super with "shots": he has a gun of his own in his hands, with so many bullets, until they are shot or the time is over (Abilities.enter). The gun is a real one,
# so the client aims and shoots as with any other: rows of our own like those of a hand cannon of the game (GUN_LIKE, a solar one that shoots once for each press),
# and a form (SkillLiteTransformData) like that of another mode in which the player has a special weapon for a while (FORM_LIKE), but with a time as a Super has
GUN_LIKE, FORM_LIKE, FORMS = "aw08b01", 10037, 90000
CAMERAS = "SunshineData/"  # the client's tables of its cameras: where one is, which way it goes from one to the other, and how it goes
FORM_TABLE = "SkillLite/CustomLE/SkillLiteTransformData"  # as the client has it: the server's file has no folders, and its rows are in "Data"
# A Super with "roam" (roaming.py): a form like that of Gwynn's (2), which has empty room for two skills: the blast on the fire button and the
# step on that of the first ability. Both are blank ones, but the step can also be a movement of the game. FireType and buttonEnum of both are those of the
# game's own Supers (256; 2204 of Osiris), whose rows they are like
ROAM_LIKE, BLAST_LIKE, STEP_LIKE, BLAST_PLACE, STEP_PLACE = 2, 256, 2204, (60, 4), (56, 10)
SHOTS, LASTS, HURTS = (1, 30, None), (1, 60, 12), (0, 5000, 1250)  # least, most, and what it is if left out
SELF, CRYSTAL, CONDENSATE = 4300000, 4310000, 4320000  # and the number of the character: what the game has for each of its own


def log(text):
    import gate  # which imports this module
    gate.LOGF(text)


def text(value, name, least=1, most=LONGEST):
    if not isinstance(value, str) or not least <= len(value.strip()) <= most:
        raise ValueError(f"{name} has to be a text of {least} to {most} letters")
    return value.strip()


def games(skill):
    """The number that the game has for this ability, if it is one of ours on another button."""
    return skill % COPY if isinstance(skill, int) and (900 * COPY <= skill < 1000 * COPY or skill // COPY == 111) else skill


def mine(role, skill):
    """The other way: the number that this character has for an ability of the game."""
    if not isinstance(skill, int) or not ROLE.fullmatch(role or ""):
        return skill
    import combat  # which imports this module, by way of gate
    row, own = combat.table("ReliquaryData").get(role[1:], {}), number(role) * COPY + skill
    has = {str(one) for field in roster_kit.BUTTONS for one in (row.get(field) if isinstance(row.get(field), list) else [row.get(field)])}
    return own if str(own) in has and str(skill) not in has else skill


def ability(said, name, like):
    """One of the three abilities, or what is on the button of the blow, if it is not simply that of the kit: {"use": whose, "take": which of that one's, "rules": [...], "cooldown": seconds, "name": ..., "text": ...}. power, plain: docs/new-characters.md.
    The passive has no "use" and "cooldown": it is what he can do besides."""
    can = {"use", "rules", "cooldown", "name", "text", "bare", "power", "plain", *(["take"] if name != "super" else [])} if name != roster_kit.PASSIVE else {"rules", "name", "text", "bar"}
    if name in ("first", "second"):
        can |= {"blank", "jumpSlam", "impactDelay", "icon"}
    if name == "super":
        can |= {"shots", "seconds", "damage", "roam"}
    if name == "first":
        can |= {"release", "pickup", "singleKnife"}
    if not isinstance(said, dict) or said.keys() - can:
        raise ValueError(f"{name} can only have {', '.join(sorted(can))}")
    for flag in ("blank", "jumpSlam"):
        if not isinstance(said.get(flag, False), bool):
            raise ValueError(f"{name}: {flag} has to be true or false")
    slam = said.get("jumpSlam", False)
    blank, delay = slam or said.get("blank", False), said.get("impactDelay", 0.5 if slam else 0.0)
    armed = {}
    if said.keys() & {"shots", "seconds", "damage"}:
        for field, (least, most, usual) in {"shots": SHOTS, "seconds": LASTS, "damage": HURTS}.items():
            value = said.get(field, usual)
            if type(value) not in ((int,) if field == "shots" else (int, float)) or not least <= value <= most:
                raise ValueError(f"{name}: {field} has to be a {'whole ' if field == 'shots' else ''}number from {least} to {most}, and a Super with its own gun needs shots")
            armed[field] = value
        blank = True
    if "roam" in said:
        if armed:
            raise ValueError(f"{name}: a Super has either shots or roam, and the seconds and the damage of roam are in it")
        armed, blank = {"roam": roaming.check(said["roam"], name)}, True
    if blank and said.keys() & {"use", "take"}:
        raise ValueError(f"{name}: a blank ability has nothing of anybody else, so no use and take")
    if "impactDelay" in said and not blank or type(delay) not in (int, float) or not 0 <= delay <= 2:
        raise ValueError(f"{name}: impactDelay is for a blank ability, 0 to 2 seconds")
    if "icon" in said:
        if not blank or not isinstance(said["icon"], str) or not re.fullmatch(r"\w{1,40}", said["icon"]):
            raise ValueError(f"{name}: icon is the name of a picture of the game, for a blank ability")
        armed["icon"] = said["icon"]
    use, seconds, take = said.get("use", like), said.get("cooldown"), said.get("take", name)
    if not isinstance(use, str) or use not in KITS:
        raise ValueError(f"{name}: use has to be one of {', '.join(KITS)}")
    if "take" in said and take not in ("first", "second", "melee"):
        raise ValueError(f"{name}: take has to be first, second or melee")
    if seconds is not None and (isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not 1 <= seconds <= 600):
        raise ValueError(f"{name}: cooldown has to be 1 to 600 seconds")
    leaves = said.get("release")
    if leaves is not None and (type(leaves) not in (int, float) or not 0 <= leaves <= 2):
        raise ValueError(f"{name}: release has to be a number of seconds from 0 to 2")
    single = said.get("singleKnife", False)
    if type(single) is not bool or single and leaves is None:
        raise ValueError(f"{name}: singleKnife must be boolean and needs release")
    lies = said.get("pickup")
    if lies is not None:
        if leaves is None or not isinstance(lies, dict) or lies.keys() - {*knives.PICKUP, "look"} or not isinstance(lies.get("look", ""), str):
            raise ValueError(f"{name}: pickup needs release, and can only have look, {', '.join(knives.PICKUP)}")
        for field, (least, most, usual) in knives.PICKUP.items():
            value = lies.get(field, usual)
            if type(value) not in (int, float) or not least <= value <= most:
                raise ValueError(f"{name}: {field} of pickup has to be a number from {least:g} to {most:g}")
        lies = {"look": lies.get("look"), **{field: float(lies.get(field, usual)) for field, (_, _, usual) in knives.PICKUP.items()}}
        if single:
            lies["share"] = 1.0
    if not isinstance(said.get("bare", False), bool):
        raise ValueError(f"{name}: bare has to be true or false")
    power = said.get("power", 1)
    if isinstance(power, bool) or not isinstance(power, (int, float)) or not 0 <= power <= 3:
        raise ValueError(f"{name}: power has to be a number from 0 to 3")
    if not isinstance(said.get("plain", False), bool):
        raise ValueError(f"{name}: plain has to be true or false")
    moments = roster_kit.WEAPON if name == roster_kit.PASSIVE else roster_kit.WHEN
    if "bar" in said:
        armed["bar"] = nourish.check(said["bar"], name)
    return {"use": use, "take": take, "rules": roster_kit.check(said.get("rules", []), name, moments), "cooldown": seconds, "bare": said.get("bare", False),
            "power": float(power), "plain": said.get("plain", False), "blank": blank, "jumpSlam": slam, "impactDelay": float(delay), "release": leaves, "singleKnife": single, "pickup": lies, **armed,
            "name": text(said["name"], f"{name}: name", most=40) if "name" in said else None,
            "text": text(said["text"], f"{name}: text") if "text" in said else None}


def check(said, folder):
    """What character.json says, complete and in order; ValueError says what is wrong with it."""
    if not isinstance(said, dict):
        raise ValueError("character.json has to be one {...}")
    if unknown := said.keys() - {"id", "name", "description", "relic", "kit", "face", "weapons", "bareBack", "enabled", "talents"}:
        raise ValueError(f"unknown: {', '.join(sorted(unknown))}")
    role = said.get("id")
    if not isinstance(role, str) or not ROLE.fullmatch(role):
        raise ValueError("id has to be h900 to h999, or h111")
    if role != folder:
        raise ValueError(f"id is {role}, but the folder is {folder}")
    kit = said.get("kit")
    if not isinstance(kit, dict) or not isinstance(kit.get("like"), str) or kit["like"] not in KITS:
        raise ValueError(f'kit has to be {{"like": one of {", ".join(KITS)}}}')
    if unknown := kit.keys() - {"like", *roster_kit.PLACES, roster_kit.PASSIVE}:
        raise ValueError(f"unknown in kit: {', '.join(sorted(unknown))}")
    parts = {name: ability(kit[name], name, kit["like"]) for name in (*roster_kit.PLACES, roster_kit.PASSIVE) if name in kit}
    face = said.get("face", kit["like"])
    if not isinstance(face, str) or not re.fullmatch(r"h[1-3]\d\d", face) or face == osiris.ROLE:
        raise ValueError("face has to be a character of the game, such as h102")
    if not isinstance(said.get("enabled", True), bool):
        raise ValueError("enabled has to be true or false")
    guns = said.get("weapons", [])
    if not isinstance(guns, list) or len(guns) not in (0, 2) or not all(isinstance(one, str) and re.fullmatch(r"aw\d\d[a-z]\d\d", one) for one in guns):
        raise ValueError("weapons has to be the two that he begins with, such as [\"aw01c02\", \"aw16c01\"]")
    if type(said.get("bareBack", False)) is not bool:
        raise ValueError("bareBack has to be true or false")
    name = text(said.get("name"), "name", most=40)
    return {"id": role, "name": name, "description": text(said.get("description", name), "description"), "relic": text(said.get("relic", name), "relic", most=40),
            "kit": kit["like"], "parts": parts, "talents": own_talents.check(said.get("talents"), parts), "face": face, "weapons": guns, "bareBack": said.get("bareBack", False), "enabled": said.get("enabled", True)}


def read(path):
    with open(os.path.join(path, "character.json"), encoding="utf-8-sig") as file:
        return check(json.load(file), os.path.basename(os.path.normpath(path)))


@functools.lru_cache(None)
def everybody():
    """{role: what its character.json says}, as it was when the server started. One that is wrong is left out, and the log says why."""
    found = {}
    for name in sorted(os.listdir(FOLDER)) if os.path.isdir(FOLDER) else ():
        path = os.path.join(FOLDER, name)
        if not os.path.isdir(path):
            continue
        try:
            said = read(path)
        except (OSError, ValueError, RecursionError) as error:
            log(f"characters/{name} is left out: {error}")
            continue
        if said["enabled"]:
            if len(found) == MOST:
                log(f"characters/{name} is left out: there can be {MOST}")
                continue
            found[name] = said
    return found


@functools.lru_cache(None)
def stories():
    """{role: his profile and his diary} (roster_story.py). One that is wrong is left out, and the log says why: he himself is there all the same."""
    found = {}
    for role in everybody():
        try:
            if story := roster_story.read(os.path.join(FOLDER, role)):
                found[role] = story
        except (OSError, ValueError, RecursionError) as error:
            log(f"characters/{role}: no story pages: {error}")
    return found


def item_texts(name):
    """The texts of his Light Crystal and his Condensate."""
    return f"Light Crystal: {name}", f"Opens a talent of {name}.", f"Condensate: {name}", f"For Ascend of {name}."


def story_texts(new):
    """{number of the language: {text: how it is there}} of those who are in these rows (hotfix.texts)."""
    made = {}
    for role, story in stories().items():
        if not any(key == role for _, key, _ in new.get("RoleStoryCtrlData", ())):
            continue
        said = everybody()[role]
        ours = {said["name"], said["description"], said["relic"], *(part[name] for part in said["parts"].values() for name in ("name", "text") if part.get(name)),
                *(one[name] for one in said["talents"] for name in ("name", "text")),
                *item_texts(said["name"])}
        for number, known in roster_story.texts(role, story, ours).items():
            made.setdefault(number, {}).update(known)
    return made


@functools.lru_cache(None)
def pictures():
    """{role: {kind: the name that it borrows}} (roster_pictures.py). Two characters cannot have the same: the second one goes without."""
    found, used = {}, set()
    for role in everybody():
        try:
            said = roster_pictures.read(os.path.join(FOLDER, role))
        except (OSError, ValueError, RecursionError) as error:
            log(f"characters/{role}: no pictures of its own: {error}")
            continue
        if used & {*said.values()}:
            log(f"characters/{role}: no pictures of its own: another character has the same places. Make them again with tools/new_character_pictures.py")
            continue
        used |= {*said.values()}
        found[role] = said
    return found


def small_pictures():
    """{name + "_xs": name}: the client wants a small one of each head, and there is none (hotfix.small_pictures)."""
    return {said["head"] + "_xs": said["head"] for said in pictures().values() if "head" in said}


def item_pictures():
    """{item: the picture of its character's head, or for his Light Crystal the one of that} (hotfix.item_pictures). Without one of his own they have those
    of his face, as he does everywhere."""
    kinds = {SELF: ("head",), CRYSTAL: ("crystal", "head"), CONDENSATE: ("head",)}
    return {base + number(role): said[kind] for role, said in pictures().items() for base, wanted in kinds.items()
            for kind in [next((one for one in wanted if one in said), None)] if kind}


def of(role):
    """Whose rules hold for this character in a fight: his own, or those of his kit."""
    return everybody()[role]["kit"] if role in everybody() else role


def body(session):
    """"-super" while one of these is in his Super: the loader shows super.osm then, if he has one (own_body.c)."""
    return "-super" if session.characters.role in everybody() and session.abilities.form and not session.abilities.leaving else ""


def parts(role):
    """{"super": {"use", "rules", "cooldown"}}: the abilities that are not simply those of the kit."""
    return everybody()[role]["parts"] if role in everybody() else {}


def talents(role):
    """The six of his own (own_talents.py), or none: then he has those of his kit."""
    return everybody()[role].get("talents") or [] if role in everybody() else []


def lands(skill):
    """When he is to be back on the ground, in seconds from its use, if this blank ability (BLANKS) begins with a jump."""
    part = parts(f"h{skill // COPY}").get(next(name for name, n in BLANKS.items() if n == games(skill)), {})
    return part["impactDelay"] if part.get("jumpSlam") else None


def roaming_of(skill):
    """What character.json says about a Super with "roam", if this is one of its two blank skills."""
    return parts(f"h{skill // COPY}").get("super", {}).get("roam") if games(skill) in (BLANKS["blast"], BLANKS["step"]) else None


def step_like(roam):
    """The row of the game that the step is like: its own, if it is a movement of the game."""
    return STEP_LIKE if roam["step"] == BLANKS["step"] else roam["step"]


def number(role):
    return int(role[1:])


def ascends(role):
    """Whether this one has our Ascend, because the kit has none."""
    import combat  # which imports this module, by way of gate
    return role in everybody() and f"{number(role)}_prime_1" in combat.table("SkillLiteParamData")


def ascend(n):
    """Its rows: the skill that the page shows, and how much each step brings."""
    skill, (short, detail) = ASCEND * n + 7, ASCEND_TEXTS
    return {
        "SkillLite/SkillInfo": (ASCEND_LIKE, skill, {
            "SkillID": skill, "SkillName": "Ascend", "tipTitle": "Ascend", "tipDesc": short, "detailedDesc": detail, "IconList": ["104n6"], "icon": "104n6",
            "TEXT_TOKEN": {}, "ALL_TEXT_TOKEN": {}, "tipsTitleID": None}),
        "SkillLiteParamData": (ASCEND_NUMBERS, f"{n}_prime_1", {"paramID": f"{n}_prime_1", "skillID": skill})}


def taken(said, relics):
    """What the row of the relic has from others, with the numbers of the game. The Super brings the thing that they have in their hands for it."""
    made = {}
    for name, part in said["parts"].items():
        if name == roster_kit.PASSIVE:
            if "bar" in part:
                made["passiveSkill"] = [str(number(said["id"]) * COPY + BLANKS["bar"])]
            continue
        row, field, whose = relics.get(part["use"][1:], {}), roster_kit.PLACES[name], roster_kit.PLACES[part["take"]]
        if (part["use"], field) != (said["kit"], whose) and row.get(whose):
            made[field] = row[whose]
            if name == "super":
                made |= {thing: row[thing] for thing in ("weaponID", "modelIDList") if row.get(thing)}
    return made


def says(part):
    """What a row of SkillInfo has of the name and text of an ability in character.json."""
    name = {"SkillName": part["name"], "tipTitle": part["name"], "tipsTitleID": None} if part["name"] else {}
    return name | ({"tipDesc": part["text"], "detailedDesc": part["text"], "TEXT_TOKEN": {}, "ALL_TEXT_TOKEN": {}} if part["text"] else {})


def moved(said, relics, skills, drawn={}):
    """(what taken() has, the rows of SkillInfo that it needs): an ability of somebody else that the game has on another button than the kit has
    there gets that button, and a number of its own. Those that take its place now and then stay behind. drawn: his own pictures (pictures())."""
    made, more, n = taken(said, relics), [], number(said["id"])
    for name, part in said["parts"].items():
        field = roster_kit.PLACES.get(name)
        if "bar" in part:
            own = n * COPY + BLANKS["bar"]
            more.append((nourish.LIKE, own, {"SkillID": own, "FireType": nourish.SLOT, "maxEnergy": part["bar"]["most"], "useEnergy": 0, "icon": (icon := drawn.get("bar", part["bar"]["icon"])),
                                             "IconList": [icon], **says(part)}))
        if part.get("blank"):
            usual = relics.get(said["kit"][1:], {}).get(field) or 0
            usual = int((usual if isinstance(usual, list) else [usual])[0])
            if button := skills.get(str(usual)):
                own, icon = n * COPY + BLANKS[name], drawn.get(name, part.get("icon"))
                more.append((usual, own, {"SkillID": own, "FireType": button.get("FireType"), "buttonEnum": button.get("buttonEnum", 0), "bNeedTarget": False,
                                          **({"skillTalentType": button["skillTalentType"]} if button.get("skillTalentType") else {}),
                                          **({"icon": icon, "IconList": [icon]} if icon else {}),
                                          **({"cd": part["cooldown"]} if part["cooldown"] else {}), **says(part)}))
                made[field] = str(own) if name == "super" else [str(own)]
            if roam := part.get("roam"):
                for like, own, (fire, button), its in ((BLAST_LIKE, n * COPY + BLANKS["blast"], BLAST_PLACE, {"cd": 0, "useEnergy": 0, "bNeedTarget": False}),
                                                       (step_like(roam), n * COPY + roam["step"], STEP_PLACE, {"cd": roam["again"], "maxEnergy": 100, "useEnergy": 100})):
                    if str(like) in skills:
                        more.append((like, own, {"SkillID": own, "FireType": fire, "buttonEnum": button, **its}))
            continue
        if field not in roster_kit.BUTTONS or field not in made:
            continue
        theirs, usual = (int((one if isinstance(one, list) else [one])[0]) for one in (made[field], relics.get(said["kit"][1:], {}).get(field) or 0))
        row, button = skills.get(str(theirs)), skills.get(str(usual))
        if not row or not button or row.get("FireType") == button.get("FireType") or theirs >= COPY:
            continue
        own = n * COPY + theirs
        more.append((theirs, own, {"SkillID": own, "FireType": button.get("FireType"), "buttonEnum": button.get("buttonEnum", 0), **says(part)}))
        made[field] = [str(own)]
    return made, more


def gun(n):
    """The weapon of a character with a Super that has "shots"."""
    return f"aw08h{n}"


def armed(said, table, skills, own):
    """The rows for a Super with "shots": the gun, what it shoots, how it looks, and the form that he has with it. own: the character's row of ReliquaryData."""
    part, n = said["parts"]["super"], number(said["id"])
    weapon, form = table("WeaponData").get(GUN_LIKE), table("SkillLiteTransformData").get("Data", {}).get(str(FORM_LIKE))
    numbers = table("FixPerkData").get(str((weapon or {}).get("fixPerkPropID")))
    if not (weapon and form and numbers):
        return {}
    name, first = gun(n), skills.get(str((own.get("activeSkill_1") or [None])[0]), {})
    made = {
        "WeaponData": [(GUN_LIKE, name, {"weaponID": name, "fixPerkPropID": name, "AccPerk": [], "name": part["name"] or said["name"]})],
        "FixPerkData": [(weapon["fixPerkPropID"], name, {
            "index_name": name, "Weapon": {**numbers["Weapon"], "capacity": float(part["shots"]), "capacityCoe": 0.0, "maxBulletNum": 1, "isAuto": False, "semiNumber": 1},
            "Bullet": {**numbers["Bullet"], "maxHitDamageMonster": float(part["damage"])}})],
        # The buttons for another weapon (5), to reload (6), for what others put there (13, 14, 18) and for his first ability are gone meanwhile
        FORM_TABLE: [(FORM_LIKE, FORMS + n, {
            "TransformID": FORMS + n, "TransformType": 1, "skillID": n * COPY + BLANKS["super"], "name": name, "GraphID": weapon["graphID"], "tmpUseWeapon": name,
            "ReplaceSkills": [], "keepEnergy": part["seconds"], "maxEnergy": 200, "disableSlotList": [1, 3, 5, 14, 15, first.get("FireType", 50)],
            "disableActionList": [5, 6, 13, 14, 18, first.get("buttonEnum", 10)]})]}
    if model := table("BaseModel").get(GUN_LIKE):  # with gun.osm the loader draws his own in his hand (own_body.c), and there is none of the game
        here = os.path.isfile(os.path.join(FOLDER, said["id"], "gun.osm"))
        made["BaseModel"] = [(GUN_LIKE, name, {"charID": name, **({"modelFile": [], "shadowModelFile": []} if here else {})})]
    return made


def camera_of(n):
    return f"LIGHTKEEPER_{n}"


def camera(n, metres):
    """The camera of a Super with "roam": farther away from the press until it is over (hotfix.seen_from_behind). That of Gwynn's form (103S1_STAND) gives way
    to the one of every day (TPS_STAND), which the lock to third person asks for. This one is above that and above those of abilities (1 and 2), and below
    those of a death and of a finisher (4 and 5). It is as
    far to the side of him as the one of Gwynn, and a little lower. SkeletonAnimRatio: how much of the swing of his running body (the bone b_utility) it takes
    over (CameraMachine._GetSkeletonAnimRatio); who floats has none."""
    name = camera_of(n)
    return {
        CAMERAS + "CameraLocationData": [("103S1_STAND", name, {
            "ID": name, "Priority": 3, "SpecialConflictRule": {}, "Remark": name, "TPS": {
                "Type": "TpsModePropData", "length": metres, "offset": [-0.6, 1.75, 0.0], "pitchRange": [-1.4, 1.4], "pitchRangeInAngle": [-80.2, 80.2],
                "CorrectTargetDir": True, "EnableFollowDelay": False, "EnableFovFollowDelay": False, "enableHidePlayerRange": False,
                "SkeletonAnimRatio": 0.0}})],
        CAMERAS + "CameraMoverData": [("1113", name, {"ID": name, "Remark": name, "LinearMover": {"CurveType": 13, "MoveTime": 0.5}})],
        # there from wherever it is, and back to those of every day as from that of Gwynn's Super
        CAMERAS + "CameraSwitchData": [("103S1_STAND", name, {"0_AnyLocation": name, "TPS_STAND": name}), ("TPS_STAND", "TPS_STAND", {name: "195"}),
                                       ("FPS_STAND", "FPS_STAND", {name: "1010"})]}


def roams(said, table, skills, own):
    """The row for a Super with "roam": the form that he has in it. own: the character's row of ReliquaryData."""
    part, n = said["parts"]["super"], number(said["id"])
    form = table("SkillLiteTransformData").get("Data", {}).get(str(ROAM_LIKE))
    if not form or not {str(BLAST_LIKE), str(step_like(part["roam"]))} <= skills.keys():
        return {}
    his = [skills.get(str((own.get(field) or [None])[0]), {}) for field in ("activeSkill_1", "activeSkill_2")]
    gone = {one["FireType"] for one in his if "FireType" in one}, {one["buttonEnum"] for one in his if "buttonEnum" in one} - {STEP_PLACE[1]}
    return {**camera(n, part["roam"]["camera"]), FORM_TABLE: [(ROAM_LIKE, FORMS + n, {
        "cameraConfig": dict.fromkeys(("move", "stand"), camera_of(n)),
        "TransformID": FORMS + n, "TransformType": 1, "skillID": n * COPY + BLANKS["super"], "name": part["name"] or said["name"],
        "ReplaceSkills": [n * COPY + BLANKS["blast"], n * COPY + part["roam"]["step"]], "keepEnergy": part["roam"]["seconds"], "maxEnergy": 200,
        "disableSlotList": sorted({*form.get("disableSlotList", ()), *gone[0]}), "disableActionList": sorted({*form.get("disableActionList", ()), *gone[1]})})]}


def armament(guns, weapons):
    """The fields of RoleData for the two weapons that he begins with, if character.json names them."""
    if not guns or not set(guns) <= weapons.keys():
        return {}
    first, second = guns
    return {"Slot1Weapon": first, "Slot1Weapon2": first, "Slot2Weapon": second, "Slot2Weapon2": second,
            "primarySlotGunType": [weapons[first]["gunType"]], "heavySlotGunType": [weapons[second]["gunType"]]}


def rows(table):
    """{table: [(the row it is like, its own key, what is different)]}, as osiris.ROWS. table: gate.game_table, for what the kit and the face have."""
    made = {name: [] for name in NAMES}
    if not everybody():
        return {}
    skills, numbers = table("SkillLite/SkillInfo"), table("SkillLiteParamData")
    roles, relics, fragments = table("RoleData"), table("ReliquaryData"), {data.get("roleId"): int(item) for item, data in table("RoleFragmentData").items()}
    for role, said in everybody().items():
        n, kit, face, host = number(role), roles.get(said["kit"], {}), roles.get(said["face"], {}), roles.get(HOST, {})
        if not (kit and face and host):
            continue  # without the tables there is nobody
        drawn = pictures().get(role, {})
        others, copies = moved(said, relics, skills, drawn)
        own, new = {**relics.get(said["kit"][1:], {}), **others}, {str(key): row for _, key, row in copies}
        buttons = [(new | skills).get(str((own.get(field) or [None])[0]), {}).get("FireType") for field in ("activeSkill_1", "activeSkill_2")]
        if said["parts"] and buttons[0] is not None and buttons[0] == buttons[1]:
            log(f"characters/{role} is left out: these two abilities are on the same button in the game (FireType {buttons[0]})")
            continue
        gifts, tree = own_talents.rows(n, said.get("talents"))
        made["SkillLite/SkillInfo"] += copies + gifts
        if bar := said["parts"].get(roster_kit.PASSIVE, {}).get("bar"):
            made[nourish.TABLE].append(nourish.row(n, {**bar, "icon": drawn.get("bar", bar["icon"])}))
            made[nourish.SIGNS] += nourish.signs(drawn)
        for field, makes in ("shots", armed), ("roam", roams):
            if field in said["parts"].get("super", {}):
                for name, more in makes(said, table, new | skills, own).items():
                    made[name] += more
        fights = {name: kit.get(name) for name in (*FIGHTS, *filter(PRICES.fullmatch, kit)) if kit.get(name) != host.get(name)}
        looks = {name: face.get(name) for name in LOOKS if face.get(name) != host.get(name)} | roster_pictures.looks(pictures().get(role, {}))
        made["RoleData"].append((HOST, role, {
            **fights, **looks, "roleId": role, "reliquary": n, "name": said["name"], "sortName": said["name"],
            "fightMontage": None, "avatarFrameNum": None, "avatarFrameNumEx": None,  # as for Osiris: these are only of HOST
            "roleItem": SELF + n, "constellationItem": CRYSTAL + n, **armament(said["weapons"], table("WeaponData"))}))
        prime = {}
        if not own.get("passivePrimeSkill") and str(ASCEND_LIKE) in skills and ASCEND_NUMBERS in numbers:
            for name, row in ascend(n).items():
                made[name].append(row)
            prime = {"passivePrimeSkill": [str(ASCEND * n + 7)]}
        if said["bareBack"] and (weapon := own.get("weaponID")) in table("WeaponData") and weapon in table("BaseModel"):
            # The same weapon without a model. There has to be one: without it in this row the client makes no player
            thing = f"relic{n}"
            made["WeaponData"].append((weapon, thing, {"weaponID": thing}))
            made["BaseModel"].append((weapon, thing, {"charID": thing, "modelFile": [], "shadowModelFile": [], "idleEffectIDDict": {}}))
            prime |= {"weaponID": thing, "modelIDList": [thing]}
        # The numbers of the skills stay those of the kit, and with them their texts, pictures and effects
        made["ReliquaryData"].append((number(said["kit"]), n, {
            "reliquaryID": n, "name": said["relic"], "getDesc": said["relic"], **others, **tree, **prime}))
        pages = table("RoleStoryCtrlData")
        if role in stories() and (shown := next((one for one in (said["face"], HOST) if one in pages), None)):
            drawn = roster_story.grounds(pages, stories()[role]["places"], kit.get("elementType")) | roster_pictures.story(pictures().get(role, {}))
            for name, more in roster_story.rows(role, said, stories()[role], shown, number(HOST), drawn).items():
                made[name] += more
        else:
            made["RoleReliquaryCfgData"].append((number(HOST), n, {"id": n}))
        fragment = fragments.get(said["face"]) or fragments.get(HOST, 4320006)  # only the mythic ones have it
        made["RoleFragmentData"].append((fragments.get(HOST, 4320006), CONDENSATE + n, {"fragmentId": CONDENSATE + n, "roleId": role}))
        made["ItemData"] += [
            (face["roleItem"], SELF + n, {"itemID": SELF + n, "clsParam": {"roleID": role}, "name": said["name"], "desc": said["description"],
                                          "accessData2": [], "bitSetIndex": 0}),
            (face["constellationItem"], CRYSTAL + n, {"itemID": CRYSTAL + n, "clsParam": {"roleID": role}, "name": item_texts(said["name"])[0],
                                                      "desc": item_texts(said["name"])[1], "accessData2": [], "bitSetIndex": 0}),
            (fragment, CONDENSATE + n, {"itemID": CONDENSATE + n, "name": item_texts(said["name"])[2], "desc": item_texts(said["name"])[3],
                                        "accessData2": [], "bitSetIndex": 0})]
    return made


NAMES = "SkillLite/SkillInfo", "SkillLiteParamData", "RoleData", "RoleFragmentData", "ReliquaryData", "RoleReliquaryCfgData", "ItemData", "WeaponData", "FixPerkData", "BaseModel", FORM_TABLE, nourish.TABLE, nourish.SIGNS, *roster_story.TABLES, *(CAMERAS + name for name in ("CameraLocationData", "CameraSwitchData", "CameraMoverData"))


@functools.lru_cache(None)
def known(folder):
    """rows() for the server, from the tables in this folder. They are read as they are, because gate.game_table asks add() for each."""
    def plain(name):
        path = os.path.join(folder, name + ".json")
        if not os.path.isfile(path):
            return {}
        with open(path, encoding="utf-8") as file:
            return json.load(file)
    return rows(plain)


def add(name, table, folder):
    """Their rows in one of the server's tables (gate.game_table), where the keys are texts."""
    if name == os.path.basename(FORM_TABLE) and "Data" in table:
        for like, key, row in known(folder).get(FORM_TABLE, ()):
            if str(like) in table["Data"]:
                table["Data"].setdefault(str(key), {**table["Data"][str(like)], **row})
    elif name in NAMES:
        for like, key, row in known(folder).get(name, ()):
            if str(like) in table and str(key) not in table:
                table[str(key)] = {**table[str(like)], **row}
    return table


@functools.lru_cache(None)
def worn(folder):
    """{role: (hard point, base point, place, angles, scale, seen)}: where the character screen has the relic (hotfix.relics_on_back). The game has it in
    the hand there, as its own characters hold it, but these move like HOST. So it is on the back, as the client wears it in the world (BaseModel). An
    idle of the character's own (preview.dat) moves only the body that the loader draws, not the back that the relic hangs on: then it is not seen."""
    rows = known(folder).get("ReliquaryData", ())
    if not rows:
        return {}
    with open(os.path.join(folder, "ReliquaryData.json"), encoding="utf-8") as file:
        relics = json.load(file)
    try:
        with open(os.path.join(folder, "BaseModel.json"), encoding="utf-8") as file:
            models = json.load(file)
    except OSError:
        models = {}
    made = {}
    for like, n, row in rows:
        names = {**relics.get(str(like), {}), **row}.get("modelIDList") or [None]
        model, role = models.get(str(names[0]), {}), f"h{n}"
        made[role] = (model.get("carryHardPoint", "HP_weapon_back"), model.get("carryBasePoint", "weapon_stow_anchor"),
                      tuple(model.get("carryTrans") or (0.0, 0.0, 0.0)), tuple(model.get("carryRotate") or (0.0, 0.0, 0.0)),
                      model.get("carryScale") or model.get("scaleRate") or 1.0,
                      bool(model) and not os.path.isfile(os.path.join(FOLDER, role, "preview.dat")))
    return made


def for_client(folder):
    """Every new row of the client's tables: those of these characters."""
    return known(folder)


@functools.lru_cache(None)
def words(folder):
    """{role: {"name", "kits": whose names his takes the place of in the game's texts, "skills": {number: the name and text in character.json},
    "waits": {number: its cooldown there}}}, for the pages (hotfix.own_words). An ability with a number of its own has its words in its own row."""
    rows = known(folder).get("ReliquaryData", ())
    if not rows:
        return {}
    with open(os.path.join(folder, "ReliquaryData.json"), encoding="utf-8") as file:
        relics = json.load(file)
    made = {}
    for like, n, row in rows:
        has, said, skills = {**relics.get(str(like), {}), **row}, everybody()[f"h{n}"], {}
        waits = {}
        for place, part in said["parts"].items():
            skill = has.get("passiveSkill" if place == roster_kit.PASSIVE else roster_kit.PLACES[place])
            skill = skill[0] if isinstance(skill, (list, tuple)) and skill else skill
            if skill and games(int(skill)) == int(skill):
                if says(part):
                    skills[int(skill)] = says(part)
                if part.get("cooldown"):
                    waits[int(skill)] = float(part["cooldown"])
        kits = dict.fromkeys((said["kit"], *(part["use"] for part in said["parts"].values())))
        made[f"h{n}"] = {"name": said["name"].replace("\\", r"\\"), "kits": tuple(kits), "skills": skills, "waits": waits}
    return made


def items():
    """{item: character}: what the client finds out about these only when it starts (hotfix.role_items)."""
    return {base + number(role): role for role in everybody() for base in (SELF, CRYSTAL)}
