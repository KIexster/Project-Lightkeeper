"""Antonio (111), who was never published, as a character of his own; only with DRGATE_ANTONIO=1 (docs/antonio.md).

A first step: who he is, his weapons and his body are there, but what he does is still borrowed. He has the skills of Gwynn (h103), a Void
Warlock as well, whose Super makes another form of her, and moves like Tan-2 (h104), because the loader knows how to draw another body over hers
(loader/src/own_body.c). While he is in his Super the loader shows his corrupted body: who_plays in osiris.py says "h111-super" then.

The client still has his own skills (Data.SkillLite.SkillCls.Skill111: 2513, 2705 and the Super 520), but no rows for them. They come next.

Both sides need the same rows, as for Osiris: the server gets them with its tables (add), the client through hotfix.rows. Those here are made from
the player's own tables, so that nothing of the game is written down."""
import os

ROLE, LIKE, MOVES = "h111", "h103", "h104"
SELF, CRYSTAL, CONDENSATE = 4300111, 4310111, 4320111  # himself, his Light Crystal and what Ascend takes: as the game numbers them, and free in it
NAME = "Antonio"  # the client shows a text that it does not know as it is
RELIC = "Particle Shaper"  # what the story of his relic calls it
GUNS = "aw01c02", "aw16c01"  # an auto rifle and a machine gun: what his own row in the client's unfinished data begins with
KINDS = [1], [16]  # the same as kinds of weapon (GunTypeData)
SUPER = "-super"

# What of RoleData is how one looks and moves, besides the names with "anim" in them: of MOVES. With her pictures, until he has his own
LOOKS = ("charid", "gender", "MVPMontage", "finishCfgID", "role_social_to_enter", "newRoleIcon", "newRoleIconN", "roleIcon", "gachaImage", "roleBodyImg",
         "roleCardPortrait", "rolePortrait", "img_card", "driftbottleIcon", "energySquadIconNew", "roleTaskBagBg", "role_gacha_share_to_chat")

ROWS = {
    "ReliquaryData": [(103, 111, {"reliquaryID": 111, "name": RELIC, "getDesc": RELIC})],
    "RoleReliquaryCfgData": [(103, 111, {"id": 111})],
    "RoleFragmentData": [(4320007, CONDENSATE, {"fragmentId": CONDENSATE, "roleId": ROLE})],
    "ItemData": [
        (4300007, SELF, {"itemID": SELF, "clsParam": {"roleID": ROLE}, "name": NAME, "desc": "An independent scholar. He prefers Doctor.",
                         "icon": "role_yx_h104", "accessData2": [], "bitSetIndex": 0}),
        (4310007, CRYSTAL, {"itemID": CRYSTAL, "clsParam": {"roleID": ROLE}, "name": "Light Crystal: Antonio", "desc": "Opens a talent of Antonio.",
                            "accessData2": [], "bitSetIndex": 0}),
        (4320007, CONDENSATE, {"itemID": CONDENSATE, "name": "Condensate: Antonio", "desc": "For Ascend of Antonio.", "accessData2": [],
                               "icon": "item_fragment_weizhi", "bitSetIndex": 0})]}


def on():
    return os.environ.get("DRGATE_ANTONIO") == "1"


def acts(role):
    """Whose skills this character has, for everything that goes by the character: Antonio has those of Gwynn."""
    return LIKE if role == ROLE else role


def role(table):
    """His row in RoleData: what is different from that of LIKE. table: RoleData, its keys as texts."""
    if LIKE not in table or MOVES not in table:
        return []
    hers, moves = table[LIKE], table[MOVES]
    looks = {name: moves.get(name) for name in sorted({*hers, *moves}) if (name in LOOKS or "anim" in name.lower()) and moves.get(name) != hers.get(name)}
    return [(LIKE, ROLE, {
        **looks, "roleId": ROLE, "reliquary": 111, "name": NAME, "sortName": NAME, "roleNameList": [NAME], "Race": "human", "roleItem": SELF,
        "constellationItem": CRYSTAL, "fightMontage": None, "haloWingEffectID": None, "avatarFrameNum": None, "avatarFrameNumEx": None,
        "Slot1Weapon": GUNS[0], "Slot1Weapon2": GUNS[0], "Slot2Weapon": GUNS[1], "Slot2Weapon2": GUNS[1],
        "primarySlotGunType": KINDS[0], "heavySlotGunType": KINDS[1]})]


def for_client(table):
    """table: gate.game_table"""
    return {"RoleData": role(table("RoleData")), **ROWS}


def add(name, table):
    """His rows in one of the server's tables (gate.game_table), where the keys are texts."""
    if on():
        for like, key, row in role(table) if name == "RoleData" else ROWS.get(name, ()):
            if str(like) in table:
                table[str(key)] = {**table[str(like)], **row}
    return table


def body(session):
    """Which of his bodies the loader shows (osiris.who_plays)."""
    return SUPER if session.abilities.form and not session.abilities.leaving else ""
