"""Recorded-character import behavior without game data: server/newcomers.py."""
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

gate = types.ModuleType("gate")
gate.DB = types.SimpleNamespace(path="/runtime/gate_db.json", data={"recordings": {}, "avatars": {}},
                                add_avatar=lambda avatar: gate.DB.data["avatars"].setdefault(avatar["roleid"], avatar),
                                save=lambda: None)
sys.modules["gate"] = gate

path = Path(__file__).resolve().parent.parent / "server" / "newcomers.py"
spec = importlib.util.spec_from_file_location("newcomers", path)
newcomers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(newcomers)


class NewcomersTest(unittest.TestCase):
    def test_waiting_lists_only_new_or_changed_files(self):
        with tempfile.TemporaryDirectory() as folder:
            gate.DB.data["recordings"] = {}
            gate.DB.path = os.path.join(folder, "gate_db.json")
            os.makedirs(os.path.join(folder, "recordings"), exist_ok=True)
            archive = os.path.join(folder, "recordings", "new.zip")
            with open(archive, "wb") as file:
                file.write(b"x")
            name, path, state = next(newcomers.waiting())
            self.assertEqual(name, "new.zip")
            self.assertEqual(state[0], 1)
            gate.DB.data["recordings"]["new.zip"] = state
            self.assertEqual(list(newcomers.waiting()), [])

    def test_waiting_ignores_unrelated_files(self):
        with tempfile.TemporaryDirectory() as folder:
            gate.DB.path = os.path.join(folder, "gate_db.json")
            os.makedirs(os.path.join(folder, "recordings"), exist_ok=True)
            with open(os.path.join(folder, "recordings", "note.txt"), "w") as file:
                file.write("x")
            gate.DB.data["recordings"] = {}
            self.assertEqual(list(newcomers.waiting()), [])


if __name__ == "__main__":
    unittest.main()
