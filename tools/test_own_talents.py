#!/usr/bin/env python3
"""The six talents of a new character's own (server/own_talents.py). Needs no files of the game."""
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

os.environ["DRGATE_DB"] = os.path.join(tempfile.mkdtemp(), "gate_db.json")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import gate  # noqa: E402,F401  the others need it first
import inborn  # noqa: E402
import kits  # noqa: E402
import own_talents  # noqa: E402
import relics  # noqa: E402
import roster  # noqa: E402
import roster_kit  # noqa: E402
import talents  # noqa: E402
import threads  # noqa: E402
import traits  # noqa: E402

ns = types.SimpleNamespace
DOES = [{"threads": {"stronger": 0.5, "feeds": 2}}, {"marked": {"harm": 0.25, "longer": 3}}, {"swarm": {"bounces": 1, "stronger": 0.5}},
        {"wild": {"overshield": 400, "guard": 0.2}}, {"kills": {"energy": 0.1, "bar": 5}}, {"blows": {"swarm": 0.5, "kill": 0.1, "most": 0.15}}]
SAID = [{"name": f"Talent {n}", "text": f"Text {n}", "does": does} for n, does in enumerate(DOES, 1)]
SWARM = {"when": "cast", "do": "swarm", "damage": 40}
THREAD = {"when": "cast", "do": "thread", "seconds": 2, "damage": 10, "heal": 4, "look": "nanites", "mark": 6}


def character(**more):
    return roster.check({"id": "h901", "name": "One", "kit": {
        "like": "h103", "first": {"blank": True, "rules": [THREAD]}, "second": {"blank": True, "rules": [SWARM]}, "passive": {"bar": {}}}, "talents": SAID, **more}, "h901")


class Written(unittest.TestCase):
    def test_check(self):
        said = character()["talents"]
        self.assertEqual([one["name"] for one in said], [f"Talent {n}" for n in range(1, 7)])
        self.assertEqual(said[3]["does"], {"wild": {"overshield": 400, "seconds": 8, "guard": 0.2}})
        self.assertEqual(character(talents=None)["talents"], [])
        for bad in SAID[:5], {}, [*SAID[:5], {**SAID[5], "does": {}}], [*SAID[:5], {**SAID[5], "does": {"more": {}}}], [*SAID[:5], {**SAID[5], "text": ""}], \
                [*SAID[:5], {**SAID[5], "does": {"marked": {"harm": 7}}}], [*SAID[:5], {**SAID[5], "does": {"marked": {"harm": True}}}], [*SAID[:5], {"name": "x"}], \
                [*SAID[:5], {**SAID[5], "does": {"marked": {"other": 1}}}]:
            with self.assertRaises(ValueError, msg=bad):
                character(talents=bad)
        with self.assertRaises(ValueError):  # they live on the bar
            character(kit={"like": "h103"})

    def test_rows(self):
        skills, fields = own_talents.rows(111, SAID)
        self.assertEqual([(like, key) for like, key, _ in skills], [(1975, 111000 + n) for n in range(1, 7)])
        self.assertEqual((skills[1][2]["tipTitle"], skills[1][2]["detailedDesc"], skills[1][2]["tipsTitleID"]), ("Talent 2", "Text 2", None))
        self.assertEqual((fields["talent_1"], fields["talent_6"], fields["halo_0"]), ("111001", "111006", None))
        self.assertEqual(own_talents.rows(111, []), ([], {}))
        self.assertEqual(roster.games(111001), 111001)  # not an ability on another button


