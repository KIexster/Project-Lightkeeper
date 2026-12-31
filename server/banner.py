"""The banner of a Pack in strikes, raids and the like (docs/clan.md, "The banner"). At one place of the level (GuildDungeonFlag in its script) a member
plants it, and everybody who plays there has its bonuses: the ones that the Hangar of his Pack has reached (ClanNewBuffData).

The client asks by itself whether it may be planted (PlayerGuildFlagComponent.IsEnableInsertDungeonFlag); the same rules are here."""
import functools
import math
import time

import abilities
import combat
import den
import hangar
import missions

KIND = "GuildDungeonFlag"
EMPTY, PLANTED = 0, 1  # state; 2: somebody is planting it. Ours: that takes no time
ACTIVE = 2  # UConst.SceneEntityStatus
PROTECTED = 3.0  # GuildCommonData.DUNGEON_INSERT_FLAG_PROTECT_TIME: seconds in which no other Pack can take the place
REACH = 6.0  # metres: ours. The button is there from GUILD_DUNGEON_FLAG_INTERACT_RADIUS (2.5) on, and he stands beside the flag
SUPPLY, FALLEN, HEAVY, SUPER, WEAPONS, DEFENSE = 100, 200, 300, 400, 500, 600  # ClanNewBuffData
WEAPON = {1: 0.02, 2: 0.03}  # these are in the texts of the client: how much more the weapons do
RECOVERY = {1: 0.10, 2: 0.20}  # how much sooner the Super is back
MORE_HEAVY = {1: 0.10, 2: 0.20}  # OURS: the text only says that more Heavy ammunition drops
GUARD = {1: 0.02, 2: 0.03}  # OURS: +50 and +80 Defense; we do not count with that number
SHIELD, LASTS = 0.25, 10.0  # OURS: the text says 1,500 for all when a member falls. Here a share of health and shield, for so many seconds
EVERY = 2.0  # seconds between two looks at the Super


@functools.lru_cache(None)
def spot(dungeon):
    """Where it can stand there: (key, things) or None."""
    things = missions.script(dungeon)
    return next(((key, things) for key, thing in things.items() if thing["Type"] == KIND), None)


def bonuses(level):
    """Those of a Hangar of this level: {bonus: how far it is}."""
    found = {}
    for number, steps in combat.table("ClanNewBuffData").items():
        reached = [int(step) for step, row in steps.items() if row["hangarLevel"] <= level]
        if reached:
            found[int(number)] = max(reached)
    return found


def scale(level):
    """How big the flag is: it grows with the Hangar."""
    for row in combat.table("ClanFlagSizeData").values():
        least, most = row["levelLimit"]
        if least <= level and (level <= most or not most):
            return row["flagScale"]
    return 1.0


