"""A Super in which a new character goes where he likes (server/roaming.py), without the game: python -I tools/test_roaming.py"""
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import gate  # noqa: E402, F401: first, because the others import it in a ring
import abilities  # noqa: E402
import clips  # noqa: E402
import hotfix  # noqa: E402
import roaming  # noqa: E402
import roster  # noqa: E402
import roster_kit  # noqa: E402

SKILLS = {"1": {"FireType": 51, "buttonEnum": 10}, "2": {"FireType": 50, "buttonEnum": 9}, "3": {"FireType": 3, "buttonEnum": 12},
          "256": {"FireType": 60, "buttonEnum": 4, "useEnergy": 0, "maxEnergy": 10, "cd": 1}, "2204": {"FireType": 56, "buttonEnum": 10, "useEnergy": 100, "maxEnergy": 100, "cd": 1},
          "1895": {"FireType": 51, "buttonEnum": 9, "useEnergy": 100, "maxEnergy": 100, "cd": "@x"}}
FORM = {"GraphID": "relic103", "TransformType": 1, "disableSlotList": [1, 3, 5, 14], "disableActionList": [5, 6, 7, 13, 14, 18]}
RELICS = {"102": {"activeSkill_1": ["1"], "activeSkill_2": ["2"], "superAbility": "3"}, "103": {"weaponID": "relic103", "modelIDList": ["relic103"]}}
BLAST, STEP = 9019004, 9019005


