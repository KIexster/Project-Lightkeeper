"""Missions that somebody has recorded or filmed: ikora.py from a recording, rescue.py from a video (docs/missions.md). Each has a list of steps
of its own, which prologue.Prologue runs. Besides what that knows, a step can have:

  lines   what one hears: (after how many seconds, DialogData key)
  listens True: the lines that are still waiting come during this step (otherwise a new step ends them)
  chat    a conversation that fills the screen (DialogData key); goes on when it is over
  people  characters of the level script (Npc) who stand there from here on, instead of those before: Script.people. They do not fight
  allies  the same, but they have their weapons and shoot at the enemies (militia.py)
  tune    a piece of music: (bank, piece)
  tunes   {DialogData key of `wards` or `cries`: the piece that begins with that line}
  scenes  what plays in the world while he goes on: [(after how many seconds, TimelineMovieData key, for how many)]. None: it stays until a step
          says 0 (Sights.play)
  lands   [Script.lands]: who comes with a ship, and when. In a fight they have to die, too
  around  enemies that are there while he goes somewhere. He need not kill them
  shows   enemies whom nothing hurts. They are gone with the step
  stands  the same, but they do nothing: they see nobody
  levels  parts of the map that the client keeps hidden until it is told to show them. That takes it some seconds: so name them a step
          before he goes there
  veils   and those that it is to hide again
  moves   things of `sets` that go where the level script says, in the time it says: (key, None) of each (lethe.py)
  soon    what of `sets`, `levels`, `veils` and `moves` comes later in the step: [(seconds, {key: ...})]
  breaks  things of the level script that are to be shot (Script.smash): with the last one the step is over, or after its time
  glows   they look as the level script says (Status.stateToLogicList: an effect that belongs to a certain state)
  starts  the share of its health that the first enemy of a fight begins with
  until   a fight that is over when the first enemy has only this share left: he flees
  wards   (share, enemies, DialogData key or None): when the first one has no more than this, others come, and nothing hurts him until
          they are dead. With a share of 1 they are there from the start
  keeper  a word in the names of those among them who protect him. The others only come along. Without it, all of them do
  weak    names of his weak spots (MonsterWeakSpotData): one of them, by chance, is open. Until it breaks, nothing else hurts him. Goes with until
  core    the name of the one that is open for the whole step
  cries   (share, DialogData key): what one hears then
  code    a passcode that he is to enter (Script.enter, codes.py)
  paired  position of the first console, which a teammate must still hold at the second
  unmarked  the objective has no mark in the world
  sets    things of the level script that are there from here on, or change: (key, Status_state, None, GONE or properties) of each (Script.sets)
  bursts  what one sees when something is broken: {its key: (key of an effect,)}, or (key of a warning, key of the hot ground that is there
          then). It stays hot, and hurts (Script.bursts)
  message what appears for some seconds at the top of the screen (MessageData key)
  turns   (seconds, words): then the same objective says something else
  zone    a place that he is to capture: (key of the script, seconds that he has to stand in it) (Script.capture)
  slag    words in the names of the enemies that leave slag, which he can throw at what is to be broken (orbs.Slag)
  swords  Crota's shield, and the keys of the swords that break it (crota.Duel). From the step with the bearer of the sword on
  walls   the small room of M11 whose walls come closer, until he is out: (its key, that of an effect) (lethe.Room). It goes with `hold`
  forms   what `looks` and `opens` say, for those who come with `wards`: {prefab: (looks, opens)}
  looks   the combat states of the first enemy (MonsterCombatStateData), as [(seconds, name)]: some are invisible in the first one
  opens   (seconds, names): weak spots of the first enemy that can be hit from then on, for one that has no body
  wields  (SkillLiteTransformData, key of the script): each of them has this sword in his hands instead of his weapon (Script.wield)
  arena   the War Beast of the Coliseum and its tamer (coliseum.py)
  power   big power cells that one rolls into a slot, for a launch pad: the arguments of powercells.Power. They sit fast in their holders
  frees   those of them that come loose, because their guards are dead
  charges the step is over when they are in the slot. It goes with `hold`
  cannon  (key of a gun of the train, key of the ship, how many hits): he shoots it down (guns.Gun)
  shells  with `cannon`: each shot needs a cannonball, which an enemy leaves (guns.Shells)
  heat    heatwaves that burn whoever is not behind cover, as long as the steps have the same (heat.Heat)
  gathers things that he is to use, all of them: (what the button says, their keys) (Script.gather). They are gone then
  aligns  a picture in two halves: he has to stand where they fit together (Script.align). The client sees to that, and says so
  key     the Access Key that he is to take (Script.pick). He has it until a step with `loses`
  mines   mines with a laser, until he leaves the mission: (key, how long the beam is) (mines.Mines)
  storm   it rains and thunders until the last step is over (storm.Storm)
  skiff   (key of a SpawnShip, the height and the x of the ground below it): the `help` that the level script puts on its deck comes with it
  skiffs  [(key of a SpawnShip, a place on the ground below it)]: who is to appear there in this step comes with it, all at once
  roars   (skill, after how many seconds, ...): what the first one of `stands` does meanwhile
  flees   (after how many seconds, points): and then he runs away
"""
import asyncio
import functools
import math
import random
import time

import chase
import codes
import coliseum
import combat
import contracts
import crota
import deathsingers
import zauul
import enemies
import gate
import ginunaga
import guns
import heat
import lethe
import mines
import missions
import njorun
import orbs
import powercells
import prologue
import seen
import storm
import strikes
import swordsigns
import walker

READY = 2  # Status_state of a place to capture
CLOSED, THERE, BROKEN = 1, 2, 3  # Status_state (UConst.SceneEntityStatus)
TOWER = "s4383"  # BaseModel: that of the cores of Fulminator
WEAPON = "InteractWeaponEntity"
PILLAR = "DynamicPillar"  # the client shows it only if it has seen it closed first
LOOKS = ("shapeType", "shapeArgs", "shapeOffset", "scaleVec3", "configureRBData", "customDestroyEffect", "destroyWhenBroken",
         "ignoredByMonster", "canBeExplode", "materialIDOnDestroy",
         "pos", "teleportScreenEffect")  # pos: how far a ShootTeleportEntity takes one. The client loads the ground there before
CARRY = "10008"  # SkillLiteTransformData: he carries a power cell with a shield
RETURNS = 90.0  # seconds that it lies where somebody has put it down; the time of the sword in Crota's hall (crota.RETURN_SECONDS)
CELL = "Raid1BarrierBattery"  # SunshinePrefabData, as the level script says
ACCESS, GRAB = 1000028, 41  # BuffLiteData: he has the Access Key; InteractData: "Take", the client itself asks for it at a RaidHopeKey
SHAPE = ("translation", "position", "rotation", "direction")  # what create_in_space says
# What some enemies leave for that: so their prefabs are called -> (the form, what it is while it lies there, what the button says (InteractData),
# its mark, how many hits break a thing). The Scorch Cannon, and the prism of the Nexus. The last number is ours; in the video each of the lenses
# cost about as many. The marks are as there: the one of GuideIconData for a rocket launcher, and a green one (with a hand in it there)
SNOW_CANNON = "xueqiupao"
ARMS = {SNOW_CANNON: ("102", SNOW_CANNON, 41, {"GuideUI_style": 1, "GuideUI_offset": [0, 1.5, 0]}, 1),
        "Vandal_Cannon": ("10004", "raid1huojiantong(kezhudongtuichu)", 1014, {"GuideUI_template": "Raidrocket"}, 1),
        "Strike3_Vex_Minotaur": ("10009", "LaserPrism", 70, {"GuideUI_style": 1, "GuideUI_offset": [0, 2.4, 0]}, 8)}
SPIN = [0.0, 0.0, 45.0]  # degrees a second: the beams in the tunnel of the Nexus, as in the video
GONE = -1  # for the key `sets`: it is not there any more
VOLTAGE, EVERY = 150.0, 0.5  # what a high-voltage line costs him, how often (seconds); ours, like the lid of The Pit
HOT, WARNING, WIDE = 110.0, 1.5, 6.0  # what hot ground costs him every time (100 to 130 in the video), seconds until then, metres around a spot
COOL = 3.0  # metres around the place where he comes back that never get hot
LONG = 240  # seconds, then he goes on although some of it is still there
HIDE, SHOW = 1, 2  # UConst.SceneLevelShowType
STANDS, MOVES = 0, 1  # MovingEnt_state
OFTEN = 0.1  # seconds between two places of something that moves, as the live server had it
LEAN = "MovingLevelEntity", "MovingPlatformEntity", "AttachEntityMgrEntity"  # the client has their properties from its own level script
FLAGS = ("playSoundEffect", "is3DSoundEffect", "forceNotHLOD", "customSoundEffectType", "delayHide", "onlyPhysic", "selfIsTransitionLevel",
         "coverMaterialCategory", "needVexWarning")
