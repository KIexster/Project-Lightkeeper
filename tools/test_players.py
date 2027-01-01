"""Players from other computers (server/players.py) without the game and without a network: python -I tools/test_players.py [folder with the tables].
All names, passwords and codes in here are made up."""
import ast
import asyncio
import base64
import inspect
import json
import os
import struct
import sys
import textwrap
import time
import types
import unittest
from unittest import mock

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
from simfight import clock, gate, session  # noqa: E402

import passkey  # noqa: E402
import players  # noqa: E402
import social  # noqa: E402

A, B, C, PASS, OTHER = ("%064x" % n for n in (10, 11, 12, 20, 21))


def hello(key=A, **more):
    return {"version": 1, "key": key, **more}


def admit(*args):
    return asyncio.run(players.admit(*args))


def sign_up(name="Ana", key=A, address="1", secret=PASS, code=None):
    return admit(hello(key, invite=code or players.new_invite(), account={"do": "sign up", "name": name, "pass": secret}), address)


def log_in(name="Ana", key=B, address="1", secret=PASS):
    return admit(hello(key, account={"do": "log in", "name": name, "pass": secret}), address)


class Case(unittest.TestCase):
    def setUp(self):
        gate.DB.data = {"avatars": {"1": {"roleid": "1", "name": "Host"}}}
        players.here.clear()
        players.failed.clear()
        social.sessions.clear()
        self.dropped = []
        self.door = types.SimpleNamespace(drop=lambda who, text: self.dropped.append((who, text)))
        patch = mock.patch.dict(sys.modules, door=self.door)
        patch.start()
        self.addCleanup(patch.stop)

    def refused(self, why, ask, *args, **more):
        with self.assertRaises(players.Refused) as caught:
            ask(*args, **more)
        self.assertEqual(caught.exception.why, why)
        return str(caught.exception)

    def playing(self, guest):
        """A session that has just come in, and what it calls."""
        one = session()
        del one.avatar
        one.proto.sessions, one.guest, one.avatar_id, one.entity_id = {}, guest, None, b"account"
        one.calls = []
        one.entity_call = lambda name, *args, eid=None: one.calls.append((name, *args))
        one.avatar_login = lambda roleid, there=None: one.calls.append(("in", roleid))
        return one


