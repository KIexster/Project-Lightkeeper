"""What the robots (robots.py) have found, and a few courses that they play: python -I tools/test_robots.py
It needs the tables and the level scripts of your copy."""
import asyncio
import os
import subprocess
import sys
import types
import unittest
from unittest.mock import patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
import simfight  # noqa: E402
import combat  # noqa: E402
import courses  # noqa: E402
import crota  # noqa: E402
import missions  # noqa: E402
import prologue  # noqa: E402
import strikes  # noqa: E402

TANKS = "M7_Cabal_GoliathTank_stage1_Base", "M7_Cabal_GoliathTank_stage2_Base"
ABYSS = 200605  # Crota's End: a part with runes


class Found(unittest.TestCase):
    def setUp(self):
        self.session = simfight.session()
        self.addCleanup(patch.stopall)
        patch.object(asyncio, "get_running_loop", lambda: types.SimpleNamespace(call_later=lambda *args: None)).start()

    def test_a_cannon_runs_empty(self):
        """A weapon that he has picked up is not in his backpack: each shot was an error, and its bullets stayed."""
        session, number = self.session, courses.ARMS[next(iter(courses.ARMS))][0]
        session.combat.props()
        session.ammo, session.slot = {"kinetic": ["U", "aw01c01", 30, 90]}, "kinetic"
        session.weapons = {"U": {"weaponID": "aw01c01", "level": 1}}
        strikes.arm(session, number, b"cannon", {}, loaded=True)
        self.assertEqual(session.slot, strikes.HAND)
        bullets = session.ammo[strikes.HAND][2]
        shots = []
        session.acts.fired = shots.append
        for shot in range(101, 104):
            session.cs_SkillLite__HandleTotalSkillLiteEventFromRPC(session.avatar_id, [[session.avatar_id.decode(), prologue.CMD_SKILL, {
                prologue.KEY_ID: shot, prologue.KEY_SHOT: shot}]])
        self.assertEqual((session.ammo[strikes.HAND][2], len(shots)), (bullets - 3, 3))

    def test_the_body_of_the_tank(self):
        """One of its weak spots has no bones in the table: a shot at anything else was an error, and cost it nothing."""
        for tank in TANKS:
            self.assertTrue(any("activeBoneList" not in spot for spot in combat.weak_spots(tank).values()))
            for part in ({}, {combat.KEY_HIT_PART: "Bone_Body"}):
                amount, weak = self.session.combat.strength({"weaponID": "aw01c01", "level": 1}, False, tank, {combat.KEY_HIT_POS: [0.0, 0.0, 0.0], **part})
                self.assertGreater(amount, 0)
                self.assertFalse(weak)
            self.assertIsNone(combat.spot(tank, "Bone_Body"))

    def test_he_leaves_while_the_runes_are_lit(self):
        """He is in the next place already when the old one is cleared away: that was an error, and he never got there."""
        session = self.session
        step = next(step for step in prologue.story_of(ABYSS) if step.get("runes"))
        session.dungeon = session.mission = ABYSS
        session.space_id, session.guids[session.avatar_id] = "there", 1
        session.acts.altar = altar = crota.Altar(session, *step["altar"], step["at"])
        for key in step["runes"]:
            altar.shots[session.acts.set(key, None)] = key, True
        shown = {*altar.shots}
        self.assertFalse(shown - session.in_space.keys())
        session.enter_space(strikes.HAVEN, (0.0, 0.0, 0.0), 0.0)
        self.assertEqual((session.spaceno, session.dungeon, session.acts.altar), (strikes.HAVEN, None, None))


@unittest.skipUnless(missions.script(ABYSS), "the level scripts are missing: run Prepare again")
class Robots(unittest.TestCase):
    def test_some_courses(self):
        """One alone, two and three, with accidents. All of them: see robots.py."""
        done = subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "robots.py"), "--tables", simfight.gate.TABLES,
                               "--only", "1210004,602601,1050101", "--seconds", "60"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(done.returncode, 0, done.stdout[-3000:] + done.stderr[-2000:])
        self.assertIn("3 of 3 courses", done.stdout)
        self.assertIn(", 3 to the end", done.stdout)

    def test_a_whole_fireteam(self):
        """Six in the harder form of the Deathsingers: three rooms at once."""
        done = subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "robots.py"), "--tables", simfight.gate.TABLES,
                               "--only", "1050103", "--players", "6", "--seconds", "60"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(done.returncode, 0, done.stdout[-3000:] + done.stderr[-2000:])
        self.assertIn(", 1 to the end", done.stdout)

    def test_some_fights_of_the_front_lines(self):
        done = subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "robots_front.py"), "--tables", simfight.gate.TABLES,
                               "--seconds", "8"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(done.returncode, 0, done.stdout[-3000:] + done.stderr[-2000:])
        self.assertIn(" 0 faults", done.stdout)


if __name__ == "__main__":
    unittest.main()
