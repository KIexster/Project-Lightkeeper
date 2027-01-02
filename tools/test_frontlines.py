"""The Front Lines (server/frontlines.py) without the game: python -I tools/test_frontlines.py. Needs your own runtime/tables and runtime/levels."""
import asyncio
import math
import os
import re
import sys
import types
import unittest
from unittest.mock import patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
import combat  # noqa: E402
import diaries  # noqa: E402
import enemies  # noqa: E402
import fights  # noqa: E402
import frontlines  # noqa: E402
import frontmines  # noqa: E402
import frontbatteries  # noqa: E402
import fronttasks  # noqa: E402
import hotfix  # noqa: E402
import rewards  # noqa: E402
import steps  # noqa: E402
import strikes  # noqa: E402

STATION, KEY = 100202, 5000003  # an area of Jiangshi; the item Front Lines Keycode
READY = bool(frontlines.scripts()) and all(steps.level(script) for script in frontlines.scripts())


def carry(session):
    """If there is a battery for him: takes it to the barrier."""
    things = getattr(session.frontlines.front.task, "batteries", None)
    if things and things.spot and not things.holder and session in things.shown:
        session.position = things.spot
        session.frontlines.use(things.shown[session][1])
        assert things.holder is session
        session.position = things.place(things.socket)
        session.frontlines.use(things.walls[session][2])
        assert things.holder is None


class Alone(unittest.TestCase):
    """One player and what his client has."""
    def setUp(self):
        self.session = simfight.session()
        self.session.spaceno, self.session.space_id = STATION, "space"
        self.session.filled = "space"
        self.world, self.given, self.gone, self.made, self.spots = {}, [], [], {}, {}
        self.session.set_attr, self.session.set_props = self.set_attr, self.set_props
        self.session.create_in_space = self.create
        self.session.remove_entity = self.gone.append
        self.session.enemies.come = self.come
        self.session.enemies.walk = lambda enemy, way, *rest: setattr(enemy, "pos", list(way[-1]))
        self.session.rewards.give = lambda *rewards, **more: self.given.extend(rewards)
        self.session.later = lambda *args: None
        self.session.rewards.put = lambda *args: None  # he has no bags here
        self.numbers = iter(range(10 ** 6))
        self.mine = self.session.frontlines
        self.session.conditions.unlocked = lambda number: True
        self.mine.arrive()

    # ---- the client ----
    def create(self, cls, props, position, eid=None):
        eid = f"{cls}{next(self.numbers)}".encode()
        self.made[eid] = self.world[eid] = props
        self.spots[eid] = position
        return eid

    def set_attr(self, eid, path, value, *rest):
        where = self.world.setdefault(eid, {})
        for part in path[:-1]:
            where = where.setdefault(part, {})
        if isinstance(where, list):
            self.assertIn(path[-1], range(len(where) + (value is not None)))
            where[path[-1]:path[-1] + 1] = [] if value is None else [value]
        elif value is None:
            del where[path[-1]]  # what is not there is an error for the client
        else:
            where[path[-1]] = value

    def set_props(self, eid, props):
        self.world.setdefault(eid, {}).update(props)

    def come(self, name, prefabs, point, yaw, arrival, props):
        class Group:
            members, guests = [], []
        group = Group()
        group.members = [type("Enemy", (), {"eid": f"enemy{next(self.numbers)}".encode(), "prefab_id": prefab, "pos": list(point), "parts": (), "way": [], "least": 0.0, "immune": False})()
                         for prefab in prefabs]
        group.points, group.props = [list(point)], props
        for known in (self.session.monsters, self.session.full):
            known.update({enemy.eid: 100.0 for enemy in group.members})
        self.session.enemies.groups.append(group)
        return group

    @property
    def info(self):
        return self.world[self.mine.data]["flashEventInfo"]

    # ---- the player ----
    def wait(self, seconds=1.0):
        simfight.clock[0] += seconds
        self.mine.tick(simfight.clock[0])

    def go(self, number=None, off=0.0):
        x, y, z = frontlines.event(number or self.mine.number)["position"]
        self.session.position = (x + off, y, z)
        self.wait()

    def win(self):
        """He defeats everybody, and does what else there is to do. Returns how many there were."""
        dead, number = 0, self.mine.number
        for _ in range(200):
            if self.mine.number != number:
                return dead
            for enemy in self.mine.alive():
                if not enemy.immune:
                    self.session.monsters[enemy.eid] = enemy.least
                    dead += not enemy.least
            if task := self.mine.front.task:
                if task.place:
                    self.session.position = task.place.spot
                for eid in list(getattr(task, "targets", {}).get(self.session, (0, ()))[1]):
                    self.mine.hit(eid)
                carry(self.session)
            self.wait()
        self.fail(f"{frontlines.event(number)['etsName']} never ends")

    def to_the_boss(self):
        for _ in range(3):
            self.go()
            self.win()
            self.wait(frontlines.PAUSE + 1)