class Accounts(Case):
    def test_sign_up_then_only_the_key(self):
        one = sign_up()
        self.assertEqual((one.name, len(one.welcome["recovery"])), ("Ana", 16))
        players.gone(one)
        again = admit(hello())
        self.assertEqual((again.id, again.welcome), (one.id, {}))

    def test_cross_save(self):
        """The same account from another computer, which is then known too."""
        one = sign_up()
        other = log_in()
        self.assertEqual(other.id, one.id)
        self.assertEqual(self.dropped, [(one, "You are connected from somewhere else now.")])
        self.assertIs(players.here[one.id], other)
        players.gone(one)  # late: it must not throw out the new one
        self.assertIs(players.here[one.id], other)
        self.assertEqual(admit(hello(B)).id, one.id)

    def test_nothing_secret_is_kept(self):
        one = sign_up()
        saved = json.dumps(gate.DB.data)
        for secret in A, PASS, one.welcome["recovery"]:
            self.assertNotIn(secret, saved)
        sign_up("Ben", B)
        self.assertEqual(len({who["pass"] for who in players.known().values()}), 2)  # the same password, but a salt for each

    def test_unknown(self):
        self.refused("login", admit, hello())
        self.refused("version", admit, {"version": 2, "key": A})
        for bad in None, [], "x", 5, {}, {"version": 1}, hello("x"), hello(5), hello(A + "\n"), hello(A.replace("a", "A")):
            self.refused("version", admit, bad)
        for name in "ab", "a" * 17, "Аna", "a b", "", None, 5, "-ab", "ana\n":
            self.refused("name", sign_up, name)
        for bad in {}, 5, [], {"do": "x", "name": "Ana"}, {"do": "log in", "name": "Ana"}, {"do": "log in", "name": "Ana", "pass": 5}:
            with self.assertRaises(players.Refused):
                admit(hello(account=bad))

    def test_names(self):
        sign_up()
        self.refused("taken", sign_up, "ANA", B)

    def test_the_same_answer_for_a_wrong_name(self):
        sign_up()
        self.assertEqual(self.refused("wrong", log_in, secret=OTHER), self.refused("wrong", log_in, "Nobody"))

    def test_guessing(self):
        one = sign_up()
        for _ in range(5):
            self.refused("wrong", log_in, secret=OTHER, address="6")
        self.refused("wait", log_in, address="6")          # even with the right one
        self.assertEqual(log_in(address="7").id, one.id)   # but nobody can lock him out
        self.assertEqual(admit(hello(), "6").id, one.id)
        clock[0] += players.PAUSE + 1
        self.assertEqual(log_in(address="6").id, one.id)

    def test_guessing_many_names(self):
        for n in range(20):
            self.refused("wrong", log_in, f"name{n}", address="6")
        self.refused("wait", log_in, "another", address="6")

    def test_guessing_invites(self):
        for _ in range(20):
            self.refused("invite", sign_up, code="A" * 16)
        self.refused("wait", sign_up)

    def test_another_password(self):
        one = sign_up()
        log_in()
        changed = admit(hello(C, account={"do": "change", "name": "ana", "pass": PASS, "new": OTHER}))
        self.assertEqual(changed.id, one.id)
        self.refused("login", admit, hello(A))
        self.refused("login", admit, hello(B))
        self.refused("wrong", log_in)
        self.assertEqual(log_in(secret=OTHER).id, one.id)

    def test_forgotten(self):
        one = sign_up()
        code = one.welcome["recovery"]
        self.refused("wrong", admit, hello(B, account={"do": "recover", "name": "Ana", "code": "A" * 16, "new": OTHER}))
        back = admit(hello(B, account={"do": "recover", "name": "Ana", "code": " ".join(code.lower()), "new": OTHER}))
        self.assertEqual(back.id, one.id)
        self.refused("wrong", admit, hello(B, account={"do": "recover", "name": "Ana", "code": code, "new": OTHER}))  # it counts once

    def test_logged_out_everywhere(self):
        players.log_out(sign_up())
        self.refused("login", admit, hello())
        self.assertFalse(players.here)

    def test_a_computer_belongs_to_the_last_one(self):
        sign_up()
        ben = sign_up("Ben", A)
        self.assertEqual(admit(hello()).id, ben.id)

    def test_full(self):
        one = sign_up()
        with mock.patch.object(players, "MOST", 1):
            self.refused("full", sign_up, "Ben", B)
            self.assertEqual(admit(hello()).id, one.id)  # he has a place already

    def test_full_but_known_from_then_on(self):
        """So that who waits in the line (door.py) needs only his key, and has his recovery code."""
        one = sign_up()
        with mock.patch.object(players, "MOST", 1):
            with self.assertRaises(players.Refused) as caught:
                sign_up("Ben", B)
            self.assertEqual((len(caught.exception.welcome["recovery"]), players.known()[caught.exception.who]["name"]), (16, "Ben"))
            self.refused("full", admit, hello(B))
            players.gone(one)
            self.assertEqual(admit(hello(B), "", 0).id, caught.exception.who)

    def test_not_past_the_line(self):
        ben = sign_up("Ben", B)
        players.gone(ben)
        with mock.patch.object(players, "MOST", 2):
            self.refused("full", admit, hello(B), "", 2)
            self.assertEqual(admit(hello(B), "", 1).id, ben.id)
            players.gone(ben)
            players.known()[ben.id]["role"] = "moderator"
            self.assertEqual(admit(hello(B), "", 9).id, ben.id)

    def test_characters_that_are_too_big(self):
        one = sign_up()
        gate.DB.data["avatars"].update({"5": {"roleid": "5", "owner": one.id, "x": "y" * 600}, "6": {"roleid": "6", "x": "y" * 9000}})
        with mock.patch.object(players, "HEAVY", 1000):
            one.weighed = -players.WEIGHED * 10 ** 9
            players.weigh(one)
            self.assertEqual(self.dropped, [])
            gate.DB.data["avatars"]["7"] = {"roleid": "7", "owner": one.id, "x": "y" * 600}  # together too much
            players.weigh(one)  # only now and then
            self.assertEqual(self.dropped, [])
            one.weighed -= 10 ** 9
            players.weigh(one)
            self.assertEqual(self.dropped, [(one, players.TOO_BIG)])
            self.refused("heavy", admit, hello())
        self.assertEqual(len(gate.DB.data["avatars"]), 4)  # nothing is taken away


