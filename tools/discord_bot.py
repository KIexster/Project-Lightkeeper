"""A Discord bot for the admins of a server (docs/players.md): who is online, kick, mute, ban, and what is reported or suspicious, in one private channel.

    python -I tools/discord_bot.py [--port 47000] [--folder runtime]

It runs beside the server and only connects out, to Discord; nothing has to be reachable from outside. What it needs is in discord.json in that folder, which
is as secret as a password (never into git, a chat or a bug report):

    {"token": "...", "server": "the id of the Discord server", "channel": "the id of the private channel", "admins": ["the Discord ids of who may use it"]}

Only these people, and only in this channel. They have the rights of an admin, not of the host. Discord gets the names of accounts and characters and why somebody
was reported, but not what was said in the chat: that stays on the admin page.

Needs nothing but Python. How a bot speaks: https://docs.discord.com/developers/events/gateway and /developers/interactions/receiving-and-responding"""
import argparse
import asyncio
import base64
import importlib.util
import json
import os
import random
import re
import secrets
import ssl
import struct
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("players_tool", os.path.join(HERE, "players.py"))
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

API, GATEWAY = "https://discord.com/api/v10", "gateway.discord.gg"
LOOK = 15  # seconds between two looks at the reports
LONGEST = 1900  # characters: Discord takes 2000
BIGGEST = 1 << 24
FATAL = {4004: "Discord does not take the token.", 4010: "wrong shard", 4011: "sharding", 4012: "wrong version", 4013: "wrong intents", 4014: "intents that are not allowed"}
HOURS = [{"name": name, "value": value} for name, value in (("1 hour", 1), ("1 day", 24), ("1 week", 168), ("30 days", 720), ("forever", 0))]


def option(name, about, kind=3, needed=True, **more):
    return {"name": name, "description": about, "type": kind, "required": needed, **more}


WHO, WHY = option("account", "The name of the account"), option("reason", "The player reads it", needed=False, max_length=200)
LONG = option("time", "How long", kind=4, choices=HOURS)
COMMANDS = [{"name": name, "description": about, "options": options, "type": 1, "default_member_permissions": "0", "contexts": [0]} for name, about, options in (
    ("online", "Who is playing now", []), ("reports", "The newest reports and suspicious events", []), ("kick", "Put a player out, who may come back", [WHO, WHY]),
    ("mute", "Nobody hears or reads this player", [WHO, LONG, WHY]), ("unmute", "The player may speak again", [WHO]),
    ("ban", "Put a player out for a time", [WHO, LONG, WHY]), ("unban", "The player may come in again", [WHO]))]


class Wrong(Exception):
    """Trying again does not help"""


def plain(said, most=200):
    """What comes from a player: no mentions, links or formatting"""
    return re.sub(r"([\\`*_~|>#\[\]()<@:/])", r"\\\1", " ".join(str(said).split())[:most])


def line(report):
    sign = "Report" if report.get("by id") else "Suspicious"
    return f"**{sign}:** {plain(report['who'])} (account {plain(report['account'])}): {plain(report['why'])}"


class Settings:
    def __init__(self, folder):
        path = os.path.join(folder, "discord.json")
        try:
            with open(path, encoding="utf-8") as f:
                found = json.load(f)
            self.token, self.server, self.channel = found["token"].strip(), str(found["server"]), str(found["channel"])
            self.admins = {str(one) for one in found["admins"]}
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            raise Wrong(f"{path} cannot be used ({type(error).__name__}). docs/players.md says what belongs there.") from None
        if not self.token or not self.admins or not all(one.isdigit() for one in (self.server, self.channel, *self.admins)):
            raise Wrong(f"{path}: token, or an id that is not a number, or no admins.")