@unittest.skipUnless(READY, "FlashEventData or its level scripts are missing: run Prepare again")
class Round(Alone):
    def test_festival_routes(self):
        played = 0
        for space, route in frontlines.BLOOMING.items():
            with self.subTest(space=space):
                area = frontlines.bubbles()[space]
                self.assertTrue(all(frontlines.event(n)["etsName"] in frontlines.scripts(prepare=True) for n in route))
                if not all(steps.level(frontlines.event(n)["etsName"]) for n in route):
                    self.assertFalse(list(frontlines.openings(route[0])))
                    continue
                self.assertTrue(frontlines.blooming(space))
                played += 1
                self.session.spaceno = space
                self.mine.opening = dict(frontlines.openings())[route[0]]
                self.mine.arrive()
                for number in route:
                    self.assertEqual(self.mine.number, number)
                    self.go()
                    self.assertGreater(self.win(), 0)
                    if number != route[-1]:
                        self.wait(frontlines.PAUSE + 1)
                self.assertEqual(self.info["stage"], frontlines.BOSS_END)
                eid, = [eid for eid, (number, _) in self.mine.boxes.items() if number == route[-1]]
                self.session.avatar["items"] = {str(KEY): 1}
                choice = "default" if space == STATION else frontlines.FREE
                self.session.cs_SetFEReward(eid, choice)
                self.given.clear()
                self.mine.use(eid)
                self.mine.use(eid)
                self.assertEqual(self.given, [frontlines.prizes(route[-1])[choice]["rewardID"]])
                self.assertEqual(self.session.avatar["items"].get(str(KEY), 0), int(choice == frontlines.FREE))
                self.wait(area["advancedEventCD"] + 1)
                self.assertEqual(self.mine.number, area["normalEventGroups"][0][0])
        if not played:
            self.skipTest("Prepare the festival levels first")

    def test_incomplete_festival(self):
        with patch.object(frontlines, "waves", return_value=[]):
            self.assertFalse(list(frontlines.openings(frontlines.BLOOMING[STATION][0])))
            self.assertTrue(list(frontlines.openings(frontlines.bubbles()[STATION]["normalEventGroups"][0][0])))

    def test_three_fights_and_a_boss(self):
        area = frontlines.bubbles()[STATION]
        order = []
        for _ in range(3):
            order.append(self.mine.number)
            self.assertEqual([*self.info["events"]], [self.mine.number])
            self.go()
            self.assertGreater(self.win(), 3)
            self.assertFalse(self.info["events"])
            self.wait(frontlines.PAUSE + 1)
        self.assertEqual(order, area["normalEventGroups"][0])
        self.assertEqual((self.info["progress"], self.info["stage"], self.mine.number), (3, frontlines.BOSS_START, area["advancedEventIDs"][0]))
        self.go()
        self.win()
        self.assertEqual(self.info["stage"], frontlines.BOSS_END)
        self.wait(area["advancedEventCD"] - 5)
        self.assertIsNone(self.mine.number)
        self.wait(10)
        self.assertEqual((self.info["progress"], self.info["stage"], self.mine.number),
                         (0, frontlines.PLAYING, area["normalEventGroups"][1][0]))

    def test_the_boss_ends_it(self):
        """When he is dead the others are gone, too."""
        self.to_the_boss()
        self.go()
        boss = self.mine.crowds[0].members[0]
        self.assertTrue(boss.prefab_id.endswith("_Boss"), boss.prefab_id)
        self.session.monsters[boss.eid] = 0
        self.wait()
        self.assertIsNone(self.mine.number)
        self.assertEqual(self.mine.alive(), [])

    @property
    def shown(self):
        return self.world[self.session.avatar_id].get("Gameplay_gameplayID", 0)

    def test_what_the_chest_looks_up(self):
        """The number of the boss is there with him and with his chest, and gone when he is given up, when the chest is gone, and after a travel."""
        self.to_the_boss()
        self.assertEqual(self.shown, 0)
        self.go()
        boss = self.mine.number
        self.assertEqual(self.shown, boss)
        self.go(off=10000)
        self.assertEqual((self.mine.joined, self.shown), (False, 0))
        for leave in (lambda: self.wait(frontlines.STAYS * 3 + 1), lambda: self.mine.arrive()):
            self.setUp()
            self.to_the_boss()
            self.go()
            self.win()
            self.assertEqual(self.shown, boss)
            eid = next(eid for eid, (number, _) in self.mine.boxes.items() if number == boss)
            self.mine.chosen[eid] = "aoe"
            self.session.cs_NeedUseSPB(eid, 2)
            leave()
            self.assertEqual((self.shown, self.mine.chosen, self.session.rewards.times), (0, {}, {}))

    def test_a_strike_has_its_own_number(self):
        """He looks for a team while the boss is there: the number is that of the strike until he has stopped."""
        self.to_the_boss()
        self.go()
        boss, self.session.strikes.gameplay = self.mine.number, 1503202
        self.set_props(self.session.avatar_id, {"Gameplay_gameplayID": 1503202})
        self.wait()
        self.assertEqual(self.shown, 1503202)
        self.session.strikes.gameplay = None
        self.wait()
        self.assertEqual(self.shown, boss)

    def test_after_a_strike(self):
        """He has played one before, and its plan is through."""
        looks = self.session.strikes
        looks.plan, looks.until = iter(()), 0.0
        self.to_the_boss()
        self.go()
        self.assertEqual(self.shown, 0)
        looks.until = frontlines.math.inf  # Strikes.tick
        self.wait()
        self.assertEqual(self.shown, self.mine.number)

    def test_a_search_has_its_own_number(self):
        """The same with a real search, which has no strike yet. He walks away from the boss meanwhile, or stays; then he stops looking."""
        for off, after in ((10000, 0), (0, None)):
            with self.subTest(off=off):
                self.setUp()
                self.to_the_boss()
                self.go()
                boss, looks = self.mine.number, self.session.strikes
                looks.plan = looks.search(1503202, [1503202])
                next(looks.plan)
                self.go(off=off)
                self.assertEqual((looks.gameplay, self.shown), (None, 1503202))
                looks.match(0)
                self.wait()
                self.assertEqual((looks.party, self.shown), (None, boss if after is None else after))

    multiple = None

    def boss_chest(self, keys, kind, level=60):
        self.session.avatar["items"] = {str(KEY): keys}
        self.session.conditions.unlocked = lambda number: level >= 46
        self.to_the_boss()
        self.go()
        number = self.mine.number
        self.win()
        eid, = [eid for eid, (one, _) in self.mine.boxes.items() if one == number]
        self.assertEqual(self.made[eid]["gameplayRewardType"], "FlashEvent")
        self.given.clear()
        if self.multiple:
            number, item, owned = self.multiple
            self.session.avatar["items"][str(item)] = owned
            self.session.cs_NeedUseSPB(eid, number)
        if kind:
            self.session.cs_SetFEReward(eid, kind)
        self.mine.use(eid)
        self.mine.use(eid)  # it is empty
        return self.given, self.session.avatar["items"].get(str(KEY), 0)

    def test_chest_receipts(self):
        for area, keys, choice, receipt in (
                (100202, 1, "aoe", "shandian_key"),
                (100202, 1, None, "Destination_flash_no_cost"),
                (100301, 1, "aoe", "Destination2_shandian_key"),
                (100301, 0, "aoe", "Destination2_flash_no_cost")):
            with self.subTest(area=area, keys=keys, choice=choice):
                self.mine.leave()
                self.session.spaceno = area
                self.session.conditions.unlocked = lambda number: True
                self.mine.arrive()
                self.session.avatar["received"] = {}
                self.boss_chest(keys, choice)
                self.assertEqual(self.session.avatar["received"], {receipt: 1})
                self.assertEqual(self.session.handbook.count(120097), 1)

    @unittest.skipUnless(93037 in diaries.pages(), "Prepare RoleStoryCtrlData first")
    def test_rift_diary(self):
        s = self.session
        diary = s.handbook.diaries
        s.set_props(s.avatar_id, diary.props())
        self.boss_chest(1, "aoe")
        self.assertEqual(diary.listening[93037], 0)
        for count, keys in enumerate((1, 0, 1), 1):
            self.mine.leave()
            s.spaceno = 100301
            self.mine.arrive()
            if count == 2:
                self.multiple = 3, rewards.TIMES[3][1], 1
            self.boss_chest(keys, "aoe")
            self.multiple = None
            if count < 3:
                self.assertEqual(diary.listening[93037], count)
        self.assertIn(30308, diary.records)

    def test_a_chest_with_a_key(self):
        self.assertEqual(self.boss_chest(2, "aoe"), (["shandian_JS_key_baozha"], 1))

    def test_a_chest_without_a_key(self):
        self.assertEqual(self.boss_chest(0, "aoe"), (["shandian_JS_normal"], 0))

    def test_a_chest_for_nothing(self):
        """The key stays with him when he does not ask for more."""
        self.assertEqual(self.boss_chest(2, None), (["shandian_JS_normal"], 2))

    def test_twice_and_three_times(self):
        """The basic reward, for something that the player has saved up."""
        for number, (_, item) in rewards.TIMES.items():
            for owned in (1, 0):
                with self.subTest(times=number, owned=owned):
                    self.setUp()
                    self.multiple = number, item, owned
                    self.assertEqual(self.boss_chest(1, None), (["shandian_JS_normal"] * (number if owned else 1), 1))
                    self.assertFalse(self.session.avatar["items"].get(str(item)))
                    self.assertEqual(self.session.avatar["received"], {"Destination_flash_no_cost": 1})
        self.setUp()
        self.multiple = 2, rewards.TIMES[2][1], 1
        self.assertEqual(self.boss_chest(1, "rof")[0], ["shandian_JS_key_gaosu"])  # only the basic one

    def test_before_chapter_4(self):
        self.session.conditions.unlocked = lambda number: number != frontlines.UNLOCKED
        self.mine.arrive()
        self.wait()
        self.assertIsNone(self.mine.number)

    def test_a_key_before_level_46(self):
        self.assertEqual(self.boss_chest(2, "aoe", 45), (["shandian_JS_normal"], 2))

    def test_a_wrong_choice(self):
        self.assertEqual(self.boss_chest(2, "everything"), (["shandian_JS_normal"], 2))

    def test_the_chest_of_a_small_fight(self):
        number = self.mine.number
        self.go()
        self.win()
        eid, = self.mine.boxes
        self.assertEqual(self.given, [])
        self.mine.use(eid)
        self.assertEqual(self.given, [frontlines.event(number)["rewardID"]])
        self.assertEqual(self.world[eid]["Status_state"], strikes.OPENED)

    def test_he_goes_away(self):
        number = self.mine.number
        self.go()
        self.assertEqual(self.world[self.session.avatar_id]["FlashEvent_joinStatusMap"][number], frontlines.JOINED)
        self.go(off=frontlines.event(number)["tipsRange"] + frontlines.AWAY + 5)
        self.assertEqual((self.mine.alive(), self.mine.number, self.info["progress"]), ([], number, 0))
        self.assertEqual(self.world[self.session.avatar_id]["FlashEvent_joinStatusMap"][number], frontlines.APART)
        self.go()
        self.assertTrue(self.mine.alive())

    def test_only_in_its_areas(self):
        for spaceno, dungeon in ((100101, None), (STATION, 300301)):
            self.session.spaceno, self.session.dungeon = spaceno, dungeon
            self.mine.arrive()
            self.wait()
            self.assertIsNone(self.mine.data)

    def test_every_fight(self):
        """Each has enemies that we know, waves in their order, and the boss of an area is there."""
        for script in frontlines.scripts():
            with self.subTest(script):
                waves = frontlines.waves(script, "Fallen" if script.startswith("JSM") else "Cabal")
                self.assertTrue(waves)
                self.assertTrue(all(fights.known(prefab) for wave in waves for prefabs, _ in wave for prefab in prefabs))
                self.assertTrue(all(sum(len(prefabs) for prefabs, _ in wave) <= frontlines.CROWD for wave in waves))
                self.assertLessEqual(sum(prefab.endswith("MiniBoss") for wave in waves for prefabs, _ in wave for prefab in prefabs), 1)
                if "Boss" in script:
                    self.assertEqual(len(waves[-1]), 1)
                    pattern = r"_MiniBoss$" if script.endswith("_Blooming") else r"_Boss(_\d)?$"
                    self.assertTrue(any(re.search(pattern, prefab) for prefabs, _ in waves[-1] for prefab in prefabs), waves[-1])
                    self.assertTrue(frontlines.chest(script))

    def test_the_common_soldiers_exist(self):
        for race, kinds in frontlines.SQUADS.items():
            for kind in kinds:
                self.assertTrue(fights.known(f"Common_{race}_{kind}_Normal"), (race, kind))

    def test_their_race(self):
        """Groups that do not say it are of the race that everybody else in the fight has, as its text says, and not that of the place."""
        for script, usual, race in (("RedSea_Frontline_human_04", "Cabal", "Vex"), ("RedSea_Frontline_human_Boss_01", "Cabal", "Vex"),
                                    ("JSM_Frontline_icefield_02", "Fallen", "Hive"), ("JSM_Frontline_station_02", "Fallen", "Fallen")):
            there = {prefab for wave in frontlines.waves(script, usual) for prefabs, _ in wave for prefab in prefabs}
            self.assertTrue(all(f"_{race}_" in prefab for prefab in there), (script, there))

    def test_he_can_go_to_the_enemies(self):
        """The enemies and the chest of each fight are where he still takes part."""
        for space, area in frontlines.bubbles().items():
            spring = frontlines.BLOOMING[space] if space in frontlines.BLOOMING and frontlines.blooming(space) else ()
            for number in (*spring, *area["advancedEventIDs"], *(one for group in area["normalEventGroups"] for one in group)):
                row = frontlines.event(number)
                there = [place for wave in frontlines.waves(row["etsName"], enemies.RACES.get(space // 100, "Fallen")) for _, place in wave]
                if found := frontlines.chest(row["etsName"]):
                    there.append(frontlines.spot(row["etsName"], found[1]))
                with self.subTest(fight=row["etsName"]):
                    self.assertLess(max(math.dist(row["position"], place) for place in there), row["tipsRange"] + frontlines.AWAY)

    def test_the_client_knows_the_real_places(self):
        """Once, and before it shows the first fight."""
        wrong = [number for number, row in combat.table("FlashEventData").items() if tuple(row["position"]) != tuple(frontlines.event(number)["position"])]
        self.assertEqual({int(number) for number in wrong}, set(frontlines.places()))
        self.assertLess(len(wrong), 5)
        told, session = [], simfight.session()
        session.spaceno, session.space_id = STATION, "space"
        session.conditions.unlocked = lambda number: True
        session.create_in_space = lambda *args, **more: told.append("world") or b"world"
        with patch.object(hotfix, "rows", lambda new: new), patch.object(hotfix, "send", lambda who, new: told.append(new)):
            session.frontlines.arrive()
            session.frontlines.arrive()
        self.assertEqual(told, [{"FlashEventData": [(number, number, {"position": place}) for number, place in frontlines.places().items()]}, "world", "world"])

    def test_the_rewards_exist(self):
        known = combat.table("RewardDetail")
        for route in frontlines.BLOOMING.values():
            for number in route:
                self.assertIn(frontlines.event(number)["rewardID"], known)
            self.assertTrue(all(prize["rewardID"] in known for prize in frontlines.prizes(route[-1]).values()))
        for area in frontlines.bubbles().values():
            for number in (*area["advancedEventIDs"], *(one for group in area["normalEventGroups"] for one in group)):
                self.assertIn(frontlines.event(number)["rewardID"], known)
            for number in area["advancedEventIDs"]:
                self.assertTrue(all(prize["rewardID"] in known for prize in frontlines.prizes(number).values()))


@unittest.skipUnless(READY, "FlashEventData or its level scripts are missing: run Prepare again")
class Tasks(Alone):
    """A device to hold (server/fronttasks.py)."""
    def setUp(self):
        super().setUp()
        self.shown = []  # [(node, text or None when it goes)]
        real = self.session.set_attr

        def set_attr(eid, path, value, *rest):
            if path[0] == "Task_taskUIControlNodes":
                self.shown.append((path[1], value and value["startDataJs"]["bbList"][0]["nodeDesc"].split(".")[1]))
                self.assertEqual(value["startDataJs"]["taskType"] if value else 22, 22)
            real(eid, path, value, *rest)
        self.session.set_attr = set_attr

    def start(self, number):
        self.mine.open(number)
        self.go()

    def kill(self):
        for enemy in self.mine.alive():
            self.session.monsters[enemy.eid] = 0

    @property
    def device(self):
        return next((props for props in self.made.values() if props.get("GuideUI_template") == "Occupation"), None)

    def texts(self):
        return [text for _, text in self.shown if text]

    @property
    def follows(self):
        return self.world[self.session.avatar_id].get("Task_specialTopTask")

    def test_the_scripts_have_them(self):
        for script, texts in fronttasks.HOLDS.items():
            self.assertIn(script, frontlines.scripts())
            self.assertEqual(sum(thing["Type"] == "OccupyPointPVE" for thing in steps.level(script).values()), 1, script)

    def test_guards_first(self):
        self.start(10020204)
        texts = fronttasks.HOLDS["JSM_Frontline_station_04"]
        self.wait(30)
        self.assertIsNone(self.device)  # the guards are still there
        self.assertEqual(self.texts(), [texts["guards"]])
        self.assertEqual(len(self.mine.alive()), 9)
        self.kill()
        self.wait(0.1)
        self.assertEqual(self.device["statusCode"], 1)
        self.assertEqual(self.device["entityIDList"], [self.session.avatar_id.decode()])
        self.assertEqual(self.texts(), [texts["guards"], texts["task"]])
        self.assertTrue(self.mine.alive())  # help comes while he takes it
        self.wait(7)
        self.assertEqual((self.device["statusCode"], self.device["Status_enabled"]), (4, 0))
        self.win()
        self.assertIsNone(self.mine.front.task)
        self.assertTrue(any(eid in self.gone for eid, props in self.made.items() if props is self.device))
        self.assertEqual(sum(text is None for _, text in self.shown), 2)
        self.assertEqual(self.follows, 0)

    def test_enemies_in_it(self):
        self.start(10020204)
        self.kill()
        self.wait(0.1)
        self.wait(2)
        place, foe = self.mine.front.task.place, self.mine.alive()[0]
        foe.pos = place.spot
        self.wait(1)
        self.assertEqual((self.device["statusCode"], self.device["CProgress_rate"]), (fronttasks.CONTEST, 0.0))
        held = place.held
        self.wait(60)
        self.assertEqual(place.held, held)  # he gets on only when they are dead
        self.session.monsters[foe.eid] = 0
        self.wait(0.1)
        self.assertEqual(self.device["statusCode"], 1)
        self.wait(7)
        self.assertTrue(self.mine.front.task.full)

    def test_not_won_without_it(self):
        self.start(10020204)
        x, y, z = self.session.position
        self.session.position = x + 20, y, z
        for _ in range(40):
            self.kill()
            self.wait()
        self.assertEqual(self.mine.number, 10020204)
        self.assertFalse(self.mine.alive())
        self.session.position = x, y, z
        for _ in range(9):
            self.wait()
        self.assertNotEqual(self.mine.number, 10020204)

    def test_the_antenna(self):
        """It can be taken at once, and the others come when he has it."""
        self.session.spaceno = 100303
        self.mine.leave()
        self.mine.arrive()
        self.start(10030302)
        self.wait()
        texts = fronttasks.HOLDS["RedSea_Frontline_curse_02_new"]
        self.assertEqual(self.device["charid"], "s3127")
        self.session.combat.dead = True
        for _ in range(3):  # the first wave comes in two parts
            self.kill()
            self.wait(20)
        self.assertEqual((self.mine.alive(), len(self.mine.waiting)), ([], 2))
        self.session.combat.dead = False
        self.session.position = self.mine.front.task.place.spot
        self.wait(1)
        self.wait(7)
        self.assertTrue(self.mine.alive())
        self.win()
        self.assertEqual(self.texts(), [texts["task"], texts["after"], texts["last"]])

    def test_he_gives_up(self):
        self.start(10020204)
        self.kill()
        self.wait(0.1)
        self.session.position = (9000.0, 0.0, 0.0)
        self.wait()
        self.assertIsNone(self.mine.front.task)
        self.assertEqual(len(self.texts()), sum(text is None for _, text in self.shown))
        self.assertEqual(self.follows, 0)

    # ---- fights that go step by step ----
    def aims(self):
        return [eid for eid, props in self.made.items() if eid not in self.gone and props.get("maxhp") == 1.0 and props.get("camp") == 3]

    def test_plans_fit_their_scripts(self):
        for script, plan in fronttasks.PLANS.items():
            things, usual = steps.level(script), "Fallen" if script.startswith("JSM") else "Cabal"
            used = [prefabs and place for step in plan for pattern in step.foes for prefabs, place in frontlines.groups(script, usual, pattern) if not step.again]
            with self.subTest(script):
                cages = {"魔眼", "2-1掉球", "2-2掉球", *(["球补充"] if "station" in script else [])} if any(step.battery for step in plan) else ()  # only where the Servitors come
                self.assertEqual(len(used), sum(thing["Type"] in ("Monster", "BatchSpawn") and fights.name(thing) not in cages for thing in things.values()))  # everybody comes once
                self.assertEqual(sum(fights.fits(things, thing, pattern) for thing in things.values() for step in plan for pattern in step.shoot),
                                 sum(thing["Type"] in fights.BREAKS for thing in things.values()))
                self.assertEqual(sorted(step.use for step in plan if step.use), sorted(fights.name(thing) for thing in things.values() if plan[1].use and thing["Type"] == "InteractEntity"))
                rays = [fights.name(thing) for thing in things.values() if thing["Type"] == "GroupingRayTrap"]
                self.assertEqual(sorted(name for name in rays for step in plan if step.off and re.fullmatch(step.off, name)), sorted(rays))  # each goes out once
                self.assertEqual(sum(bool(step.hold) for step in plan), sum(thing["Type"] == "OccupyPointPVE" for thing in things.values()))
                for step in plan:
                    self.assertTrue(all(frontlines.groups(script, usual, pattern) for pattern in step.foes))

    def test_every_plan_can_be_won(self):
        for space, number in ((100301, 10030103), (100301, 10030104), (100201, 10020102), (100201, 10020106), (100201, 10020105), (100201, 10020101), (100202, 10020203), (100303, 10030303), (100303, 10030301)):
            with self.subTest(number):
                self.session.spaceno = space
                self.mine.leave()
                self.mine.arrive()
                self.shown.clear()
                self.start(number)
                plan, seen = fronttasks.PLANS[frontlines.event(number)["etsName"]], 0
                for _ in range(200):
                    self.wait()
                    if self.mine.number != number:
                        break
                    self.kill()
                    task = self.mine.front.task
                    if task.place:
                        self.session.position = task.place.spot
                    for _, panel in list(getattr(task, "panels", {}).values()):
                        self.session.position = self.spots[panel]
                        self.mine.use(panel)
                    if getattr(task, "batteries", None):
                        carry(self.session)
                    for eid in self.aims()[:1]:
                        self.assertTrue(self.mine.hit(eid))
                        self.assertFalse(self.mine.hit(eid))
                        seen += 1
                self.assertNotEqual(self.mine.number, number)
                self.assertEqual(seen, sum(thing["Type"] in fights.BREAKS for thing in steps.level(frontlines.event(number)["etsName"]).values()))
                texts = [step.text for step in plan]
                self.assertEqual(self.texts(), [text for text, before in zip(texts, [None, *texts]) if text != before])
                self.assertEqual((self.aims(), self.follows), ([], 0))

    def test_the_cage(self):
        """While the Sphinx and its company live the Juggernaut is in a cage of light."""
        self.session.spaceno = 100303
        self.start(10030303)
        self.wait()
        task = self.mine.front.task
        self.assertTrue(any("_Sphinx_" in enemy.prefab_id for enemy in self.mine.alive()))
        _, (cage,) = task.scenery[self.session]
        self.assertNotIn(cage, self.gone)
        for _ in range(9):
            if task.number:
                break
            self.assertFalse(any("_Colossus_" in enemy.prefab_id for enemy in self.mine.alive()))
            self.kill()
            self.wait()
        self.wait()
        self.assertIn(cage, self.gone)
        self.assertTrue(any("_Colossus_" in enemy.prefab_id for enemy in self.mine.alive()))

    def test_the_explosives(self):
        """Each Incendior leaves one. It has to be at the tank in 25 seconds, and only there can it be shot."""
        self.session.spaceno = 100303
        self.start(10030301)
        task = self.mine.front.task
        for number in (1, 2):
            for _ in range(20):
                if task.number == number and task.batteries.spot:
                    break
                self.assertEqual(self.aims(), [])
                self.kill()
                self.wait()
            things = task.batteries
            self.session.position = things.spot
            self.mine.use(things.shown[self.session][1])
            self.assertIs(things.holder, self.session)
            things.until = 0.0  # too late
            self.wait()
            self.assertIsNone(things.holder)
            carry(self.session)
            self.assertTrue(things.placed)
            self.wait()
            bomb, = self.aims()
            self.assertEqual(self.made[bomb]["charid"], "o3951")
            self.kill()
            self.wait()
            self.assertEqual(task.number, number)  # not before it is shot
            self.assertTrue(self.mine.hit(bomb))
            self.wait()
        self.assertEqual(self.aims(), [])

    def test_batteries(self):
        """A Servitor leaves one, whoever dies puts it back, and the seventh opens the barrier."""
        self.session.spaceno = 100201
        self.start(10020101)
        self.wait()
        things = self.mine.front.task.batteries
        space, door, socket = things.walls[self.session]
        self.assertEqual((self.made[door]["Status_state"], things.left, things.spot), (strikes.SHUT, 7, None))
        servitor = next(enemy for enemy in self.mine.alive() if "_Servitor_" in enemy.prefab_id)
        home = things.home
        servitor.pos = [home[0] + 3, home[1], home[2] - 3]
        self.wait()
        self.session.monsters[servitor.eid] = 0
        self.wait()
        self.assertEqual(things.spot, tuple(servitor.pos))  # the others are still there
        battery = things.shown[self.session][1]
        self.session.position = [home[0] + 30, home[1], home[2]]
        self.mine.use(battery)
        self.assertIsNone(things.holder)  # too far away
        self.session.position = things.spot
        self.mine.use(socket)
        self.assertEqual(things.left, 7)  # he has none
        self.mine.use(battery)
        self.assertIs(things.holder, self.session)
        self.session.combat.dead = True
        self.wait()
        self.assertIsNone(things.holder)
        self.session.combat.dead = False
        for left in range(6, -1, -1):
            for _ in range(9):
                if things.spot:
                    break
                self.kill()
                self.wait()
            carry(self.session)
            self.assertEqual(things.left, left)
        self.assertEqual(self.mine.front.task.number, 6)  # the last Servitor's company
        self.assertIn(battery, self.gone)

    def test_servitor_far_away(self):
        """A battery never lies behind the barrier, or where nobody gets to."""
        self.session.spaceno = 100202
        self.start(10020203)
        self.wait()
        things = self.mine.front.task.batteries
        x, y, z = things.home
        for last, want in (((x + 2, y, z), (x + 2, y, z)), ((x + 50, y, z), things.home), ((x, y + 9, z), things.home), (things.place("前线队长"), things.home), (None, things.home)):
            things.last = last
            self.assertEqual(things.falls(), want)

    def test_mines(self):
        """Who touches a beam or comes near a mine sets it off, who shoots from far away is not hurt, and it is gone for everybody."""
        self.addCleanup(patch.stopall)
        patch.object(fronttasks, "of", lambda *args: None).start()  # without the Captain: test_fronttraps.py has him
        self.session.spaceno = 100202
        self.start(10020201)
        self.wait()
        hurt = []
        self.session.combat.wound = lambda who, amount, *rest: hurt.append(amount)
        self.session.combat.full = {"hp": 250.0, "shield": 500.0}
        field = frontmines.Mines(self.mine.front, "JSM_Frontline_station_01")
        field.lay("陷阱初始组", 19.6)
        wires = [key for key, mine in field.live.items() if mine[0] == frontmines.WIRE]
        ground = [key for key, mine in field.live.items() if mine[0] == frontmines.GROUND]
        self.assertEqual((len(wires), len(ground)), (4, 4))
        for key in wires:
            _, place, end = field.live[key]
            self.assertTrue(1.0 <= math.dist(place, end) <= frontmines.LONGEST and end[1] >= 19.5, (place, end))
        self.session.position = (-380.0, 20.0, 260.0)
        now = simfight.clock[0]
        field.tick(now)
        there = field.shown[self.session][1]
        self.assertEqual((len(there), len(field.live)), (8, 8))
        far = next(eid for eid, key in there.items() if key == ground[0])
        self.assertTrue(field.hit(self.session, far))
        self.assertFalse(field.hit(self.session, far))
        self.assertEqual((hurt, self.world[far]["Status_state"], far in self.gone), ([], frontmines.BROKEN, False))
        simfight.clock[0] += 2
        field.tick(simfight.clock[0])
        self.assertIn(far, self.gone)
        # near one in the ground: it warns, and who stays is hurt
        alone = max(ground[1:], key=lambda key: min(math.dist(field.live[key][1], field.live[other][1]) for other in field.live if other != key))
        eid = next(eid for eid, key in there.items() if key == alone)
        self.session.position = field.live[alone][1]
        field.tick(simfight.clock[0])
        self.assertEqual((self.world[eid]["Status_state"], alone in field.live), (frontmines.PRE_ACTIVE, True))
        before = len(hurt)
        simfight.clock[0] += frontmines.WARNS + 0.1
        field.tick(simfight.clock[0])
        self.assertFalse(alone in field.live)
        self.assertGreater(len(hurt), before)
        # the middle of a beam
        wire = next(key for key in wires if key in field.live)
        _, place, end = field.live[wire]
        x, y, z = [(a + b) / 2 for a, b in zip(place, end)]
        self.session.position = (x, y - 1.0, z)
        field.tick(simfight.clock[0])
        self.assertNotIn(wire, field.live)
        made = [eid for eid in self.made if eid.startswith((b"TripMine", b"DeadBombMine"))]
        field.end()
        self.assertEqual([eid for eid in made if eid not in self.gone], [])

    def test_taken_once(self):
        """A device that is taken stays so, however long the enemies there still live."""
        self.session.spaceno = 100301
        self.mine.leave()
        self.mine.arrive()
        self.start(10030103)
        while not self.device:
            self.kill()
            self.wait()
        for _ in range(12):  # he takes it only when nobody stands in it
            self.session.position = self.mine.front.task.place.spot
            self.wait()
        self.assertTrue(self.mine.alive())
        self.assertEqual((self.device["statusCode"], self.device["Status_enabled"]), (4, 0))
        seen = [eid for eid, props in self.made.items() if props.get("charid") == "s4620"]
        self.assertEqual((len(seen), [eid for eid in seen if eid in self.gone]), (2, []))
        for _ in range(9):
            self.kill()
            self.wait()
            if task := self.mine.front.task:
                if task.place:
                    self.session.position = task.place.spot
        self.assertTrue(all(eid in self.gone for eid in seen))

    def test_lasers(self):
        """A terminal comes when its Servitor is defeated, it works from near, and its lasers go out. The others stay, and hurt."""
        self.session.spaceno = 100201
        self.start(10020105)
        self.wait()
        task, hurt = self.mine.front.task, []
        self.session.combat.wound = lambda who, amount, *rest: hurt.append(amount)

        def rays():
            return [eid for eid in self.made if eid.startswith(b"GroupingRayTrap") and eid not in self.gone]

        def panel():
            return next((eid for eid in self.made if eid.startswith(b"InteractEntity") and eid not in self.gone), None)
        self.assertEqual((len(rays()), panel()), (7, None))
        self.session.cs_TriggerInTrap(rays()[0])
        self.session.cs_TriggerInTrap(rays()[0])
        self.assertEqual(hurt, [fronttasks.VOLTAGE])  # the client says it all the time
        self.session.cs_TriggerInTrap(b"another")
        self.assertEqual(len(hurt), 1)
        for left in (5, 3, 1, 0):
            for _ in range(9):
                if panel():
                    break
                self.kill()
                self.wait()
            terminal, x = panel(), self.spots[panel()]
            self.session.position = (x[0] + 20, x[1], x[2])
            self.mine.use(terminal)
            self.assertFalse(task.used)
            self.session.position = x
            self.mine.use(terminal)
            self.assertEqual(len(rays()), left)
            self.wait()
            self.assertIn(terminal, self.gone)
        self.assertTrue(task.full)

    def test_beacon_after_beacon(self):
        self.session.spaceno = 100301
        self.mine.leave()
        self.mine.arrive()
        self.start(10030104)
        self.wait()
        self.assertEqual(self.aims(), [])
        for _ in range(12):
            self.kill()
            self.wait()
        self.assertEqual((len(self.aims()), self.mine.alive()), (1, []))  # without the beacon nobody else comes
        self.session.combat.dead = True
        self.assertFalse(self.mine.hit(self.aims()[0]))
        self.session.combat.dead = False
        self.assertFalse(self.mine.hit(b"something else"))
        self.mine.hit(self.aims()[0])
        self.wait()
        self.wait()
        self.assertEqual(self.aims(), [])
        self.assertTrue(self.mine.alive())
        self.session.position = (9000.0, 0.0, 0.0)
        self.wait()
        self.assertIsNone(self.mine.front.task)

    def test_he_looks_at_his_quest(self):
        self.start(10020204)
        self.wait(0.1)
        self.assertEqual(self.follows, fronttasks.FLASH)
        self.session.frontlines = self.mine
        choose = frontlines.Handlers.cs_Task__SetSpecialTopTask
        choose(self.session, b"", fronttasks.FLASH, False)  # the client says so by itself when a text changes
        self.assertEqual(self.follows, fronttasks.FLASH)
        self.wait(3)
        choose(self.session, b"", fronttasks.FLASH, False)
        self.kill()
        self.wait(1)  # the next text does not bring it back
        self.assertEqual((self.follows, len(self.texts())), (0, 2))
        choose(self.session, b"", fronttasks.FLASH, True)
        self.assertEqual(self.follows, fronttasks.FLASH)


class Names(unittest.TestCase):
    def test_the_waves(self):
        for name, prefab, want in (("2-1", None, 2), ("刷怪笼-vex-3-2", None, 3), ("敌人第三波A", None, 3), ("怪物初始右", None, 0), ("增援1", None, 50),
                                   ("前线队长", "Destination_FlashPoint_Fallen_Captain_Rifle_MiniBoss", 90), ("boss笼", None, 90)):
            self.assertEqual(frontlines.stage(name, prefab), want, name)


class Players(unittest.TestCase):
    """Several players in one area, for the tests here and in test_publicevents.py."""
    FIELD, PLACE = "frontlines", STATION

    def setUp(self):
        self.proto = types.SimpleNamespace(transport=types.SimpleNamespace(sendto=lambda *args: None), sessions={})
        self.addCleanup(patch.stopall)
        patch.object(enemies, "level_groups", lambda spaceno: []).start()
        patch.object(asyncio, "get_running_loop", lambda: types.SimpleNamespace(call_later=lambda *args: None)).start()

    def player(self, aid, offline=False, copy=1, opening=None):
        one = simfight.session()
        for name in ("entity_call", "set_props", "set_attr"):  # the real ones
            delattr(one, name)
        one.told, one.boxes, one.got = {}, [], []
        one.send = lambda method, body=b"", quiet=False: None
        real, made = one.set_attr, one.create_in_space

        def set_attr(eid, path, value, oper=None):
            if path[0] == "flashEventInfo":
                one.told[tuple(path[1:])] = value
            real(eid, path, value, oper)

        def create_in_space(cls, props, position, eid=None):
            eid = made(cls, props, position, eid)
            if cls == frontlines.CHEST:
                one.boxes.append(eid)
            return eid
        one.set_attr, one.create_in_space = set_attr, create_in_space
        one.rewards.give = lambda *what, **more: one.got.extend(what)
        one.rewards.leave = lambda *args: None
        one.proto, one.spaceno, one.avatar["roleid"], one.avatar["name"], one.avatar_id = self.proto, self.PLACE, aid, "P" + aid, aid.encode() * 16
        one.guids[one.avatar_id], one.offline, one.copy = int(aid), offline, copy
        one.space_id = one.filled = "space" + aid
        one.position, one.arrived, one.last_seen = (5000.0, 0.0, 0.0), True, simfight.clock[0]
        one.conditions.unlocked = lambda number: True
        one.combat.wound = lambda *args, **more: None
        one.combat.full = {"hp": 250.0, "shield": 500.0}
        self.proto.sessions[aid] = one
        one.enemies.arrive()
        one.frontlines.opening = opening
        getattr(one, self.FIELD).arrive()
        return one

    def tick(self, seconds=0.1):
        simfight.clock[0] += seconds
        for one in list(self.proto.sessions.values()):
            one.last_seen = simfight.clock[0]
            one.enemies.tick()
            getattr(one, self.FIELD).tick(simfight.clock[0])

    def go_away(self, one):
        getattr(one, self.FIELD).leave()
        one.camps.part()
        del self.proto.sessions[one.avatar["roleid"]]

    def foes(self, one):
        return sorted(eid for eid, hp in one.monsters.items() if hp > 0)


@unittest.skipUnless(READY, "FlashEventData or its level scripts are missing: run Prepare again")
class Together(Players):
    """The same fight for all, but a chest for each."""
    def go(self, *who, off=0.0):
        x, y, z = frontlines.event(who[0].frontlines.number)["position"]
        for one in who:
            one.position = (x + off, y, z)

    def win(self, *who):
        """They shoot by turns, until the fight is over."""
        front = who[0].frontlines.front
        number, turn = front.number, 0
        for _ in range(200):
            self.tick(1.0)
            if front.number != number:
                return
            for enemy in who[0].frontlines.alive():
                turn += 1
                one = [one for one in who if enemy.eid in one.guids][turn % len([one for one in who if enemy.eid in one.guids])]
                one.damage(enemy.eid, {combat.KEY_HIT_POS: [0, 0, 0]}, 1e9)
            carry(who[turn % len(who)])
        self.fail("the fight does not end")

    def test_the_same_fight(self):
        a, b = self.player("1"), self.player("2")
        self.assertIs(a.frontlines.front, b.frontlines.front)
        self.go(a, b)
        self.tick()
        self.tick()
        self.assertTrue(self.foes(a))
        self.assertEqual(self.foes(a), self.foes(b))
        self.assertLessEqual(len(self.foes(a)), frontlines.MOST)

    def test_each_has_a_chest(self):
        a, b, c = self.player("1"), self.player("2"), self.player("3")
        self.go(a, b)
        self.win(a, b)
        self.assertEqual([len(one.boxes) or len(one.got) for one in (a, b, c)], [1, 1, 0])
        self.assertEqual({one.frontlines.progress for one in (a, b, c)}, {a.frontlines.progress})
        self.assertEqual({one.told[("progress",)] for one in (a, b, c)}, {a.frontlines.progress})
        self.assertFalse([one for one in (a, b, c) if one.camps.visits or one.camps.shared or self.foes(one)])
        if a.boxes:
            a.frontlines.use(a.boxes[0])
            self.assertEqual((len(a.got), len(b.got)), (1, 0))
            self.assertTrue(b.frontlines.boxes)

    def test_up_to_the_boss_and_on(self):
        a, b = self.player("1"), self.player("2")
        for _ in range(4):
            self.go(a, b)
            self.win(a, b)
            self.tick(frontlines.PAUSE + 1)
        self.assertEqual((a.frontlines.turn, b.frontlines.turn), ({STATION: 1}, {STATION: 1}))
        self.assertEqual(a.told[("stage",)], b.told[("stage",)])

    def test_local_shortcut_keeps_shared_route(self):
        a = self.player("1", opening=(self.PLACE, 1))
        expected = frontlines.bubbles()[self.PLACE]["normalEventGroups"][1][0]
        self.assertEqual(a.frontlines.number, expected)
        b = self.player("2", opening=(self.PLACE, 0))
        self.assertIs(b.frontlines.front, a.frontlines.front)
        self.assertEqual(b.frontlines.number, expected)
        self.assertIsNone(b.frontlines.opening)

    def test_who_comes_during_the_fight(self):
        a = self.player("1")
        self.go(a)
        self.tick()
        self.tick()
        hurt = self.foes(a)[0]
        a.damage(hurt, {combat.KEY_HIT_POS: [0, 0, 0]}, 1.0)
        b = self.player("2")
        self.assertEqual(b.told[("events", a.frontlines.number)]["eventID"], a.frontlines.number)
        self.go(b)
        self.tick()
        self.assertEqual(self.foes(a), self.foes(b))
        self.assertEqual(a.monsters[hurt], b.monsters[hurt])

    def test_a_device_together(self):
        ana = self.player("1")
        ana.frontlines.open(10020204)
        self.go(ana)
        self.tick()
        for eid in self.foes(ana):
            ana.monsters[eid] = 0
        self.tick()
        self.tick(3.0)
        ben = self.player("2")
        bens, make, pop, append = {}, ben.create_in_space, ben.list_pop, ben.list_append  # what his client has of it

        def create_in_space(cls, props, position, eid=None):
            if cls == "OccupyPointPVE":
                bens.update(props, entityIDList=list(props["entityIDList"]))
            return make(cls, props, position, eid)

        def list_pop(eid, name, index):
            if name == "entityIDList":
                del bens[name][index]
            pop(eid, name, index)

        def list_append(eid, name, value):
            if name == "entityIDList":
                bens[name].append(value)
            append(eid, name, value)
        ben.create_in_space, ben.list_pop, ben.list_append = create_in_space, list_pop, list_append
        x, y, z = frontlines.event(ana.frontlines.front.number)["position"]
        ben.position = x + 20, y, z  # he comes later and finds it half taken by the other one
        self.tick()
        self.tick()
        self.assertEqual((bens["entityIDList"], bens["statusCode"]), ([ana.avatar_id.decode()], 1))
        self.assertGreater(bens["CProgress_rate"], 0)
        self.go(ben)
        self.tick()
        self.assertEqual(bens["entityIDList"], [ana.avatar_id.decode(), ben.avatar_id.decode()])
        task = ana.frontlines.front.task
        self.assertEqual(set(task.made), {ana, ben})
        self.assertEqual(task.place.listed, [ana, ben])
        self.go_away(ana)
        self.tick()
        self.assertEqual(task.place.listed, [ben])
        self.assertEqual(bens["entityIDList"], [ben.avatar_id.decode()])
        self.tick(5.0)
        self.assertTrue(task.full)
        self.win(ben)
        self.assertIsNone(ben.frontlines.front.task)

    def test_crystals_together(self):
        ana, ben = self.player("1"), self.player("2")
        ana.frontlines.open(10020106)
        self.go(ana)
        self.tick()
        self.tick()
        task = ana.frontlines.front.task
        first = next(iter(task.targets[ana][1]))
        key = task.targets[ana][1][first]
        self.assertTrue(ana.frontlines.hit(first))
        self.go(ben)  # he comes later: what is broken does not come back
        self.tick()
        self.tick()
        self.assertNotIn(key, task.targets[ben][1].values())
        self.assertEqual(set(task.targets[ana][1].values()), set(task.targets[ben][1].values()))
        other = next(iter(task.targets[ben][1]))
        key = task.targets[ben][1][other]
        self.assertTrue(ben.frontlines.hit(other))
        self.assertNotIn(key, task.targets[ana][1].values())

    def test_who_only_watches(self):
        """He is near enough to see it, but does not take part: the enemies are there for him, a chest is not."""
        a, b = self.player("1"), self.player("2")
        row = frontlines.event(a.frontlines.number)
        self.go(a)
        self.go(b, off=row["eventRange"] + 2)
        self.tick()
        self.tick()
        self.assertEqual(self.foes(a), self.foes(b))
        self.assertFalse(b.frontlines.joined)
        self.win(a)
        self.assertFalse(b.boxes or b.got)

    def next_wave(self, *who):
        """The wave is dead, and the first of them gets the next one. The others have not looked since."""
        patch.object(fronttasks, "of", lambda *args: None).start()  # only a fight
        who[0].frontlines.open(10020201)
        self.go(*who)
        self.tick()
        self.tick()
        for enemy in who[0].frontlines.alive():
            who[-1].damage(enemy.eid, {combat.KEY_HIT_POS: [0, 0, 0]}, 1e9)
        first = who[0].frontlines
        self.assertTrue(first.leads() and first.waiting)
        first.tick(simfight.clock[0])
        self.assertTrue(first.alive())
        self.assertFalse([group for group in first.crowds if group.guests and any(who[0].monsters.get(e.eid, 0) > 0 for e in group.members)])
        return len(first.alive())

    def test_who_has_the_battery_goes(self):
        """It lies there again for the other one, and who comes late finds the barrier and the battery."""
        for how in ("out of the game", "far away"):
            a, b = self.player("1"), self.player("2")
            a.frontlines.open(10020203)
            self.go(a, b)
            for _ in range(5):
                self.tick()
                for enemy in a.frontlines.alive():
                    b.damage(enemy.eid, {combat.KEY_HIT_POS: [0, 0, 0]}, 1e9)
            things = a.frontlines.front.task.batteries
            self.assertEqual(len(things.shown), 2)
            self.assertNotEqual(things.shown[a], things.shown[b])
            a.position = b.position = things.spot
            a.frontlines.use(things.shown[a][1])
            b.frontlines.use(things.shown[b][1])
            self.assertIs(things.holder, a)  # only one has it
            c = self.player("3")
            self.go(c)
            self.tick()
            self.assertEqual((c in things.walls, c in things.shown), (True, True))
            if how == "far away":
                a.position = (5000.0, 0.0, 0.0)
                self.tick()
            else:
                self.go_away(a)
            self.assertIsNone(things.holder)
            b.position = things.spot
            b.frontlines.use(things.shown[b][1])
            self.assertIs(things.holder, b)
            self.assertIs(b.frontlines.front.task.batteries, things)
            b.position = things.place(frontbatteries.SOCKET)
            b.frontlines.use(things.walls[b][2])
            self.assertEqual((things.left, things.holder), (6, None))
            self.win(b, c)
            for one in (a, b, c) if how == "far away" else (b, c):
                self.go_away(one)

    def test_who_has_just_got_a_wave_goes(self):
        a, b = self.player("1"), self.player("2")
        count = self.next_wave(a, b)
        self.go_away(a)
        self.assertEqual(len(self.foes(b)), count)
        self.win(b)
        self.assertEqual(len(b.boxes) or len(b.got), 1)

    def test_and_the_other_is_still_loading(self):
        """There is nobody to take it over: it comes once more."""
        a, b = self.player("1"), self.player("2")
        count = self.next_wave(a, b)
        b.filled, filled = None, b.filled
        self.go_away(a)
        self.assertEqual((b.frontlines.alive(), len(b.frontlines.waiting[0][0][0]) > 0), ([], True))
        b.filled = filled
        self.tick()
        self.tick()
        self.assertGreaterEqual(len(self.foes(b)), count)
        self.win(b)
        self.assertEqual(len(b.boxes) or len(b.got), 1)

    def test_one_goes_the_other_goes_on(self):
        for goes in (0, 1):
            a, b = who = self.player("1"), self.player("2")
            self.go(a, b)
            self.tick()
            self.tick()
            foes, left = self.foes(a), who[1 - goes]
            if goes:
                who[goes].position = (5000.0, 0.0, 0.0)
                self.tick()
                self.assertFalse(self.foes(who[goes]) or who[goes].frontlines.joined)
            else:
                self.go_away(who[goes])
                self.tick()
            self.assertEqual(self.foes(left), foes)
            self.win(left)
            self.assertEqual(len(left.boxes) or len(left.got), 1)
            for one in list(self.proto.sessions.values()):
                self.go_away(one)

    def test_all_go(self):
        a, b = self.player("1"), self.player("2")
        self.go(a, b)
        self.tick()
        self.tick()
        number = a.frontlines.number
        for one in (a, b):
            one.position = (5000.0, 0.0, 0.0)
            self.tick()
        self.assertFalse(self.foes(a) or self.foes(b) or a.frontlines.crowds or a.frontlines.waiting)
        self.assertEqual(a.frontlines.number, number)
        self.go(b)
        self.tick()
        self.assertTrue(self.foes(b))
        self.assertFalse(self.foes(a))

    def test_while_the_first_one_is_loading(self):
        a, b = self.player("1"), self.player("2")
        self.go(a, b)
        self.tick()
        a.filled = None
        self.win(b)
        self.assertEqual(len(b.boxes) or len(b.got), 1)

    def test_not_with_everybody(self):
        a, b, c = self.player("1"), self.player("2", offline=True), self.player("3", copy=2)
        self.assertEqual(len({id(one.frontlines.front) for one in (a, b, c)}), 3)


if __name__ == "__main__":
    unittest.main()