class Invites(Case):
    def test_for_one(self):
        code = players.new_invite()
        sign_up(code=code)
        self.refused("invite", sign_up, "Ben", B, code=code)

    def test_a_taken_name_does_not_use_it_up(self):
        sign_up()
        code = players.new_invite()
        self.refused("taken", sign_up, "ana", B, code=code)
        sign_up("Ben", B, code=code)

    def test_a_week(self):
        code, many = players.new_invite(), players.new_invite(True)
        for about in players.invites().values():
            about["made"] -= players.LASTS + 1
        self.refused("invite", sign_up, code=code)
        sign_up(code=many)

    def test_a_ban_ends_it(self):
        code = players.new_invite(True)
        sign_up(code=code)
        sign_up("Ben", B, code=code)
        players.command({"do": "ban", "who": "ben"}, players.HOST)
        self.refused("invite", sign_up, "Carl", C, code=code)
        self.refused("banned", admit, hello(B))
        self.refused("banned", log_in, "Ben", C)

    def test_everybody(self):
        self.refused("invite", sign_up, code="no")
        players.command({"do": "everybody", "on": True}, players.HOST)
        sign_up(code="no")


class Moderators(Case):
    def setUp(self):
        super().setUp()
        self.ana, self.ben, self.carl = sign_up(), sign_up("Ben", B), sign_up("Carl", C)

    def role(self, who, role):
        self.assertEqual(players.command({"do": "role", "who": who, "role": role}, players.HOST), {"done": True})

    def test_nobody_and_players(self):
        for do in sorted(players.HOSTS) + ["x", None, 5]:
            for by in None, self.ana, "host", 0, types.SimpleNamespace(id=None), types.SimpleNamespace(id=self.ana.id):
                self.assertIn("error", players.command({"do": do, "who": "Ben", "role": "admin"}, by))
        self.assertNotIn("role", players.known()[self.ben.id])

    def test_what_each_may(self):
        self.role("Ana", "moderator")
        for do in players.HOSTS - players.MODERATORS:
            self.assertIn("error", players.command({"do": do, "who": "Ben", "role": "admin"}, self.ana))
        self.role("Ana", "admin")
        for do in players.HOSTS - players.ADMINS:
            self.assertIn("error", players.command({"do": do, "who": "Ben", "role": "admin"}, self.ana))

    def test_not_the_same_or_above(self):
        self.role("Ana", "admin")
        self.role("Ben", "admin")
        self.role("Carl", "moderator")
        for do in "kick", "ban", "mute", "reset", "unban", "unmute":
            self.assertIn("error", players.command({"do": do, "who": "Ben"}, self.ana), do)
            self.assertIn("error", players.command({"do": do, "who": "Ana"}, self.ana), do)
            self.assertIn("error", players.command({"do": do, "who": "Ana", "hours": 1}, self.carl), do)
        self.assertEqual(self.dropped, [])

    def test_a_role_ends_at_once(self):
        self.role("Ana", "admin")
        self.assertIn("players", players.command({"do": "list"}, self.ana))
        self.role("Ana", "player")
        self.assertIn("error", players.command({"do": "list"}, self.ana))
        self.role("Ana", "admin")
        players.command({"do": "ban", "who": "Ana"}, players.HOST)
        self.assertIn("error", players.command({"do": "list"}, self.ana))  # the connection that he had

    def test_a_connection_that_was_replaced(self):
        self.role("Ana", "admin")
        log_in(key=C, address="2")
        self.assertIn("error", players.command({"do": "list"}, self.ana))

    def test_a_ban(self):
        players.command({"do": "ban", "who": "Ben", "why": "cheats\n\x1b[31m", "hours": 2}, players.HOST)
        self.assertEqual(self.dropped[0][0], self.ben)
        self.assertRegex(self.dropped[0][1], r"until .* UTC\. Reason: cheats \[31m$")
        self.assertIn("cheats", self.refused("banned", admit, hello(B)))
        players.known()[self.ben.id]["banned"] = 1  # two hours later
        self.assertEqual(admit(hello(B)).id, self.ben.id)

    def test_a_moderator_bans_for_a_day(self):
        self.role("Ana", "moderator")
        for hours in None, 25, 0, -1, True, float("nan"), float("inf"), "5":
            self.assertIn("error", players.command({"do": "ban", "who": "Ben", "hours": hours}, self.ana), hours)
        self.assertEqual(players.command({"do": "ban", "who": "Ben", "hours": 24}, self.ana), {"done": True})
        players.command({"do": "ban", "who": "Ben"}, players.HOST)
        self.assertIn("error", players.command({"do": "ban", "who": "Ben", "hours": 1}, self.ana))  # that would make it shorter
        self.assertEqual(players.known()[self.ben.id]["banned"], -1)

    def test_a_reset(self):
        self.role("Ana", "admin")
        code = players.command({"do": "reset", "who": "Ben"}, self.ana)["recovery"]
        self.refused("login", admit, hello(B))
        self.assertEqual([who for who, _ in self.dropped], [self.ben])
        back = admit(hello(B, account={"do": "recover", "name": "Ben", "code": code, "new": OTHER}))
        self.assertIn("Ana has reset your login", back.welcome["news"][0])
        players.gone(back)
        self.assertEqual(admit(hello(B)).welcome, {})  # told once

    def test_what_was_done(self):
        self.role("Ana", "moderator")
        players.command({"do": "kick", "who": "Ben", "why": "rude"}, self.ana)
        acts = players.command({"do": "acts"}, players.HOST)["acts"]
        self.assertEqual([(one["by"], one["do"], one["who"], one["why"]) for one in acts], [("host", "role", "Ana", "moderator"), ("Ana", "kick", "Ben", "rude")])
        self.assertIn("error", players.command({"do": "acts"}, self.ana))

    def test_the_list_has_no_secrets(self):
        self.role("Ana", "moderator")
        rows = players.command({"do": "list"}, self.ana)["players"]
        self.assertFalse({"pass", "salt", "keys", "recovery", "invite"} & {key for row in rows for key in row})

    def test_a_report(self):
        gate.DB.data["avatars"].update({"5": {"roleid": "5", "name": "Bee", "owner": self.ben.id}})
        who = types.SimpleNamespace(avatar={"roleid": "1", "name": "Host"})
        self.assertFalse(players.report(who, "1", "me", []))
        self.assertFalse(players.report(who, "77", "nobody", []))
        self.assertEqual([players.report(who, "5", "rude", ["x"] * 30) for _ in range(6)], [True] * 5 + [False])
        one = players.command({"do": "reports", "all": True}, players.HOST)["reports"][0]
        self.assertEqual((one["account"], one["who"], len(one["lines"])), ("Ben", "Bee", 10))

    def test_from_the_chat(self):
        self.role("Carl", "moderator")
        gate.DB.data["avatars"].update({"5": {"roleid": "5", "name": "Bee Two", "owner": self.ben.id}, "6": {"roleid": "6", "name": "Ben", "owner": self.ana.id}})
        ben, say = players.known()[self.ben.id], lambda line, by=self.carl: players.spoken(line, by)
        for line in "hello", "/duel", "/hi", "kick Ben", "/kicks Ben", "":
            self.assertIsNone(say(line))
        self.assertEqual(say("/mute bee two 30m too loud"), "mute: @Ben, 30 min. Reason: too loud")
        self.assertAlmostEqual(ben["muted"] - time.time(), 1800, delta=5)
        self.assertEqual((ben["muted why"], say("/unmute Bee Two")), ("too loud", "unmute: @Ben"))
        self.assertNotIn("muted", ben)
        self.assertEqual(say("/mute @ben"), "mute: @Ben, 1 h")
        self.assertIn("@Ana, @Ben", say("/ban Ben 2h rude"))  # Ana has called her character like Ben: nobody is banned
        self.assertFalse(players.banned(ben) or players.banned(players.known()[self.ana.id]))
        self.assertIn("24 hours", say("/ban @Ben 3d"))
        self.assertIn("24 hours", say("/ban @Ben forever"))
        self.assertIn("/kick NAME", say("/ban"))
        self.assertIn("/kick NAME", say("/mute @Ben 0m"))
        self.assertIn("Nobody", say("/kick Dora"))
        self.assertIn("Nobody", say("/kick Be"))
        self.assertEqual(self.dropped, [])
        self.assertEqual(say("/kick  @Ben   be nice"), "kick: @Ben. Reason: be nice")
        self.assertEqual([who for who, _ in self.dropped], [self.ben])
        self.assertEqual(say("/ban @Ben 2h rude"), "ban: @Ben, 2 h. Reason: rude")
        self.assertTrue(players.banned(ben))
        self.assertIn("may not", say("/unban @Ben"))
        self.assertEqual(say("/ban @Ben forever", players.HOST), "ban: @Ben, forever")
        self.assertEqual(ben["banned"], -1)

    def test_from_the_chat_not_for_everybody(self):
        for by in self.ana, None:
            for line in "/kick Ben", "/kick Nobody", "/reports", "/ban", "/mute @Ben 1h x":  # the same whether there is such a name
                self.assertEqual(players.spoken(line, by), "You may not do that.")
        self.assertEqual(self.dropped, [])
        self.assertEqual(players.spoken("/reports", players.HOST), "No reports.")

    def test_the_reports_get_through(self):
        """All that there can be, in letters that JSON writes with six characters each, for somebody on another computer."""
        gate.DB.data["reports"] = [{"time": n, "by": "Ж" * 16, "by id": "1", "who": "Ж" * 16, "account": "Ben", "why": "Ж" * 200, "lines": ["Ж" * 500] * 9 + [f"last {n}"]}
                                   for n in range(players.REPORTS)]
        players.known()[self.ben.id]["role"] = "moderator"
        short = players.command({"do": "reports", "all": True}, self.ben)  # "all" is only for the host
        self.assertLess(len(json.dumps(short)), 128 << 10)
        self.assertEqual([one["time"] for one in short["reports"]], [*range(180, 200)])
        self.assertEqual((len(short["reports"][-1]["lines"]), short["reports"][-1]["lines"][-1]), (3, "last 199"))
        self.assertEqual(len(players.command({"do": "reports", "all": True}, players.HOST)["reports"]), 200)
        self.assertEqual(len(gate.DB.data["reports"][0]["lines"]), 10)  # the save keeps everything

    def test_mute(self):
        gate.DB.data["avatars"].update({"5": {"roleid": "5", "name": "Bee", "owner": self.ben.id}})
        self.assertIsNone(players.muted("5"))
        players.command({"do": "mute", "who": "Ben", "hours": 1, "why": "loud"}, players.HOST)
        self.assertIn("loud", players.muted("5"))
        self.assertIsNone(players.muted("1"))
        players.command({"do": "unmute", "who": "Ben"}, players.HOST)
        self.assertIsNone(players.muted("5"))


