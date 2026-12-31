"""The Wolf Den (space 1015, docs/clan.md): the home of a clan, which its members furnish. Each clan has its own copy of the place.

What stands there belongs to the clan and is in the save (clan["den"]). While nobody builds, the pieces are entities of the server. Whoever
builds has them from his own client instead: it asks to begin, gets the place for himself (editingMemId), and sends all of it when he saves. The
others see it when he has saved."""
import math
import time

import gate
import goals
import hangar
import haven
import strikes

SPACE, ENTITY, PIECE = 1015, "WorldGuildHomeDataEntity", "Furniture"
SPAWN = (-42.32, 1.6, 26.0), 1.8097  # SpaceData
SCRIPT = "Clan_House"  # its level script (runtime/levels)
# What one can do at the things of the script: the choice (InteractData), and the screen that it opens (PanelJumpLogic). By their names, "command
# table of the Pack Hunt" and "table for visitors", and those of the choices
TABLES = {"狼群猎域指挥台": (169, "ClanTreasureMap"), "接引桌台": (167, "ClanHouseVisitor")}
LIFT, TO_HAVEN = "电梯", 173  # the lift. Beside this choice stand those for Jiangshi, the Rift and a bonfire; which of them it had is not known. Ours: Haven
FLAG, FLAGS = "GuildHomeFlag", {100: 11001, 101: 12001}  # UConst.GuildFlagType: the pole and the banner that the client takes when there are no others
OUTSIDE, INSIDE, HOUSES = 0, 1, 2  # UConst.ClanHouseEditAreaEnum: the furniture, that of the hangar, and how the buildings look
AREAS = OUTSIDE, INSIDE, HOUSES
FREE, INVITED, CLOSED = 1, 2, 3  # UConst.GuildVisitState
WELCOME, FULL, UNINVITED, FAILED = 1, 2, 3, 4  # UConst.GuildVisitResult
EDITING, PREVIEW = 1, 2  # UConst.GuildHomeEditingType. The second is for those who may not build: they can only try, nothing is saved
PIECES, FAR = 600, 300.0  # in one area, and metres from the middle. Ours: only against nonsense
DAYS, GUESTS = 30, 50  # the longest invitation, and how many in one. Ours
NAME = 14  # characters, as the name of a clan
TEXTS, NUMBERS = ("furnitureSetID", "ugcUuid"), ("furnitureSetAssetID", "areaID")
KNOWN = {}  # the id of a clan -> (what it depends on, props)
EMPTY = {"ugcData": {"furnitureMap": {}}, "editingMemId": "", "lastEditFinishId": "", "lastEditFinishTime": 0.0, "lastSaveFinishTime": 0.0}


def home(clan):
    return clan.setdefault("den", {})


def place(three):
    """Three numbers near the place, or None."""
    if isinstance(three, (list, tuple)) and len(three) == 3 and all(type(one) in (int, float) and math.isfinite(one) and abs(one) < FAR for one in three):
        return [float(one) for one in three]
    return None


def number(value, least, most):
    return type(value) in (int, float) and math.isfinite(value) and least <= value <= most


def checked(clan, area, content):
    """What the player has built, without what cannot be: pieces that the clan has not made, or that are nowhere. None if it is not an arrangement."""
    pieces = content.get("furnitureMap") if isinstance(content, dict) else None
    if not isinstance(pieces, dict) or len(pieces) > PIECES:
        return None
    left = hangar.made(clan)
    for other, there in home(clan).get("areas", {}).items():
        if other != str(area):
            for one in there.values():
                left[str(one["AssetID"])] = left.get(str(one["AssetID"]), 0) - 1
    found = {}
    for uuid, one in pieces.items():
        if not isinstance(uuid, str) or not 0 < len(uuid) <= 64 or not isinstance(one, dict) or not (at := place(one.get("translation"))):
            continue
        asset, turn = str(one.get("AssetID")), one.get("direction", 0.0)
        if asset not in hangar.furniture() or left.get(asset, 0) <= 0 or not (number(turn, -100, 100) or place(turn)):
            continue
        left[asset] -= 1
        found[uuid] = {"AssetID": int(asset), "translation": at, "direction": float(turn) if type(turn) in (int, float) else place(turn), "state": 0,
                       "scale": float(one["scale"]) if number(one.get("scale"), 0.1, 10) else 1.0,
                       **{name: one[name] for name in TEXTS if isinstance(one.get(name), str) and len(one[name]) <= 64},
                       **{name: one[name] for name in NUMBERS if type(one.get(name)) is int}}
    return found