DECK = 8.0  # metres around a skiff: who is to appear there comes with it; ours
BELOW = 4.0  # metres around the place below a skiff (`skiffs`): who is to land there comes with it; ours
AFTER = 0.4  # seconds between two who jump down; ours
DEEP = 25.0  # so far below the lower end of a stretch he has fallen


def part(session, data, name, state):
    """A part of the map is there or not. data: the entity that says so to the client, a DungeonDataEntity."""
    session.set_attr(data, ["SceneLevelVisibleData", name], {
        **dict.fromkeys(("materialAdditionalTime", "vexWarningTime", "delayTime"), 0.0), **dict.fromkeys(FLAGS, 0), "startHideTime": time.time(),
        "state": state, "soundEffectPosition": [0.0, 0.0, 0.0], "afterPerformRealLevelName": "", "transitionalPerformLevelName": ""}, gate.PROP_AMAP)


class Script:
    """Makes the steps, from the names in the level script of a mission."""
    def __init__(self, mission, title):
        self.things, self.title = missions.script(mission), title
        self.by = {thing["Edit"].get("editName"): thing for thing in self.things.values()}
        self.keys = {name: key for key, thing in self.things.items() if (name := thing["Edit"].get("editName"))}

    def called(self, names):
        """In another form of a mission the same things have other names: {the one that the story uses: the one of this level script}."""
        names = {name: other for name, other in names.items() if other in self.by}
        self.by.update({name: self.by[other] for name, other in names.items()})
        self.keys.update({name: self.keys[other] for name, other in names.items()})

    def spot(self, name):
        return tuple(missions.place(self.by[name])) if isinstance(name, str) else name

    def back(self, name):
        return self.spot(name), math.radians(missions.turn(self.things, self.by[name]))

    def way(self, text, to, near=8, since=None, **more):
        """He goes to a place. since: where he comes back after a fall."""
        low = min(self.spot(to)[1], self.spot(since)[1] if since else math.inf)
        return {"quest": self.title, "go": text, "at": self.spot(to), "range": near, "floor": low - DEEP,
                **({"back": self.back(since)} if since else {}), **more}

    def group(self, name, *kinds):
        """Those who stand at a place: these, or who was seen there. name: or (name, place), if the level script has it where nobody can stand."""
        name, spot = name if isinstance(name, tuple) else (name, name)
        kinds = kinds or seen.crew(self.keys[name]) or [self.by[name]["PrefabID"]]
        return missions.stand(kinds, self.spot(spot), missions.turn(self.things, self.by[name]))

    def fight(self, text, *groups, **more):
        """groups: names, or (name, kind, kind, ...)."""
        return {"quest": self.title, "fight": text, "enemies": [enemy for group in groups for enemy in self.group(
            *(group if isinstance(group, tuple) else (group,)))], **more}

    def lands(self, wait, name, *crew):
        """For the key `lands`. name: a ship of the level script, or a group that it puts on the deck of one. crew: (kind, place on the ground)."""
        yaw = missions.turn(self.things, self.by[name])
        return (wait, self.keys[name] if self.by[name]["Type"] == "SpawnShip" else None, self.spot(name), yaw, [(kind, place, yaw) for kind, place in crew])

    def running(self, people):
        """People for `allies` who come from where the level script has them."""
        return [{**one, "start": tuple(missions.place(self.things[one["entityKey"]]))} for one in people]

    def people(self, script, *names):
        """names: of characters, or (name, place) for one who is somewhere else by now."""
        found = []
        for name in names:
            name, spot = name if isinstance(name, tuple) else (name, name)
            if name in self.by:
                found.append({"prefabID": self.by[name]["PrefabID"], "etsName": script, "entityKey": self.keys[name], "mapDataID": "",
                              "position": self.spot(spot), "yaw": missions.turn(self.things, self.by[name])})
        return found

    def stay(self, text, at, seconds, *lines, **more):
        return {"quest": self.title, "hold": seconds, "text": text, "at": self.spot(at), "waves": [], "lines": lines, **more}


    def smash(self, text, kind, look, *names, seconds=LONG, **more):
        """He is to destroy these things. kind: an enemy that has as much health as each of them. look: their model, a BaseModel key: the live
        server sent it, the level script does not say it."""
        return {**self.stay(text, names[0], seconds), "breaks": [(self.keys[name], self.by[name]["Type"], self.spot(name)) for name in names],
                "kind": kind, "look": look, **more}


    def gather(self, text, button, *names, **more):
        """He is to use these things, in any order. button: what the client writes there (InteractData)."""
        return {**self.stay(text, names[0], LONG), "gathers": (button, [self.keys[name] for name in names]), **more}

    def align(self, text, number, **more):
        """He is to find the place from where the two halves of a picture make one."""
        name = f"特效拼图解谜{number}"
        return {**self.stay(text, name, LONG), "aligns": self.keys[name], **more}

    def fetch(self, text, name, since, **more):
        """He is to take a power cell that is there, and carries it in the next steps, as long as they have `brings`."""
        return {**self.stay(text, name, LONG), "cell": (self.keys[name], self.by[name]["Type"], self.spot(name)), "back": self.back(since), **more}

    def sets(self, **states):
        """For the key `sets`. states: {name: Status_state, None if it has none, GONE, or a dict with other properties}."""
        return [(self.keys[name], state) for name, state in states.items()]

    def crossing(self, steps, index, pad, effect, radius=4):
        """Only the active pad is lit. Walking into it takes the team to the next step."""
        step, after = steps[index:index + 2]
        step["range"] = radius
        step.setdefault("sets", []).extend(self.sets(**{pad: {"Status_state": THERE, "GuideUI_visible": 1}, effect: None}))
        after.setdefault("sets", []).extend(self.sets(**{pad: GONE, effect: GONE}))

    def about(self, words, name, near):
        """For `sets`, too: all effects near a place whose names begin so. Many have the same name."""
        return [(key, None) for key, thing in self.things.items() if thing["Type"] == "SceneEffect" and
                (thing["Edit"].get("editName") or "").startswith(words) and math.dist(missions.place(thing), self.spot(name)) < near]

    def bursts(self, **names):
        """For the key `bursts`. names: {thing: (effect,) or (warning, hot ground, its spots, ...)}."""
        return {self.keys[name]: tuple(self.keys[one] for one in shows) for name, shows in names.items()}

    def pick(self, text, name, since, **more):
        """He is to take the Access Key."""
        return {**self.stay(text, name, LONG), "key": self.keys[name], "back": self.back(since), **more}

    def capture(self, text, name, seconds, **more):
        """He is to stand at a place so long. It takes longer if he leaves it in between."""
        return {**self.stay(text, name, LONG), "zone": (self.keys[name], seconds), "unmarked": True, **more}

    def enter(self, text, screens, terminals, halves=False, **more):
        """He is to enter a passcode (codes.py)."""
        return {**self.stay(text, terminals[0][0], LONG), "code": (screens, terminals, halves), "unmarked": True, **more}


class Materials:
    """Guild Campaign collection practice. Replace only the bundles that expired on the ground."""
    node = "guildMaterials"

    def __init__(self, session, step):
        self.session, self.total = session, step["materials"]
        self.score = 0
        x, y, z = step["at"]
        self.drops = {session.rewards.lay(missions.BUNDLE, spot): spot
                      for spot in ((x + 3, y, z), (x - 3, y, z), (x, y, z + 3), (x, y, z - 3))}
        strikes.objective(session, self.node, "Guild Campaign", "Collect parts", 0, self.total)
        self.guide()
        session.later(0.25, session.step, self.refresh)

    def guide(self):
        session = self.session
        session.end_node()
        session.start_node(prologue.NODE_TARGET_POS, session.quest, "Collect the marked parts.",
                           **prologue.target(next(iter(self.drops.values())), 2))

    def refresh(self):
        if self.session.acts.materials is not self or not self.drops:
            return
        rewards = self.session.rewards
        for uid, spot in list(self.drops.items()):
            if uid not in rewards.ground:
                del self.drops[uid]
                self.drops[rewards.lay(missions.BUNDLE, spot)] = spot
            elif (self.session.position and not self.session.crew.down
                  and math.dist(self.session.position, spot) <= 2.5):
                # Allow walking over a marked spot even if the client omits the pickup call.
                rewards.pick_up(uid)
        if self.drops:
            self.session.later(0.25, self.session.step, self.refresh)

    def pick(self, uid):
        if uid not in self.drops:
            return
        del self.drops[uid]
        self.score += 5
        strikes.progress(self.session, self.node, self.score, self.total)
        if self.drops:
            self.guide()
        else:
            self.clear()
            self.session.held()

    def clear(self):
        for uid in self.drops:
            self.session.rewards.remove(uid)
        self.drops.clear()
        self.session.set_attr(self.session.avatar_id, ["Task_taskUIControlNodes", self.node], None)
        self.session.acts.materials = None


