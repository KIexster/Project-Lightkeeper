"""Pictures of new characters (roster.py, docs/new-characters.md).

The client finds a picture only by the names in its own index, so a character borrows the names of pictures that nothing in the game shows any more
(FREE), and the loader puts the player's into them (loader/src/portrait.c). tools/new_character_pictures.py makes two files in the folder of the character:
- pictures.dat, for the loader: the pictures, and in the place of which ones they go;
- pictures.json, for the server: {"head": the name that it borrows, ...}.
Without them, or for a picture that is not there, the character has that of the face."""
import json
import os

# What the player can give: which fields of RoleData show it, and the size that the game's own have. All of one shape can share a picture.
KINDS = {
    "head": (("newRoleIcon", "newRoleIconN", "roleIcon"), (140, 140)),  # the list of characters, the corner of the screen, teams
    "body": (("roleBodyImg",), (632, 1080)),
    "tall": (("rolePortrait", "driftbottleIcon", "energySquadIconNew"), (1000, 1200)),
    "duel": (("roleCardPortrait",), (1476, 1916)),
    "card": (("img_card",), (292, 596)),
    "draw": (("gachaImage",), (2048, 1996)),
    # On his story pages (STORY). The client stretches these to the shape of its own, so any borrowed one will do and the tool presses them together
    "story": ((), (892, 1080)),
    "file": ((), (1224, 1080)),
    "sign": ((), (512, 512)),
    "relic": ((), (1260, 496)),
    "relicfile": ((), (1260, 496)),
    "page": ((), (1260, 544)),
    "relicpage": ((), (1260, 544)),
}
STORY = {"story": ("diaryRoleIcon", "dialogueRoleIcon"), "file": ("profileRoleIcon", "audioRoleIcon"), "sign": ("diaryRoleSign",), "relic": ("profileWeaponIcon",),
         "page": ("page.file",), "relicpage": ("page.relic",), "relicfile": ("page.picture",)}  # fields of RoleStoryCtrlData; page.: the icon of his rows of RoleStoryCfgData, and of RoleReliquaryCfgData (roster_story.rows)
SHAPE = 0.03  # how much another shape a borrowed one may have
LEAST = 0.5  # and how much smaller it may be
# (its name, the hash of it as in loader/src/title_logo.c, width, height): BC7 with one level, in no table, and none of those of Osiris (osiris.PICTURES)
# or of the logo. Read from what the running client loads when a character has the name as his picture; the same way gave four of the known hashes of
# Osiris' places. NOT checked: scripts and layouts, and whether another picture of the game has the same content.
FREE = (
    ("role_h1001", 0x88f0cd26582a5569, 128, 128),
    ("role_h1002", 0x2a1ab89bdcaa4f8d, 128, 128),
    ("role_h1003", 0x4bcd1470cf98a435, 128, 128),
    ("role_h1004", 0x5824e915fb07929b, 128, 128),
    ("role_h1005", 0x2627c49291af3b2f, 128, 128),
    ("role_h1006", 0xc1851b366f930906, 128, 128),
    ("role_h404", 0x5164a1144eb75495, 148, 148),
    ("cloth_yx_h108_t1_0002_xl", 0x6cfa54b33b6d7c6a, 632, 1080),
    ("cloth_yx_h204_t2_0001_xl", 0xf79410c4af829d5b, 632, 1080),
    ("cloth_yx_h206_t1_0001_xl", 0xd6acbd7beb808039, 632, 1080),
    ("cloth_yx_h206_t2_0003_xl", 0x75fd02238f7a4ead, 632, 1080),
    ("cloth_yx_h206_t2_0004_xl", 0x771d555fb987df5f, 632, 1080),
    ("cloth_yx_h211_t2_0001_xl", 0x4bbce55bd342ba19, 632, 1080),
    ("cloth_yx_h211_t2_0002_xl", 0x9bfd5f1eaf2913d9, 632, 1080),
    ("cloth_yx_h211_t3_0001_xl", 0x8e3c6177aab4d07e, 632, 1080),
    ("cloth_yx_h303_t2_0005_xl", 0x69def3e22bf7c517, 632, 1080),
)


def fits(kind, width, height):
    w, h = KINDS[kind][1]
    return width % 4 == height % 4 == 0 and width >= LEAST * w and (kind in STORY or abs(width / height / (w / h) - 1) <= SHAPE)


def read(folder):
    """{kind: the name that it borrows}, or ValueError. Nothing if one of the two files is missing."""
    path = os.path.join(folder, "pictures.json")
    if not os.path.isfile(path) or not os.path.isfile(os.path.join(folder, "pictures.dat")):
        return {}
    with open(path, encoding="utf-8-sig") as file:
        said = json.load(file)
    names = {name for name, *_ in FREE}
    if not isinstance(said, dict) or said.keys() - KINDS.keys() or any(not isinstance(name, str) or name not in names for name in said.values()):
        raise ValueError("pictures.json is not from tools/new_character_pictures.py")
    if len(set(said.values())) != len(said):
        raise ValueError("pictures.json has a picture twice")
    return said


def looks(said):
    """What is different in RoleData."""
    return {field: name for kind, name in said.items() for field in KINDS[kind][0]}


def story(said):
    """What is different in RoleStoryCtrlData."""
    return {field: said[kind] for kind, fields in STORY.items() if kind in said for field in fields}