def looks():
    """The buildings, one of each kind: {kind: which}. The first of the table."""
    found = {}
    for key, about in sorted(hangar.table("ClanHouseAppearance").items(), key=lambda one: int(one[0])):
        if about.get("defaultActive"):
            found.setdefault(about["type"], int(key))
    return found


def unlocked(clan):
    """The looks that the clan can choose from: those of the levels that its hangar has."""
    return [int(key) for key, about in hangar.table("ClanHouseAppearance").items()
            if about.get("defaultActive") or about.get("unlockLevel", hangar.LAST + 1) <= hangar.level(clan)]


def worn(clan):
    return {**looks(), **{int(kind): which for kind, which in home(clan).get("looks", {}).items()}}


def content(clan, sessions):
    """GuildHome_ugcContents: what stands in each area, and who builds there now. sessions: the members who are playing, by the number of their character."""
    found, den = {}, home(clan)
    for area in AREAS:
        builder = sessions.get(den.get("builders", {}).get(str(area)))
        found[area] = {**EMPTY, "areaNo": area, **den.get("saved", {}).get(str(area), {}), "ugcData": {"furnitureMap": den.get("areas", {}).get(str(area), {})},
                       "editingMemId": builder.avatar_id.decode() if builder and builder.den.building == area else ""}
    return found


def visitors(clan, playing):
    """Who is there and not in the clan: {id: the number that players see}, for the page "Wolf Den Visitors". playing: all sessions."""
    return {one.avatar_id.decode(): int(one.clan.roleid()) for one in playing if one.den.home == clan["id"] and one.den.data and one.clan.roleid() not in clan["members"]}


def props(clan, sessions, guests):
    """What the entity of the clan says about it. This is asked for every member again and again (Clan.tick), and is long: it is made anew only
    when something is different. Nobody changes what this returns."""
    den = home(clan)
    now = (hangar.level(clan), clan["name"], den.get("name"), den.get("visits"), repr(clan.get("made")), repr(den.get("saved")), repr(den.get("looks")),
           tuple((area, one.avatar_id) for area, roleid in den.get("builders", {}).items() if (one := sessions.get(roleid)) and str(one.den.building) == area))
    before, found = KNOWN.get(clan["id"], (None, None))
    if before != now:
        found = fresh(clan, sessions)
        KNOWN[clan["id"]] = now, found
    return {**found, "GuildHome_visitingInfos": guests}


def fresh(clan, sessions):
    den, prosperity = home(clan), hangar.prosperity(clan)
    have = hangar.made(clan)
    return {"prosperValue": prosperity, "GuildHome_prosperValue": prosperity, "GuildHome_homeName": den.get("name") or clan["name"],
            "GuildHome_visitState": den.get("visits", INVITED), "GuildHome_ugcContents": content(clan, sessions),
            "GuildHome_furnitureBag": {int(asset): {"id": int(asset), "count": have.get(asset, 0), "unlock": hangar.known(clan, asset)}
                                       for asset in hangar.furniture() if have.get(asset) or hangar.known(clan, asset)},
            "GuildHome_activeAppearances": {which: {"id": which, "time": clan["created"]} for which in unlocked(clan)}}