class Banner:
    """The one of a run. It belongs to the host's session; what happens to the others is told by theirs."""
    def __init__(self, session):
        self.session = session
        self.clear()

    def clear(self):
        self.eid, self.place, self.level, self.pack, self.since = None, None, 0, None, 0.0
        self.has, self.had, self.looked = {}, set(), 0.0

    def arrive(self):
        """The host stands in the place of an activity."""
        self.clear()
        found = spot(self.session.dungeon)
        if not found:
            return
        key, things = found
        self.place = tuple(things[key]["Property"]["translation"])  # the client counts from it, and one spot has no other
        self.eid = self.session.create_in_space(KIND, {
            **missions.ids(things, key), "createTime": time.time(), "Status_state": ACTIVE, "state": EMPTY, "hasInsertFlag": False, "insertFlagTime": 0.0,
            "insertFlagAvatarId": "", "insertFlagAvatarUId": 0, "insertFlagAvatarName": "", "insertFlagGuildId": "", "insertFlagGuildName": "",
            "insertFlagGuildMotto": "", "insertFlagGuildIsTemp": False, "equipFlags": {}, "buffs": {}, "acquireAvatarIds": [], "hangarLevel": 0,
            "hangarStop": False, "flagPositionOffset": [0.0, 0.0, 0.0], "flagDirection": 0.0}, self.place)

    def players(self):
        return self.session.crew.members()

    def plant(self, who, offset, direction):
        """Somebody plants the banner of his Pack."""
        clan = who.clan.state()
        fine = isinstance(offset, (list, tuple)) and len(offset) == 3 and all(type(one) in (int, float) and abs(one) <= REACH for one in offset)
        if not clan or who.combat.dead or not fine or type(direction) not in (int, float) or not math.isfinite(direction) or math.dist(who.position, self.place) > REACH:
            return
        level = hangar.level(clan)
        if self.pack and (self.pack == clan["id"] or level <= self.level or time.monotonic() < self.since + PROTECTED):
            return
        first = not self.pack
        self.pack, self.level, self.since, self.has = clan["id"], level, time.monotonic(), bonuses(level)
        self.had = set()
        self.session.set_props(self.eid, {
            "insertFlagAvatarId": who.avatar_id.decode(), "insertFlagAvatarUId": int(who.avatar["roleid"]), "insertFlagAvatarName": who.avatar.get("name", ""),
            "insertFlagGuildId": clan["id"], "insertFlagGuildName": clan["name"], "insertFlagGuildMotto": clan.get("motto", ""), "equipFlags": den.FLAGS,
            "buffs": {number: {"id": number, "level": step} for number, step in self.has.items()}, "acquireAvatarIds": [], "hangarLevel": level, "flagPositionOffset": [float(one) for one in offset],
            "flagDirection": float(direction), "scale": scale(level), "state": PLANTED})
        self.session.set_props(self.eid, {"insertFlagTime": time.time()})  # the client makes the flag now, with what it has
        self.session.set_props(self.eid, {"hasInsertFlag": True})  # after it: with this it says that another banner was replaced
        self.session.log(f"banner: {clan['name']} level {level}, bonuses {self.has}, {'first' if first else 'instead of another'}")
        self.give()

    def supply(self, who):
        """Whoever comes near gets Heavy ammunition and his Super, once."""
        if not self.pack or SUPPLY not in self.has or who.avatar_id in self.had or who.combat.dead or math.dist(who.position, self.place) > 2 * REACH:
            return
        self.had.add(who.avatar_id)
        self.session.set_props(self.eid, {"acquireAvatarIds": [one.decode() for one in self.had]})
        who.more_ammo(3)
        self.recover(who, 1.0)

    def recover(self, who, share):
        """His Super gets so much of its energy. Not while he is in it."""
        if who.abilities.form:
            return
        for skill in who.abilities.own:
            if who.abilities.place(skill) == "superAbility":
                return who.abilities.refund(skill, share)

    def give(self):
        """What lasts, for everybody who is there now."""
        for one in self.players():
            for number, name, much in ((WEAPONS, "harm", WEAPON), (DEFENSE, "guard", GUARD)):
                if number in self.has:
                    one.traits.favor(("banner", number), 2.5 * EVERY, **{name: much[self.has[number]]})

    def tick(self, now):
        if not self.pack or now < self.looked + EVERY:
            return
        passed, self.looked = min(now - self.looked, 2 * EVERY), now
        self.give()
        if SUPER in self.has:
            for one in self.players():
                self.recover(one, RECOVERY[self.has[SUPER]] * passed * self.speed(one))

    def speed(self, who):
        """The share of his Super that comes back in a second by itself."""
        slots = who.abilities.known.get("Slot_slotData", {})
        for skill in who.abilities.own:
            if who.abilities.place(skill) == "superAbility" and (slot := slots.get(abilities.info(skill).get("FireType"))):
                return slot["rateData"]["base"]["rate"] / slot["maxEnergy"]
        return 0.0

    def fallen(self, who):
        """One of them is dead: the others get an Overshield."""
        if FALLEN in self.has:
            for one in self.players():
                if one is not who and not one.combat.dead:
                    one.overshield.share(SHIELD, LASTS)

    def heavy(self):
        """How much more Heavy ammunition the enemies leave."""
        return 1.0 + MORE_HEAVY.get(self.has.get(HEAVY), 0.0)


class Handlers:
    def cs_ReqInsertFlag(self, eid, offset=None, direction=None, *rest):
        """GuildDungeonFlag.ReqInsertFlag. offset: from the place to where he wants it."""
        banner = self.crew.lead.banner
        if banner.eid and eid == banner.eid:
            banner.plant(self, offset, direction)

    def cs_ReqAcquireFlagBuff(self, eid, *rest):
        banner = self.crew.lead.banner
        if banner.eid and eid == banner.eid:
            banner.supply(self)