class Worked(unittest.TestCase):
    def setUp(self):
        self.said = character()
        self.clock, self.spots = [100.0], {b"A": (0.0, 0.0, 8.0), b"B": (4.0, 0.0, 8.0), b"C": (8.0, 0.0, 8.0)}
        for patch in (mock.patch.object(roster, "everybody", lambda: {"h901": self.said}), mock.patch.object(kits, "time", ns(monotonic=lambda: self.clock[0])),
                      mock.patch.object(threads, "time", ns(monotonic=lambda: self.clock[0]))):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(threads.marked.clear)
        skills = ns(form=None, leaving=False, own=[9019001, 9019002], prolong=mock.Mock(), refund=mock.Mock(),
                    place=lambda skill: {9019001: "activeSkill_1", 9019002: "activeSkill_2"}.get(skill))
        self.session = ns(characters=ns(role="h901"), position=(0.0, 0.0, 0.0), combat=ns(dead=False), spaceno=7, abilities=skills, avatar_id=b"P", guids=set(), buffs=ns(on={}))
        self.has = set(range(1, 7))
        self.traits = ns(session=self.session, role="h103", owner="h901", until={}, scenery=None, always=lambda monster: 0, usable=True, weak=False, shield=mock.Mock(),
                         talent=lambda role, which: role == "h901" and which in self.has)
        kit = self.kit = self.traits.kit = roster_kit.of(self.traits, self.said["parts"])
        self.later = []
        kit.strike, kit.grown, kit.later = mock.Mock(), lambda amount, skill: amount, lambda seconds, do: self.later.append(do)
        kit.near = lambda at, radius, skip=(), most=None: [who for who in self.spots if who not in skip][:most]
        kit.spot = self.spots.get

    def level(self):
        return kit_level if (kit_level := round(self.kit.amounts[9019006], 3)) else 0

    def flies(self):
        """All that is on its way arrives, one after the other: [(enemy, damage)]."""
        self.kit.strike.reset_mock()
        while self.later:
            self.later.pop(0)()
        return [call.args[:2] for call in self.kit.strike.call_args_list]

    def test_threads(self):
        seen = []
        with mock.patch.object(roster_kit.Made, "do_thread", lambda kit, rule, *rest: seen.append((rule["damage"], rule["heal"], rule["mark"]))):
            rule, = self.kit.rules["activeSkill_1"]
            self.kit.do_thread(rule, None, 1, None)
            self.kit.do_thread({**rule, "after": 1.0}, None, 1, None)  # it comes back without
            self.has = set()
            self.kit.do_thread(rule, None, 1, None)
        self.assertEqual(seen, [(15.0, 6.0, 9.0), (10.0, 4.0, 6.0), (10.0, 4.0, 6.0)])
        self.kit.drew(2)
        self.assertEqual(self.level(), 6)
        self.has = {1}
        self.kit.drew(2)
        self.assertEqual(self.level(), 16)

    def test_marked(self):
        self.assertEqual(self.kit.always(b"A"), 0.0)
        threads.mark(self.session, b"A", lambda: self.spots[b"A"], 6)
        self.assertEqual((self.kit.always(b"A"), self.kit.always(b"B")), (0.25, 0.0))
        self.has = {1}
        self.assertEqual(self.kit.always(b"A"), 0.0)
        self.has = {2}
        self.clock[0] += 7
        self.assertEqual(self.kit.always(b"A"), 0.0)

    def test_swarm(self):
        rule, = self.kit.rules["activeSkill_2"]
        self.kit.do_swarm(rule, None, 9019002, None)
        self.kit.amounts[9019006] = 50.0
        with mock.patch.object(roster_kit.Made, "struck", lambda *_: None):
            self.kit.struck(b"A", "gun", False, 10, 1)
            self.assertEqual(self.flies(), [(b"A", 40.0), (b"B", 60.0)])
            self.has = set()
            self.clock[0] += 1
            self.kit.struck(b"A", "gun", False, 10, 1)
            self.assertEqual(self.flies(), [(b"A", 40.0)])

    def test_wild(self):
        self.assertEqual(self.kit.guard, 0.0)
        self.kit.feed(200)
        self.traits.shield.assert_called_once_with(400, 8)
        self.assertEqual(self.kit.guard, 0.2)
        self.kit.feed(200)
        self.assertEqual(self.traits.shield.call_count, 1)

    def test_kills(self):
        with mock.patch.object(roster_kit.Made, "killed", lambda *_: None):
            self.kit.killed(b"A", "gun")
            self.assertEqual((self.level(), self.session.abilities.refund.call_count), (15, 0))
            self.kit.killed(b"A", 9019001)
            self.assertEqual(self.level(), 35)
            self.session.abilities.refund.assert_called_once_with(9019001, 0.1)
            threads.mark(self.session, b"B", lambda: None, 6)
            self.kit.killed(b"B", "gun")
            self.assertEqual((self.level(), self.session.abilities.refund.call_count), (55, 2))

    def test_blows(self):
        self.has = {6}
        self.kit.blown({b"A": (0.0, 0.0, 8.0)})
        self.assertEqual(self.flies(), [(b"B", 20.0)])
        self.kit.blown(dict(self.spots))
        self.assertEqual(self.flies(), [(b"A", 20.0)])  # nobody else there
        self.kit.blown({})
        self.assertEqual(self.flies(), [])
        with mock.patch.object(roster_kit.Made, "killed", lambda *_: None), mock.patch.object(roster_kit.Made, "tick", lambda *_: None):
            self.kit.killed(b"A", 1)
            self.session.abilities.prolong.assert_not_called()
            self.session.abilities.form = {"skillID": 1}
            for _ in range(3):
                self.kit.killed(b"A", 1)
            self.assertEqual([round(call.args[0], 3) for call in self.session.abilities.prolong.call_args_list], [0.1, 0.05])
            self.session.abilities.form = None
            self.kit.tick(self.clock[0])
            self.assertEqual(self.kit.won, 0.0)


class NothingOfTheKit(unittest.TestCase):
    def test_talents(self):
        levels = {place: 1 for place in relics.TALENTS}
        for own, whose in (SAID, (False, True)), ([], (True, False)):
            with mock.patch.object(roster, "everybody", lambda: {"h901": {"kit": "h103", "parts": {}, "talents": own}}):
                one = ns(owner="h901", role="h103", level=lambda place: levels.get(place, 0))
                self.assertEqual((traits.Traits.talent(one, "h103", 2), traits.Traits.talent(one, "h901", 2)), whose)
                saved = {"reliquaryData": {"levelData": {str(place): 1 for place in levels}}}
                session = ns(characters=ns(role="h901"), relics=ns(saved=lambda role: saved, levels={"h901": levels}))
                self.assertEqual(talents.Talents(session).has(2), whose[0])
                with mock.patch.object(relics, "abilities", lambda role, place: [str(901001 + [*relics.TALENTS].index(place))] if place in relics.TALENTS else []), \
                        mock.patch.object(inborn.abilities, "info", lambda skill: {"x": 1}):
                    self.assertEqual(len(inborn.of(session, "h901")), 0 if own else 6)  # the client has no code for his


if __name__ == "__main__":
    unittest.main()
