"""What players reported on 2026-12-31: READY in Sparrow Racing, the nitrogen, the point and the towers of the Fulminator, and Legacy.
python -I tools/test_player_reports.py. Needs your own runtime/tables, see simfight.py."""
import math
import os
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
import simfight  # noqa: E402
import combat  # noqa: E402
import contracts  # noqa: E402
import courses  # noqa: E402
import gate  # noqa: E402
import legacy  # noqa: E402
import missions  # noqa: E402
import prologue  # noqa: E402
import races  # noqa: E402


class Names(unittest.TestCase):
    def test_no_handler_has_only_a_number(self):
        """The client's call has a name then, and a handler under the number is never found."""
        self.assertEqual([name for name in dir(gate.GateSession) if name.startswith("cs_#")], [])

    def test_the_numbers_of_the_calls(self):
        for name, number in (("Gameplay.ChoseRoleOperate", 1471176202), ("Interact.ClientTeleportEntrance", 1773534942),
                             ("SureChooseSpiling", 1265259860)):
            self.assertEqual(gate.rpc_index(name), number)
            self.assertTrue(hasattr(gate.GateSession, "cs_" + name.replace(".", "__")), name)
            self.assertEqual(gate.RPC_NAMES.get(number), name)


class Race(unittest.TestCase):
    def test_ready(self):
        me = simfight.session()
        me.cs_Gameplay__ChoseRoleOperate(me.avatar_id, 1)
        self.assertIsNone(me.race.ready)  # nobody has asked him
        me.race.ready = False
        for state in (1, 0, 1):
            me.cs_Gameplay__ChoseRoleOperate(me.avatar_id, state)
            self.assertIs(me.race.ready, bool(state))

    def test_nobody_flies_for_nitrogen(self):
        race = simfight.session().race
        for way, ground, wanted in ((13.0, 10.0, 10.0), (9.5, 10.0, 9.5)):
            race.level = Mock(place=lambda group: (0.0, ground, 0.0))
            race.beside = lambda place: (0, (1.0, way, 2.0), 0.5)
            self.assertEqual(race.on_track("1"), ((1.0, wanted, 2.0), 0.5))
        self.assertLess(races.ABOVE, 1.0)


class Fulminator(unittest.TestCase):
    PLACE = 300205

    def setUp(self):
        if not missions.script(self.PLACE):
            self.skipTest("No level script of the strike")

    def test_the_point_is_as_wide_as_its_circle(self):
        self.assertEqual(contracts.reach({}), contracts.RADIUS)
        wide = [contracts.reach(thing) for thing in missions.script(self.PLACE).values() if thing.get("Property", {}).get("occupyDataList")]
        self.assertIn(9.0, [round(one, 3) for one in wide])
        me = simfight.session()
        point = contracts.Point(Mock(session=me), b"eid", (0.0, 0.0, 0.0), 10, radius=9.0)
        self.assertEqual(point.radius, 9.0)

    def test_a_weapon_breaks_a_tower(self):
        me = simfight.session()
        step = next(step for step in missions.plan(self.PLACE) if "kind" in step)
        most = combat.growth(me.combat.level)["mechanismsHp"]
        self.assertLessEqual(me.acts.toughness(step), most)
        me.acts.step, me.acts.things, me.entity_call = step, {b"tower": 100.0}, Mock()
        with patch.object(me, "set_props"):
            self.assertTrue(me.acts.hit(b"tower", lambda kind: 40.0, me, [0.0, 1.0, 0.0]))
        shown = [call for call in me.entity_call.call_args_list if call.args[0] == "Behavior.ShowDamageHintList"]
        self.assertEqual([call.args[1][0][2] for call in shown], [40.0])


class Legacy(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        clock = patch.object(legacy, "time", Mock(monotonic=lambda: self.now))
        clock.start()
        self.addCleanup(clock.stop)
        self.me = me = simfight.session()
        me.entity_call = Mock()
        self.run_ = run = me.legacy
        self.there, self.alive, run.carried = True, True, 7
        run.team, run.up = lambda: [run], lambda: [run] if self.alive else []
        run.near = lambda name, metres, one=None: self.there
        run.store = Mock(side_effect=lambda one: setattr(one, "carried", 0))

    def skills(self):
        return [call.args[1][0] for call in self.me.entity_call.call_args_list if call.args[0] == "SkillLite.HandleTotalSkillLiteEventFromRPC"]

    def test_he_puts_it_in(self):
        self.run_.bring()
        (who, command, data), = self.skills()
        self.assertEqual((who, command, data[prologue.KEY_SKILL]), (self.me.avatar_id.decode(), prologue.CMD_START, legacy.PUT))
        self.now += 0.3
        self.run_.bring()
        self.run_.store.assert_not_called()
        self.now += legacy.PUT_TIME
        self.run_.bring()
        self.run_.store.assert_called_once()
        self.run_.carried = 1  # picked up beside it
        self.run_.bring()
        self.assertEqual((self.run_.store.call_count, len(self.skills())), (2, 1))
        self.there, self.run_.carried = False, 3
        self.run_.bring()
        self.there = True
        self.run_.bring()
        first, second = self.skills()
        self.assertNotEqual(first[2][prologue.KEY_ID], second[2][prologue.KEY_ID])

    def test_not_when_he_dies(self):
        self.run_.bring()
        self.alive = False
        self.now += 5
        self.run_.bring()
        self.alive, self.there = True, False
        self.run_.bring()
        self.run_.store.assert_not_called()
        self.assertEqual(self.run_.carried, 7)


if __name__ == "__main__":
    unittest.main()
