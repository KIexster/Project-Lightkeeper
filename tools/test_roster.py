"""New characters from folders (server/roster.py, docs/new-characters.md): small made-up tables, no game needed.

python -I tools/test_roster.py
With Python 3.11, that of the client, it also runs what the client gets."""
import json
import marshal
import opcode
import os
import struct
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "server"))
HOME = tempfile.mkdtemp()
os.environ["DRGATE_DB"] = os.path.join(HOME, "gate_db.json")
os.environ["DRGATE_CHARACTERS"] = os.path.join(HOME, "characters")
os.environ.pop("DRGATE_OSIRIS", None)
if sys.version_info < (3, 14):  # the server itself needs it, but nothing here does
    sys.modules["compression"] = types.ModuleType("compression")
    sys.modules["compression"].zstd = sys.modules["compression.zstd"] = types.ModuleType("compression.zstd")
import gate  # noqa: E402
import abilities  # noqa: E402
import characters  # noqa: E402
import combat  # noqa: E402
import hotfix  # noqa: E402
import inborn  # noqa: E402
import kits  # noqa: E402
import osiris  # noqa: E402
import relics  # noqa: E402
import roster  # noqa: E402
import nourish  # noqa: E402
import roster_kit  # noqa: E402
import threads  # noqa: E402
import roster_pictures  # noqa: E402
import talents  # noqa: E402
import traits  # noqa: E402
sys.path.append(os.path.join(ROOT, "tools"))
import new_character  # noqa: E402
import new_character_pictures  # noqa: E402

gate.DB.save = lambda *args, **kwargs: None


def role(name, prefab, gun, element, **more):
    n = int(name[1:])
    return {"roleId": name, "reliquary": n, "charid": prefab, "isFormal": True, "name": str(n), "Slot1Weapon": gun, "Slot2Weapon": gun, "elementType": element,
            "rarity": 0, "newRoleIcon": "head_" + name, "role_idle_anim": "idle_" + name, "traitUnlockCost3": f"fire{element}", "fightMontage": "in_" + name,
            "roleItem": 4300000 + n, "constellationItem": 4310000 + n, "hp": 1.0, **more}


def relic(n, first, second, power):
    return {"reliquaryID": n, "weaponID": f"relic{n}", "activeSkill_1": [first], "activeSkill_2": [second], "superAbility": power, "talent_1": "71",
            "passiveSkill": ["70"], "name": str(n)}


TABLES = {
    "RoleData": {"h104": role("h104", "a103", "aw1", 2), "h103": role("h103", "a1403", "aw2", 3), "h102": role("h102", "a203", "aw3", 3),
                 "h308": role("h308", "a803", "aw1", 2)},
    "RoleFragmentData": {"4320006": {"roleId": "h104", "fragmentId": 4320006}, "4320007": {"roleId": "h103", "fragmentId": 4320007}},
    "ReliquaryData": {"104": relic(104, "1", "2", "3"), "103": relic(103, "11", "12", "13"), "308": relic(308, "21", "22", "23")},
    "ItemData": {str(4300000 + kind + n): {"itemID": 4300000 + kind + n, "name": "x"} for kind in (0, 10000) for n in (102, 103, 104, 308)}
    | {str(n): {"itemID": n} for n in (4320006, 4320007)},
    "WeaponData": {gun: {"energyType": n % 2 + 1} for n, gun in enumerate(("aw1", "aw2", "aw3"))}}
FREE = (("free_a", 1, 148, 148), ("free_b", 2, 148, 148), ("free_c", 3, 632, 1080))
GOOD = {"id": "h901", "name": "Exile", "description": "Nobody yet.", "kit": {"like": "h103"}, "face": "h102"}


