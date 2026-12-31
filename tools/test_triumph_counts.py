"""What Legacy, Morgran's Prey and Shifting Gates tell the Triumphs (docs/triumphs.md), without the game: python -I tools/test_triumph_counts.py.
Needs your own runtime/tables, and for some of it runtime/levels, see simfight.py."""
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
import simfight  # noqa: E402
import test_rivals  # noqa: E402
import legacy  # noqa: E402
import missions  # noqa: E402
import prey  # noqa: E402
import triumphs  # noqa: E402

NORMAL, HEROIC = 3000201, 3000202
HARDEST = 3001101


def row(name, value=None):
    """The published Triumph that waits for this name, and for so many."""
    for number in triumphs.triumphs():
        for part in (number, *triumphs.parts(number)):
            want = triumphs.handbook.wanted(part)
            if name in (want.get("condition") or {}).get("customEnum", {}) and value in (None, triumphs.handbook.wanted(number)["targetValue"],
                                                                                          want["condition"]["customEnum"][name][1]):
                return number
    raise unittest.SkipTest(f"no Triumph for {name}")


class Counts(unittest.TestCase):
    def of(self, who, name, value=None):
        return who.triumphs.count(row(name, value))


@unittest.skipUnless(triumphs.table() and legacy.dungeon(1400301), "needs the tables, and the level of Legacy")
class Legacy(Counts):
    def setUp(self):
        self.a, self.b = simfight.session(), simfight.session()
        self.game = game = self.a.legacy
        game.place, game.race, game.data, game.stage = legacy.dungeon(1400301), "Hive", b"data", legacy.COLLECTING
        for name in "portal", "notify", "tell", "show", "leave_there":
            setattr(game, name, Mock())
        game.team = lambda: [game, self.b.legacy]
        self.b.legacy.show = Mock()

    def test_what_is_banked(self):
        for carried in 40, 60, 60:
            self.game.carried = carried
            self.game.store(self.game)
        self.assertEqual([self.of(self.a, "legacyCollectOnce", n) for n in (500, 5000, 60)], [160, 160, 1])
        self.assertEqual(self.of(self.b, "legacyCollectOnce", 500), 0)  # each for himself

    def raided(self, *reached):
        """Both raiders are killed. reached: those that had got there."""
        self.game.robbed, thieves = False, [Mock(eid=b"1"), Mock(eid=b"2")]
        self.a.strikes = Mock(things={})
        self.game.thieves = {thief: ["area", None] for thief in thieves}
        self.game.spot = lambda name: (0.0, 0.0, 0.0)
        for number, thief in enumerate(thieves):
            thief.pos = (0.0, 0.0, 0.0) if number in reached else (30.0, 0.0, 0.0)
        self.a.strikes.things = {"area": b"area"}
        self.game.boss = None
        self.game.steal(100.0)
        for thief in thieves:
            self.game.dies(thief, self.game)

    def test_raiders(self):
        self.raided(1)
        self.assertEqual(self.of(self.a, "legacyKillSteal"), 0)
        self.raided()
        self.assertEqual([self.of(one, "legacyKillSteal") for one in (self.a, self.b)], [1, 1])

    def test_only_the_same_element_detonates(self):
        self.a.nine.gifts.blast = Mock()
        with patch.object(legacy.asyncio, "get_running_loop"), patch.object(legacy.gifts, "element", return_value=3):
            for element in 3, 2, None:
                self.game.clusters[b"crystal"] = [(0, 1, 2), element, 1]
                self.game.struck(b"crystal", None, self.game)
        self.assertEqual(self.of(self.a, "legacyExplodeCrystal", 20), 1)

    def visited(self, seconds, guard=False):
        """The boss of the room dies so many seconds after the portal has opened. guard: another one still stands."""
        now, game, foes = [1000.0], self.game, [1] if guard else []
        self.a.enemies = Mock()
        self.a.enemies.alive = lambda: foes
        self.a.enemies.come.return_value = Mock(members=[Mock()])
        self.a.strikes = Mock(gameplay=1400301, things={})
        game.wave, game.up, game.stored, self.b.legacy.inside = Mock(), lambda: [], 0, False
        with patch.object(legacy.time, "monotonic", lambda: now[0]):
            visit = game.visit(legacy.ROOMS[0])
            next(visit)
            game.inside = True
            now[0] += seconds
            game.boss = None
            for _ in range(3):
                next(visit)
            game.inside = False

    def test_a_room_in_time(self):
        for seconds, wanted in ((legacy.OPEN - 40, [1, 1]), (legacy.OPEN - 20, [2, 1]), (legacy.OPEN - 5, [2, 1])):
            self.visited(seconds)
            self.assertEqual([self.of(self.a, "legacyFinshRoomRemain", n) for n in (15, 30)], wanted)
        self.visited(1, guard=True)
        self.assertEqual(self.of(self.a, "legacyFinshRoomRemain", 15), 2)
        self.assertEqual(self.of(self.b, "legacyFinshRoomRemain", 15), 0)  # he was not in it