class Roaming(unittest.TestCase):
    def said(self, **roam):
        return roster.check({"id": "h901", "name": "She", "kit": {"like": "h102", "super": {"name": "Nova Warp", "roam": roam}}}, "h901")

    def rows(self, said):
        made, more = roster.moved(said, RELICS, SKILLS)
        new = {str(key): {**SKILLS[str(like)], **row} for like, key, row in more}
        table = {"SkillLiteTransformData": {"Data": {"2": FORM}}}
        return made, new, roster.roams(said, lambda name: table.get(name, {}), new | SKILLS, {**RELICS["102"], **made})

    def test_what_it_can_say(self):
        for bad in ({"charge": 4}, {"blast": True}, {"step": 5}, {"step": "2204"}, {"look": 1}, {"what": 1}, {"seconds": float("nan")}, {"waits": 6}, {"tap": 1.5}, {"metres": 30}):
            with self.assertRaises(ValueError, msg=bad):
                self.said(**bad)
        for bad in ({"roam": []}, {"roam": {}, "shots": 6}, {"roam": {}, "use": "h103"}):
            with self.assertRaises(ValueError, msg=bad):
                roster.ability(bad, "super", "h102")
        with self.assertRaises(ValueError):
            roster.ability({"roam": {}}, "first", "h102")
        part = self.said(charge=1)["parts"]["super"]
        self.assertEqual((part["blank"], part["roam"]["charge"], part["roam"]["step"], part["roam"]["seconds"], part["roam"]["metres"]), (True, 1.0, roster.BLANKS["step"], 15.0, 5.6))

    def test_rows(self):
        made, new, form = self.rows(self.said(step=1895, again=2))
        self.assertEqual(made, {"superAbility": "9019003"})  # not the scythe of Gwynn, whose form it is: he would have it on his back all the time
        self.assertEqual({key: (row["FireType"], row["buttonEnum"], row.get("cd")) for key, row in new.items()},
                         {"9019003": (3, 12, None), "9019004": (60, 4, 0), "9011895": (56, 10, 2.0)})
        (like, key, row), = form[roster.FORM_TABLE]
        self.assertEqual((like, key, row["skillID"], row["ReplaceSkills"], row["keepEnergy"]), (2, 90901, 9019003, [BLAST, 9011895], 15.0))
        self.assertEqual((row["disableSlotList"], row["disableActionList"]), ([1, 3, 5, 14, 50, 51], [5, 6, 7, 9, 13, 14, 18]))  # 10 has the step
        self.assertEqual(roster.roams(self.said(), lambda name: {}, SKILLS, {}), {})
        self.assertIsNone(roster.lands(BLAST))
        made, new, form = self.rows(self.said())  # the step of our own is like that of Osiris
        self.assertEqual((new["9019005"]["FireType"], new["9019005"]["buttonEnum"]), (56, 10))
        self.assertEqual(form[roster.FORM_TABLE][0][2]["ReplaceSkills"], [BLAST, STEP])
        # the camera: farther away, and above that of every day
        (like, key, row), = form["SunshineData/CameraLocationData"]
        self.assertEqual((like, key, row["TPS"]["length"], row["Priority"], row["SpecialConflictRule"]), ("103S1_STAND", "LIGHTKEEPER_901", 4.5, 3, {}))
        self.assertEqual(form[roster.FORM_TABLE][0][2]["cameraConfig"], {"move": key, "stand": key})
        self.assertEqual(self.rows(self.said(camera=6))[2]["SunshineData/CameraLocationData"][0][2]["TPS"]["length"], 6.0)
        self.assertEqual(row["TPS"]["SkeletonAnimRatio"], 0.0)  # he floats: nothing of the swing of his steps in it

    def test_what_the_client_gets(self):
        roam = self.said(charge=1, waits=2, metres=5)["parts"]["super"]["roam"]
        with mock.patch.object(roster, "everybody", lambda: {"h901": self.said(charge=1)}):
            self.assertEqual(roster.roaming_of(BLAST)["charge"], 1)
            self.assertIsNone(roster.roaming_of(9019003))
            self.assertIsNone(roster.roaming_of(2204))

        def said(number):
            consts = [what for name, what in hotfix.roam_timeline(number, roam) if name == "LOAD_CONST"]
            return [what for what in consts if isinstance(what, dict)], next(what for what in consts if isinstance(what, list))
        frames, order = said(BLAST)
        self.assertEqual((frames[-1]["time"], order), (3.0, [hotfix.FIRES, hotfix.ENDS]))  # as long as he can hold it
        (_, stands, glide, ends), order = said(STEP)
        self.assertEqual(order, [hotfix.FIRES, hotfix.STANDS, hotfix.GLIDES, hotfix.ENDS])
        self.assertEqual(stands["time"], 0)  # or his own walking comes on top
        self.assertAlmostEqual(glide["horizontalSpeed"] * glide["duration"], 5)
        self.assertEqual((glide["horizontalAccSpeed"], glide["verticalspeed"], glide["timerKey"]), (0, 0, f"{STEP}_{hotfix.GLIDES}"))
        self.assertGreater(ends["time"], glide["duration"])
        self.assertIn({"gesture": 2, "phase": 5}, hotfix.HELD["SkillGestureAbilityComponent"]["gestureToPhaseMaps"])
        self.assertEqual(len(hotfix.BLANK["SkillGestureAbilityComponent"]["gestureToPhaseMaps"]), 1)
        table = hotfix.opnames()
        for number in (BLAST, STEP) if table else ():
            hotfix.blank_skill(table, number, 60, 4, None, roam)

    def test_in_a_fight(self):
        said = self.said(seconds=10, charge=0.8, blast=0.2, blink=0.1, damage=100)
        _, new, rows = self.rows(said)
        form = {**FORM, **rows[roster.FORM_TABLE][0][2]}
        ns, told, seen, moves, hit, dropped, clock = types.SimpleNamespace, [], [], [], [], [], [100.0]
        counted = []  # the seconds in it, for his diary
        kit = ns(scenery=ns(flash=lambda look, spot: seen.append(look)), grown=lambda amount, skill: amount * 2,
                 blast=lambda spot, radius, amount, skill, place: hit.append((spot, radius, amount, skill)) or [b"E"])
        session = ns(avatar_id=b"P", position=(1, 2, 3), characters=ns(role="h901"), log=lambda text: None, osiris=None, trove=ns(data=None), monsters={},
                     handbook=ns(diaries=ns(happened=lambda *what: counted.append(what))), set_attr=lambda *what: told.append(what), set_props=lambda eid, props: told.append(props), entity_call=lambda *what, **more: told.append(what),
                     traits=ns(kit=kit, blow=lambda skill: moves.append("super-shot")))
        his = abilities.Abilities.__new__(abilities.Abilities)
        known = {"SkillLite_skillData": {1: {"button": 10}, 2: {"button": 9}, 9019003: {"button": 12}}, "Slot_slotData": {}}
        vars(his).update(session=session, form=None, until=0.0, leaving=False, own_slot=None, draws=None, blows={}, fires={}, known=known, charged={},
                         osiris=mock.Mock(), corruption=mock.Mock(), inborn=mock.Mock(), unshot=False, silent=0.0, shown=0.0, early={}, uses={})
        his.roam = roaming.Roam(his)
        buttons = {"SkillLite_skillData": {BLAST: {}, STEP: {}}, "Slot_slotData": {60: {}, 56: {}}}
        relic = {"901": {"activeSkill_1": ["1"], "activeSkill_2": ["2"], "superAbility": "9019003"}}
        tables = {"SkillLite/SkillInfo": new | SKILLS, "ReliquaryData": relic}

        views = []

        def after(seconds):
            for _ in range(round(seconds * 10)):
                clock[0] += 0.1
                his.tick(clock[0])
        with mock.patch.object(abilities.time, "monotonic", lambda: clock[0]), mock.patch.object(abilities.combat, "table", lambda name: tables.get(name, {})), \
                mock.patch.object(abilities.prologue, "skills", lambda ids: buttons), mock.patch.object(roster, "everybody", lambda: {"h901": said}), \
                mock.patch.object(clips, "move", lambda session, name: moves.append(name)), \
                mock.patch.object(clips, "drop", lambda session, name: dropped.append(name)), \
                mock.patch.object(hotfix, "seen_from_behind", lambda on, camera, paces: [(on, *paces)] if camera == "LIGHTKEEPER_901" else []), mock.patch.object(hotfix, "send", lambda session, bodies: views.extend(bodies)):
            self.assertFalse(his.roam.press(BLAST))  # not in it
            his.enter(form)
            self.assertIsNone(his.gun)
            his.spend(BLAST)
            after(2)
            self.assertEqual((moves, hit), (["super-charge"], []))  # a full one waits for him
            session.position = (9, 2, 3)  # he walked on: it goes off where he is
            his.over()
            self.assertEqual((moves, hit), (["super-charge", "super-shot"], [((9, 2, 3), 8.0, 200.0, 9019003)]))
            his.over()  # of something else
            his.until = 108.0
            self.assertEqual(len(hit), 1)
            self.assertAlmostEqual(his.until, 108.0)  # a fifth of ten seconds
            his.spend(STEP)
            his.over()
            self.assertAlmostEqual(his.until, 107.0)
            after(0.5)
            self.assertEqual((moves[-1], seen), ("super-blink", ["e102a1_xuli", "e102s1_boom", "e102_jump_flash_before", "e102_jump_flash_after"]))
            clock[0] = 106.9
            his.spend(BLAST)
            after(0.1)
            self.assertIsNotNone(his.form)  # the last one still comes, as far as he has got with it
            after(0.4)
            self.assertEqual((his.form, len(hit)), (None, 2))
            self.assertLess(hit[1][2], 120)
            self.assertIn({"SuperAbility_preExiting": False, "SuperAbility_transformID": 0}, told)
            self.assertIn(("Slot.UpdateSlot", [51], True), told)  # the button of the step has his ability again
            his.enter(form)
            his.spend(BLAST)
            his.leave()  # his death, another character, another place
            his.over()
            after(5)
            self.assertEqual((len(hit), dropped), (2, ["super-charge"]))  # and his hands come down again
            his.enter(form)
            after(10.1)
            self.assertIsNone(his.form)
            self.assertEqual(views, [(True, 7.2, 4.75), (False, *hotfix.PACES)] * 3)  # each time he goes back to his own view and pace
            self.assertEqual(counted, [("RosterCorrupted", 7, {}), ("RosterCorrupted", 10, {})])  # not the one that was over at once

    def test_hold(self):
        said, clock, hit = self.said(charge=1, waits=2, tap=0.4, damage=100, radius=10)["parts"]["super"]["roam"], [100.0], []
        kit = types.SimpleNamespace(scenery=mock.Mock(), grown=lambda amount, skill: amount, blast=lambda spot, radius, amount, *more: hit.append((round(radius, 2), round(amount, 1))) or [])
        skills = mock.Mock(form={"skillID": 9019003}, leaving=False, until=1000.0)
        skills.session.traits.kit = kit
        his = roaming.Roam(skills)

        def after(seconds):
            for _ in range(round(seconds * 20)):
                clock[0] += 0.05
                his.tick(clock[0])
        with mock.patch.object(roaming.Roam, "on", said), mock.patch.object(roaming.time, "monotonic", lambda: clock[0]), mock.patch.object(clips, "move"):
            his.press(BLAST)
            his.over()  # a tap: there is something to see of it, and it is a small one
            self.assertEqual(hit, [])
            after(0.3)
            self.assertEqual(hit.pop(), (4.0, 40.0))
            his.press(BLAST)
            after(0.5)
            his.over()
            self.assertEqual(hit.pop(), (7.0, 70.0))
            his.press(BLAST)
            after(2.9)
            self.assertEqual(hit, [])
            after(0.7)  # he holds on, and the client says nothing
            self.assertEqual((hit.pop(), his.busy), ((10.0, 100.0), False))
            his.press(BLAST)
            after(0.5)
            his.press(BLAST)  # the client did not say that he let go
            self.assertEqual((hit.pop(), his.busy), ((7.0, 70.0), True))
            after(1)
            his.press(STEP)
            self.assertEqual((hit.pop(), his.busy), ((10.0, 100.0), False))
            his.press(BLAST)
            his.over()  # this is the end of the step
            after(1)
            self.assertEqual(hit, [])
            skills.until = clock[0]  # the Super is over while he holds it
            after(0.05)
            self.assertEqual((hit.pop(), his.busy), ((10.0, 100.0), False))

    def test_blows(self):
        for bad in ({}, [1], [{"what": 1}], [{"damage": "1"}], [{"hits": 0.5, "next": 0.4}], [{"look": 1}], [{"reach": float("nan")}], [{}] * 6):
            with self.assertRaises(ValueError, msg=bad):
                self.said(blows=bad)
        self.assertEqual(self.said()["parts"]["super"]["roam"]["blows"], [])
        said = self.said(charge=1, tap=0.4, damage=100, radius=10, blows=[{"damage": 10, "cost": 0.1}, {"damage": 20, "angle": 180}, {"damage": 30, "look": "boom"}])["parts"]["super"]["roam"]
        clock, moves, hit, marked, soon, said_blasts = [100.0], [], [], [], [], []
        foes = [types.SimpleNamespace(eid=eid, pos=pos) for eid, pos in ((b"ahead", (0, 0, 4)), (b"aside", (4, 0, 0.1)), (b"behind", (0, 0, -4)), (b"near", (0, 0, -1)), (b"far", (0, 0, 9)))]
        skills = mock.Mock(form={"skillID": 9019003}, leaving=False, until=1000.0)
        skills.session.position, skills.session.yaw, skills.session.spaceno = (0, 0, 0), 0.0, 1
        kit = mock.Mock(session=skills.session)
        kit.cone = lambda rule, all_of: roster_kit.Made.cone(kit, rule, all_of)
        kit.near = lambda spot, radius: roster_kit.kits.Kit.near(kit, spot, radius)
        kit.foes, kit.grown, kit.strike = lambda: foes, lambda amount, skill: amount * 2, lambda eid, amount, *more: hit.append((eid, amount))
        kit.blast = lambda spot, radius, amount, *more: said_blasts.append(round(amount)) or []
        skills.session.traits.kit = kit
        his = roaming.Roam(skills)

        def after(seconds):
            for _ in range(round(seconds * 20)):
                clock[0] += 0.05
                for one in [one for one in soon if one[0] <= clock[0] + 1e-6]:
                    soon.remove(one)
                    one[1]()
                his.tick(clock[0])

        def tap():
            his.press(BLAST)
            his.over()
        with mock.patch.object(roaming.Roam, "on", said), mock.patch.object(roaming.time, "monotonic", lambda: clock[0]), mock.patch.object(clips, "move", lambda session, name: moves.append(name)), \
                mock.patch.object(clips, "drop"), mock.patch.object(roaming.threads, "mark", lambda session, who, where, seconds: marked.append(who)), \
                mock.patch.object(roaming.timers, "later", lambda session, seconds, what: soon.append((clock[0] + seconds, what))):
            tap()
            self.assertEqual((moves, hit, his.busy), (["super-blow-1"], [], True))
            tap()  # the next one waits for the first
            self.assertEqual(moves, ["super-blow-1"])
            after(0.3)
            self.assertEqual((hit, marked, his.busy), ([(b"ahead", 20), (b"near", 20)], [b"ahead", b"near"], False))
            skills.prolong.assert_called_with(-0.1)
            after(0.5)
            self.assertEqual((moves[-1], [who for who, _ in hit[2:]]), ("super-blow-2", [b"ahead", b"aside", b"near"]))
            tap()
            after(0.4)
            self.assertEqual((moves[-1], kit.scenery.flash.call_args.args[0]), ("super-blow-3", "boom"))
            after(0.3)
            tap()
            self.assertEqual(moves[-1], "super-blow-1")
            after(3)
            tap()  # too late for the second one
            self.assertEqual((moves[-1], len(moves)), ("super-blow-1", 5))
            his.clear()  # his death
            hit.clear()
            after(1)
            self.assertEqual((hit, his.busy), ([], False))
            his.press(BLAST)  # held: a blast, as without blows
            self.assertEqual(len(moves), 5)
            after(0.5)
            self.assertEqual(moves[-1], "super-charge")
            after(0.6)
            his.over()
            self.assertEqual(said_blasts, [200])
            his.press(BLAST)
            skills.until = clock[0]  # over before it was either of them
            after(0.05)
            self.assertEqual((his.busy, len(said_blasts)), (False, 1))

    def test_clips(self):
        said, there = self.said(), {"super", "super-hold", "super-charge", "super-shot", "super-blink"}
        session = types.SimpleNamespace(avatar_id=b"R", position=(0, 0, 0), yaw=0.0, characters=types.SimpleNamespace(role="h901"), abilities=types.SimpleNamespace(form={"TransformID": 90901}))
        with mock.patch.object(roster, "everybody", lambda: {"h901": said}), mock.patch.object(clips, "has", lambda role, name="emote": name in there):
            clips.cast(session, "superAbility", 9019003)
            self.assertTrue(clips.now(session).endswith("-super-empty-h"))
            for name in ("super-charge", "super-blink"):
                clips.move(session, name)
                self.assertTrue(clips.now(session).endswith(f"-{name}-empty-h"))
            there.add("super-blink-left")
            clips.goes[b"R"] = (0, 0, 0), clips.time.monotonic(), (4.0, 0.0)
            clips.move(session, "super-blink")
            self.assertTrue(clips.now(session).endswith("-super-blink-left-empty-h"))
            self.assertLess(len("h901-9999-super-blink-right-empty-h"), 48)  # own_clip.c
            was = clips.now(session)
            there.discard("super-charge")
            clips.move(session, "super-charge")
            self.assertEqual(clips.now(session), was)
            clips.drop(session, "super-charge")
            self.assertEqual(clips.now(session), was)
            clips.drop(session, "super-blink-left")
            self.assertEqual(clips.now(session), "")


if __name__ == "__main__":
    unittest.main()
