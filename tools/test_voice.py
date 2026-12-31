"""The voice node (server/voice.py): who gets in and who hears whom. python -I tools/test_voice.py"""
import asyncio
import json
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import voice  # noqa: E402


class Engine:
    """What the game's voice engine sends, as recorded from it."""
    async def join(self, info, sign=None):
        host, port = info["nodes"][0].split(":")
        self.reader, self.writer = await asyncio.open_connection(host, int(port))
        self.eid = info["eid"]
        self.writer.write(voice.message(voice.LOGIN, str(info["stream"]), info["eid"], '{"type":120204}', info["ts"], sign or info["sign"]))
        fields = voice.Reader((await self.take())[2:])
        fields.text()
        assert fields.number("<I") == info["eid"]
        fields.text()
        return fields.number("<I")

    async def take(self, limit=2.0):
        size, = struct.unpack("<I", await asyncio.wait_for(self.reader.readexactly(4), limit))
        return await self.reader.readexactly(size - 4)

    def say(self, sound, eid=None):
        body = struct.pack("<HIIHB", voice.AUDIO, eid or self.eid, 1, 0, 0) + voice.text("") + voice.text(sound) + b"\0"
        self.writer.write(struct.pack("<I", len(body) + 4) + body)


class Voice(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.node, self.apart = voice.Node(), set()
        await self.node.start(0)

    async def asyncTearDown(self):
        self.node.server.close()

    async def enter(self, name, aid):
        one = Engine()
        self.assertEqual(await one.join(self.node.admit(name, aid, lambda a, b: not {a, b} & self.apart)), voice.OK)
        return one

    async def silent(self, one):
        with self.assertRaises(asyncio.TimeoutError):
            await one.take(.3)

    async def test_the_others_in_the_room_hear_him(self):
        a, b, c, other = [await self.enter(room, aid) for room, aid in (("AT1", "1"), ("AT1", "2"), ("AT1", "3"), ("AT2", "4"))]
        a.say(b"hello")
        heard = await asyncio.gather(b.take(), c.take())
        self.assertTrue(all(b"hello" in one for one in heard))
        await asyncio.gather(self.silent(a), self.silent(other))

    async def ask(self, url, eids):
        host, port = self.node.address.split(":")
        reader, writer = await asyncio.open_connection(host, int(port))
        writer.write(f"GET {url.split(self.node.address)[1]}?eids={eids}&appid=1 HTTP/1.1\r\nHost: x\r\n\r\n".encode())
        head, body = (await asyncio.wait_for(reader.read(), 2)).split(b"\r\n\r\n")
        writer.close()
        self.assertIn(b"200 OK", head)
        return json.loads(body)

    async def test_which_player_a_number_is(self):
        a, b, other = [await self.enter(room, aid) for room, aid in (("AT1", "11"), ("AT1", "12"), ("AT2", "13"))]
        url = json.loads(self.node.admit("AT1", "11", lambda x, y: True)["info"])["query_url"]["http"]
        self.assertEqual(await self.ask(url, f"{a.eid},{b.eid},{other.eid},99,x"), {"data": {str(a.eid): {"uid": "11"}, str(b.eid): {"uid": "12"}}},
                         "only those in his own room")
        side = await self.enter("AC1", "11")
        old = json.loads(self.node.admit("AC1", "11", lambda x, y: True)["info"])["query_url"]["http"]
        side.writer.close()
        await asyncio.sleep(.05)
        self.assertEqual(await self.ask(old, str(b.eid)), {"data": {str(b.eid): {"uid": "12"}}}, "with the address of a room that he has left")
        a.writer.close()
        await asyncio.sleep(.05)
        self.assertEqual(await self.ask(url, str(b.eid)), {"data": {}}, "he is in no room any more")
        self.assertEqual(await self.ask(url + "0", str(b.eid)), {"data": {}}, "a wrong ticket")

    async def test_only_with_his_own_ticket(self):
        info = self.node.admit("AT1", "1", lambda a, b: True)
        guest = self.node.admit("AT1", "2", lambda a, b: True)
        self.assertEqual(await Engine().join(info, sign=guest["sign"]), voice.NO_SIGN)
        self.assertEqual(await Engine().join({**info, "stream": 99}), voice.NO_SIGN)

    async def test_nobody_speaks_as_somebody_else(self):
        a, b = await self.enter("AT1", "1"), await self.enter("AT1", "2")
        a.say(b"hello", eid=b.eid)
        await self.silent(b)

    async def test_nobody_ends_the_sound_of_somebody_else(self):
        a, b, c = [await self.enter("AT1", aid) for aid in "123"]
        a.writer.write(struct.pack("<IHHIIB", 17, voice.AUDIO_END, 2, b.eid, c.eid, 0))
        for heard in await asyncio.gather(b.take(), c.take()):
            self.assertEqual(heard, struct.pack("<HHIB", voice.AUDIO_END, 1, a.eid, 0))

    async def test_who_has_left_is_cut_off(self):
        a, b = await self.enter("AT1", "1"), await self.enter("AT1", "2")
        a.say(b"one")
        self.assertIn(b"one", await b.take())
        self.apart.add("1")
        await asyncio.sleep(voice.FRESH + .1)
        a.say(b"two")
        b.say(b"three")
        await asyncio.gather(self.silent(a), self.silent(b))

    async def test_nonsense_ends_the_connection(self):
        for data in (b"\0\0\0\0", b"\xff\xff\xff\xff", voice.message(voice.AUDIO, 1), voice.message(voice.LOGIN, "x", 1, "", "", ""), struct.pack("<IHH", 8, voice.LOGIN, 500)):
            reader, writer = await asyncio.open_connection(*self.node.address.split(":"))
            writer.write(data)
            self.assertEqual(await asyncio.wait_for(reader.read(), 2), b"", data)
            writer.close()

    async def test_only_on_this_computer_and_only_when_wanted(self):
        self.assertTrue(self.node.address.startswith("127.0.0.1:"))
        self.assertIsNone(voice.Node().admit("AT1", "1", lambda a, b: True))
        self.assertIsNone(voice.NODE.address)


if __name__ == "__main__":
    unittest.main()