class Den:
    """The visit of a session's player."""
    def __init__(self, session):
        self.session, self.building, self.trying = session, None, False  # trying: in the preview mode
        self.leave()

    def leave(self):
        self.stop()
        self.trying = False
        self.lift = None
        self.home, self.data, self.shown = None, None, {}  # which clan's; the entity that says so; {piece: its entity}

    @property
    def clan(self):
        """The one whose home this is."""
        import clan
        return clan.clans().get(self.home) if self.home else None

    def enter(self, which=None):
        """Whether he goes there. which: the id of the clan, if it is not his own."""
        import clan
        session, his = self.session, self.session.clan.state()
        there = clan.clans().get(which) if isinstance(which, str) and which else his
        if not there or session.dungeon:
            return False
        if there is not his:
            answer = self.welcome(there)
            session.entity_call("GuildHome.RespVisitGuildHome", there["id"], answer, eid=session.avatar_id)
            if answer != WELCOME:
                return False
        if getattr(session, "spaceno", None) == SPACE and self.home == there["id"] and session.arrived:
            return True
        session.enter_space(SPACE, *SPAWN, {}, copy=there["uid"])
        self.home = there["id"]
        return True

    def welcome(self, clan):
        state = home(clan).get("visits", INVITED)
        invited = home(clan).get("invited", {}).get(self.session.clan.roleid(), 0) > time.time()
        if state == CLOSED or state == INVITED and not invited:
            return UNINVITED
        here = [one for one in getattr(self.session.proto, "sessions", {}).values() if one.den.home == clan["id"]]
        return FULL if len(here) >= (gate.game_table("SpaceData").get(str(SPACE), {}).get("maxAvtCnt") or 16) else WELCOME

    def out(self):
        """Back to Haven."""
        if self.session.spaceno == SPACE:
            self.session.enter_space(haven.HAVEN, gate.SPAWN, 0.0)

    def arrive(self):
        if self.session.spaceno != SPACE:
            return
        clan = self.clan
        if not clan:  # it is gone, or he has come some other way
            self.home = None
            his = self.session.clan.state()
            return self.enter() if his else self.out()
        self.session.goals.did(goals.VISIT)
        self.data = self.session.create_in_space(ENTITY, {"createTime": time.time(), "gameTime": -1.0, "guildId": clan["id"], **self.about(clan)}, self.session.position)
        self.show()
        self.fill()

    def fill(self):
        """The tables, the benches and the flag. (The two people come with the characters of a place, gate.show_people.)"""
        try:
            level = strikes.level(SCRIPT)
        except OSError:
            return self.session.log(f"den: the level script {SCRIPT} is missing in runtime/levels (tools/gamedata.py makes it)")
        for key, thing in level.things.items():
            cls, choice = thing["Type"], TABLES.get(thing["Edit"]["editName"])
            props = {"belongEtsName": SCRIPT, "instanceID": key, "entityKey": key, "createTime": time.time(), "rotation": list(level.turn(thing))}
            if choice:
                props.update(haven.usable(*choice), Status_state=haven.READY)
            elif thing["Edit"]["editName"] == LIFT:
                props.update(haven.usable(TO_HAVEN), Status_state=haven.READY)
            elif cls == haven.SEAT:
                props.update(haven.usable(haven.SIT), dressID=haven.SEATED, currentUseAvatarID="")
            elif cls != FLAG:
                continue
            eid = self.session.create_in_space(cls, props, level.place(thing))
            if cls == haven.SEAT:
                self.session.haven.used[eid] = thing["Property"]
            elif thing["Edit"]["editName"] == LIFT:
                self.lift = eid

    def use(self, eid, choice):
        if self.lift and eid == self.lift and choice == TO_HAVEN:
            self.out()

    def about(self, clan):
        """What the display over the place says."""
        prosperity = hangar.prosperity(clan)
        return {"guildName": clan["name"], "homeName": home(clan).get("name") or clan["name"], "guildLevel": 1, "guildHangarLevel": hangar.level(clan),
                "prosperValue": prosperity, "allProsperValue": prosperity, "guildFlagEquips": FLAGS, "equipAppearances": worn(clan)}  # the client makes the buildings

    def show(self):
        """The furniture, as entities: what is new comes, what is gone goes. Not in the area where he builds: there his client has its own."""
        clan, session = self.clan, self.session
        if not clan or not self.data:
            return
        hidden = (OUTSIDE,) if self.trying else (self.building,)
        wanted = {(int(area), uuid): one for area, there in home(clan).get("areas", {}).items() if int(area) not in hidden for uuid, one in there.items()}
        for key, (eid, one) in list(self.shown.items()):
            if wanted.get(key) != one:
                session.remove_entity(eid)
                del self.shown[key]
        for key, one in wanted.items():
            if key not in self.shown:
                turn = one["direction"] if isinstance(one["direction"], float) else 0.0
                self.shown[key] = session.create_in_space(PIECE, {
                    "AssetID": one["AssetID"], "charid": hangar.furniture()[str(one["AssetID"])].get("charid", ""), "ugcUuid": key[1], "scale": one["scale"],
                    "furnitureSetID": one.get("furnitureSetID", ""), "furnitureSetAssetID": one.get("furnitureSetAssetID", 0), "areaID": one.get("areaID", 0),
                    "state": 0, "createTime": time.time(), "rotation": [0.0, math.degrees(turn), 0.0]}, tuple(one["translation"])), one

    # ---- building ----
    def begin(self, area):
        """He wants to build. Only one can at a time in an area."""
        clan = self.session.clan.state()
        if not clan or area not in AREAS or self.home != clan["id"] or not hangar.may(clan, self.session.clan.roleid(), hangar.PLACE):
            return False
        builders = home(clan).setdefault("builders", {})
        other = self.session.clan.here().get(builders.get(str(area)))
        if other and other is not self.session and other.den.building == area:
            self.session.clan.sync()
            return False
        self.stop()
        self.trying = False
        builders[str(area)], self.building = self.session.clan.roleid(), area
        self.show()
        self.session.set_props(self.session.avatar_id, {"GuildHome_editingType": EDITING})
        self.session.clan.tell_all()
        return True

    def preview(self, on):
        clan = self.session.clan.state()
        if clan and self.home == clan["id"] and self.building is None and on != self.trying:
            self.trying = on
            self.session.set_props(self.session.avatar_id, {"GuildHome_editingType": PREVIEW if on else 0})
            self.show()

    def stop(self):
        """He builds no more, or has gone."""
        if self.building is None:
            return
        area, self.building = self.building, None
        if clan := self.session.clan.state():
            if home(clan).get("builders", {}).get(str(area)) == self.session.clan.roleid():
                del home(clan)["builders"][str(area)]
            self.session.clan.tell_all()
        self.session.set_props(self.session.avatar_id, {"GuildHome_editingType": 0})
        self.show()

    def save(self, area, given):
        """What he has built stands there for everybody."""
        clan = self.session.clan.state()
        if not clan or area not in AREAS or self.building != area or not hangar.may(clan, self.session.clan.roleid(), hangar.PLACE):
            return False
        found = checked(clan, area, given)
        if found is None:
            return False
        with gate.DB.whole():
            home(clan).setdefault("areas", {})[str(area)] = found
            home(clan).setdefault("saved", {})[str(area)] = {"lastEditFinishId": self.session.avatar_id.decode(), "lastEditFinishTime": time.time(),
                                                           "lastSaveFinishTime": time.time()}
            gate.DB.save()
        self.session.log(f"den: {len(found)} of {len(given['furnitureMap'])} pieces saved in area {area}")
        self.tell(clan)
        return True

    def tell(self, clan):
        """Something about the home has changed: for the members, and for everybody who is there."""
        self.session.clan.tell_all()
        for one in list(getattr(self.session.proto, "sessions", {}).values()):
            if one.den.home == clan["id"] and one.den.data:
                one.set_props(one.den.data, one.den.about(clan))
                one.den.show()

    def dress(self, which):
        """Another look for one of the buildings."""
        clan, about = self.session.clan.state(), hangar.table("ClanHouseAppearance").get(str(which), {})
        if not clan or not about or not hangar.may(clan, self.session.clan.roleid(), hangar.PLACE) or int(which) not in unlocked(clan):
            return False
        home(clan).setdefault("looks", {})[str(about["type"])] = int(which)
        gate.DB.save()
        self.tell(clan)
        return True

    def allow(self, state):
        """Who may visit."""
        clan = self.session.clan.state()
        if clan and type(state) is int and state in (FREE, INVITED, CLOSED) and hangar.may(clan, self.session.clan.roleid(), hangar.VISITS):
            home(clan)["visits"] = state
            gate.DB.save()
            self.session.clan.tell_all()


    def invite(self, whom, days):
        """Others may visit the home for some days. whom: {the id of a character: the number that players see}. The client writes the
        invitation to each of them itself, as a private message, when the server agrees."""
        clan, me = self.session.clan.state(), self.session.avatar_id
        if not clan or not isinstance(whom, dict) or type(days) is not int or not 0 < days <= DAYS or not hangar.may(clan, self.session.clan.roleid(), hangar.VISITS):
            return False
        until = time.time() + days * 86400
        good = {eid: uid for eid, uid in list(whom.items())[:GUESTS] if str(uid) in gate.DB.avatars() and str(uid) not in clan["members"]}
        invited = home(clan).setdefault("invited", {})
        for roleid in [roleid for roleid, end in invited.items() if end < time.time()]:
            del invited[roleid]
        invited.update({str(uid): until for uid in good.values()})
        gate.DB.save()
        self.session.set_props(me, {"GuildHome_lastInviteTime": time.time()})
        self.session.entity_call("GuildHome.RespInviteAvatarVisit", good, until, eid=me)
        return bool(good)

    def first(self, wanted):
        """Whether he wants to be here after the login, and not in Haven."""
        self.session.avatar["denLogin"] = bool(wanted)
        gate.DB.save()
        self.session.set_props(self.session.avatar_id, {"GuildHome_useGuildHomeForLogin": bool(wanted)})


