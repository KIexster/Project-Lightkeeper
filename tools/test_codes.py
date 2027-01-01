"""Prison passcode rules without game data: server/codes.py."""
import importlib.util
import os
import random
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
            acts=types.SimpleNamespace(code=None, clock=None),
        )

    def make(self, props):
        eid = f"eid-{len(self.created)}"
        self.created.append((eid, props))
        self.session.guids[eid] = object()
        return eid

    def script(self, terminals, halves=False, screens=("back", "front"), **more):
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
        for name in screens:
            things[name] = {"Type": "Back" if "back" in name else "Front", "Edit": {"editName": name}, "Property": {"charid": name}}
        missions.script = lambda dungeon: things
        missions.place = lambda thing: (0.0, 0.0, 0.0)
        missions.ids = lambda things, key: {}
        original_nearer = codes.Code.nearer
        with patch.object(codes.Code, "nearer", return_value=(0.0, 0.0, 0.0)):
            code = codes.Code(self.session, screens, terminals, halves=halves, **more)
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

    def ordered(self, nodes, count=4, screens=("back", "front")):
        wiped, lines = [], {}
        self.session.crew.wipe = lambda: wiped.append(1)
        self.session.entity_call = lambda *args, **more: None
        self.session.set_attr = lambda eid, path, value: lines.update({path[1]: value})
        shows = patch.object(codes.strikes, "objective",
                             lambda session, node, title, text, count, number, seconds=0.0: lines.update({node: (text, count, seconds)}))
        shows.start()
        self.addCleanup(shows.stop)
        code = self.script([(f"terminal-{k}", f"screen-{k}") for k in range(count)], halves=True, lethal=True, nodes=nodes, screens=screens)
        self.session.acts.code = code
        return code, wiped, lines

    def test_in_the_order_of_the_nodes(self):
        """The harder form: what the client needs to show the two parts one after the other, and only that order is right."""
        random.seed(1)  # else one of the 14 orders is missing now and then
        places = set()
        for nodes in (2, 4):
            for _ in range(60):
                self.setUp()
                code, wiped, lines = self.ordered(nodes)
                sign = next(props for eid, props in self.created if eid == code.signs[0])
                outer, inner, each = sign["randomGraphicTagIdx"], sign["randomGraphicPointTagIdx"], sign["loopShowDt"]
                places.add((nodes, outer, inner))
                self.assertEqual((sign["inHardMode"], sign["teachScreen"]), (True, nodes == 2))
                self.assertAlmostEqual(sign["graphicTagShowTime"] - outer * each, sign["graphicPointTagShowTime"] - inner * each)  # one clock
                shows = {eid: next(props for one, props in self.created if one == screen)["halfPatternFlag"] for eid, screen in code.terminals.items()}
                first, second = [eid for _, eid in code.order]
                self.assertEqual(shows[first], codes.OUTER if outer < inner else codes.INNER)
                before = code.node
                self.assertFalse(code.use(first))
                self.assertEqual(self.props[code.signs[0]]["halfFlag"], 1 if outer < inner else 10)
                self.assertNotEqual(code.node, before)  # the client would not show the clock in the same one
                self.assertEqual((lines[before], lines[code.node]), (None, (codes.SECOND, 1, codes.WINDOW)))
                self.assertTrue(code.use(second))
                self.assertEqual((self.props[code.signs[0]]["halfFlag"], wiped, lines), (codes.BRIGHT, [], dict.fromkeys(lines)))
        self.assertEqual(len(places), 2 + 4 * 3)  # every order comes up

    def test_the_time_of_the_control_room_is_seen(self):
        """The line of the passcode covers the objective, so it has the clock of the room, or its own if that one is over sooner."""
        for left, first, second in ((100.0, 100.0, codes.WINDOW), (12.0, 12.0, 12.0)):
            self.setUp()
            self.session.acts.clock = types.SimpleNamespace(left=left)
            code, _, lines = self.ordered(4)
            self.assertEqual(lines[code.node][2], first)
            code.use(code.order[0][1])
            self.assertEqual(lines[code.node][2], second)

    def test_who_is_alone_has_longer_in_the_middle(self):
        for members, count, screens, seconds in ((1, 8, ("back-1", "front-1", "back-2", "front-2"), 60.0),
                                                 (2, 8, ("back-1", "front-1", "back-2", "front-2"), 30.0),
                                                 (1, 4, ("back", "front"), 30.0)):
            self.setUp()
            code, _, lines = self.ordered(4, count, screens)
            self.session.crew.members, later = lambda: [1, 2][:members], []
            self.session.later = lambda wait, *rest: later.append(wait)
            code.use(code.order[0][1])
            self.assertEqual((later, lines[code.node][2]), ([seconds], seconds))

    def test_two_screens_and_eight_terminals(self):
        """In the middle: every part is there once, and the four of the two signs have to be entered in the order of one clock."""
        for _ in range(40):
            self.setUp()
            code, wiped, lines = self.ordered(4, 8, ("back-1", "front-1", "back-2", "front-2"))
            made = dict(self.created)
            left, right = (made[sign] for sign in code.signs)
            turns = [one[name] for one in (left, right) for name in ("randomGraphicTagIdx", "randomGraphicPointTagIdx")]
            self.assertEqual(sorted(turns), [0, 1, 2, 3])
            own = [made[screen] for screen in code.terminals.values()]
            self.assertEqual({(one["graphicTag"], one["graphicPointTag"]) for one in own}, {(k, 0) for k in codes.OUTSIDE} | {(0, k) for k in codes.INSIDE})
            self.assertNotEqual(left["graphicTag"], right["graphicTag"])
            self.assertNotEqual(left["graphicPointTag"], right["graphicPointTag"])
            wanted = [part for _, part in sorted(zip(turns, [
                (left["graphicTag"], 0), (0, left["graphicPointTag"]), (right["graphicTag"], 0), (0, right["graphicPointTag"])]))]
            entered = [eid for _, eid in code.order]
            self.assertEqual([(made[code.terminals[eid]]["graphicTag"], made[code.terminals[eid]]["graphicPointTag"]) for eid in entered], wanted)
            for k, eid in enumerate(entered[:3], 1):
                self.assertFalse(code.use(eid))
                self.assertEqual(lines[code.node], (codes.NEXT, k, codes.WINDOW * codes.LONGER))
            self.assertEqual(sum(self.props[sign]["halfFlag"] for sign in code.signs), 22 - (1 if turns.index(3) % 2 == 0 else 10))
            self.assertTrue(code.use(entered[3]))
            self.assertEqual(([self.props[eid]["Status_state"] for eid in (*code.backs, *code.signs)], wiped), ([codes.RIGHT] * 4, []))

    def test_out_of_turn_or_too_late(self):
        code, wiped, lines = self.ordered(4)
        first, second = [eid for _, eid in code.order]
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
        self.assertEqual((len(wiped), code.taken, self.props[code.signs[0]]["halfFlag"]), (2, set(), codes.DARK))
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
