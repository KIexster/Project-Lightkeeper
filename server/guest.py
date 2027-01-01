"""The guest's end of the way to a host (docs/online.md): it runs in the place of the server on the computer of somebody who joins.

    python -I server/guest.py --port 47000 --log runtime/server.log --join INVITE

The game speaks to 127.0.0.1 as always and knows nothing of it. This program alone goes out, and only to the one address of the invite; it says nothing
before the other side has shown the certificate whose fingerprint is in the invite. The files of the game come from the player's own copy."""
import argparse
import asyncio
import json
import os
import secrets
import ssl
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script folder out
import drserver  # noqa: E402
import gate  # noqa: E402
import passkey  # noqa: E402
import rules  # noqa: E402
import social  # noqa: E402
import tunnel  # noqa: E402

PATIENCE = 10  # seconds for a connection
TRIES = 10    # to get back into the line
SIGN = 5       # seconds between two signs of life
AGAIN = 2      # seconds until the next try, after a break
REFUSED = 3    # exit code when the host does not want him, or there is no host; the text is the last line of the output


def secret(folder):
    """The key of this player, made once. Whoever has this file is him; what a host gets is only derived from it."""
    path = os.path.join(folder, "player.key")
    if not os.path.exists(path):
        with open(path + ".tmp", "w", encoding="ascii") as f:
            f.write(secrets.token_hex(32))
        os.replace(path + ".tmp", path)
    with open(path, encoding="ascii") as f:
        data = bytes.fromhex(f.read().strip())
    if len(data) != 32:
        raise tunnel.Refused(f"{path} is damaged. It says who you are: put a copy of it back, or delete it to be somebody new.")
    return data


def signs_in(given, print_):
    """What the host gets of a name and a password: never the password (passkey.py)"""
    name = str(given.get("name", "")).strip()
    account = {"do": given.get("do"), "name": name}
    chosen = given.get("new password") or given.get("password") if account["do"] != "log in" else None
    if chosen and (wrong := passkey.wrong(name, chosen)):  # the host cannot see that, he never gets the password
        refused = tunnel.Refused(wrong)
        refused.why = "password"
        raise refused
    for ours, theirs in (("password", "pass"), ("new password", "new")):
        if given.get(ours):
            account[theirs] = passkey.make(name, given[ours], print_.hex())
    if given.get("code"):
        account["code"] = str(given["code"])
    return account


