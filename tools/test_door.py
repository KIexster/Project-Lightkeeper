"""The way between two computers (server/door.py, server/guest.py, server/tunnel.py), all of it on this one. python -I tools/test_door.py"""
import asyncio
import json
import os
import struct
import sys
import tempfile
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import door  # noqa: E402
import drserver  # noqa: E402
import gate  # noqa: E402
import guest  # noqa: E402
import players  # noqa: E402
import social  # noqa: E402
import tunnel  # noqa: E402
import voice  # noqa: E402

PREFIX = bytes([34, 86, 93, 193]) + struct.pack(">H", 4504)


class Invites(unittest.TestCase):
    def test_there_and_back(self):
        for address in ("192.168.1.20", "a-friend.example.org", "fd00::1"):
            text = tunnel.invite(address, 47123, "ABCD2345", bytes(range(16)))
            self.assertEqual(tunnel.read_invite(f"  {text}\n"), (address, 47123, "ABCD2345", bytes(range(16))))

    def test_never_to_the_official_servers(self):
        for address in ("g108na.gph.easebar.com", "EASEBAR.com.", "x.netease.com", "mpay.163.com"):
            with self.assertRaisesRegex(tunnel.Refused, "official"):
                tunnel.read_invite(tunnel.invite(address, 443, "A", bytes(16)))

    def test_nonsense(self):
        for text in ("", "192.168.1.20:47100", "192.168.1.20/ABC", "1.2.3.4:99999/A-" + "A" * 26, "http://x/A-" + "A" * 26, "[::zz]:1/A-" + "A" * 26):
            with self.assertRaises(tunnel.Refused):
                tunnel.read_invite(text)

    def test_another_key_for_each_host(self):
        self.assertNotEqual(tunnel.key_for(b"s" * 32, b"a" * 16), tunnel.key_for(b"s" * 32, b"b" * 16))


class Packets(unittest.TestCase):
    def setUp(self):
        self.one = tunnel.Seal(b"12345678", b"k" * 32, tunnel.TO_HOST, tunnel.TO_GUEST)
        self.two = tunnel.Seal(b"12345678", b"k" * 32, tunnel.TO_GUEST, tunnel.TO_HOST)

    def test_only_once(self):
        packet = self.one.close(3, b"hello")
        self.assertEqual(self.two.open(packet), (3, b"hello", True))
        self.assertIsNone(self.two.open(packet))

    def test_out_of_order(self):
        packets = [self.one.close(1, bytes([n])) for n in range(5)]
        self.assertEqual([self.two.open(packets[n])[1][0] for n in (4, 0, 2, 3, 1)], [4, 0, 2, 3, 1])
        self.assertFalse(any(self.two.open(one) for one in packets))

    def test_too_old(self):
        old = self.one.close(1, b"old")
        for _ in range(tunnel.WINDOW + 1):
            last = self.one.close(1, b"")
        self.assertTrue(self.two.open(last))
        self.assertIsNone(self.two.open(old))

    def test_changed_or_turned_round(self):
        packet = self.one.close(1, b"hello")
        for at in range(len(packet)):
            self.assertIsNone(self.two.open(packet[:at] + bytes([packet[at] ^ 1]) + packet[at + 1:]))
        self.assertIsNone(self.one.open(packet))
        self.assertIsNone(self.two.open(b""))


class Known:
    def __init__(self, id):
        self.id, self.name, self.weighed = id, id, float("inf")

    def spend(self, calls=1):
        return True


