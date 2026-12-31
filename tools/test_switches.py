"""Cabal switch-panel rules without game data: server/switches.py."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path

exploration = types.ModuleType("exploration")
exploration.show_chest = lambda session, box: setattr(session, "chest", box)
training = types.ModuleType("training")
training.TARGET = {}
sys.modules["exploration"] = exploration
sys.modules["training"] = training

path = Path(__file__).resolve().parent.parent / "server" / "switches.py"
spec = importlib.util.spec_from_file_location("switches", path)
switches = importlib.util.module_from_spec(spec)
spec.loader.exec_module(switches)


class SwitchTest(unittest.TestCase):
    def setUp(self):
        self.removed = []
        self.created = []
        self.session = types.SimpleNamespace(
            area_switches={},
            create_in_space=lambda kind, props, spot: self.make(props, spot),
            remove_entity=lambda eid: self.removed.append(eid),
        )

    def make(self, props, spot):
        eid = f"ball-{len(self.created)}"
        self.created.append((eid, props, spot))
        return eid

    def test_panel_starts_in_requested_state(self):
        places = {(0, 0): [0.0, 0.0, 0.0], (0, 1): [1.3, 0.0, 0.0]}
        panel = switches.Panel(self.session, {"treasureID": 1}, places, {(0, 0)})
        self.assertEqual(panel.on, {(0, 0)})
        self.assertEqual(len(panel.balls), 2)

    def test_hit_toggles_orthogonal_neighbors_in_one_order(self):
        places = {(0, 0): [0.0, 0.0, 0.0], (0, 1): [1.3, 0.0, 0.0],
                  (1, 0): [0.0, 1.3, 0.0], (1, 1): [1.3, 1.3, 0.0]}
        panel = switches.Panel(self.session, {"treasureID": 1}, places, set())
        panel.hit((0, 0))
        self.assertEqual(panel.on, {(0, 0), (0, 1), (1, 0)})
        panel.hit((0, 1))
        self.assertEqual(panel.on, {(1, 0), (1, 1)})

    def test_all_off_is_solved(self):
        places = {(0, 0): [0.0, 0.0, 0.0], (0, 1): [1.3, 0.0, 0.0]}
        panel = switches.Panel(self.session, {"treasureID": 1}, places, {(0, 0), (0, 1)})
        panel.hit((0, 0))
        self.assertEqual(panel.on, set())
        self.assertEqual(self.session.chest, {"treasureID": 1})

    def test_all_on_is_solved(self):
        places = {(0, 0): [0.0, 0.0, 0.0], (0, 1): [1.3, 0.0, 0.0]}
        panel = switches.Panel(self.session, {"treasureID": 1}, places, set())
        panel.on = set(places)
        panel.hit((10, 10))
        self.assertEqual(panel.on, set(places))
        self.assertEqual(self.session.chest, {"treasureID": 1})


if __name__ == "__main__":
    unittest.main()