class Host:
    """The host, as the server of this computer (drserver.AWAY)"""

    def __init__(self, invite, folder, log, account=None):
        """account: {"do": "sign up" or "log in", "name", "password"}, only the first time"""
        self.address, self.port, self.code, self.print = tunnel.read_invite(invite)
        self.account, self.welcome = signs_in(account, self.print) if account else None, {}
        self.place, self.tries, self.only_enter = 0, 0, False
        self.key, self.log = tunnel.key_for(secret(folder), self.print), log
        self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.tls.check_hostname, self.tls.verify_mode = False, ssl.CERT_NONE  # connect() compares the fingerprint instead
        self.tls.minimum_version = ssl.TLSVersion.TLSv1_3
        self.session = self.seal = self.datagrams = None
        self.flows, self.games, self.last = {}, {}, 0  # number: the address of a socket of the game, and the other way round

    async def connect(self, hello):
        """A connection on which the host has shown who he is, with our first message on its way"""
        async with asyncio.timeout(PATIENCE):
            reader, writer = await asyncio.open_connection(self.address, self.port, ssl=self.tls, server_hostname="lightkeeper")
            if not secrets.compare_digest(tunnel.fingerprint(writer.get_extra_info("ssl_object").getpeercert(True)), self.print):
                writer.transport.abort()
                raise tunnel.Refused("This is not the host of your invite. Ask for a new invite; nothing was sent.")
            writer.write(tunnel.MAGIC + tunnel.pack(hello))
            await writer.drain()
            return reader, writer

    async def enter(self):
        reader, writer = await self.connect({"version": tunnel.VERSION, "release": rules.release(), "key": self.key, "invite": self.code, "account": self.account, "voice": self.voice_port})
        self.account = None  # from now on the key is enough
        while True:
            async with asyncio.timeout(4 * SIGN):
                answer = await tunnel.take(reader)
            if "wait" not in answer:
                break
            if self.waits(int(answer["wait"]), answer.get("welcome") or {}):  # the server is full, and lets us in when there is a place
                writer.write(tunnel.pack({}))
                await writer.drain()
            else:
                self.welcome = {**(answer.get("welcome") or {}), "wait": int(answer["wait"])}
                return reader, writer
        if "error" in answer:
            writer.close()
            refused = tunnel.Refused(str(answer["error"])[:300])
            refused.why = str(answer.get("why", ""))[:20]
            raise refused
        self.welcome = {**(answer.get("welcome") or {}), "server": str(answer.get("server", ""))[:40], "role": str(answer.get("role", ""))[:20]}
        self.session, self.login_key = answer["session"], answer["login key"].encode()
        self.seal = tunnel.Seal(bytes.fromhex(answer["number"]), bytes.fromhex(answer["key"]), tunnel.TO_HOST, tunnel.TO_GUEST)
        where = writer.get_extra_info("peername")
        if not self.datagrams:
            loop = asyncio.get_running_loop()
            self.datagrams, _ = await loop.create_datagram_endpoint(lambda: FromHost(self), sock=gate.udp_socket(writer.get_extra_info("sockname")[0], 0))
        self.where = where
        return reader, writer

    def waits(self, place, welcome):
        """Whether to stay in the line. The launcher shows the last of these lines."""
        if self.only_enter:
            return False
        if place != self.place:
            self.place, self.tries = place, 0
            self.log(f"guest: the server is full, number {place} in the line")
            print(json.dumps({"wait": place, "welcome": welcome}), flush=True)
        return True

    async def start(self, port, voice=True):
        self.voice_server = await asyncio.start_server(lambda r, w: self.stream("voice", r, w), "127.0.0.1", 0)
        self.voice_port = self.voice_server.sockets[0].getsockname()[1]
        while True:
            try:
                first = await self.enter()
                break
            except (OSError, EOFError, asyncio.TimeoutError):
                if not self.place or self.tries >= TRIES:
                    raise
                self.tries += 1  # a short break while he waits in the line: the host keeps his number for a while
                await asyncio.sleep(AGAIN)
        loop = asyncio.get_running_loop()
        self.local, _ = await loop.create_datagram_endpoint(lambda: FromGame(self), sock=gate.udp_socket("127.0.0.1", port))
        self.task = loop.create_task(self.stay(*first))

    async def stay(self, reader, writer):
        """Says that we are there. After a break it comes back to the same place, or as somebody new if the host has given that up."""
        while True:
            try:
                async def signs():
                    while True:
                        writer.write(tunnel.pack({}))
                        await writer.drain()
                        await asyncio.sleep(SIGN)
                alive = asyncio.create_task(signs())
                try:
                    while True:
                        async with asyncio.timeout(4 * SIGN):
                            told = await tunnel.take(reader)
                        if "end" in told:
                            self.end(str(told["end"])[:300])
                finally:
                    alive.cancel()
                    writer.close()
            except (OSError, EOFError, asyncio.TimeoutError, ValueError) as error:
                self.log(f"guest: the connection to the host is gone ({type(error).__name__})")
            while True:
                try:
                    reader, writer = await self.connect({"session": self.session})
                    writer.write(tunnel.pack({}))
                    async with asyncio.timeout(PATIENCE):
                        told = await tunnel.take(reader)
                    if "error" in told:
                        writer.close()
                        reader, writer = await self.enter()
                    self.log("guest: back with the host")
                    break
                except tunnel.Refused as refused:
                    self.end(str(refused))
                except (OSError, EOFError, asyncio.TimeoutError, ValueError, KeyError):
                    await asyncio.sleep(AGAIN)

    def end(self, text):
        self.log(f"guest: {text}")
        print(json.dumps({"error": text, "why": "end"}), flush=True)
        os._exit(REFUSED)  # the launcher shows the last line

    # ---- what the game wants (drserver.handle) ----
    async def stream(self, kind, reader, writer):
        try:
            there, back = await self.connect({"session": self.session, "kind": kind})
        except (OSError, EOFError, asyncio.TimeoutError, tunnel.Refused) as error:
            self.log(f"guest: no connection for {kind} ({type(error).__name__})")
            writer.close()
            return
        await asyncio.gather(tunnel.pour(reader, back), tunnel.pour(there, writer))

    async def ask(self, kind, what):
        """One question and one answer, on a connection of its own"""
        reader, writer = await self.connect({"session": self.session, "kind": kind})
        try:
            asked = json.dumps(what).encode()
            writer.write(struct.pack("<I", len(asked)) + asked)
            async with asyncio.timeout(PATIENCE):
                size, = struct.unpack("<I", await reader.readexactly(4))
                if size > social.BIGGEST:
                    raise ConnectionError(f"an answer of {size} bytes")
                return await reader.readexactly(size)
        finally:
            writer.close()

    async def route(self, host, method, path, headers, body):
        """What drserver.route is for the host's own game"""
        p = path.split("?", 1)[0]
        if host == "drloader.local" and p == "/gate-login-key":
            return 200, "application/x-pem-file", self.login_key
        if host == "drloader.local" and p == "/player-role":  # for the mod of Osiris, which is the host's
            return 200, "text/plain", b""
        if host == "drloader.local" and p == "/host" and method == "POST":  # the launcher of an admin or a moderator. The host looks at his role each time
            if not secrets.compare_digest(headers.get("x-host-key", "").encode(), drserver.HOST_KEY.encode()):
                return 403, "text/plain", b""
            wish = json.loads(body or b"{}")
            return 200, "application/json", b"{}" if wish == {"do": "close"} else await self.ask("command", wish)
        if p == "/viper.txt":  # nobody plays alone here
            return 200, "text/plain", drserver.SERVER_LIST.split(b"\n")[0]
        if "/xyq_service/xyq-" in p:
            _, service, uri = p.rsplit("/", 2)
            return 200, "application/json", await self.ask("web", {"service": service, "path": "/" + uri, "body": json.loads(body or b"{}")})
        return drserver.route(host, method, path, headers, body)