class Way(unittest.IsolatedAsyncioTestCase):
    """A host and a guest, with a game server that only repeats what it hears."""
    async def asyncSetUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.there, self.gone, self.log = [], [], []
        self.kept = players.admit, players.gone, gate.GateUdp.here, gate.LOGIN_KEY, drserver.AWAY

        async def admit(hello, address, ahead=0):
            if hello["invite"] != "CODE":
                raise players.Refused("invite", "no")
            self.there.append(hello)
            return Known(hello["key"][:6])
        players.admit, players.gone = admit, self.gone.append
        self.heard = []

        def datagram(data, addr):
            self.heard.append((data, addr))
            addr.send(data)
        gate.GateUdp.here = types.SimpleNamespace(sessions={}, datagram_received=datagram)
        gate.LOGIN_KEY = types.SimpleNamespace(pem=b"PEM")
        host = os.path.join(self.folder.name, "host")
        os.mkdir(host)
        self.door = door.Door(host, self.log.append)
        await self.door.open("127.0.0.2", 0)
        self.guests, self.unhandled = [], []
        asyncio.get_running_loop().set_exception_handler(lambda loop, told: self.unhandled.append(told["message"]))

    async def asyncTearDown(self):
        for one in self.guests:
            one.task.cancel()
            one.local.close()
            one.datagrams.close()
            one.voice_server.close()
        if door.DOOR:
            self.door.close()
        await asyncio.sleep(0.05)
        players.admit, players.gone, gate.GateUdp.here, gate.LOGIN_KEY, drserver.AWAY = self.kept
        self.folder.cleanup()

    async def join(self, invite=None, name="guest"):
        folder = os.path.join(self.folder.name, name)
        os.makedirs(folder, exist_ok=True)
        one = guest.Host(invite or self.door.invite("CODE"), folder, self.log.append)
        one.ended = asyncio.get_running_loop().create_future()

        def end(text):
            if not one.ended.done():
                one.ended.set_result(text)
            raise asyncio.CancelledError
        one.end = end
        await one.start(0)
        self.guests.append(one)
        return one

    async def game(self, one):
        """A socket of the game on the guest's computer"""
        box = asyncio.Queue()

        class Socket(asyncio.DatagramProtocol):
            def datagram_received(self, data, addr):
                box.put_nowait(data)
        out, _ = await asyncio.get_running_loop().create_datagram_endpoint(Socket, remote_addr=one.local.get_extra_info("sockname"))
        self.addCleanup(out.close)
        return out, box

    async def test_datagrams(self):
        one = await self.join()
        first, second = await self.game(one), await self.game(one)
        for out, box in (first, second):
            out.sendto(PREFIX + b"hello")
            self.assertEqual(await asyncio.wait_for(box.get(), 2), PREFIX + b"hello")
        self.assertNotEqual(self.heard[0][1], self.heard[1][1])  # two sockets are two addresses for the game server
        self.assertIs(self.heard[0][1].guest, self.heard[1][1].guest)
        first[0].sendto(PREFIX + b"x" * 1300)
        self.assertEqual(len(await asyncio.wait_for(first[1].get(), 2)), 1306)

    async def test_nobody_else_gets_a_datagram_in(self):
        one = await self.join()
        out, box = await self.game(one)
        out.sendto(PREFIX + b"hello")
        await asyncio.wait_for(box.get(), 2)
        stranger, _ = await asyncio.get_running_loop().create_datagram_endpoint(asyncio.DatagramProtocol, remote_addr=(self.door.address, self.door.port))
        for packet in (PREFIX + b"hello", bytes.fromhex(one.seal.number.hex()) + bytes(40), b"", b"x" * 1400):
            stranger.sendto(packet)
        await asyncio.sleep(0.2)
        stranger.close()
        self.assertEqual(len(self.heard), 1)

    async def test_the_launcher_of_a_moderator(self):
        """His launcher asks his own computer, with the key that only a program there can read; the answer is the host's"""
        one, asked = await self.join(), []
        before, players.command = players.command, lambda wish, by: asked.append((wish, by)) or {"error": "You may not do that."}
        self.addCleanup(setattr, players, "command", before)
        ask = lambda key, wish: one.route("drloader.local", "POST", "/host", {"x-host-key": key}, json.dumps(wish).encode())
        self.assertEqual((await ask("wrong", {"do": "list"}))[0], 403)
        self.assertEqual((await ask("", {"do": "list"}))[0], 403)
        self.assertFalse(asked)
        status, _, body = await ask(drserver.HOST_KEY, {"do": "list"})
        self.assertEqual((status, json.loads(body)), (200, {"error": "You may not do that."}))
        self.assertEqual(asked[0][0], {"do": "list"})
        self.assertIs(asked[0][1], next(iter(self.door.guests.values())).who)  # never as the host
        await ask(drserver.HOST_KEY, {"do": "close"})  # closes nothing there
        self.assertTrue(door.DOOR and len(asked) == 1)

    async def test_offline_is_not_for_guests(self):
        one = await self.join()
        out, _ = await self.game(one)
        out.sendto(door.OFFLINE + b"\x11\x94hello")
        await asyncio.sleep(0.2)
        self.assertFalse(self.heard)

    async def test_wrong_code(self):
        with self.assertRaisesRegex(tunnel.Refused, "no"):
            await self.join(self.door.invite("CODE").replace("/CODE-", "/OTHER-"))
        self.assertFalse(self.door.guests)

    async def test_wrong_host_learns_nothing(self):
        invite = tunnel.invite(self.door.address, self.door.port, "CODE", bytes(16))
        with self.assertRaisesRegex(tunnel.Refused, "not the host"):
            await self.join(invite)
        self.assertFalse(self.there)

    async def test_a_host_that_says_he_is_another_one(self):
        """He has the invite of the first host, and sends all that one can send. What he gets must be worth nothing there."""
        os.mkdir(os.path.join(self.folder.name, "bad"))
        bad = door.Door(os.path.join(self.folder.name, "bad"), self.log.append)
        real = self.door
        await self.join()
        await bad.open("127.0.0.3", 0)
        try:
            with self.assertRaisesRegex(tunnel.Refused, "not the host"):
                await self.join(tunnel.invite(bad.address, bad.port, "CODE", real.print))
            self.assertEqual(len(self.there), 1)
            await self.join(bad.invite("CODE"))
            self.assertNotEqual(self.there[0]["key"], self.there[1]["key"])
        finally:
            bad.close()
            door.DOOR = real

    async def test_a_new_certificate_changes_nothing(self):
        folder = os.path.join(self.folder.name, "host")
        with open(os.path.join(folder, "door.crt"), "rb") as f:
            before = f.read()
        os.remove(os.path.join(folder, "door.crt"))
        again = door.Door(folder, self.log.append)
        with open(os.path.join(folder, "door.crt"), "rb") as f:
            self.assertNotEqual(before, f.read())
        self.assertEqual(again.print, self.door.print)

    async def test_one_guest_cannot_send_in_the_name_of_another(self):
        one, two = await self.join(), await self.join(name="other")
        out, box = await self.game(one)
        out.sendto(PREFIX + b"mine")
        await asyncio.wait_for(box.get(), 2)
        first = next(iter(self.door.guests.values()))
        where, forged = first.where, tunnel.Seal(one.seal.number, two.seal.key, tunnel.TO_HOST, tunnel.TO_GUEST)
        for _ in range(3):
            two.datagrams.sendto(forged.close(1, PREFIX + b"not mine"), two.where[:2])
        await asyncio.sleep(0.2)
        self.assertEqual([data for data, _ in self.heard], [PREFIX + b"mine"])
        self.assertEqual(first.where, where)

    async def test_the_route_of_the_host_wants_his_key(self):
        reader = asyncio.StreamReader()
        asked = []
        before, players.command = players.command, lambda one, by: asked.append((one, by)) or {"ok": 1}
        self.addCleanup(setattr, players, "command", before)
        for key, status in (("", 403), ("x" * 64, 403), (drserver.HOST_KEY, 200)):
            answer = drserver.route("drloader.local", "POST", "/host", {"x-host-key": key}, b'{"do": "list"}')
            self.assertEqual(answer[0], status)
        self.assertEqual(asked, [({"do": "list"}, players.HOST)])

    async def test_same_player_another_key_elsewhere(self):
        await self.join()
        await self.join()
        self.assertEqual(self.there[0]["key"], self.there[1]["key"])
        await self.join(name="somebody")
        self.assertNotEqual(self.there[0]["key"], self.there[2]["key"])

    async def test_dropped(self):
        one = await self.join()
        await asyncio.sleep(0.1)
        who = next(iter(self.door.guests.values())).who
        door.drop(who, "You were kicked.")
        self.assertEqual(await asyncio.wait_for(one.ended, 3), "You were kicked.")
        self.assertEqual(self.gone, [who])
        self.assertFalse(self.door.guests)

    async def test_back_after_a_break(self):
        one = await self.join()
        out, box = await self.game(one)
        out.sendto(PREFIX + b"hello")
        await asyncio.wait_for(box.get(), 2)
        await asyncio.sleep(0.1)
        here = next(iter(self.door.guests.values()))
        here.first.transport.abort()
        await asyncio.sleep(0.5)
        self.assertIsNone(here.away)
        self.assertEqual(list(self.door.guests.values()), [here])
        out.sendto(PREFIX + b"again")
        self.assertEqual(await asyncio.wait_for(box.get(), 2), PREFIX + b"again")

    async def test_given_up(self):
        await self.join()
        await asyncio.sleep(0.1)
        here = next(iter(self.door.guests.values()))
        here.away = -1e9
        await asyncio.sleep(1.2)
        self.assertEqual(self.gone, [here.who])

    async def test_chat_goes_to_the_chat_with_who_he_is(self):
        one, seen = await self.join(), []

        async def serve(reader, writer, who=None):
            seen.append(who)
            writer.write((await reader.readexactly(4))[::-1])
            await writer.drain()
        before, social.serve = social.serve, serve
        self.addCleanup(setattr, social, "serve", before)
        server = await asyncio.start_server(lambda r, w: one.stream("social", r, w), "127.0.0.1", 0)
        self.addCleanup(server.close)
        reader, writer = await asyncio.open_connection(*server.sockets[0].getsockname())
        writer.write(b"abcd")
        self.assertEqual(await asyncio.wait_for(reader.readexactly(4), 3), b"dcba")
        self.assertEqual(seen[0].id, self.there[0]["key"][:6])
        writer.close()

    async def test_voice(self):
        one = await self.join()
        await voice.NODE.start(0)
        self.addCleanup(setattr, voice.NODE, "address", None)
        here = next(iter(self.door.guests.values()))
        self.assertEqual(here.voice, f"127.0.0.1:{one.voice_port}")
        info = voice.NODE.admit("A1", "7", lambda *_: True, here.voice)
        self.assertEqual(info["nodes"], [here.voice])
        reader, writer = await asyncio.open_connection("127.0.0.1", one.voice_port)
        writer.write(voice.message(voice.LOGIN, str(info["stream"]), info["eid"], "{}", "0", info["sign"]))
        size, = struct.unpack("<I", await asyncio.wait_for(reader.readexactly(4), 3))
        self.assertEqual(struct.unpack_from("<H", await reader.readexactly(size - 4))[0], voice.LOGIN_ACK)
        writer.close()
        voice.NODE.server.close()

    async def test_web(self):
        one, asked = await self.join(), []

        def web(service, path, body, who=None):
            asked.append((service, path, body, who.id))
            return b'{"code": 0}'
        before, social.web = social.web, web
        self.addCleanup(setattr, social, "web", before)
        answer = await one.route("x.easebar.com", "POST", "/xyq_service/xyq-namecard/GetData", {}, b'{"id": "7"}')
        self.assertEqual(answer, (200, "application/json", b'{"code": 0}'))
        self.assertEqual(asked, [("xyq-namecard", "/GetData", {"id": "7"}, self.there[0]["key"][:6])])

    async def test_nonsense_only_ends_that_connection(self):
        one = await self.join()
        deep = b"[" * 50000
        for kind, sent in ("web", b"{}"), ("web", b"[1]"), ("web", b"\xff\xfe"), ("web", deep), ("web", b'{"service": [], "path": {}, "body": 1}'), ("command", deep), ("x" * 99, b""):
            reader, writer = await one.connect({"session": one.session, "kind": kind})
            writer.write(struct.pack("<I", len(sent)) + sent)
            await asyncio.wait_for(reader.read(), 2)
            writer.close()
        await asyncio.sleep(0.1)
        self.assertEqual(self.unhandled, [])
        self.assertEqual(len(self.door.guests), 1)

    async def test_what_the_guest_answers_himself(self):
        one = await self.join()
        self.assertEqual((await one.route("drloader.local", "GET", "/gate-login-key", {}, b""))[2], b"PEM")
        self.assertNotIn(b"Offline", (await one.route("x", "GET", "/viper.txt", {}, b""))[2])
        self.assertEqual((await one.route("drloader.local", "POST", "/host", {}, b'{"do": "list"}'))[2], b"")

    async def test_no_other_parts(self):
        """A guest asks for something that the door does not have, or says nonsense."""
        one = await self.join()
        for hello in ({"session": one.session, "kind": "files"}, {"session": "x" * 64, "kind": "social"}, {"session": None}, {"version": 1, "voice": 0}, {}):
            reader, writer = await one.connect(hello)
            data = await asyncio.wait_for(reader.read(), 3)
            self.assertTrue(not data or "error" in json.loads(data[4:]), hello)
            writer.close()
        self.assertEqual(len(self.door.guests), 1)

    async def test_too_many_connections(self):
        ends = await asyncio.gather(*(asyncio.open_connection(self.door.address, self.door.port) for _ in range(door.WAITING + 5)))
        await asyncio.sleep(0.3)
        self.assertLessEqual(self.door.waiting, door.WAITING)
        for _, writer in ends:
            writer.transport.abort()
        await asyncio.sleep(0.3)
        self.assertEqual(self.door.waiting, 0)

    async def line(self):
        """A server with room for one, and somebody on it. Who is let in: by the key of his computer"""
        self.inside, self.places = set(), 1

        async def admit(hello, address, ahead=0):
            who = hello["key"][:6]
            if who not in self.inside and len(self.inside) + ahead >= self.places:
                full = players.Refused("full", "full")
                full.who, full.welcome = who, {"recovery": "R"} if hello["account"] else {}
                raise full
            self.inside.add(who)
            return Known(who)
        players.admit = admit
        self.look, door.LOOK = door.LOOK, 0.02
        self.addCleanup(setattr, door, "LOOK", self.look)
        self.said = []
        kept, guest.print = getattr(guest, "print", print), lambda text, flush: self.said.append(json.loads(text).get("wait"))
        self.addCleanup(setattr, guest, "print", kept)
        return await self.join(name="first")

    async def until(self, true):
        async with asyncio.timeout(5):
            while not true():
                await asyncio.sleep(0.01)

    async def test_the_line(self):
        first = await self.line()
        second = asyncio.create_task(self.join(name="second"))
        await self.until(lambda: len(self.door.line) == 1)
        third = asyncio.create_task(self.join(name="third"))
        await self.until(lambda: self.said == [1, 2])
        await asyncio.sleep(0.1)
        self.assertFalse(second.done() or third.done())
        self.inside.discard(first.key[:6])
        await asyncio.wait_for(second, 5)
        await self.until(lambda: self.said == [1, 2, 1])
        self.assertFalse(third.done())
        self.places = 2
        self.assertTrue((await asyncio.wait_for(third, 5)).session)
        self.assertEqual(self.door.line, {})

    async def test_a_break_in_the_line_keeps_the_place(self):
        first = await self.line()
        kept, guest.AGAIN = guest.AGAIN, 0.05
        self.addCleanup(setattr, guest, "AGAIN", kept)
        second = asyncio.create_task(self.join(name="second"))
        await self.until(lambda: len(self.door.line) == 1)
        third = asyncio.create_task(self.join(name="third"))
        await self.until(lambda: len(self.door.line) == 2)
        next(iter(self.door.line.values()))[1].transport.abort()  # that of the second one
        await self.until(lambda: len(self.door.line) == 1)
        await self.until(lambda: len(self.door.line) == 2)
        self.inside.discard(first.key[:6])
        await asyncio.wait_for(second, 5)
        self.assertFalse(third.done())
        third.cancel()

    async def test_only_to_sign_up_nobody_waits(self):
        await self.line()
        folder = os.path.join(self.folder.name, "new")
        os.makedirs(folder)
        one = guest.Host(self.door.invite("CODE"), folder, self.log.append, {"do": "sign up", "name": "Ann", "password": "a made up one"})
        one.voice_port, one.only_enter = 1, True
        _, writer = await asyncio.wait_for(one.enter(), 5)
        self.assertEqual(one.welcome, {"recovery": "R", "server": "Lightkeeper", "wait": 1})
        writer.write(tunnel.pack({"bye": True}))
        await self.until(lambda: not self.door.line)
        writer.close()

    async def test_the_host_closes_while_one_waits(self):
        await self.line()
        second = asyncio.create_task(self.join(name="second"))
        await self.until(lambda: self.door.line)
        self.door.close()
        with self.assertRaisesRegex(tunnel.Refused, "closed"):
            await asyncio.wait_for(second, 5)

    async def test_a_port_that_is_taken(self):
        """If the door may choose, it takes another one. A port that the host has named is his business: he hears that it is not free."""
        from unittest.mock import patch
        again = door.Door(os.path.join(self.folder.name, "host"), self.log.append)
        with patch.object(door.random, "randrange", side_effect=[self.door.port, self.door.port, 20123, *range(20200, 20207)]):
            await again.open("127.0.0.2", 0)
        self.assertNotEqual(again.port, self.door.port)
        again.close()
        door.DOOR = self.door
        with self.assertRaises(OSError):
            await door.Door(os.path.join(self.folder.name, "host"), self.log.append).open("127.0.0.2", self.door.port)

    async def test_not_at_every_address(self):
        with self.assertRaises(SystemExit):
            await door.Door(os.path.join(self.folder.name, "host"), self.log.append).open("0.0.0.0", 0)


if __name__ == "__main__":
    unittest.main()