class Socket:
    """The client's end of a WebSocket (RFC 6455), as much as is needed here"""
    def __init__(self, reader, writer):
        self.reader, self.writer = reader, writer

    @classmethod
    async def open(cls, host, path):
        reader, writer = await asyncio.open_connection(host, 443, ssl=ssl.create_default_context())
        key = base64.b64encode(secrets.token_bytes(16)).decode()
        writer.write(f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        answer = await reader.readuntil(b"\r\n\r\n")
        if b" 101 " not in answer.split(b"\r\n")[0]:
            writer.close()
            raise ConnectionError("Discord does not open the connection")
        return cls(reader, writer)

    def send(self, data, kind=1):
        mask, size = secrets.token_bytes(4), len(data)
        head = bytes([0x80 | kind]) + (bytes([0x80 | size]) if size < 126 else b"\xfe" + struct.pack(">H", size) if size < 1 << 16 else b"\xff" + struct.pack(">Q", size))
        self.writer.write(head + mask + bytes(one ^ mask[n % 4] for n, one in enumerate(data)))

    async def take(self):
        """The next whole message"""
        whole = b""
        while True:
            first, size = await self.reader.readexactly(2)
            size &= 127
            if size > 125:
                size, = struct.unpack(*((">H", await self.reader.readexactly(2)) if size == 126 else (">Q", await self.reader.readexactly(8))))
            if size + len(whole) > BIGGEST:
                raise ConnectionError("too long")
            data, kind = await self.reader.readexactly(size), first & 15
            if kind == 8:
                code = struct.unpack(">H", data[:2])[0] if len(data) > 1 else 0
                raise Wrong(FATAL[code]) if code in FATAL else ConnectionError(f"closed by Discord ({code})")
            if kind == 9:
                self.send(data, 10)
            elif kind < 3:
                whole += data
                if first & 0x80:
                    return whole


class Bot:
    def __init__(self, settings, port, folder):
        self.set, self.port, self.folder = settings, port, folder
        self.seen = None  # what of the reports has been told already
        self.app = None

    # ---- to Discord ----
    def http(self, method, path, body):
        """In a thread. An error never has the address in it: that of an answer holds a secret."""
        request = urllib.request.Request(API + path, json.dumps(body).encode(), method=method, headers={
            "Authorization": "Bot " + self.set.token, "Content-Type": "application/json", "User-Agent": "DiscordBot (local, 1.0)"})
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                answer.read()
        except urllib.error.HTTPError as error:
            raise ConnectionError(f"Discord says {error.code}") from None

    def message(self, text):
        return {"content": text[:LONGEST], "allowed_mentions": {"parse": []}, "flags": 4}  # 4: no previews of links

    # ---- to the server ----
    def ask(self, wish):
        try:
            return tool.ask(self.port, self.folder, wish)
        except (OSError, ValueError):
            return {"error": "The server is not running."}

    def does(self, name, given, by):
        """The answer to a command, in a thread"""
        if name == "online":
            found = self.ask({"do": "list", "for": by})
            here = [one for one in found.get("players", ()) if one["online"]]
            return found.get("error") or "\n".join([f"{len(here)} online", *(f"{plain(one['name'])}: {plain(', '.join(one['characters']))}" for one in here)])
        if name == "reports":
            found = self.ask({"do": "reports", "for": by})
            return found.get("error") or "\n".join(line(one) for one in found["reports"][-8:]) or "No reports."
        if name not in {one["name"] for one in COMMANDS}:
            return "I don't know this command."
        wish = {"do": name, "who": str(given.get("account", "")), "why": str(given.get("reason", "")), "for": by}
        if given.get("time"):
            wish["hours"] = given["time"]
        return self.ask(wish).get("error") or f"{name}: {plain(wish['who'])}, done."

    def may(self, event):
        who = (event.get("member") or {}).get("user") or {}
        return who.get("id") in self.set.admins and event.get("guild_id") == self.set.server and event.get("channel_id") == self.set.channel

    async def asked(self, event):
        if event.get("type") != 2:
            return
        if self.may(event):
            data, who = event["data"], event["member"]["user"]
            given = {one["name"]: one.get("value") for one in data.get("options", ())}
            text = await asyncio.to_thread(self.does, data["name"], given, f"{who.get('username', '')} {who['id']}")
        else:
            text = "You may not do that, or not in this channel."
        answer = self.message(text)
        answer["flags"] |= 0 if self.may(event) else 64  # 64: only he sees it
        await asyncio.to_thread(self.http, "POST", f"/interactions/{event['id']}/{event['token']}/callback", {"type": 4, "data": answer})

    def news(self):
        """What is new in the reports since the last look. The first look only learns what is there."""
        found = self.ask({"do": "reports"})
        if "error" in found:
            return []
        # A suspicious event is one line that changes with each offence: told at the first, the tenth, the hundredth
        known = {(one["account"], one["kind"], len(str(one["times"]))) if "kind" in one else (one["time"], one["who"], one["account"], one["why"]): one for one in found["reports"]}
        fresh = [] if self.seen is None else [line(one) for key, one in known.items() if key not in self.seen]
        self.seen = {*(self.seen or ()), *known}  # also what has dropped out of the list: it can come back
        return fresh

    async def watch(self):
        while True:
            try:
                if fresh := await asyncio.to_thread(self.news):
                    await asyncio.to_thread(self.http, "POST", f"/channels/{self.set.channel}/messages", self.message("\n".join(fresh[-8:])))
            except OSError as error:
                print(f"A report could not be posted: {error}. It is on the admin page.", flush=True)
            await asyncio.sleep(LOOK)

    # ---- the connection ----
    async def beat(self, socket, every, state):
        await asyncio.sleep(every * random.random())
        while True:
            if not state["heard"]:
                socket.writer.close()
                return
            state["heard"] = False
            socket.send(json.dumps({"op": 1, "d": state["last"]}).encode())
            await asyncio.sleep(every)

    async def talk(self, socket, ready=lambda: None):
        """Until the connection ends, which raises"""
        state, tasks = {"last": None, "heard": True}, set()

        def start(what):
            task = asyncio.ensure_future(what)
            tasks.add(task)
            task.add_done_callback(lambda done: (tasks.discard(done), done.cancelled() or not done.exception() or print(f"error: {type(done.exception()).__name__}: {done.exception()}", flush=True)))

        try:
            while True:
                told = json.loads(await socket.take())
                op, data = told.get("op"), told.get("d")
                if told.get("s") is not None:
                    state["last"] = told["s"]
                if op == 10:
                    start(self.beat(socket, data["heartbeat_interval"] / 1000, state))
                    socket.send(json.dumps({"op": 2, "d": {"token": self.set.token, "intents": 0, "properties": {"os": "windows", "browser": "own", "device": "own"}}}).encode())
                elif op == 11:
                    state["heard"] = True
                elif op == 1:
                    socket.send(json.dumps({"op": 1, "d": state["last"]}).encode())
                elif op in (7, 9):
                    raise ConnectionError("Discord wants a new connection")
                elif told.get("t") == "READY":
                    self.app = data["application"]["id"]
                    await asyncio.to_thread(self.http, "PUT", f"/applications/{self.app}/guilds/{self.set.server}/commands", COMMANDS)
                    ready()
                    print("The bot is online.", flush=True)
                elif told.get("t") == "INTERACTION_CREATE":
                    start(self.asked(data))
        finally:
            for task in list(tasks):
                task.cancel()
            socket.writer.close()

    async def run(self):
        watching, pause = asyncio.ensure_future(self.watch()), [5]
        try:
            while True:
                try:
                    await self.talk(await Socket.open(GATEWAY, "/?v=10&encoding=json"), lambda: pause.__setitem__(0, 5))
                except (OSError, EOFError, ValueError) as error:
                    print(f"Not connected to Discord: {type(error).__name__}. Again in {pause[0]} s.", flush=True)
                await asyncio.sleep(pause[0] + random.random())
                pause[0] = min(pause[0] * 2, 300)  # Discord allows 1000 logins a day
        finally:
            watching.cancel()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=47000, help="of the server on this computer")
    parser.add_argument("--folder", default=os.path.join(HERE, "..", "runtime"), help="with host.key and discord.json")
    a = parser.parse_args()
    try:
        asyncio.run(Bot(Settings(a.folder), a.port, a.folder).run())
    except Wrong as error:
        sys.exit(str(error))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
