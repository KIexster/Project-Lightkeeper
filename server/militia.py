"""The soldiers of Haven at the square of the first mission (docs/prologue.md, "The militia"), and the guerrillas of "Surrounded" (rescue.py). They aim
at the Fallen and shoot in bursts. Nobody can hurt them, and their bullets cost nothing: the fight is the player's."""
import math
import random
import time

import combat
import enemies

# The level script: NpcPrefab -> its post
POSTS = {"n2224": (-532.3, 101.0, 713.6), "n2225": (-524.9, 101.2, 720.9), "n2226": (-521.2, 103.5, 726.0),
         "n2227": (-525.1, 101.2, 717.2), "n2228": (-529.1, 101.2, 715.5)}
GUNMAN = "Common_NPC_Guerrilla_RedSea"  # MonsterPrefab: it has the skill that all the militia shoot with, and their rifle
GIVES_WAY = {"n2227": (-521.6, 100.2, 703.6), "n2228": (-514.9, 100.2, 703.4)}  # these two run back to the steps when the Fallen come; from the recording
BACKWARDS = 4.7  # metres a second: runspeed and backSpeedRatio of BaseModel, in a fight
REST = (0.8, 2.5)  # seconds between two bursts; ours
BURSTS = (4, 7)  # until the rifle is empty; ours
ANIM, ANIM_END = 44, 45  # StateCmdType
NEAR = 45.0  # metres: in a mission whose steps have `allies`, they leave alone whoever is farther away; ours
DECOYS = 0.5  # how many bursts of an enemy go to such an ally who is nearer than the player; ours
RELOAD, RELOADS = 90010, 9.7  # MonsterShowAnimationData: he kneels down, reloads and gets up again; seconds


class Soldier:
    def __init__(self, eid, position, way=None, key=None, yaw=None):
        self.eid, self.pos, self.target = eid, position, None
        self.key, self.yaw = key, yaw  # for an ally of a mission: who he is in the level script, and where he looks without an enemy
        self.goes, self.way = False, way  # whether he runs, and where to
        self.shoots, self.shot, self.shots = 0.0, 0, 0  # when the next shot is, and which one of a burst
        self.bursts, self.kneels = random.randint(*BURSTS), None  # how many are left; until when he reloads


