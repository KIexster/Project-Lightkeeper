"""The number of the first mission is sent once, with the player himself (docs/prologue.md): python -I tools/test_first_mission.py. Without the game; needs
your own runtime/tables, see simfight.py."""
import os
import sys
import unittest
from unittest.mock import patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
import simfight  # noqa: E402
import gate  # noqa: E402


class Number(unittest.TestCase):
    def sent(self, me, dungeon):
        """The numbers that the client gets when he goes there."""
        found = []
        with patch.object(me, "set_props", lambda eid, props: found.append(props["Dungeon_dgNo"]) if "Dungeon_dgNo" in props else None):
            me.begin_mission(dungeon)
        return found

    def test_not_again_after_the_login(self):
        me = simfight.session()
        me.has_number = gate.PROLOGUE_M1
        self.assertEqual(self.sent(me, gate.PROLOGUE_M1), [])

    def test_everywhere_else_as_before(self):
        me = simfight.session()
        me.has_number = gate.PROLOGUE_M1
        self.sent(me, gate.PROLOGUE_M1)
        self.assertEqual(self.sent(me, None), [0])
        self.assertEqual(self.sent(me, gate.PROLOGUE_M1), [gate.PROLOGUE_M1])
        self.assertEqual(self.sent(me, 601901), [601901])


if __name__ == "__main__":
    unittest.main()