class RosterTests(unittest.TestCase):
    def setUp(self):
        self.said = []
        for patch in (mock.patch.object(gate, "TABLES", self.folder("tables")), mock.patch.object(gate, "LOGF", self.said.append)):
            patch.start()
            self.addCleanup(patch.stop)
        for name, table in TABLES.items():
            with open(os.path.join(gate.TABLES, name + ".json"), "w", encoding="utf-8") as file:
                json.dump(table, file)
        self.characters()

    def folder(self, *names):
        path = os.path.join(tempfile.mkdtemp(dir=HOME), *names)
        os.makedirs(path)
        return path

    def characters(self, *said, folders=None):
        roster.FOLDER = self.folder("characters")
        for one, name in zip(said, folders or [one["id"] for one in said]):
            os.mkdir(os.path.join(roster.FOLDER, name))
            with open(os.path.join(roster.FOLDER, name, "character.json"), "w", encoding="utf-8") as file:
                file.write(one if isinstance(one, str) else json.dumps(one))
        for cached in (roster.everybody, roster.pictures, roster.known, roster.worn, characters.everybody, combat.table):
            cached.cache_clear()
        self.addCleanup(roster.everybody.cache_clear)
        self.addCleanup(roster.pictures.cache_clear)

    def session(self, who, team=60):
        session = types.SimpleNamespace(
            characters=types.SimpleNamespace(role=who), avatar={"teamLevel": team, "roles": {}}, avatar_id=b"P" * 16, told=[],
            rewards=types.SimpleNamespace(spend=lambda cost: False))
        session.set_attr = lambda eid, path, value: session.told.append((path, value))
        session.relics = relics.Relics(session)
        session.relics.levels[who] = dict.fromkeys(relics.FIELDS, 0)
        return session

    def test_nobody(self):
        """Without a folder everything is as it was."""
        self.assertEqual({name: gate.game_table(name) for name in TABLES}, TABLES)
        self.assertEqual((roster.for_client(gate.TABLES), roster.items(), roster.of("h104")), ({}, {}, "h104"))

    def test_added(self):
        """He is one more: nobody of the game is changed."""
        self.characters(GOOD, {**GOOD, "id": "h902", "name": "Second"})
        self.assertEqual([*characters.everybody()], ["h104", "h103", "h102", "h308", "h901", "h902"])
        for name, table in TABLES.items():
            new = gate.game_table(name)
            self.assertEqual({key: new[key] for key in table}, table)
        his = characters.everybody()["h901"]
        self.assertEqual((his["name"], his["reliquary"], his["roleId"]), ("Exile", 901, "h901"))
        self.assertEqual((his["charid"], his["role_idle_anim"], his["fightMontage"]), ("a103", "idle_h104", None))  # he moves like the host
        self.assertEqual((his["Slot1Weapon"], his["elementType"], his["traitUnlockCost3"]), ("aw2", 3, "fire3"))  # he fights like his kit
        self.assertEqual(his["newRoleIcon"], "head_h102")
        self.assertEqual(relics.abilities("h901", relics.SUPER), ["13"])
        self.assertEqual(characters.relic("h901"), "relic103")
        items = gate.game_table("ItemData")
        self.assertEqual([items[str(n)]["name"] for n in (4300901, 4310901, 4320901, 4300902)],
                         ["Exile", "Light Crystal: Exile", "Condensate: Exile", "Second"])
        self.assertEqual(gate.game_table("RoleFragmentData")["4320901"]["roleId"], "h901")

    def test_wrong(self):
        """One that is wrong is left out, and the others are there."""
        bad = [{**GOOD, "id": "h902", "kit": {"like": "h104"}}, {**GOOD, "id": "h903", "name": ""}, {**GOOD, "id": "h905", "more": 1}, "{", "[" * 100000,
               {**GOOD, "id": "h908", "enabled": False}]
        self.characters(GOOD, *bad, folders=["h901", "h902", "h903", "h904", "h906", "h907", "h908"])
        self.assertEqual([*roster.everybody()], ["h901"])
        self.assertEqual(len(self.said), 5)
        for wrong in ({"id": "h113"}, {"id": "../h901"}, {"id": 901}, {"kit": "h103"}, {"kit": {"like": []}}, {"face": "h113"}, {"face": 3}, {"enabled": 1}):
            with self.assertRaises(ValueError):
                roster.check({**GOOD, **wrong}, "h901")

    def test_abilities(self):
        """Put together from two characters, with rules of its own."""
        bubble = {"when": "cast", "do": "bubble", "seconds": 15, "life": 2000}
        made = {**GOOD, "kit": {"like": "h103", "super": {"use": "h308", "rules": [bubble], "cooldown": 60}}}
        self.characters(made)
        row = gate.game_table("ReliquaryData")["901"]
        self.assertEqual((row["activeSkill_1"], row["superAbility"], row["weaponID"]), (["11"], "23", "relic308"))
        self.assertEqual(roster.parts("h103"), {})
        for wrong in ({"use": "h104"}, {"use": 3}, {"cooldown": 0}, {"cooldown": True}, {"more": 1}, {"rules": {}}, {"rules": [bubble] * 9}, [],
                      *({"rules": [{**bubble, **more}]} for more in ({"when": "never"}, {"do": "win"}, {"do": []}, {"life": "x"}, {"life": float("nan")},
                                                                     {"seconds": 61}, {"at": "target"}, {"of": "third"}, {"look": 1}, {"radius": 3})),
                      {"rules": [{"when": "cast", "do": "bubble", "seconds": 15}]}):
            with self.assertRaises(ValueError, msg=str(wrong)):
                roster.check({**GOOD, "kit": {"like": "h103", "super": wrong}}, "h901")

    def test_same_button(self):
        self.characters({**GOOD, "kit": {"like": "h103", "first": {"use": "h308"}}})
        path = os.path.join(gate.TABLES, "SkillLite")
        os.mkdir(path)
        with open(os.path.join(path, "SkillInfo.json"), "w", encoding="utf-8") as file:
            json.dump({"21": {"FireType": 50}, "12": {"FireType": 50}}, file)
        self.assertEqual(roster.for_client(gate.TABLES)["RoleData"], [])
        self.assertIn("same button", self.said[-1])

    def test_blank(self):
        """An ability that is all ours: a number of its own on the button of the kit, and only our rules, after the delay."""
        ns = types.SimpleNamespace
        for bad in ({"jumpSlam": 1}, {"blank": 1}, {"impactDelay": 0.6}, {"blank": True, "use": "h103"}, {"jumpSlam": True, "take": "first"},
                    *({"jumpSlam": True, "impactDelay": delay} for delay in (True, -1, 2.1, float("nan"), "later"))):
            with self.assertRaises(ValueError):
                roster.ability(bad, "second", "h103")
        with self.assertRaises(ValueError):
            roster.ability({"blank": True}, "super", "h103")
        self.assertEqual(roster.ability({"jumpSlam": True}, "second", "h103")["impactDelay"], 0.5)
        self.assertEqual(roster.ability({"blank": True}, "first", "h103")["impactDelay"], 0)
        part = roster.ability({"jumpSlam": True, "impactDelay": 0.6, "cooldown": 20, "name": "Slam"}, "second", "h202")
        self.assertTrue(part["blank"])
        made, rows = roster.moved({"id": "h901", "kit": "h202", "parts": {"second": part}}, {"202": {"activeSkill_2": ["1774"]}},
                                  {"1774": {"FireType": 50, "buttonEnum": 9}})
        self.assertEqual(made, {"activeSkill_2": ["9019002"]})
        (like, own, row), = rows
        self.assertEqual((like, own, row["FireType"], row["buttonEnum"], row["cd"], row["SkillName"]), (1774, 9019002, 50, 9, 20, "Slam"))
        session = ns(characters=ns(role="h901"), position=(1, 2, 3), combat=ns(dead=False), spaceno=7, abilities=ns())
        traits = ns(session=session, role="h202")
        kit = traits.kit = roster_kit.of(traits, {"second": part})
        kit.later, kit.happens = mock.Mock(), mock.Mock()
        kit.cast(9019002, "activeSkill_2")
        kit.happens.assert_not_called()
        seconds, impact = kit.later.call_args.args
        self.assertAlmostEqual(seconds, 0.6 - roster_kit.LEAD)
        impact()
        kit.happens.assert_called_once_with("cast", 9019002, "activeSkill_2", None)
        session.combat.dead = True
        impact()
        self.assertEqual(kit.happens.call_count, 1)

    def test_bar(self):
        """A passive with a bar of its own, and the ability that lives on it (nourish.py)."""
        ns = types.SimpleNamespace
        for bad in ({"most": 5}, {"fills": "fast"}, {"other": 1}, {"icon": 7}, {"icon": "../x"}, [], {"kill": True}):
            with self.assertRaises(ValueError, msg=bad):
                roster.ability({"bar": bad}, "passive", "h103")
        for wrong in {"bar": {}}, {"icon": "102a1"}, {"blank": True, "icon": "a/b"}:
            with self.assertRaises(ValueError):
                roster.ability(wrong, "second", "h103")
        parts = {"passive": roster.ability({"bar": {"most": 150}, "name": "Nourish"}, "passive", "h103"),
                 "second": roster.ability({"blank": True, "icon": "102a1", "rules": [{"when": "cast", "do": "swarm", "damage": 40}]}, "second", "h103")}
        made, rows = roster.moved({"id": "h901", "kit": "h103", "parts": parts}, {"103": {"activeSkill_2": ["218"], "passiveSkill": ["221"]}},
                                  {"218": {"FireType": 51, "buttonEnum": 9, "skillTalentType": 3}})
        self.assertEqual(made, {"passiveSkill": ["9019006"], "activeSkill_2": ["9019002"]})
        bar, second = rows
        self.assertEqual((bar[0], bar[1], bar[2]["FireType"], bar[2]["maxEnergy"], bar[2]["SkillName"]), (221, 9019006, 90, 150, "Nourish"))
        self.assertEqual((second[2]["skillTalentType"], second[2]["icon"]), (3, "102a1"))
        clock, spots = [100.0], {b"A": (0.0, 0.0, 8.0), b"B": (4.0, 0.0, 8.0)}
        session = ns(characters=ns(role="h901"), position=(0.0, 0.0, 0.0), combat=ns(dead=False), spaceno=7, abilities=ns(form=None), avatar_id=b"P", guids=set(),
                     places=spots, buffs=ns(on={}))
        traits = ns(session=session, role="h103", owner="h901", until={}, scenery=None, always=lambda monster: 0)
        with mock.patch.object(kits, "time", ns(monotonic=lambda: clock[0])), mock.patch.object(threads, "time", ns(monotonic=lambda: clock[0])):
            kit = traits.kit = roster_kit.of(traits, parts)
            self.assertNotIsInstance(kit, kits.KITS["h103"])  # nothing of Gwynn's spirits
            self.assertEqual(kit.own_energies, {9019006: (90, 0.0)})
            kit.strike, kit.grown, later = mock.Mock(), lambda amount, skill: amount, []
            kit.later = lambda seconds, do: later.append((seconds, do))
            kit.near = lambda at, radius, skip=(), most=None: [who for who in spots if who not in skip][:most]
            hit = lambda: nourish.Fed.struck(kit, b"A", "gun", False, 10, 1)
            level = lambda: round(kit.amounts[9019006], 3)
            swarm, = kit.rules["activeSkill_2"]
            def passes(seconds):
                for _ in range(round(seconds * 10)):
                    clock[0] += 0.1
                    kit.tick(clock[0])
            with mock.patch.object(roster_kit.Made, "struck", lambda *_: None), mock.patch.object(roster_kit.Made, "tick", lambda *_: None):
                passes(4)
                self.assertEqual((level(), kit.slots()), (20.0, {90: (9019006, 20.0, 150.0)}))
                hit()
                self.assertEqual(later, [])  # off
                kit.do_swarm(swarm, None, 9019002, None)
                hit(), hit()
                self.assertEqual((len(later), level()), (1, 10.0))  # one each half second
                number, line = threads.now(session).split("\n")[1].split(" ", 1)
                self.assertEqual(line, "0.00 1.10 8.00 2 0.20")
                later.pop()[1]()
                kit.strike.assert_called_once_with(b"A", 40.0, 9019002, 9019002)
                self.assertEqual(later, [])  # below 100 it goes no further
                clock[0] += 0.6
                hit()
                clock[0] += 0.6
                hit()
                self.assertEqual((len(later), level()), (1, 0.0))  # nothing left
                later.clear()
                passes(40)
                self.assertEqual((level(), kit.wild, list(kit.notices())), (100.0, False, [(b"P", nourish.SHOWS_RESTLESS)]))
                hit()
                later.pop()[1]()
                self.assertEqual(threads.now(session).split("\n")[-1].split(" ", 1)[1], "4.00 1.10 8.00 2 0.12 0.00 1.10 8.00")  # on to the next one, from there
                later.pop()[1]()
                self.assertEqual((later, kit.strike.call_args.args[0]), ([], b"B"))
                kit.feed(200)
                self.assertEqual((level(), kit.wild, list(kit.notices())), (150.0, True, [(b"P", nourish.SHOWS_WILD)]))
                for wait in 0.6, 0.3:  # twice as often
                    clock[0] += wait
                    hit()
                kit.drew(3)
                self.assertEqual((len(later), level()), (2, 150.0))  # for nothing, and nothing goes in
                passes(5.2)
                self.assertEqual((level(), kit.wild), (100.0, False))
                session.combat.dead, struck = True, kit.strike.call_count
                later.pop()[1]()
                self.assertEqual(kit.strike.call_count, struck)
                later.clear()
                kit.do_swarm(swarm, None, 9019002, None)
                clock[0] += 1
                hit()
                self.assertEqual(later, [])  # off again

    @unittest.skipUnless(sys.version_info[:2] == (3, 11), "the client's Python is 3.11")
    def test_bar_in_the_client(self):
        """What its class does in the client: it asks for the bar of his slot, and nothing of Gwynn's."""
        table = {"opnames": {hex(n): name for name, n in opcode.opmap.items()}, "caches": {hex(n): count for n, count in enumerate(opcode._inline_cache_entries) if count}}
        kind, asked, shown = type("SkillMetaClass", (type,), {}), [], []
        old = kind("Skill221", (object,), {"SkillID": 221, "maxEnergy": 6, "OnStart": lambda: "spirits"})
        known, looks, whole = {221: old}, "Scene.Entities.Skill.SkillLite.LogicEffect.LogicEffectVisual", "Scene.Entities.Manager.EntityManager"
        modules = {name: types.ModuleType(name) for path in (looks, whole, "Universal.CommonMods.LogicFlow") for name in
                   (".".join(path.split(".")[:n + 1]) for n in range(path.count(".") + 1))}
        modules["Universal.CommonMods.LogicFlow"].SkillMeta = types.SimpleNamespace(GetSkill=known.get, SkillID2Class=known)
        modules[looks].ShowPassiveSlotUINew = lambda *what: asked.append(what)
        proxy = types.SimpleNamespace(ShowSkillPrg=lambda said: shown.append(said), HideSkillPrg=lambda said: shown.append(said))
        modules[whole].Game = types.SimpleNamespace(ProxyMgr=types.SimpleNamespace(ProxyEnum=types.SimpleNamespace(CrossHairPrgUIProxy="it"), GetProxy={"it": proxy}.get))
        with mock.patch.object(hotfix, "opnames", lambda: table), mock.patch.dict(sys.modules, modules), \
                mock.patch.object(roster, "parts", lambda role: {"passive": {"bar": {"most": 150}}}):
            exec(marshal.loads(hotfix.fed_skill(table, 9019006, 901)), {"__builtins__": __builtins__})
            own, context = known[9019006], types.SimpleNamespace(GetLogicData=lambda: types.SimpleNamespace(GetCaster=lambda: "he"))
            own.OnStart(context)
            self.assertEqual((asked, own.maxEnergy, own.SkillID, old.maxEnergy, old.__dict__["OnStart"]()), ([(context, "he", 901, True)], 150, 9019006, 6, "spirits"))
            for body in hotfix.by_the_aim(16, "switch_heal") + hotfix.by_the_aim(16):
                exec(marshal.loads(body), {"__builtins__": __builtins__})
            self.assertEqual(shown, [{"prgType": 16, "action": "switch_heal"}, {"prgType": 16}])
            notice = type("Buff3379", (), {"BuffIcon": "118"})
            modules["Universal.CommonMods.LogicFlow"].SkillMeta.GetBuff = {3379: notice}.get
            exec(marshal.loads(hotfix.notice_picture(table, 3379, "his")), {"__builtins__": __builtins__})
            self.assertEqual(notice.BuffIcon, "his")

    def test_blast_visual_scale(self):
        rule = {"when": "cast", "do": "blast", "damage": 900, "radius": 7, "look": "test"}
        def parse(scale):
            return roster.ability({"rules": [{**rule, **scale}]}, "second", "h103")["rules"][0]

        self.assertEqual(parse({})["visualScale"], 1)
        for bad in (False, 0, 3, float("inf")):
            with self.assertRaises(ValueError):
                parse({"visualScale": bad})
        part = parse({"visualScale": 0.8})
        spot = (1, 2, 3)
        kit = mock.Mock(deep=False, rules={"activeSkill_2": [part]})
        kit.session.position = spot
        roster_kit.Made.happens(kit, "cast", 42, "activeSkill_2", None)
        kit.scenery.flash.assert_called_once_with("test", spot, size=0.8)
        kit = mock.Mock(deep=False, rules={"activeSkill_2": [parse({"after": 0.8, "rise": 1.5, "size": 0.5})]})
        kit.session.position, kit.fight.dead = spot, False
        roster_kit.Made.happens(kit, "cast", 42, "activeSkill_2", None)
        kit.scenery.flash.assert_not_called()
        kit.session.position = (4, 5, 6)  # he has gone on
        (seconds, seen), _ = kit.later.call_args
        seen()
        self.assertEqual(seconds, 0.8)
        kit.scenery.flash.assert_called_once_with("test", (4, 6.5, 6), size=0.5)
        kit.fight.dead = True
        seen()
        self.assertEqual(kit.scenery.flash.call_count, 1)
        self.assertEqual(kit.do_blast.call_args.args[0]["radius"], 7)

    def test_antonio(self):
        said = roster.check({**GOOD, "id": "h111", "weapons": ["aw01c02", "aw16c01"]}, "h111")
        self.assertEqual(said["weapons"], ["aw01c02", "aw16c01"])
        for wrong in "aw01c02", ["aw01c02"], ["aw01c02", 5], ["aw01c02", "sword"]:
            with self.assertRaises(ValueError):
                roster.check({**GOOD, "weapons": wrong}, "h901")
        for wrong in {"id": "h112"}, {"bareBack": 1}:
            with self.assertRaises(ValueError):
                roster.check({**GOOD, "id": "h111", **wrong}, wrong.get("id", "h111"))
        self.assertEqual([roster.games(n) for n in (1119003, 1110219, 9019003, 1120219, 1109999)], [9003, 219, 9003, 1120219, 1109999])
        guns = {"aw01c02": {"gunType": 1}, "aw16c01": {"gunType": 16}}
        self.assertEqual(roster.armament(said["weapons"], guns)["heavySlotGunType"], [16])
        self.assertEqual((roster.armament([], guns), roster.armament(["aw01c02", "aw99c01"], guns)), ({}, {}))

        def body(role, form, leaving=False):
            return roster.body(types.SimpleNamespace(characters=types.SimpleNamespace(role=role), abilities=types.SimpleNamespace(form=form, leaving=leaving)))
        with mock.patch.object(roster, "everybody", lambda: {"h111": said}):
            self.assertEqual([body("h111", {1: 1}), body("h111", {1: 1}, True), body("h111", None), body("h103", {1: 1})], ["-super", "", "", ""])

    def test_bare_back(self):
        """Without a model, but with everything else of the weapon; and nothing of that without "bareBack"."""
        relics = {**TABLES["ReliquaryData"], "103": {**TABLES["ReliquaryData"]["103"], "weaponID": "relic103", "modelIDList": ["relic103"]}}
        tables = {**TABLES, "ReliquaryData": relics, "WeaponData": {"relic103": {"weaponID": "relic103"}}, "BaseModel": {"relic103": {"charID": "relic103"}}}
        for bare in False, True:
            said = roster.check({**GOOD, "id": "h111", "bareBack": bare}, "h111")
            with mock.patch.object(roster, "everybody", lambda: {"h111": said}):
                made = roster.rows(lambda name: tables.get(name, {}))
            (_, _, row), = made["ReliquaryData"]
            models = [(like, key, more["modelFile"]) for like, key, more in made.get("BaseModel", ()) if key == "relic111"]
            self.assertEqual((row.get("weaponID"), models), ("relic111", [("relic103", "relic111", [])]) if bare else (None, []))

    def test_rules(self):
        """When a rule does something, how often, for whom, and that the rules of the kits stay apart."""
        done, clock = [], [100.0]

        def kit(name, role):
            return type(name, (kits.Kit,), {
                "cast": lambda me, skill, place: done.append((role, "cast", skill)),
                "landed": lambda me, monster, skill, spell, base: done.append((role, "hit", me.talent(1))), "show": lambda me: None})
        rules = [{"when": "cast", "do": "field", "radius": 6, "seconds": 2, "guard": 0.5, "heal": 10, "every": 1},
                 {"when": "hit", "do": "blast", "radius": 4, "damage": 20, "again": 5}, {"when": "kill", "do": "energy", "share": 0.5, "of": "first"}]
        parts = roster.check({**GOOD, "kit": {"like": "h103", "super": {"use": "h308", "rules": rules}}}, "h901")["parts"]
        places = {11: "activeSkill_1", 23: "superAbility"}
        health = types.SimpleNamespace(heal=lambda amount: done.append(("heal", amount)), dead=False)
        session = types.SimpleNamespace(
            position=(0.0, 0.0, 0.0), yaw=0.0, combat=health, monsters={b"A": 5}, places={b"A": (1.0, 0.0, 0.0)}, others=types.SimpleNamespace(seen=lambda: []),
            relics=types.SimpleNamespace(level=lambda skill: 1),
            abilities=types.SimpleNamespace(place=places.get, own={11: 0, 23: 0}, refund=lambda skill, share: done.append(("energy", skill, share))))
        traits = types.SimpleNamespace(role="h103", owner="h901", session=session, talent=lambda role, which: True, scenery=None,
                                       favor=lambda what, seconds, **gives: done.append(("favor", round(seconds, 1), gives)))
        with mock.patch.dict(kits.KITS, {"h103": kit("Base", "h103"), "h308": kit("Guest", "h308")}), \
                mock.patch.object(kits.Kit, "notify", lambda me: None), mock.patch.object(kits, "time", types.SimpleNamespace(monotonic=lambda: clock[0], time=lambda: clock[0])):
            his = roster_kit.of(traits, parts)
            his.blast = lambda spot, radius, amount, *rest, **more: done.append(("blast", spot, amount))

            def happened():
                was, done[:] = list(done), []
                return was
            his.cast(11, "activeSkill_1")
            self.assertEqual(happened(), [("h103", "cast", 11)])
            his.cast(23, "superAbility")
            self.assertEqual(happened(), [("h308", "cast", 23), ("favor", 1.2, {"guard": 0.5})])
            for _ in range(40):
                clock[0] += 0.1
                his.tick(clock[0])
            was = happened()
            self.assertEqual(was.count(("heal", 10.0)), 2)
            self.assertEqual(len([one for one in was if one[0] == "favor"]), 4)
            for _ in range(2):
                his.landed(b"A", 23, 1, 5.0)
            self.assertEqual(happened(), [("h308", "hit", False), ("blast", (1.0, 0.0, 0.0), 20.0), ("h308", "hit", False)])
            his.landed(b"A", 11, 1, 5.0)
            self.assertEqual(happened(), [("h103", "hit", True)])
            his.killed(b"A", 23)
            self.assertEqual(happened(), [("energy", 11, 0.5)])
            his.guests["superAbility"].absorb = lambda damage: damage - 3.0
            self.assertEqual(his.absorb(10.0), 7.0)  # the dome of a Super from somebody else

    def test_dodge(self):
        """An ability with less force and without what the kit does besides, that reloads and helps the weapons."""
        done = []
        rules = [{"when": "cast", "do": "reload"}, {"when": "cast", "do": "boost", "guns": 0.2, "seconds": 4}]
        kit = {"like": "h103", "first": {"rules": rules, "power": 0.4, "plain": True}, "second": {"power": 2}, "super": {"use": "h308", "plain": True, "power": 0.5}}
        parts = roster.check({**GOOD, "kit": kit}, "h901")["parts"]
        self.assertEqual([(one["power"], one["plain"]) for one in parts.values()], [(0.4, True), (2.0, False), (0.5, True)])
        for wrong in ({"power": 4}, {"power": -1}, {"power": True}, {"power": "1"}, {"plain": 1}, {"rules": [{**rules[0], "share": 2}]}):
            with self.assertRaises(ValueError, msg=str(wrong)):
                roster.check({**GOOD, "kit": {"like": "h103", "first": wrong}}, "h901")
        with self.assertRaises(ValueError):
            roster.check({**GOOD, "kit": {"like": "h103", "passive": {"power": 1}}}, "h901")

        class Base(kits.Kit):
            show = lambda me: None
            cast = lambda me, skill, place: done.append(("cast", skill))
            ability = lambda me, monster, skill, spell: 1.5
        session = types.SimpleNamespace(position=(0.0, 0.0, 0.0), slot="kinetic", ammo={"kinetic": [0, "gun", 2, 50], "energy": [0, "gun", 1, 50]}, places={},
                                        feats=types.SimpleNamespace(refilled=lambda: None), show_ammo=lambda slot: done.append(slot),
                                        abilities=types.SimpleNamespace(place={11: "activeSkill_1", 12: "activeSkill_2", 23: "superAbility"}.get))
        traits = types.SimpleNamespace(role="h103", owner="h901", session=session, weak=False, scenery=None,
                                       favor=lambda what, seconds, **gives: done.append((seconds, gives)))
        with mock.patch.dict(kits.KITS, {"h103": Base, "h308": Base}), mock.patch.object(kits.prologue, "magazine", lambda weapon: (10, 100)):
            his = roster_kit.of(traits, parts)
            his.cast(11, "activeSkill_1")
            self.assertEqual((done, session.ammo), (["kinetic", (4.0, {"guns": 0.2})], {"kinetic": [0, "gun", 10, 42], "energy": [0, "gun", 1, 50]}))
            his.cast(23, "superAbility")
            his.cast(12, "activeSkill_2")
            self.assertEqual(done[2:], [("cast", 12)])
            self.assertEqual([round(his.ability(b"A", skill, 1), 3) for skill in (11, 12, 23, 99)], [0.6, 3.0, 0.75, 1.5])

    def test_ricochet(self):
        """What is thrown goes on from one to the next, each of them once, and once for each use. The passive hears of weapons."""
        done, clock = [], [100.0]
        rules = [{"when": "hit", "do": "ricochet", "bounces": 2, "radius": 10, "damage": 50, "speed": 20, "overshield": 30, "look": "disc"}]
        own = [{"when": "weak", "do": "blast", "damage": 40}, {"when": "kill", "do": "boost", "harm": 0.2, "seconds": 5, "near": 3}]
        kit = {"like": "h103", "first": {"rules": rules, "name": "Shield Throw", "text": "It flies on."}, "passive": {"rules": own}}
        said = roster.check({**GOOD, "kit": kit}, "h901")
        self.assertEqual((said["parts"]["first"]["name"], roster.taken(said, {})), ("Shield Throw", {}))
        for wrong in ({"first": {"rules": [{**rules[0], "when": "cast"}]}}, {"passive": {"use": "h103"}}, {"passive": {"rules": rules}}):
            with self.assertRaises(ValueError, msg=str(wrong)):
                roster.check({**GOOD, "kit": {"like": "h103", **wrong}}, "h901")
        spots = {b"A": (0.0, 0.0, 5.0), b"B": (0.0, 0.0, 9.0), b"C": (0.0, 0.0, 15.0), b"D": (0.0, 0.0, 16.0)}
        session = types.SimpleNamespace(position=(0.0, 0.0, 0.0), yaw=0.0, places=spots, relics=types.SimpleNamespace(level=lambda skill: 1),
                                        abilities=types.SimpleNamespace(place={11: "activeSkill_1"}.get), combat=None)
        traits = types.SimpleNamespace(role="h103", owner="h901", session=session, weak=True,
                                       scenery=types.SimpleNamespace(flash=lambda look, spot, seconds=2.0, size=1.0, yaw=0.0: done.append((look, spot[2]))),
                                       shield=lambda amount, seconds: done.append(("shield", amount)),
                                       favor=lambda what, seconds, **gives: done.append(("favor", gives)))
        with mock.patch.dict(kits.KITS, {"h103": type("Base", (kits.Kit,), {"show": lambda me: None})}), \
                mock.patch.object(kits.Kit, "notify", lambda me: None), mock.patch.object(kits, "time", types.SimpleNamespace(monotonic=lambda: clock[0], time=lambda: clock[0])):
            his = roster_kit.of(traits, said["parts"])
            his.near = lambda center, radius, skip=(), most=None: [
                who for away, who in sorted((roster_kit.math.dist(center, at), who) for who, at in spots.items()) if away <= radius and who not in skip][:most]
            his.strike = lambda monster, amount, skill, place=None: done.append((monster, amount))
            his.second = lambda: None

            def after(seconds):
                for _ in range(round(seconds / 0.05)):
                    clock[0] += 0.05
                    his.held or [one[3]() for one in [one for one in his.fields if clock[0] >= one[0] - 1e-6] if not his.fields.remove(one)]
                was, done[:] = list(done), []
                return was
            his.casts[11] += 1
            for monster in (b"A", b"B"):  # it hits both at first
                his.landed(monster, 11, 1, 5.0)
            was = after(2)
            self.assertEqual([one for one in was if one[0] != "disc"], [("shield", 30.0), (b"B", 50.0), ("shield", 30.0), (b"C", 50.0), ("shield", 30.0)])
            flown = [z for what, z in was if what == "disc"]
            self.assertEqual((flown[0], flown[-1] >= 14, flown == sorted(flown)), (5.0, True, True))
            his.casts[11] += 1
            his.landed(b"D", 11, 1, 5.0)
            self.assertEqual([who for who, _ in after(2) if isinstance(who, bytes)], [b"C", b"B"])
            his.blast = lambda spot, radius, amount, *rest, **more: done.append(("blast", spot[2], amount))
            his.killed(b"A", "aw1")
            self.assertEqual(after(0), [("blast", 5.0, 40.0)])  # nobody is near enough for the other one
            traits.weak, spots[b"D"] = False, (0.0, 0.0, 1.0)
            his.killed(b"A", "aw1")
            self.assertEqual(after(0), [("favor", {"harm": 0.2})])

    def test_throw(self):
        """It leaves the hand after a moment, reaches the nearest one ahead, and then the rules for a hit follow."""
        done, clock = [], [100.0]
        rules = [{"when": "cast", "do": "throw", "damage": 70, "speed": 20, "range": 20, "delay": 0.2, "look": "knife"}, {"when": "hit", "do": "heal", "amount": 5}]
        said = roster.check({**GOOD, "kit": {"like": "h103", "first": {"rules": rules}}}, "h901")
        with self.assertRaises(ValueError):
            roster.check({**GOOD, "kit": {"like": "h103", "first": {"rules": [{**rules[0], "when": "hit"}]}}}, "h901")
        spots = {b"A": (0.0, 0.0, 12.0), b"B": (0.0, 0.0, 6.0), b"C": (3.0, 0.0, 3.0)}
        session = types.SimpleNamespace(position=(0.0, 0.0, 0.0), yaw=0.0, places=spots, relics=types.SimpleNamespace(level=lambda skill: 1),
                                        abilities=types.SimpleNamespace(place={11: "activeSkill_1"}.get), combat=None)
        traits = types.SimpleNamespace(role="h103", owner="h901", session=session, weak=False,
                                       scenery=types.SimpleNamespace(flash=lambda look, spot, seconds=2.0, size=1.0, yaw=0.0: done.append((look, round(spot[2], 1)))))
        with mock.patch.dict(kits.KITS, {"h103": type("Base", (kits.Kit,), {"show": lambda me: None})}), \
                mock.patch.object(kits.Kit, "notify", lambda me: None), mock.patch.object(kits, "time", types.SimpleNamespace(monotonic=lambda: clock[0], time=lambda: clock[0])):
            his = roster_kit.of(traits, said["parts"])
            his.foes = lambda: [types.SimpleNamespace(pos=at, eid=who) for who, at in spots.items()]
            his.strike = lambda monster, amount, skill, place=None: done.append((monster, amount))
            his.heal = lambda amount: done.append(("heal", amount))
            his.second = lambda: None

            def after(seconds):
                for _ in range(round(seconds / 0.01)):
                    clock[0] += 0.01
                    his.tick(clock[0])
                was, done[:] = list(done), []
                return was
            his.cast(11, "activeSkill_1")
            self.assertEqual(after(0.15), [])
            was = after(1)
            self.assertEqual((was[0], was[-2:]), (("knife", 0.0), [(b"B", 70.0), ("heal", 5.0)]))
            spots.clear()
            his.cast(11, "activeSkill_1")
            was = after(2)
            self.assertEqual({what for what, _ in was}, {"knife"})
            self.assertGreaterEqual(was[-1][1], 19)

    def test_thread(self):
        """Whom it joins, how often it hurts, when it lets go, and who is mended."""
        done, links, places, clock = [], [], [], [100.0]
        rule = {"when": "cast", "do": "thread", "seconds": 3, "damage": 60, "heal": 10, "look": "line", "most": 2}
        said = roster.check({**GOOD, "kit": {"like": "h103", "first": {"blank": True, "rules": [rule]}}}, "h901")
        for wrong in {"when": "hit"}, {"angle": 200}, {"most": 0}, {"hand": 1}, {"hand": [1, 2]}, {"eye": [0, 0, 9]}, {"eye": [0, "1", 1]}, {"mark": 6}:
            with self.assertRaises(ValueError):
                roster.check({**GOOD, "kit": {"like": "h103", "first": {"rules": [{**rule, **wrong}]}}}, "h901")
        spots = {b"A": (0.0, 0.0, 12.0), b"B": (1.0, 0.0, 6.0), b"C": (0.0, 0.0, -3.0), b"D": (0.0, 0.0, 30.0), b"E": (9.0, 0.0, 3.0), b"F": (0.0, 0.0, 20.0)}

        def player(name, spot):
            combat = types.SimpleNamespace(dead=False, heal=lambda amount: done.append((name, amount)))
            return types.SimpleNamespace(session=types.SimpleNamespace(position=spot, yaw=0.0, avatar_id=name, combat=combat, spaceno=1, relics=types.SimpleNamespace(
                level=lambda skill: 1), abilities=types.SimpleNamespace(place={11: "activeSkill_1"}.get)), role="h103", owner="h901", weak=False)
        me, friends = player(b"me", (0.0, 0.0, 0.0)), []
        me.scenery = types.SimpleNamespace(link=lambda key, look, target, seconds, begins=None: links.append((target, look)) or places.append(begins))
        with mock.patch.dict(kits.KITS, {"h103": type("Base", (kits.Kit,), {"show": lambda me: None})}), \
                mock.patch.object(kits.Kit, "notify", lambda me: None), mock.patch.object(kits, "time", types.SimpleNamespace(monotonic=lambda: clock[0], time=lambda: clock[0])):
            his = me.kit = roster_kit.of(me, said["parts"])
            his.foes = lambda: [types.SimpleNamespace(pos=at, eid=who) for who, at in spots.items()]
            his.allies = lambda radius, center=None: friends
            his.strike = lambda monster, amount, skill, place=None: done.append((monster, amount))
            his.second = lambda: None

            def after(seconds):
                for _ in range(round(seconds / 0.1)):
                    clock[0] += 0.1
                    his.tick(clock[0])
                was, done[:] = list(done), []
                return was
            his.cast(11, "activeSkill_1")  # alone
            self.assertEqual(links, [(b"B", "line"), (b"A", "line")])
            was = after(12)
            self.assertEqual((was.count((b"A", 60.0)), was.count((b"B", 60.0))), (10, 10))
            self.assertEqual({who for who, _ in was}, {b"A", b"B", b"me"})
            healed = [amount for who, amount in was if who == b"me"]
            self.assertEqual((max(healed), healed[-1]), (50.0, 50.0))
            self.assertIn(len(healed), (7, 8))
            self.assertEqual(sorted(links[2:]), [(b"A", ""), (b"B", "")])
            links.clear()
            friends.append(player(b"friend", (0.0, 0.0, 5.0)))
            his.cast(11, "activeSkill_1")
            del spots[b"B"]  # it falls: its thread goes, and the next one gets one
            was = after(1.2)
            self.assertEqual(links, [(b"B", "line"), (b"A", "line"), (b"friend", "line"), (b"B", ""), (b"F", "line")])
            self.assertEqual({who for who, _ in was}, {b"A", b"B", b"F", b"friend"})
            me.session.combat.dead = True
            self.assertEqual([one for one in after(1) if one[0] != b"friend"], [])
            self.assertEqual({who for who, look in links[5:]}, {b"A", b"F", b"friend"})
            # after: nothing before that, and nothing at all if he falls meanwhile
            after(3)
            me.session.combat.dead = False
            links.clear()
            his.do_thread({**his.rules["activeSkill_1"][0], "after": 0.35}, (0.0, 0.0, 0.0), 11, (11, 7))
            after(0.3)
            self.assertEqual(links, [])
            after(0.2)
            self.assertEqual({who for who, _ in links}, {b"A", b"F", b"friend"})
            after(5)
            # where it begins, in third and in first person
            places.clear()
            for first in False, True:
                me.session.first_person = first
                his.do_thread({**his.rules["activeSkill_1"][0], "hand": [1.0, 2.0, 3.0], "eye": [0.0, 1.0, 2.0]}, (0.0, 0.0, 0.0), 11, (11, 7))
                self.assertEqual(places[0], [0.0, 1.0, 2.0] if first else [1.0, 2.0, 3.0])
                after(5)
                places.clear()
            links.clear()
            his.do_thread({**his.rules["activeSkill_1"][0], "after": 0.35}, (0.0, 0.0, 0.0), 11, (11, 7))
            me.session.combat.dead = True
            after(2)
            self.assertEqual(links, [])
            # of nanites: nothing for the client, and the loader is told where each ends for as long as it is there
            me.session.combat.dead = False
            me.session.characters = types.SimpleNamespace(role="h901")
            friends.clear()
            with mock.patch.object(threads, "time", types.SimpleNamespace(monotonic=lambda: clock[0])):
                his.do_thread({**his.rules["activeSkill_1"][0], "look": threads.NANITES}, (0.0, 0.0, 0.0), 11, (11, 7))
                role, *lines = threads.now(me.session).split("\n")
                self.assertEqual((role, sorted(line.split(" ", 1)[1] for line in lines)), ("h901", ["0.00 1.10 12.00 0", "0.00 1.10 20.00 0"]))
                del spots[b"A"]
                after(1)
                self.assertEqual([line.split(" ", 1)[1] for line in threads.now(me.session).split("\n")[1:]], ["0.00 1.10 20.00 0"])
                after(4)
                self.assertEqual(threads.now(me.session), "h901")
                threads.tie(me.session, "left", b"F", lambda: (1.0, 2.0, 3.0), 1)  # nobody takes it away: it goes by itself
                clock[0] += 2
                self.assertEqual((threads.now(me.session), threads.now(None)), ("h901", ""))
                # marked at the end: a while, but not longer than he is there
                spots[b"A"] = (0.0, 0.0, 12.0)
                his.do_thread({**his.rules["activeSkill_1"][0], "look": threads.NANITES, "mark": 6.0}, (0.0, 0.0, 0.0), 11, (11, 7))
                self.assertEqual([line[-1] for line in threads.now(me.session).split("\n")[1:]], ["0", "0"])
                after(3.2)
                self.assertEqual(sorted(line.split(" ", 1)[1] for line in threads.now(me.session).split("\n")[1:]), ["0.00 1.10 12.00 1", "0.00 1.10 20.00 1"])
                del spots[b"A"]
                self.assertEqual([line.split(" ", 1)[1] for line in threads.now(me.session).split("\n")[1:]], ["0.00 1.10 20.00 1"])
                me.session.spaceno = 2
                self.assertEqual(threads.now(me.session), "h901")
                me.session.spaceno = 1
                threads.mark(me.session, b"F", lambda: (1.0, 2.0, 3.0), 6)
                after(6.2)
                self.assertEqual(threads.now(me.session), "h901")
                # who falls himself marks nobody
                his.do_thread({**his.rules["activeSkill_1"][0], "look": threads.NANITES, "mark": 6.0}, (0.0, 0.0, 0.0), 11, (11, 7))
                me.session.combat.dead = True
                after(4)
                self.assertEqual(threads.now(me.session), "h901")
            self.assertEqual(links, [])

    def test_other_button(self):
        """An ability that the game has on another button gets a number of its own; the rules of its owner still know it."""
        skills = {str(n): {"SkillID": n, "FireType": 50 + n % 2, "buttonEnum": 9 + n % 2, "maxEnergy": 100, "SkillName": "theirs", "tipDesc": "x"}
                  for n in (11, 12, 13, 21, 22, 23)}  # 11 and 21 on one button, 12 and 22 on the other
        os.mkdir(os.path.join(gate.TABLES, "SkillLite"))
        with open(os.path.join(gate.TABLES, "SkillLite", "SkillInfo.json"), "w", encoding="utf-8") as file:
            json.dump(skills, file)
        thrown = {"use": "h308", "take": "second", "name": "Shield Throw"}
        self.characters({**GOOD, "kit": {"like": "h103", "first": thrown}}, {**GOOD, "id": "h902", "kit": {"like": "h103", "first": {"use": "h308"}}})
        row, own = gate.game_table("ReliquaryData")["901"], 901 * roster.COPY + 22
        self.assertEqual((row["activeSkill_1"], row["activeSkill_2"], gate.game_table("ReliquaryData")["902"]["activeSkill_1"]), ([str(own)], ["12"], ["21"]))
        new = gate.game_table("SkillLite/SkillInfo")
        self.assertEqual({key: new[key] for key in skills}, skills)
        self.assertEqual([new[str(own)][name] for name in ("SkillID", "FireType", "buttonEnum", "SkillName", "tipDesc")], [own, 51, 10, "Shield Throw", "x"])
        self.assertEqual([one for one in new if int(one) >= 900 * roster.COPY], [str(own)])
        self.assertEqual([roster.games(n) for n in (own, 22, 901007, None, "gun")], [22, 22, 901007, None, "gun"])
        self.assertEqual([roster.mine(who, 22) for who in ("h901", "h902", "h308")], [own, 22, 22])
        self.assertEqual(roster.mine("h901", 12), 12)
        self.assertEqual([roster.check({**GOOD, "kit": {"like": "h103", "first": one}}, "h901")["parts"]["first"]["bare"] for one in ({}, {"bare": True})], [False, True])
        with self.assertRaises(ValueError):
            roster.check({**GOOD, "kit": {"like": "h103", "first": {"bare": 1}}}, "h901")
        with self.assertRaises(ValueError):
            roster.check({**GOOD, "kit": {"like": "h103", "first": {"take": "super"}}}, "h901")
        with self.assertRaises(ValueError):
            roster.check({**GOOD, "kit": {"like": "h103", "super": {"take": "first"}}}, "h901")
        # the button of the blow as well, whose skills no character shares with another here
        relics_ = {n: {**row, "activeSkill_3": ["31"]} for n, row in TABLES["ReliquaryData"].items()}
        made, more = roster.moved({"id": "h905", "kit": "h103", "parts": roster.check(
            {**GOOD, "kit": {"like": "h103", "melee": {"use": "h308", "take": "first", "cooldown": 20}}}, "h901")["parts"]},
            relics_, {**skills, "31": {"FireType": 1, "buttonEnum": 7}})
        self.assertEqual((made, more), ({"activeSkill_3": ["9050021"]}, [(21, 9050021, {"SkillID": 9050021, "FireType": 1, "buttonEnum": 7})]))
        heard = []

        class Owner(kits.Kit):
            show = second = lambda me: None
            cast = lambda me, skill, place: heard.append(("cast", skill, place, me.casts[skill]))
            landed = lambda me, monster, skill, spell, base: heard.append(("hit", skill, me.place(skill)))
        session = types.SimpleNamespace(characters=types.SimpleNamespace(role="h901"), position=(0.0, 0.0, 0.0), places={})
        session.abilities = kits.abilities.Abilities.__new__(kits.abilities.Abilities)
        session.abilities.session, session.abilities.form = session, None
        self.assertEqual([session.abilities.place(n) for n in (own, 22, 12, 23)], ["activeSkill_1", "activeSkill_1", "activeSkill_2", None])
        traits = types.SimpleNamespace(role="h103", owner="h901", session=session, weak=False, scenery=None)
        with mock.patch.dict(kits.KITS, {"h308": Owner}):
            his = roster_kit.of(traits, roster.parts("h901"))
            his.cast(own, "activeSkill_1")
            his.landed(None, own, 5, 1.0)
        self.assertEqual(heard, [("cast", 22, "activeSkill_2", 1), ("hit", 22, "activeSkill_2")])

    @unittest.skipUnless(sys.version_info[:2] == (3, 11), "the client's Python is 3.11")
    def test_pages_have_his_names_and_texts(self):
        """The same ability on the page of the kit's character and on his."""
        table = {"opnames": {hex(n): name for name, n in opcode.opmap.items()},
                 "caches": {hex(n): count for n, count in enumerate(opcode._inline_cache_entries) if count}}
        texts = {"1": "Kabr raises Kabr's wall. Kabroxi: {time}", "2": "Kabr", "3": "Jolder's dome"}
        skills = {1774: {"tipTitle": "Wall", "tipDesc": "1", "detailedDesc": "1", "TEXT_TOKEN": {"tipDesc": ["time"]}}, 229: {"tipTitle": "Dome", "tipDesc": "3"},
                  5: {"tipTitle": "Other"}}
        util = types.SimpleNamespace(GetSkillUIData=lambda skill: skills.get(int(skill), {}),
                                     GetSkillLinkText=lambda role, link, level, pvp=False, others=None: ("2", {"time": link}),
                                     GetSkillCD=lambda role, skill, data=None: 18.0)
        language = types.SimpleNamespace(convertStringByKey=lambda text: texts.get(text, text))
        modules = {name: types.ModuleType(name) for name in ("cc", "Data", "Data.RoleData", "NewGUI", "NewGUI.GUIView", "NewGUI.GUIView.CharacterUI")}
        modules["cc"].LangWidgetManager = types.SimpleNamespace(getInstance=lambda: language)
        modules["Data.RoleData"].Data = {"h202": {"name": "2"}, "h204": {"name": "Jolder"}}
        modules["NewGUI.GUIView.CharacterUI"].CharacterUtil = util
        words = {"h904": {"name": "Za-1", "kits": ("h202", "h204"), "skills": {229: {"tipTitle": "Ward", "tipDesc": "Mine."}}, "waits": {1774: 25.0}}}

        def ask(roleID, skill):  # a function of the client that has the character in a variable
            return util.GetSkillUIData(skill)

        class Page:
            def __init__(self, role):
                self.roleID = role

            def ask(self, skill):
                return (lambda: util.GetSkillUIData(skill))()
        with mock.patch.object(hotfix, "opnames", lambda: table), mock.patch.dict(sys.modules, modules):
            for body in hotfix.own_words(table, words):
                exec(marshal.loads(body), {"__builtins__": __builtins__})
            for asks in (ask, lambda role, skill: Page(role).ask(skill)):
                mine = asks("h904", "1774")
                self.assertEqual((mine["tipTitle"], mine["tipDesc"], mine["detailedDesc"]), ("Wall", *["Za-1 raises Za-1's wall. Kabroxi: {time}"] * 2))
                self.assertEqual(mine["TEXT_TOKEN"], {"tipDesc": ["time"]})
                self.assertEqual(asks("h904", 229), {"tipTitle": "Ward", "tipDesc": "Mine."})
                self.assertEqual((asks("h904", 5), asks("h904", 6)), ({"tipTitle": "Other"}, {}))
                self.assertIs(asks("h202", 1774), skills[1774])
            self.assertIs(util.GetSkillUIData(1774), skills[1774])  # in a fight nobody asks for a character
            self.assertEqual(util.GetSkillLinkText("h904", 7, 1), ("Za-1", {"time": 7}))
            self.assertEqual(util.GetSkillLinkText("h202", 7, 1), ("2", {"time": 7}))
            self.assertEqual([util.GetSkillCD(*asked) for asked in (("h904", "1774"), ("h904", 229), ("h202", 1774, None))], [25.0, 18.0, 18.0])

    @unittest.skipUnless(sys.version_info[:2] == (3, 11), "the client's Python is 3.11")
    def test_an_ability_on_another_button_has_the_code_of_the_games(self):
        """What the client gets for it, in Python: a class of its own with all that the other one does, and the same timeline under its number."""
        table = {"opnames": {hex(n): name for name, n in opcode.opmap.items()},
                 "caches": {hex(n): count for n, count in enumerate(opcode._inline_cache_entries) if count}}
        kind = type("SkillMetaClass", (type,), {})
        old = kind("Skill228", (), {"SkillID": 228, "FireType": 50, "OnStart": lambda self: self.SkillID})
        known, skills = {228: old}, "Data.SunshineData.RoleSkillData"
        modules = {name: types.ModuleType(name) for name in (
            "Universal", "Universal.CommonMods", "Universal.CommonMods.LogicFlow", "Data", "Data.SunshineData", skills, f"{skills}.228",
            f"{skills}.GenerateTimelineData", f"{skills}.GenerateTimelineData.timeline_228_data")}
        modules["Universal.CommonMods.LogicFlow"].SkillMeta = types.SimpleNamespace(GetSkill=known.get, SkillID2Class=known)
        with mock.patch.object(hotfix, "opnames", lambda: table), mock.patch.dict(sys.modules, modules):
            rows = {"SkillLite/SkillInfo": [(228, 9040228, {"SkillID": 9040228, "FireType": 51}), (2524, 904007, {"SkillID": 904007})]}
            new = [body for body in map(marshal.loads, hotfix.rows(rows)) if "SkillID2Class" in body.co_names]
            self.assertEqual(len(new), 1)  # our Ascend is no copy
            self.assertFalse([body for body in map(marshal.loads, hotfix.rows(rows)) if "SPECIAL_CLOSE_FIRE_SKILL" in body.co_names])
            exec(new[0], {"__builtins__": __builtins__})
            own = known[9040228]
            self.assertEqual((own.SkillID, own.FireType, own.__dict__["OnStart"](own), type(own)), (9040228, 51, 9040228, kind))
            self.assertEqual((old.SkillID, old.FireType, set(known)), (228, 50, {228, 9040228}))
            self.assertIs(sys.modules[f"{skills}.9040228"], modules[f"{skills}.228"])
            self.assertIs(sys.modules[f"{skills}.GenerateTimelineData.timeline_9040228_data"], modules[f"{skills}.GenerateTimelineData.timeline_228_data"])
            self.assertIs(getattr(modules[skills], "9040228"), modules[f"{skills}.228"])
            rings = types.ModuleType("NewGUI.GUIView.MainUI.SkillUI")
            rings.SkillUIConst = types.SimpleNamespace(SPECIAL_CLOSE_FIRE_SKILL=[2959])
            with mock.patch.dict(sys.modules, {**{name: types.ModuleType(name) for name in ("NewGUI", "NewGUI.GUIView", "NewGUI.GUIView.MainUI")}, rings.__name__: rings}):
                blow = [marshal.loads(body) for body in hotfix.rows({"SkillLite/SkillInfo": [(1635, 9041635, {"SkillID": 9041635, "FireType": 1})]})]
                exec(next(body for body in blow if "SPECIAL_CLOSE_FIRE_SKILL" in body.co_names), {"__builtins__": __builtins__})
            self.assertEqual(rings.SkillUIConst.SPECIAL_CLOSE_FIRE_SKILL, [2959, 9041635])  # its button shows how far it is

    @unittest.skipUnless(sys.version_info[:2] == (3, 11), "the client's Python is 3.11")
    def test_one_shot_a_press(self):
        table = {"opnames": {hex(n): name for name, n in opcode.opmap.items()},
                 "caches": {hex(n): count for n, count in enumerate(opcode._inline_cache_entries) if count}}
        guns = types.ModuleType("Scene.Entities.Skill.OperatorGun")
        guns.OperatorGun = type("OperatorGun", (), {"IsAuto": lambda self: "as the player wants"})
        packages = {name: types.ModuleType(name) for name in ("Scene", "Scene.Entities", "Scene.Entities.Skill")}
        packages["Scene.Entities.Skill"].OperatorGun = guns
        with mock.patch.dict(sys.modules, {**packages, guns.__name__: guns}):
            exec(marshal.loads(bytes(hotfix.one_shot_a_press(table, ("aw08h901",)))), {"__builtins__": __builtins__})
        gun, ns = guns.OperatorGun(), types.SimpleNamespace
        for weapon, auto in ((ns(weaponID="aw08h901"), False), (ns(weaponID="aw08b01"), "as the player wants"), (None, "as the player wants")):
            gun.entity = ns(Weapon=ns(weapon=weapon))
            self.assertEqual(gun.IsAuto(), auto)

    @unittest.skipUnless(sys.version_info[:2] == (3, 11), "the client's Python is 3.11")
    def test_no_fire_in_hand(self):
        table = {"opnames": {hex(n): name for name, n in opcode.opmap.items()},
                 "caches": {hex(n): count for n, count in enumerate(opcode._inline_cache_entries) if count}}
        module = types.ModuleType("Component.WeaponSystemComponent.WeaponSFXComponent")
        above = type("SFXComponent", (), {"PlayEffectWhenValid": lambda self, effectId, *args, **kwargs: (effectId, args, kwargs)})
        module.WeaponSFXComponent = type("WeaponSFXComponent", (above,), {})
        packages = {name: types.ModuleType(name) for name in ("Component", "Component.WeaponSystemComponent")}
        packages["Component.WeaponSystemComponent"].WeaponSFXComponent = module
        with mock.patch.dict(sys.modules, {**packages, module.__name__: module}):
            exec(marshal.loads(bytes(hotfix.no_fire_in_hand(table, ("h903",)))), {"__builtins__": __builtins__})
        gun, ns = module.WeaponSFXComponent(), types.SimpleNamespace
        for role, effect, plays in (("h903", "e303a1fire", False), ("h903", "e303a1firefps", False), ("h903", "e1", True), ("h303", "e303a1fire", True)):
            gun.entity = ns(holder=ns(Role=ns(roleID=role)))
            self.assertEqual(gun.PlayEffectWhenValid(effect, 2, scale=3), (effect, (2,), {"scale": 3}) if plays else None)
            self.assertEqual(gun.PlayEffectWhenValid(effectId=effect), (effect, (), {}) if plays else None)
        self.assertEqual(above().PlayEffectWhenValid("e303a1fire"), ("e303a1fire", (), {}))  # what is not a gun keeps it
        bullets = types.ModuleType("Scene.Entities.Bullet.BulletManager")
        bullets.BulletManager = type("BulletManager", (), {"CreateBulletByCAID": lambda self, *args, **kwargs: (args, kwargs)})
        bullets.Game = ns(Player=ns(Role=ns(roleID="h903")))
        packages = {name: types.ModuleType(name) for name in ("Scene", "Scene.Entities", "Scene.Entities.Bullet")}
        packages["Scene.Entities.Bullet"].BulletManager = bullets
        with mock.patch.dict(sys.modules, {**packages, bullets.__name__: bullets}):
            exec(marshal.loads(bytes(hotfix.unseen_shots(table, ("h903",)))), {"__builtins__": __builtins__})
            slow = {"trajectoryEffectID": "", "bulletSpeed": 60.0, "initSpeed": 60.0}
            for role, effect, seen in (("h903", "e303a1beam", slow), ("h903", "mt1", None), ("h303", "e303a1beam", None)):
                bullets.Game.Player.Role.roleID = role
                shot = {"trajectoryEffectID": effect, "bulletSpeed": 300.0}
                self.assertEqual(bullets.BulletManager().CreateBulletByCAID(999, dict(shot), True), ((999, seen or shot, True), {}))
                self.assertEqual(bullets.BulletManager().CreateBulletByCAID(999, dict(shot), force=False), ((999, seen or shot), {"force": False}))
            self.assertEqual(bullets.BulletManager().CreateBulletByCAID(9, {}), ((9, {}), {}))
            lock = types.ModuleType("Scene.Entities.Skill.SkillLite.LogicArgFunc")
            lock.SortEntityIDListByCameraAngle = lambda found, weak: sorted(found)
            skill = {name: types.ModuleType(name) for name in ("Scene.Entities.Skill", "Scene.Entities.Skill.SkillLite")}
            skill["Scene.Entities.Skill.SkillLite"].LogicArgFunc = lock
            with mock.patch.dict(sys.modules, {**skill, lock.__name__: lock}):
                exec(marshal.loads(bytes(hotfix.one_lock(table, ("h903",)))), {"__builtins__": __builtins__})
                for role, found in (("h903", ["a"]), ("h303", ["a", "b"])):
                    bullets.Game.Player.Role.roleID = role
                    self.assertEqual(lock.SortEntityIDListByCameraAngle(["b", "a"], True), found)
                    self.assertEqual(lock.SortEntityIDListByCameraAngle([], True), [])

    @unittest.skipUnless(sys.version_info[:2] == (3, 11), "the client's Python is 3.11")
    def test_a_blank_ability_does_nothing_by_itself(self):
        table = {"opnames": {hex(n): name for name, n in opcode.opmap.items()},
                 "caches": {hex(n): count for n, count in enumerate(opcode._inline_cache_entries) if count}}
        kind, base = type("SkillMetaClass", (type,), {}), type("SkillLogicClient", (), {"GetName": lambda self: "kept"})
        old = kind("Skill1774", (base,), {"SkillID": 1774, "FireType": 50, "buttonEnum": 9, "CheckSelfCondition": lambda: True, "OnStart": lambda: "barricade"})
        known, skills = {1774: old}, "Data.SunshineData.RoleSkillData"
        modules = {name: types.ModuleType(name) for name in (
            "Universal", "Universal.CommonMods", "Universal.CommonMods.LogicFlow", "Data", "Data.SunshineData", skills, f"{skills}.501",
            f"{skills}.GenerateTimelineData", f"{skills}.GenerateTimelineData.timeline_501_data")}
        modules["Universal.CommonMods.LogicFlow"].SkillMeta = types.SimpleNamespace(GetSkill=known.get, SkillID2Class=known)
        with mock.patch.object(hotfix, "opnames", lambda: table), mock.patch.dict(sys.modules, modules):
            modules[f"{skills}.501"].Data = {"trackList": ["fires", "ends"]}
            rows = {"SkillLite/SkillInfo": [(1779, 9049002, {"SkillID": 9049002, "FireType": 51, "buttonEnum": 10})]}
            new, = [body for body in map(marshal.loads, hotfix.rows(rows)) if "SkillID2Class" in body.co_names]
            exec(new, {"__builtins__": __builtins__})
            own = known[9049002]
            self.assertEqual((own.SkillID, own.logicClassID, own.FireType, own.buttonEnum, own.__bases__, type(own)), (9049002, 9049002, 51, 10, (base,), kind))
            self.assertFalse(hasattr(own, "OnStart"))
            self.assertTrue(own.__dict__["CheckSelfCondition"]())
            self.assertEqual(old.__dict__["OnStart"](), "barricade")  # Kabr keeps his
            self.assertEqual(sys.modules[f"{skills}.9049002"].Data, {"skillData": hotfix.BLANK, "trackList": ["fires", "ends"]})
            self.assertIs(getattr(modules[skills], "9049002"), sys.modules[f"{skills}.9049002"])
            self.assertEqual(modules[f"{skills}.501"].Data, {"trackList": ["fires", "ends"]})
            self.assertIs(sys.modules[f"{skills}.GenerateTimelineData.timeline_9049002_data"], modules[f"{skills}.GenerateTimelineData.timeline_501_data"])
            # and one that he jumps up with: the client brings him down for the impact
            whole, kabr = f"{skills}.GenerateTimelineData.timeline_501_data", f"{skills}.GenerateTimelineData.timeline_1774_data"
            sys.modules[kabr] = types.ModuleType(kabr)
            sys.modules[kabr].allFrame = {hotfix.FALLS: {"Type": "AutoAirborneFrame", "time": 0.4, "gravity": -300}}
            sys.modules[whole].allFrame = {hotfix.FIRES: {"time": 0}, hotfix.ENDS: {"Type": "FireEndframe", "time": 0.6}}
            sys.modules[whole].kept = 1
            with mock.patch.object(roster, "lands", return_value=0.65):
                new, = [body for body in map(marshal.loads, hotfix.rows(rows)) if "SkillID2Class" in body.co_names]
            exec(new, {"__builtins__": __builtins__})
            slam = sys.modules[f"{skills}.GenerateTimelineData.timeline_9049002_data"]
            self.assertEqual({name: one["time"] for name, one in slam.allFrame.items()}, {hotfix.FIRES: 0, hotfix.ENDS: 0.8, hotfix.FALLS: 0.58})
            self.assertEqual((slam.kept, slam.allFrame[hotfix.FALLS]["gravity"], slam.PlayerSortFrameList), (1, -300, [hotfix.FIRES, hotfix.FALLS, hotfix.ENDS]))
            self.assertEqual(sys.modules[whole].allFrame[hotfix.ENDS]["time"], 0.6)  # the game's own stay as they are
            self.assertEqual(sys.modules[kabr].allFrame[hotfix.FALLS]["time"], 0.4)
            # the two of a Super with "roam": one that is held, and the step with the movement of the game
            dash = f"{skills}.GenerateTimelineData.timeline_2204_data"
            sys.modules[dash] = types.ModuleType(dash)
            sys.modules[dash].allFrame = {hotfix.GLIDES: {"Type": "CommonMotionFrameNew", "horizontalSpeed": 0.0, "commonMotionType": 1}, hotfix.STANDS: {"Type": "SetMaxSpeedLevelFrame", "MAX_SPEED_LEVEL": 0}}
            roam = hotfix.roaming.check({"charge": 1, "waits": 2, "metres": 5})
            for number, order in ((9049004, [hotfix.FIRES, hotfix.ENDS]), (9049005, [hotfix.FIRES, hotfix.STANDS, hotfix.GLIDES, hotfix.ENDS])):
                rows = {"SkillLite/SkillInfo": [(256, number, {"SkillID": number, "FireType": 60, "buttonEnum": 4})]}
                with mock.patch.object(roster, "roaming_of", return_value=roam):
                    new, = [body for body in map(marshal.loads, hotfix.rows(rows)) if "SkillID2Class" in body.co_names]
                exec(new, {"__builtins__": __builtins__})
                line = sys.modules[f"{skills}.GenerateTimelineData.timeline_{number}_data"]
                self.assertEqual(line.PlayerSortFrameList, order)
                self.assertEqual(sys.modules[f"{skills}.{number}"].Data["skillData"], hotfix.HELD if number == 9049004 else hotfix.STEPPED)
            self.assertEqual((line.allFrame[hotfix.GLIDES]["commonMotionType"], line.allFrame[hotfix.GLIDES]["horizontalSpeed"]), (1, 20.0))
            self.assertEqual((line.allFrame[hotfix.STANDS]["Type"], line.allFrame[hotfix.ENDS]["Type"]), ("SetMaxSpeedLevelFrame", "FireEndframe"))
            self.assertEqual(sys.modules[dash].allFrame[hotfix.GLIDES]["horizontalSpeed"], 0.0)
            self.assertEqual(sys.modules[f"{skills}.GenerateTimelineData.timeline_9049004_data"].allFrame[hotfix.ENDS]["time"], 3.0)

    def test_guest_energy(self):
        """The rules of a guest count with the energy of his passive, which the character does not have (Jolder: Rage)."""
        told = []
        slots = {90: {"skillID": 1, "curEnergy": 0.0}}
        session = types.SimpleNamespace(avatar_id=b"P", guids={b"P"}, abilities=types.SimpleNamespace(known={"Slot_slotData": slots}),
                                        set_attr=lambda *what: told.append(what), entity_call=lambda *what, **more: told.append(what))
        traits = types.SimpleNamespace(role="h202", owner="h901", session=session, scenery=None)
        for role, energies in kits.ENERGIES.items():
            if role == "h104":  # nobody can be like the host
                continue
            with self.subTest(role), mock.patch.object(kits.abilities, "info", lambda skill: {"maxEnergy": 100}), \
                    mock.patch.object(kits.abilities, "number", lambda what, level=1: what if isinstance(what, int) else 1.0):
                his = roster_kit.of(traits, {"super": {"use": role, "rules": [], "cooldown": None}})
                if guest := his.guests.get("superAbility"):
                    self.assertEqual(guest.amounts.keys(), energies.keys())
                    guest.gain(1.0)
                    guest.show()
        self.assertEqual(told, [])  # the button is that of the character

    def test_a_super_with_shots(self):
        """A Super with a gun of its own: what character.json can say, the rows for both sides, the shots, their damage and the end."""
        for bad in ({"shots": 0}, {"shots": 31}, {"shots": 6.0}, {"shots": True}, {"seconds": 12}, {"damage": 5}, {"shots": 6, "seconds": 0}, {"shots": 6, "damage": -1},
                    {"shots": 6, "use": "h204"}):
            with self.assertRaises(ValueError, msg=bad):
                roster.ability(bad, "super", "h303")
        with self.assertRaises(ValueError):
            roster.ability({"shots": 6}, "first", "h303")
        self.assertNotIn("shots", roster.ability({}, "super", "h303"))
        part = roster.ability({"shots": 6, "name": "Golden Gun"}, "super", "h303")
        self.assertEqual((part["blank"], part["shots"], part["seconds"], part["damage"]), (True, 6, 12, 1250))
        said = {"id": "h901", "name": "He", "kit": "h303", "parts": {"super": part}}
        tables = {"WeaponData": {roster.GUN_LIKE: {"fixPerkPropID": "p", "graphID": "g", "weaponSkillLiteID": 100001}},
                  "FixPerkData": {"p": {"Weapon": {"capacity": 8.0, "isAuto": True, "reloadTime": 3}, "Bullet": {"maxHitDamageMonster": 9.0, "hitRatio": 1.6}}},
                  "SkillLiteTransformData": {"Data": {str(roster.FORM_LIKE): {"exitOnDie": True, "TransformType": 2}}}, "BaseModel": {roster.GUN_LIKE: {"modelFile": ["x"]}}}
        skills = {"5": {"FireType": 50, "buttonEnum": 10}, "385": {"FireType": 3, "buttonEnum": 12}}
        made, (row,) = roster.moved(said, {"303": {"superAbility": "385"}}, skills)
        self.assertEqual((made, row[:2]), ({"superAbility": "9019003"}, (385, 9019003)))
        rows = roster.armed(said, lambda name: tables.get(name, {}), skills, {"activeSkill_1": ["5"]})
        (_, name, numbers), = rows["FixPerkData"]
        self.assertEqual((numbers["Weapon"]["capacity"], numbers["Weapon"]["maxBulletNum"], numbers["Weapon"]["isAuto"], numbers["Weapon"]["reloadTime"]), (6.0, 1, False, 3))
        self.assertEqual(numbers["Bullet"], {"maxHitDamageMonster": 1250.0, "hitRatio": 1.6})
        (_, key, form), = rows[roster.FORM_TABLE]
        self.assertEqual((key, form["skillID"], form["keepEnergy"], form["tmpUseWeapon"], form["ReplaceSkills"]), (90901, 9019003, 12, name, []))
        self.assertEqual(rows["BaseModel"][0][2], {"charID": name})  # without gun.osm one sees that of the game
        self.assertEqual(roster.armed(said, lambda name: {}, skills, {}), {})
        with mock.patch.object(roster, "known", lambda folder: rows):  # the server's table has its rows one level down
            table = roster.add("SkillLiteTransformData", json.loads(json.dumps(tables["SkillLiteTransformData"])), "")
        self.assertEqual((table["Data"]["90901"]["exitOnDie"], table["Data"]["90901"]["TransformType"], set(table)), (True, 1, {"Data"}))

        # In a fight
        ns, told, hurt, blows, log = types.SimpleNamespace, [], [], [], []
        weapon = {"maxHitDamageMonster": 1250.0, "hitRatio": 1.6}
        session = ns(avatar_id=b"P", slot="kinetic", ammo={"kinetic": ["u", "aw01", 5, 9]}, equipped={"kinetic": ("u", "aw01")}, weapons={}, log=log.append,
                     set_attr=lambda *what: told.append(what), set_props=lambda eid, props: told.append(props), entity_call=lambda *what, **more: told.append(what),
                     characters=ns(role="h901"), relics=ns(level=lambda skill: 2), trove=ns(data=None), monsters={},
                     combat=ns(numbers=iter(range(9)), skilled=lambda place: 2.0, strength=lambda *what: (1.0, what[3]["weak"])),
                     traits=ns(blow=blows.append, skill=lambda *what: 1.0, landed=lambda *what: None),
                     damage=lambda enemy, hit, cost, weak, how: hurt.append((enemy, cost, weak, how)))
        session.show_ammo = lambda slot, **more: None
        his = abilities.Abilities.__new__(abilities.Abilities)
        vars(his).update(session=session, form=None, until=0.0, leaving=False, own_slot=None, draws=None, blows={}, fires={}, osiris=mock.Mock(), corruption=mock.Mock(), inborn=mock.Mock(),
                         silent=0.0, shown=0.0)
        his.roam = abilities.roaming.Roam(his)
        held, clock = [], [100.0]
        his.hold = held.append
        with mock.patch.object(abilities.prologue, "magazine", lambda weapon: (6, 0)), mock.patch.object(abilities.combat, "weapon", lambda weapon_: ({}, weapon)), \
                mock.patch.object(abilities.time, "monotonic", lambda: clock[0]), mock.patch.object(abilities, "number", lambda what, level=1: 10.0 * level), \
                mock.patch.object(abilities.prologue, "skills", lambda ids: {}):
            his.enter(form)
            self.assertEqual((his.gun, session.slot, session.ammo["temporary_weapon"][1:]), (name, "temporary_weapon", [name, 6, 0]))
            draw = ("Weapon.ServerSetWeapon", "temporary_weapon", True, True)
            his.tick(clock[0] + abilities.DRAWN - 0.1)
            self.assertNotIn(draw, told)  # the client would not do it yet
            clock[0] += abilities.DRAWN
            his.tick(clock[0])
            his.flew(name)
            his.tick(clock[0])
            self.assertEqual(told.count(draw), 1)
            his.flew("aw01")  # it did not do it: once more
            his.tick(clock[0])
            self.assertEqual(told.count(draw), 2)
            his.shot(b"E", {"weak": True}, "a")
            his.shot(b"E", {"weak": False}, "a")
            self.assertEqual(hurt, [(b"E", 1250 * 2 * 2 * 1.6, True, 9019003), (b"E", 1250 * 2 * 2, False, 9019003)])
            for left in range(5, -1, -1):
                self.assertEqual(his.gun, name)
                session.ammo["temporary_weapon"][2] = left
                his.fired()
                his.tick(clock[0])
            self.assertEqual((len(blows), his.gun), (6, name))  # the last bullet has to land yet
            clock[0] += abilities.LAST_SHOT + 0.1
            his.tick(clock[0])
            self.assertEqual((his.form, his.gun, session.slot, set(session.ammo), held), (None, None, "kinetic", {"kinetic"}, [name, "aw01"]))
            self.assertIn({"SuperAbility_preExiting": False, "SuperAbility_transformID": 0}, told)
            his.fired()
            self.assertEqual(len(blows), 6)
            his.form = {**form, "TransformID": 10037}  # one of the game's own that carries something
            self.assertIsNone(his.gun)
            his.form = None
            his.enter(form)  # and without a shot the time ends it
            clock[0] += 11.9
            his.tick(clock[0])
            self.assertEqual(his.gun, name)
            clock[0] += 0.2
            his.tick(clock[0])
            self.assertEqual((his.gun, session.slot), (None, "kinetic"))
            his.enter(form)  # his death, another character, another place
            his.leave()
            his.leave()
            self.assertEqual((his.gun, session.slot, set(session.ammo)), (None, "kinetic", {"kinetic"}))

    def test_most(self):
        self.characters(*({**GOOD, "id": f"h9{n:02}"} for n in range(roster.MOST + 2)))
        self.assertEqual(len(roster.everybody()), roster.MOST)

    def test_levels(self):
        """The rules are those of the kit, the levels are his own."""
        self.characters(GOOD)
        session = self.session("h901")
        his = talents.Talents(session)
        self.assertEqual((his.role, roster.of("h308")), ("h103", "h308"))
        session.relics.saved("h103")["reliquaryData"] = {"levelData": {"61": 1}}
        self.assertFalse(his.has(1))
        session.relics.saved("h901")["reliquaryData"] = {"levelData": {"61": 1}}
        self.assertTrue(his.has(1))
        self.assertNotIn("h901", inborn.APART)

    def test_ascend(self):
        """A kit without Ascend gets ours, for some seconds after one of the two abilities; one with it keeps its own."""
        more = {"SkillLite/SkillInfo": {"2524": {"SkillID": 2524, "SkillName": "Tan-2's", "ALL_TEXT_TOKEN": {"a": 1}}},
                "SkillLiteParamData": {f"{n}_prime_1": {"paramID": f"{n}_prime_1", "skillID": 2524, "PVEVal": 0.08, "PVEVal_1": 0.08, "PVEVal_5": 0.2}
                                       for n in (303, 308)},
                "ReliquaryData": {**TABLES["ReliquaryData"], "308": {**TABLES["ReliquaryData"]["308"], "passivePrimeSkill": ["2601"]}}}
        os.mkdir(os.path.join(gate.TABLES, "SkillLite"))
        for name, table in more.items():
            with open(os.path.join(gate.TABLES, name + ".json"), "w", encoding="utf-8") as file:
                json.dump(table, file)
        self.characters(GOOD, {**GOOD, "id": "h902", "kit": {"like": "h308"}})
        traits.abilities.number.cache_clear()
        self.addCleanup(traits.abilities.number.cache_clear)
        self.assertEqual([gate.game_table("ReliquaryData")[n].get("passivePrimeSkill") for n in ("901", "902", "103")], [["901007"], ["2601"], None])
        shown = gate.game_table("SkillLite/SkillInfo")
        self.assertEqual((shown["901007"]["tipDesc"], shown["901007"]["ALL_TEXT_TOKEN"], "902007" in shown), (roster.ASCEND_TEXTS[0], {}, False))
        self.assertEqual([roster.ascends(who) for who in ("h901", "h902", "h103", "h303")], [True, False, False, False])
        his = types.SimpleNamespace(owner="h901", role="h103", prime=0, until={}, favored=lambda name: 0.0, trait=lambda *which: False,
                                    talent=lambda *which: False, dusk=None, kit=types.SimpleNamespace(always=lambda monster: 0.0))
        for name in ("holds", "start", "rises", "always"):
            setattr(his, name, types.MethodType(getattr(traits.Traits, name), his))
        found = []
        for his.prime in (0, 1, 5):
            his.until.clear()
            before = his.always(b"x")
            his.start("ascend", roster.ASCENDED)
            found.append((before, his.always(b"x")))
        self.assertEqual(found, [(0, 0), (0, 0.08), (0, 0.2)])
        session = self.session("h901")
        session.relics.saved("h901")["primeLevel"] = 1
        self.assertNotIn(901007, inborn.of(session, "h901"))  # the client has no part in it

    def test_crystals(self):
        """From the team level, for each of them alone."""
        self.characters(GOOD, {**GOOD, "id": "h902"})
        session = self.session("h901", team=25)
        mine = session.relics
        mine.levels["h902"] = dict.fromkeys(relics.FIELDS, 0)
        self.assertEqual((mine.crystals("h901"), mine.crystals("h902")), (2, 2))
        self.assertTrue(mine.pays("h901"))
        mine.levels["h901"][61] = 1
        self.assertEqual((mine.crystals("h901"), mine.crystals("h902")), (1, 2))
        mine.levels["h901"][62] = 1
        self.assertFalse(mine.pays("h901"))
        session.rewards.spend = lambda cost: cost == {4310901: 1}
        self.assertTrue(mine.pays("h901"))
        self.assertEqual(session.avatar["drawnCrystals"], {"h901": 1})
        mine.count()
        self.assertEqual({path[1] for path, _ in session.told}, {"h901", "h902"})

    def test_body(self):
        """A body that the loader would refuse is refused here, too."""
        def made(bone=67, weight=255, picture=0, last=2, head=(new_character.MAGIC, 2, 3, 3, 68, 44, 2, 1024), more=b""):
            path = os.path.join(self.folder("body"), "body.osm")
            with open(path, "wb") as file:
                file.write(new_character.HEADER.pack(*head) + new_character.VERTEX.pack(*[0.0] * 8, bone, 0, 0, 0, weight, 0, 0, 0, picture) * 3
                           + struct.pack("<3I", 0, 1, last) + bytes(2 * 4 * 1024 * 1024) + more)
            return path
        self.assertEqual(new_character.body(made()), (3, 1, 2))
        for wrong in ({"bone": 68}, {"weight": 254}, {"picture": 1}, {"last": 3}, {"more": b"x"}, {"head": (0, 2, 3, 3, 68, 44, 2, 1024)},
                      {"head": (new_character.MAGIC, 2, 3, 3, 72, 44, 2, 1024)}):
            with self.assertRaises(ValueError):
                new_character.body(made(**wrong))

    def pictured(self, role, **names):
        """Both files of its pictures, without a picture in them."""
        for file, text in (("pictures.json", json.dumps(names)), ("pictures.dat", "")):
            with open(os.path.join(roster.FOLDER, role, file), "w", encoding="utf-8") as out:
                out.write(text)

    def test_pictures(self):
        """Pictures of his own go before those of the face, and two characters never share a place."""
        with mock.patch.object(roster_pictures, "FREE", FREE):
            self.characters(GOOD, {**GOOD, "id": "h902"}, {**GOOD, "id": "h903"}, {**GOOD, "id": "h904"})
            self.pictured("h901", head="free_a")
            self.pictured("h902", head="free_a")
            self.pictured("h903", head="role_head_yx_h308")
            roles = gate.game_table("RoleData")
            self.assertEqual([roles[role]["newRoleIcon"] for role in ("h901", "h902", "h903", "h904", "h102")], ["free_a"] + ["head_h102"] * 4)
            self.assertEqual(roles["h901"]["roleIcon"], "free_a")
            self.assertEqual(roster.small_pictures(), {"free_a_xs": "free_a"})
            self.assertEqual([line.split(":")[0] for line in self.said], ["characters/h902", "characters/h903"])

    def test_skill_pictures(self):
        """His own pictures on the buttons, the bar and its notices; without them those of the game."""
        names = {"first": "a", "second": "b", "secondon": "c", "super": "d", "bar": "e", "restless": "f", "wild": "g"}
        self.assertEqual(names.keys(), {*roster_pictures.SKILLS})
        parts = {"passive": roster.ability({"bar": {}}, "passive", "h103"),
                 "second": roster.ability({"blank": True, "icon": "102a1", "rules": [{"when": "cast", "do": "swarm", "damage": 40}]}, "second", "h103")}
        said, relics, skills = {"id": "h901", "kit": "h103", "parts": parts}, {"103": {"activeSkill_2": ["218"]}}, {"218": {"FireType": 51, "buttonEnum": 9}}
        for drawn, icons in (names, ["e", "b"]), ({}, ["118", "102a1"]):
            self.assertEqual([(row["icon"], row["IconList"]) for _, _, row in roster.moved(said, relics, skills, drawn)[1]], [(icon, [icon]) for icon in icons])
        self.assertEqual(nourish.signs(names), [(3379, 3379, {"BuffIcon": "f"}), (3380, 3380, {"BuffIcon": "g"})])
        self.assertEqual(nourish.signs({}), [])
        self.assertEqual(roster_pictures.looks(names) | roster_pictures.story(names), {})  # nothing in the menus
        session = types.SimpleNamespace(characters=types.SimpleNamespace(role="h901"), avatar_id=b"P", guids=set(), combat=None)
        for drawn, on in (names, {9019002: "c"}), ({}, {}):
            with mock.patch.object(roster, "pictures", lambda: {"h901": drawn}):
                traits = types.SimpleNamespace(session=session, role="h103", owner="h901", until={}, scenery=None, always=lambda monster: 0)
                kit = traits.kit = roster_kit.of(traits, parts)
            self.assertEqual(kit.pictures(), {})
            kit.wild, kit.swarm = True, ({}, 9019002)
            self.assertEqual(([*kit.notices()], kit.pictures()), ([(b"P", nourish.SHOWS_WILD)], on))

    def test_crystal_picture(self):
        """His Light Crystal has its own picture, or that of his head; his other items keep that of the head."""
        for drawn, want in (({"head": "a", "crystal": "b"}, ("a", "b", "a")), ({"head": "a"}, ("a", "a", "a")), ({"crystal": "b"}, (None, "b", None)), ({}, (None,) * 3)):
            with mock.patch.object(roster, "pictures", lambda: {"h901": drawn}):
                found = roster.item_pictures()
            self.assertEqual(tuple(found.get(base + roster.number("h901")) for base in (roster.SELF, roster.CRYSTAL, roster.CONDENSATE)), want)
        self.assertEqual(roster_pictures.looks({"crystal": "b"}), {"constellationIcon": "b"})

    def test_places(self):
        """The list of borrowed pictures has nothing twice and nothing of Osiris', and every kind is spelled as roster.LOOKS has it."""
        with open(os.path.join(ROOT, "loader", "src", "portrait.c"), encoding="utf-8") as file:
            source = file.read()
        names, hashes = [one[0] for one in roster_pictures.FREE], [one[1] for one in roster_pictures.FREE]
        self.assertEqual((len(names), len(hashes)), (len({*names}), len({*hashes})))
        for name, number, *size in roster_pictures.FREE:
            self.assertNotIn(f'"{name}"', source)
            self.assertNotIn(f"0x{number:016x}", source)
            self.assertTrue(any(roster_pictures.fits(kind, *size) for kind in roster_pictures.KINDS), name)
        self.assertFalse(roster_pictures.fits("draw", 128, 128))  # the shape would do, but not the size
        self.assertLessEqual({field for fields, _ in roster_pictures.KINDS.values() for field in fields}, {*roster.LOOKS})

    def test_picture_tool(self):
        """What the tool writes is what the loader reads (portrait.c, read_theirs), and it takes a free place."""
        try:
            from PIL import Image
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("needs Pillow and numpy")
        source = self.folder("png")
        with mock.patch.object(roster_pictures, "FREE", FREE):
            self.characters(GOOD, {**GOOD, "id": "h902"})
            self.pictured("h902", head="free_a")
            path = os.path.join(roster.FOLDER, "h901")
            Image.new("RGBA", (280, 280), (200, 30, 30, 255)).save(os.path.join(source, "head.png"))
            Image.new("RGBA", (316, 540)).save(os.path.join(source, "body.png"))
            taken = new_character_pictures.used(roster.FOLDER, "h901")
            self.assertEqual(new_character_pictures.write(path, source, taken), {"head": "free_b", "body": "free_c"})
            with open(os.path.join(path, "pictures.dat"), "rb") as file:
                data = file.read()
            self.assertEqual(data[:40], b"CPT1" + struct.pack("<IQIIQII", 2, 2, 148, 148, 3, 632, 1080))
            self.assertEqual(len(data), 40 + 148 * 148 + 632 * 1080)
            self.assertEqual(roster_pictures.read(path), {"head": "free_b", "body": "free_c"})
            Image.new("RGBA", (300, 200)).save(os.path.join(source, "head.png"))
            with self.assertRaises(ValueError):  # another shape
                new_character_pictures.write(path, source, taken)
            with self.assertRaises(ValueError):  # no place left
                new_character_pictures.write(path, source, taken | {"free_b"})

    @unittest.skipUnless(sys.version_info[:2] == (3, 11), "the client's Python is 3.11")
    def test_relic_on_back(self):
        """On the character screen the relic is on the back, as in the world, and whoever comes next has it as the game wants."""
        carried = {"carryHardPoint": "back", "carryTrans": [0.1, 0.2, 0.3], "carryRotate": [1.0, 2.0, 3.0], "carryScale": 0.75}
        rows = {**TABLES["ReliquaryData"], "103": {**relic(103, "11", "12", "13"), "modelIDList": ["relic103"]},
                "308": {**relic(308, "21", "22", "23"), "modelIDList": ["relic308"]}}
        for name, table in (("ReliquaryData", rows), ("BaseModel", {"relic103": {"carryHardPoint": "belt"}, "relic308": carried})):
            with open(os.path.join(gate.TABLES, name + ".json"), "w", encoding="utf-8") as file:
                json.dump(table, file)
        self.assertEqual(roster.worn(gate.TABLES), {})
        borrowed = {"like": "h103", "super": {"use": "h308"}}
        self.characters(GOOD, {**GOOD, "id": "h902", "kit": borrowed}, {**GOOD, "id": "h903", "kit": borrowed})
        with open(os.path.join(roster.FOLDER, "h903", "preview.dat"), "wb"):
            pass
        places = roster.worn(gate.TABLES)
        nothing = (0.0, 0.0, 0.0)
        self.assertEqual(places["h901"], ("belt", "weapon_stow_anchor", nothing, nothing, 1.0, True))
        self.assertEqual(places["h902"], ("back", "weapon_stow_anchor", (0.1, 0.2, 0.3), (1.0, 2.0, 3.0), 0.75, True))  # that of the Super
        self.assertEqual(places["h903"], (*places["h902"][:5], False))  # it would not follow an idle of its own
        table = {"opnames": {hex(n): name for name, n in opcode.opmap.items()},
                 "caches": {hex(n): count for n, count in enumerate(opcode._inline_cache_entries) if count}}
        calls, seen = [], {}
        actor = type("Actor", (), {"_RefreshRelicsEffect": lambda self, *more: calls.append(more)})
        scene = type("Scene", (), {"_AttachRelic": lambda self, *more: calls.append(more)})
        modules = {name: types.ModuleType(name) for name in ("NewGUI", "NewGUI.GUICommon", "NewGUI.GUIView", "NewGUI.GUIView.TeamUI", "MType")}
        modules["NewGUI.GUICommon"].ViceWorldRole = types.SimpleNamespace(RoleActor=actor)
        modules["NewGUI.GUIView.TeamUI"].TeamViceWorld = types.SimpleNamespace(TeamViceWorld=scene)
        modules["MType"].Vector3 = lambda *values: values
        tach = types.SimpleNamespace(Hardpoint="hand", Basepoint="handle", ScaleMode=0, Transform=types.SimpleNamespace())
        thing = types.SimpleNamespace(instance=types.SimpleNamespace(Tach=tach), SetVisible=seen.__setitem__)

        def shown(role):
            page.roleID, tach.Hardpoint, tach.Basepoint = role, "hand", "handle"  # which the client says each time
            page._RefreshRelicsEffect(0, thing, 5)
            self.assertEqual(calls.pop(), (0, thing, 5))
            at = tach.Transform
            return (tach.Hardpoint, tach.Basepoint, at.translation, (at.roll, at.pitch, at.yaw), at.scale[0], seen["worn"]), tach.ScaleMode
        with mock.patch.object(hotfix, "opnames", lambda: table), mock.patch.dict(sys.modules, modules):
            for body in hotfix.relics_on_back(table, places):
                exec(marshal.loads(body), {"__builtins__": __builtins__})
            page = actor()
            page.roleID = "h103"
            page._RefreshRelicsEffect(0, thing, 5)
            self.assertEqual((calls.pop(), vars(tach.Transform), seen, tach.ScaleMode), ((0, thing, 5), {}, {}, 0))  # nothing of the game's own is touched
            for who in ("h902", "h901", "h903"):
                self.assertEqual(shown(who), (places[who], 1))
            self.assertEqual(shown("h103"), (("hand", "handle", nothing, nothing, 1.0, True), 0))
            self.assertEqual(shown("h902"), (places["h902"], 1))
            # The page of the fireteam: whose it is says the member, an idle of his own does not play there, and Osiris has his on his body
            team = scene()
            team.actors = {"me": types.SimpleNamespace(roleID="h103"), "you": types.SimpleNamespace(roleID="h903"),
                           "he": types.SimpleNamespace(roleID=osiris.ROLE)}
            for who, seeing in (("you", True), ("he", False), ("me", True)):
                tach.Hardpoint = "hand"
                team._AttachRelic(thing, who)
                self.assertEqual((calls.pop(), seen["worn"]), ((thing, who), seeing))
                self.assertEqual(tach.Hardpoint == "hand", who == "me")
            # and nobody but Tan-2 has the glow of her sword there, also if the actor was somebody else before
            exec(marshal.loads(hotfix.no_sword_glow(table, ("h903", osiris.ROLE))), {"__builtins__": __builtins__})
            for one in team.actors.values():
                one.disableEffectPlayKeys = set()
                one.SetEnableEffectPlay = lambda key, on, keys=one.disableEffectPlayKeys: (keys.remove if on else keys.add)(key)
            for who, role, off in (("you", "h903", True), ("he", osiris.ROLE, True), ("me", "h103", False), ("you", "h103", False), ("me", "h903", True)):
                team.actors[who].roleID = role
                team._AttachRelic(thing, who)
                self.assertEqual((calls.pop(), bool(team.actors[who].disableEffectPlayKeys)), ((thing, who), off))

    @unittest.skipUnless(sys.version_info[:2] == (3, 11), "the client's Python is 3.11")
    def test_client(self):
        """What the client gets, run by a Python of the same version with stand-ins for the client's modules."""
        self.characters(GOOD, {**GOOD, "id": "h902"})
        patch = mock.patch.object(roster_pictures, "FREE", FREE)
        patch.start()
        self.addCleanup(patch.stop)
        self.pictured("h901", head="free_a")
        table = {"opnames": {hex(n): name for name, n in opcode.opmap.items()},
                 "caches": {hex(n): count for n, count in enumerate(opcode._inline_cache_entries) if count}}
        kept, calls, module = {}, [], {}

        def made(name, **more):
            module[name] = types.ModuleType(name)
            vars(module[name]).update(more)
            return module[name]

        def owner(**methods):
            return type("Owner", (), methods)
        quiet = types.SimpleNamespace(BeforeHotfixData=lambda: None, AfterHotfixData=lambda: None)
        numbers = {"RoleFragmentData": int, "ReliquaryData": int, "ItemData": int}
        data = {name: types.SimpleNamespace(Data={numbers.get(name, str)(key): row for key, row in TABLES[name].items()}, roleToFragment={})
                for name in ("RoleData", "RoleFragmentData", "ReliquaryData", "ItemData")}
        data["RoleReliquaryCfgData"] = types.SimpleNamespace(Data={104: {"id": 104}})
        before = {name: {**one.Data} for name, one in data.items()}
        page = owner(_ChangeTopRole=lambda self: calls.append("page"))
        main = owner(OnUIHide=lambda self: calls.append("hide"))
        result = owner(_CreateRelics=lambda self, *args: calls.append(("relics", args[2])), Destroy=lambda self: calls.append("over"))
        movie = owner(PlayMVPMontagePersonal=lambda self, who, dress, ready=None: calls.append(("film", who)),
                      _OnEnterMovie=lambda self, name: None, _OnLeaveMovie=lambda self, name: None)
        scene = owner(CreateTeamViceWorld=lambda self, *args: calls.append(args), SetVisible=lambda self, on: calls.append(on),
                      Destroy=lambda self: calls.append("gone"), _AttachRelic=lambda self, *args: None)
        known = {}
        util = types.SimpleNamespace(CONSTELLATION_ITEM_ID_TO_ROLE_ID=known, GetNewRoleTextureXS=lambda who: data["RoleData"].Data[who]["newRoleIcon"] + "_xs")
        made("Data", **data)
        made("Public")
        items = types.SimpleNamespace(**{name: lambda item: f"item_{item}" for name in (
            "GetItemIconNoSuffix", "GetItemIcon_S", "GetItemIcon_XS", "GetItemIcon_L", "GetItemIcon_XL")})
        made("Public.Utils", CommonUtil=quiet, ItemUtil=items)
        made("Universal")
        made("Universal.UPublic", CAReleaseUtils=types.SimpleNamespace(AfterHotfix=lambda table: None))
        for name in ("NewGUI", "NewGUI.GUIView", "Component"):
            made(name)
        made("NewGUI.GUIView.CharacterUI", CharacterUtil=util,
             CharacterUIManager=types.SimpleNamespace(CharacterUIManager=page), CharacterMainUI=types.SimpleNamespace(CharacterMainUI=main))
        made("NewGUI.GUIView.ResultUI", ResultViceWorldController=types.SimpleNamespace(ResultViceWorldController=result))
        made("NewGUI.GUIView.TeamUI", TeamViceWorld=types.SimpleNamespace(TeamViceWorld=scene))
        story = types.SimpleNamespace(GetRoleSignImg=lambda who: "sign_" + who)
        made("NewGUI.GUIView.CharacterStoryUI", CharacterStoryTools=story)
        made("Component.PlayerAvatarComponent", MovieComponent=types.SimpleNamespace(MovieComponent=movie))
        kept["marker"] = os.path.join(self.folder("sdcard"), "marker")

        def marker():
            with open(kept["marker"], encoding="utf-8") as file:
                return file.read()
        with mock.patch.object(hotfix, "opnames", lambda: table), mock.patch.object(hotfix, "MARKER", kept["marker"]), mock.patch.dict(sys.modules, module):
            for body in hotfix.rows(roster.for_client(gate.TABLES)):
                exec(marshal.loads(body), {"__builtins__": __builtins__})
            self.assertEqual(data["RoleData"].Data["h901"], json.loads(json.dumps(gate.game_table("RoleData")["h901"])))
            self.assertEqual(data["ReliquaryData"].Data[902]["superAbility"], "13")
            self.assertEqual(data["RoleFragmentData"].roleToFragment, {"h901": 4320901, "h902": 4320902})
            for name, rows in before.items():
                self.assertEqual({key: data[name].Data[key] for key in rows}, rows)
            self.assertEqual(known[4310902], "h902")
            self.assertEqual([util.GetNewRoleTextureXS(who) for who in ("h901", "h902", "h104")], ["free_a", "head_h102_xs", "head_h104_xs"])
            self.assertEqual([items.GetItemIcon_S(item) for item in (4300901, 4310901, 4320901, 4310902)], ["free_a"] * 3 + ["item_4310902"])
            self.assertEqual([story.GetRoleSignImg(who) for who in ("h901", "h902", "h104")], [hotfix.NOBODY, hotfix.NOBODY, "sign_h104"])
            for who, says in (("h901", "h901"), ("h104", ""), ("h902", "h902")):
                page.roleID = who
                page()._ChangeTopRole()
                self.assertEqual(marker(), says)
            main().OnUIHide()
            self.assertEqual(marker(), "")
            result()._CreateRelics("avatar", None, "h902")
            self.assertEqual((marker(), calls[-1]), ("film", ("relics", "h902")))
            result().Destroy()
            result()._CreateRelics("avatar", None, "h104")
            self.assertEqual((marker(), calls[-1]), ("", ("relics", "h104")))
            movie().PlayMVPMontagePersonal("h901", 0)
            self.assertEqual((marker(), calls[-1]), ("film", ("film", "h104")))
            movie().PlayMVPMontagePersonal("h103", 0)
            self.assertEqual((marker(), calls[-1]), ("", ("film", "h103")))
            for act, says, call in ((lambda: scene().CreateTeamViceWorld("widget", "finished"), "film", ("widget", "finished", None)),
                                    (lambda: scene().SetVisible(False), "", False), (lambda: scene().SetVisible(True), "film", True),
                                    (lambda: scene().Destroy(), "", "gone")):
                act()
                self.assertEqual((marker(), calls[-1]), (says, call))
            page()._ChangeTopRole()
            scene().SetVisible(False)
            self.assertEqual(marker(), "h902")  # the character screen has opened over it: that stays
        self.assertTrue(os.path.isfile(kept["marker"]))
        self.assertEqual(osiris.on(), False)


if __name__ == "__main__":
    unittest.main()