class Militia:
    def __init__(self, session):
        self.session, self.soldiers = session, []

    def forget(self):
        """The player travels. The client drops them by itself."""
        self.soldiers = []

    def come(self):
        if self.soldiers:
            return
        rifle = combat.table("BasePrefab/NpcPrefab")[next(iter(POSTS))]["weaponIDList"][0]
        for name, place in POSTS.items():
            self.soldiers.append(Soldier(self.session.create_person(name, place, free=True, Weapon_weapons={
                rifle: {"weaponID": rifle, "isShow": True, "attachBone": "", "exoticResonance": {}}}), place, GIVES_WAY.get(name)))

    def join(self, allies):
        """Those who fight at the player's side from here on (`allies` of courses.py), instead of those before. Who is there already runs to his new
        place."""
        coming = {npc["entityKey"]: npc for npc in allies}
        known = {soldier.key: soldier for soldier in self.soldiers if soldier.key in coming and math.dist(soldier.pos, coming[soldier.key]["position"]) < NEAR}
        for soldier in [soldier for soldier in self.soldiers if soldier.key not in known]:
            self.soldiers.remove(soldier)
            if soldier.eid in self.session.guids:
                self.session.remove_entity(soldier.eid)
        for key, npc in coming.items():
            place, prefab = npc["position"], combat.table("BasePrefab/NpcPrefab").get(npc["prefabID"])
            if key in known:
                soldier = known[key]
                soldier.yaw = npc["yaw"]
                soldier.way = place if math.dist(soldier.pos, place) > 0.5 else None
            elif prefab:
                arms = {weapon: {"weaponID": weapon, "isShow": True, "attachBone": "", "exoticResonance": {}} for weapon in prefab.get("weaponIDList", ())[:1]}
                start = npc.get("start", place)
                self.soldiers.append(Soldier(self.session.create_person(
                    npc["prefabID"], start, npc["yaw"], free=True, belongEtsName=npc["etsName"], entityKey=key, Weapon_weapons=arms),
                    start, None if start == place else place, key, npc["yaw"]))

    def decoy(self, enemy, away):
        """The ally at whom an enemy fires its next burst instead of at the player, who is so far away from it, or None."""
        near = [soldier for soldier in self.soldiers if soldier.key and math.dist(soldier.pos, enemy.pos) < min(away, NEAR)]
        return random.choice(near).eid.decode() if near and random.random() < DECOYS else None

    def tick(self, now):
        """Ten times a second. Returns the PositionInfo of those that move."""
        moved = []
        there = [e for e in self.session.enemies.alive() if not e.arrival] if self.soldiers else []
        fight = self.session.combat
        gun = there and combat.gun(GUNMAN, fight.scene, fight.level)
        for soldier in self.soldiers:
            if soldier.kneels:
                if now < soldier.kneels:
                    continue
                self.stand(soldier)
            enemy = min(there, key=lambda e: math.dist(e.pos, soldier.pos), default=None)
            if soldier.key:  # an ally of a mission
                if enemy and math.dist(enemy.pos, soldier.pos) > NEAR:
                    enemy = None
                if soldier.target and not enemy:
                    self.session.set_props(soldier.eid, {"targetID": "", "faceType": enemies.FACE_DIRECTION, "focusDir": math.radians(soldier.yaw)})
            if enemy and enemy.eid != soldier.target:
                self.session.set_props(soldier.eid, {"faceType": enemies.FACE_ENTITY, "targetID": enemy.eid.decode()})
                soldier.shoots = now + random.uniform(*REST)
            soldier.target = enemy and enemy.eid
            if soldier.key and (soldier.way or soldier.goes):
                moved.append(self.go(soldier))
                continue
            if soldier.way and (enemy or soldier.goes):
                moved.append(self.give_way(soldier))
            if enemy and gun and now > soldier.shoots:
                if soldier.bursts or soldier.goes:
                    self.shoot(soldier, gun, now)
                else:
                    self.kneel(soldier, now)
        return moved

    def kneel(self, soldier, now):
        """His rifle is empty."""
        soldier.kneels, soldier.bursts = now + RELOADS, random.randint(*BURSTS)
        self.session.entity_call("State.HandleFromRPC", ANIM, {"nonPlayerShowID": RELOAD, "enterTimeStamp": time.time()}, eid=soldier.eid)

    def stand(self, soldier):
        soldier.kneels = None
        self.session.entity_call("State.HandleFromRPC", ANIM_END, {}, eid=soldier.eid)

    def go(self, soldier):
        """An ally runs to his new place. He shoots again when he is there."""
        if not soldier.goes:
            self.session.set_props(soldier.eid, {"faceType": enemies.FACE_WAY})
        moved = self.give_way(soldier, enemies.direction(soldier.pos, soldier.way))
        if not soldier.goes:
            soldier.target = None
            self.session.set_props(soldier.eid, {"targetID": "", "faceType": enemies.FACE_DIRECTION, "focusDir": math.radians(soldier.yaw)})
        return moved

    def give_way(self, soldier, yaw=None):
        """He runs backwards, with his eyes and his gun on the enemy. yaw: where he looks instead."""
        away = math.dist(soldier.pos, soldier.way)
        if yaw is None:
            yaw = enemies.direction(soldier.way, soldier.pos)
        if not soldier.goes:
            soldier.goes = True
            self.session.set_props(soldier.eid, {"Behavior_posture": enemies.RUN})
            self.session.entity_call("State.HandleFromRPC", enemies.MOVE_NORMAL, {
                "exArgs": {"path": [list(soldier.way)]}, "moveMode": "Chase"}, eid=soldier.eid)
        share = min(BACKWARDS * enemies.STEP / (away or 1.0), 1.0)
        soldier.pos = [a + (b - a) * share for a, b in zip(soldier.pos, soldier.way)]
        if share == 1.0:
            soldier.goes, soldier.way = False, None
            self.session.entity_call("State.HandleFromRPC", enemies.IDLE, {}, eid=soldier.eid)
        return enemies.position_info(self.session.guids[soldier.eid], soldier.pos, yaw, BACKWARDS)

    def shoot(self, soldier, gun, now):
        if soldier.shot >= soldier.shots:
            soldier.shot, soldier.shots = 0, random.randint(*gun.burst)
        soldier.shot += 1
        soldier.shoots = now + (gun.interval[0] if soldier.shot < soldier.shots else random.uniform(*REST))
        if soldier.shot == soldier.shots:
            soldier.bursts = max(soldier.bursts - 1, 0)
        self.session.combat.show_shot(soldier, gun, soldier.target.decode())