class Characters(Case):
    def setUp(self):
        super().setUp()
        self.ana, self.ben = sign_up(), sign_up("Ben", B)
        gate.DB.data["avatars"].update({"5": {"roleid": "5", "name": "Aya", "owner": self.ana.id, "hunt": {"x": 1}}, "6": {"roleid": "6", "name": "Bee", "owner": self.ben.id}})

    def test_each_sees_his_own(self):
        for guest, mine in (self.ana, ["5"]), (self.ben, ["6"]), (players.HOST, ["1"]):
            self.assertEqual([*self.playing(guest).free_characters()], mine)

    def test_only_with_his_own(self):
        for guest, mine in (self.ana, 5), (self.ben, 6), (players.HOST, 1):
            for uid in 1, 5, 6:
                one = self.playing(guest)
                one.cs_ReqAvatarLogin(b"", uid)
                self.assertEqual(("in", uid) in one.calls, uid == mine, (guest.name, uid))

    def test_somebody_new(self):
        carl = sign_up("Carl", C)
        gate.DB.offer_character(carl.id)
        (roleid, one), = gate.DB.of(carl.id).items()
        self.assertEqual((one["owner"], [*gate.DB.of(None)]), (carl.id, ["1"]))
        one["login_step"] = gate.LOGIN_STEP_M2DONE
        me = self.playing(carl)
        me.cs_ReqCreateAvatar(b"", "a803", "Cee", {"uid": int(roleid), "faceId": "fh02", "bodyType": 1, "items": {"1": 10 ** 9}, "owner": self.ana.id, "roleid": "5"})
        self.assertEqual(me.calls, [("OnCreateAvatarResult", 0, int(roleid)), ("in", int(roleid))])
        made = gate.DB.of(carl.id)[roleid]
        self.assertEqual((made["name"], made["faceId"], "items" in made, made["owner"]), ("Cee", "fh02", False, carl.id))

    def test_not_over_somebody_elses(self):
        gate.DB.data["avatars"]["6"]["login_step"] = gate.LOGIN_STEP_M2DONE
        one = self.playing(self.ana)
        one.cs_ReqCreateAvatar(b"", "a803", "Mine", {"uid": 6})
        self.assertEqual(gate.DB.avatars()["6"]["name"], "Bee")

    def test_not_too_many_and_no_nonsense(self):
        one = self.playing(self.ana)
        for prefab, param in ("../x", {}), (5, {}), ("a803", {"bodyType": 99}), ("a803", {"faceCreateData": {"a": float("nan")}}), ("a803", {"faceId": "x" * 999}):
            one.cs_ReqCreateAvatar(b"", prefab, "N", param)
        self.assertEqual({call[:2] for call in one.calls}, {("OnCreateAvatarResult", 1)})
        for _ in range(9):
            one.cs_ReqCreateAvatar(b"", "a803", "N", {})
        self.assertEqual(len(gate.DB.of(self.ana.id)), players.CHARACTERS)

    def called(self, one, name, *args):
        one.game_message(self.call(name, gate.mpack.pack(list(args))))

    def call(self, name, packed):
        body = gate.pb_field(1, b"x") + gate.pb_field(3, gate.pb_field(1, name.encode())) + gate.pb_field(11, packed)
        return struct.pack("<IH", 2 + len(body), gate.GAME_SERVICE.index("entity_method")) + body

    def test_nobody_may_do_nothing(self):
        one = self.playing(None)
        self.called(one, "LoginSAuth", "", "", "", {}, True)
        self.called(one, "ReqAvatarLogin", 1)
        self.assertEqual(one.calls, [])
        with self.assertRaises(AttributeError):  # and what goes on all the same finds no owner
            one.login_reply()

    def test_nothing_before_he_has_a_character(self):
        one = self.playing(self.ana)
        done = []
        one.cs_Item__UseItem = lambda *args: done.append(args)
        self.called(one, "Item.UseItem", 1, 1)
        self.assertEqual(done, [])
        one.avatar_id = b"P" * 16
        self.called(one, "Item.UseItem", 1, float("nan"))
        self.assertEqual(done, [])
        self.called(one, "Item.UseItem", 1, 1)
        self.assertEqual(done, [(b"x", 1, 1)])

    def test_too_much_at_once(self):
        one = self.playing(self.ana)
        for _ in range(players.CALLS + 1):
            self.called(one, "AccountName.Nothing")
        self.assertEqual([who for who, _ in self.dropped], [self.ana])

    def test_many_in_one_packet(self):
        """Counted before they are read, whatever they are: a packet of some KB can hold thousands, and each one may cost an answer."""
        ping = struct.pack("<IH", 4, gate.GAME_SERVICE.index("ping")) + b"\x18\x01"
        for one_of_them, most in (ping, players.CALLS), (self.call("AccountName.Nothing", b"\xda\x7f\xff" + b"x" * 0x7fff), players.CALLS * players.WEIGHT // 0x7fff):
            one, done = self.playing(self.ana), []
            self.ana.sent = 0
            self.dropped.clear()
            one.on_game_ping = one.on_game_entity_method = done.append
            for _ in range(30):
                many = one_of_them * (60_000 // len(one_of_them))
                one.message(struct.pack("<IH", 2 + len(many), gate.TO_GAME) + many)
            self.assertLessEqual(len(done), most)
            self.assertGreater(len(done), most * 0.9)
            self.assertEqual(len(self.dropped), 1)
            self.assertTrue(one.over)

    def test_what_takes_long(self):
        """Few calls, but each of them keeps the server busy for half a second."""
        one, done = self.playing(self.ana), []
        clock = iter(range(1000))
        one.cs_LoginSAuth = lambda *args: done.append(args)
        with mock.patch.object(gate.time, "thread_time", lambda: next(clock) * 0.5):
            for _ in range(20):
                self.called(one, "LoginSAuth")
        self.assertEqual(len(done), 1 + int(players.WORK / 0.5) + 1)  # the first time he comes in does not count
        self.assertEqual([who for who, _ in self.dropped], [self.ana])
        self.assertTrue(one.over)

    def test_he_may_not_come_back_at_once(self):
        now = gate.time.monotonic()
        with mock.patch.dict(players.paused, clear=True), mock.patch.object(players.time, "monotonic", lambda: now):
            for minutes in (*players.PAUSES, players.PAUSES[-1]):
                one = log_in()
                for _ in range(3):  # his other connections find out a moment later
                    players.too_much(one, "x")
                now += minutes * 60 - 1
                with self.assertRaises(players.Refused) as refused:
                    log_in()
                self.assertEqual(refused.exception.why, "wait")
                now += 2
            now += players.FORGOTTEN
            players.too_much(log_in(), "x")
            now += players.PAUSES[0] * 60 + 1
            log_in()

    def test_who_never_says_that_it_has_come(self):
        one = self.playing(self.ana)
        one.send_raw = lambda payload: None
        for quiet, out in (0, [self.ana]), (60, []):  # after a break only the old session ends
            self.dropped.clear()
            one.over = one.unheard = False
            one.last_seen = gate.time.monotonic() - quiet
            for _ in range(players.UNREAD + 1000):
                gate.GateSession.send_piece(one, b"x")
            self.assertTrue(one.over)
            self.assertEqual(one.snd_buf, {})
            self.assertEqual([who for who, _ in self.dropped], out)

    def test_he_hears_something_when_there_are_enemies(self):
        """What the session keeps about them (prologue.py) has once had the same name as the mark that nothing more is sent"""
        one = self.playing(self.ana)
        one.send_raw = lambda payload: None
        one.monsters, one.full = {b"enemy": 1.0}, {b"enemy": 1.0}
        gate.GateSession.send_piece(one, b"x")
        self.assertEqual(len(one.snd_buf), 1)

    def test_one_bad_value_does_not_fill_the_log(self):
        """What he has in his hands is kept: a dict there once made every tick fail, with a whole traceback each time"""
        one = self.playing(self.ana)
        one.slot, one.addr = "kinetic", types.SimpleNamespace(guest=types.SimpleNamespace(who=self.ana))
        for odd in ({}, [], None, 5, "x" * 300, {"a": 1}):
            one.cs_Weapon__OnSetWeapon(None, odd)
            self.assertEqual(one.slot, "kinetic")
        lines = []
        one.log = lines.append
        for n in range(1000):
            try:
                {}.get([])
            except TypeError as e:
                one.failed("tick: ", e)
        try:
            one.nothing_like_it
        except AttributeError as e:
            one.failed("tick: ", e)
        self.assertEqual(["Traceback" in line for line in lines], [True, False, False, False, True])
        self.assertIn("1000 times", lines[3])
        for n in range(2 * gate.KINDS):  # he may write what he likes into the error
            try:
                raise ValueError(n)
            except ValueError as e:
                one.failed("", e)
        self.assertLessEqual(len(one.failures), gate.KINDS + 1)
        one.failures.clear()
        one.log = lambda line: False  # no line left for him: it is still to be written
        try:
            {}.get([])
        except TypeError as e:
            one.failed("", e)
        self.assertEqual(one.failures, {})
        again = gate.GateSession(one.proto, one.addr, b"other!")  # a new session of his begins no new count
        again.log = lines.append
        try:
            {}.get([])
        except TypeError as e:
            again.failed("", e)
        self.assertIs(again.failures, one.failures)

    def test_no_name_for_two_things(self):
        """A session is made of many classes: a value that is there without __init__ must not be one that another of them sets"""
        def sets(part):
            return {node.attr for node in ast.walk(ast.parse(textwrap.dedent(inspect.getsource(part)))) if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store)
                    and isinstance(node.value, ast.Name) and node.value.id == "self"}
        mine = {name for name, value in vars(gate.GateSession).items() if name[:2] != "__" and not callable(value) and not isinstance(value, (property, staticmethod, classmethod))}
        self.assertIn("unheard", mine)
        for part in gate.GateSession.__mro__[1:-1]:
            self.assertEqual(mine & sets(part), set(), part.__name__)

    def test_big_messages(self):
        for n, sent in enumerate((struct.pack("<IH", players.LONGEST + 1, 5), gate.zstd.compress(bytes(50 << 20)))):
            one = self.playing(self.ana)
            one.zd = gate.zstd.ZstdDecompressor() if n else None
            one.message(sent)
            self.assertTrue(one.over)
            self.assertLess(len(one.inbuf), 100)
        with self.assertRaises(ValueError):
            gate.pb_parse(b"\x08" + b"\xff" * 1000)

    def test_the_chat_in_his_name_only(self):
        sent = []
        wire = types.SimpleNamespace(write=sent.append)

        def ask(guest, aid):
            social.Connection(wire, guest).receive(social.MODULES["svc-user"], 1, {"header": {"rpcid": 1, "aid": aid}, "body": {}})
        ask(self.ana, "5")
        ask(players.HOST, "1")
        self.assertEqual(len(sent), 2)
        for guest, aid in (self.ana, "6"), (self.ana, "1"), (self.ana, "77"), (None, "1"), (None, "5"):
            with self.assertRaises(ConnectionError):
                ask(guest, aid)
        self.assertEqual(len(sent), 2)

    def test_a_character_goes_home(self):
        self.assertEqual(json.loads(players.home(self.ana, "5"))["name"], "Aya")
        self.assertFalse({"owner", "hunt"} & {*json.loads(players.home(self.ana, "5"))})
        self.assertIsNone(players.home(self.ana, "6"))
        self.assertIsNone(players.home(self.ana, "1"))


class Socket(types.SimpleNamespace):
    __hash__ = object.__hash__
    __eq__ = object.__eq__


class Shares(Case):
    """How much of the host's computer one guest can use"""
    def setUp(self):
        super().setUp()
        self.addCleanup(setattr, gate.GateUdp, "here", gate.GateUdp.here)
        self.addCleanup(setattr, gate, "LOGF", gate.LOGF)
        self.lines = []
        gate.LOGF = self.lines.append
        self.udp = gate.GateUdp()
        self.udp.transport = types.SimpleNamespace(sendto=lambda *one: None)
        self.guest = types.SimpleNamespace(who=sign_up())
        self.flow = Socket(guest=self.guest)

    def knock(self, n, addr=None):
        self.udp.datagram_received(struct.pack(">I", 1 << 24 | n) + b"\1\2" + bytes(30), addr or self.flow)

    def test_sessions(self):
        for n in range(3000):
            self.knock(n)
        self.assertEqual(len(self.udp.sessions), gate.PLACES)
        self.assertEqual(sum("new UDP session" in one for one in self.lines), gate.OPENS)  # each one takes the server a millisecond
        clock[0] += gate.OPENS_IN + 1
        for n in range(3000):
            self.knock(5000 + n, Socket(guest=self.guest))  # from other sockets: the same guest
        self.assertEqual(len(self.udp.sessions), gate.PLACES)

    def test_he_comes_back_after_a_break(self):
        for n in range(gate.PLACES + 5):
            clock[0] += gate.OPENS_IN / 5
            self.knock(n)
            self.assertIn((self.flow, struct.pack(">I", 1 << 24 | n) + b"\1\2"), self.udp.sessions)
        self.assertEqual(len(self.udp.sessions), gate.PLACES)

    def test_a_session_with_a_player_stays(self):
        self.knock(0)
        played = next(iter(self.udp.sessions.values()))
        played.avatar_id = b"P" * 16
        for n in range(1, 50):
            clock[0] += gate.OPENS_IN
            self.knock(n)
        self.assertIn(played, self.udp.sessions.values())
        for one in self.udp.sessions.values():
            one.avatar_id = b"P" * 16
        before = set(self.udp.sessions)
        clock[0] += gate.OPENS_IN
        self.knock(99)
        self.assertEqual(set(self.udp.sessions), before)

    def test_others_are_not_in_his_way(self):
        for n in range(100):
            self.knock(n)
        other = Socket(guest=types.SimpleNamespace(who=None))
        self.knock(1, other)
        for n in range(gate.PLACES + 5):
            self.knock(n, ("127.0.0.1", 5))  # the host's own games
        self.assertEqual(len(self.udp.sessions), gate.PLACES + 1 + gate.PLACES + 5)

    def test_all_guests_together(self):
        for n in range(gate.PLACES_OF_ALL // gate.PLACES):
            flow = Socket(guest=types.SimpleNamespace(who=None))
            for i in range(gate.PLACES):
                self.knock(i, flow)
        self.assertEqual(len(self.udp.sessions), gate.PLACES_OF_ALL)
        self.knock(1)  # somebody new still gets in, but only once
        self.knock(2)
        self.assertEqual(len(self.udp.sessions), gate.PLACES_OF_ALL + 1)
        self.knock(1, ("127.0.0.1", 5))
        self.assertEqual(len(self.udp.sessions), gate.PLACES_OF_ALL + 2)

    def test_silent_ones(self):
        self.knock(1)
        self.knock(2, ("127.0.0.1", 5))
        self.knock(3)
        new, own, played = self.udp.sessions.values()
        played.avatar_id = b"P" * 16
        self.assertEqual((new.patience, own.patience, played.patience), (20, 120, 120))

        async def look():
            ticker = asyncio.create_task(self.udp.ticker())
            await asyncio.sleep(0.25)
            ticker.cancel()
        played.enemies.tick = own.enemies.tick = lambda: None
        clock[0] += 21
        asyncio.run(look())
        self.assertNotIn(new, self.udp.sessions.values())
        self.assertIn(own, self.udp.sessions.values())
        self.assertIn(played, self.udp.sessions.values())

    def test_log(self):
        self.knock(0)
        one = next(iter(self.udp.sessions.values()))
        for _ in range(5000):
            one.log("x" * 100000)
        self.assertLessEqual(len(self.lines), gate.LINES + 5)
        self.assertLess(max(map(len, self.lines)), gate.LINE + 100)
        self.lines.clear()
        clock[0] += 1
        one.log("again")
        self.assertEqual(len(self.lines), 1)


class Passwords(unittest.TestCase):
    def test_make(self):
        with mock.patch.dict(passkey.COST, n=2):
            one = passkey.make("Ana", "correct horse", "f1")
            self.assertRegex(one, "^[0-9a-f]{64}$")
            self.assertEqual(one, passkey.make("ANA", "correct horse", "f1"))
            self.assertEqual(len({one, passkey.make("Ben", "correct horse", "f1"), passkey.make("Ana", "correct horse", "f2"), passkey.make("Ana", "Correct horse", "f1")}), 4)

    def test_too_easy(self):
        for bad in "short", "aaaaaaaaaaaa", "ana1234567":
            self.assertTrue(passkey.wrong("ana12345", bad), bad)
        self.assertIsNone(passkey.wrong("Ana", "correct horse"))


if __name__ == "__main__":
    del sys.argv[1:]
    unittest.main()