class Handlers:
    """The client's calls, for GateSession."""
    def cs_GuildHome__ReqEnterHome(self, eid, *rest):
        self.den.enter()

    def cs_GuildHome__ReqVisitGuildHome(self, eid, which="", *rest):
        self.den.enter(which)

    def cs_GuildHome__ReqExitGuildHome(self, eid, *rest):
        self.den.out()

    def cs_GuildHome__ReqReadyEditGuildHomeUGCContent(self, eid, area=0, *rest):
        self.den.begin(area)

    def cs_GuildHome__ReqGiveUpEditGuildHomeUGCContent(self, eid, *rest):
        self.den.stop()

    def cs_GuildHome__ReqEnterPreviewEditUGCContent(self, eid, *rest):
        self.den.preview(True)

    def cs_GuildHome__ReqExitPreviewEditUGCContent(self, eid, *rest):
        self.den.preview(False)

    def cs_GuildHome__ReqAgreeReloadingHome(self, eid, *rest):
        self.den.show()  # what stands there is up to date always

    def cs_GuildHome__ReqSaveGuildHomeUGCContent(self, eid, area=0, content=None, *rest):
        self.den.save(area, content)

    def cs_GuildHome__ReqEquipAppearance(self, eid, which=0, *rest):
        self.den.dress(which)

    def cs_GuildHome__ReqSetVisitState(self, eid, state=0, *rest):
        self.den.allow(state)

    def cs_GuildHome__ReqInviteAvatarVisit(self, eid, whom=None, days=0, *rest):
        self.den.invite(whom, days)

    def cs_GuildHome__ReqSetUseGuildHomeForLogin(self, eid, wanted=False, *rest):
        self.den.first(wanted)

    def cs_GuildHome__ReqFurnitureMake(self, eid, wanted=None, *rest):
        done = self.clan.order(wanted, bool(rest and rest[0]))
        self.entity_call("GuildHome.RespFurnitureMake", done, eid=eid)