class Acts:
    """What such a step has besides what the stories of the missions know, for a session's player."""
    def __init__(self, session):
        self.session, self.step, self.wards, self.cries, self.guards = session, {}, [], [], set()
        self.here = []  # the characters
        self.left = None  # who has fled
        self.things = {}  # what is to be shot: its health
        self.spots = {}  # and where it is
        self.intel = None
        self.materials = None
        self.intel, self.clue = {}, None  # Issakis: which weak spot the screen in each room has shown, {room: spot}; and the line about them (tabernacle.Line)
        self.issakis_extra = 0.0
        self.issakis_clock = False  # whether his clock is on the screen
        self.stage = None  # Issakis while he stands at the side (tabernacle.Stage)
        self.open, self.bears = None, {}  # the weak spot of the boss that is open, or the next of several, and how much more each takes until it breaks
        self.ride = None  # behind Radegast (chase.py)
        self.code = None  # the passcode that he is to enter (codes.py)
        self.cell, self.own, self.fell = None, None, False  # the power cell; the slot of the weapon he had; he died with it in his hands
        self.laid, self.load = None, None  # where he has put it down; what it does to whoever carries it (breakin.Load)
        self.shut = None  # the doors behind him (breakin.Shut)
        self.clock = None  # how long they have for these steps (menace.Clock)
        self.presents, self.winter_wave, self.bonus = {}, 0, 0  # Snowball gift positions, waves completed, best tier taken
        self.snow = {}  # piles near the Snowball cannons, one refill apiece
        self.cannons, self.cannon, self.mine = {}, None, None  # entity -> (key of the script, name in ARMS); the one he has, its slot
        self.scene, self.key = {}, None  # what `sets` has put there: key of the script -> entity; the Access Key that lies there
        self.zone = None  # what he captures (contracts.Point)
        self.gathers, self.aligns = {}, None  # what he is to use: entity -> key of the script; the picture that he is to put together
        self.slag = []  # what lies there or flies (orbs.Slag)
        self.carrier = self.gunner = session  # who has the power cell, and who has such a weapon (crew.py)
        self.keyed = False  # he has the Access Key
        self.gun = self.blaze = None  # that of the train, and its heatwaves
        self.hot, self.breaks = [], {}  # places that are hot; what is to be shot -> its key
        self.shock = {}  # player -> when high voltage hurts him again
        self.arena = None  # the fight in the Coliseum
        self.power = None  # the big power cells that one rolls (powercells.Power)
        self.altar, self.lamps = None, 0  # the Chalice in the Abyss and its completed stops
        self.orbs = None  # the blue orbs of Issakis's Tabernacle
        self.motraks = None  # what its eye does in this step (overload.Eye, overload.Valve)
        self.simulation = None  # the Eyes and the gaze of the Incomplete Domain (simulation.Simulation)
        self.remnants = None  # the orbs of the Legion Vault (remnants.Remnants)
        self.totems = self.darkness = None
        self.duel = None  # that with Crota
        self.rounds = None  # of Ir Yut (deathsingers.Rounds)
        self.secret = None  # the way to a hidden chest (crota.Secret, crota.Passage)
        self.room = None  # the one whose walls come closer
        self.swords = {}  # who has a sword of the step (wields): session -> its form, its entity, the slot of his own weapon
        self.data = None  # the entity that says which parts of the map are there
        self.mines, self.storm = None, None  # those of the mission (mines.Mines), and its weather (storm.Storm)

    def time(self, step):
        """Before the objective of a step is told, as the clock is seen beside it."""
        if "clock" not in step:
            self.clock = None
            return
        import menace
        self.clock = self.clock or menace.Clock(self, step["clock"])
        self.clock.arm()

    def begin(self, step):
        if "ir_yut" in self.step:
            deathsingers.clear_clock(self.session)
        if "wave" in self.step:
            import tabernacle
            tabernacle.clear_clock(self.session)
        self.stand(step)
        if step.get("issakis") == 2 and self.issakis_extra:
            step = dict(step, starts=step["starts"] + self.issakis_extra)
            if "until" in step:
                step["until"] += self.issakis_extra
        session, before, self.step, self.guards = self.session, self.step, step, set()
        if self.materials:
            self.materials.clear()
        if "materials" in step:
            self.materials = Materials(session, step)
        if "chat" in before and session.spoken == before["chat"]:  # it took too long
            session.hush()
        if self.left in session.monsters:
            session.remove_entity(self.left)
        self.left = None
        if self.ride:
            self.ride.over()
        self.ride = chase.Ride(session) if "chase" in step else None
        if self.gun:
            self.gun.over()
        self.gun = None
        if "cannon" in step:
            self.gun = guns.Shells(session, self, *step["cannon"], step["shells"]) if "shells" in step else guns.Gun(session, self, *step["cannon"])
            self.gun.begin()
        if self.blaze and self.blaze.what != step.get("heat"):
            self.blaze.leave()
            self.blaze = None
        if "heat" in step and not self.blaze:
            self.blaze = heat.Heat(self, step["heat"])
            self.blaze.begin()
        for who in list(self.swords):
            self.sheathe(who)
        if "wields" in step:
            for who in session.crew.members():
                session.later(1.0, session.step, functools.partial(self.wield, who))
        self.wards, self.cries = list(step.get("wards", ())), list(step.get("cries", ()))
        for wait, line in step.get("lines", ()):
            if wait:
                session.later(wait, session.step, lambda line=line: session.say(line))
            else:  # the step may be over in the next moment
                session.say(line)
        if "chat" in step:
            session.hush()
            session.say(step["chat"])
        if "unmarked" in step:  # the objective is only the words
            session.end_node()
            session.start_node(prologue.NODE_KILL_MONSTER, step.get("quest", session.quest), step["text"], killType=2, num=1, prefabIDs=[])
        if "turns" in step:
            session.later(step["turns"][0], session.step, functools.partial(self.reword, step["turns"][1]))
        if "message" in step:
            for one in session.crew.members():
                one.entity_call("ShowTipsByMessageID", step["message"], eid=one.avatar_id)
        if self.shut:  # before what this step sets: the next round closes the one in the middle again
            self.shut.leave()
            self.shut = None
        for key, state in step.get("sets", ()):
            self.set(key, state)
        if "charges" in before and "charges" not in step and self.power:  # it took them too long
            self.power.end()
        if "power" in step:
            self.power = powercells.Power(self, *step["power"])
        if "frees" in step and self.power:
            self.power.free(step["frees"])
        if "charges" in step and (not self.power or self.power.over):
            session.later(1.0, session.step, session.held)
        if "mines" in step and not self.mines:
            self.mines = mines.Mines(session, self, step["mines"])
        if "storm" in step and not self.storm:
            self.storm = storm.Storm(session, self)
        if self.key:  # it took him too long: without it he cannot go on
            self.take()
        if "key" in step:
            self.key = self.set(step["key"], None, **strikes.usable(GRAB, 0, None))
        for key in self.gathers.values():  # it took him too long
            self.set(key, GONE)
        button, keys = step.get("gathers", (0, ()))
        script = missions.script(session.dungeon)
        self.gathers = {self.set(key, None, **strikes.usable(button, 0, None), **(missions.shown(script[key]) if step.get("glows") else {})): key for key in keys}
        if self.aligns:
            self.unite(False)
        if "aligns" in step:
            picture = missions.script(session.dungeon)[step["aligns"]]["Property"]
            for half in (picture["leftEff"], picture["rightEff"]):
                self.set(half, None)
            self.aligns = self.set(step["aligns"], None, isFinish=False)
        self.zone = None
        if "zone" in step:
            self.claim(*step["zone"])
        if "loses" in step:
            self.lose()
        if self.code:
            self.code.remove()
        self.code = codes.Code(session, *step["code"], lethal=step.get("lethal", False), nodes=step.get("nodes", 0)) if "code" in step else None
        if self.cell and "brings" not in step:
            self.put_down()
        if session.dungeon == 360001:  # Snowball practice: the cannons stay between waves
            if not before:
                script = missions.script(session.dungeon)
                for key, thing in script.items():
                    if thing["Type"] == WEAPON and thing.get("PrefabID") == SNOW_CANNON:
                        self.weapon(script, key, SNOW_CANNON, missions.place(thing))
                barrels = [missions.place(script[key]) for key, _ in self.cannons.values()]
                for key, thing in script.items():
                    if thing["Type"] == "SnowBallPile" and any(math.dist(missions.place(thing), gun) <= 10 for gun in barrels):
                        spot = missions.place(thing)
                        eid = session.create_in_space("InteractEntity", {
                            **missions.ids(script, key), "charid": thing["Property"]["charid"],
                            "Interact_enable": 1, **strikes.usable(41, 0, None)}, spot)
                        self.snow[eid] = spot
                self.gifts(1)
            elif "fight" in before:
                self.winter_wave += 1
                if self.winter_wave in (3, 6, 9, 12):
                    self.gifts(1 + self.winter_wave // 3)
        elif "breaks" not in step:  # they are there for that. What the script gives him for some time he keeps
            self.clear(keep=self.cannon and self.lasts(self.cannon) > 0)
        if "cell" in step:
            key, cls, spot = self.kind = step["cell"]
            self.cell, self.laid = self.power_cell(spot), None
        if "shuts" in step:
            import breakin
            self.shut = breakin.Shut(self, step["shuts"])
        if "burns" in step:
            import breakin
            self.load = self.load or breakin.Load(self)
            self.load.watch()
        elif self.load:
            self.load.leave()
            self.load = None
        if "people" in step:
            for eid in self.here:
                if eid in session.guids:
                    session.remove_entity(eid)
            self.here = [eid for npc in step["people"] if (eid := session.create_character(npc, True))]
        if "allies" in step:
            session.militia.join(step["allies"])
        for wait, film, seconds in step.get("scenes", ()):
            if seconds == 0:
                session.sights.end(film)
            else:
                session.later(wait or 0.1, session.step, functools.partial(session.sights.play, film, seconds))
        session.landing = sum(len(crew) for *_, crew in step.get("lands", ())) if "fight" in step else 0
        for wait, *ship in step.get("lands", ()):
            session.later(wait, session.step, functools.partial(self.land, *ship))
        if self.data is None and any("levels" in step for step in session.story):  # long before the first part: else it stays hidden
            self.data = session.create_in_space("DungeonDataEntity", {"dungeonNo": session.dungeon}, session.position)
        self.change({key: step[key] for key in ("levels", "veils", "moves") if key in step})
        for wait, what in step.get("soon", ()):
            session.later(wait, session.step, functools.partial(self.change, what))
        self.lay(step)
        if "around" in step:
            session.reinforce(step["around"])
        if "eats" in step:
            before = set(session.helpers)
            session.reinforce(step["eats"])
            session.later(crota.EATS, session.step, functools.partial(crota.meal, session, [one for one in session.helpers if one not in before]))
        for what in {"shows", "stands"} & step.keys():
            before = set(session.helpers)
            session.reinforce(step[what])
            for monster in set(session.helpers) - before:
                enemy = session.enemies.find(monster)
                session.strikes.protect(enemy, True)
                enemy.led = what == "stands"
                if missions.is_boss([enemy.prefab_id]):
                    self.bar(monster)
        if "flees" in step and session.helpers:
            self.flee(session.enemies.find(session.helpers[0]), step)
        if "tune" in step:
            self.play(step["tune"])
        if "fight" in step and session.fight and missions.is_boss([session.enemies.find(session.fight[0]).prefab_id]):
            self.bar(session.fight[0])
        if "starts" in step and session.fight:
            boss = session.fight[0]
            session.monsters[boss] = step["starts"] * session.full[boss]
            session.set_props(boss, {"hp": session.monsters[boss]})
        if session.fight and "ir_yut" in step:
            self.rounds = deathsingers.Rounds(self)
        if session.fight and self.wards and self.wards[0][0] >= 1:
            self.guard()
        if session.fight:
            self.form(session.fight[0], step.get("looks", ()), step.get("opens"))
        self.arena = coliseum.Arena(session, self) if "arena" in step and session.fight else None
        if self.room:
            self.room.stop()
        self.room = lethe.Room(session, *step["walls"]) if "walls" in step else None
        if self.darkness:
            self.darkness.clear()
        self.darkness = crota.Darkness(self) if step.get("darkness") and session.strikes.data else None
        if self.altar and "lantern" in step:
            if self.altar.ready:
                self.altar.turn += 1  # keep the new carrier after a handoff, without charging again
            else:
                self.altar.hide()
                self.altar.back()  # stop a late fill if he ran out of time
        elif self.altar:
            if session.strikes.data and before.get("lantern") == self.altar.count and self.altar.ready:
                self.lamps += 1
                for reader in self.altar.lit:
                    reader.strikes.feats["lanterns"] += 1  # crota.feat judges them at the end
                session.set_props(session.strikes.data, {"afterActiveAltarNum": self.lamps})
            self.altar.leave()
            self.altar = None
        if "secret" in step and not self.secret:
            self.secret = crota.Secret(self, *step["secret"])
        if self.secret:
            self.secret.watch()
        if "altar" in step:
            if step["altar"][1] == 1:
                self.lamps = 0
            self.altar = crota.Altar(session, *step["altar"], step["at"])
        elif "throne" in step:
            place = missions.place(missions.script(session.dungeon)[step["podium"]["place"]])
            self.altar = crota.Throne(session, step["throne"], tuple(place))
        if self.duel and not step.keys() & {"swords", "song", "crossing", "gatekeepers", "gladsheim", "ginunaga", "njorun"}:
            self.duel.leave()
            self.duel = None
        if self.totems and "totems" in step:
            self.totems.tick()  # its timer belonged to the step before
        elif self.totems or "totems" in step:
            if self.totems:
                self.totems.clear()
            self.totems = crota.Totems(self, step["totems"]) if "totems" in step else None
        for kind, what in (("crossing", swordsigns.Signs if "altars" in step.get("crossing", ()) else deathsingers.Crossing), ("gatekeepers", deathsingers.Gatekeepers)):
            if kind in step:
                if self.duel:
                    self.duel.leave()
                self.duel = what(session, **step[kind])
        if "gladsheim" in step and session.fight:
            if self.duel:
                self.duel.leave()
            self.duel = zauul.Gladsheim(session, **step["gladsheim"])
        if "ginunaga" in step:
            if self.duel:
                self.duel.leave()
            self.duel = ginunaga.Ginunaga(session, **step["ginunaga"])
        if "njorun" in step and session.fight:
            if self.duel:
                self.duel.leave()
            self.duel = njorun.Njorun(session)
        if "orbs" in step:
            import tabernacle
            self.orbs = self.orbs or tabernacle.Orbs(self)
            self.orbs.lay(step["orbs"])
        elif self.orbs:
            self.orbs.leave()
            self.orbs = None
        if self.simulation:
            self.simulation.leave()
            self.simulation = None
        if "simulation" in step:
            import simulation
            self.simulation = simulation.Simulation(self, step["simulation"], step.get("fight") or step.get("text"))
            self.simulation.begin()
        if self.motraks:
            self.motraks.leave()
            self.motraks = None
        if step.keys() & {"base", "valve", "vents"}:
            import overload
            if "base" in step:  # its containers are like those Eyes
                self.simulation = overload.Base(self, step["base"])
                self.simulation.begin()
            else:
                self.motraks = overload.Valve(self, step["valve"]) if "valve" in step else overload.Eye(self)
                self.motraks.begin()
        if self.remnants:
            self.remnants.leave()
            self.remnants = None
        if "remnants" in step:
            import remnants
            self.remnants = remnants.Remnants(self, step["remnants"], step["remnants"].get("text"))
            self.remnants.begin()
        if "song" in step and not self.duel:
            self.duel = deathsingers.Song(session, step["song"])
        if "swords" in step:
            self.duel = self.duel or crota.Duel(session, step["swords"], step["beyond"])
            if session.fight and session.enemies.find(session.fight[0]).prefab_id == crota.BOSS:
                self.duel.face(session.fight[0])
        self.revealed = False
        if "intel" in step and step["intel"][0] not in self.intel:
            import tabernacle
            room, screen, spots = step["intel"]
            self.intel[room] = random.choice([one for one in spots if one not in self.intel.values()])
            if self.scene.get(screen) in session.guids:
                session.set_map(self.scene[screen], "partStates", {spots[self.intel[room]]: tabernacle.SHOWN})
            self.clue = self.clue or tabernacle.Line(session, tabernacle.NODE)
            self.clue.tell(tabernacle.reading(self.intel.values()))
        self.open, self.bears = step.get("core"), {}
        if "core" in step:
            self.forget()
        if "weak" in step:
            self.open = next(iter(self.intel.values()), None) or random.choice(step["weak"])
        if self.open and session.fight:
            boss = session.fight[0]
            if "weak" in step:
                spots = combat.weak_spots(session.enemies.find(boss).prefab_id)
                self.bears = {spot: spots[spot]["healthRate"] * session.full[boss] for spot in self.intel.values() or [self.open]}

            def reveal():
                if boss in session.guids and self.step is step and ("core" in step or self.bears):
                    self.revealed = True
                    for spot in list(self.bears) or [self.open]:
                        session.set_attr(boss, ["WeakSpot_weakSpotData", spot, "state"], walker.OPEN)
                    self.hint()

            session.later(2.0, session.step, reveal)
            if "wave" in step:
                import tabernacle
                tabernacle.waves(self, boss)

    def play(self, tune):
        self.session.entity_call("Audio.PlayAudioByBank", *tune, [], False, self.session.spaceno, eid=self.session.avatar_id)

    def tell(self, line):
        """A line of `wards` or `cries`, and the music that begins with it."""
        self.session.say(line)
        if line in self.step.get("tunes", ()):
            self.play(self.step["tunes"][line])

    def land(self, key, above, yaw, crew):
        """A ship brings them. Without the ship they are there at once."""
        counts = "fight" in self.step
        if not self.session.bring_all(key, above, crew, AFTER, counts, yaw):
            for one in crew:
                self.session.drop(*one, None, counts)

    def bar(self, boss):
        """His health is at the top of the screen. The client must know him first."""
        session = self.session
        if not session.enemies.find(boss).walker:  # that one does it by itself
            session.later(1.5, session.step, lambda: boss in session.guids and session.entity_call(
                "SetMonsterHpUI", walker.BAR, 0, [1], [boss.decode()], eid=session.avatar_id))

    def flee(self, enemy, step):
        """He roars and runs away. The next step need not wait until he is gone."""
        session, (wait, way) = self.session, step["flees"]
        skill, *times = step.get("roars", (None,))
        if skill in enemy.blows and enemy.blows[skill].known:
            for when in times:
                session.later(when, session.step, lambda: session.combat.strike(enemy, skill, time.monotonic()))

        def go():
            if enemy.eid in session.helpers:
                session.helpers.remove(enemy.eid)
                far = sum(math.dist(a, b) for a, b in zip([enemy.pos, *way], way))
                session.enemies.walk(enemy, [list(point) for point in way], enemies.RUN)
                asyncio.get_running_loop().call_later(
                    far / enemy.speed, lambda: enemy.eid in session.guids and session.remove_entity(enemy.eid))
        session.later(wait, session.step, go)

    def carry(self, others):
        """Those of them who are to appear on the deck of the skiff come with it. Returns the others."""
        session = self.session
        for key, spot in self.step.get("skiffs", ()):
            crew = [enemy for enemy in others if math.dist(enemy[1], spot) < BELOW]
            above = missions.script(session.dungeon).get(key, {}).get("Property", {}).get("position")
            if crew and above and session.bring_all(key, above, [enemy[:3] for enemy in crew]):
                others = [enemy for enemy in others if enemy not in crew]
        if "skiff" not in self.step:
            return others
        key, x, ground = self.step["skiff"]
        above = missions.place(missions.script(session.dungeon)[key])
        crew = [enemy for enemy in others if math.dist(enemy[1], above) < DECK]
        if crew and session.bring_all(key, above, [(prefab, (x, ground, place[2]), yaw) for prefab, place, yaw, *_ in crew], AFTER):
            return [enemy for enemy in others if enemy not in crew]
        return others

    def finished(self):
        """The last step is over."""
        if self.storm:
            self.storm.end()

    def closed(self, monster):
        """The weak spots of an enemy that are none now."""
        if self.motraks and (shut := self.motraks.closed(monster)) is not None:
            return shut
        if self.arena and monster == self.arena.beast:
            return self.arena.shut()
        if not self.open or monster not in self.session.fight[:1]:
            enemy = self.session.enemies.find(monster)
            return combat.shut(enemy.prefab_id) if enemy else ()
        return combat.weak_spots(self.session.enemies.find(monster).prefab_id).keys() - {self.open, *self.bears}

    def struck(self, monster, enemy, hit, amount, who=None):
        """What a hit costs a boss with such a weak spot. Without a hit it is something that kills him in any case."""
        if self.bonus and hit:
            amount *= 1 + self.gift_bonus("damageRatio")
        if self.motraks:
            amount = self.motraks.struck(monster, enemy, hit, amount)
        if self.remnants and hit:
            amount *= self.remnants.force(who or self.session)
        if self.stage and hit and monster == self.stage.boss:
            return 0.0
        if (soul := getattr(self.duel, "soul", None)) and soul.shuts(monster, who or self.session):
            return 0.0
        if hasattr(self.duel, "cost"):  # Zau'ul, Njorun and her tentacles
            cost = self.duel.cost(monster, hit, amount, who or self.session)
            if cost is not None:
                return cost
        elif self.duel and hit and self.duel.holds(monster):
            return 0.0
        if self.orbs and self.orbs.holds(monster, who or self.session):
            return 0.0
        if self.arena and monster == self.arena.beast and hit:
            return self.arena.struck(combat.spot(enemy.prefab_id, hit.get(combat.KEY_HIT_PART)), amount)
        if not self.open or monster not in self.session.fight[:1]:
            eye = hit and combat.EYE.get(enemy.prefab_id)
            if eye and combat.spot(enemy.prefab_id, hit.get(combat.KEY_HIT_PART)) == eye:
                return amount * (1 + combat.weak_spots(enemy.prefab_id)[eye]["hitRatio"])
            return amount
        spot = combat.spot(enemy.prefab_id, hit.get(combat.KEY_HIT_PART)) if hit else None
        if "core" in self.step:
            return amount * (1 + combat.weak_spots(enemy.prefab_id)[self.open]["hitRatio"]) if hit and spot == self.open else amount
        if self.revealed and self.bears and amount > 0 and hit and spot in self.step["weak"] and spot not in (self.open, *self.intel.values()):
            self.session.crew.wipe()
        cost, ends = 0.0, self.step["until"]
        for one in [spot] if hit else list(self.bears):
            if one in self.bears:
                self.bears[one] -= amount
                if self.bears[one] <= 0:
                    self.broken(monster, one)
                    left = ends + (self.step.get("starts", 1.0) - ends) * len(self.bears) / max(1, len(self.intel))
                    cost = self.session.monsters[monster] - left * self.session.full[monster]
        return cost

    def broken(self, monster, spot):
        """One of his weak spots is done, in any order."""
        del self.bears[spot]
        self.open = next(iter(self.bears), self.open)
        self.session.set_attr(monster, ["WeakSpot_weakSpotData", spot, "state"], walker.BROKEN)
        self.hint()

    def hint(self):
        """Which of them are to be hit. The client shows only the newest line, and that of the step is newer than what the screens have said."""
        if self.clue:
            import tabernacle
            self.clue.tell(tabernacle.targets(self.bears) if self.bears else None)

    def forget(self):
        """What the screens have shown is over."""
        if self.clue:
            self.clue.tell(None)
        self.intel, self.clue = {}, None

    def busy(self, who):
        """Whether one of the players has something in his hands."""
        return bool(self.own and self.carrier is who or self.cannon and self.gunner is who or any(one.own and one.holder is who for one in self.slag)
                    or self.gun and self.gun.busy(who))

    def brings(self, step, who):
        """Whether it counts that this player reaches the goal: a power cell has to be with him, if one of them carries it."""
        return "brings" not in step or not self.fell and not self.laid and (not self.own or self.carrier is who)

    def gift_bonus(self, name):
        """Red and green box effects. Older preparations lack the table."""
        if not self.bonus:
            return 0.0
        row = combat.table("SnowBallBoxData").get(str(self.bonus), {})
        if name == "maxhp":
            return row.get("greenParams", {}).get(name, self.bonus * 0.05)
        return row.get("redParams", {}).get(name, self.bonus * {"damageRatio": 0.25, "speedRatio": 0.1}[name])

    def gift_tier(self, tier):
        """Keep existing damage when the health cap rises. Clamp on exit."""
        if tier == self.bonus:
            return
        session = self.session
        before = session.combat.full["hp"]
        self.bonus = tier
        props = session.combat.grow()
        if tier and not session.combat.dead:
            session.combat.life["hp"] += max(0.0, session.combat.full["hp"] - before)
            props["hp"] = session.combat.life["hp"]
        session.set_props(session.avatar_id, props)

    def gifts(self, tier):
        """One tier of boxes at both bases. Tier zero removes the unclaimed ones."""
        session = self.session
        for eid in self.presents:
            if eid in session.guids:
                session.remove_entity(eid)
        self.presents.clear()
        if not tier:
            return
        script = missions.script(session.dungeon)
        for key, thing in script.items():
            if thing["Type"] != "SnowBallTreasureBox" or not (thing["Edit"].get("editName") or "").startswith(
                    (f"红方-{tier}级", f"蓝方-{tier}级")):
                continue
            spot = missions.place(thing)
            eid = session.create_in_space("InteractEntity", {
                **missions.ids(script, key), "charid": thing["Property"]["charid"],
                "Interact_enable": 1, **strikes.usable(thing["Interact"]["textMultiInteracts"], 0, None)}, spot)
            self.presents[eid] = spot

    def use(self, eid, who=None):
        """One of the players has used something. The power cell is a weapon that he holds instead of his own, and it protects those around him."""
        session, who = self.session, who or self.session
        if self.secret and self.secret.use(eid, who):
            return
        for one in self.slag:
            if eid == one.eid and not self.busy(who):
                one.take(who)
        if self.code and self.code.use(eid):
            session.later(1.5, session.step, session.held)
        if self.gun:
            if not self.gun.loads(eid, who) and not self.busy(who):
                self.gun.use(eid, who)
        if self.altar and not self.altar.ready and not self.altar.shots and not self.altar.guardian and self.step.keys() & {"altar", "throne"}:
            self.altar.use(eid, who)
        if self.duel:
            self.duel.use(eid, who)
        if self.orbs:
            self.orbs.use(eid, who)
        if self.key and eid == self.key:
            self.take()
            session.held()
        if eid in self.gathers:
            self.set(self.gathers.pop(eid), GONE)
            if not self.gathers:
                session.held()
        if eid in self.presents:
            if not who.combat.dead and who.position and math.dist(who.position, self.presents[eid]) <= 4:
                self.gift_tier(min(5, 1 + self.winter_wave // 3))
                self.gifts(0)
            return
        if eid in self.snow:
            if (self.cannon and self.gunner is who and self.cannons[self.cannon][1] == SNOW_CANNON
                    and not who.combat.dead and who.position and math.dist(who.position, self.snow[eid]) <= 4):
                ammo = who.ammo[strikes.HAND]
                size = prologue.magazine(ammo[1])[0]
                if 0 < ammo[2] < size:
                    ammo[2] = size
                    who.show_ammo(strikes.HAND)
                    del self.snow[eid]
                    session.remove_entity(eid)
            return
        if eid in self.cannons and not self.cannon and not self.busy(who) and not (self.orbs and self.orbs.full(who)):  # one of them at a time; ours
            key, arm = self.cannons[eid]
            self.gunner = who
            self.mine = strikes.arm(who, ARMS[arm][0], eid, {"belongEtsName": missions.script(session.dungeon)[key]["script"],
                                                           "entityType": WEAPON, "entityKey": key}, loaded=True)
            if self.mine:
                self.cannon = eid
                if self.orbs:
                    self.orbs.tire(who)
                who.ammo[strikes.HAND][3] = 0  # there is nothing in reserve
                who.show_ammo(strikes.HAND)
                session.set_props(eid, {"visible": False, "GuideUI_visible": 0})
                if self.lasts(eid) > 0:
                    asyncio.get_running_loop().call_later(self.lasts(eid), self.expire, eid)
        if eid == self.cell and not self.own and not any(one.own and one.holder is who for one in self.slag):
            self.drop(who)
            self.carrier = who
            key, cls, _ = self.kind
            self.own = strikes.arm(who, CARRY, eid, {"belongEtsName": missions.script(session.dungeon)[key]["script"],
                                                         "entityType": cls, "entityKey": key}, drops=True)
            self.laid = None
            if self.own:
                session.set_props(eid, {"visible": False})  # he has it in his hands
            if "cell" in self.step:
                session.held()

    def reword(self, text):
        """The same objective with other words."""
        session = self.session
        if session.node and session.acts is self:
            kind, title, _, more = session.told
            session.end_node()
            session.start_node(kind, title, text, **more)

    def solve(self, eid):
        """The client says that the two halves fit together."""
        if eid == self.aligns and "aligns" in self.step:
            self.unite(True)
            self.session.later(2.0, self.session.step, self.session.held)

    def unite(self, solved):
        """The picture is whole: the client shows that by itself. Or he has not found it in time."""
        session, eid = self.session, self.aligns
        self.aligns = None
        if solved and eid in session.guids:
            session.set_props(eid, {"isFinish": True})
        key = next(key for key, one in self.scene.items() if one == eid)
        picture = missions.script(session.dungeon)[key]["Property"]
        for one in (key, picture["leftEff"], picture["rightEff"]):
            if solved:  # its last effect is where the halves are
                asyncio.get_running_loop().call_later(1.5, lambda one=one: session.acts is self and self.set(one, GONE))
            else:
                self.set(one, GONE)

    def claim(self, key, seconds):
        """The place that he is to capture, with its mark. The client shows the bar when he is in it."""
        props = dict(unitType=3, Interact_num=1, Interact_cfgs=[], prefabShaderDataList=[], CProgress_refreshTime=time.time(),
                     GuideUI_template="Occupation", GuideUI_avatars=[one.avatar_id.decode() for one in self.session.crew.members()],
                     GuideUI_offset=[0, 1.0, 0], GuideUI_style=-1, GuideUI_visible=1, GuideUI_stamp=time.time())
        radius = contracts.RADIUS
        if key is None:  # Guild Campaign practice. Use the quest position and the same point as the Shifting Gates lesson.
            spot = self.step["at"]
            point = contracts.empty(dict(charid="s3127", effectRadius=contracts.RADIUS, imgIcon="icon_prg_occupy",
                                         needOpenUI=True, prgStyle=2, shapeLayer=1))
            eid = self.session.create_in_space("OccupyPointPVE", dict(point, **props, Status_state=READY, Status_enabled=1), spot)
        else:
            thing = missions.script(self.session.dungeon)[key]
            spot, radius = missions.place(thing), contracts.reach(thing)
            eid = self.set(key, READY, **props)
        self.zone = contracts.Point(self, eid, spot, seconds, self.session.crew, radius)
        self.session.later(0.2, self.session.step, self.hold)

    def consoles(self, step):
        """In Break In a solo player can leave the first console. With a team both must be occupied."""
        if len(self.session.crew.members()) <= 1:
            return self.near(step["at"], step["range"])
        return self.together(step["at"], step["paired"], step["range"])

    def together(self, first, second, radius):
        """Two distinct standing players, one at each location."""
        standing = [one for one in self.session.crew.standing() if one.position]
        return any(one is not other and math.dist(one.position, first) < radius and math.dist(other.position, second) < radius
                   for one in standing for other in standing)

    def near(self, spot, far):
        """Whether one of them is there."""
        return any(one.position and math.dist(one.position, spot) < far for one in self.session.crew.standing())

    def back(self):
        """Slag that has lain somewhere for a while is back where it came from."""
        for one in self.slag:
            one.tick(time.monotonic())
        if self.slag:
            self.session.later(1.0, self.session.step, self.back)

    def hold(self):
        """Whether he has it now is asked five times a second."""
        session = self.session
        if self.zone and self.zone.tick(time.monotonic()):
            session.set_props(self.zone.eid, {"Status_enabled": 0, "GuideUI_visible": 0})
            self.zone = None
            session.later(1.5, session.step, session.held)
        elif self.zone:
            session.later(0.2, session.step, self.hold)

    def set(self, key, state, **more):
        """Something of the level script is there, or changes."""
        session = self.session
        if state == GONE:  # he can be on his way out already: then the script is that of another place
            eid = self.scene.pop(key, None)
            if eid in session.guids:
                session.remove_entity(eid)
            return None
        thing = missions.script(session.dungeon)[key]
        now = {name: time.time() if value == crota.NOW else value for name, value in state.items()} if isinstance(state, dict) else {"Status_state": state, "changeStatusTime": time.time()} if state else {}
        if self.scene.get(key) in session.guids:
            session.set_props(self.scene[key], now)
        else:
            known = {name: value for name, value in thing["Property"].items() if value not in (None, "", [], {}) and name not in SHAPE
                     } if thing["Type"] not in LEAN else {}
            if thing["Type"] == "FilterDoor":  # the script does not say what lets one through
                known["canPassBuffID"] = ACCESS
            if thing["Type"] == "LaserEntity":  # beams that turn
                known.update(MovingEnt_curRot=missions.ids(missions.script(session.dungeon), key)["rotation"], MovingEnt_speed=1.0,
                             MovingEnt_rotationBeginTime=time.time(), MovingEnt_rotationPerSecond=SPIN, MovingEnt_needSyncRotate=0,
                             Status_state=THERE)
            self.scene[key] = session.create_in_space(thing["Type"], {
                **known, **missions.ids(missions.script(session.dungeon), key), **now, **more}, missions.place(thing))
        return self.scene[key]

    def take(self):
        """He has the Access Key now."""
        session, eid = self.session, self.key
        self.key = None
        if eid in session.guids:
            session.remove_entity(eid)
        for one in session.crew.members():  # the doors let all of them through; ours
            one.leviathan.buff(one.avatar_id, ACCESS)
        self.keyed = True

    def power_cell(self, spot, **more):
        key, cls, _ = self.kind
        return self.session.create_in_space(cls, {
            **missions.ids(missions.script(self.session.dungeon), key), "sunshinePrefabID": CELL,
            **strikes.usable(84, 200045, (), pickUpLiteTransformID=int(CARRY)), **more}, spot)

    def lets_go(self, who):
        """He puts the power cell down where he stands: the round button beside its card. Everybody can take it from there. Not in the air, where nobody
        would get to it: on the last ground that he had under his feet, and where his Ghost is if he has died."""
        if self.gun:
            self.gun.lets_go(who)
        if self.own and self.carrier is who:
            self.lay_cell(who.combat.ghost if who.combat.dead else who.position if who.landed else who.took_off or who.position)

    def lay_cell(self, spot):
        """It lies there. If nobody takes it for a long time, perhaps nobody can, and it is at its base again."""
        self.put_down()
        self.laid = tuple(spot or self.kind[2])
        cell = self.cell = self.power_cell(self.laid, GuideUI_visible=1, GuideUI_style=1, GuideUI_offset=[0, 1.0, 0])
        if self.laid != tuple(self.kind[2]):
            self.session.later(RETURNS, self.session.step, lambda: self.session.acts is self and self.laid and self.cell == cell and self.lay_cell(self.kind[2]))

    def put_down(self):
        """It is where it belongs, or lost."""
        session = self.session
        if self.own:
            strikes.disarm(self.carrier, CARRY, self.own)
        if self.cell in session.guids:
            session.remove_entity(self.cell)
        self.cell = self.own = self.laid = None

    def touched(self, who=None):
        """High voltage. The client says it all the time while he is in it without a power cell."""
        now, who = time.monotonic(), who or self.session
        if self.scene and now > self.shock.get(who, 0.0):
            self.shock[who] = now + EVERY
            who.combat.wound(None, VOLTAGE, None)

    def heat(self, warning, shows, *spots):
        """The ground gets hot there. spots: the areas of the level script, besides where one sees it."""
        if self.session.acts is self:
            self.set(warning, GONE)
            self.set(shows, None)
            things, first = missions.script(self.session.dungeon), not self.hot
            height = missions.place(things[shows])[1]  # some of the areas lie deep under the floor
            self.hot += [(x, height, z) for x, _, z in (missions.place(things[spot]) for spot in (shows, *spots))]
            if first:
                self.scorch()

    def scorch(self):
        """It hurts him as long as he stands on it."""
        session = self.session
        if session.acts is self and (session.crew.guests if session.crew.empty else time.monotonic() - session.last_seen < 60):
            back = (getattr(self, "step", None) or {}).get("back")
            for one in session.crew.standing():
                x, y, z = one.position
                if back and math.dist(back[0], one.position) < COOL:
                    continue
                if any(math.hypot(x - at[0], z - at[2]) < WIDE and abs(y - at[1]) < DEEP / 5 for at in self.hot):
                    one.combat.wound(None, HOT, None)
            asyncio.get_running_loop().call_later(EVERY, self.scorch)

    def leave(self, monster, arm):
        """Where an enemy with such a weapon has died it lies, if the level script has any. arm: its name in ARMS."""
        session = self.session
        script = missions.script(session.dungeon) if session.dungeon else {}
        keys = [key for key, thing in script.items() if thing["Type"] == WEAPON]
        if keys:
            taken = {key for key, _ in self.cannons.values()}
            key = next((key for key in keys if key not in taken), keys[0])
            self.weapon(script, key, arm, session.enemies.find(monster).pos)

    def weapon(self, script, key, arm, spot):
        form, looks, number, mark, _ = ARMS[arm]
        self.cannons[self.session.create_in_space(WEAPON, {
            **missions.ids(script, key), "sunshinePrefabID": looks,
            "GuideUI_visible": 1, **mark, **strikes.usable(number, 0, None, pickUpLiteTransformID=int(form))}, spot)] = key, arm

    def lasts(self, eid):
        """For how many seconds he can keep such a weapon, as the level script says, or -1."""
        return missions.script(self.session.dungeon)[self.cannons[eid][0]]["Interact"].get("pickedLifeTm", -1)

    def expire(self, eid):
        if eid == self.cannon:
            self.drop()

    def fired(self, who=None):
        """An empty one is gone, as its bullet settings (noneBulletDestroy) say."""
        who = who or self.session
        if self.cannon and self.gunner is who and who.slot == strikes.HAND and who.ammo[strikes.HAND][2] <= 0:
            asyncio.get_running_loop().call_later(1, self.expire, self.cannon)

    def drop(self, who=None):
        """He has his own weapon in his hands again. who: only if it is this player who has it."""
        if self.cannon and who in (None, self.gunner):
            eid, self.cannon = self.cannon, None
            strikes.disarm(self.gunner, ARMS[self.cannons.pop(eid)[1]][0], self.mine)
            if eid in self.session.guids:
                self.session.remove_entity(eid)

    def clear(self, keep=False):
        """None of these weapons is there any more, and no slag. keep: but the one he has."""
        mine = {self.cannon: self.cannons[self.cannon]} if keep else {}
        if not keep:
            self.drop()
        for one in self.slag:
            one.remove()
        self.slag = []
        for eid in self.cannons.keys() - mine.keys():
            if eid in self.session.guids:
                self.session.remove_entity(eid)
        self.cannons = mine
        for eid in self.snow:
            if eid in self.session.guids:
                self.session.remove_entity(eid)
        self.snow.clear()
        self.gifts(0)
        self.winter_wave = 0
        self.gift_tier(0)

    def stand(self, step):
        """Issakis at the side: he stays there as long as the steps say so."""
        place = step.get("stage")
        if self.stage and (not place or place[1] != self.stage.spot):
            self.stage.leave()
            self.stage = None
        if place:
            import tabernacle
            self.stage = self.stage or tabernacle.Stage(self, *place)
            self.stage.goes_on()

    def over(self):
        """He leaves the mission: with his own weapon, and without what he has found."""
        self.clear()
        self.stand({})
        if self.materials:
            self.materials.clear()
        if "ir_yut" in self.step:
            deathsingers.clear_clock(self.session)
        if "wave" in self.step:
            import tabernacle
            tabernacle.clear_clock(self.session)
        if self.code:
            self.code.stop()
        self.forget()
        if self.darkness:
            self.darkness.clear()
            self.darkness = None
        if self.storm:
            self.storm.over()
            self.storm = None
        if self.gun:
            self.gun.leave()
            self.gun = None
        if self.blaze:
            self.blaze.leave()
            self.blaze = None
        for who in list(self.swords):
            self.sheathe(who)
        if self.cell:
            self.put_down()
        if self.shut:
            self.shut.leave(stays=False)
            self.shut = None
        if self.load:
            self.load.leave()
            self.load = None
        if self.altar:
            self.altar.leave()
            self.altar = None
        if self.orbs:
            self.orbs.leave()
            self.orbs = None
        if self.simulation:
            self.simulation.leave()
            self.simulation = None
        if self.motraks:
            self.motraks.leave()
            self.motraks = None
        if self.remnants:
            self.remnants.leave()
            self.remnants = None
        if self.duel:
            self.duel.leave()
            self.duel = None
        self.lose()

    def lose(self):
        """The Access Key is gone."""
        if self.keyed:
            self.keyed = False
            for one in self.session.crew.members():
                one.leviathan.buff(one.avatar_id, ACCESS, 0)

    def dead(self, who=None):
        """He has died: the power cell is back at its place, and he has to get it once more. Or one of them has left."""
        who = who or self.session
        self.drop(who)
        self.sheathe(who)
        if self.altar:
            self.altar.dead(who)
        if self.secret:
            self.secret.dead(who)
        if self.duel:
            self.duel.dead(who)
        if self.orbs:
            self.orbs.dead(who)
        if self.gun:
            self.gun.dead(who)
        if self.room and who is self.session:
            self.room.dead()
        for one in self.slag:
            if one.own and one.holder is who:
                one.lie(one.home)
        if self.load:
            self.load.dead(who)
        if self.own and self.carrier is who:
            if self.load and any(one is not who for one in self.session.crew.standing()):
                self.lets_go(who)  # the others can take it from there
            else:
                self.put_down()
                self.fell = True

    def revived(self, who=None):
        who = who or self.session
        if self.ride and who is self.session:
            self.ride.revived()
        if self.room and who is self.session:
            self.room.revived()
        if "wields" in self.step:
            self.session.later(1.0, self.session.step, functools.partial(self.wield, who))
        if self.fell and self.carrier is who:
            self.fell = False
            story, step = self.session.story, self.session.step
            self.session.next_step(max(number for number in range(step) if "cell" in story[number]))

    def form(self, monster, looks, opens):
        """An enemy that one does not see at first, and that has no body to hit."""
        session = self.session
        for wait, state in looks:
            session.later(wait, session.step, functools.partial(self.look, monster, state))
        if opens:
            session.later(opens[0], session.step, functools.partial(self.unlock, monster, opens[1]))

    def wield(self, who):
        """He has the sword of the step in his hands."""
        if who in self.swords or who.combat.dead or "wields" not in self.step:
            return
        if self.session.acts is not self or who not in self.session.crew.members():  # he has left since
            return
        session, (form, key) = self.session, self.step["wields"]
        script = missions.script(session.dungeon)
        orb = session.create_in_space(script[key]["Type"], {**missions.ids(script, key), "visible": False}, missions.place(script[key]))
        own = strikes.arm(who, form, orb, {"belongEtsName": script[key]["script"], "entityType": script[key]["Type"], "entityKey": key}, loaded=True)
        if own:
            self.swords[who] = form, orb, own
        else:
            session.remove_entity(orb)

    def sheathe(self, who):
        """He has his own weapon again."""
        if who in self.swords:
            form, orb, own = self.swords.pop(who)
            strikes.disarm(who, form, own)
            if orb in self.session.guids:
                self.session.remove_entity(orb)

    def look(self, monster, state):
        """An enemy gets a combat state (NonPlayerCombatStateComponent): it is in it at once, without a way there."""
        if monster in self.session.monsters:
            self.session.set_props(monster, {"CombatState_curState": state, "CombatState_curStatePhase": walker.LIES_DOWN})

    def unlock(self, monster, names):
        """The client gives a weak spot a shape that can be hit only while it is open (MonsterWeakSpotCollider.AddCollisionBone)."""
        if monster in self.session.monsters:
            for name in names:
                self.session.set_attr(monster, ["WeakSpot_weakSpotData", name, "state"], walker.OPEN)

    def toughness(self, step):
        """The health of what he is to shoot: as an enemy of that kind, but not more than the tables give to a mechanism of this level. An elite
        has four to eight times that, and a weapon seemed to do nothing."""
        scene, level = self.session.combat.scene, self.session.combat.level
        return min(combat.health(step["kind"], scene, level), combat.growth(level).get("mechanismsHp") or math.inf)

    def lay(self, step):
        """What he is to shoot. Things that he did not get before are gone."""
        session = self.session
        for eid in self.things:
            session.remove_entity(eid)
        self.things = {}
        self.breaks.clear()
        self.spots.clear()
        script = missions.script(session.dungeon)
        for key, cls, spot in step.get("breaks", ()):
            health = self.toughness(step)
            known = {name: value for name, value in script[key]["Property"].items() if name in LOOKS}
            # What the level script wants it to look like in a certain state. The client compares the numbers (StatusComponent.DoStateChangeLogic)
            shows = [state["Property"] for state in script[key].get("Status", {}).get("stateToLogicList", ())] if step.get("glows") else []
            if shows:
                known["Status_stateToLogicList"] = shows
            eid = session.create_in_space(cls, {**missions.ids(script, key), **known, "charid": step["look"],
                                                "Status_state": shows[0]["logicStateID"] if shows else CLOSED if cls == PILLAR else THERE,
                                                "maxhp": health, "hp": health, "camp": 3}, spot)
            self.things[eid] = health
            self.spots[eid] = spot
            self.breaks[eid] = key
            if cls == PILLAR:
                session.later(3.0, session.step, lambda eid=eid: eid in self.things and session.set_props(eid, {"Status_state": THERE}))

    def hit(self, thing, damage, who=None, place=None):
        """Whether the player has hit such a thing. damage: a function, or None for an ability: that is enough. place: where, for the number that
        he sees there."""
        if self.altar and self.altar.shot(thing, who or self.session):
            return True
        if self.mines and self.mines.explode(thing) or isinstance(self.duel, deathsingers.Song) and self.duel.shot(thing):
            return True
        if thing not in self.things:
            return False
        session = self.session
        if damage and self.cannon and self.gunner is (who or session):
            cost = self.toughness(self.step) / ARMS[self.cannons[self.cannon][1]][4] + 1.0
        else:
            cost = damage(self.step["kind"]) if damage else self.things[thing]
        if place and 0 < cost < math.inf:
            (who or session).entity_call("Behavior.ShowDamageHintList", [[thing.decode(), {
                prologue.KEY_HIT_POS: place, prologue.KEY_HIT_WEAK: False, prologue.KEY_HIT_RATIO: 1.0, prologue.KEY_SOURCE_TYPE: 1,
                prologue.KEY_ELEMENT_TYPE: 0, prologue.KEY_IS_KILLED: False}, cost]], eid=(who or session).avatar_id)
        health = self.things[thing] = self.things[thing] - cost
        if health > 0:
            session.set_props(thing, {"hp": health})
        else:
            del self.things[thing]
            self.spots.pop(thing, None)
            session.set_props(thing, {"hp": 0.0, "Status_state": BROKEN})
            shows = self.step.get("bursts", {}).get(self.breaks.pop(thing, None))
            if shows:
                self.set(shows[0], None)
                if len(shows) > 1:
                    asyncio.get_running_loop().call_later(WARNING, self.heat, *shows)
            if self.step["look"] != TOWER:  # that one stands there broken
                asyncio.get_running_loop().call_later(3, session.remove_entity, thing)
            if not self.things:
                session.later(1.0, session.step, session.held)
        return True

    def change(self, what):
        """What is there from now on, and what is not."""
        for key, state in what.get("sets", ()):
            self.set(key, state)
        self.show(what.get("levels", ()))
        self.show(what.get("veils", ()), HIDE)
        for key, _ in what.get("moves", ()):
            self.move(key)

    def move(self, key):
        """Something goes to the last place that the level script has for it. The client follows the places that the server sends."""
        session, thing, eid = self.session, missions.script(self.session.dungeon)[key], self.scene.get(key)
        start, goal, seconds = missions.place(thing), thing["MovingEnt"]["destPositions"][-1]["Property"]["pos"], thing["MovingEnt"]["moveTotalTime"]
        yaw, begin = math.radians(missions.turn(missions.script(session.dungeon), thing)), time.monotonic()
        if eid not in session.guids:
            return
        session.set_props(eid, {"MovingEnt_state": MOVES, "MovingEnt_curMovingDestPos": list(goal)})

        def go():
            if session.acts is not self or eid not in session.guids:
                return
            part = min(1.0, (time.monotonic() - begin) / max(seconds, OFTEN))
            spot = tuple(a + (b - a) * part for a, b in zip(start, goal))
            session.call("update_aoi_info", gate.pb_field(1, enemies.position_info(
                session.guids[eid], spot, yaw, math.dist(start, goal) / max(seconds, OFTEN) if part < 1 else 0.0)), quiet=True)
            if part < 1:
                asyncio.get_running_loop().call_later(OFTEN, go)
            else:
                session.set_props(eid, {"MovingEnt_curMovingDestPos": [], "MovingEnt_state": STANDS})

        go()

    def show(self, levels, state=SHOW):
        """The live server did this for the stones of Ikora's mission. Most fields are about how a part appears: with 0 it is simply there."""
        for name in levels:
            part(self.session, self.data, name, state)

    def guard(self):
        """Others come, and protect him."""
        if "ir_yut" in self.step:
            deathsingers.tell(self.session, deathsingers.SHADES)
        _, others, line = self.wards.pop(0)
        self.session.strikes.protect(self.session.enemies.find(self.session.fight[0]), True)
        before = set(self.session.helpers)
        self.session.reinforce(others)
        self.guards = {one for one in set(self.session.helpers) - before
                       if "keeper" not in self.step or self.step["keeper"] in self.session.enemies.find(one).prefab_id}
        for one in self.guards if "forms" in self.step else ():
            self.form(one, *self.step["forms"].get(self.session.enemies.find(one).prefab_id, ((), None)))
        if line:
            self.tell(line)

    def hurt(self, monster, hp):
        """The first enemy of a fight has only so much health left. Returns how much he keeps."""
        session = self.session
        if self.arena and monster in session.fight:
            self.arena.hurt(monster, hp)
        if monster not in session.fight[:1] or not self.step.keys() & {"until", "wards", "cries"}:
            return hp
        full = session.full[monster]
        while self.cries and hp <= self.cries[0][0] * full:
            self.tell(self.cries.pop(0)[1])
        if self.wards and hp <= self.wards[0][0] * full:
            hp = self.wards[0][0] * full
            self.guard()
        elif "until" in self.step and hp <= self.step["until"] * full:
            hp = self.step["until"] * full
            session.strikes.protect(session.enemies.find(monster), True)
            self.left = monster
            session.later(1.5, session.step, session.held)
        return hp

    def gone(self, monster):
        """An enemy is dead."""
        if "ir_yut" in self.step and monster in self.session.fight[:1]:
            deathsingers.clear_clock(self.session)
        if "wave" in self.step and monster in self.session.fight[:1]:
            import tabernacle
            tabernacle.clear_clock(self.session)
        if self.arena:
            self.arena.gone(monster)
        enemy = self.session.enemies.find(monster)
        if self.altar:
            self.altar.died(monster)
        if self.altar and monster == self.altar.guardian and "altar" in self.step:
            self.altar.guardian = None
            if not self.altar.shots:
                self.session.later(1.5, self.session.step, self.altar.complete)
        if self.duel and enemy:
            self.duel.gone(enemy)
        if self.gun and enemy:
            self.gun.gone(enemy)
        if self.simulation and enemy:
            self.simulation.gone(enemy)
        for arm in ARMS:
            if enemy and arm in enemy.prefab_id:
                self.leave(monster, arm)
        if enemy and any(kind in enemy.prefab_id for kind in self.step.get("slag", ())):
            self.slag.append(orbs.Slag(self.session, 0, tuple(enemy.pos), lambda thing: self.hit(thing, None)))
            self.slag[-1].spots = self.spots
            self.session.later(1.0, self.session.step, self.back)
        if monster in self.guards:
            self.guards.discard(monster)
            if not self.guards and self.session.fight:
                if "ir_yut" in self.step:
                    self.rounds.shield()
                else:
                    self.session.strikes.protect(self.session.enemies.find(self.session.fight[0]), False)
