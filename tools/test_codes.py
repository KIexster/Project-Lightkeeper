"""Prison passcode rules without game data: server/codes.py."""
import importlib.util
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

missions = types.ModuleType("missions")
missions.script = lambda dungeon: {}
missions.place = lambda thing: (0.0, 0.0, 0.0)
missions.ids = lambda things, key: {}
strikes = types.ModuleType("strikes")
strikes.usable = lambda *args, **kwargs: {}
strikes.objective = lambda *args, **kwargs: None
sys.modules["missions"] = missions
sys.modules["strikes"] = strikes

path = Path(__file__).resolve().parent.parent / "server" / "codes.py"
spec = importlib.util.spec_from_file_location("codes", path)
codes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(codes)


class CodeTest(unittest.TestCase):
    def setUp(self):
        self.props = {}
        self.removed = []
        self.created = []
        self.session = types.SimpleNamespace(
            dungeon=1,
            avatar_id=b"avatar",
            guids={},
            crew=types.SimpleNamespace(members=lambda: []),
            create_in_space=lambda kind, props, spot: self.make(props),
            set_attr=lambda eid, path, value: None,
            set_props=lambda eid, props: self.props.setdefault(eid, {}).update(props),
            remove_entity=lambda eid: self.removed.append(eid),
            later=lambda *args, **kwargs: None,
            step=lambda: None,
            acts=types.SimpleNamespace(code=None),
        )

    def make(self, props):
        eid = f"eid-{len(self.created)}"
        self.created.append((eid, props))
        self.session.guids[eid] = object()
        return eid

    def script(self, terminals, halves=False):
        by_name = {}
        things = {}
        screen_names = []
        for index, (terminal, screen) in enumerate(terminals):
            terminal_key = f"terminal-{index}"
            screen_key = f"screen-{index}"
            by_name[terminal] = terminal_key
            by_name[screen] = screen_key
            things[terminal_key] = {"Type": "Terminal", "Edit": {"editName": terminal},
                                    "Property": {"charid": f"t{index}"}}
            things[screen_key] = {"Type": "Screen", "Edit": {"editName": screen},
                                  "Property": {"charid": f"s{index}"}}
            screen_names.append(screen)
        back, front = "back", "front"
        by_name.update({back: "back", front: "front"})
        things["back"] = {"Type": "Back", "Edit": {"editName": back}, "Property": {"charid": "back"}}
        things["front"] = {"Type": "Front", "Edit": {"editName": front}, "Property": {"charid": "front"}}
        missions.script = lambda dungeon: things
        missions.place = lambda thing: (0.0, 0.0, 0.0)
        missions.ids = lambda things, key: {}
        original_nearer = codes.Code.nearer
        with patch.object(codes.Code, "nearer", return_value=(0.0, 0.0, 0.0)):
            code = codes.Code(self.session, (back, front), terminals, halves=halves)
        return code

    def test_order_of_correct_halves_is_not_required(self):
        code = self.script([("terminal-a", "screen-a"), ("terminal-b", "screen-b")], halves=True)
        correct = list(code.right)
        self.assertEqual(len(correct), 2)
        self.assertFalse(code.done)
        self.assertFalse(code.use(correct[1]))
        self.assertFalse(code.done)
        self.assertTrue(code.use(correct[0]))
        self.assertTrue(code.done)

    def test_wrong_terminal_can_be_retried_after_clear(self):
        code = self.script([("terminal-a", "screen-a"), ("terminal-b", "screen-b")])
        wrong = next(eid for eid in code.terminals if eid not in code.right)
        self.assertFalse(code.use(wrong))
        screen = code.terminals[wrong]
        code.clear(wrong, screen)
        self.assertNotIn(wrong, code.wrong)
        self.assertTrue(code.use(wrong) is False or code.done)

    def test_expire_requires_matching_token_and_active_code(self):
        code = self.script([("terminal-a", "screen-a")])
        code.timer = object()
        code.taken = set(code.terminals)
        code.right = set(code.terminals)
        token = code.timer
        self.session.acts.code = code
        code.expire(object())
        self.assertIs(code.timer, token)
        taken = set(code.taken)
        code.expire(token)
        self.assertIsNone(code.timer)
        self.assertEqual(code.right, taken)


if __name__ == "__main__":
    unittest.main()
