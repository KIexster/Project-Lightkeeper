"""The Discord bot without Discord (tools/discord_bot.py): python -I tools/test_discord.py"""
import asyncio
import json
import os
import struct
import sys
import tempfile
import unittest
from unittest import mock

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import discord_bot as bot  # noqa: E402

REPORT = {"time": 1, "who": "@everyone", "account": "Ana", "why": "[x](http://a) ", "by id": "1", "lines": ["what was said"]}


def frame(data, kind=1, last=True):
    size = len(data)
    return bytes([(0x80 if last else 0) | kind]) + (bytes([size]) if size < 126 else b"\x7e" + struct.pack(">H", size)) + data


class Writer:
    def __init__(self):
        self.sent, self.closed = [], False

    def write(self, data):
        size, at = data[1] & 127, 2
        if size == 126:
            size, at = struct.unpack(">H", data[2:4])[0], 4
        mask, body = data[at:at + 4], data[at + 4:]
        assert data[1] & 0x80 and len(body) == size
        self.sent.append((data[0] & 15, bytes(one ^ mask[n % 4] for n, one in enumerate(body))))

    def close(self):
        self.closed = True


class Discord(unittest.TestCase):
    def setUp(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "discord.json"), "w", encoding="utf-8") as f:
                json.dump({"token": "SECRET", "server": "10", "channel": "20", "admins": ["30"]}, f)
            self.bot = bot.Bot(bot.Settings(folder), 1, folder)
        self.http, self.wishes, self.found = [], [], {"done": True}
        self.bot.http = lambda *what: self.http.append(what)
        self.bot.ask = lambda wish: self.wishes.append(wish) or self.found

    def event(self, name="kick", who="30", channel="20", server="10", **given):
        return {"type": 2, "id": "1", "token": "t", "guild_id": server, "channel_id": channel, "member": {"user": {"id": who, "username": "boss"}},
                "data": {"name": name, "options": [{"name": key, "value": value} for key, value in given.items()]}}

    def test_settings(self):
        for bad in "{}", "no", "[]", '{"token": "x", "server": "1", "channel": "1", "admins": []}', '{"token": "x", "server": "a", "channel": "1", "admins": ["1"]}':
            with tempfile.TemporaryDirectory() as folder:
                with open(os.path.join(folder, "discord.json"), "w", encoding="utf-8") as f:
                    f.write(bad)
                self.assertRaises(bot.Wrong, bot.Settings, folder)

    def test_an_admin(self):
        asyncio.run(self.bot.asked(self.event("ban", account="Ana", time=24, reason="why")))
        self.assertEqual(self.wishes, [{"do": "ban", "who": "Ana", "why": "why", "hours": 24, "for": "boss 30"}])
        self.assertEqual(self.http[0][:2], ("POST", "/interactions/1/t/callback"))
        asyncio.run(self.bot.asked(self.event("ban", account="Ana", time=0)))
        self.assertNotIn("hours", self.wishes[1])  # forever

    def test_nobody_else(self):
        for other in {"who": "31"}, {"channel": "21"}, {"server": "11"}:
            asyncio.run(self.bot.asked(self.event(account="Ana", **other)))
        private = self.event(account="Ana")
        del private["member"]
        asyncio.run(self.bot.asked(private))
        self.assertEqual(self.wishes, [])
        self.assertTrue(all(sent[2]["data"]["flags"] & 64 for sent in self.http))
        self.assertNotIn("invite", self.bot.does("invite", {}, "x"))
        self.assertEqual(self.wishes, [])

    def test_news(self):
        self.found = {"reports": [REPORT]}
        self.assertEqual(self.bot.news(), [])  # what was there before
        self.found = {"reports": [REPORT, {**REPORT, "time": 2, "by id": "", "kind": "fire", "times": 1}]}
        fresh, = self.bot.news()
        self.assertIn("Suspicious", fresh)
        self.assertNotIn("what was said", fresh)
        self.assertNotIn(" @everyone", fresh)
        self.assertNotIn("](", fresh)
        for times, told in (2, 0), (9, 0), (10, 1), (11, 0):
            self.found["reports"][1].update(time=times + 5, times=times, why=f"{times} times")
            self.assertEqual(len(self.bot.news()), told, times)
        self.found = {"error": "x"}
        self.assertEqual(self.bot.news(), [])
        self.assertEqual(self.bot.message("x" * 5000)["allowed_mentions"], {"parse": []})

    def talk(self, *frames):
        async def go():
            reader, writer = asyncio.StreamReader(), Writer()
            reader.feed_data(b"".join(frames))
            reader.feed_eof()
            try:
                await self.bot.talk(bot.Socket(reader, writer))
            except (bot.Wrong, OSError, EOFError) as error:
                return writer, error
        return asyncio.run(go())

    def test_connection(self):
        hello, ready = ({"op": 10, "d": {"heartbeat_interval": 40000}}, {"op": 0, "s": 1, "t": "READY", "d": {"application": {"id": "9"}, "more": "x" * 300}})
        long = json.dumps(ready).encode()
        writer, error = self.talk(frame(json.dumps(hello).encode()), frame(b"hi", 9), frame(long[:50], 1, False), frame(long[50:], 0))
        self.assertIsInstance(error, EOFError)
        self.assertEqual(json.loads(writer.sent[0][1])["d"]["token"], "SECRET")
        self.assertEqual(writer.sent[1], (10, b"hi"))
        self.assertEqual(self.http[0][:2], ("PUT", "/applications/9/guilds/10/commands"))
        self.assertTrue(writer.closed)

    def test_ends(self):
        self.assertIsInstance(self.talk(frame(struct.pack(">H", 4004), 8))[1], bot.Wrong)
        self.assertIsInstance(self.talk(frame(struct.pack(">H", 4000), 8))[1], ConnectionError)
        self.assertIsInstance(self.talk(frame(b'{"op": 7}'))[1], ConnectionError)


if __name__ == "__main__":
    unittest.main()