class FromGame(asyncio.DatagramProtocol):
    def __init__(self, host):
        self.host = host

    def datagram_received(self, data, addr):
        host = self.host
        if addr not in host.games:
            host.last = host.last % 65535 + 1
            host.flows.pop(host.last, None)
            host.games[addr], host.flows[host.last] = host.last, addr
            if len(host.flows) > 64:
                host.games.pop(host.flows.pop(next(iter(host.flows))), None)
        host.datagrams.sendto(host.seal.close(host.games[addr], data), host.where[:2])

    def error_received(self, exc):
        pass


class FromHost(asyncio.DatagramProtocol):
    def __init__(self, host):
        self.host = host

    def datagram_received(self, data, addr):
        opened = self.host.seal.open(data)  # whoever sends it: only the host can make this mark
        if opened and opened[0] in self.host.flows:
            self.host.local.sendto(opened[1], self.host.flows[opened[0]])

    def error_received(self, exc):
        pass


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=47000)
    ap.add_argument("--log", default="runtime/server.log")
    ap.add_argument("--dump", help="where to find the local game copy for patch files")
    ap.add_argument("--join", required=True, help="the invite of the host; - reads one line of JSON from the standard input: "
                    "{\"invite\": ..., \"account\": {\"do\": \"sign up\", \"name\": ..., \"password\": ...}}")
    ap.add_argument("--only-enter", action="store_true", help="sign up or log in, say what came of it, and end")
    a = ap.parse_args()
    drserver.CONTENT_DIR, drserver.DUMP_PATCH_DIR = drserver.content_paths(drserver.ROOT, a.dump)
    folder = drserver.prepare(a.log)
    try:
        given = json.loads(sys.stdin.readline()) if a.join == "-" else {"invite": a.join}  # a password must not stand in a command line
        host = Host(given["invite"], os.path.dirname(folder), drserver.log, given.get("account"))
        if a.only_enter:
            host.voice_port, host.only_enter = 1, True  # nobody will speak
            _, writer = await host.enter()
            writer.write(tunnel.pack({"bye": True}))
            await writer.drain()
            writer.close()
            print(json.dumps({"ready": True, "welcome": host.welcome}), flush=True)
            return 0
        await host.start(a.port)
    except tunnel.Refused as refused:
        drserver.log(f"guest: {refused}")
        print(json.dumps({"error": str(refused), "why": getattr(refused, "why", "")}), flush=True)
        return REFUSED
    except (OSError, asyncio.TimeoutError, EOFError) as error:
        drserver.log(f"guest: no host ({type(error).__name__}: {error})")
        print(json.dumps({"error": "The server does not answer. It may be off right now.", "why": "away"}), flush=True)
        return REFUSED
    drserver.AWAY = host
    with open(os.path.join(os.path.dirname(folder), "guest.key"), "w", encoding="ascii") as f:  # as host.key, for this computer only
        f.write(drserver.HOST_KEY)
    server = await asyncio.start_server(drserver.handle, "127.0.0.1", a.port)
    drserver.log(f"=== guest of {host.address}:{host.port}, for the game on 127.0.0.1:{a.port} ===")
    print(json.dumps({"ready": True, "welcome": host.welcome}), flush=True)  # the launcher waits for it. A recovery code stands here once, never in the log
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