@unittest.skipUnless(triumphs.table() and prey.combat.table("MutatorsData"), "needs the tables")
class Prey(Counts):
    def setUp(self):
        self.a = simfight.session()
        self.game = self.a.prey
        kinds = {one: prey.combat.table("MutatorsData")[str(one)].get("mutatorCatagory") for one in prey.EFFECTS}
        self.easy = [one for one, kind in kinds.items() if kind == prey.EASY]
        self.hard = [one for one, kind in kinds.items() if kind != prey.EASY]

    def cleared(self, gameplay, *chosen, specials=0):
        self.game.gameplay, self.game.chosen, self.game.specials = gameplay, list(chosen), specials
        self.game.fulfilled()

    def all(self):
        return [self.of(self.a, name) for name in ("finishLessWithThreeMutators", "finishWithTwoChallengingMutators", "finishHardWithFiveMutators")]

    def test_wishes(self):
        self.cleared(NORMAL, *self.easy[:3])
        self.assertEqual(self.all(), [1, 0, 0])
        self.cleared(NORMAL, *self.hard[:5])
        self.assertEqual(self.all(), [1, 0, 0])  # not on Heroic
        self.cleared(HEROIC, *self.easy[:4], self.hard[0])
        self.assertEqual(self.all(), [1, 0, 1])
        self.cleared(HEROIC, *self.easy[:3], *self.hard[:2])
        self.assertEqual(self.all(), [1, 1, 1])

    def test_wishes_of_the_hardest_form(self):
        self.cleared(HARDEST, 3208)
        self.assertEqual(self.all(), [1, 0, 0])
        self.cleared(HARDEST, 3208, 3007, 3106, 3213, 3206)
        self.assertEqual(self.all()[2], 1)
        self.assertEqual(self.of(self.a, "selectDifferentMutator"), 6)

    def test_different_wishes(self):
        self.cleared(NORMAL, *self.easy[:3])
        self.cleared(NORMAL, *self.easy[1:4])
        self.assertEqual([self.of(self.a, name) for name in ("selectDifferentMutator", "selectAllMutator")], [6, 4])

    def test_special_kills_of_a_match(self):
        """Such a Triumph asks for a match with so many, several times over."""
        for specials in 29, 30, 45:
            self.cleared(NORMAL, *self.easy[:3], specials=specials)
        self.assertEqual([self.of(self.a, f"teamFinishPlaySkill{number}") for number in (30, 40)], [2, 1])

    def test_special_kills(self):
        me, game = self.a, self.game
        game.gameplay, game.running, game.data = NORMAL, True, b"data"
        prefab = next(key for key, one in prey.combat.table("BasePrefab/MonsterPrefab").items() if one.get("numericTier") == 1)
        for special in True, False, True:
            with patch.object(game, "specially", return_value=special):
                game.killed(types.SimpleNamespace(eid=b"foe", prefab_id=prefab), False, None)
        self.assertEqual((game.specials, self.of(me, "finishPlaySkill")), (2, 2))

    def test_points_of_a_round(self):
        for points in 29000, 30000, 41000:
            self.a.triumphs.happened("CustomEnumTrigger", points, finishSingleRoundScore=points)
        self.assertEqual(self.of(self.a, "finishSingleRoundScore"), 2)


@unittest.skipUnless(triumphs.table() and missions.script(test_rivals.MAP), "needs the tables, and the level scripts of Shifting Gates")
class Gates(test_rivals.Rivals, Counts):
    def test_nuclei(self):
        match = self.sector(2)
        a, b = self.players
        for expected in ([1, 0], [1, 0]), ([2, 0], [2, 0]):
            a.trove.hunt.until = self.now - 1
            a.trove.hunt.tick(self.now)
            self.assertEqual([self.of(one, "troveBlueprintGet", 5) for one in (a, b)], expected[0])
        mates = match.camps[a] == match.camps[b]
        self.assertEqual([self.of(one, "troveBlueprintTeamGet") for one in (a, b)], [1, int(mates)])

    def test_echoes(self):
        me = self.player("9")
        me.research.stored(35, False)
        me.research.stored(5, True)
        self.assertEqual(self.of(me, "troveCollectProgress"), 40)

    def test_weekly_quests(self):
        me = self.player("9")
        state, wanted = me.research.state(), triumphs.handbook.wanted
        task = next(key for key in state["tasks"] if wanted(key).get("listenEvent"))
        want = wanted(task)
        facts = {name: value[0] if isinstance(value, list) else value for name, value in (want.get("condition") or {}).items() if name != "customEnum"}
        facts.update({name: value for name, (_, value) in (want.get("condition") or {}).get("customEnum", {}).items()})
        for _ in range(2):  # a second time it is done already
            me.research.happened(want["listenEvent"], want.get("targetValue", 1), **facts)
        done = sum(one[0] == 1 for one in state["tasks"].values())
        self.assertGreaterEqual(done, 1)
        self.assertEqual(self.of(me, "troveWeeklyTask", 10), done)


if __name__ == "__main__":
    unittest.main()
