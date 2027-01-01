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

    def script(self, terminals, halves=False, **more):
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
            code = codes.Code(self.session, (back, front), terminals, halves=halves, **more)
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

    def ordered(self, nodes):
        wiped, lines = [], {}
        self.session.crew.wipe = lambda: wiped.append(1)
        self.session.entity_call = lambda *args, **more: None
        self.session.set_attr = lambda eid, path, value: lines.update({path[1]: value})
        shows = patch.object(codes.strikes, "objective",
                             lambda session, node, title, text, count, number, seconds=0.0: lines.update({node: (text, count, seconds)}))
        shows.start()
        self.addCleanup(shows.stop)
        code = self.script([(f"terminal-{k}", f"screen-{k}") for k in range(4)], halves=True, lethal=True, nodes=nodes)
        self.session.acts.code = code
        return code, wiped, lines

    def test_in_the_order_of_the_nodes(self):
        """The harder form: what the client needs to show the two parts one after the other, and only that order is right."""
        places = set()
        for nodes in (2, 4):
            for _ in range(60):
                self.setUp()
                code, wiped, lines = self.ordered(nodes)
                sign = next(props for eid, props in self.created if eid == code.sign)
                outer, inner, each = sign["randomGraphicTagIdx"], sign["randomGraphicPointTagIdx"], sign["loopShowDt"]
                places.add((nodes, outer, inner))
                self.assertEqual((sign["inHardMode"], sign["teachScreen"]), (True, nodes == 2))
                self.assertAlmostEqual(sign["graphicTagShowTime"] - outer * each, sign["graphicPointTagShowTime"] - inner * each)  # one clock
                shows = {eid: next(props for one, props in self.created if one == screen)["halfPatternFlag"] for eid, screen in code.terminals.items()}
                first, second = [eid for _, eid, _ in code.order]
                self.assertEqual(shows[first], codes.OUTER if outer < inner else codes.INNER)
                before = code.node
                self.assertFalse(code.use(first))
                self.assertEqual(self.props[code.sign]["halfFlag"], 1 if outer < inner else 10)
                self.assertNotEqual(code.node, before)  # the client would not show the clock in the same one
                self.assertEqual((lines[before], lines[code.node]), (None, (codes.SECOND, 1, codes.WINDOW)))
                self.assertTrue(code.use(second))
                self.assertEqual((self.props[code.sign]["halfFlag"], wiped, lines), (codes.BRIGHT, [], dict.fromkeys(lines)))
        self.assertEqual(len(places), 2 + 4 * 3)  # every order comes up

    def test_out_of_turn_or_too_late(self):
        code, wiped, lines = self.ordered(4)
        first, second = [eid for _, eid, _ in code.order]
        before = code.node
        self.assertFalse(code.use(second))  # a right one, but not yet
        self.assertNotEqual(code.node, before)
        self.assertEqual(lines[code.node], (codes.ORDER, 0, 0.0))
        self.assertEqual((len(wiped), code.taken, code.right), (1, set(), {first, second}))
        code.use(second)  # it is still red: that does nothing more
        self.assertEqual(len(wiped), 1)
        code.clear(second, code.terminals[second])
        code.use(first)
        code.use(next(eid for eid in code.terminals if eid not in (first, second)))  # a wrong one after the first: from the start
        self.assertEqual((len(wiped), code.taken, self.props[code.sign]["halfFlag"]), (2, set(), codes.DARK))
        code.use(first)
        late = code.timer
        code.expire(late)
        self.assertEqual((len(wiped), code.taken), (3, set()))
        code.use(first)
        self.assertTrue(code.use(second))
        code.expire(late)  # the clock of before
        self.assertEqual((len(wiped), code.done, set(lines.values())), (3, True, {None}))
        code.remove()


if __name__ == "__main__":
    unittest.main()
